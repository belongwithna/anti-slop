import unittest

from helpers import ROOT

from asdi import workflows


class RegistryTests(unittest.TestCase):
    def test_fourteen_workflows(self):
        self.assertEqual(len(workflows.WORKFLOWS), 14)
        primary = [w for w in workflows.WORKFLOWS.values() if not w["optional"]]
        self.assertEqual(len(primary), 6)

    def test_each_workflow_is_complete(self):
        for workflow_id, workflow in workflows.WORKFLOWS.items():
            for key in (
                "id",
                "name",
                "summary",
                "optional",
                "priority",
                "triggers",
                "inputs",
                "steps",
                "output",
                "failure_handling",
                "validation",
                "capabilities",
            ):
                self.assertIn(key, workflow, f"{workflow_id} missing {key}")
            self.assertEqual(workflow["id"], workflow_id)
            self.assertTrue(workflow["inputs"]["required"])
            self.assertTrue(workflow["steps"])
            self.assertTrue(workflow["validation"])
            self.assertTrue(workflow["failure_handling"])

    def test_capability_matrix(self):
        matrix = workflows.capability_matrix()
        self.assertIn("vision", matrix)
        self.assertIn("browser", matrix)
        self.assertIn("filesystem", matrix)
        self.assertIn("terminal", matrix)
        self.assertIn("refactor", matrix["filesystem"]["required_by"])


class SelectionTests(unittest.TestCase):
    def assert_selects(self, request, expected, capabilities=None):
        result = workflows.select(request, capabilities)
        self.assertEqual(result["workflow"], expected, f"{request!r} -> {result}")
        return result

    def test_case_01_new_saas_dashboard(self):
        self.assert_selects("Design a new SaaS dashboard for support team leads", "create")

    def test_case_02_three_conflicting_screenshots(self):
        self.assert_selects("Analyze these three screenshots and create a new direction", "multi-reference-fusion")

    def test_case_03_generic_landing_redesign(self):
        self.assert_selects("Redesign this generic landing page so it is not template-like", "redesign")

    def test_case_04_url_without_browser(self):
        result = self.assert_selects(
            "Analyze this website URL https://example.com and tell me what it does",
            "reference-analysis",
            capabilities=["filesystem"],
        )
        self.assertTrue(any("browser" in note.lower() for note in result["capability_notes"]))
        self.assertTrue(any("screenshot" in note.lower() or "html" in note.lower() for note in result["capability_notes"]))

    def test_case_05_mobile_app(self):
        self.assert_selects("Design a mobile banking app for transferring money", "create")

    def test_case_06_accessibility_audit(self):
        self.assert_selects("Audit this page for accessibility and keyboard navigation", "accessibility-audit")

    def test_case_07_design_system(self):
        self.assert_selects("Create a design system with tokens for a mobile app", "design-system")

    def test_case_09_preserve_framework(self):
        result = self.assert_selects(
            "Redesign the dashboard but preserve the existing React stack and components", "redesign"
        )
        self.assertIn("workflow", result)

    def test_case_10_redesign_without_references(self):
        self.assert_selects("Redesign the settings page without any references", "redesign")

    def test_migration(self):
        self.assert_selects("Migrate this codebase to our design system", "design-system-migration")

    def test_comparison(self):
        self.assert_selects("Compare the before and after designs", "design-comparison")

    def test_responsive(self):
        self.assert_selects("Make the mobile layout work at small viewports", "responsive-audit")

    def test_research(self):
        self.assert_selects("Research current dashboard examples on Awwwards", "design-research")

    def test_improve(self):
        self.assert_selects("Improve the spacing without changing the brand", "improve")

    def test_refactor(self):
        self.assert_selects("Refactor these components to reduce duplication", "refactor")

    def test_empty_request_falls_back(self):
        result = workflows.select("something vague")
        self.assertEqual(result["workflow"], "create")
        self.assertEqual(result["confidence"], "low")
        self.assertTrue(result["clarifying_question"])

    def test_required_capability_note(self):
        result = workflows.select("Refactor these components", capabilities=[])
        self.assertTrue(any("filesystem" in note for note in result["capability_notes"]))


class DocumentationCoverageTests(unittest.TestCase):
    def test_workflow_docs_cover_registry(self):
        text = (ROOT / "docs" / "WORKFLOWS.md").read_text(encoding="utf-8")
        for workflow_id in workflows.WORKFLOWS:
            self.assertIn(workflow_id, text, f"docs/WORKFLOWS.md missing {workflow_id}")


if __name__ == "__main__":
    unittest.main()
