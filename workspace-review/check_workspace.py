"""Independently review a full Timbre workspace export before accepting closure."""

import argparse
import hashlib
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from uuid import UUID


# The reviewer owns this tariff. Never read prices or eligibility from export.rooms.
# Values are hourly integer ore, capacity, and step-free access.
CATALOG = {
    "alder": ("Alder", 12_000, 3, False),
    "birch": ("Birch", 16_500, 6, True),
    "cedar": ("Cedar", 27_000, 8, True),
}
DURATIONS = {60, 90, 120, 180}
MAX_BYTES = 1_048_576
SCOPE = "Internal consistency of an unsigned synthetic workspace export; not identity, consent or payment authentication."


class ReviewIssue(ValueError):
    def __init__(self, verdict, reason):
        super().__init__(reason)
        self.verdict = verdict


def require(condition, reason, verdict="HOLD"):
    if not condition:
        raise ReviewIssue(verdict, reason)


def record(value, label):
    require(value is not None, f"Missing {label} evidence.", "INCOMPLETE")
    require(type(value) is dict, f"{label} must be a JSON object.")
    return value


def text(value, label, maximum=2000):
    require(value is not None, f"Missing {label}.", "INCOMPLETE")
    require(type(value) is str and bool(value.strip()) and len(value) <= maximum and "\0" not in value,
            f"Invalid {label}.")
    return value


def integer(value, label, minimum=0, maximum=100_000_000):
    require(value is not None, f"Missing {label}.", "INCOMPLETE")
    require(type(value) is int and minimum <= value <= maximum,
            f"{label} must be a whole integer from {minimum} to {maximum}; booleans and decimals are invalid.")
    return value


def same(actual, expected, label):
    require(actual is not None, f"Missing {label}.", "INCOMPLETE")
    require(type(actual) is type(expected) and actual == expected,
            f"{label} does not match the independently checked agreement (expected {expected!r}).")


def identifier(value, label):
    text(value, label, 36)
    try:
        valid = len(value) == 36 and str(UUID(value)) == value
    except ValueError:
        valid = False
    require(valid, f"Invalid {label}; expected a canonical UUID.")
    return value


def instant(value, label):
    """Keep nanosecond ordering from Java Instant instead of truncating to microseconds."""
    text(value, label, 40)
    match = re.fullmatch(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d{1,9}))?Z", value)
    require(match is not None, f"Invalid {label}; expected a UTC ISO instant.")
    try:
        second = int(datetime.fromisoformat(match[1]).replace(tzinfo=timezone.utc).timestamp())
    except (ValueError, OverflowError):
        raise ReviewIssue("HOLD", f"Invalid calendar value in {label}.") from None
    return second * 1_000_000_000 + int((match[2] or "").ljust(9, "0"))


def review_request(doc):
    identifier(doc.get("id"), "case.id")
    integer(doc.get("revision"), "case.revision", 1, 2**63 - 1)
    for field, maximum in (("title", 120), ("musician", 120), ("message", 2000)):
        text(doc.get(field), f"request.{field}", maximum)
    require(type(doc.get("source")) is str and doc["source"] in {"manual", "spring-ai"},
            "Unknown reviewed request source.")
    people = integer(doc.get("people"), "request.people", 1, 8)
    require(type(doc.get("stepFree")) is bool, "request.stepFree must explicitly state true or false.")
    length = integer(doc.get("durationMinutes"), "request.durationMinutes", 1, 180)
    require(length in DURATIONS, "Request duration must be 60, 90, 120 or 180 minutes.")
    day = text(doc.get("date"), "request.date", 10)
    try:
        parsed = date.fromisoformat(day)
        valid = parsed.isoformat() == day and 2020 <= parsed.year <= 2100
    except ValueError:
        valid = False
    require(valid, "Request date is outside the supported calendar or is not YYYY-MM-DD.")
    start = text(doc.get("start"), "request.start", 5)
    require(re.fullmatch(r"(?:0[8-9]|1\d|2[0-2]):(?:00|30)", start) is not None,
            "Request start must be a half-hour slot from 08:00.")
    minute = int(start[:2]) * 60 + int(start[3:])
    require(minute + length <= 23 * 60, "The rehearsal must finish by 23:00.")
    return people, length


