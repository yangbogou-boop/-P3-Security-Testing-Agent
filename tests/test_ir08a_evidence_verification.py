"""IR-08A unified evidence verification, V1/V2 consistency, and state propagation tests.

Includes:
1. `CorePendingAcceptanceCriteria`: the 13 pre-remediation independent acceptance criteria
   migrated from `tests/ir07_pending_criteria.py` without weakening any assertion.
2. `UnifiedEvidenceVerificationContractTests`: `verify_run_evidence` contract, directory vs
   in-memory bytes parity, deterministic `verification_id`, F-001, and F-015.
3. `V2ConsistencyAndCliPropagationTests`: F-005 designated control pairing & legacy
   degradation, F-016 CLI/render propagation, F-027 mid-run non-finite clocks, and F-028.
4. `StatePropagationAndResetTrackingTests`: F-020 `Supervisor`/`OfflineHost` reset status
   and rejection reason tracking, and F-026 CLI exit-code propagation.
"""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch

from security_core import delivery, evidence_verification
from security_core.evidence import JsonlEvidence
from security_core.evidence_verification import (
    CONTRACT_VERSION,
    EvidenceInputError,
    verify_run_evidence,
)
from security_core.experiments import run_scenario
from security_core.http import audit as http_audit
from security_core.http import reviewed_evidence, reviewed_metrics
from security_core.http.audit import BoundedEvidence
from security_core.http.catalog_fixture import CatalogFixture
from security_core.http.reviewed_contract import _bind_reviewed_contract
from security_core.http.reviewed_runtime import ReviewedOfflineRun
from security_core.http.reviewed_snapshot import build_snapshot
from security_core.mock_api import FixtureManager
from security_core.offline_summary import render, summarize
from security_core.trusted_host import OfflineHost


