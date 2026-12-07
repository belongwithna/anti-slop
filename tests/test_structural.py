import json
import re
import unittest

from helpers import ROOT

from validate_skill import validate_package


class StructuralTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = validate_package(ROOT)

    def test_package_valid(self):
        self.assertTrue(self.result["ok"], "\n".join(self.result["failures"]))
        self.assertGreater(len(self.result["checks"]), 10)

    def test_all_checks_pass(self):
        failed = [check for check in self.result["checks"] if not check["ok"]]
        self.assertEqual(failed, [])

    def test_frontmatter(self):
        text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"))
        match = re.search(r"^name:\s*([a-z0-9-]+)\s*$", text, re.M)
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1), "anti-slop-design-intelligence")

    def test_required_documentation(self):
        for name in (
            "ARCHITECTURE.md",
            "INSTALLATION.md",
            "USAGE.md",
            "WORKFLOWS.md",
            "KNOWLEDGE-BASE.md",
            "REFERENCE-MANAGEMENT.md",
            "COMPATIBILITY.md",
            "TESTING.md",
            "SECURITY.md",
            "CHANGELOG.md",
        ):
            path = ROOT / "docs" / name
            self.assertTrue(path.is_file(), name)
            self.assertGreater(len(path.read_text(encoding="utf-8")), 500, name)

    def test_agent_adapters(self):
        for name in ("openai.yaml", "claude-code.md", "gemini-cli.md", "opencode.md", "generic.md"):
            self.assertTrue((ROOT / "agents" / name).is_file(), name)

    def test_skill_references_resolve(self):
        text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        for reference in re.findall(r"`(references/[^`]+)`", text):
            self.assertTrue((ROOT / reference).is_file(), reference)

    def test_knowledge_categories_populated(self):
        index = json.loads((ROOT / "knowledge" / "index" / "index.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(index["counts"]["total"], 20)
        for category, count in index["counts"]["by_category"].items():
            self.assertGreater(count, 0, category)

    def test_benchmark_dataset(self):
        data = json.loads((ROOT / "benchmarks" / "scenarios.json").read_text(encoding="utf-8"))
        self.assertEqual(len(data["scenarios"]), 10)
        product_types = {scenario["product_type"] for scenario in data["scenarios"]}
        self.assertGreaterEqual(len(product_types), 8)

    def test_no_secrets_in_skill_content(self):
        check = next(c for c in self.result["checks"] if c["name"] == "no embedded secrets")
        self.assertTrue(check["ok"], check["detail"])


if __name__ == "__main__":
    unittest.main()
