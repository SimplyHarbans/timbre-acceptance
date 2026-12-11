"""Reconcile one exported Timbre case against independent rehearsal desk rules."""

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path


class Hold(ValueError):
    """The available records do not establish one settled booking."""


def require(condition, reason):
    if not condition:
        raise Hold(reason)


def check_fields(record, description, **expected):
    """Do not let Python's True == 1 or 33000.0 == 33000 certify a record."""
    require(isinstance(record, dict), f"Missing {description}.")
    for key, value in expected.items():
        actual = record.get(key)
        require(type(actual) is type(value) and actual == value,
                f"Check {description}.{key} against the accepted events.")


def actions(journal):
    require(isinstance(journal, list) and 1 <= len(journal) <= 10,
            "Expected a single case journal.")
    previous = None
    result = []
    for position, event in enumerate(journal, 1):
        require(isinstance(event, dict) and isinstance(event.get("action"), dict),
                f"Invalid event at position {position}.")
        try:
            at = datetime.fromisoformat(event["at"])
            require(at.tzinfo and (previous is None or at >= previous),
                    f"Check time order or timezone at event {position}.")
        except (KeyError, ValueError, TypeError, OverflowError) as exc:
            raise Hold(f"Invalid or out-of-order timestamp at event {position}.") from exc
        previous = at
        result.append(event["action"])
    return result


def reconcile(doc):
    check_fields(doc, "export", schema="timbre.case.v1")
    require(type(doc.get("revision")) is int and doc["revision"] > 0, "Invalid revision.")
    state = doc.get("state")
    check_fields(state, "state", stage="closed")
    case_id = state.get("id")
    require(isinstance(case_id, str) and re.fullmatch("[A-F0-9]{8}", case_id),
            "Invalid case identifier.")

    stream = actions(doc.get("journal"))
    position = 0

    def next_is(kind):
        return position < len(stream) and stream[position].get("type") == kind

    def take(kind, **fields):
        nonlocal position
        require(next_is(kind), f"Expected {kind} at event {position + 1}.")
        action = stream[position]
        position += 1
        check_fields(action, f"event {position}", **fields)
        return action

    intake = take("intake").get("intake")
    check_fields(intake, "request", schema="timbre.intake.v1")
    people, start = intake.get("people"), intake.get("start")
    require(type(people) is int and 1 <= people <= 8 and type(intake.get("stepFree")) is bool
            and start in ("10:00", "13:00") and intake.get("source") in ("manual", "spring-ai"),
            "Check the reviewed request.")
    check_fields(state.get("intake"), "stored request", people=people, start=start,
                 stepFree=intake["stepFree"], source=intake["source"], schema=intake["schema"])

    # Both rooms are step-free. The initial quote is the least costly room that fits.
    room = "Birch" if people <= 4 else "Cedar"
    take("approve", version=1)
    moved = next_is("conflict")
    if moved:
        require(room == "Birch", "Only Birch can be replaced in this scenario.")
        take("conflict")
        room = "Cedar"
        take("approve", version=2)
    version = 2 if moved else 1
    price = {"Birch": 33000, "Cedar": 54000}[room]
    check_fields(state, "state", conflict=moved)
    for field in ("quote", "approved"):
        check_fields(state.get(field), field, room=room, start=start, ore=price, version=version)

    lost = take("book", version=version).get("lost", False)
    require(type(lost) is bool, "Missing confirmation outcome.")
    if lost:
        take("recover")
    booking_id, invoice_id = "B-" + case_id, "I-" + case_id
    check_fields(state.get("booking"), "booking", id=booking_id, room=room, start=start, ore=price)

    mode = take("invoice").get("mode")
    require(mode in ("exact", "penny", "stale"), "Unknown invoice scenario.")
    if mode != "exact":
        take("correct")
    take("close")
    require(position == len(stream), "Unexpected event after closure.")
    check_fields(state.get("invoice"), "invoice", id=invoice_id, recordedOre=price, ore=price)
    check_fields(doc.get("handoff"), "handoff", schema="timbre.handoff.v1", bookingId=booking_id,
                 invoiceId=invoice_id, room=room, start=start, approvedOre=price,
                 recordedOre=price, invoiceOre=price)
    # The display labels may be translated. Check presence and correspondence
    # to the typed journal but never infer authority or price from prose.
    times = [event["at"] for event in doc["journal"]
             for _ in range(2 if event["action"]["type"] in {"intake", "conflict", "book", "invoice"} else 1)]
    history = state.get("history")
    require(isinstance(history, list) and len(history) == len(times), "Incomplete case history.")
    for entry, at in zip(history, times):
        check_fields(entry, "history entry", at=at)
        require(isinstance(entry.get("label"), str) and entry["label"].strip(), "Missing history label.")
    other_price = 33000 if room == "Cedar" else 54000
    imported = other_price if mode == "stale" else price
    return {"verdict": "PASS", "bookingId": booking_id, "invoiceId": invoice_id,
            "room": room, "start": start, "approvedOre": price, "quoteVersion": version,
            "expectedInitialInvoiceOre": imported + int(mode == "penny"),
            "replyRecovered": lost, "invoiceScenario": mode, "events": position}


def evaluate(doc):
    """Return a JSON-compatible decision for one parsed, unsigned export."""
    try:
        return reconcile(doc)
    except Hold as exc:
        return {"verdict": "HOLD", "reason": str(exc)}


def unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Repeated JSON key.")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path, help="Downloaded timbre.case.v1 JSON file")
    args = parser.parse_args()
    try:
        with args.case.open("rb") as source:
            data = source.read(65537)
        if len(data) > 65536:
            raise ValueError("File too large.")
        result = evaluate(json.loads(data.decode("utf-8"), object_pairs_hook=unique_keys))
    except (OSError, ValueError, RecursionError):
        print(json.dumps({"verdict": "HOLD", "reason": "Expected readable UTF-8 JSON up to 64 KiB with unique keys."}))
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
