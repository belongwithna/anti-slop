import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from helpers import ROOT  # noqa: F401  (adds scripts/ to sys.path)

from asdi.util import (
    PathSafetyError,
    content_hash,
    contrast_ratio,
    dumps_yaml,
    loads_yaml,
    parse_color,
    parse_yaml_subset,
    safe_join,
    slugify,
    wcag_pass,
)


class YamlSubsetTests(unittest.TestCase):
    def test_nested_roundtrip(self):
        data = {
            "name": "Example",
            "count": 3,
            "ratio": 0.5,
            "enabled": True,
            "missing": None,
            "tags": ["a", "b"],
            "nested": {"inner": "value", "flag": False},
            "items": [{"id": "one", "value": 1}, {"id": "two", "value": 2}],
        }
        text = dumps_yaml(data)
        self.assertEqual(parse_yaml_subset(text), data)

    def test_comments_and_quotes(self):
        text = """
# leading comment
name: "quoted # not a comment"  # trailing comment
plain: hello world
single: 'it''s fine'
"""
        self.assertEqual(
            parse_yaml_subset(text),
            {"name": "quoted # not a comment", "plain": "hello world", "single": "it's fine"},
        )

    def test_scalars(self):
        text = "a: null\nb: true\nc: false\nd: 12\ne: -3.5\nf: []\ng: {}\n"
        self.assertEqual(
            parse_yaml_subset(text),
            {"a": None, "b": True, "c": False, "d": 12, "e": -3.5, "f": [], "g": {}},
        )

    def test_sequence_of_mappings(self):
        text = "items:\n  - id: a\n    title: First\n  - id: b\n    title: Second\n"
        self.assertEqual(
            parse_yaml_subset(text),
            {"items": [{"id": "a", "title": "First"}, {"id": "b", "title": "Second"}]},
        )

    def test_rejects_block_scalar(self):
        with self.assertRaises(ValueError):
            parse_yaml_subset("text: |\n  hello\n")

    def test_loads_yaml_roundtrip(self):
        data = {"a": [1, 2], "b": {"c": "value"}}
        self.assertEqual(loads_yaml(dumps_yaml(data)), data)


class PathSafetyTests(unittest.TestCase):
    def test_safe_join_accepts_nested(self):
        with TemporaryDirectory() as tmp:
            target = safe_join(Path(tmp), "a/b/c.txt")
            self.assertTrue(str(target).endswith("a/b/c.txt"))

    def test_safe_join_rejects_traversal(self):
        with TemporaryDirectory() as tmp:
            with self.assertRaises(PathSafetyError):
                safe_join(Path(tmp), "../escape.txt")
            with self.assertRaises(PathSafetyError):
                safe_join(Path(tmp), "/etc/passwd")
            with self.assertRaises(PathSafetyError):
                safe_join(Path(tmp), "a/../../escape.txt")


class ColourTests(unittest.TestCase):
    def test_parse_formats(self):
        self.assertEqual(parse_color("#fff"), (255, 255, 255))
        self.assertEqual(parse_color("#0f766e"), (15, 118, 110))
        self.assertEqual(parse_color("rgb(15, 118, 110)"), (15, 118, 110))
        with self.assertRaises(ValueError):
            parse_color("not-a-colour")

    def test_contrast(self):
        self.assertEqual(contrast_ratio("#000000", "#ffffff"), 21.0)
        self.assertTrue(wcag_pass("#000000", "#ffffff")[0])
        self.assertFalse(wcag_pass("#bbbbbb", "#ffffff")[0])

    def test_slug_and_hash(self):
        self.assertEqual(slugify("Hello, World!"), "hello-world")
        self.assertEqual(content_hash({"a": 1}), content_hash({"a": 1}))
        self.assertNotEqual(content_hash({"a": 1}), content_hash({"a": 2}))


if __name__ == "__main__":
    unittest.main()
