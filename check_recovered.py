"""Check one exported Cedar confirmation independently of the studio service.

A recovered handoff cannot establish how the desk reached that confirmation.
The separate check_pilot command owns the full six-check shift contract.
"""
import argparse
import json
from pathlib import Path
import sys

from check_pilot import identifier, match, require, unique
from src.evaluate import evaluate


SCOPE = "recovered_confirmation"
STATUSES = ("registered", "proposed", "conflict", "unavailable")
FIELDS = {"schema", "scope", "bookings", "invoices", "events", "invoice_status"}


def check(report):
    require(isinstance(report, dict) and set(report) == FIELDS,
            "Expected a recovered confirmation with no additional shift data.")
    match(report, schema="timbre.pilot.v1", scope=SCOPE, events=[])
    status = report["invoice_status"]
    require(status in STATUSES, "Unknown invoice status.")
    bookings, invoices = report["bookings"], report["invoices"]
    for rows in (bookings, invoices):
        require(isinstance(rows, list) and all(isinstance(r, dict) for r in rows),
                "Expected an array of records.")

    def booking():
        require(len(bookings) == 1, "Expected exactly one recovered booking.")
        row = bookings[0]
        identifier(row, "booking_id")
        match(row, request_id="R-101", room="Cedar", slot="10:00",
              customer_id="BAND-04", currency="NOK", amount_minor=54000)

    def register():
        if status != "registered":
            require(not invoices, "An unregistered handoff cannot contain an invoice.")
            raise ValueError(f"Invoice status is {status}. Obtain a registered handoff.")
        require(len(invoices) == 1, "Expected exactly one registered invoice.")

    def agreement():
        row = bookings[0]
        match(invoices[0], invoice_id="INV-" + row["request_id"],
              **{key: row[key] for key in ("booking_id", "customer_id", "currency", "amount_minor")})

    result = evaluate(
        {"booking": [], "register": [], "agreement": ["booking", "register"]},
        {"booking": booking, "register": register, "agreement": agreement},
    )
    return {
        "scope": SCOPE,
        "invoice_status": status,
        "whole_shift": "not_assessed",
        "not_assessed": ["original_consent", "interruption_history", "other_requests", "payment"],
        **result,
    }


def reject_constant(_):
    raise ValueError("Expected standard JSON numbers.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", help="Path to a recovered handoff, or - for standard input")
    args = parser.parse_args()
    try:
        raw = sys.stdin.read() if args.report == "-" else Path(args.report).read_text(encoding="utf-8-sig")
        result = check(json.loads(raw, object_pairs_hook=unique, parse_constant=reject_constant))
    except (OSError, ValueError, RecursionError) as error:
        parser.exit(2, f"Invalid input. {error}\n")
    print(json.dumps(result, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
