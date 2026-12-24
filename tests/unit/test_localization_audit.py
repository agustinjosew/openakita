"""Dependency-free regression coverage for the repository localization audit."""

import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/check_localization.py"
SPEC = importlib.util.spec_from_file_location("check_localization", SCRIPT)
assert SPEC and SPEC.loader
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


class LocalizationAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.write(audit.CATALOG_EN, json.dumps({"chat": {"example": "Hello {{name}}"}}))
        self.write(audit.CATALOG_ZH, json.dumps({"chat": {"example": "你好 {{name}}"}}, ensure_ascii=False))
        for path in audit.REVIEWED_VIEWS:
            self.write(path, 't("chat.example")\n')

    def write(self, path, text):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), *args], stderr=subprocess.PIPE)

    def test_valid_catalog_contract(self):
        self.assertEqual(audit.catalog_errors(self.root), [])

    def test_missing_key_and_interpolation_are_rejected(self):
        self.write(audit.CATALOG_EN, json.dumps({"chat": {"example": "Hello {{user}}"}}))
        self.write(audit.REVIEWED_VIEWS[0], 't("chat.missing", "缺少")\n')
        errors = audit.catalog_errors(self.root)
        self.assertIn("Interpolation mismatch: chat.example", errors)
        self.assertTrue(any("Missing reviewed UI key" in e for e in errors))

    def test_catalog_parity_and_english_cjk_are_rejected(self):
        self.write(audit.CATALOG_EN, json.dumps({"chat": {"extra": "日本語"}}))
        errors = audit.catalog_errors(self.root)
        self.assertIn("Missing English key: chat.example", errors)
        self.assertIn("Missing Chinese key: chat.extra", errors)
        self.assertIn("CJK text in English catalog: chat.extra", errors)

    def test_inventory_separates_resources_and_candidates(self):
        self.write("src/example.py", 'message = "中文"\n# 日本語\n')
        self.write("docs/example.md", "中文\n")
        result = audit.inventory(self.root, [audit.CATALOG_EN, audit.CATALOG_ZH, "src/example.py", "docs/example.md"])
        self.assertEqual(result["scanned_files"], 4)
        self.assertEqual(result["candidate_lines_by_category"], {
            "documentation": 1, "localized-resource": 1, "source-review": 2,
        })
        self.assertEqual(result["files"][-1]["lines"], [1, 2])

    def test_new_candidates_compare_line_multiplicity_and_ignore_zh(self):
        self.git("init", "-q")
        self.git("config", "user.name", "Localization Test")
        self.git("config", "user.email", "test@example.invalid")
        self.write("src/example.py", 'message = "中文"\n')
        self.git("add", ".")
        self.git("commit", "-qm", "baseline")
        self.write("src/example.py", '\nmessage = "中文"\nmessage = "中文"\n')
        self.write(audit.CATALOG_ZH, '{"chat":{"example":"新中文 {{name}}"}}')
        self.assertEqual(audit.new_candidates(self.root, "HEAD"), [{"path": "src/example.py", "lines": [3]}])

    def test_invalid_baseline_fails_closed(self):
        self.git("init", "-q")
        with self.assertRaises(subprocess.CalledProcessError):
            audit.new_candidates(self.root, "not-a-real-commit")


if __name__ == "__main__":
    unittest.main()
