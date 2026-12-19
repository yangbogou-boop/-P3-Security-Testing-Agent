"""Independent frozen counterexamples for IR-09D-A-R1 (IR-F-008: S05 & S10b).

Strict scope:
- Does NOT modify tests/test_ir09d_experiment_audit.py (CE-D01..CE-D14 remain frozen).
- Uses zero subprocesses and zero network sockets so it runs cleanly under
  tools/verify_offline.py audit hooks as well as standalone unittest.
- Reproduces two confirmed verification gaps in verify_execution_binding():
  * S05: Recorded git_commit SHA mismatches live repo_root HEAD while
         source_manifest_sha256 is unchanged.
  * S10b: execution_binding.json contradicts report.json.execution_version
          or manifest.json.execution_version while artifact byte/SHA-256
          digests still match on disk.
"""
import copy
import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch

from security_core import execution_binding as eb
from security_core.experiments import run_scenario

REPO_ROOT = Path(__file__).resolve().parents[1]
FAKE_CLEAN_SHA = "449453633f041234567890abcdef1234567890ab"
TAMPERED_SHA = "0" * 40


def _clean_git_meta(sha=FAKE_CLEAN_SHA, dirty=False):
    return dict(
        git_commit=sha,
        git_branch="main",
        git_dirty=dirty,
        git_status_short=[" M src/security_core/experiments.py"] if dirty else [],
        git_error=None,
    )


