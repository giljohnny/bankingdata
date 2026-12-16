"""Generate and normalize three fictitious payment feeds."""
import csv
import random
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

# Market: currency, local zone, source header, source status codes, share
FEEDS = {
    "GB": ("GBP", "Europe/London",
           ("payment_id", "received_at", "settled_at", "amount_pence", "state"),
           {"BOOKED": "settled", "REJECTED": "failed"}, 40),
    "DE": ("EUR", "Europe/Berlin",
           ("referenz", "eingang", "wertstellung", "betrag", "status"),
           {"GEBUCHT": "settled", "ABGEWIESEN": "failed"}, 35),
    "SG": ("SGD", "Asia/Singapore",
           ("transfer_ref", "created_time", "completion_time", "amount", "result"),
           {"SUCCESS": "settled", "FAILED": "failed"}, 25),
}
MONTHS = tuple(f"2025-{month:02d}" for month in range(7, 13))
SEED = 71152
START = datetime(2025, 7, 1, tzinfo=timezone.utc)
WINDOW = (datetime(2026, 1, 1, tzinfo=timezone.utc) - START).days * 86400


def generate(directory, row_count):
    directory.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    allocated = 0
    for index, (market, (_, zone_name, header, statuses, weight)) in enumerate(FEEDS.items()):
        zone = ZoneInfo(zone_name)
        settled, failed = statuses
        count = row_count * weight // 100
        if index == len(FEEDS) - 1:
            count = row_count - allocated
        allocated += count
        with (directory / f"{market}.csv").open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file, delimiter=";" if market == "DE" else ",")
            writer.writerow(header)
            previous_valid = {}
            for number in range(1, count + 1):
                received = START + timedelta(seconds=rng.randrange(WINDOW))
                singapore_november = market == "SG" and received.month == 11
                defect = rng.random()
                duplicate_rate = 0.045 if singapore_november else 0.004
                if defect < duplicate_rate and received.month in previous_valid:
                    writer.writerow(previous_valid[received.month])
                    continue

                elapsed = rng.randint(5, 23 * 60)
                if rng.random() < (0.19 if singapore_november else 0.035):
                    elapsed = rng.randint(24 * 60 + 1, 72 * 60)
                success = rng.random() >= 0.025
                completed = (received + timedelta(minutes=elapsed)).astimezone(zone)
                cents = rng.randint(100, 800_000)
                amount = str(cents)
                if market != "GB":
                    amount = f"{cents // 100}.{cents % 100:02d}"
                if market == "DE":
                    amount = amount.replace(".", ",")

                reference = f"{market}-{number:07d}"
                state = settled if success else failed
                completion = completed.isoformat() if success else ""
                if defect < duplicate_rate + 0.002:
                    reference = ""
                elif defect < duplicate_rate + 0.005:
                    amount = "0"
                elif defect < duplicate_rate + 0.0065:
                    state = "UNKNOWN"
                elif defect < duplicate_rate + 0.008:
                    state = settled
                    completion = (received - timedelta(minutes=5)).astimezone(zone).isoformat()

                intake = received.astimezone(zone).isoformat()
                if duplicate_rate + 0.008 <= defect < duplicate_rate + 0.0084:
                    intake = "unparseable"

                row = (reference, intake, completion, amount, state)
                writer.writerow(row)
                if defect >= duplicate_rate + 0.0084:
                    previous_valid[received.month] = row


def utc_timestamp(value):
    if not value:
        return None
    try:
        timestamp = datetime.fromisoformat(value)
        if timestamp.utcoffset() is not None:
            return timestamp.astimezone(timezone.utc).isoformat()
    except ValueError:
        pass
    return None


def minor_amount(value, market):
    try:
        multiplier = 1 if market == "GB" else 100
        amount = Decimal(value.replace(",", ".") if market == "DE" else value) * multiplier
        if amount.is_finite() and 0 < amount <= 2**63 - 1 and amount == amount.to_integral_value():
            return int(amount)
    except ArithmeticError:
        pass
    return None


def normalized_rows(directory):
    for market, (currency, _, expected_header, statuses, _) in FEEDS.items():
        with (directory / f"{market}.csv").open(newline="", encoding="utf-8") as file:
            reader = csv.reader(file, delimiter=";" if market == "DE" else ",")
            if tuple(next(reader, ())) != expected_header:
                raise ValueError(f"{market}.csv has an unexpected header")
            for row_number, row in enumerate(reader, 2):
                if len(row) != len(expected_header):
                    raise ValueError(f"{market}.csv record {row_number} has the wrong field count")
                reference, received, completed, amount, state = row
                yield (market, row_number, reference.strip() or None, utc_timestamp(received),
                       utc_timestamp(completed), bool(completed.strip()),
                       minor_amount(amount, market), currency, statuses.get(state.strip()))
