import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from asdi import profiles


class ProfileStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.store = profiles.ProfileStore(Path(self.tmp.name) / "profiles")
        self.profile = profiles.blank_profile(
            "dispatch",
            "Dispatch console",
            description="Operations console for field service dispatch.",
            product_type="operations",
            platforms=["web"],
            audience="dispatch leads",
        )
        self.store.create(self.profile)

    def tearDown(self):
        self.tmp.cleanup()

    def test_create_load_list(self):
        loaded = self.store.load("dispatch")
        self.assertEqual(loaded["project"]["name"], "Dispatch console")
        self.assertEqual(self.store.list()[0]["id"], "dispatch")
        with self.assertRaises(profiles.ProfileError):
            self.store.create(self.profile)
        self.store.create(self.profile, overwrite=True)

    def test_update_merges_nested(self):
        updated = self.store.update("dispatch", {"constraints": {"framework": "React", "accessibility": "strict"}})
        self.assertEqual(updated["constraints"]["framework"], "React")
        self.assertEqual(updated["constraints"]["accessibility"], "strict")

    def test_decisions_require_rationale(self):
        decision = self.store.add_decision("dispatch", "Use a table for the queue", "Comparison across rows is the core task.")
        self.assertEqual(decision["id"], "D001")
        self.assertEqual(decision["status"], "accepted")
        with self.assertRaises(profiles.ProfileError):
            self.store.add_decision("dispatch", "No rationale", "")

    def test_supersede_decision(self):
        first = self.store.add_decision("dispatch", "Use cards", "Initial exploration.")
        self.store.add_decision("dispatch", "Use a table", "Comparison wins.", supersedes=first["id"])
        loaded = self.store.load("dispatch")
        statuses = {item["id"]: item["status"] for item in loaded["decisions"]}
        self.assertEqual(statuses[first["id"]], "superseded")

    def test_references_approved_and_rejected(self):
        self.store.add_reference(
            "dispatch",
            approved=True,
            reference_id="shot-1",
            title="Dispatch board",
            source="user-owned screenshot",
            why="Density reference",
            permission="owned",
        )
        self.store.add_reference(
            "dispatch",
            approved=False,
            reference_id="site-2",
            title="Gradient landing page",
            reason="Wrong context",
        )
        loaded = self.store.load("dispatch")
        self.assertEqual(len(loaded["references"]["approved"]), 1)
        self.assertEqual(len(loaded["references"]["rejected"]), 1)
        with self.assertRaises(profiles.ProfileError):
            self.store.add_reference("dispatch", approved=False, reference_id="x", title="X", reason="")

    def test_attach_dna(self):
        result = self.store.attach_dna("dispatch", summary="Dense operational", profile_path="dna/dispatch.json")
        self.assertEqual(result["confidence"], "low")
        with self.assertRaises(profiles.ProfileError):
            self.store.attach_dna("dispatch", summary="x", profile_path="x", confidence="certain")

    def test_export_import(self):
        export_path = Path(self.tmp.name) / "dispatch.yaml"
        self.store.export("dispatch", export_path, "yaml")
        self.assertTrue(export_path.is_file())
        imported = self.store.import_profile(export_path, new_project_id="dispatch-copy")
        self.assertEqual(imported["project"]["id"], "dispatch-copy")
        self.assertEqual(len(self.store.list()), 2)

    def test_delete_requires_confirmation(self):
        with self.assertRaises(profiles.ProfileError):
            self.store.delete("dispatch")
        result = self.store.delete("dispatch", confirm=True)
        self.assertEqual(result["deleted"], "dispatch")
        self.assertEqual(self.store.list(), [])

    def test_secrets_rejected(self):
        with self.assertRaises(profiles.ProfileError):
            self.store.update("dispatch", {"constraints": {"api_key": "sk-abcdefghijklmnopqrstuvwxyz012345"}})
        with self.assertRaises(profiles.ProfileError):
            self.store.update("dispatch", {"open_questions": ["Use token sk-abcdefghijklmnopqrstuvwxyz012345?"]})

    def test_sharing_report(self):
        self.store.update("dispatch", {"privacy": {"contains_private_material": True}})
        report = profiles.scan_profile_for_sharing(self.store.load("dispatch"))
        self.assertTrue(report["private_material"])
        self.assertIn("Do not share", report["recommendation"])

    def test_duplicate_profile(self):
        copy = self.store.duplicate("dispatch", "dispatch-experiment", "Dispatch experiment")
        self.assertEqual(copy["project"]["id"], "dispatch-experiment")
        self.assertEqual(copy["project"]["name"], "Dispatch experiment")
        self.assertEqual(len(self.store.list()), 2)


if __name__ == "__main__":
    unittest.main()