class VersionBindingCounterexampleTests(unittest.TestCase):
    def setUp(self):
        eb._COMPACT_META_CACHE.clear()
        self.addCleanup(eb._COMPACT_META_CACHE.clear)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.out = Path(self.temp.name)
        for name in ("socket", "create_connection", "getaddrinfo", "gethostbyname"):
            guard = patch.object(socket, name, side_effect=AssertionError("NETWORK_FORBIDDEN"))
            guard.start()
            self.addCleanup(guard.stop)

    def _run_with_clean_git(self, sha=FAKE_CLEAN_SHA):
        eb._COMPACT_META_CACHE.clear()
        with patch.object(eb, "collect_git_metadata", return_value=_clean_git_meta(sha=sha, dirty=False)):
            res = run_scenario("auth", "fixed", output=self.out, write_binding=True)
        run_dir = self.out / res["report"]["run_id"]
        binding = json.loads((run_dir / eb.BINDING_FILENAME).read_text(encoding="utf-8"))
        return res, run_dir, binding

    def test_s05_positive_control_clean_head_and_consistent_artifacts_pass(self):
        _, run_dir, binding = self._run_with_clean_git(FAKE_CLEAN_SHA)
        with patch.object(eb, "collect_git_metadata", return_value=_clean_git_meta(sha=FAKE_CLEAN_SHA, dirty=False)):
            verdict = eb.verify_execution_binding(binding, repo_root=REPO_ROOT, run_dir=run_dir)
        self.assertEqual(verdict["status"], "VALID_CLEAN_HEAD")
        self.assertEqual(verdict["binding_status"], "BOUND_CLEAN_HEAD")
        self.assertEqual(verdict["issues"], [])

    def test_s05_recorded_git_commit_sha_mismatch_against_live_repo_rejected(self):
        """S05: Tampering git_commit while keeping source_manifest_sha256 intact MUST be rejected."""
        _, run_dir, binding = self._run_with_clean_git(FAKE_CLEAN_SHA)
        tampered = copy.deepcopy(binding)
        tampered["git_commit"] = TAMPERED_SHA

        with patch.object(eb, "collect_git_metadata", return_value=_clean_git_meta(sha=FAKE_CLEAN_SHA, dirty=False)):
            verdict = eb.verify_execution_binding(tampered, repo_root=REPO_ROOT, run_dir=run_dir)

        self.assertEqual(verdict["status"], "MISMATCH")
        self.assertEqual(verdict["binding_status"], "NOT_FULLY_BOUND")
        self.assertTrue(verdict["issues"], "Expected non-empty issues for live HEAD SHA mismatch")

    def test_s10b_binding_contradicting_report_execution_version_rejected(self):
        """S10b-1: Contradiction between execution_binding.json and report.json.execution_version MUST fail."""
        eb._COMPACT_META_CACHE.clear()
        # Generate a run whose on-disk report.json/manifest.json record NOT_FULLY_BOUND (no git commit)
        no_git = dict(git_commit=None, git_branch=None, git_dirty=None, git_status_short=None, git_error="NO_GIT")
        with patch.object(eb, "collect_git_metadata", return_value=no_git):
            res = run_scenario("auth", "fixed", output=self.out, write_binding=False)
        run_dir = self.out / res["report"]["run_id"]

        # Fabricate a clean-HEAD binding sidecar whose artifact byte/SHA-256 digests match disk,
        # but whose binding_status/git_commit contradict report.json.execution_version.
        with patch.object(eb, "collect_git_metadata", return_value=_clean_git_meta(sha=FAKE_CLEAN_SHA, dirty=False)):
            contradicting_binding = eb.capture_execution_binding(
                repo_root=REPO_ROOT,
                config={"contract_version": "p3-http-v1", "k": "v"},
                run_id=res["report"]["run_id"],
                run_dir=run_dir,
            )
            verdict = eb.verify_execution_binding(contradicting_binding, repo_root=REPO_ROOT, run_dir=run_dir)

        self.assertEqual(verdict["status"], "MISMATCH")
        self.assertEqual(verdict["binding_status"], "NOT_FULLY_BOUND")
        self.assertTrue(verdict["issues"], "Expected non-empty issues for binding vs report contradiction")

    def test_s10b_binding_contradicting_manifest_execution_version_rejected(self):
        """S10b-2: Contradiction between execution_binding.json and manifest.json.execution_version MUST fail."""
        _, run_dir, binding = self._run_with_clean_git(FAKE_CLEAN_SHA)

        # Mutate manifest.json.execution_version.git_commit and re-seal artifact digests in binding
        manifest_path = run_dir / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["execution_version"]["git_commit"] = TAMPERED_SHA
        manifest_path.write_text(json.dumps(manifest, sort_keys=True, ensure_ascii=False), encoding="utf-8")

        resealed_binding = copy.deepcopy(binding)
        resealed_binding["artifacts"] = eb.collect_artifact_digests(run_dir)

        with patch.object(eb, "collect_git_metadata", return_value=_clean_git_meta(sha=FAKE_CLEAN_SHA, dirty=False)):
            verdict = eb.verify_execution_binding(resealed_binding, repo_root=REPO_ROOT, run_dir=run_dir)

        self.assertEqual(verdict["status"], "MISMATCH")
        self.assertEqual(verdict["binding_status"], "NOT_FULLY_BOUND")
        self.assertTrue(verdict["issues"], "Expected non-empty issues for binding vs manifest contradiction")

    def test_s10b_historical_without_execution_version_remains_not_fully_bound(self):
        """Historical/offline compatibility: absent execution_version must never upgrade to BOUND_CLEAN_HEAD."""
        _, run_dir, binding = self._run_with_clean_git(FAKE_CLEAN_SHA)
        for fname in ("manifest.json", "report.json"):
            fpath = run_dir / fname
            doc = json.loads(fpath.read_text(encoding="utf-8"))
            doc.pop("execution_version", None)
            fpath.write_text(json.dumps(doc, sort_keys=True, ensure_ascii=False), encoding="utf-8")

        historical_binding = copy.deepcopy(binding)
        historical_binding["git_commit"] = None
        historical_binding["git_dirty"] = None
        historical_binding["binding_status"] = "NOT_FULLY_BOUND"
        historical_binding["artifacts"] = eb.collect_artifact_digests(run_dir)

        verdict = eb.verify_execution_binding(historical_binding, run_dir=run_dir)
        self.assertEqual(verdict["binding_status"], "NOT_FULLY_BOUND")


if __name__ == "__main__":
    unittest.main()
