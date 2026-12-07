import json
import unittest

from helpers import fixture

from asdi import dna
from asdi.util import loads_yaml


def observations():
    return json.loads(fixture("observations.json").read_text(encoding="utf-8"))


SOURCES = [
    {"id": "shot-1", "kind": "screenshot", "title": "Dispatch board"},
    {"id": "brief", "kind": "text", "title": "Project brief"},
]


class ProfileConstructionTests(unittest.TestCase):
    def test_blank_profile_is_valid(self):
        profile = dna.blank_profile("Reference", [{"id": "r1", "kind": "screenshot"}])
        self.assertEqual(dna.validate(profile), [])
        self.assertEqual(profile["typography"]["heading_role"], "unknown")

    def test_observations_fill_only_observed_fields(self):
        profile = dna.from_observations("Dispatch", observations(), SOURCES, {"platform": "web"})
        self.assertEqual(dna.validate(profile), [])
        self.assertEqual(profile["identity"]["mood"], ["calm", "operational", "precise"])
        self.assertEqual(profile["typography"]["exact_fonts"], [])
        self.assertEqual(profile["layout"]["alignment"], "unknown")
        self.assertEqual(profile["context"]["platform"], "web")
        confidence = dna.assess_confidence(profile)
        self.assertIn(confidence["level"], ("low", "medium", "high"))
        self.assertIn("layout.alignment", confidence["unknown_fields"])

    def test_invalid_observation_path_rejected(self):
        with self.assertRaises(dna.DnaError):
            dna.from_observations(
                "Bad",
                [{"path": "typography.not_a_field", "value": "x", "evidence_type": "observed", "source_id": "s"}],
                [{"id": "s", "kind": "screenshot"}],
            )

    def test_unknown_source_rejected(self):
        with self.assertRaises(dna.DnaError):
            dna.from_observations(
                "Bad",
                [{"path": "identity.mood", "value": ["x"], "evidence_type": "observed", "source_id": "missing"}],
                [{"id": "s", "kind": "screenshot"}],
            )

    def test_exact_fonts_require_evidence(self):
        profile = dna.blank_profile("Fonts", [{"id": "r1", "kind": "screenshot"}])
        profile["typography"]["exact_fonts"] = ["Inter"]
        errors = dna.validate(profile)
        self.assertTrue(any("evidence" in error for error in errors))

    def test_high_confidence_requires_evidence(self):
        profile = dna.blank_profile("High", [{"id": "r1", "kind": "screenshot"}])
        profile["profile"]["confidence"] = "high"
        self.assertTrue(dna.validate(profile))


class MergeTests(unittest.TestCase):
    def setUp(self):
        self.left = dna.from_observations(
            "Left",
            [
                {"path": "typography.heading_role", "value": "grotesque", "evidence_type": "observed", "source_id": "a"},
                {"path": "identity.mood", "value": ["calm"], "evidence_type": "observed", "source_id": "a"},
            ],
            [{"id": "a", "kind": "screenshot"}],
        )
        self.right = dna.from_observations(
            "Right",
            [
                {"path": "typography.heading_role", "value": "editorial serif", "evidence_type": "observed", "source_id": "b"},
                {"path": "identity.mood", "value": ["warm"], "evidence_type": "observed", "source_id": "b"},
            ],
            [{"id": "b", "kind": "screenshot"}],
        )

    def test_primary_keeps_first_and_reports_conflict(self):
        result = dna.merge([self.left, self.right], strategy="primary")
        self.assertFalse(result["blocked"])
        self.assertEqual(result["profile"]["typography"]["heading_role"], "grotesque")
        self.assertEqual(result["profile"]["identity"]["mood"], ["calm", "warm"])
        self.assertEqual(len(result["conflicts"]), 1)
        self.assertEqual(result["conflicts"][0]["path"], "typography.heading_role")
        self.assertEqual(dna.validate(result["profile"]), [])

    def test_consensus_marks_conflict_unknown(self):
        result = dna.merge([self.left, self.right], strategy="consensus")
        self.assertEqual(result["profile"]["typography"]["heading_role"], "unknown")
        self.assertTrue(result["profile"]["uncertainties"])

    def test_strict_blocks(self):
        result = dna.merge([self.left, self.right], strategy="strict")
        self.assertTrue(result["blocked"])

    def test_compare_reports_changes(self):
        comparison = dna.compare(self.left, self.right)
        self.assertFalse(comparison["identical"])
        self.assertTrue(any(change["path"] == "typography.heading_role" for change in comparison["changes"]))


class AdaptationTests(unittest.TestCase):
    def test_adapt_records_changes(self):
        profile = dna.from_observations("Dispatch", observations(), SOURCES, {"platform": "web"})
        result = dna.adapt(
            profile,
            {
                "platform": "mobile",
                "max_motion": "reduced",
                "brand_colors": {"accent": "#0f766e"},
                "accessibility": "strict",
            },
        )
        self.assertEqual(dna.validate(result["profile"]), [])
        paths = {change["path"] for change in result["changes"]}
        self.assertIn("context.platform", paths)
        self.assertIn("interaction.motion", paths)
        self.assertIn("color.accent_roles", paths)
        self.assertTrue(any("platform" in warning for warning in result["warnings"]))

    def test_invalid_profile_cannot_be_adapted(self):
        with self.assertRaises(dna.DnaError):
            dna.adapt({"profile": {}}, {"platform": "web"})


class ExportTests(unittest.TestCase):
    def test_json_and_yaml(self):
        profile = dna.from_observations("Dispatch", observations(), SOURCES)
        json_text = dna.to_json(profile)
        self.assertEqual(json.loads(json_text), profile)
        yaml_text = dna.to_yaml(profile)
        parsed = loads_yaml(yaml_text)
        self.assertEqual(parsed["profile"]["name"], "Dispatch")
        self.assertEqual(parsed["identity"]["mood"], ["calm", "operational", "precise"])

    def test_summary_exposes_unknowns(self):
        profile = dna.from_observations("Dispatch", observations(), SOURCES)
        summary = dna.summarize(profile)
        self.assertEqual(summary["name"], "Dispatch")
        self.assertTrue(summary["unknowns"])
        self.assertEqual(summary["typography"]["body_role"], "neutral sans for dense tabular text")


if __name__ == "__main__":
    unittest.main()
