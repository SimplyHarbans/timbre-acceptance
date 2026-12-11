"""Check the default synthetic recovery scenario in a Timbre pilot export."""
import argparse
import json
from pathlib import Path
import sys

from src.evaluate import evaluate


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def match(row, **expected):
    for key, value in expected.items():
        require(type(row.get(key)) is type(value) and row[key] == value,
                f"Expected {key} to be {value!r}.")


def identifier(row, key):
    value = row.get(key)
    require(isinstance(value, str) and value and value == value.strip(), f"Invalid {key}.")
    return value


def check(report):
    require(isinstance(report, dict) and report.get("schema") == "timbre.pilot.v1",
            "Expected a timbre.pilot.v1 report.")
    for field in ("events", "bookings", "invoices"):
        rows = report.get(field)
        require(isinstance(rows, list) and all(isinstance(r, dict) for r in rows),
                f"Expected a list of objects in {field}.")
    require(isinstance(report.get("metrics"), dict), "Missing metrics.")
    events = report["events"]
    trace = [e for e in events if e.get("request_id") == "R-101"]
    bookings, invoices = report["bookings"], report["invoices"]
    terms = dict(customer_id="BAND-04", currency="NOK", slot="10:00")

    def sequence(*types):
        selected = [row for row in trace if row.get("type") in types]
        require([row["type"] for row in selected] == list(types),
                "Expected this order exactly once: " + ", ".join(types))
        return selected

    def consent():
        first, rival, initial, conflict, next_offer, renewed = sequence(
            "quoted", "competing_booking", "approved", "conflict", "quoted", "approved")
        match(rival, room="Birch", slot="10:00")
        first_id = identifier(first, "quote_id")
        match(conflict, quote_id=first_id)
        require(first_id != identifier(next_offer, "quote_id"), "New offer reused a quote ID.")
        for attempt, quote, approval, room, price in (
                (1, first, initial, "Birch", 33000), (2, next_offer, renewed, "Cedar", 54000)):
            agreed = dict(**terms, attempt=attempt, guests=4, step_free=True,
                          room=room, amount_minor=price, quote_id=quote["quote_id"])
            match(quote, **agreed)
            match(approval, **agreed, command_id=f"R-101-{attempt}")

    def booking():
        require(len(bookings) == 1, "Expected one booking.")
        match(bookings[0], **terms, request_id="R-101", room="Cedar", amount_minor=54000)
        identifier(bookings[0], "booking_id")
        booked, = sequence("booked")
        match(booked, **terms, booking_id=bookings[0]["booking_id"], room="Cedar", amount_minor=54000)

    def recovery():
        _, approved, lost, _, recovered, replayed, _ = sequence(
            "approved", "approved", "response_lost", "service_restarted",
            "receipt_recovered", "retry_replayed", "booked")
        for event in (lost, recovered, replayed):
            match(event, quote_id=approved["quote_id"], command_id=approved["command_id"])
        for event in (recovered, replayed):
            match(event, booking_id=bookings[0]["booking_id"])

    def billing():
        require(len(invoices) == 1, "Expected one invoice.")
        bill = invoices[0]
        identifier(bill, "invoice_id")
        match(bill, **{k: bookings[0][k] for k in
                       ("booking_id", "customer_id", "amount_minor", "currency")})
        _, exported = sequence("booked", "invoice_exported")
        match(exported, **{k: bill[k] for k in
                           ("invoice_id", "booking_id", "customer_id", "amount_minor", "currency")})

    def routing():
        expected = {"R-102": "clarify", "R-103": "rejected", "R-104": "handoff",
                    "R-105": "policy_cited", "R-106": "policy_withheld"}
        others = [e for e in events if e.get("request_id") != "R-101"]
        require(len(others) == len(expected), "Unexpected nonbooking events.")
        for rid, decision in expected.items():
            require([e.get("type") for e in others if e.get("request_id") == rid] == [decision],
                    f"Expected {decision} for {rid}.")
        allowed = ("quoted", "competing_booking", "approved", "conflict", "response_lost",
                   "service_restarted", "receipt_recovered", "retry_replayed", "booked",
                   "invoice_exported", "duplicate_skipped")
        require(all(row.get("type") in allowed for row in trace), "Unexpected R-101 event.")
        sequence("invoice_exported", "duplicate_skipped")

    def metrics():
        match(report["metrics"], input_rows=7, unique_requests=6, duplicate_rows=1,
              approvals=2, conflicts=1, unresolved_before_recovery=1,
              unresolved_after_recovery=0, database_bookings=1, exported_invoices=1)

    return evaluate(
        {"consent": [], "booking": ["consent"], "recovery": ["booking"],
         "billing": ["booking"], "routing": [], "metrics": []},
        {"consent": consent, "booking": booking, "recovery": recovery,
         "billing": billing, "routing": routing, "metrics": metrics},
    )


def unique(pairs):
    data = {}
    for key, value in pairs:
        require(key not in data, "Duplicate JSON key.")
        data[key] = value
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", help="Path to an export or - for stdin")
    args = parser.parse_args()
    try:
        raw = sys.stdin.read() if args.report == "-" else Path(args.report).read_text(encoding="utf-8-sig")
        result = check(json.loads(raw, object_pairs_hook=unique))
    except (OSError, ValueError) as error:
        parser.exit(2, f"Invalid input: {error}\n")
    print(json.dumps(result, indent=2))
    sys.exit(0 if result["passed"] else 1)
