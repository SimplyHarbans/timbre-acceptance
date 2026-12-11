import json
from pathlib import Path
import unittest

from check_pilot import check, unique
from src.batches import BlockedPlan
from src.evaluate import evaluate


class EvaluationTests(unittest.TestCase):
    def test_invalid_graph_runs_nothing(self):
        calls = []
        for graph, error in [
            ({"a": [], "b": ["c"], "c": ["b"]}, BlockedPlan),
            ({"a": [], "b": ["unknown"]}, ValueError),
        ]:
            with self.assertRaises(error):
                evaluate(graph, {name: lambda: calls.append("ran") for name in graph})
        self.assertEqual(calls, [])

    def test_join_reports_distinct_root_failures_and_runs_other_branches(self):
        calls = []

        def fail():
            raise ValueError("Rule failed")

        graph = {"final": ["x", "y"], "a": [], "b": [], "x": ["b", "a"],
                 "y": ["a"], "independent": []}
        actions = {job: lambda job=job: calls.append(job) for job in graph}
        actions.update(a=fail, b=fail)
        result = evaluate(graph, actions)
        self.assertEqual(calls, ["independent"])
        self.assertEqual(result["checks"]["final"], {"status": "blocked", "by": ["a", "b"]})


class PilotTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(Path(__file__).with_name("sample-pilot.json").read_text())

    def event(self, kind):
        return next(row for row in self.data["events"] if row["type"] == kind)

    def test_default_report_and_additive_fields(self):
        expected = check(self.data)
        self.assertTrue(expected["passed"])
        self.assertEqual(len(expected["checks"]), 6)
        self.assertEqual(check(dict(self.data, suggestions=[])), expected)

    def test_higher_price_requires_its_own_approval(self):
        approvals = [e for e in self.data["events"] if e["type"] == "approved"]
        approvals[1]["amount_minor"] = approvals[0]["amount_minor"]
        report = check(self.data)
        self.assertFalse(report["passed"])
        stages = report["checks"]
        self.assertEqual(stages["consent"]["status"], "failed")
        for stage in ("booking", "billing", "recovery"):
            self.assertEqual(stages[stage], {"status": "blocked", "by": ["consent"]})
        self.assertEqual(stages["routing"]["status"], "passed")

    def test_missing_invoice_keeps_recovery_observable(self):
        self.data["invoices"].clear()
        stages = check(self.data)["checks"]
        self.assertEqual(stages["billing"]["status"], "failed")
        self.assertEqual(stages["recovery"]["status"], "passed")

    def test_wrong_receipt_or_command_is_a_failure_even_with_correct_metrics(self):
        for field in ("booking_id", "command_id", "quote_id"):
            with self.subTest(field=field):
                event = self.event("retry_replayed")
                old, event[field] = event[field], "unrelated"
                stages = check(self.data)["checks"]
                self.assertEqual(stages["recovery"]["status"], "failed")
                self.assertEqual(stages["billing"]["status"], "passed")
                event[field] = old

    def test_missing_restart_is_detected(self):
        self.data["events"].remove(self.event("service_restarted"))
        self.assertEqual(check(self.data)["checks"]["recovery"]["status"], "failed")

    def test_double_booking_and_incorrect_metrics_fail_independently(self):
        self.data["bookings"] *= 2
        self.data["metrics"]["database_bookings"] = True
        stages = check(self.data)["checks"]
        for name in ("booking", "metrics"):
            self.assertEqual(stages[name]["status"], "failed")

    def test_unexpected_route_and_changed_recipient_both_surface(self):
        self.event("policy_withheld")["type"] = "policy_cited"
        self.data["invoices"][0]["customer_id"] = "someone-else"
        stages = check(self.data)["checks"]
        for name in ("billing", "routing"):
            self.assertEqual(stages[name]["status"], "failed")

    def test_malformed_input_and_duplicate_keys(self):
        with self.assertRaises(ValueError):
            check(dict(self.data, events=[None]))
        with self.assertRaises(ValueError):
            json.loads('{"a": 1, "a": 2}', object_pairs_hook=unique)


if __name__ == "__main__":
    unittest.main()