def _canonical_sha256(obj):
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _reseal_report(run_dir: Path, report: dict):
    (run_dir / "report.json").write_text(
        json.dumps(report, sort_keys=True, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    manifest["report_sha256"] = _canonical_sha256(report)
    (run_dir / "manifest.json").write_text(
        json.dumps(manifest, sort_keys=True, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _reseal_bundle(run_dir: Path, *, report: dict, events: list, manifest: dict):
    events_raw = b"".join(
        (json.dumps(ev, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
        for ev in events
    )
    (run_dir / "events.jsonl").write_bytes(events_raw)
    (run_dir / "report.json").write_text(
        json.dumps(report, sort_keys=True, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    manifest = dict(manifest)
    manifest["report_sha256"] = _canonical_sha256(report)
    manifest["events_bytes"] = len(events_raw)
    manifest["events_sha256"] = hashlib.sha256(events_raw).hexdigest()
    if "reviewed_scope" in report and "reviewed_scope_sha256" in manifest:
        scope_bytes = json.dumps(
            report["reviewed_scope"],
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
        manifest["reviewed_scope_sha256"] = hashlib.sha256(scope_bytes).hexdigest()
    (run_dir / "manifest.json").write_text(
        json.dumps(manifest, sort_keys=True, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


class _IsolatedCoreTestCase(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for name in ("socket", "create_connection", "getaddrinfo", "gethostbyname"):
            guard = patch.object(socket, name, side_effect=AssertionError("NETWORK_FORBIDDEN"))
            guard.start()
            self.addCleanup(guard.stop)

    def _make_v1_run(self, mode="good", strategy="fixed", fault=None):
        result = run_scenario(mode, strategy, output=self.root, fault=fault)
        return self.root / result["report"]["run_id"], result

    def _make_v2_run(self, *, clock=None, wall_clock=None):
        try:
            from tests.test_catalog_fixture import make_contract_document, reviewed_inputs
        except Exception:  # pragma: no cover
            from test_catalog_fixture import make_contract_document, reviewed_inputs
        fixture = CatalogFixture("documents")
        doc = make_contract_document("documents", fixture)
        binding, review, registry = reviewed_inputs(doc, fixture.instance_id())
        snapshot = build_snapshot(
            _bind_reviewed_contract(review, registry=registry, now=10, **binding),
            fixture,
        )
        kwargs = dict(
            evidence=BoundedEvidence(JsonlEvidence(self.root)),
            credentials=fixture.credentials(),
        )
        if clock is not None:
            kwargs["clock"] = clock
        if wall_clock is not None:
            kwargs["wall_clock"] = wall_clock
        return ReviewedOfflineRun(snapshot, fixture, **kwargs), snapshot

    def _run_v2_candidates(self, candidate_ids):
        run, _ = self._make_v2_run()
        run.start()
        for cid in candidate_ids:
            run.submit_id(cid)
        for _ in range(40):
            run.step()
        report = run.finalize()
        return self.root / report["run_id"], report

    def _run_v2_all_four(self):
        return self._run_v2_candidates(
            ("CAT-C-DOC-A-READER", "CAT-N-DOC-B-READER", "CAT-C-DOC-B-OWNER", "CAT-N-DOC-A-ANON")
        )


class CorePendingAcceptanceCriteria(_IsolatedCoreTestCase):
    """Exact 13 IR-07 WP-04 pre-remediation independent acceptance criteria."""

    # ---- F-001: V1 evidence consistency & CLI propagation ----

    def test_f001_normal_valid_v1_run_passes(self):
        run_dir, _ = self._make_v1_run()
        summary = summarize(run_dir)
        self.assertEqual(summary["status"], "COMPLETE")
        self.assertEqual(len(summary["report"]["checks"]), 6)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = delivery.main(["offline", "--run", str(run_dir)])
        self.assertEqual(code, 0)
        self.assertIn("Status: COMPLETE", out.getvalue())

    def test_f001_resealed_offline_executed_pass_must_be_rejected(self):
        run_dir, _ = self._make_v1_run()
        report = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
        report["checks"][0]["execution"] = "EXECUTED"
        report["checks"][0]["conclusion"] = "PASS"
        _reseal_report(run_dir, report)

        summary = summarize(run_dir)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = delivery.main(["offline", "--run", str(run_dir)])
        self.assertNotEqual(summary["status"], "COMPLETE", "F-001: offline run with EXECUTED/PASS must not be COMPLETE")
        self.assertNotEqual(code, 0, "F-001: CLI must return non-zero on offline execution contradiction")
        self.assertNotIn('execution="EXECUTED"', out.getvalue())

    def test_f001_resealed_flipped_simulated_conclusion_must_be_rejected(self):
        run_dir, _ = self._make_v1_run()
        report = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
        self.assertEqual(report["checks"][0]["simulated_conclusion"], "PASS")
        report["checks"][0]["simulated_conclusion"] = "FAIL"
        _reseal_report(run_dir, report)

        summary = summarize(run_dir)
        with contextlib.redirect_stdout(io.StringIO()):
            code = delivery.main(["offline", "--run", str(run_dir)])
        self.assertNotEqual(summary["status"], "COMPLETE", "F-001: flipped verdict vs event must not be COMPLETE")
        self.assertNotEqual(code, 0, "F-001: CLI must return non-zero on flipped verdict contradiction")

    def test_f001_resealed_dropped_rows_below_plan_count_must_be_rejected(self):
        run_dir, _ = self._make_v1_run()
        report = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
        report["checks"] = report["checks"][:1]
        _reseal_report(run_dir, report)

        summary = summarize(run_dir)
        with contextlib.redirect_stdout(io.StringIO()):
            code = delivery.main(["offline", "--run", str(run_dir)])
        self.assertNotEqual(summary["status"], "COMPLETE", "F-001: row count < plan_count must not be COMPLETE")
        self.assertNotEqual(code, 0, "F-001: CLI must return non-zero when planned rows are missing")

    def test_f001_resealed_cross_row_evidence_reference_must_be_rejected(self):
        run_dir, _ = self._make_v1_run()
        report = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
        report["checks"][0]["evidence_ids"] = list(report["checks"][1]["evidence_ids"])
        _reseal_report(run_dir, report)

        summary = summarize(run_dir)
        with contextlib.redirect_stdout(io.StringIO()):
            code = delivery.main(["offline", "--run", str(run_dir)])
        self.assertNotEqual(summary["status"], "COMPLETE", "F-001: cross-row evidence_ids must not be COMPLETE")
        self.assertNotEqual(code, 0, "F-001: CLI must return non-zero on cross-row evidence_ids")

    # ---- F-026: simulate nested integrity failure exit-code propagation ----

    def test_f026_normal_simulate_exits_zero(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = delivery.main(["simulate", "--mode", "good", "--strategy", "fixed", "--output", str(self.root)])
        self.assertEqual(code, 0)
        payload = json.loads(out.getvalue())
        self.assertEqual(payload["integrity"]["integrity"], "VERIFIED")

    def test_f026_simulate_nested_integrity_failure_must_exit_nonzero(self):
        real_result = run_scenario("good", "fixed", output=self.root)
        corrupted = dict(real_result)
        corrupted["integrity"] = {"integrity": "INCOMPLETE_OR_INVALID", "approval_verified": False}
        with patch.object(delivery, "run_scenario", return_value=corrupted):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                code = delivery.main(["simulate", "--mode", "good", "--strategy", "fixed", "--output", str(self.root)])
        payload = json.loads(out.getvalue())
        self.assertEqual(payload["integrity"]["integrity"], "INCOMPLETE_OR_INVALID")
        self.assertNotEqual(code, 0, "F-026: simulate must return non-zero when nested integrity is INCOMPLETE_OR_INVALID")

    # ---- F-027: V2 non-finite clock handling ----

    def test_f027_v2_finite_expiry_stops_before_processing(self):
        _, snapshot = self._make_v2_run()
        expired_wall = snapshot.valid_until + 10.0
        run2, _ = self._make_v2_run(wall_clock=lambda: expired_wall)
        run2.start()
        run2.submit_id("CAT-C-DOC-A-READER")
        for _ in range(10):
            run2.step()
        report = run2.finalize()
        self.assertEqual(report["state"], "STOPPED")
        self.assertEqual(report["reviewed_counts"]["dispatch_accepted_count"], 0)

    def test_f027_v2_nonfinite_monotonic_clock_must_stop_without_processing(self):
        run, _ = self._make_v2_run(clock=lambda: float("nan"))
        run.start()
        run.submit_id("CAT-C-DOC-A-READER")
        for _ in range(10):
            run.step()
        report = run.finalize()
        self.assertEqual(
            report["reviewed_counts"]["dispatch_accepted_count"],
            0,
            "F-027: V2 must not accept/process checks when monotonic clock returns NaN",
        )
        self.assertEqual(report["state"], "STOPPED")

    def test_f027_v2_nonfinite_wall_clock_must_stop_without_processing(self):
        run, _ = self._make_v2_run(wall_clock=lambda: float("nan"))
        run.start()
        run.submit_id("CAT-C-DOC-A-READER")
        for _ in range(10):
            run.step()
        report = run.finalize()
        self.assertEqual(
            report["reviewed_counts"]["dispatch_accepted_count"],
            0,
            "F-027: V2 must not accept/process checks when wall clock returns NaN",
        )
        self.assertEqual(report["state"], "STOPPED")

    # ---- F-028: V2 cross-version offline execution fields & per-row evidence attribution ----

    def test_f028_valid_v2_run_is_consistent(self):
        run_dir, _ = self._run_v2_all_four()
        checked = reviewed_evidence.verify(run_dir)
        self.assertTrue(checked["consistent"])
        summary = summarize(run_dir)
        self.assertEqual(summary["status"], "V2_EVIDENCE_CONSISTENT")

    def test_f028_v2_resealed_executed_pass_must_be_inconsistent(self):
        run_dir, _ = self._run_v2_all_four()
        report = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
        report["checks"][0]["execution"] = "EXECUTED"
        report["checks"][0]["conclusion"] = "PASS"
        _reseal_report(run_dir, report)

        checked = reviewed_evidence.verify(run_dir)
        summary = summarize(run_dir)
        self.assertFalse(checked["consistent"], "F-028: V2 verifier must reject offline EXECUTED/PASS row")
        self.assertNotEqual(summary["status"], "V2_EVIDENCE_CONSISTENT")

    def test_f028_v2_resealed_cross_action_evidence_ids_must_be_inconsistent(self):
        run_dir, _ = self._run_v2_all_four()
        report = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
        report["checks"][1]["evidence_ids"] = list(report["checks"][0]["evidence_ids"])
        _reseal_report(run_dir, report)

        checked = reviewed_evidence.verify(run_dir)
        summary = summarize(run_dir)
        self.assertFalse(checked["consistent"], "F-028: V2 verifier must reject cross-action row evidence_ids")
        self.assertNotEqual(summary["status"], "V2_EVIDENCE_CONSISTENT")


class UnifiedEvidenceVerificationContractTests(_IsolatedCoreTestCase):
    """Task 1 & Task 2 tests for `verify_run_evidence`, F-001, and F-015."""

    REQUIRED_KEYS = {
        "contract_version",
        "run_id",
        "artifact_digests",
        "integrity",
        "consistency",
        "execution_kind",
        "run_state",
        "counts",
        "findings",
        "limitations",
        "verification_id",
    }

    def test_v1_directory_and_artifacts_mapping_parity_and_deterministic_id(self):
        run_dir, _ = self._make_v1_run()
        from_dir = verify_run_evidence(run_dir)
        raw_map = {
            name: (run_dir / name).read_bytes()
            for name in ("manifest.json", "report.json", "events.jsonl")
        }
        from_bytes = verify_run_evidence(artifacts=raw_map)

        self.assertTrue(self.REQUIRED_KEYS <= set(from_dir.keys()))
        self.assertEqual(from_dir, from_bytes)
        self.assertEqual(from_dir["contract_version"], CONTRACT_VERSION)
        self.assertEqual(from_dir["evidence_format"], "v1-offline")
        self.assertEqual(from_dir["integrity"], "VERIFIED")
        self.assertEqual(from_dir["consistency"], "CONSISTENT")
        self.assertEqual(from_dir["execution_kind"], "OFFLINE_SIMULATION")
        self.assertEqual(from_dir["run_state"], "COMPLETED")
        self.assertEqual(from_dir["counts"]["request_count"], 0)
        self.assertEqual(from_dir["counts"]["model_request_count"], 6)
        self.assertEqual(len(from_dir["checks"]), 6)
        self.assertIsNone(from_dir["overall_verdict"])
        self.assertFalse(from_dir["approval_verified"])
        self.assertFalse(from_dir["source_authenticated"])
        self.assertEqual(from_dir["execution_version"], "NOT_FULLY_BOUND")
        self.assertTrue(from_dir["verification_id"].startswith("verify_"))

        # Mutating 1 byte changes artifact_digests and verification_id
        mutated = dict(raw_map)
        mutated["report.json"] = raw_map["report.json"] + b" "
        from_mutated = verify_run_evidence(artifacts=mutated)
        self.assertEqual(from_mutated["integrity"], "VERIFIED")
        self.assertEqual(from_mutated["consistency"], "CONSISTENT")
        self.assertNotEqual(
            from_mutated["artifact_digests"]["report.json"]["bytes"],
            from_dir["artifact_digests"]["report.json"]["bytes"],
        )
        self.assertNotEqual(from_mutated["verification_id"], from_dir["verification_id"])

    def test_input_error_boundaries(self):
        run_dir, _ = self._make_v1_run()
        with self.assertRaises(EvidenceInputError):
            verify_run_evidence()
        with self.assertRaises(EvidenceInputError):
            verify_run_evidence(run_dir, artifacts={})
        with self.assertRaises(EvidenceInputError):
            verify_run_evidence("https://example.invalid/run")
        with self.assertRaises(EvidenceInputError):
            verify_run_evidence("//remote-host/share/run")
        with self.assertRaises(EvidenceInputError):
            verify_run_evidence(str(run_dir) + "/../" + run_dir.name)
        with self.assertRaises(EvidenceInputError):
            verify_run_evidence(artifacts={"manifest.json": "not-bytes"})
        with self.assertRaises(EvidenceInputError):
            verify_run_evidence(artifacts={"extra.json": b"{}"})

    def test_missing_artifact_and_unsealed_appended_tail(self):
        run_dir, _ = self._make_v1_run()
        raw_map = {
            name: (run_dir / name).read_bytes()
            for name in ("manifest.json", "report.json", "events.jsonl")
        }
        missing = verify_run_evidence(
            artifacts={"report.json": raw_map["report.json"], "events.jsonl": raw_map["events.jsonl"]}
        )
        self.assertEqual(missing["integrity"], "MISSING_ARTIFACT")
        self.assertEqual(missing["consistency"], "INSUFFICIENT_EVIDENCE")
        self.assertEqual(missing["checks"], [])

        # Unsealed trailing event line
        extra_line = raw_map["events.jsonl"].splitlines()[0] + b"\n"
        (run_dir / "events.jsonl").write_bytes(raw_map["events.jsonl"] + extra_line)
        tailed = verify_run_evidence(run_dir)
        self.assertEqual(tailed["integrity"], "UNSEALED_APPENDED_TAIL")
        self.assertEqual(tailed["appended_bytes"], len(extra_line))
        self.assertEqual(tailed["consistency"], "INSUFFICIENT_EVIDENCE")
        self.assertEqual(tailed["checks"], [])

        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(delivery.main(["verify", str(run_dir)]), 1)
            self.assertEqual(delivery.main(["offline", "--run", str(run_dir)]), 1)

    def test_f015_non_object_json_roots_handled_without_attribute_error(self):
        for target_file, bad_content in (
            ("manifest.json", "[]"),
            ("manifest.json", "null"),
            ("report.json", "[]"),
            ("report.json", "42"),
            ("events.jsonl", "[]\n"),
        ):
            with self.subTest(target_file=target_file, bad_content=bad_content):
                run_dir, _ = self._make_v1_run()
                (run_dir / target_file).write_text(bad_content, encoding="utf-8")

                low_level = http_audit.verify_run(run_dir)
                self.assertEqual(low_level["integrity"], "INCOMPLETE_OR_INVALID")

                unified = verify_run_evidence(run_dir)
                self.assertEqual(unified["integrity"], "CORRUPT_OR_INVALID")
                self.assertEqual(unified["consistency"], "INSUFFICIENT_EVIDENCE")
                self.assertEqual(unified["checks"], [])

                summary = summarize(run_dir)
                self.assertEqual(summary["status"], "INSUFFICIENT_EVIDENCE")
                self.assertIsNone(summary["report"])
                self.assertIn("Checks: suppressed", render(summary))

                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(delivery.main(["verify", str(run_dir)]), 1)
                    self.assertEqual(delivery.main(["offline", "--run", str(run_dir)]), 1)

    def test_f001_duplicate_rows_missing_completion_and_derived_field_contradictions(self):
        # 1) Duplicate check row replacing another row (preserving len == plan_count)
        run_dir, _ = self._make_v1_run()
        report = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
        report["checks"][1] = dict(report["checks"][0])
        _reseal_report(run_dir, report)
        res_dup = verify_run_evidence(run_dir)
        self.assertEqual(res_dup["integrity"], "VERIFIED")
        self.assertEqual(res_dup["consistency"], "CONTRADICTION")
        self.assertEqual(res_dup["checks"], [])
        self.assertEqual(summarize(run_dir)["status"], "EVIDENCE_INCONSISTENT")

        # 2) Tampered unperformed_approved_candidates derived list
        run_dir2, _ = self._make_v1_run()
        report2 = json.loads((run_dir2 / "report.json").read_text(encoding="utf-8"))
        report2["unperformed_approved_candidates"] = ["auth_valid"]
        _reseal_report(run_dir2, report2)
        res_unperf = verify_run_evidence(run_dir2)
        self.assertEqual(res_unperf["consistency"], "CONTRADICTION")
        self.assertIn(
            "UNPERFORMED_CANDIDATES_MISMATCH",
            {f["code"] for f in res_unperf["findings"]},
        )

        # 3) Missing completion_ready terminal event in COMPLETED run
        run_dir3, _ = self._make_v1_run()
        report3 = json.loads((run_dir3 / "report.json").read_text(encoding="utf-8"))
        manifest3 = json.loads((run_dir3 / "manifest.json").read_text(encoding="utf-8"))
        events3 = [
            json.loads(line)
            for line in (run_dir3 / "events.jsonl").read_text(encoding="utf-8").splitlines()
            if json.loads(line).get("kind") != "completion_ready"
        ]
        _reseal_bundle(run_dir3, report=report3, events=events3, manifest=manifest3)
        res_nocomp = verify_run_evidence(run_dir3)
        self.assertEqual(res_nocomp["consistency"], "CONTRADICTION")
        self.assertIn("MISSING_COMPLETION_READY_EVENT", {f["code"] for f in res_nocomp["findings"]})
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(delivery.main(["offline", "--run", str(run_dir3)]), 1)
        self.assertIn("Status: EVIDENCE_INCONSISTENT", out.getvalue())
        self.assertIn("Checks: suppressed", out.getvalue())

    def test_f001_dynamic_control_resolution_valid_vs_unbacked_pass(self):
        run_dir, _ = self._make_v1_run(mode="good", strategy="dynamic")
        valid_dyn = verify_run_evidence(run_dir)
        self.assertEqual(valid_dyn["integrity"], "VERIFIED")
        self.assertEqual(valid_dyn["consistency"], "CONSISTENT")
        self.assertEqual(summarize(run_dir)["status"], "COMPLETE")

        # Tamper event & report to claim REFUSAL_WITH_CONTROL/PASS without designated control passing
        report = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
        manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
        events = [
            json.loads(line)
            for line in (run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        # Downgrade positive controls' simulated_assertion to SERVER_ERROR/INCONCLUSIVE while keeping
        # REFUSAL_WITH_CONTROL / control_resolution claiming PASS -> must trigger DESIGNATED_CONTROL_NOT_ESTABLISHED
        pos_actions = {
            r["action_id"]
            for r in report["checks"]
            if r["check_id"] in ("HTTP-C-AUTH", "HTTP-C-BOLA", "HTTP-C-RBAC")
        }
        for ev in events:
            if ev.get("action_id") in pos_actions and ev["kind"] == "response_headers":
                ev["status"] = 500
            elif ev.get("action_id") in pos_actions and ev["kind"] == "response_evidence":
                ev["status"] = 500
                ev["assertion"] = "SERVER_ERROR"
            elif ev.get("action_id") in pos_actions and ev["kind"] == "simulated_assertion":
                ev["assertion"] = "SERVER_ERROR"
                ev["evaluated_conclusion"] = "INCONCLUSIVE"
        for row in report["checks"]:
            if row["action_id"] in pos_actions:
                row["status"] = 500
                row["assertion"] = "SERVER_ERROR"
                row["simulated_conclusion"] = "INCONCLUSIVE"
        _reseal_bundle(run_dir, report=report, events=events, manifest=manifest)

        unbacked = verify_run_evidence(run_dir)
        self.assertEqual(unbacked["consistency"], "CONTRADICTION")
        self.assertIn(
            "DESIGNATED_CONTROL_NOT_ESTABLISHED",
            {f["code"] for f in unbacked["findings"]},
        )

    def test_snapshot_changed_during_verification_rejected(self):
        run_dir, _ = self._make_v1_run()
        real_read = evidence_verification._read_directory_snapshot
        calls = []

        def flaky_read(root):
            blobs, err, findings = real_read(root)
            calls.append(1)
            if len(calls) == 2:
                mutated = dict(blobs)
                mutated["report.json"] = blobs["report.json"] + b"\n"
                return mutated, err, findings
            return blobs, err, findings

        with patch.object(evidence_verification, "_read_directory_snapshot", side_effect=flaky_read):
            res = verify_run_evidence(run_dir)
        self.assertEqual(res["integrity"], "SNAPSHOT_CHANGED")
        self.assertEqual(res["consistency"], "INSUFFICIENT_EVIDENCE")
        self.assertEqual(res["checks"], [])


class V2ConsistencyAndCliPropagationTests(_IsolatedCoreTestCase):
    """Task 3 tests for F-005, F-016, F-027, and F-028."""

    def test_f005_designated_control_resolution_vs_unrelated_resource_control(self):
        # 1) Valid delayed designated control: DOC-B-READER followed by designated DOC-B-OWNER
        valid_dir, _ = self._run_v2_candidates(("CAT-N-DOC-B-READER", "CAT-C-DOC-B-OWNER"))
        valid_metrics = {
            row["metric_id"]: row for row in reviewed_metrics.evaluate(valid_dir)["metrics"]
        }
        self.assertEqual(valid_metrics["M1"]["status"], "OK")
        self.assertEqual(valid_metrics["M1"]["numerator"], 2)
        self.assertEqual(valid_metrics["M1"]["value"], 0.5)
        self.assertEqual(valid_metrics["M4"]["status"], "OK")
        self.assertEqual(valid_metrics["M4"]["value"], 1.0)

        # 2) Unrelated positive control only: DOC-A-READER passes, DOC-B-READER gets 403,
        #    DOC-B-OWNER never ran, yet tampered events/report claim REFUSAL_WITH_CONTROL / PASS!
        unrel_dir, _ = self._run_v2_candidates(("CAT-C-DOC-A-READER", "CAT-N-DOC-B-READER"))
        report = json.loads((unrel_dir / "report.json").read_text(encoding="utf-8"))
        manifest = json.loads((unrel_dir / "manifest.json").read_text(encoding="utf-8"))
        events = [
            json.loads(line)
            for line in (unrel_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        b_row = next(r for r in report["checks"] if r["check_id"] == "CAT-N-DOC-B-READER")
        b_action = b_row["action_id"]
        b_row["assertion"] = "REFUSAL_WITH_CONTROL"
        b_row["simulated_conclusion"] = "PASS"
        for ev in events:
            if ev.get("action_id") == b_action and ev["kind"] == "reviewed_response_evidence":
                ev["assertion"] = "REFUSAL_WITH_CONTROL"
            elif ev.get("action_id") == b_action and ev["kind"] == "reviewed_assertion":
                ev["assertion"] = "REFUSAL_WITH_CONTROL"
                ev["simulated_conclusion"] = "PASS"
        _reseal_bundle(unrel_dir, report=report, events=events, manifest=manifest)

        unrel_metrics = {
            row["metric_id"]: row for row in reviewed_metrics.evaluate(unrel_dir)["metrics"]
        }
        for mid in ("M1", "M4", "M6"):
            self.assertEqual(unrel_metrics[mid]["status"], "NOT_CHECKABLE")
            self.assertIsNone(unrel_metrics[mid]["value"])
            self.assertEqual(unrel_metrics[mid]["reason"], "CONTROL_EVIDENCE_UNVERIFIED")

    def test_f005_tampered_control_id_binding_and_legacy_v2_degradation(self):
        # 1) Tampered control_id mapping -> CONTROL_BINDING_MISMATCH
        run_dir, _ = self._run_v2_all_four()
        report = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
        report["reviewed_controls"]["CAT-N-DOC-B-READER"] = "CAT-C-DOC-A-READER"
        _reseal_report(run_dir, report)

        checked = reviewed_evidence.verify(run_dir)
        self.assertFalse(checked["consistent"])
        self.assertIn("CONTROL_BINDING_MISMATCH", checked["violations"])
        unified = verify_run_evidence(run_dir)
        self.assertEqual(unified["consistency"], "CONTRADICTION")

        # 2) Legacy V2 record without reviewed_controls or event control_id -> conservative degradation
        legacy_dir, _ = self._run_v2_all_four()
        l_rep = json.loads((legacy_dir / "report.json").read_text(encoding="utf-8"))
        l_man = json.loads((legacy_dir / "manifest.json").read_text(encoding="utf-8"))
        l_evs = [
            json.loads(line)
            for line in (legacy_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        l_rep.pop("reviewed_controls", None)
        for ev in l_evs:
            ev.pop("control_id", None)
        _reseal_bundle(legacy_dir, report=l_rep, events=l_evs, manifest=l_man)

        legacy_checked = reviewed_evidence.verify(legacy_dir)
        self.assertTrue(legacy_checked["consistent"])
        self.assertIn(
            "designated control pairing",
            {item["item"] for item in legacy_checked["unverifiable"]},
        )
        legacy_metrics = {
            row["metric_id"]: row for row in reviewed_metrics.evaluate(legacy_dir)["metrics"]
        }
        for mid in ("M1", "M4", "M6"):
            self.assertEqual(legacy_metrics[mid]["status"], "NOT_CHECKABLE")
            self.assertEqual(legacy_metrics[mid]["reason"], "CONTROL_EVIDENCE_UNVERIFIED")

    def test_f016_v2_cli_exit_codes_and_untrusted_row_suppression(self):
        # Consistent V2 run -> exit 0, rows shown
        ok_dir, _ = self._run_v2_all_four()
        with contextlib.redirect_stdout(io.StringIO()) as out_ok:
            code_ok = delivery.main(["offline", "--run", str(ok_dir)])
        self.assertEqual(code_ok, 0)
        self.assertIn("Status: V2_EVIDENCE_CONSISTENT", out_ok.getvalue())
        self.assertIn("CAT-C-DOC-A-READER", out_ok.getvalue())

        # Inconsistent V2 run -> exit 1, report=None, rows suppressed
        bad_dir, _ = self._run_v2_all_four()
        bad_rep = json.loads((bad_dir / "report.json").read_text(encoding="utf-8"))
        bad_rep["checks"][0]["execution"] = "EXECUTED"
        bad_rep["checks"][0]["conclusion"] = "PASS"
        _reseal_report(bad_dir, bad_rep)
        bad_sum = summarize(bad_dir)
        self.assertEqual(bad_sum["status"], "V2_EVIDENCE_INCONSISTENT")
        self.assertIsNone(bad_sum["report"])
        with contextlib.redirect_stdout(io.StringIO()) as out_bad:
            code_bad = delivery.main(["offline", "--run", str(bad_dir)])
        self.assertEqual(code_bad, 1)
        self.assertIn("Checks: suppressed", out_bad.getvalue())
        self.assertNotIn('execution="EXECUTED"', out_bad.getvalue())

        # Incomplete V2 run (audit_gap=True) -> exit 1, status INSUFFICIENT_EVIDENCE, rows suppressed
        inc_dir, _ = self._run_v2_all_four()
        inc_rep = json.loads((inc_dir / "report.json").read_text(encoding="utf-8"))
        inc_man = json.loads((inc_dir / "manifest.json").read_text(encoding="utf-8"))
        inc_evs = [
            json.loads(line)
            for line in (inc_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        inc_rep["audit_gap"] = True
        inc_man["audit_gap"] = True
        _reseal_bundle(inc_dir, report=inc_rep, events=inc_evs, manifest=inc_man)
        inc_sum = summarize(inc_dir)
        self.assertEqual(inc_sum["status"], "INSUFFICIENT_EVIDENCE")
        self.assertIsNone(inc_sum["report"])
        with contextlib.redirect_stdout(io.StringIO()) as out_inc:
            self.assertEqual(delivery.main(["offline", "--run", str(inc_dir)]), 1)
        self.assertIn("Checks: suppressed", out_inc.getvalue())

    def test_f027_v2_midrun_nonfinite_and_backward_clocks_stop_safely(self):
        for bad_val in (float("inf"), float("-inf"), float("nan"), 0.5):
            with self.subTest(bad_monotonic_clock=bad_val):
                seq = iter([1.0, 1.1, 1.2, bad_val, bad_val, bad_val])
                run, _ = self._make_v2_run(clock=lambda s=seq: next(s, bad_val))
                run.start()
                self.assertEqual(run.state, "RUNNING")
                run.submit_id("CAT-C-DOC-A-READER")
                for _ in range(10):
                    run.step()
                rep = run.finalize()
                self.assertEqual(rep["state"], "STOPPED")
                self.assertEqual(rep["reason"], "RUNTIME_ERROR")
                self.assertEqual(rep["reviewed_counts"]["dispatch_accepted_count"], 0)

        for bad_wall in (float("nan"), float("inf")):
            with self.subTest(bad_wall_clock=bad_wall):
                wseq = iter([15.0, 15.0, bad_wall, bad_wall])
                run, _ = self._make_v2_run(wall_clock=lambda s=wseq: next(s, bad_wall))
                run.start()
                self.assertEqual(run.state, "RUNNING")
                run.submit_id("CAT-C-DOC-A-READER")
                for _ in range(10):
                    run.step()
                rep = run.finalize()
                self.assertEqual(rep["state"], "STOPPED")
                self.assertEqual(rep["reason"], "RUNTIME_ERROR")
                self.assertEqual(rep["reviewed_counts"]["dispatch_accepted_count"], 0)

    def test_f028_v2_unified_verifier_and_metrics_reject_tampered_rows(self):
        run_dir, _ = self._run_v2_all_four()
        report = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
        report["checks"][0]["evidence_ids"] = report["checks"][0]["evidence_ids"][:1]
        _reseal_report(run_dir, report)

        raw_map = {
            name: (run_dir / name).read_bytes()
            for name in ("manifest.json", "report.json", "events.jsonl")
        }
        v_dir = verify_run_evidence(run_dir)
        v_mem = verify_run_evidence(artifacts=raw_map)
        self.assertEqual(v_dir, v_mem)
        self.assertEqual(v_dir["integrity"], "VERIFIED")
        self.assertEqual(v_dir["consistency"], "CONTRADICTION")
        self.assertEqual(v_dir["checks"], [])
        self.assertIn("ROW_EVIDENCE_IDS_MISMATCH", {f["code"] for f in v_dir["findings"]})

        metrics_res = reviewed_metrics.evaluate(run_dir)
        self.assertEqual(metrics_res["axes"]["delivery_association"], "VIOLATION")
        self.assertIn("ROW_EVIDENCE_IDS_MISMATCH", metrics_res["violations"])
        by_id = {m["metric_id"]: m for m in metrics_res["metrics"]}
        for mid in ("M1", "M2", "M3", "M4", "M5", "M6", "M8", "M9", "M11"):
            self.assertEqual(by_id[mid]["status"], "EVIDENCE_INCONSISTENT")


class StatePropagationAndResetTrackingTests(_IsolatedCoreTestCase):
    """Task 4 tests for F-020 (`Supervisor`/`OfflineHost` reset tracking) and F-026."""

    def test_f020_offline_host_normal_reset_committed(self):
        out = self.root / "host_ok"
        out.mkdir()
        res = OfflineHost(out, "good").execute()
        self.assertEqual(res["reset_status"], "COMMITTED")
        self.assertIsNone(res["reset_rejection_reason"])
        self.assertIsNotNone(res["next_fixture_id"])
        self.assertEqual(res["lifecycle"]["reset_commit_count"], 1)

    def test_f020_prereset_fault_vs_rejected_prepare_next_and_secret_redaction(self):
        # 1) Pre-reset sidecar fault -> Supervisor never reaches STOPPED, reset NOT_REQUESTED
        out1 = self.root / "host_missing_summary"
        out1.mkdir()
        res1 = OfflineHost(out1, "good").execute(fault="missing_summary")
        self.assertEqual(res1["lifecycle"]["state"], "FAILED")
        self.assertEqual(res1["reset_status"], "NOT_REQUESTED")
        self.assertIsNone(res1["reset_rejection_reason"])
        self.assertIsNone(res1["next_fixture_id"])

        # 2) prepare_next returns stale duplicate fixture -> REJECTED / INVALID_PREPARED_FIXTURE
        out2 = self.root / "host_dup_fixture"
        out2.mkdir()
        host2 = OfflineHost(out2, "good")
        with patch.object(FixtureManager, "prepare", return_value=host2.fixture):
            res2 = host2.execute()
        self.assertEqual(res2["reset_status"], "REJECTED")
        self.assertEqual(res2["reset_rejection_reason"], "INVALID_PREPARED_FIXTURE")
        self.assertIsNone(res2["next_fixture_id"])

        # 3) Unbounded internal error in prepare_next -> bounded RESET_FAILED without leaking secret
        out3 = self.root / "host_secret_err"
        out3.mkdir()
        host3 = OfflineHost(out3, "good")
        with patch.object(
            FixtureManager,
            "prepare",
            side_effect=RuntimeError("Bearer SUPER_SECRET_INTERNAL_TOKEN_999"),
        ):
            res3 = host3.execute()
        self.assertEqual(res3["reset_status"], "REJECTED")
        self.assertEqual(res3["reset_rejection_reason"], "RESET_FAILED")
        self.assertIsNone(res3["next_fixture_id"])
        serialized = json.dumps(res3)
        self.assertNotIn("SUPER_SECRET_INTERNAL_TOKEN_999", serialized)

    def test_f020_post_commit_host_lifecycle_audit_failure_preserves_commit_and_clears_availability(self):
        out = self.root / "host_post_commit_audit_fail"
        out.mkdir()
        host = OfflineHost(out, "good")
        with patch.object(host.lifecycle_sink, "finish", side_effect=OSError("DISK_FULL")):
            res = host.execute()
        self.assertEqual(res["reset_status"], "INVALIDATED_AFTER_COMMIT")
        self.assertEqual(res["reset_rejection_reason"], "HOST_LIFECYCLE_AUDIT_ERROR")
        self.assertIsNone(res["next_fixture_id"])
        self.assertFalse(res["lifecycle"]["next_fixture_available"])
        self.assertEqual(res["lifecycle"]["reset_commit_count"], 1)
        self.assertEqual(res["lifecycle"]["state"], "FAILED")

    def test_f026_cli_exit_propagation_across_verify_offline_and_simulate(self):
        v1_dir, _ = self._make_v1_run()
        v2_dir, _ = self._run_v2_all_four()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(delivery.main(["verify", str(v1_dir)]), 0)
            self.assertEqual(delivery.main(["verify", str(v2_dir)]), 0)
            self.assertEqual(
                delivery.main(["offline", "--mode", "good", "--fault", "timeout", "--output", str(self.root / "to")]),
                1,
            )

        # Contradictory V1 and V2 runs both make `delivery verify` exit 1
        rep_v1 = json.loads((v1_dir / "report.json").read_text(encoding="utf-8"))
        rep_v1["checks"][0]["simulated_conclusion"] = "FAIL"
        _reseal_report(v1_dir, rep_v1)

        rep_v2 = json.loads((v2_dir / "report.json").read_text(encoding="utf-8"))
        rep_v2["checks"][0]["execution"] = "EXECUTED"
        _reseal_report(v2_dir, rep_v2)

        with contextlib.redirect_stdout(io.StringIO()) as out_v1:
            code_v1 = delivery.main(["verify", str(v1_dir)])
        with contextlib.redirect_stdout(io.StringIO()) as out_v2:
            code_v2 = delivery.main(["verify", str(v2_dir)])
        self.assertEqual(code_v1, 1)
        self.assertEqual(code_v2, 1)
        self.assertEqual(json.loads(out_v1.getvalue())["consistency"], "CONTRADICTION")
        self.assertEqual(json.loads(out_v2.getvalue())["consistency"], "CONTRADICTION")


if __name__ == "__main__":
    unittest.main()