def review_journal(doc, quote, approval, booking):
    """Check typed lifecycle events; never infer identity or amounts from display prose."""
    events = doc.get("events")
    require(type(events) is list and bool(events), "Missing decision history.", "INCOMPLETE")
    seen, times, positions = set(), [], {}
    state, quotes = None, 0
    owner = approval["recordedBy"]
    previous_type = None
    for index, event in enumerate(events):
        event = record(event, f"event {index + 1}")
        event_id = identifier(event.get("id"), f"event {index + 1}.id")
        require(event_id not in seen, "A decision-history event ID is duplicated.")
        seen.add(event_id)
        at = instant(event.get("at"), f"event {index + 1}.at")
        require(not times or at >= times[-1], "Decision-history timestamps run backwards.")
        times.append(at)
        same(event.get("actor"), owner, f"event {index + 1}.actor")
        text(event.get("detail"), f"event {index + 1}.detail", 4000)
        kind = text(event.get("type"), f"event {index + 1}.type", 40)
        if kind == "request_created":
            require(index == 0 and state is None, "The reviewed request must be the first and only creation event.")
            state = "REQUESTED"
        elif kind in {"quote_created", "quote_revised"}:
            require(state in {"REQUESTED", "QUOTED", "APPROVED"}, "An offer appears outside the unbooked request lifecycle.")
            require((kind == "quote_created") == (quotes == 0), "Initial and revised offer events are inconsistent.")
            quotes += 1
            state = "QUOTED"
            positions["quote"] = index
        elif kind == "room_conflict":
            require(state in {"QUOTED", "APPROVED"}, "Room conflict has no current unbooked offer.")
            state = "REQUESTED"
        elif kind == "approval_recorded":
            require(state == "QUOTED", "Approval does not follow the current offer.")
            state = "APPROVED"
            positions["approval"] = index
        elif kind == "booking_committed":
            require(state == "APPROVED" and "booking" not in positions,
                    "History must contain one booking commitment after fresh approval.")
            state = "BOOKED"
            positions["booking"] = index
        elif kind == "reply_interrupted":
            require(previous_type == "booking_committed", "An interrupted reply must immediately follow its booking commitment.")
        elif kind in {"billing_matched", "billing_held"}:
            require(state in {"BOOKED", "READY", "BILLING_HOLD"}, "Billing review has no committed booking.")
            state = "READY" if kind == "billing_matched" else "BILLING_HOLD"
        elif kind == "billing_corrected":
            require(state == "BILLING_HOLD", "Billing correction has no recorded hold.")
            state = "READY"
        elif kind == "case_closed":
            require(state == "READY" and index == len(events) - 1,
                    "Closure must follow matched billing and be the final event.")
            state = "CLOSED"
        elif kind == "request_cancelled":
            require(state in {"REQUESTED", "QUOTED", "APPROVED"} and index == len(events) - 1,
                    "Cancellation cannot erase a booking or be followed by more actions.")
            state = "CANCELLED"
        else:
            raise ReviewIssue("INCOMPLETE", f"Unsupported event type at position {index + 1}; this reviewer cannot certify that lifecycle.")
        previous_type = kind

    require(state == "CLOSED" and all(key in positions for key in ("quote", "approval", "booking")),
            "History does not yet establish an approved, booked, financially reviewed and closed case.", "INCOMPLETE")
    same(doc.get("status"), state, "case.status")
    # Each supported accepted action advances one revision. The interrupted-reply
    # marker belongs to booking; reads and exact retries append no new action.
    actions = len(events) - sum(event["type"] == "reply_interrupted" for event in events)
    same(doc.get("revision"), actions, "case.revision")
    created = instant(doc.get("createdAt"), "case.createdAt")
    updated = instant(doc.get("updatedAt"), "case.updatedAt")
    require(created <= times[0] <= times[-1] <= updated,
            "Case creation/update times do not contain the decision history.")
    for label, value in (("quote", quote.get("createdAt")), ("approval", approval.get("at")), ("booking", booking.get("at"))):
        position = positions[label]
        stamp = instant(value, f"{label}.timestamp")
        lower = times[position - 1] if position else created
        require(lower <= stamp <= times[position],
                f"The current {label} timestamp does not belong to its latest recorded action.")
    return len(events)


