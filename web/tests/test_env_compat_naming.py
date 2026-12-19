"""Synthetic unit tests for STA_* unified env vars and legacy P3_* compatibility."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import model_storage


def _fake_normalize(url):
    text = (url or "").strip().rstrip("/")
    if not text.startswith("https://"):
        raise ValueError("HTTPS required")
    return text


class EnvCompatNamingTests(unittest.TestCase):
    def test_resolve_env_five_cases(self):
        # 1. Only new name set
        self.assertEqual(
            model_storage.resolve_env("STA_TEST", "P3_TEST", default="d", environ={"STA_TEST": "new"}),
            ("new", False),
        )
        # 2. Only legacy name set
        self.assertEqual(
            model_storage.resolve_env("STA_TEST", "P3_TEST", default="d", environ={"P3_TEST": "old"}),
            ("old", False),
        )
        # 3. Both set and equal
        self.assertEqual(
            model_storage.resolve_env(
                "STA_TEST", "P3_TEST", default="d", environ={"STA_TEST": "same", "P3_TEST": "same"}
            ),
            ("same", False),
        )
        # 4. Both set and conflicting -> conservative deny
        self.assertEqual(
            model_storage.resolve_env(
                "STA_TEST", "P3_TEST", default="d", environ={"STA_TEST": "1", "P3_TEST": "0"}
            ),
            (None, True),
        )
        # 5. Neither set -> default
        self.assertEqual(
            model_storage.resolve_env("STA_TEST", "P3_TEST", default="d", environ={}),
            ("d", False),
        )

    def test_credential_env_matrix_conservative_deny(self):
        url = "https://approved.example/v1"
        other_url = "https://other.example/v1"
        key_a = "synthetic-compat-key-12345"
        key_b = "synthetic-compat-key-67890"
        with tempfile.TemporaryDirectory() as tmp:
            state = model_storage.DemoState(Path(tmp))
            # 1. New STA_* only
            with patch.dict(
                os.environ,
                {"STA_AI_ENABLE_REAL": "1", "STA_AI_ALLOWED_BASE_URL": url, "STA_COMPAT_API_KEY": key_a},
                clear=True,
            ):
                self.assertEqual(state.credential("compatible", url, _fake_normalize), ("environment", key_a))
            # 2. Legacy P3_* only
            with patch.dict(
                os.environ,
                {"P3_AI_ENABLE_REAL": "1", "P3_AI_ALLOWED_BASE_URL": url, "P3_COMPAT_API_KEY": key_a},
                clear=True,
            ):
                self.assertEqual(state.credential("compatible", url, _fake_normalize), ("environment", key_a))
            # 3. Both set and equal
            with patch.dict(
                os.environ,
                {
                    "STA_AI_ENABLE_REAL": "1",
                    "P3_AI_ENABLE_REAL": "1",
                    "STA_AI_ALLOWED_BASE_URL": url,
                    "P3_AI_ALLOWED_BASE_URL": url,
                    "STA_COMPAT_API_KEY": key_a,
                    "P3_COMPAT_API_KEY": key_a,
                },
                clear=True,
            ):
                self.assertEqual(state.credential("compatible", url, _fake_normalize), ("environment", key_a))
            # 4a. Conflict on enable flag -> deny
            with patch.dict(
                os.environ,
                {
                    "STA_AI_ENABLE_REAL": "1",
                    "P3_AI_ENABLE_REAL": "0",
                    "STA_AI_ALLOWED_BASE_URL": url,
                    "STA_COMPAT_API_KEY": key_a,
                },
                clear=True,
            ):
                self.assertEqual(state.credential("compatible", url, _fake_normalize), ("missing", None))
            # 4b. Conflict on allowed URL -> deny
            with patch.dict(
                os.environ,
                {
                    "STA_AI_ENABLE_REAL": "1",
                    "STA_AI_ALLOWED_BASE_URL": url,
                    "P3_AI_ALLOWED_BASE_URL": other_url,
                    "STA_COMPAT_API_KEY": key_a,
                },
                clear=True,
            ):
                self.assertEqual(state.credential("compatible", url, _fake_normalize), ("missing", None))
            # 4c. Conflict on API key -> deny
            with patch.dict(
                os.environ,
                {
                    "STA_AI_ENABLE_REAL": "1",
                    "STA_AI_ALLOWED_BASE_URL": url,
                    "STA_COMPAT_API_KEY": key_a,
                    "P3_COMPAT_API_KEY": key_b,
                },
                clear=True,
            ):
                self.assertEqual(state.credential("compatible", url, _fake_normalize), ("missing", None))
            # 5. Missing config -> default missing
            with patch.dict(os.environ, {}, clear=True):
                self.assertEqual(state.credential("compatible", url, _fake_normalize), ("missing", None))

    def test_legacy_state_root_path_preserved(self):
        with patch.dict(os.environ, {"LOCALAPPDATA": r"C:\SyntheticLocal"}, clear=True):
            self.assertEqual(model_storage.state_root(), Path(r"C:\SyntheticLocal") / "P3-Agent-Web")


if __name__ == "__main__":
    unittest.main()
