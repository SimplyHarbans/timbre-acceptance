"""Boundary cases for the single-confirmation contract."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import unittest

from check_pilot import check as full_shift
from check_recovered import check


ROOT = Path(__file__).parent
SAMPLE = json.loads((ROOT / "sample-recovered.json").read_text(encoding="utf-8"))


class RecoveredTests(unittest.TestCase):
    def setUp(self):
        self.data = deepcopy(SAMPLE)

    def test_agreement_is_limited_to_this_registered_confirmation(self):
        result = check(self.data)
        self.assertTrue(result["passed"])
        self.assertEqual(result["scope"], "recovered_confirmation")
        self.assertEqual(result["whole_shift"], "not_assessed")
        self.assertEqual(set(result["checks"]), {"booking", "register", "agreement"})
        self.assertEqual(self.data, SAMPLE)

    def test_contracts_do_not_substitute_for_each_other(self):
        with self.assertRaises(ValueError):
            full_shift(self.data)
        complete = json.loads((ROOT / "sample-pilot.json").read_text(encoding="utf-8"))
        with self.assertRaises(ValueError):
            check(complete)
        self.assertTrue(full_shift(complete)["passed"])

    def test_unregistered_outcomes_never_close_the_booking(self):
        for status in ("proposed", "conflict", "unavailable"):
            with self.subTest(status=status):
                data = dict(self.data, invoice_status=status, invoices=[])
                result = check(data)
                self.assertFalse(result["passed"])
                self.assertEqual(result["invoice_status"], status)
                stages = result["checks"]
                self.assertEqual(stages["booking"]["status"], "passed")
                self.assertEqual(stages["register"]["status"], "failed")
                self.assertEqual(stages["agreement"], {"status": "blocked", "by": ["register"]})
                self.assertFalse(check(dict(self.data, invoice_status=status))["passed"])

    def test_identity_and_one_ore_discrepancies_are_independent_of_the_row_count(self):
        for key, value in (("invoice_id", "I-999"), ("booking_id", "B-999"),
                           ("customer_id", "BAND-05"), ("amount_minor", 54001),
                           ("currency", "EUR"), ("amount_minor", 54000.0)):
            with self.subTest(key=key, value=value):
                changed = dict(self.data["invoices"][0], **{key: value})
                result = check(dict(self.data, invoices=[changed]))
                self.assertFalse(result["passed"])
                self.assertEqual(result["checks"]["agreement"]["status"], "failed")

    def test_equal_but_wrong_prices_do_not_pass(self):
        for key in ("bookings", "invoices"):
            self.data[key][0]["amount_minor"] = 33000
        stages = check(self.data)["checks"]
        self.assertEqual(stages["booking"]["status"], "failed")
        self.assertEqual(stages["register"]["status"], "passed")
        self.assertEqual(stages["agreement"]["by"], ["booking"])

    def test_missing_or_duplicated_rows_never_match(self):
        for key in ("bookings", "invoices"):
            for count in (0, 2):
                with self.subTest(key=key, count=count):
                    self.assertFalse(check(dict(self.data, **{key: self.data[key] * count}))["passed"])
        self.data["bookings"] *= 2
        self.data["invoices"] *= 2
        stages = check(self.data)["checks"]
        self.assertEqual(stages["agreement"]["by"], ["booking", "register"])

    def test_rejects_wrong_scope_invented_history_and_bad_shapes(self):
        for fields in ({"events": [{"type": "approved"}]}, {"metrics": {}},
                       {"scope": "shift"}, {"invoice_status": "paid"}, {"schema": "v2"},
                       {"invoices": [None]}, {"bookings": {}}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                check(dict(self.data, **fields))

    def test_cli_exit_codes_and_duplicate_keys(self):
        def run(raw):
            return subprocess.run([sys.executable, "-B", "check_recovered.py", "-"],
                                  cwd=ROOT, input=raw, text=True, capture_output=True, timeout=10)
        self.assertEqual(run(json.dumps(self.data)).returncode, 0)
        self.assertEqual(run(json.dumps(dict(self.data, invoices=[]))).returncode, 1)
        for raw in ('{"a":1,"a":2}', '{"a": NaN}', '{'):
            result = run(raw)
            self.assertEqual(result.returncode, 2)
            self.assertFalse(result.stdout)


if __name__ == "__main__":
    unittest.main()
