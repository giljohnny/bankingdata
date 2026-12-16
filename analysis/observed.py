"""Normalise ECB aggregates and customer-supplied payment event extracts."""
import csv
import io
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation


def reader(text, required):
    rows = csv.DictReader(io.StringIO(text.lstrip("\ufeff"), newline=""), strict=True)
    if not rows.fieldnames or len(set(rows.fieldnames)) != len(rows.fieldnames):
        raise ValueError("CSV needs distinct column names")
    if missing := required - set(rows.fieldnames):
        raise ValueError("Missing CSV columns: " + ", ".join(sorted(missing)))
    try:
        for record in rows:
            yield {key: (value.strip() if isinstance(value, str) else "") for key, value in record.items()}
    except csv.Error as error:
        raise ValueError(f"CSV record {rows.line_num}: {error}") from error


def quality(total, accepted, reasons):
    return {"received": total, "accepted": accepted, "excluded": sum(reasons.values()),
            "reasons": dict(sorted(reasons.items()))}


def bounded_decimal(value):
    parsed = Decimal(value)
    if not parsed.is_finite() or parsed < 0 or parsed > Decimal("1e24"):
        raise ValueError("Invalid non-negative value")
    return parsed


def ecb_report(text):
    dimensions = ("FREQ", "REF_AREA", "COUNT_AREA", "TYP_TRNSCTN", "RL_TRNSCTN",
                  "FRD_TYP", "TRANSFORMATION", "UNIT_MEASURE")
    required = set(dimensions) | {"KEY", "TIME_PERIOD", "OBS_VALUE", "UNIT_MULT"}
    groups, keys, reasons, total = {}, set(), Counter(), 0
    for row in reader(text, required):
        total += 1
        period, origin, destination = (row[key] for key in ("TIME_PERIOD", "REF_AREA", "COUNT_AREA"))
        key = (row["KEY"], period)
        unit = row["UNIT_MEASURE"]
        expected = "PAY." + ".".join(row[field] for field in dimensions)
        if (row["FREQ"], row["TYP_TRNSCTN"], row["RL_TRNSCTN"], row["FRD_TYP"], row["TRANSFORMATION"]) != ("Q", "CT0", "1", "_Z", "N") or unit not in {"PN", "EUR"}:
            reasons["Out-of-scope series"] += 1
            continue
        if row["KEY"] != expected or not re.fullmatch(r"\d{4}-Q[1-4]", period) or not re.fullmatch(r"[A-Z]{2}", origin) or not re.fullmatch(r"[A-Z]{2}", destination) or origin == destination:
            reasons["Invalid series or corridor"] += 1
            continue
        try:
            multiplier = int(row["UNIT_MULT"])
            if not -8 <= multiplier <= 12:
                raise ValueError
            value = bounded_decimal(row["OBS_VALUE"]) * Decimal(10) ** multiplier
            if unit == "PN" and value != value.to_integral_value():
                raise ValueError
        except (ValueError, InvalidOperation):
            reasons["Invalid observation"] += 1
            continue
        group = groups.setdefault((period, origin, destination), {
            "period": period, "origin": origin, "destination": destination,
            "count": None, "amount": None, "currency": "EUR",
        })
        field = "count" if unit == "PN" else "amount"
        if key in keys:
            if group[field] != (int(value) if unit == "PN" else float(value)):
                raise ValueError(f"Conflicting observations for {key[0]} in {period}")
            reasons["Duplicate observation"] += 1
            continue
        keys.add(key)
        group[field] = int(value) if unit == "PN" else float(value)
    if not groups:
        raise ValueError("No valid quarterly ECB sent credit transfers were found")
    return {"kind": "ecb", "quality": quality(total, len(keys), reasons),
            "rows": [groups[key] for key in sorted(groups)]}


def timestamp(value):
    result = datetime.fromisoformat(value)
    if result.utcoffset() is None:
        raise ValueError("Timestamp must include a timezone")
    return result.astimezone(timezone.utc)


def payment_report(text):
    required = {"payment_id", "source_country", "destination_country", "received_at",
                "settled_at", "amount", "currency", "status"}
    groups, keys, reasons, total = {}, set(), Counter(), 0
    for row in reader(text, required):
        total += 1
        identifier, origin, destination, currency, status = (row[key] for key in
            ("payment_id", "source_country", "destination_country", "currency", "status"))
        if not identifier or not re.fullmatch(r"[A-Z]{2}", origin) or not re.fullmatch(r"[A-Z]{2}", destination) or not re.fullmatch(r"[A-Z]{3}", currency):
            reasons["Invalid ID, country or currency"] += 1
            continue
        if status not in {"settled", "pending", "failed"}:
            reasons["Invalid status"] += 1
            continue
        try:
            received = timestamp(row["received_at"])
            elapsed = None
            if status == "settled":
                elapsed = (timestamp(row["settled_at"]) - received).total_seconds()
                if elapsed < 0:
                    raise ValueError
            elif row["settled_at"]:
                raise ValueError
        except ValueError:
            reasons["Invalid timing"] += 1
            continue
        try:
            amount = bounded_decimal(row["amount"])
            if amount <= 0:
                raise ValueError
        except (ValueError, InvalidOperation):
            reasons["Invalid amount"] += 1
            continue
        key = (origin, identifier)
        if key in keys:
            reasons["Duplicate payment ID"] += 1
            continue
        keys.add(key)
        period = received.strftime("%Y-%m")
        group = groups.setdefault((period, origin, destination, currency), {
            "period": period, "origin": origin, "destination": destination, "currency": currency,
            "count": 0, "amount": Decimal(0), "settled": 0, "pending": 0, "failed": 0, "durations": [],
        })
        group["count"] += 1
        group["amount"] += amount
        group[status] += 1
        if elapsed is not None:
            group["durations"].append(elapsed)
    if not groups:
        raise ValueError("No valid payment events were found")
    rows = [{**groups[key], "amount": float(groups[key]["amount"])} for key in sorted(groups)]
    return {"kind": "payments", "quality": quality(total, len(keys), reasons), "rows": rows}


def public_report(report, settings):
    if report["kind"] == "ecb":
        return report
    seconds = settings["sla_hours"] * 3600
    return {**report, "rows": [
        {**{key: value for key, value in row.items() if key != "durations"},
         "on_time": sum(duration <= seconds for duration in row["durations"])}
        for row in report["rows"]
    ]}
