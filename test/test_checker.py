import json
from pathlib import Path
import unittest

from checker import check
from evaluate import score


class CheckerTests(unittest.TestCase):
    def test_examples(self):
        examples = Path(__file__).resolve().parents[1] / "web/examples.json"
        expected = {
            "Mixed answer": ["supported", "contradicted", "unsupported"],
            "Supported": ["supported", "supported"],
            "Unsupported": ["unsupported", "unsupported"],
            "Contradiction": ["contradicted"],
            "Off topic": ["unsupported"],
            "Missing fact": ["supported"],
            "Paraphrase": ["supported", "supported"],
        }
        for sample in json.loads(examples.read_text(encoding="utf-8")):
            with self.subTest(name=sample["name"]):
                report = check(sample["reference"], sample["answer"])
                self.assertEqual([r["verdict"] for r in report["results"]], expected.pop(sample["name"]))
                missing = ["A receipt is required."] if sample["name"] == "Missing fact" else []
                self.assertEqual(report["missing"], missing)
        self.assertFalse(expected)

    def test_paraphrasing_can_meet_but_negating_cannot_meet_a_requirement(self):
        policy = "[required] A receipt is required for repairs."
        for answer, verdict in [("You need a receipt for repairs.", "supported"),
                                ("No receipt is needed for repairs.", "contradicted")]:
            report = check(policy, answer)
            result = report["results"][0]
            self.assertEqual(result["verdict"], verdict)
            self.assertEqual(result["method"], "model")
            self.assertEqual(bool(report["missing"]), verdict != "supported")

    def test_conservative_review(self):
        for policy, answer in [
            ("Shipping is free if you spend $50.", "Shipping is free."),
            ("Delivery takes 3 days.", "Delivery takes 3 business days."),
            ("The seller pays the buyer.", "The buyer pays the seller."),
            ("Refunds may take 5 days.", "Refunds will take 5 days."),
            ("Delivery takes up to 5 days.", "Delivery takes up to 4 days."),
            ("Loan devices are available. This applies only to Pro members.", "Loan devices are available."),
            ("The tour includes breakfast.", "The tour includes lunch."),
        ]:
            with self.subTest(policy=policy):
                result = check(policy, answer)["results"][0]
                self.assertEqual(result["verdict"], "unsupported")
                self.assertIsNone(result["evidence"])
                self.assertIsNone(result["start"])
                self.assertIsNone(result["end"])

    def test_shared_subject_and_numbered_list(self):
        report = check("[required] 1. Returns are accepted within 30 days.",
                       "1. You can return items within 30 days and get a free replacement.")
        self.assertEqual([r["verdict"] for r in report["results"]], ["supported", "unsupported"])
        self.assertEqual(report["missing"], [])

    def test_utf16_highlights_include_original_decimal_and_punctuation(self):
        policy = "📦 Shipping\n[required] 1. Delivery costs $4.50. Delivery costs $4.50."
        result = check(policy, "Delivery costs $4.95.")["results"][0]
        self.assertEqual(result["verdict"], "contradicted")
        quote = policy.encode("utf-16-le")[2 * result["start"]:2 * result["end"]].decode("utf-16-le")
        self.assertEqual(quote, "Delivery costs $4.50.")
        self.assertEqual(quote, result["evidence"])

    def test_metrics_count_false_positives_and_splitting(self):
        cases = [("a", "", "", "supported"), ("b", "", "", "unsupported"), ("c", "", "", "supported")]
        _, metrics, errors = score(cases, [["supported"], ["supported"], ["supported", "supported"]])
        self.assertEqual(metrics["supported"], (0.5, 0.5, 0.5))
        self.assertEqual(len(errors), 2)
