"use strict";
const $ = (id) => document.getElementById(id);
const actor = $("actor");
try { actor.value = localStorage.getItem("workbench-actor") ?? ""; } catch {}
actor.addEventListener("change", () => { try { localStorage.setItem("workbench-actor", actor.value); } catch {} });
const formats = {
  "ECB payments CSV": "ECB PAY download with KEY, TIME_PERIOD, OBS_VALUE, UNIT_MEASURE and UNIT_MULT. Quarterly data is grouped by reporting and counterparty country.",
  "Payment event CSV": "Required columns: payment_id, source_country, destination_country, received_at, settled_at, amount, currency, status. Use offset-aware timestamps and settled, failed or pending.",
  "Daily returns CSV": "Required columns: date, asset, daily_return, currency. Add optional market and name columns. Use ISO dates and decimal returns in one common currency.",
  "Adjusted prices CSV": "Required columns: date, symbol, adjusted_close, market, currency. For multi-currency data include fx_to_base (base currency per local unit) and base_currency on every row.",
  "French industry CSV": "Use the unzipped 12 Industry Portfolios Daily CSV from the French Data Library. The import reads its daily value-weighted section.",
};
let state;
let editing = null;

function node(tag, value, className) {
  const element = document.createElement(tag);
  if (value !== undefined) element.textContent = value;
  if (className) element.className = className;
  return element;
}
function notice(text, error = false) {
  $("notice").textContent = text;
  $("notice").classList.toggle("error", error);
}
async function request(path, data) {
  const response = await fetch("../api/" + path, data ? {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...data, actor: actor.value.trim() }),
  } : { cache: "no-store" });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error ?? "Request failed");
  return result;
}
function action(label, callback) {
  const button = node("button", label, "secondary");
  button.type = "button";
  button.addEventListener("click", async () => {
    button.disabled = true;
    try { await callback(); } catch (error) { notice(error.message, true); } finally { button.disabled = false; }
  });
  return button;
}
function render() {
  const selected = $("ticket").elements.dataset_id.value;
  $("title").textContent = state.settings.title;
  $("settings").elements.title.value = state.settings.title;
  $("settings").elements.sla_hours.value = state.settings.sla_hours;
  $("sla-label").hidden = !state.formats.includes("Payment event CSV");
  const format = $("import").elements.format;
  const previous = format.value;
  format.replaceChildren(...state.formats.map((name) => new Option(name, name)));
  if (state.formats.includes(previous)) format.value = previous;
  $("format-help").textContent = formats[format.value];
  $("history-range").hidden = !state.formats.includes("Adjusted prices CSV");
  const importParent = $("import").elements.replaces;
  const previousParent = importParent.value;
  importParent.replaceChildren(new Option("New dataset", ""), ...state.datasets.map((item) => new Option(item.title, item.id)));
  importParent.value = previousParent;
  const datasetChoice = $("ticket").elements.dataset_id;
  datasetChoice.replaceChildren(new Option("No dataset", ""), ...state.datasets.map((item) => new Option(item.title, item.id)));
  datasetChoice.value = editing ? selected : state.active;
  $("datasets").replaceChildren(...state.datasets.slice().reverse().map((item) => {
    const row = node("div", undefined, "entry");
    const link = node("a", "Download CSV");
    link.href = "../api/datasets/" + item.id + "/source";
    const actions = node("div", undefined, "actions");
    if (item.id !== state.active) actions.append(action("Use this dataset", async () => {
      await request("activate", { id: item.id }); await refresh(); notice("Dataset activated. Open the dashboard to review it.");
    }));
    if (item.sha256) actions.append(link);
    if (/^https?:\/\//i.test(item.source)) {
      const provider = node("a", "Provider"); provider.href = item.source; provider.rel = "noreferrer noopener";
      actions.append(provider);
    }
    const quality = item.quality;
    const parent = state.datasets.find((dataset) => dataset.id === item.replaces);
    const hint = `${quality.accepted.toLocaleString()} accepted · ${quality.excluded.toLocaleString()} excluded · ${item.format}${parent ? " · Revision of " + parent.title : ""}`;
    row.append(node("h3", item.title + (item.id === state.active ? " · Active" : "")), node("p", hint, "muted"), actions);
    return row;
  }));
  $("tickets").replaceChildren(...(state.tickets.length ? state.tickets.slice().reverse().map((ticket) => {
    const row = node("div", undefined, "entry");
    row.append(node("h3", `${ticket.id} · ${ticket.title}`), node("p", `${ticket.status} · ${ticket.priority} priority${ticket.owner ? " · " + ticket.owner : ""}`, "muted"),
      node("p", ticket.description), action("Edit ticket", () => edit(ticket)));
    return row;
  }) : [node("p", "No tickets yet.", "muted")]));
  $("audit").replaceChildren(...state.audit.slice().reverse().map((entry) => {
    const row = node("details", undefined, "entry");
    row.append(node("summary", `#${entry.sequence} · ${entry.action} · ${entry.actor}`),
      node("p", `${new Date(entry.at).toLocaleString()} · ${entry.entity}`, "muted"), node("pre", JSON.stringify(entry.changes, null, 2)));
    return row;
  }));
}
async function refresh() { state = await request("workspace"); render(); }
function edit(ticket) {
  editing = ticket;
  const form = $("ticket");
  form.reset();
  for (const key of ["title", "description", "owner", "status", "priority", "dataset_id"]) {
    form.elements[key].value = ticket ? ticket[key] : key === "dataset_id" ? state.active : form.elements[key].value;
  }
  $("ticket-title").textContent = ticket ? "Edit " + ticket.id : "New ticket";
  $("save-ticket").textContent = ticket ? "Save ticket" : "Create ticket";
  $("cancel").hidden = !ticket;
  if (ticket) form.elements.title.focus();
}
function submit(id, callback) {
  $(id).addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!actor.value.trim()) { actor.focus(); notice("Enter your analyst name to record the change.", true); return; }
    const button = event.submitter;
    if (button) button.disabled = true;
    try { await callback(event.currentTarget); }
    catch (error) { notice(error.message, true); }
    finally { if (button) button.disabled = false; }
  });
}
$("import").elements.format.addEventListener("change", (event) => { $("format-help").textContent = formats[event.target.value]; });
$("cancel").addEventListener("click", () => edit(null));
submit("import", async (form) => {
  const file = form.elements.file.files[0];
  if (!file || file.size > 16 * 1024 * 1024) throw new Error("Choose a UTF-8 CSV of up to 16 MB.");
  notice("Validating data and rebuilding the report…");
  const fields = Object.fromEntries(new FormData(form));
  try {
    await request("import", { format: fields.format, title: fields.title, source: fields.source,
      filename: file.name, replaces: fields.replaces, start: fields.start, end: fields.end,
      text: new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(await file.arrayBuffer()) });
  } catch (error) {
    await refresh();
    throw error;
  }
  form.reset(); await refresh(); notice("Import saved and activated. Open the dashboard to review the results.");
});
submit("settings", async (form) => {
  await request("settings", { title: form.elements.title.value, sla_hours: Number(form.elements.sla_hours.value) });
  await refresh(); notice("Settings written to the workspace file.");
});
submit("ticket", async (form) => {
  await request("tickets", { ...Object.fromEntries(new FormData(form)), id: editing?.id ?? "", revision: editing?.revision });
  edit(null); await refresh(); notice("Ticket and audit entry saved.");
});
refresh().catch((error) => notice(error.message, true));
