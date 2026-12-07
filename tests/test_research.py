import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from asdi import research


class ResearchPlanTests(unittest.TestCase):
    def test_plan_is_offline(self):
        plan = research.plan("dashboard exception scanning", "support operations", "dashboard")
        self.assertFalse(plan["network_used"])
        self.assertGreaterEqual(len(plan["queries"]), 4)
        self.assertTrue(any("design system documentation" in query for query in plan["queries"]))
        self.assertTrue(plan["warnings"])


class ResearchLogTests(unittest.TestCase):
    def setUp(self):
        self.log = research.new_log("How do operational dashboards handle exceptions?", "support queue")
        self.source = research.add_source(
            self.log,
            title="Example design system",
            url="https://example.com/design-system",
            source_type="official-guideline",
        )

    def test_source_and_duplicate(self):
        self.assertEqual(self.source["credibility"], 5)
        with self.assertRaises(ValueError):
            research.add_source(
                self.log, title="Same", url="https://example.com/design-system/", source_type="unknown"
            )

    def test_observation_and_principle(self):
        research.add_observation(
            self.log,
            self.source["id"],
            statement="Exceptions are surfaced above aggregate metrics.",
            kind="observed",
            confidence="high",
            evidence="Screenshot of the queue header",
        )
        principle = research.add_principle(
            self.log,
            principle="Put exception counts before aggregate trends",
            source_ids=[self.source["id"]],
            applicability="Operational dashboards used in shifts",
            confidence="medium",
        )
        self.assertEqual(principle["sources"], [self.source["id"]])
        assessment = research.assess(self.log)
        self.assertTrue(assessment["ok"])
        self.assertFalse(assessment["network_used"])

    def test_gallery_warning(self):
        research.add_source(
            self.log, title="Gallery item", url="https://example.com/gallery", source_type="reputable-gallery"
        )
        assessment = research.assess(self.log)
        self.assertTrue(any("gallery" in warning for warning in assessment["warnings"]))

    def test_observation_without_evidence_warns(self):
        research.add_observation(
            self.log,
            self.source["id"],
            statement="The layout is dense.",
            kind="observed",
            confidence="low",
        )
        assessment = research.assess(self.log)
        self.assertTrue(any("no evidence" in warning for warning in assessment["warnings"]))

    def test_markdown_and_roundtrip(self):
        research.add_observation(
            self.log,
            self.source["id"],
            statement="Metric cards include a comparison period.",
            kind="observed",
            evidence="Screenshot",
        )
        text = research.to_markdown(self.log)
        self.assertIn("# Research log", text)
        self.assertIn("Example design system", text)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "log.json"
            research.save(self.log, path)
            loaded = research.load(path)
            self.assertEqual(loaded["question"], self.log["question"])

    def test_unknown_source_rejected(self):
        with self.assertRaises(ValueError):
            research.add_observation(self.log, "missing", statement="x")


if __name__ == "__main__":
    unittest.main()
