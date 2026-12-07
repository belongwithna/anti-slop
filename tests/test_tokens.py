import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from helpers import fixture

from asdi import tokens


def spec():
    return json.loads(fixture("design-system.json").read_text(encoding="utf-8"))


class TokenValidationTests(unittest.TestCase):
    def test_fixture_is_valid(self):
        result = tokens.validate(spec())
        self.assertEqual(result["errors"], [])
        self.assertGreaterEqual(len(result["checks"]), 4)
        self.assertTrue(all(check["pass"] for check in result["checks"]))

    def test_contrast_failure_blocks(self):
        data = spec()
        data["colors"]["neutral"]["text"] = "#bbbbbb"
        result = tokens.validate(data)
        self.assertTrue(result["errors"])
        self.assertTrue(any("contrast" in error for error in result["errors"]))

    def test_invalid_colour(self):
        data = spec()
        data["colors"]["brand"]["primary"] = "teal-ish"
        result = tokens.validate(data)
        self.assertTrue(any("not a valid CSS colour" in error for error in result["errors"]))

    def test_missing_required_section(self):
        data = spec()
        del data["typography"]
        result = tokens.validate(data)
        self.assertTrue(any("typography" in error for error in result["errors"]))

    def test_warns_missing_focus(self):
        data = spec()
        del data["colors"]["focus"]
        result = tokens.validate(data)
        self.assertTrue(any("focus" in warning for warning in result["warnings"]))


class TokenBuildTests(unittest.TestCase):
    def test_build(self):
        built = tokens.build(spec())
        self.assertTrue(built["valid"])
        self.assertEqual(built["tokens"]["space"]["4"], "16px")
        self.assertEqual(built["tokens"]["color"]["brand-primary"], "#0f766e")
        self.assertEqual(built["tokens"]["text"]["body"]["line-height"], "1.5")
        self.assertTrue(built["reduced_motion"])

    def test_css_export(self):
        css = tokens.export_css(tokens.build(spec()))
        self.assertIn("--color-brand-primary: #0f766e;", css)
        self.assertIn("--space-4: 16px;", css)
        self.assertIn("prefers-reduced-motion", css)
        self.assertIn("--text-body-size: 1rem;", css)

    def test_scss_export(self):
        scss = tokens.export_scss(tokens.build(spec()))
        self.assertIn("$color-brand-primary: #0f766e;", scss)
        self.assertIn("$text-h1-size: 2rem;", scss)

    def test_tailwind_export(self):
        config = tokens.export_tailwind(tokens.build(spec()))
        self.assertIn("module.exports", config)
        self.assertIn('"brand-primary": "#0f766e"', config)
        self.assertIn('"screens"', config)

    def test_markdown_export(self):
        text = tokens.export_markdown(tokens.build(spec()))
        self.assertIn("# Acme Ops design tokens", text)
        self.assertIn("Contrast checks", text)
        self.assertIn("Accessibility requirements", text)

    def test_write_bundle(self):
        with TemporaryDirectory() as tmp:
            bundle = tokens.write_bundle(spec(), Path(tmp) / "out")
            for name in ("tokens.json", "tokens.css", "tokens.scss", "tailwind.config.js", "TOKENS.md"):
                self.assertTrue((Path(tmp) / "out" / name).is_file(), name)
            self.assertEqual(bundle["built"]["name"], "Acme Ops")

    def test_no_unnecessary_tokens(self):
        built = tokens.build(
            {
                "name": "Minimal",
                "colors": {"text": "#111111", "background": "#ffffff"},
                "typography": {"scale": [{"name": "body", "size": "1rem", "line_height": "1.5"}]},
            }
        )
        self.assertEqual(built["tokens"]["shadow"], {})
        self.assertEqual(built["tokens"]["radius"], {})
        self.assertEqual(built["tokens"]["duration"], {})


if __name__ == "__main__":
    unittest.main()
