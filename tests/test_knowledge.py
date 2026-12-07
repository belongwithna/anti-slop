import json
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from helpers import ROOT

from asdi.knowledge import KnowledgeBase, KnowledgeError

BASE_ENTRY = {
    "id": "test-entry",
    "title": "Test entry",
    "category": "principles",
    "statement": "A sufficiently specific statement about making design decisions from evidence.",
    "tags": ["testing", "principles"],
    "confidence": "medium",
    "provenance": {"source_type": "bundled", "title": "Test source"},
    "status": "active",
}


class PackageKnowledgeTests(unittest.TestCase):
    def setUp(self):
        self.kb = KnowledgeBase(ROOT / "knowledge")

    def test_package_entries_valid(self):
        self.assertEqual(self.kb.validate_all(), [])
        self.assertGreaterEqual(self.kb.stats()["total"], 20)

    def test_index_matches_filesystem(self):
        index = json.loads((ROOT / "knowledge" / "index" / "index.json").read_text(encoding="utf-8"))
        self.assertEqual(index["counts"]["total"], self.kb.stats()["total"])

    def test_search_by_tag_and_text(self):
        results = self.kb.search("contrast", limit=5)
        self.assertTrue(results)
        self.assertTrue(any("contrast" in r["tags"] or "contrast" in r["statement"].lower() for r in results))

    def test_search_filters_category(self):
        results = self.kb.search("", category="accessibility", limit=20)
        self.assertTrue(results)
        self.assertTrue(all(r["category"] == "accessibility" for r in results))

    def test_platform_filter(self):
        results = self.kb.search("", platform="mobile", limit=50)
        self.assertTrue(results)
        self.assertTrue(all(not r.get("project") for r in results))


class TemporaryKnowledgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.root = Path(self.tmp.name) / "knowledge"
        shutil.copytree(ROOT / "knowledge" / "schema", self.root / "schema")
        self.kb = KnowledgeBase(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_add_get_update_remove(self):
        added = self.kb.add(dict(BASE_ENTRY))
        self.assertEqual(added["checksum"], self.kb.get("test-entry")["checksum"])
        updated = self.kb.update("test-entry", {"title": "Renamed entry"})
        self.assertEqual(updated["title"], "Renamed entry")
        self.assertNotEqual(updated["checksum"], added["checksum"])
        deprecated = self.kb.remove("test-entry")
        self.assertEqual(deprecated["mode"], "deprecated")
        self.assertEqual(self.kb.load_all(include_deprecated=False), {})
        self.assertIsNotNone(self.kb.get("test-entry"))

    def test_rejects_invalid_entry(self):
        with self.assertRaises(KnowledgeError):
            self.kb.add({**BASE_ENTRY, "category": "not-a-category"})
        with self.assertRaises(KnowledgeError):
            self.kb.add({**BASE_ENTRY, "tags": []})

    def test_duplicate_detection(self):
        self.kb.add(dict(BASE_ENTRY))
        duplicate = {**BASE_ENTRY, "id": "test-entry-two", "title": "Another title"}
        with self.assertRaises(KnowledgeError) as context:
            self.kb.add(duplicate)
        self.assertIn("duplicate", str(context.exception).lower())
        self.kb.add(duplicate, allow_duplicate=True)

    def test_project_scope_requires_project(self):
        with self.assertRaises(KnowledgeError):
            self.kb.add({**BASE_ENTRY, "id": "scoped", "scope": "project"})
        added = self.kb.add({**BASE_ENTRY, "id": "scoped", "scope": "project", "project": "acme"})
        self.assertEqual(added["project"], "acme")

    def test_secret_rejected(self):
        with self.assertRaises(KnowledgeError):
            self.kb.add(
                {
                    **BASE_ENTRY,
                    "id": "secret-entry",
                    "statement": "Never store credentials like sk-abcdefghijklmnopqrstuvwxyz012345 in knowledge.",
                }
            )

    def test_index_and_stats(self):
        self.kb.add(dict(BASE_ENTRY))
        index = self.kb.rebuild_index()
        self.assertEqual(index["counts"]["total"], 1)
        self.assertEqual(index["counts"]["by_category"], {"principles": 1})
        self.assertTrue((self.root / "index" / "index.json").is_file())

    def test_export_import_bundle(self):
        self.kb.add(dict(BASE_ENTRY))
        bundle_path = Path(self.tmp.name) / "bundle.json"
        self.kb.export_bundle(bundle_path)
        second_root = Path(self.tmp.name) / "second"
        shutil.copytree(ROOT / "knowledge" / "schema", second_root / "schema")
        second = KnowledgeBase(second_root)
        result = second.import_bundle(bundle_path)
        self.assertEqual(result["added"], ["test-entry"])

    def test_project_bundle_requires_authorization(self):
        bundle = {
            "schema_version": "2.0",
            "entries": [
                {**BASE_ENTRY, "id": "shared", "scope": "project", "project": "acme"}
            ],
        }
        path = Path(self.tmp.name) / "scoped.json"
        path.write_text(json.dumps(bundle), encoding="utf-8")
        denied = self.kb.import_bundle(path)
        self.assertEqual(denied["added"], [])
        allowed = self.kb.import_bundle(path, authorize_reuse=True, project="beta")
        self.assertEqual(allowed["added"], ["shared"])
        self.assertEqual(self.kb.get("shared")["project"], "beta")


if __name__ == "__main__":
    unittest.main()
