"""Run with: python -m unittest discover docs/prompting/generation_script"""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import generation_script as gs


class SubstituteTests(unittest.TestCase):
    def test_fills_scalars_and_numbered_line_items(self):
        params = {
            "Phase": "Micro",
            "lineItems": [{"UnitPrice": 5}, {"Description": "Rulers", "UnitPrice": 25}],
        }
        self.assertEqual(
            gs.substitute("{{Phase}}: {{Description2}} at {{Price2}}", params),
            "Micro: Rulers at 25",
        )

    def test_missing_and_blank_values_are_all_named(self):
        with self.assertRaises(gs.PromptError) as caught:
            gs.substitute("{{Phase}} {{SolNumber}} {{Tier}}", {"Phase": "", "Tier": "micro"})
        self.assertIn("{{Phase}}, {{SolNumber}}", str(caught.exception))
        self.assertNotIn("{{Tier}}", str(caught.exception))

    def test_malformed_placeholder_is_an_error(self):
        with self.assertRaises(gs.PromptError):
            gs.substitute("{{Phase", {"Phase": "Micro"})


class GenerateTests(unittest.TestCase):
    def run_main(self, *argv):
        """Run main() into a temporary folder; return (exit code, files, stderr)."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            err = io.StringIO()
            with (
                mock.patch.object(gs, "PROMPTING_DIR", root),
                mock.patch.object(gs, "OUTPUT_DIR", root / "out"),
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(err),
            ):
                code = gs.main(argv)
            files = {p.name: p.read_text(encoding="utf-8") for p in root.glob("out/*")}
            return code, files, err.getvalue()

    def test_default_generates_all_nine_and_matches_committed_prompts(self):
        code, files, _ = self.run_main()
        self.assertEqual(code, 0)
        self.assertEqual(len(files), 9)
        for name, text in files.items():
            with self.subTest(name):
                self.assertNotIn("{{", text)
                committed = (gs.OUTPUT_DIR / name).read_text(encoding="utf-8")
                self.assertEqual(text, committed, "regenerate generated_prompts")

    def test_phase_is_the_tier_name_as_the_app_shows_it(self):
        _, files, _ = self.run_main()
        for name, text in files.items():
            with self.subTest(name):
                tier = name.split("-")[0].capitalize()
                document = "requisition"
                if "solicitation-from" in name:
                    document = "solicitation"
                elif "award-from" in name:
                    document = "award"
                status = "Selected" if document == "requisition" else "Saved"
                self.assertIn(f'"{status}: {tier} tier {document}', text)

    def test_tier_and_phase_options(self):
        self.assertEqual(len(self.run_main("--tier", "micro")[1]), 3)
        self.assertEqual(len(self.run_main("--phase", "award-from-solicitation")[1]), 3)
        _, files, _ = self.run_main("--tier", "complex", "--phase", "canonical-requisition")
        self.assertEqual(list(files), ["complex-generate-canonical-requisition.md"])

    def test_error_names_the_file_and_writes_nothing(self):
        with mock.patch.object(gs, "load_json", return_value={}):
            code, files, err = self.run_main()
        self.assertEqual(code, 1)
        self.assertEqual(files, {})
        self.assertIn("micro-generate-canonical-requisition-parms.json", err)
        self.assertIn("{{DocTitle}}", err)


if __name__ == "__main__":
    unittest.main()
