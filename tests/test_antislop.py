import json
import unittest

from helpers import fixture

from asdi import antislop


class HtmlAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.generic = fixture("generic-landing.html").read_text(encoding="utf-8")
        self.clean = fixture("clean-console.html").read_text(encoding="utf-8")

    def test_generic_page_findings(self):
        report = antislop.analyze_html(self.generic, {"product_type": "saas", "platform": "web"})
        rules = {finding["rule"] for finding in report["findings"]}
        self.assertIn("AS-001", rules)
        self.assertIn("AS-010", rules)
        self.assertIn("AS-014", rules)
        self.assertIn("AS-019", rules)
        self.assertIn("AS-021", rules)
        self.assertIn("AS-024", rules)
        self.assertEqual(report["summary"]["highest"], "high")
        self.assertGreaterEqual(report["summary"]["total"], 8)

    def test_finding_shape(self):
        report = antislop.analyze_html(self.generic)
        for finding in report["findings"]:
            for key in ("id", "rule", "component", "severity", "evidence", "reason", "suggestion", "confidence"):
                self.assertIn(key, finding)

    def test_clean_page_has_no_findings(self):
        report = antislop.analyze_html(self.clean, {"product_type": "operations", "platform": "web"})
        self.assertEqual(report["findings"], [], [f["title"] for f in report["findings"]])
        self.assertEqual(report["summary"]["highest"], "none")

    def test_context_suppresses_documented_deviation(self):
        context = {
            "product_type": "agency",
            "platform": "web",
            "intentional_deviations": [
                {"pattern": "gradients", "rationale": "The gradient is the registered brand element."},
                {"pattern": "generic-composition", "rationale": "Narrative follows a signed-off investor story."},
            ],
        }
        report = antislop.analyze_html(self.generic, context)
        suppressed = [finding for finding in report["findings"] if finding["suppressed"]]
        self.assertTrue(suppressed)
        self.assertTrue(all(f["severity"] == "info" for f in suppressed))
        self.assertTrue(all(f["context_note"] for f in suppressed))
        self.assertIn("AS-001", {f["rule"] for f in suppressed})

    def test_no_rendering_claim(self):
        report = antislop.analyze_html(self.clean)
        self.assertTrue(any("Static inspection" in item for item in report["limitations"]))


class DescriptorAnalysisTests(unittest.TestCase):
    def test_generic_descriptor(self):
        descriptor = json.loads(fixture("descriptor-generic.json").read_text(encoding="utf-8"))
        report = antislop.analyze_descriptor(descriptor)
        rules = {finding["rule"] for finding in report["findings"]}
        self.assertIn("AS-001", rules)
        self.assertIn("AS-003", rules)
        self.assertIn("AS-016", rules)
        self.assertIn("AS-020", rules)
        critical = [f for f in report["findings"] if f["severity"] == "critical"]
        self.assertTrue(critical)
        self.assertTrue(all(f["rule"] == "AS-016" for f in critical))

    def test_clean_descriptor(self):
        descriptor = json.loads(fixture("descriptor-clean.json").read_text(encoding="utf-8"))
        report = antislop.analyze_descriptor(descriptor)
        self.assertEqual(report["findings"], [], [f["title"] for f in report["findings"]])

    def test_contrast_pair_unparseable(self):
        report = antislop.analyze_descriptor(
            {
                "sections": [],
                "components": [],
                "tokens": {"colors": {"contrast_pairs": [{"foreground": "var(--x)", "background": "#fff"}]}},
            }
        )
        self.assertTrue(any(f["title"] == "Colour pair could not be evaluated" for f in report["findings"]))


class MergeTests(unittest.TestCase):
    def test_merge_deduplicates_findings(self):
        one = antislop.analyze_html(fixture("generic-landing.html").read_text(encoding="utf-8"))
        two = antislop.analyze_html(fixture("generic-landing.html").read_text(encoding="utf-8"))
        merged = antislop.merge_reports([one, two])
        self.assertEqual(merged["summary"]["total"], one["summary"]["total"])
        self.assertEqual(len(merged["sources"]), 2)


if __name__ == "__main__":
    unittest.main()
