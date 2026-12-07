import copy
import json
import unittest

from helpers import fixture

from asdi import benchmark


def load(name):
    return json.loads(fixture(name).read_text(encoding="utf-8"))


class EvaluationTests(unittest.TestCase):
    def test_weights_sum_to_100(self):
        self.assertEqual(sum(d["weight"] for d in benchmark.DIMENSIONS), 100)

    def test_blocked_evaluation(self):
        result = benchmark.evaluate(load("evaluation-before.json"))
        self.assertEqual(result["status"], "blocked")
        self.assertIn("readability", result["critical_failures"])
        self.assertIn("accessible_names", result["critical_failures"])
        self.assertIn("keyboard_focus", result["unverified_gates"])
        self.assertLess(result["weighted_score"], 50)
        self.assertTrue(result["notes"])

    def test_verified_evaluation(self):
        result = benchmark.evaluate(load("evaluation-after.json"))
        self.assertEqual(result["status"], "verified")
        self.assertEqual(result["critical_failures"], [])
        self.assertGreater(result["weighted_score"], 80)
        self.assertIn(result["band"], ("good", "strong"))

    def test_scores_require_evidence(self):
        evaluation = load("evaluation-after.json")
        evaluation["scores"]["visual_identity"]["evidence"] = []
        with self.assertRaises(benchmark.BenchmarkError):
            benchmark.evaluate(evaluation)

    def test_gate_result_requires_evidence(self):
        evaluation = load("evaluation-after.json")
        evaluation["critical_gates"]["primary_task"] = {"status": "fail", "evidence": ""}
        with self.assertRaises(benchmark.BenchmarkError):
            benchmark.evaluate(evaluation)

    def test_unknown_dimension_rejected(self):
        evaluation = load("evaluation-after.json")
        evaluation["scores"]["vibes"] = {"score": 5, "evidence": ["felt good"]}
        with self.assertRaises(benchmark.BenchmarkError):
            benchmark.evaluate(evaluation)

    def test_markdown_export(self):
        text = benchmark.to_markdown(benchmark.evaluate(load("evaluation-after.json")))
        self.assertIn("# Design benchmark", text)
        self.assertIn("Critical gates", text)


class ComparisonTests(unittest.TestCase):
    def test_improvement(self):
        comparison = benchmark.compare(load("evaluation-before.json"), load("evaluation-after.json"))
        self.assertEqual(comparison["verdict"], "improved")
        self.assertGreater(comparison["delta"], 0)
        self.assertIn("readability", comparison["resolved_critical_failures"])
        self.assertEqual(comparison["regressions"], [])
        self.assertTrue(comparison["gate_changes"])

    def test_regression_detection(self):
        comparison = benchmark.compare(load("evaluation-after.json"), load("evaluation-before.json"))
        self.assertEqual(comparison["verdict"], "regressed")
        self.assertTrue(comparison["regressions"])
        self.assertIn("readability", comparison["new_critical_failures"])
        text = benchmark.to_comparison_markdown(comparison)
        self.assertIn("Regressions", text)

    def test_dimension_drop_threshold(self):
        after = copy.deepcopy(load("evaluation-after.json"))
        after["scores"]["visual_hierarchy"]["score"] = 3
        comparison = benchmark.compare(load("evaluation-after.json"), after, regression_threshold=0.5)
        self.assertTrue(comparison["regressions"])
        comparison_low = benchmark.compare(load("evaluation-after.json"), after, regression_threshold=0.2)
        self.assertTrue(comparison_low["regressions"])


class DistinctnessTests(unittest.TestCase):
    def test_distinct_directions(self):
        directions = json.loads(fixture("directions.json").read_text(encoding="utf-8"))
        result = benchmark.evaluate_distinctness(directions)
        self.assertEqual(result["verdict"], "distinct")
        self.assertEqual(result["flagged_pairs"], 0)
        self.assertLess(result["max_similarity"], 0.8)

    def test_template_repetition(self):
        directions = json.loads(fixture("directions-template.json").read_text(encoding="utf-8"))
        result = benchmark.evaluate_distinctness(directions)
        self.assertEqual(result["verdict"], "template-repetition")
        self.assertEqual(result["flagged_pairs"], 3)
        self.assertEqual(result["max_similarity"], 1.0)

    def test_requires_two(self):
        with self.assertRaises(benchmark.BenchmarkError):
            benchmark.evaluate_distinctness([{"scenario": "one", "direction": "x"}])


class ScenarioTests(unittest.TestCase):
    def test_dataset(self):
        scenarios = benchmark.load_scenarios(fixture("../../benchmarks/scenarios.json"))
        self.assertEqual(len(scenarios), 10)
        self.assertEqual(benchmark.validate_scenarios(scenarios), [])
        ids = {scenario["id"] for scenario in scenarios}
        self.assertIn("saas-dashboard", ids)
        self.assertIn("healthcare-triage", ids)
        self.assertIn("mobile-banking", ids)

    def test_invalid_scenario(self):
        errors = benchmark.validate_scenarios([{"id": "x", "name": "X"}])
        self.assertTrue(errors)


if __name__ == "__main__":
    unittest.main()
