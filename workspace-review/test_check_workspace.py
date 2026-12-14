import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from check_workspace import evaluate


HERE = Path(__file__).resolve().parent
FIXTURES = HERE / "fixtures"


class WorkspaceReviewTest(unittest.TestCase):
    def setUp(self):
        self.case = json.loads((FIXTURES / "spring-closed-case.json").read_text())
        self.short = json.loads((FIXTURES / "synthetic-birch-90.json").read_text())

    def verdict(self, case, expected, reason=None):
        result = evaluate(case)
        self.assertEqual(expected, result["verdict"], result)
        if reason:
            self.assertIn(reason, " ".join(result["reasons"]))
        return result

    def test_actual_http_export_passes_and_matches_the_observed_receipt(self):
        result = self.verdict(self.case, "PASS")
        self.assertEqual(54_000, result["expectedOre"])
        self.assertEqual(8, result["events"])
        receipt = json.loads((FIXTURES / "spring-restart-receipt.json").read_text())
        digest = hashlib.sha256((FIXTURES / "spring-closed-case.json").read_bytes()).hexdigest()
        self.assertEqual(receipt["exportSha256"], digest)

    def test_two_matching_wrong_finance_records_are_held(self):
        self.case["billing"]["registerOre"] = self.case["billing"]["invoiceOre"] = 33_000
        self.verdict(self.case, "HOLD", "billing.registerOre")

    def test_rewriting_every_claimed_price_does_not_rewrite_the_tariff(self):
        self.case["quote"]["amountOre"] = self.case["booking"]["amountOre"] = 33_000
        self.case["billing"].update(approvedOre=33_000, registerOre=33_000, invoiceOre=33_000)
        for room in self.case["rooms"]:
            room.update(hourlyOre=16_500, amountOre=33_000, eligible=True)
        self.verdict(self.case, "HOLD", "expected 54000")

    def test_live_room_decorations_are_not_an_authority(self):
        self.case["rooms"] = [{"id": "cedar", "hourlyOre": 1, "eligible": False, "available": False}]
        self.verdict(self.case, "PASS")

    def test_booking_duration_cannot_differ_from_the_reviewed_request(self):
        self.case["booking"]["durationMinutes"] = 90
        self.verdict(self.case, "HOLD", "booking.durationMinutes")

    def test_consistent_changed_duration_still_requires_repriced_agreement(self):
        for item in (self.case, self.case["quote"], self.case["booking"]):
            item["durationMinutes"] = 90
        self.verdict(self.case, "HOLD", "expected 40500")

    def test_authored_ninety_minute_case_uses_integer_ore(self):
        result = self.verdict(self.short, "PASS")
        self.assertEqual(24_750, result["expectedOre"])
        self.assertEqual(90, result["durationMinutes"])

    def test_observed_guest_ninety_minute_case_passes_without_server_identity_claim(self):
        raw = (FIXTURES / "guest-closed-normal.json").read_bytes()
        self.assertEqual("cfdd39783da9550f6631792639ce08f3a34331b1a6aa8373dede1085908e0e4a",
                         hashlib.sha256(raw).hexdigest())
        case = json.loads(raw)
        result = self.verdict(case, "PASS")
        self.assertEqual("Guest coordinator", case["approval"]["recordedBy"])
        self.assertEqual(("Alder", 90, 18_000),
                         (result["room"], result["durationMinutes"], result["expectedOre"]))
        self.assertEqual((6, 6), (result["events"], case["revision"]))

    def test_observed_guest_replacement_and_interrupted_reply_retains_ten_actions(self):
        raw = (FIXTURES / "guest-closed-interrupted.json").read_bytes()
        self.assertEqual("7c0e8a4b721987bab474d7519b4c3eee2bdb65b551253ccdaa15d7402ab2aa19",
                         hashlib.sha256(raw).hexdigest())
        case = json.loads(raw)
        result = self.verdict(case, "PASS")
        self.assertEqual(("Cedar", 120, 54_000),
                         (result["room"], result["durationMinutes"], result["expectedOre"]))
        self.assertEqual((11, 10), (result["events"], case["revision"]))
        types = [event["type"] for event in case["events"]]
        self.assertEqual(1, types.count("reply_interrupted"))
        self.assertEqual(1, types.count("booking_committed"))
        self.assertIn("room_conflict", types)
        self.assertIn("quote_revised", types)
        self.assertIn("billing_corrected", types)

    def test_quote_identity_must_match_approval_and_booking(self):
        for label in ("approval", "booking"):
            with self.subTest(label=label):
                changed = copy.deepcopy(self.case)
                changed[label]["quoteId"] = "00000000-0000-4000-8000-000000000001"
                self.verdict(changed, "HOLD", label + ".quoteId")

    def test_missing_approval_is_incomplete_even_with_matched_billing(self):
        self.case["approval"] = None
        self.verdict(self.case, "INCOMPLETE", "Missing approval")

    def test_date_and_time_links_are_required(self):
        for field, value in (("date", "2026-12-29"), ("start", "13:00")):
            with self.subTest(field=field):
                changed = copy.deepcopy(self.case)
                changed["booking"][field] = value
                self.verdict(changed, "HOLD", "booking." + field)

    def test_room_capacity_and_access_are_independent_of_exported_eligibility(self):
        self.short["people"] = 7
        self.verdict(self.short, "HOLD", "group size or step-free")
        self.short["people"] = 3
        self.short["quote"].update(roomId="alder", roomName="Alder", amountOre=18_000)
        self.short["booking"].update(roomId="alder", roomName="Alder", amountOre=18_000)
        self.short["billing"].update(approvedOre=18_000, registerOre=18_000, invoiceOre=18_000)
        self.verdict(self.short, "HOLD", "group size or step-free")

    def test_missing_close_event_is_incomplete(self):
        self.case["events"].pop()
        self.verdict(self.case, "INCOMPLETE", "closed case")

    def test_status_cannot_disagree_with_the_closed_journal(self):
        self.case["status"] = "READY"
        self.verdict(self.case, "HOLD", "case.status")

    def test_revision_must_account_for_the_supported_journal_actions(self):
        self.case["revision"] = 1
        self.verdict(self.case, "HOLD", "case.revision")

    def test_old_approval_timestamp_cannot_be_attached_to_a_new_offer(self):
        self.case["approval"]["at"] = self.case["createdAt"]
        self.verdict(self.case, "HOLD", "approval timestamp")

    def test_history_checks_identity_uniqueness_and_nanosecond_order(self):
        changes = [
            ("actor", "someone-else", "actor"),
            ("id", self.case["events"][0]["id"], "duplicated"),
            ("at", "2026-12-14T04:42:59.662074578Z", "backwards"),
        ]
        for field, value, reason in changes:
            with self.subTest(field=field):
                changed = copy.deepcopy(self.case)
                changed["events"][1][field] = value
                self.verdict(changed, "HOLD", reason)

    def test_boolean_and_decimal_values_cannot_pass_as_integer_evidence(self):
        for value in (54_000.0, True):
            changed = copy.deepcopy(self.case)
            changed["billing"]["registerOre"] = value
            self.verdict(changed, "HOLD", "billing.registerOre")
        self.case["people"] = True
        self.verdict(self.case, "HOLD", "whole integer")

    def test_structured_values_in_text_fields_are_rejected_without_crashing(self):
        self.case["source"] = []
        self.verdict(self.case, "HOLD", "source")
        self.case["source"] = "manual"
        self.case["events"][0]["type"] = {}
        self.verdict(self.case, "HOLD", "event 1.type")

    def test_cli_emits_pass_and_uses_an_incomplete_exit_for_ambiguous_json(self):
        valid = subprocess.run([sys.executable, "-B", str(HERE / "check_workspace.py"),
                                str(FIXTURES / "spring-closed-case.json")],
                               capture_output=True, text=True, check=False)
        self.assertEqual(0, valid.returncode, valid.stderr)
        self.assertEqual("PASS", json.loads(valid.stdout)["verdict"])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "duplicate.json"
            path.write_text('{"status":"CLOSED","status":"READY"}')
            invalid = subprocess.run([sys.executable, "-B", str(HERE / "check_workspace.py"), str(path)],
                                     capture_output=True, text=True, check=False)
        self.assertEqual(2, invalid.returncode, invalid.stderr)
        self.assertEqual("INCOMPLETE", json.loads(invalid.stdout)["verdict"])


if __name__ == "__main__":
    unittest.main()
