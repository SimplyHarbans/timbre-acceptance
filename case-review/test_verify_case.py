import json
import unittest
from pathlib import Path

from verify_case import evaluate, unique_keys


def sample(name="recovered"):
    return json.loads(Path(__file__).with_name(name + ".json").read_text(encoding="utf-8"))


class Verification(unittest.TestCase):
    def hold(self, doc):
        result = evaluate(doc)
        self.assertEqual(result["verdict"], "HOLD", result)
        self.assertTrue(result["reason"])

    def test_direct(self):
        result = evaluate(sample("direct"))
        self.assertEqual(result["verdict"], "PASS")
        self.assertEqual(result["approvedOre"], 54000)
        self.assertFalse(result["replyRecovered"])

    def test_price_change_and_recovery(self):
        result = evaluate(sample())
        self.assertEqual(result["verdict"], "PASS")
        self.assertEqual(result["quoteVersion"], 2)
        self.assertEqual(result["approvedOre"] - result["expectedInitialInvoiceOre"], 21000)
        self.assertTrue(result["replyRecovered"])

    def test_even_every_amount_agreeing_can_be_wrong(self):
        doc = sample()
        for key in ("quote", "approved", "booking", "invoice"):
            doc["state"][key]["ore"] = 33000
        doc["state"]["invoice"]["recordedOre"] = 33000
        doc["handoff"].update(approvedOre=33000, recordedOre=33000, invoiceOre=33000)
        self.hold(doc)

    def test_old_consent_cannot_pay_for_cedar(self):
        doc = sample()
        doc["journal"][3]["action"]["version"] = 1
        self.hold(doc)

    def test_missing_or_duplicate_actions(self):
        for index in range(len(sample()["journal"])):
            with self.subTest(index=index):
                doc = sample()
                del doc["journal"][index]
                self.hold(doc)
                doc = sample()
                doc["journal"].insert(index, doc["journal"][index])
                self.hold(doc)

    def test_one_ore_holds(self):
        doc = sample()
        doc["state"]["invoice"]["ore"] += 1
        doc["handoff"]["invoiceOre"] += 1
        self.hold(doc)

    def test_the_handoff_must_be_for_this_booking(self):
        doc = sample()
        doc["handoff"] = sample("direct")["handoff"]
        self.hold(doc)

    def test_original_request_controls_capacity(self):
        doc = sample()
        doc["state"]["intake"]["people"] = doc["journal"][0]["action"]["intake"]["people"] = 5
        self.hold(doc)

    def test_times_must_agree(self):
        doc = sample()
        doc["state"]["history"][-1]["at"] = doc["journal"][0]["at"]
        self.hold(doc)
        doc = sample()
        doc["journal"][-1]["at"] = doc["journal"][0]["at"]
        self.hold(doc)

    def test_closed_only(self):
        doc = sample()
        doc["state"]["stage"] = "exception"
        self.hold(doc)

    def test_reject_malformed_types(self):
        for bad in (None, [], 1, {}, "a"):
            self.hold(bad)
        doc = sample()
        doc["journal"][1]["action"]["version"] = True
        self.hold(doc)
        doc = sample()
        doc["state"]["invoice"]["ore"] = 54000.0
        self.hold(doc)
        with self.assertRaises(ValueError):
            json.loads('{"version":2,"version":1}', object_pairs_hook=unique_keys)


if __name__ == "__main__":
    unittest.main()