def reconcile(doc):
    doc = record(doc, "workspace export")
    require("state" not in doc and "journal" not in doc,
            "This is the older desk format. Use case-review/verify_case.py for timbre.case.v1.", "INCOMPLETE")
    people, length = review_request(doc)
    quote = record(doc.get("quote"), "current quote")
    approval = record(doc.get("approval"), "approval")
    booking = record(doc.get("booking"), "booking")
    billing = record(doc.get("billing"), "billing")
    quote_id = identifier(quote.get("id"), "quote.id")
    room_id = quote.get("roomId")
    require(type(room_id) is str and room_id in CATALOG, "Quote room is outside the independent tariff.")
    name, hourly, capacity, accessible = CATALOG[room_id]
    require(people <= capacity and (not doc["stepFree"] or accessible),
            "The selected room does not meet the reviewed group size or step-free requirement.")
    expected = hourly * length // 60
    same(quote.get("roomName"), name, "quote.roomName")
    for field in ("date", "start", "durationMinutes"):
        same(quote.get(field), doc[field], f"quote.{field}")
        same(booking.get(field), doc[field], f"booking.{field}")
    same(quote.get("amountOre"), expected, "quote.amountOre")
    same(approval.get("quoteId"), quote_id, "approval.quoteId")
    text(approval.get("recordedBy"), "approval.recordedBy", 190)
    text(approval.get("acceptedBy"), "approval.acceptedBy", 120)
    same(booking.get("quoteId"), quote_id, "booking.quoteId")
    same(booking.get("roomId"), room_id, "booking.roomId")
    same(booking.get("roomName"), name, "booking.roomName")
    same(booking.get("amountOre"), expected, "booking.amountOre")
    identifier(booking.get("operationId"), "booking.operationId")
    booking_id = text(booking.get("id"), "booking.id", 10)
    require(re.fullmatch(r"B-[0-9A-F]{8}", booking_id) is not None, "Invalid booking reference.")
    same(billing.get("invoiceId"), "I-" + booking_id[2:], "billing.invoiceId")
    # Agreement between the two records is insufficient. Both must equal the tariff.
    for field in ("approvedOre", "registerOre", "invoiceOre"):
        same(billing.get(field), expected, f"billing.{field}")
    same(billing.get("deltaOre"), 0, "billing.deltaOre")
    same(billing.get("decision"), "matched", "billing.decision")
    count = review_journal(doc, quote, approval, booking)
    return {"verdict": "PASS", "caseId": doc["id"], "bookingId": booking_id,
            "room": name, "durationMinutes": length, "expectedOre": expected,
            "events": count,
            "reasons": ["The reviewed request, current agreement, booking, billing and closed lifecycle are internally consistent with the independent room tariff."],
            "scope": SCOPE}


def evaluate(doc):
    """Accept parsed JSON without trusting its claimed prices, status or history."""
    try:
        return reconcile(doc)
    except ReviewIssue as issue:
        return {"verdict": issue.verdict, "reasons": [str(issue)], "scope": SCOPE}


def unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Repeated JSON key.")
    return result


def reject_constant(value):
    raise ValueError(f"Non-JSON number {value}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path, help="Full JSON export from the Java workspace or compatible browser guest workspace")
    args = parser.parse_args()
    try:
        with args.case.open("rb") as source:
            raw = source.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("File too large.")
        doc = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_keys, parse_constant=reject_constant)
        result = evaluate(doc)
        result["inputSha256"] = hashlib.sha256(raw).hexdigest()
    except (OSError, ValueError, RecursionError):
        result = {"verdict": "INCOMPLETE", "reasons": ["Expected readable UTF-8 JSON up to 1 MiB, with unique keys and finite JSON numbers."], "scope": SCOPE}
        print(json.dumps(result, indent=2))
        return 2
    print(json.dumps(result, indent=2))
    return {"PASS": 0, "HOLD": 1, "INCOMPLETE": 2}[result["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
