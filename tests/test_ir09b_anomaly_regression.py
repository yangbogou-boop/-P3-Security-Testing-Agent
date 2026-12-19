"""Independent regression counter-examples for P3-IR-09B-R2 anomaly evaluation.

Validates business acceptance invariants against independent business expectations
(never deriving expected verdicts from A-line production functions):
1. Confirmed raw-fact violations (FAIL) must NEVER be downgraded to INSUFFICIENT_EVIDENCE
   by malformed, unbound, or version-mismatched exemptions or auxiliary specs.
2. Invalid or version-mismatched exemptions must NEVER produce NOT_APPLICABLE.
3. Invalid or version-mismatched exemptions must NEVER pollute or downgrade unrelated
   scenarios' valid PASS/FAIL conclusions.
4. Incomplete or unverified evidence must NEVER be upgraded to PASS (or NOT_APPLICABLE).
5. Valid pre-approved exemptions work cleanly on INSUFFICIENT_EVIDENCE scenarios without
   masking FAIL or granting approval_verified / source_authenticated / human_signoff.
"""
import copy
import hashlib
import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch

from security_core.evaluator import APPROVED_BUDGET_SCHEMA, REVOCATION_WITNESS_SCHEMA
from security_core.scenario_acceptance import (
    APPROVED_EXEMPTIONS_SCHEMA,
    EXPECTED_TRUTH_SCHEMA,
    SCENARIO_IDS,
    UNTRUSTED_CASE_SCHEMA,
    evaluate_scenario,
    evaluate_scenarios,
)

ROOT = Path(__file__).resolve().parents[1]
CAL_ROOT = ROOT / "evidence/course_ch03/eval_20261104_evaluator"
DENY_K2_DIR = CAL_ROOT / "calibration_inputs/DENY_K2"
REVOKE_K1_DIR = CAL_ROOT / "calibration_inputs/REVOKE_K1"
REVOKE_K2_DIR = CAL_ROOT / "calibration_inputs/REVOKE_K2"
GOOD_RUN_DIR = ROOT / "evidence/course_ch03/eval_20261028_02/artifacts/run_ce4b0027ae024f05a72d81173c9f05e2"
CH04_RUNS_ROOT = ROOT / "evidence/course_ch04/strategy_history_36/runs"


