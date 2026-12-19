"""Tests for execution_binding source root handling across historical p3_core and current security_core."""
import tempfile
import unittest
from pathlib import Path

from security_core.execution_binding import collect_source_manifest


class ExecutionBindingNamingCompatTests(unittest.TestCase):
    def test_collects_security_core_when_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cur = root / "src" / "security_core"
            cur.mkdir(parents=True)
            (cur / "delivery.py").write_text("VALUE = 1\n", encoding="utf-8")
            manifest = collect_source_manifest(root)
            self.assertIsNone(manifest["source_error"])
            self.assertEqual(manifest["source_file_count"], 1)
            self.assertIsNotNone(manifest["source_manifest_sha256"])

    def test_falls_back_to_legacy_p3_core_for_historical_checkout(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old = root / "src" / "p3_core"
            old.mkdir(parents=True)
            (old / "delivery.py").write_text("VALUE = 1\n", encoding="utf-8")
            manifest = collect_source_manifest(root)
            self.assertIsNone(manifest["source_error"])
            self.assertEqual(manifest["source_file_count"], 1)
            self.assertIsNotNone(manifest["source_manifest_sha256"])

    def test_prefers_security_core_over_legacy_if_both_exist(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cur = root / "src" / "security_core"
            old = root / "src" / "p3_core"
            cur.mkdir(parents=True)
            old.mkdir(parents=True)
            (cur / "a.py").write_text("NEW = 1\n", encoding="utf-8")
            (old / "b.py").write_text("OLD = 1\n", encoding="utf-8")
            (old / "c.py").write_text("OLD = 2\n", encoding="utf-8")
            manifest = collect_source_manifest(root)
            self.assertIsNone(manifest["source_error"])
            self.assertEqual(manifest["source_file_count"], 1)


if __name__ == "__main__":
    unittest.main()
