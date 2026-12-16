"""Single-user workspace API and atomic, file-backed project state."""
import argparse
import copy
import hashlib
import json
import os
import re
import tempfile
import threading
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timezone
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

MAX_BODY = 24 * 1024 * 1024
TICKET_STATUSES = ("Open", "In progress", "Resolved", "Closed")
PRIORITIES = ("Low", "Normal", "High", "Urgent")
ASSETS = Path(__file__).parent / "assets"


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def field(data, key, limit, required=True):
    value = data.get(key, "")
    if not isinstance(value, str) or len(value) > limit or (required and not value.strip()):
        raise ValueError(f"{key} must contain {'1–' if required else 'up to '}{limit} characters")
    return value.strip()


def filename(value):
    clean = re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip(".-")
    return clean[:120] or "dataset.csv"


def audit(state, actor, action, entity, changes):
    state["audit"].append({"sequence": len(state["audit"]) + 1, "at": now(), "actor": actor,
                           "action": action, "entity": entity, "changes": changes})


class Workspace:
    def __init__(self, path, seed, title, formats, report_view):
        self.path = path
        self.lock = threading.RLock()
        self.formats = formats
        self.report_view = report_view
        seeds = seed if isinstance(seed, list) else [seed]
        self.mode = seeds[0]["format"]
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            self.state = json.loads(path.read_text(encoding="utf-8"))
            if self.state.get("mode") != self.mode:
                raise ValueError("This state file belongs to a different project")
        else:
            self.state = {"mode": self.mode, "settings": {"title": title, "sla_hours": 24},
                          "datasets": seeds, "active": seeds[0]["id"], "tickets": [], "audit": []}
            for dataset in seeds:
                audit(self.state, "System", "dataset.seeded", dataset["id"],
                      {"source": dataset["source"], "quality": dataset["report"]["quality"]})
            self.write(self.state)

    def write(self, snapshot):
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.path.parent,
                                             delete=False) as file:
                temporary = Path(file.name)
                json.dump(snapshot, file, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
                file.write("\n")
                file.flush()
                os.fsync(file.fileno())
            temporary.replace(self.path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def change(self, operation):
        with self.lock:
            updated = copy.deepcopy(self.state)
            result = operation(updated)
            self.write(updated)
            self.state = updated
            return result

    @staticmethod
    def metadata(dataset):
        return {key: value for key, value in dataset.items() if key not in {"raw", "report"}}

    def public_state(self):
        with self.lock:
            state = self.state
            return {"settings": state["settings"], "active": state["active"],
                    "datasets": [self.metadata(item) for item in state["datasets"]],
                    "formats": list(self.formats), "tickets": state["tickets"], "audit": state["audit"]}

    def selected(self):
        with self.lock:
            state = self.state
            dataset = next(item for item in state["datasets"] if item["id"] == state["active"])
            return {"dataset": self.metadata(dataset), "settings": state["settings"],
                    "report": self.report_view(dataset["report"], state["settings"])}

    def get_dataset(self, identifier):
        with self.lock:
            for dataset in self.state["datasets"]:
                if dataset["id"] == identifier:
                    return dataset
        raise KeyError("Dataset not found")

    def import_data(self, data, actor):
        format_name = field(data, "format", 70)
        if format_name not in self.formats:
            raise ValueError("Choose one of the supported import formats")
        original_filename = filename(field(data, "filename", 250))
        title = field(data, "title", 120, False) or original_filename
        source = field(data, "source", 300, False) or "User-supplied CSV"
        replaces = field(data, "replaces", 100, False)
        if replaces:
            self.get_dataset(replaces)
        raw = data.get("text")
        if not isinstance(raw, str) or not raw.strip() or len(raw.encode("utf-8")) > 16 * 1024 * 1024:
            raise ValueError("Upload a non-empty UTF-8 CSV of up to 16 MB")
        start = field(data, "start", 10, False)
        end = field(data, "end", 10, False)
        try:
            if start or end:
                start_date = date.fromisoformat(start) if start else None
                end_date = date.fromisoformat(end) if end else None
                if start_date and end_date and start_date > end_date:
                    raise ValueError("Start date must come before end date")
                if format_name not in {"French industry CSV", "Daily returns CSV", "Adjusted prices CSV"}:
                    raise ValueError("Date filters are available for portfolio datasets")
                report = self.formats[format_name](raw, start_date=start_date, end_date=end_date)
            else:
                report = self.formats[format_name](raw)
        except (ValueError, RuntimeError) as error:
            def failed(state):
                audit(state, actor, "dataset.import_rejected", original_filename,
                      {"format": format_name, "reason": str(error)})
            self.change(failed)
            raise
        dataset = make_dataset(title, source, format_name, original_filename, report, raw)
        dataset["replaces"] = replaces or None
        dataset["date_filter"] = {"start": start, "end": end} if start or end else None
        def apply(state):
            previous = state["active"]
            state["datasets"].append(dataset)
            state["active"] = dataset["id"]
            audit(state, actor, "dataset.imported", dataset["id"],
                  {"name": title, "filename": original_filename, "format": format_name,
                   "source": source, "sha256": dataset["sha256"],
                   "quality": report["quality"], "previous_active": previous, "replaces": dataset["replaces"],
                   "date_filter": dataset["date_filter"]})
            return self.metadata(dataset)
        return self.change(apply)

    def mutate(self, route, data):
        actor = field(data, "actor", 80)
        if route == "/api/import":
            return self.import_data(data, actor)

        def apply(state):
            if route == "/api/activate":
                key = field(data, "id", 100)
                if not any(item["id"] == key for item in state["datasets"]):
                    raise KeyError("Dataset not found")
                before = state["active"]
                state["active"] = key
                audit(state, actor, "dataset.activated", key, {"before": before, "after": key})
                return {"active": key}
            if route == "/api/settings":
                title = field(data, "title", 100)
                hours = data.get("sla_hours", state["settings"]["sla_hours"])
                if type(hours) is not int or not 1 <= hours <= 168:
                    raise ValueError("SLA hours must be a whole number between 1 and 168")
                previous = state["settings"]
                state["settings"] = {"title": title, "sla_hours": hours}
                audit(state, actor, "settings.updated", "workspace",
                      {"before": previous, "after": state["settings"]})
                return state["settings"]
            if route == "/api/tickets":
                title = field(data, "title", 140)
                description = field(data, "description", 3000, False)
                owner = field(data, "owner", 80, False)
                priority = field(data, "priority", 20)
                status = field(data, "status", 20)
                note = field(data, "note", 2000, False)
                if priority not in PRIORITIES or status not in TICKET_STATUSES:
                    raise ValueError("Invalid status or priority")
                identifier = field(data, "id", 30, False)
                dataset_id = field(data, "dataset_id", 100, False)
                if dataset_id and not any(item["id"] == dataset_id for item in state["datasets"]):
                    raise KeyError("Linked dataset not found")
                values = {"title": title, "description": description, "owner": owner,
                          "priority": priority, "status": status, "dataset_id": dataset_id}
                if not identifier:
                    ticket = {**values, "id": f"T-{len(state['tickets']) + 1:04d}", "revision": 1,
                              "created": now(), "updated": now()}
                    state["tickets"].append(ticket)
                    audit(state, actor, "ticket.created", ticket["id"], {"after": ticket.copy(), "note": note})
                    return ticket
                for index, previous in enumerate(state["tickets"]):
                    if previous["id"] == identifier:
                        if data.get("revision") != previous["revision"]:
                            raise Conflict("The ticket changed. Refresh before saving again.")
                        ticket = {**previous, **values, "revision": previous["revision"] + 1, "updated": now()}
                        state["tickets"][index] = ticket
                        audit(state, actor, "ticket.updated", identifier,
                              {"before": previous, "after": ticket.copy(), "note": note})
                        return ticket
                raise KeyError("Ticket not found")
            raise KeyError("Route not found")
        return self.change(apply)


class Conflict(Exception):
    pass


def make_dataset(title, source, format_name, original_filename, report, raw=None):
    return {"id": uuid.uuid4().hex, "title": title, "source": source, "format": format_name,
            "filename": original_filename, "imported": now(), "quality": report["quality"],
            "sha256": hashlib.sha256(raw.encode("utf-8")).hexdigest() if raw is not None else None,
            "raw": raw, "report": report}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, workspace, directory, **kwargs):
        self.workspace = workspace
        super().__init__(*args, directory=directory, **kwargs)

    def list_directory(self, path):
        self.send_error(HTTPStatus.NOT_FOUND)
        return None

    def send_payload(self, data, status=200, name=None, content_type="application/json; charset=utf-8"):
        payload = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if name:
            self.send_header("Content-Disposition", f'attachment; filename="{filename(name)}"')
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(payload)

    def do_GET(self):
        self.read_route()

    def do_HEAD(self):
        self.read_route()

    def read_route(self):
        route = urlsplit(self.path).path
        if route == "/api/workspace":
            return self.send_payload(self.workspace.public_state())
        if route == "/api/report":
            return self.send_payload(self.workspace.selected())
        if route == "/api/export":
            with self.workspace.lock:
                return self.send_payload(self.workspace.path.read_bytes(), name="workspace.json")
        match = re.fullmatch(r"/api/datasets/([a-f0-9]{32})/source", route)
        if match:
            try:
                dataset = self.workspace.get_dataset(match.group(1))
            except KeyError:
                return self.send_payload({"error": "Dataset not found"}, 404)
            if dataset["raw"] is None:
                return self.send_payload({"error": "Use the provider link to download the original file"}, 404)
            return self.send_payload(dataset["raw"].encode("utf-8"), name=dataset["filename"],
                                     content_type="text/csv; charset=utf-8")
        workbench_files = {"/workbench/": "index.html", "/workbench/index.html": "index.html",
                           "/workbench/style.css": "style.css", "/workbench/app.js": "app.js"}
        if route == "/workbench":
            self.send_response(308)
            self.send_header("Location", "workbench/")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if route in workbench_files:
            path = ASSETS / workbench_files[route]
            return self.send_payload(path.read_bytes(), content_type=self.guess_type(str(path)))
        return super().do_HEAD() if self.command == "HEAD" else super().do_GET()

    def do_POST(self):
        origin = self.headers.get("Origin")
        if origin and urlsplit(origin).netloc != self.headers.get("Host"):
            return self.send_payload({"error": "Open the project in the same browser origin"}, 403)
        if self.headers.get_content_type() != "application/json":
            return self.send_payload({"error": "Send an application/json request"}, 415)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= MAX_BODY:
                return self.send_payload({"error": "Request is empty or too large"}, 413)
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError("Expected a JSON object")
            result = self.workspace.mutate(urlsplit(self.path).path, data)
            self.send_payload(result)
        except (ValueError, RuntimeError) as error:
            self.send_payload({"error": str(error)}, 422)
        except Conflict as error:
            self.send_payload({"error": str(error)}, 409)
        except KeyError as error:
            self.send_payload({"error": error.args[0]}, 404)
        except OSError:
            self.send_payload({"error": "Writing the workspace file failed"}, 500)


@contextmanager
def process_lock(path):
    # A separate lock file lets the state file be atomically replaced.
    with path.open("a+b") as lock:
        if os.name == "nt":
            import msvcrt
            if lock.tell() == 0:
                lock.write(b"0")
                lock.flush()
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def run(directory, default_port, state_path, seed_factory, title, formats, report_view=lambda report, _: report):
    parser = argparse.ArgumentParser(description=f"Run {title} and its local analyst workspace")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=default_port)
    parser.add_argument("--state", type=Path, default=state_path)
    args = parser.parse_args()
    state_path = args.state.resolve()
    static = directory.resolve()
    if state_path.is_relative_to(static):
        parser.error("Keep the workspace file outside the web directory")
    state_path.parent.mkdir(parents=True, exist_ok=True)
    with process_lock(state_path.with_suffix(state_path.suffix + ".lock")):
        workspace = Workspace(state_path, seed_factory(), title, formats, report_view)
        handler = partial(Handler, workspace=workspace, directory=str(static))
        with ThreadingHTTPServer((args.host, args.port), handler) as server:
            print(f"{title} at http://{args.host}:{args.port}/", flush=True)
            print(f"Workspace file · {state_path}", flush=True)
            server.serve_forever()