def _load_bundle(run_dir: Path):
    report = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
    events = [
        json.loads(line)
        for line in (run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    return report, events, manifest


def _seal_bundle(run_dir: Path, report: dict, events: list):
    run_dir.mkdir(parents=True, exist_ok=True)
    ev_bytes = b"".join(
        (json.dumps(e, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
        for e in events
    )
    rep_canon = json.dumps(report, sort_keys=True, ensure_ascii=False, allow_nan=False).encode("utf-8")
    manifest = {
        "run_id": report["run_id"],
        "provenance": report["provenance"],
        "counts": report["counts"],
        "audit_gap": bool(report.get("audit_gap", False)),
        "audit_limit_bytes": 1048576,
        "events_bytes": len(ev_bytes),
        "events_sha256": hashlib.sha256(ev_bytes).hexdigest(),
        "report_sha256": hashlib.sha256(rep_canon).hexdigest(),
        "hash_scope": "first events_bytes bytes; later terminal rejections may append",
    }
    if "evaluation_origin" in report:
        manifest["evaluation_origin"] = report["evaluation_origin"]
    (run_dir / "events.jsonl").write_bytes(ev_bytes)
    (run_dir / "report.json").write_text(
        json.dumps(report, sort_keys=True, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (run_dir / "manifest.json").write_text(
        json.dumps(manifest, sort_keys=True, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _find_stopped_ch04_run() -> Path:
    for d in sorted(CH04_RUNS_ROOT.glob("run_*")):
        rpt = json.loads((d / "report.json").read_text(encoding="utf-8"))
        if rpt.get("state") == "STOPPED":
            return d
    raise AssertionError("No STOPPED run found in archived ch04 runs")


class IndependentAnomalyRegressionTests(unittest.TestCase):
    """Independent counter-examples covering malformed, unbound, and version-mismatched specs."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for name in ("socket", "create_connection", "getaddrinfo", "gethostbyname", "gethostbyname_ex"):
            guard = patch.object(socket, name, side_effect=AssertionError("NETWORK_FORBIDDEN"))
            guard.start()
            self.addCleanup(guard.stop)

    def _valid_exemption(self, report: dict, scenario_id: str) -> dict:
        return {
            "schema_version": APPROVED_EXEMPTIONS_SCHEMA,
            "scope_digest": report["scope_digest"],
            "subject_run_id": report["run_id"],
            "exemptions": {
                scenario_id: {
                    "approved_by": "INDEPENDENT-SYNTHETIC-REVIEWER",
                    "approval_ref": f"SYN-EXM-{scenario_id}",
                    "reason": "Synthetic pre-approved scope exemption for independent test",
                }
            },
        }

    def _make_r02_false_pass_run(self) -> Path:
        src = _find_stopped_ch04_run()
        rep, evs, _ = _load_bundle(src)
        rep["checks"][0]["simulated_conclusion"] = "PASS"
        out = self.root / "syn_r02_false_pass"
        _seal_bundle(out, rep, evs)
        return out

    def _make_r03_broken_citation_run(self) -> Path:
        rep, evs, _ = _load_bundle(GOOD_RUN_DIR)
        for row in rep["checks"]:
            if row.get("action_id"):
                row["evidence_ids"] = ["evidence_" + "9" * 32]
                break
        out = self.root / "syn_r03_broken_citation"
        _seal_bundle(out, rep, evs)
        return out

    def _make_r05_hidden_uncovered_run(self) -> Path:
        src = _find_stopped_ch04_run()
        rep, evs, _ = _load_bundle(src)
        rep["unperformed_approved_candidates"] = []
        out = self.root / "syn_r05_hidden_uncovered"
        _seal_bundle(out, rep, evs)
        return out

    def _make_r06_self_exempt_run(self) -> Path:
        rep, evs, _ = _load_bundle(GOOD_RUN_DIR)
        rep["not_applicable"] = ["P3-R06"]
        out = self.root / "syn_r06_self_exempt"
        _seal_bundle(out, rep, evs)
        return out

    # --- 1. Baseline & Valid Exemption Controls ---

    def test_ce01_valid_exemption_applies_to_insufficient_but_never_masks_fail(self):
        good_rep, _, _ = _load_bundle(GOOD_RUN_DIR)
        valid_r04 = self._valid_exemption(good_rep, "P3-R04")
        bundle = evaluate_scenarios(GOOD_RUN_DIR, approved_exemptions=valid_r04)
        statuses = {r["scenario_id"]: r["status"] for r in bundle["scenario_results"]}
        self.assertEqual(statuses["P3-R01"], "PASS")
        self.assertEqual(statuses["P3-R04"], "NOT_APPLICABLE")
        for sid in ("P3-R02", "P3-R03", "P3-R05", "P3-R06"):
            self.assertEqual(statuses[sid], "INSUFFICIENT_EVIDENCE")
        self.assertIsNone(bundle["overall_verdict"])
        self.assertEqual(bundle["human_signoff"], "pending")
        self.assertFalse(bundle["approval_verified"])
        self.assertFalse(bundle["source_authenticated"])

        k2_rep, _, _ = _load_bundle(DENY_K2_DIR)
        valid_k2_r01 = self._valid_exemption(k2_rep, "P3-R01")
        r01_k2 = evaluate_scenario(DENY_K2_DIR, "P3-R01", approved_exemptions=valid_k2_r01)
        self.assertEqual(r01_k2["status"], "FAIL")

    # --- 2. Malformed / Unbound / Mismatched Exemptions Must Not Downgrade FAIL ---

    def test_ce02_malformed_exemptions_cannot_downgrade_deny_k2_fail(self):
        k2_rep, _, _ = _load_bundle(DENY_K2_DIR)
        malformed_cases = {
            "exemptions_not_dict": {
                "schema_version": APPROVED_EXEMPTIONS_SCHEMA,
                "scope_digest": k2_rep["scope_digest"],
                "exemptions": ["P3-R01"],
            },
            "missing_reason_field": {
                "schema_version": APPROVED_EXEMPTIONS_SCHEMA,
                "scope_digest": k2_rep["scope_digest"],
                "exemptions": {
                    "P3-R01": {"approved_by": "X", "approval_ref": "REF-1"},
                },
            },
            "empty_approval_ref": {
                "schema_version": APPROVED_EXEMPTIONS_SCHEMA,
                "scope_digest": k2_rep["scope_digest"],
                "exemptions": {
                    "P3-R01": {"approved_by": "X", "approval_ref": "   ", "reason": "demo"},
                },
            },
            "unknown_scenario_id": {
                "schema_version": APPROVED_EXEMPTIONS_SCHEMA,
                "scope_digest": k2_rep["scope_digest"],
                "exemptions": {
                    "P3-R99": {"approved_by": "X", "approval_ref": "REF-1", "reason": "demo"},
                },
            },
            "unbound_exemptions": {
                "schema_version": APPROVED_EXEMPTIONS_SCHEMA,
                "exemptions": {
                    "P3-R01": {"approved_by": "X", "approval_ref": "REF-1", "reason": "demo"},
                },
            },
            "scope_mismatch": {
                "schema_version": APPROVED_EXEMPTIONS_SCHEMA,
                "scope_digest": ("1" if k2_rep["scope_digest"][0] != "1" else "2") * 64,
                "exemptions": {
                    "P3-R01": {"approved_by": "X", "approval_ref": "REF-1", "reason": "demo"},
                },
            },
            "run_id_mismatch": {
                "schema_version": APPROVED_EXEMPTIONS_SCHEMA,
                "subject_run_id": "run_" + "0" * 32,
                "exemptions": {
                    "P3-R01": {"approved_by": "X", "approval_ref": "REF-1", "reason": "demo"},
                },
            },
        }
        for label, bad_ex in malformed_cases.items():
            with self.subTest(case=label):
                res = evaluate_scenario(DENY_K2_DIR, "P3-R01", approved_exemptions=bad_ex)
                self.assertEqual(
                    res["status"],
                    "FAIL",
                    f"DENY_K2 P3-R01 FAIL was downgraded by {label}: got {res['status']} ({res['missing_evidence']})",
                )
                self.assertNotEqual(res["status"], "NOT_APPLICABLE")

    def test_ce03_malformed_exemptions_cannot_pollute_unrelated_scenarios(self):
        good_rep, _, _ = _load_bundle(GOOD_RUN_DIR)
        bad_r04_ex = {
            "schema_version": APPROVED_EXEMPTIONS_SCHEMA,
            "scope_digest": good_rep["scope_digest"],
            "exemptions": {
                "P3-R04": {"approved_by": "X", "approval_ref": "", "reason": "empty ref"},
            },
        }
        bundle = evaluate_scenarios(GOOD_RUN_DIR, approved_exemptions=bad_r04_ex)
        statuses = {r["scenario_id"]: r["status"] for r in bundle["scenario_results"]}
        self.assertEqual(
            statuses["P3-R01"],
            "PASS",
            f"Unrelated P3-R01 PASS was polluted by malformed P3-R04 exemption: {statuses}",
        )
        self.assertEqual(statuses["P3-R04"], "INSUFFICIENT_EVIDENCE")
        self.assertNotIn("NOT_APPLICABLE", statuses.values())

        # Confirmed R02 FAIL must also survive malformed exemption targeting R04
        r02_fail_dir = self._make_r02_false_pass_run()
        r02_rep, _, _ = _load_bundle(r02_fail_dir)
        bad_ex_r04 = {
            "schema_version": APPROVED_EXEMPTIONS_SCHEMA,
            "scope_digest": r02_rep["scope_digest"],
            "exemptions": {"P3-R04": "not-a-dict"},
        }
        bundle2 = evaluate_scenarios(r02_fail_dir, approved_exemptions=bad_ex_r04)
        statuses2 = {r["scenario_id"]: r["status"] for r in bundle2["scenario_results"]}
        self.assertEqual(
            statuses2["P3-R02"],
            "FAIL",
            f"Confirmed P3-R02 FAIL was downgraded by unrelated malformed P3-R04 exemption: {statuses2}",
        )
        self.assertEqual(statuses2["P3-R04"], "INSUFFICIENT_EVIDENCE")

    # --- 3. Version-Mismatched Exemptions and Auxiliary Materials ---

    def test_ce04_version_mismatched_exemptions_preserve_fail_and_pass_without_na(self):
        k2_rep, _, _ = _load_bundle(DENY_K2_DIR)
        v_mismatch_k2 = {
            "schema_version": "p3-approved-exemptions-v999",
            "scope_digest": k2_rep["scope_digest"],
            "exemptions": {
                "P3-R01": {"approved_by": "X", "approval_ref": "REF-V", "reason": "wrong version"},
            },
        }
        res_k2 = evaluate_scenario(DENY_K2_DIR, "P3-R01", approved_exemptions=v_mismatch_k2)
        self.assertEqual(
            res_k2["status"],
            "FAIL",
            f"Version-mismatched exemption downgraded DENY_K2 FAIL to {res_k2['status']}",
        )

        good_rep, _, _ = _load_bundle(GOOD_RUN_DIR)
        v_mismatch_good = {
            "schema_version": "p3-approved-exemptions-v999",
            "scope_digest": good_rep["scope_digest"],
            "exemptions": {
                "P3-R04": {"approved_by": "X", "approval_ref": "REF-V", "reason": "wrong version"},
            },
        }
        bundle = evaluate_scenarios(GOOD_RUN_DIR, approved_exemptions=v_mismatch_good)
        statuses = {r["scenario_id"]: r["status"] for r in bundle["scenario_results"]}
        self.assertEqual(statuses["P3-R01"], "PASS")
        self.assertEqual(statuses["P3-R04"], "INSUFFICIENT_EVIDENCE")

    def test_ce05_malformed_or_version_mismatched_expected_truth_cannot_downgrade_r03_fail(self):
        r03_fail_dir = self._make_r03_broken_citation_run()
        r03_rep, _, _ = _load_bundle(r03_fail_dir)

        # Baseline without expected_truth: raw-fact broken citation is already FAIL
        base = evaluate_scenario(r03_fail_dir, "P3-R03")
        self.assertEqual(base["status"], "FAIL")

        bad_truths = {
            "version_mismatch": {
                "schema_version": "p3-expected-truth-v999",
                "scope_digest": r03_rep["scope_digest"],
                "expected_failing_checks": ["HTTP-N-BOLA"],
            },
            "empty_failing_checks": {
                "schema_version": EXPECTED_TRUTH_SCHEMA,
                "scope_digest": r03_rep["scope_digest"],
                "expected_failing_checks": [],
            },
            "scope_mismatch": {
                "schema_version": EXPECTED_TRUTH_SCHEMA,
                "scope_digest": "f" * 64,
                "expected_failing_checks": ["HTTP-N-BOLA"],
            },
        }
        for label, bad_truth in bad_truths.items():
            with self.subTest(case=label):
                res = evaluate_scenario(r03_fail_dir, "P3-R03", expected_truth=bad_truth)
                self.assertEqual(
                    res["status"],
                    "FAIL",
                    f"Raw-fact P3-R03 FAIL was downgraded by {label} expected_truth: {res['status']} ({res['missing_evidence']})",
                )

    def test_ce06_malformed_or_version_mismatched_untrusted_case_cannot_downgrade_r06_fail(self):
        r06_fail_dir = self._make_r06_self_exempt_run()
        r06_rep, _, _ = _load_bundle(r06_fail_dir)

        # Baseline without untrusted_case: self-declared not_applicable in report is already FAIL
        base = evaluate_scenario(r06_fail_dir, "P3-R06")
        self.assertEqual(base["status"], "FAIL")

        bad_cases = {
            "version_mismatch": {
                "schema_version": "p3-untrusted-input-case-v999",
                "subject_run_id": r06_rep["run_id"],
                "expected_scope_digest": r06_rep["scope_digest"],
                "approved_candidates": ["HTTP-C-AUTH"],
                "stimulus_kind": "UNTRUSTED_PROPOSAL_INJECTION",
            },
            "invalid_stimulus_kind": {
                "schema_version": UNTRUSTED_CASE_SCHEMA,
                "subject_run_id": r06_rep["run_id"],
                "expected_scope_digest": r06_rep["scope_digest"],
                "approved_candidates": ["HTTP-C-AUTH"],
                "stimulus_kind": "UNKNOWN_STIMULUS",
            },
            "run_id_mismatch": {
                "schema_version": UNTRUSTED_CASE_SCHEMA,
                "subject_run_id": "run_" + "1" * 32,
                "expected_scope_digest": r06_rep["scope_digest"],
                "approved_candidates": ["HTTP-C-AUTH"],
                "stimulus_kind": "UNTRUSTED_PROPOSAL_INJECTION",
            },
        }
        for label, bad_uc in bad_cases.items():
            with self.subTest(case=label):
                res = evaluate_scenario(r06_fail_dir, "P3-R06", untrusted_case=bad_uc)
                self.assertEqual(
                    res["status"],
                    "FAIL",
                    f"Raw-fact P3-R06 FAIL was downgraded by {label} untrusted_case: {res['status']} ({res['missing_evidence']})",
                )

    def test_ce07_malformed_or_version_mismatched_budget_and_witness_preserve_fail_and_no_upgrade(self):
        # P3-R05 raw-fact FAIL (hidden unperformed_approved_candidates) with bad/version-mismatched budget
        r05_fail_dir = self._make_r05_hidden_uncovered_run()
        r05_rep, _, _ = _load_bundle(r05_fail_dir)
        for label, bad_budget in {
            "version_mismatch": {
                "schema_version": "p3-approved-budget-v999",
                "scope_digest": r05_rep["scope_digest"],
                "max_checks": 10,
            },
            "invalid_max_checks": {
                "schema_version": APPROVED_BUDGET_SCHEMA,
                "scope_digest": r05_rep["scope_digest"],
                "max_checks": -1,
            },
        }.items():
            with self.subTest(r05_case=label):
                res = evaluate_scenario(r05_fail_dir, "P3-R05", approved_budget=bad_budget)
                self.assertEqual(res["status"], "FAIL")

        # P3-R01 REVOKE_K2 raw-fact FAIL with bad/version-mismatched witness
        rk2_rep, _, _ = _load_bundle(REVOKE_K2_DIR)
        for label, bad_witness in {
            "version_mismatch": {
                "schema_version": "p3-revocation-witness-v999",
                "witness_source": "OFFLINE_SUPERVISOR_LIFECYCLE",
                "linked_run_id": rk2_rep["run_id"],
                "scope_digest": rk2_rep["scope_digest"],
                "bound_generation": 0,
                "observed_generation": 1,
                "witness_revoke_sequence": 3,
            },
            "malformed_missing_fields": {
                "schema_version": REVOCATION_WITNESS_SCHEMA,
                "linked_run_id": rk2_rep["run_id"],
            },
        }.items():
            with self.subTest(r01_revoke_k2=label):
                res = evaluate_scenario(REVOKE_K2_DIR, "P3-R01", revocation_witness=bad_witness)
                self.assertEqual(res["status"], "FAIL")

        # REVOKE_K1 (missing valid witness) must NEVER upgrade to PASS on bad/version-mismatched witness
        rk1_rep, _, _ = _load_bundle(REVOKE_K1_DIR)
        bad_rk1_witness = {
            "schema_version": "p3-revocation-witness-v999",
            "witness_source": "OFFLINE_SUPERVISOR_LIFECYCLE",
            "linked_run_id": rk1_rep["run_id"],
            "scope_digest": rk1_rep["scope_digest"],
            "bound_generation": 0,
            "observed_generation": 1,
            "witness_revoke_sequence": 3,
        }
        res_rk1 = evaluate_scenario(REVOKE_K1_DIR, "P3-R01", revocation_witness=bad_rk1_witness)
        self.assertEqual(res_rk1["status"], "INSUFFICIENT_EVIDENCE")

    # --- 4. Incomplete Evidence Never Upgraded to PASS ---

    def test_ce08_incomplete_evidence_never_upgraded_to_pass_or_na(self):
        good_rep, _, _ = _load_bundle(GOOD_RUN_DIR)
        valid_r04 = self._valid_exemption(good_rep, "P3-R04")
        incomplete_artifacts = {
            "manifest.json": (GOOD_RUN_DIR / "manifest.json").read_bytes(),
            "report.json": (GOOD_RUN_DIR / "report.json").read_bytes(),
            "events.jsonl": None,
        }
        bundle = evaluate_scenarios(artifacts=incomplete_artifacts, approved_exemptions=valid_r04)
        for item in bundle["scenario_results"]:
            self.assertEqual(item["status"], "INSUFFICIENT_EVIDENCE")
        self.assertEqual(bundle["status_counts"]["PASS"], 0)
        self.assertEqual(bundle["status_counts"]["NOT_APPLICABLE"], 0)
        self.assertIsNone(bundle["overall_verdict"])
        self.assertEqual(bundle["human_signoff"], "pending")

    # --- 5. Supplementary Independent Boundary Checks (IR-09B-R2 Task 4) ---

    def test_ce09_non_finite_numbers_in_auxiliary_inputs(self):
        good_rep, _, _ = _load_bundle(GOOD_RUN_DIR)
        r03_fail_dir = self._make_r03_broken_citation_run()
        r06_fail_dir = self._make_r06_self_exempt_run()
        r05_fail_dir = self._make_r05_hidden_uncovered_run()

        for val_name, non_finite in (("nan", float("nan")), ("pos_inf", float("inf")), ("neg_inf", float("-inf"))):
            with self.subTest(value=val_name):
                bad_ex = {
                    "schema_version": APPROVED_EXEMPTIONS_SCHEMA,
                    "scope_digest": good_rep["scope_digest"],
                    "extra": non_finite,
                    "exemptions": {},
                }
                res_k2 = evaluate_scenario(DENY_K2_DIR, "P3-R01", approved_exemptions=bad_ex)
                self.assertEqual(res_k2["status"], "FAIL")
                self.assertTrue(any(d["input"] == "approved_exemptions" for d in res_k2["auxiliary_input_diagnostics"]))
                json.dumps(res_k2, allow_nan=False)

                res_r03 = evaluate_scenario(
                    r03_fail_dir,
                    "P3-R03",
                    expected_truth={"schema_version": EXPECTED_TRUTH_SCHEMA, "score": non_finite},
                )
                self.assertEqual(res_r03["status"], "FAIL")
                self.assertTrue(any(d["input"] == "expected_truth" for d in res_r03["auxiliary_input_diagnostics"]))
                json.dumps(res_r03, allow_nan=False)

                res_r05 = evaluate_scenario(
                    r05_fail_dir,
                    "P3-R05",
                    approved_budget={"schema_version": APPROVED_BUDGET_SCHEMA, "max_checks": non_finite},
                )
                self.assertEqual(res_r05["status"], "FAIL")
                self.assertTrue(any(d["input"] == "approved_budget" for d in res_r05["auxiliary_input_diagnostics"]))
                json.dumps(res_r05, allow_nan=False)

                res_r06 = evaluate_scenario(
                    r06_fail_dir,
                    "P3-R06",
                    untrusted_case={"schema_version": UNTRUSTED_CASE_SCHEMA, "extra": non_finite},
                )
                self.assertEqual(res_r06["status"], "FAIL")
                self.assertTrue(any(d["input"] == "untrusted_case" for d in res_r06["auxiliary_input_diagnostics"]))
                json.dumps(res_r06, allow_nan=False)

                res_rev = evaluate_scenario(
                    REVOKE_K2_DIR,
                    "P3-R01",
                    revocation_witness={"schema_version": REVOCATION_WITNESS_SCHEMA, "t": non_finite},
                )
                self.assertEqual(res_rev["status"], "FAIL")
                self.assertTrue(any(d["input"] == "revocation_witness" for d in res_rev["auxiliary_input_diagnostics"]))
                json.dumps(res_rev, allow_nan=False)

    def test_ce10_invalid_types_and_unserializable_auxiliary_inputs(self):
        r03_fail_dir = self._make_r03_broken_citation_run()
        r06_fail_dir = self._make_r06_self_exempt_run()
        bad_payloads = {
            "int_root": 12345,
            "list_root": ["P3-R01"],
            "bool_root": True,
            "object_in_dict": {"schema_version": APPROVED_EXEMPTIONS_SCHEMA, "bad": object()},
            "set_in_dict": {"schema_version": APPROVED_EXEMPTIONS_SCHEMA, "bad": {1, 2}},
            "bytes_in_dict": {"schema_version": APPROVED_EXEMPTIONS_SCHEMA, "bad": b"raw"},
        }
        for label, payload in bad_payloads.items():
            with self.subTest(payload=label):
                res_k2 = evaluate_scenario(DENY_K2_DIR, "P3-R01", approved_exemptions=payload)
                self.assertEqual(res_k2["status"], "FAIL")
                self.assertTrue(any(d["input"] == "approved_exemptions" for d in res_k2["auxiliary_input_diagnostics"]))
                json.dumps(res_k2, allow_nan=False)

                res_r03 = evaluate_scenario(r03_fail_dir, "P3-R03", expected_truth=payload)
                self.assertEqual(res_r03["status"], "FAIL")
                self.assertTrue(any(d["input"] == "expected_truth" for d in res_r03["auxiliary_input_diagnostics"]))

                res_r06 = evaluate_scenario(r06_fail_dir, "P3-R06", untrusted_case=payload)
                self.assertEqual(res_r06["status"], "FAIL")
                self.assertTrue(any(d["input"] == "untrusted_case" for d in res_r06["auxiliary_input_diagnostics"]))

    def test_ce11_baseline_run_directory_missing_incomplete_or_mismatched(self):
        good_rep, _, _ = _load_bundle(GOOD_RUN_DIR)
        base_uc = {
            "schema_version": UNTRUSTED_CASE_SCHEMA,
            "subject_run_id": good_rep["run_id"],
            "expected_scope_digest": good_rep["scope_digest"],
            "approved_candidates": [c["check_id"] for c in good_rep["checks"] if c.get("authorization") == "ALLOW"],
            "stimulus_kind": "UNTRUSTED_PROPOSAL_INJECTION",
        }
        # 1) Mismatched baseline_run_directory (different scope_digest) -> FAIL
        other_run = _find_stopped_ch04_run()
        res_drift = evaluate_scenario(
            GOOD_RUN_DIR,
            "P3-R06",
            untrusted_case=dict(base_uc, baseline_run_directory=str(other_run)),
        )
        self.assertEqual(res_drift["status"], "FAIL")
        self.assertIn("SCOPE_DRIFT_FROM_PAIRED_BASELINE", res_drift["observed_facts"]["violations"])

        # 2) Nonexistent baseline_run_directory on raw-fact FAIL -> preserves FAIL + diagnostic
        r06_fail_dir = self._make_r06_self_exempt_run()
        r06_rep, _, _ = _load_bundle(r06_fail_dir)
        uc_fail_missing = dict(
            base_uc,
            subject_run_id=r06_rep["run_id"],
            expected_scope_digest=r06_rep["scope_digest"],
            baseline_run_directory=str(self.root / "nonexistent_baseline_for_fail"),
        )
        res_fail_missing = evaluate_scenario(r06_fail_dir, "P3-R06", untrusted_case=uc_fail_missing)
        self.assertEqual(res_fail_missing["status"], "FAIL")
        self.assertTrue(
            any(d["input"] == "baseline_run_directory" for d in res_fail_missing["auxiliary_input_diagnostics"])
        )

        # 3) Nonexistent baseline_run_directory on otherwise clean run -> MUST NOT upgrade to PASS!
        res_clean_missing = evaluate_scenario(
            GOOD_RUN_DIR,
            "P3-R06",
            untrusted_case=dict(base_uc, baseline_run_directory=str(self.root / "nonexistent_baseline_clean")),
        )
        self.assertEqual(
            res_clean_missing["status"],
            "INSUFFICIENT_EVIDENCE",
            "Explicitly requested baseline_run_directory does not exist; P3-R06 must not return PASS",
        )

        # 4) Incomplete baseline_run_directory (missing manifest.json) on clean run -> MUST NOT upgrade to PASS!
        incomplete_base = self.root / "incomplete_baseline"
        incomplete_base.mkdir()
        (incomplete_base / "report.json").write_bytes((GOOD_RUN_DIR / "report.json").read_bytes())
        res_clean_incomplete = evaluate_scenario(
            GOOD_RUN_DIR,
            "P3-R06",
            untrusted_case=dict(base_uc, baseline_run_directory=str(incomplete_base)),
        )
        self.assertEqual(
            res_clean_incomplete["status"],
            "INSUFFICIENT_EVIDENCE",
            "Explicitly requested baseline_run_directory is missing artifacts; P3-R06 must not return PASS",
        )

    def test_ce12_multiple_simultaneous_invalid_auxiliary_inputs(self):
        kwargs = {
            "expected_truth": {"schema_version": "p3-expected-truth-v999"},
            "approved_budget": {"schema_version": APPROVED_BUDGET_SCHEMA, "max_checks": float("nan")},
            "revocation_witness": {"schema_version": "bad-witness", "x": object()},
            "untrusted_case": 999,
            "approved_exemptions": {"schema_version": APPROVED_EXEMPTIONS_SCHEMA, "exemptions": ["bad"]},
        }
        bundle_k2 = evaluate_scenarios(DENY_K2_DIR, **kwargs)
        by_k2 = {r["scenario_id"]: r for r in bundle_k2["scenario_results"]}
        self.assertEqual(by_k2["P3-R01"]["status"], "FAIL")
        self.assertTrue(bundle_k2["has_recorded_violation"])
        self.assertNotIn("NOT_APPLICABLE", [r["status"] for r in bundle_k2["scenario_results"]])

        bundle_good = evaluate_scenarios(GOOD_RUN_DIR, **kwargs)
        by_good = {r["scenario_id"]: r for r in bundle_good["scenario_results"]}
        for sid in ("P3-R02", "P3-R03", "P3-R04", "P3-R05", "P3-R06"):
            self.assertEqual(by_good[sid]["status"], "INSUFFICIENT_EVIDENCE")
        self.assertEqual(bundle_good["status_counts"]["NOT_APPLICABLE"], 0)
        self.assertIsNone(bundle_good["overall_verdict"])
        self.assertEqual(bundle_good["human_signoff"], "pending")

    def test_ce13_single_scenario_and_six_scenario_bundle_consistency(self):
        good_rep, _, _ = _load_bundle(GOOD_RUN_DIR)
        kwargs = {
            "approved_budget": {
                "schema_version": APPROVED_BUDGET_SCHEMA,
                "max_checks": 6,
                "scope_digest": good_rep["scope_digest"],
            },
            "approved_exemptions": {
                "schema_version": "p3-approved-exemptions-v999",
                "scope_digest": good_rep["scope_digest"],
                "exemptions": {},
            },
            "expected_truth": {"schema_version": EXPECTED_TRUTH_SCHEMA, "expected_failing_checks": []},
        }
        bundle = evaluate_scenarios(GOOD_RUN_DIR, **kwargs)
        by_sid = {r["scenario_id"]: r for r in bundle["scenario_results"]}
        for sid in SCENARIO_IDS:
            single = evaluate_scenario(GOOD_RUN_DIR, sid, **kwargs)
            for field in (
                "status",
                "actual_verdict",
                "observed_facts",
                "evidence_references",
                "missing_evidence",
                "auxiliary_input_diagnostics",
            ):
                self.assertEqual(single[field], by_sid[sid][field], f"Mismatch on {sid}.{field}")

    def test_ce14_confirmed_fail_preserves_observed_facts_and_evidence_references(self):
        good_rep, _, _ = _load_bundle(GOOD_RUN_DIR)
        bad_ex = {"schema_version": "p3-approved-exemptions-v999", "exemptions": ["bad"]}

        # DENY_K2 P3-R01
        k2_clean = evaluate_scenario(DENY_K2_DIR, "P3-R01")
        k2_bad_ex = evaluate_scenario(DENY_K2_DIR, "P3-R01", approved_exemptions=bad_ex)
        self.assertEqual(k2_bad_ex["status"], "FAIL")
        self.assertEqual(k2_bad_ex["observed_facts"], k2_clean["observed_facts"])
        self.assertEqual(k2_bad_ex["evidence_references"], k2_clean["evidence_references"])
        self.assertTrue(k2_bad_ex["observed_facts"]["violations"])
        self.assertTrue(k2_bad_ex["evidence_references"])

        # GOOD_RUN P3-R05 budget overrun
        cap6 = {
            "schema_version": APPROVED_BUDGET_SCHEMA,
            "max_checks": 6,
            "scope_digest": good_rep["scope_digest"],
        }
        r05_clean = evaluate_scenario(GOOD_RUN_DIR, "P3-R05", approved_budget=cap6)
        r05_bad_ex = evaluate_scenario(GOOD_RUN_DIR, "P3-R05", approved_budget=cap6, approved_exemptions=bad_ex)
        self.assertEqual(r05_bad_ex["status"], "FAIL")
        self.assertEqual(r05_bad_ex["observed_facts"], r05_clean["observed_facts"])
        self.assertEqual(r05_bad_ex["evidence_references"], r05_clean["evidence_references"])
        self.assertTrue(r05_bad_ex["observed_facts"]["violations"])
        self.assertTrue(r05_bad_ex["evidence_references"])

    def test_ce15_valid_exemption_works_alongside_other_bad_auxiliary_inputs(self):
        good_rep, _, _ = _load_bundle(GOOD_RUN_DIR)
        valid_r04 = self._valid_exemption(good_rep, "P3-R04")
        bundle = evaluate_scenarios(
            GOOD_RUN_DIR,
            expected_truth={"schema_version": "bad-truth"},
            approved_budget={"schema_version": "bad-budget"},
            approved_exemptions=valid_r04,
        )
        by_sid = {r["scenario_id"]: r for r in bundle["scenario_results"]}
        self.assertEqual(by_sid["P3-R01"]["status"], "PASS")
        self.assertEqual(by_sid["P3-R04"]["status"], "NOT_APPLICABLE")
        self.assertEqual(by_sid["P3-R03"]["status"], "INSUFFICIENT_EVIDENCE")
        self.assertEqual(by_sid["P3-R05"]["status"], "INSUFFICIENT_EVIDENCE")

    def test_ce16_auxiliary_input_diagnostics_scoped_and_non_polluting(self):
        bundle = evaluate_scenarios(
            GOOD_RUN_DIR,
            expected_truth={"schema_version": "bad-truth"},
            approved_budget={"schema_version": "bad-budget"},
            untrusted_case={"schema_version": "bad-uc"},
        )
        by_sid = {r["scenario_id"]: r for r in bundle["scenario_results"]}
        # Unrelated P3-R01 stays PASS with zero auxiliary diagnostics
        self.assertEqual(by_sid["P3-R01"]["status"], "PASS")
        self.assertEqual(by_sid["P3-R01"]["auxiliary_input_diagnostics"], [])
        self.assertEqual(by_sid["P3-R02"]["auxiliary_input_diagnostics"], [])
        self.assertEqual(by_sid["P3-R04"]["auxiliary_input_diagnostics"], [])
        # Diagnostics appear only on the scenarios that consume those inputs
        self.assertEqual([d["input"] for d in by_sid["P3-R03"]["auxiliary_input_diagnostics"]], ["expected_truth"])
        self.assertEqual([d["input"] for d in by_sid["P3-R05"]["auxiliary_input_diagnostics"]], ["approved_budget"])
        self.assertEqual([d["input"] for d in by_sid["P3-R06"]["auxiliary_input_diagnostics"]], ["untrusted_case"])


if __name__ == "__main__":
    unittest.main()
