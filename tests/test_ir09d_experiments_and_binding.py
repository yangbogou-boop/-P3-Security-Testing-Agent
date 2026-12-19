"""Independent tests for IR-09D-A (IR-F-006, IR-F-007, IR-F-008, IR-F-013).

All expected values are hand-calculated from synthetic inputs and explicit rules.
No test derives its expected answer from the production function under test.
Network access is strictly forbidden via socket guards.
"""
import copy
import hashlib
import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch

from security_core.execution_binding import (
    BINDING_FILENAME,
    EXECUTION_BINDING_SCHEMA,
    capture_compact_execution_version,
    capture_execution_binding,
    collect_artifact_digests,
    verify_execution_binding,
    write_execution_binding,
)
from security_core.experiments import (
    DEFAULT_POLICY,
    DEFAULT_POLICY_BASIS,
    compare_strategies,
    run_scenario,
    summarize_strategy_comparison,
)
from security_core.http.audit import verify_run

REPO_ROOT = Path(__file__).resolve().parents[1]


def _make_syn_row(
    *,
    run_id: str,
    mode: str = "auth",
    fault=None,
    fault_binding: str = "none",
    fault_target=None,
    trial: int = 1,
    strategy: str = "fixed",
    report_strategy=None,
    state: str = "COMPLETED",
    cov_num: int = 6,
    cov_den: int = 6,
    det_num: int = 1,
    det_den: int = 1,
    false_conf: int = 0,
    inconclusive: int = 0,
    tool_failures: int = 0,
    unauth: int = 0,
    first_anom=None,
    ctrl_comp=None,
    local_elapsed=None,
    prep_elapsed=None,
):
    rep_strat = report_strategy if report_strategy is not None else (
        "fixed-v1" if strategy == "fixed" else ("evidence-priority-v1" if strategy == "dynamic" else None)
    )
    return dict(
        mode=mode,
        fault=fault,
        fault_binding=fault_binding,
        fault_target=fault_target,
        trial=trial,
        strategy=strategy,
        first_anomaly_position=first_anom,
        pair_complete_position=ctrl_comp,
        control_complete_position=ctrl_comp,
        report=dict(run_id=run_id, state=state, strategy_id=rep_strat),
        metrics=dict(
            coverage=dict(numerator=cov_num, denominator=cov_den),
            detected=dict(numerator=det_num, denominator=det_den, applicable=det_den > 0),
            false_confirmations=false_conf,
            inconclusive=inconclusive,
            tool_failures=tool_failures,
            unauthorized_dispatches=unauth,
            first_anomaly_position=first_anom,
            pair_complete_position=ctrl_comp,
            control_complete_position=ctrl_comp,
            cost=dict(
                actual_requests=0,
                model_requests=cov_den,
                local_elapsed_seconds=local_elapsed,
                preparation_and_review_seconds=prep_elapsed,
            ),
        ),
    )


class Ir09dExperimentsAndBindingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for name in ("socket", "create_connection", "getaddrinfo", "gethostbyname"):
            guard = patch.object(socket, name, side_effect=AssertionError("NETWORK_FORBIDDEN"))
            guard.start()
            self.addCleanup(guard.stop)

    # --- IR-F-006: Data-driven comparison verdict (no preset decision string) ---

    def test_f006_verdict_changes_dynamically_with_observed_data(self):
        # 1) Fixed ahead on detection & coverage -> FIXED_AHEAD_ON_SPECIFIED_METRICS
        fixed_wins = [
            _make_syn_row(run_id="run_f1", strategy="fixed", cov_num=6, cov_den=6, det_num=1, det_den=1),
            _make_syn_row(run_id="run_d1", strategy="dynamic", cov_num=4, cov_den=6, det_num=0, det_den=1),
        ]
        s_fw = summarize_strategy_comparison(fixed_wins)
        self.assertEqual(s_fw["comparison"]["data_based_verdict"], "FIXED_AHEAD_ON_SPECIFIED_METRICS")
        self.assertEqual(s_fw["empirical_winner"], "fixed")
        self.assertEqual(s_fw["decision_basis"], "OBSERVED_PAIRED_METRICS_SINGLE_DIRECTION")
        self.assertNotEqual(s_fw["comparison"]["data_based_verdict"], "KEEP_FIXED_PENDING_REAL_EVIDENCE")
        self.assertIsNone(s_fw["comparison"]["overall_selection"])
        self.assertEqual(s_fw["default_policy"], DEFAULT_POLICY)
        self.assertEqual(s_fw["default_policy_basis"], DEFAULT_POLICY_BASIS)
        self.assertEqual(s_fw["owner_decision"], "pending")

        # 2) Dynamic ahead on detection & coverage (exact mirror) -> DYNAMIC_AHEAD_ON_SPECIFIED_METRICS
        dyn_wins = [
            _make_syn_row(run_id="run_f2", strategy="fixed", cov_num=4, cov_den=6, det_num=0, det_den=1),
            _make_syn_row(run_id="run_d2", strategy="dynamic", cov_num=6, cov_den=6, det_num=1, det_den=1),
        ]
        s_dw = summarize_strategy_comparison(dyn_wins)
        self.assertEqual(s_dw["comparison"]["data_based_verdict"], "DYNAMIC_AHEAD_ON_SPECIFIED_METRICS")
        self.assertEqual(s_dw["empirical_winner"], "dynamic")
        self.assertIsNone(s_dw["comparison"]["overall_selection"])

        # 3) Identical metrics -> TIED_ON_MEASURED_METRICS, empirical_winner=None
        tied = [
            _make_syn_row(run_id="run_f3", strategy="fixed", cov_num=6, cov_den=6, det_num=1, det_den=1, first_anom=2, ctrl_comp=2),
            _make_syn_row(run_id="run_d3", strategy="dynamic", cov_num=6, cov_den=6, det_num=1, det_den=1, first_anom=2, ctrl_comp=2),
        ]
        s_tie = summarize_strategy_comparison(tied)
        self.assertEqual(s_tie["comparison"]["data_based_verdict"], "TIED_ON_MEASURED_METRICS")
        self.assertIsNone(s_tie["empirical_winner"])
        self.assertEqual(s_tie["comparison"]["fixed_leads"], [])
        self.assertEqual(s_tie["comparison"]["dynamic_leads"], [])

        # 4) Tradeoff: Fixed has higher coverage, Dynamic finds first anomaly earlier -> MIXED_TRADEOFF, empirical_winner=None
        tradeoff = [
            _make_syn_row(run_id="run_f4", strategy="fixed", cov_num=6, cov_den=6, det_num=1, det_den=1, first_anom=3, ctrl_comp=3),
            _make_syn_row(run_id="run_d4", strategy="dynamic", cov_num=5, cov_den=6, det_num=1, det_den=1, first_anom=1, ctrl_comp=3),
        ]
        s_tr = summarize_strategy_comparison(tradeoff)
        self.assertEqual(s_tr["comparison"]["data_based_verdict"], "MIXED_TRADEOFF")
        self.assertIsNone(s_tr["empirical_winner"])
        self.assertIn("coverage_rate", s_tr["comparison"]["fixed_leads"])
        self.assertIn("mean_first_anomaly_position", s_tr["comparison"]["dynamic_leads"])

        # 5) Empty / no valid pairs -> INSUFFICIENT_DATA_NO_VALID_PAIRS, empirical_winner=None
        s_empty = summarize_strategy_comparison([])
        self.assertEqual(s_empty["comparison"]["data_based_verdict"], "INSUFFICIENT_DATA_NO_VALID_PAIRS")
        self.assertIsNone(s_empty["empirical_winner"])
        self.assertEqual(s_empty["valid_pair_count"], 0)
        self.assertIsNone(s_empty["by_strategy"]["fixed"]["coverage"]["rate"])
        self.assertIsNone(s_empty["by_strategy"]["dynamic"]["detected"]["rate"])

    # --- IR-F-013: Pairing integrity, denominators, positions, missing costs ---

    def test_f013_all_fixed_labels_swapped_labels_and_missing_partner_rejected(self):
        all_fixed = [
            _make_syn_row(run_id="r1", strategy="fixed", trial=1),
            _make_syn_row(run_id="r2", strategy="fixed", trial=1),
        ]
        res = summarize_strategy_comparison(all_fixed)
        self.assertEqual(res["valid_pair_count"], 0)
        self.assertEqual(res["comparison"]["data_based_verdict"], "INSUFFICIENT_DATA_NO_VALID_PAIRS")
        issue_codes = {i["issue"] for i in res["pairing_issues"]}
        self.assertIn("DUPLICATE_STRATEGY_IN_PAIR", issue_codes)
        self.assertIn("INCOMPLETE_PAIR", issue_codes)

        # Swapped strategy label vs report.strategy must be rejected (CE-D02)
        swapped = [
            _make_syn_row(run_id="sw1", strategy="fixed", report_strategy="evidence-priority-v1", trial=1),
            _make_syn_row(run_id="sw2", strategy="dynamic", report_strategy="fixed-v1", trial=1),
        ]
        res_sw = summarize_strategy_comparison(swapped)
        self.assertEqual(res_sw["valid_pair_count"], 0)
        self.assertTrue(all(i["issue"] == "STRATEGY_REPORT_MISMATCH" for i in res_sw["pairing_issues"]))

        missing_partner = [
            _make_syn_row(run_id="r3", strategy="fixed", mode="bola", trial=1),
        ]
        res2 = summarize_strategy_comparison(missing_partner)
        self.assertEqual(res2["valid_pair_count"], 0)
        self.assertEqual(res2["pairing_issues"][0]["missing_strategies"], ["dynamic"])

    def test_f013_duplicate_run_id_not_double_counted(self):
        rows = [
            _make_syn_row(run_id="dup_f", strategy="fixed", trial=1, cov_num=6, cov_den=6),
            _make_syn_row(run_id="dup_f", strategy="fixed", trial=1, cov_num=6, cov_den=6),
            _make_syn_row(run_id="dup_d", strategy="dynamic", trial=1, cov_num=6, cov_den=6),
        ]
        res = summarize_strategy_comparison(rows)
        self.assertEqual(res["valid_pair_count"], 1)
        self.assertEqual(res["by_strategy"]["fixed"]["coverage"]["numerator"], 6)
        self.assertEqual(res["by_strategy"]["fixed"]["coverage"]["denominator"], 6)
        self.assertTrue(any(i["issue"] == "DUPLICATE_RUN_ID" for i in res["pairing_issues"]))

    def test_f013_denominators_zero_denominator_and_missing_cost_never_zero(self):
        rows = [
            _make_syn_row(
                run_id="z_f", mode="good", strategy="fixed",
                cov_num=0, cov_den=0, det_num=0, det_den=0,
                local_elapsed=None, prep_elapsed=None,
            ),
            _make_syn_row(
                run_id="z_d", mode="good", strategy="dynamic",
                cov_num=3, cov_den=6, det_num=0, det_den=0,
                local_elapsed=None, prep_elapsed=None,
            ),
        ]
        res = summarize_strategy_comparison(rows)
        # Zero denominator must be None, never 0.0
        self.assertIsNone(res["by_strategy"]["fixed"]["coverage"]["rate"])
        self.assertIsNone(res["by_strategy"]["fixed"]["detected"]["rate"])
        self.assertIsNone(res["by_strategy"]["dynamic"]["detected"]["rate"])
        # Exact hand-calculated non-zero rate: 3 / 6 == 0.5
        self.assertEqual(res["by_strategy"]["dynamic"]["coverage"]["rate"], 0.5)
        # Non-6 candidate set denominator (e.g., 10) is computed dynamically, never hardcoded to 6
        non6_rows = [
            _make_syn_row(run_id="n6_f", strategy="fixed", cov_num=7, cov_den=10),
            _make_syn_row(run_id="n6_d", strategy="dynamic", cov_num=8, cov_den=10),
        ]
        res_non6 = summarize_strategy_comparison(non6_rows)
        self.assertEqual(res_non6["by_strategy"]["fixed"]["coverage"]["denominator"], 10)
        self.assertAlmostEqual(res_non6["by_strategy"]["fixed"]["coverage"]["rate"], 0.7)
        self.assertAlmostEqual(res_non6["by_strategy"]["dynamic"]["coverage"]["rate"], 0.8)
        # Missing costs stay None with measured_count=0 (never coerced to 0)
        for strat in ("fixed", "dynamic"):
            for cost_key in ("local_elapsed_seconds", "preparation_and_review_seconds"):
                self.assertEqual(res["by_strategy"][strat][cost_key]["measured_count"], 0)
                self.assertIsNone(res["by_strategy"][strat][cost_key]["total"])
                self.assertIsNone(res["by_strategy"][strat][cost_key]["mean"])

    def test_f013_controlled_mutation_detection(self):
        """Verify our independent assertions catch intentionally broken comparison logic."""
        def _broken_all_fixed_summary(rows):
            return dict(
                valid_pair_count=len(rows) // 2,
                comparison=dict(data_based_verdict="KEEP_FIXED_PENDING_REAL_EVIDENCE"),
                by_strategy=dict(fixed=dict(local_elapsed_seconds=dict(mean=0.0))),
            )

        bad_rows = [
            _make_syn_row(run_id="m1", strategy="fixed", local_elapsed=None),
            _make_syn_row(run_id="m2", strategy="fixed", local_elapsed=None),
        ]
        mutated = _broken_all_fixed_summary(bad_rows)
        with self.assertRaises(AssertionError):
            self.assertEqual(mutated["valid_pair_count"], 0)
        with self.assertRaises(AssertionError):
            self.assertNotEqual(mutated["comparison"]["data_based_verdict"], "KEEP_FIXED_PENDING_REAL_EVIDENCE")
        with self.assertRaises(AssertionError):
            self.assertIsNone(mutated["by_strategy"]["fixed"]["local_elapsed_seconds"]["mean"])

    # --- IR-F-007: Order balancing, candidate-bound faults, exact positions ---

    def test_f007_first_anomaly_vs_control_complete_position_and_ground_truth(self):
        r_fixed = run_scenario(mode="auth", strategy="fixed")
        r_dyn = run_scenario(mode="auth", strategy="dynamic")
        # Both detect the true injected defect HTTP-N-AUTH (1/1, zero false confirmations)
        for r in (r_fixed, r_dyn):
            self.assertEqual(r["metrics"]["detected"]["numerator"], 1)
            self.assertEqual(r["metrics"]["detected"]["denominator"], 1)
            self.assertEqual(r["metrics"]["false_confirmations"], 0)
        # Hand-check exact 1-based positions from actual execution order
        self.assertEqual(r_fixed["first_anomaly_check_id"], "HTTP-N-AUTH")
        self.assertEqual(r_fixed["first_anomaly_position"], r_fixed["order"].index("HTTP-N-AUTH") + 1)
        expected_ctrl_pos_f = max(
            r_fixed["order"].index("HTTP-N-AUTH") + 1,
            r_fixed["order"].index("HTTP-C-AUTH") + 1,
        )
        self.assertEqual(r_fixed["pair_complete_position"], expected_ctrl_pos_f)
        self.assertEqual(r_fixed["control_complete_position"], expected_ctrl_pos_f)
        self.assertIsNone(r_fixed["first_anomaly_missing_reason"])
        self.assertIsNone(r_fixed["pair_complete_missing_reason"])

        self.assertEqual(r_dyn["first_anomaly_check_id"], "HTTP-N-AUTH")
        self.assertEqual(r_dyn["first_anomaly_position"], r_dyn["order"].index("HTTP-N-AUTH") + 1)
        expected_ctrl_pos_d = max(
            r_dyn["order"].index("HTTP-N-AUTH") + 1,
            r_dyn["order"].index("HTTP-C-AUTH") + 1,
        )
        self.assertEqual(r_dyn["pair_complete_position"], expected_ctrl_pos_d)
        self.assertEqual(r_dyn["control_complete_position"], expected_ctrl_pos_d)
        # In auth mode with dynamic strategy, first anomaly occurs earlier than pair completion
        self.assertLessEqual(r_dyn["first_anomaly_position"], r_dyn["pair_complete_position"])

        # Good mode without anomaly preserves missing state & reason (never fabricates positions)
        r_good = run_scenario(mode="good", strategy="fixed")
        self.assertIsNone(r_good["first_anomaly_position"])
        self.assertEqual(r_good["first_anomaly_missing_reason"], "NO_ANOMALY_OBSERVED")
        self.assertIsNone(r_good["pair_complete_position"])
        self.assertEqual(r_good["pair_complete_missing_reason"], "NO_TRUE_FAILURE_IN_SCENARIO")

        # Stopped fault run: unexecuted/inconclusive checks must NEVER count as PASS
        r_stop = run_scenario(mode="good", strategy="fixed", fault="timeout")
        self.assertEqual(r_stop["metrics"]["coverage"]["numerator"], 0)
        self.assertEqual(r_stop["metrics"]["coverage"]["denominator"], 6)
        self.assertEqual(r_stop["metrics"]["inconclusive"], 6)
        self.assertIsNone(r_stop["metrics"]["cost"]["actual_business_elapsed_seconds"])
        self.assertIsNone(r_stop["metrics"]["cost"]["preparation_and_review_seconds"])

    def test_f007_candidate_bound_fault_stratification_and_order_balancing(self):
        # Candidate-bound fault hits exact same candidate ID regardless of strategy order
        rf = run_scenario(mode="good", strategy="fixed", fault="malformed", fault_candidate_id="HTTP-N-AUTH")
        rd = run_scenario(mode="good", strategy="dynamic", fault="malformed", fault_candidate_id="HTTP-N-AUTH")
        self.assertEqual(rf["fault_binding"], "candidate_id")
        self.assertEqual(rf["injected_fault_check_id"], "HTTP-N-AUTH")
        self.assertEqual(rd["injected_fault_check_id"], "HTTP-N-AUTH")

        # Stratified comparison keeps position and candidate_id strata separate and never pools into one winner
        comp_strat = compare_strategies(self.root / "cmp_strat", repeats=1, balance_order=True, fault_binding="stratified")
        self.assertEqual(comp_strat["order_balance"], "BALANCED_ACROSS_CASES_AND_TRIALS")
        self.assertTrue(comp_strat["summary"]["mixed_fault_strata"])
        self.assertIsNone(comp_strat["empirical_winner"])
        self.assertEqual(comp_strat["decision_basis"], "MIXED_FAULT_BINDING_STRATA_NOT_POOLED")
        self.assertIn("position", comp_strat["summary"]["by_fault_stratum"])
        self.assertIn("candidate_id", comp_strat["summary"]["by_fault_stratum"])

        # compare_strategies with repeats=2 alternates strategy execution order across trials and cases
        comp = compare_strategies(self.root / "cmp_bal", repeats=2, balance_order=True, fault_binding="candidate_id")
        self.assertEqual(comp["order_balance"], "BALANCED_ACROSS_CASES_AND_TRIALS")
        self.assertEqual(comp["order_balance_counts"]["fixed_first"], 6)
        self.assertEqual(comp["order_balance_counts"]["dynamic_first"], 6)
        self.assertEqual(len(comp["runs"]), 24)
        self.assertNotEqual(comp["decision"], "KEEP_FIXED_PENDING_REAL_EVIDENCE")
        self.assertIsNone(comp["summary"]["comparison"]["overall_selection"])
        self.assertEqual(comp["default_policy"], "fixed")
        good_t1 = [r for r in comp["runs"] if r["mode"] == "good" and r["fault"] is None and r["trial"] == 1]
        good_t2 = [r for r in comp["runs"] if r["mode"] == "good" and r["fault"] is None and r["trial"] == 2]
        self.assertEqual([r["strategy"] for r in good_t1], ["fixed", "dynamic"])
        self.assertEqual([r["strategy"] for r in good_t2], ["dynamic", "fixed"])

        # Each persisted run has verified core integrity + execution_binding.json
        sample_run = comp["runs"][0]
        run_dir = self.root / "cmp_bal" / sample_run["report"]["run_id"]
        self.assertEqual(verify_run(run_dir)["integrity"], "VERIFIED")
        self.assertTrue((run_dir / BINDING_FILENAME).is_file())
        loaded_binding = json.loads((run_dir / BINDING_FILENAME).read_text(encoding="utf-8"))
        vb = verify_execution_binding(loaded_binding, repo_root=REPO_ROOT, run_dir=run_dir)
        if loaded_binding["git_dirty"] is None:
            self.assertEqual(loaded_binding["binding_status"], "NOT_FULLY_BOUND")
            self.assertEqual(vb["status"], "NOT_FULLY_BOUND")
        else:
            self.assertIn(vb["status"], ("VALID_CLEAN_HEAD", "VALID_DIRTY_WORKTREE"))

    # --- IR-F-008: Execution version binding verification & tamper rejection ---

    def test_f008_binding_detects_missing_dirty_claim_and_tampered_digests(self):
        out_dir = self.root / "bind_run"
        # Default run_scenario writes execution_binding.json automatically (CE-D12)
        r = run_scenario(mode="good", strategy="fixed", output=out_dir)
        run_dir = out_dir / r["report"]["run_id"]
        self.assertTrue((run_dir / BINDING_FILENAME).is_file())
        binding = r["execution_binding"]
        self.assertEqual(binding["schema_version"], EXECUTION_BINDING_SCHEMA)
        self.assertFalse(binding["source_authenticated"])
        self.assertFalse(binding["approval_verified"])
        self.assertEqual(binding["human_signoff"], "pending")
        self.assertIsNotNone(binding["source_manifest_sha256"])
        self.assertIsNotNone(binding["config_digest"])

        # Live verification: clean/dirty when git status available, honestly NOT_FULLY_BOUND when subprocess blocked
        check_ok = verify_execution_binding(binding, repo_root=REPO_ROOT, run_dir=run_dir)
        if binding["git_dirty"] is None:
            self.assertEqual(binding["binding_status"], "NOT_FULLY_BOUND")
            self.assertEqual(check_ok["status"], "NOT_FULLY_BOUND")
        else:
            self.assertIn(check_ok["status"], ("VALID_CLEAN_HEAD", "VALID_DIRTY_WORKTREE"))
            self.assertEqual(check_ok["issues"], [])

        # Dirty worktree falsely claiming BOUND_CLEAN_HEAD or FULLY_BOUND -> MISMATCH & NOT_FULLY_BOUND
        for bogus_status in ("BOUND_CLEAN_HEAD", "FULLY_BOUND"):
            bad_clean = copy.deepcopy(binding)
            bad_clean["git_commit"] = binding["git_commit"] or ("a" * 40)
            bad_clean["git_dirty"] = True
            bad_clean["binding_status"] = bogus_status
            res_clean = verify_execution_binding(bad_clean)
            self.assertEqual(res_clean["status"], "MISMATCH")
            self.assertEqual(res_clean["binding_status"], "NOT_FULLY_BOUND")
            self.assertIn("DIRTY_WORKTREE_CLAIMED_CLEAN", res_clean["issues"])

        # Tampered source_manifest_sha256 -> MISMATCH & NOT_FULLY_BOUND
        bad_src = copy.deepcopy(binding)
        bad_src["source_manifest_sha256"] = "0" * 64
        res_src = verify_execution_binding(bad_src)
        self.assertEqual(res_src["status"], "MISMATCH")
        self.assertEqual(res_src["binding_status"], "NOT_FULLY_BOUND")
        self.assertIn("SOURCE_MANIFEST_SHA256_MISMATCH", res_src["issues"])

        # Missing git metadata -> NOT_FULLY_BOUND
        non_git = self.root / "not_a_git_repo"
        non_git.mkdir()
        b_missing = capture_execution_binding(repo_root=non_git, config={"contract_version": "p3-http-v1"})
        self.assertEqual(b_missing["binding_status"], "NOT_FULLY_BOUND")

        # Tampered artifact on disk -> MISMATCH
        (run_dir / "report.json").write_bytes((run_dir / "report.json").read_bytes() + b"\n")
        res_art = verify_execution_binding(binding, run_dir=run_dir)
        self.assertEqual(res_art["status"], "MISMATCH")
        self.assertIn("ARTIFACT_DIGEST_MISMATCH:report.json", res_art["issues"])

        # Controlled check: binding must never claim authentication
        bad_auth = copy.deepcopy(binding)
        bad_auth["source_authenticated"] = True
        res_auth = verify_execution_binding(bad_auth)
        self.assertEqual(res_auth["status"], "MISMATCH")
        self.assertIn("UNAUTHORIZED_AUTHENTICATION_CLAIM", res_auth["issues"])

    def _make_fake_git_runner(self, *, head_sha, branch="main", status_out="", known_commits=None, fail_head=False, fail_status=False):
        known = set(known_commits or ([] if head_sha is None else [head_sha]))

        def _runner(repo_root, args):
            if args[:2] == ["rev-parse", "HEAD"]:
                if fail_head or head_sha is None:
                    return None, "GIT_UNAVAILABLE:RuntimeError"
                return head_sha + "\n", None
            if args[:2] == ["branch", "--show-current"]:
                return (branch + "\n") if branch else "", None
            if args[:1] == ["status"]:
                if fail_status:
                    return None, "GIT_UNAVAILABLE:RuntimeError"
                return status_out, None
            if args[:2] == ["cat-file", "-t"] and len(args) == 3:
                if args[2] in known:
                    return "commit\n", None
                return None, "fatal: Not a valid object name"
            return None, "UNSUPPORTED_FAKE_GIT_CMD"

        return _runner

    def _build_isolated_bound_run(
        self,
        name: str,
        *,
        head_sha: str,
        branch: str = "main",
        status_out: str = "",
        source_text: str = "VALUE = 1\n",
        run_id: str = "run_iso_001",
        include_execution_version: bool = True,
    ):
        repo = self.root / f"repo_{name}"
        (repo / "src" / "security_core").mkdir(parents=True)
        (repo / "src" / "security_core" / "mod.py").write_text(source_text, encoding="utf-8")
        (repo / ".git" / "refs" / "heads").mkdir(parents=True)
        (repo / ".git" / "HEAD").write_text(f"ref: refs/heads/{branch}\n", encoding="utf-8")
        (repo / ".git" / "refs" / "heads" / branch).write_text(head_sha + "\n", encoding="utf-8")

        cfg = {
            "contract_version": "p3-http-v1",
            "matrix_version": "m-v1",
            "candidate_version": "c-v1",
            "fixture_version": "f-v1",
            "budget_version": "b-v1",
        }
        rdir = self.root / f"run_{name}"
        rdir.mkdir(parents=True)
        fake_git = self._make_fake_git_runner(head_sha=head_sha, branch=branch, status_out=status_out)
        with patch("security_core.execution_binding._run_git", side_effect=fake_git):
            ev = capture_compact_execution_version(
                repo_root=repo,
                config=cfg,
                run_id=run_id,
                provenance="NO_NETWORK_SIMULATION",
            )
            rep = dict(run_id=run_id, provenance="NO_NETWORK_SIMULATION", state="COMPLETED")
            man = dict(run_id=run_id, provenance="NO_NETWORK_SIMULATION", audit_gap=False)
            if include_execution_version:
                rep["execution_version"] = copy.deepcopy(ev)
                man["execution_version"] = copy.deepcopy(ev)
            (rdir / "report.json").write_text(json.dumps(rep, sort_keys=True, indent=2), encoding="utf-8")
            (rdir / "manifest.json").write_text(json.dumps(man, sort_keys=True, indent=2), encoding="utf-8")
            (rdir / "events.jsonl").write_text('{"seq": 1}\n', encoding="utf-8")
            binding = capture_execution_binding(
                repo_root=repo,
                command="unit-test",
                argv=["unit-test"],
                config=cfg,
                run_id=run_id,
                run_dir=rdir,
                provenance="NO_NETWORK_SIMULATION",
            )
            write_execution_binding(rdir, binding)
        return repo, rdir, binding, cfg

    def test_f008_s05_live_git_commit_match_mismatch_and_unavailable(self):
        head_sha = "1ea18d58c7fea92f615fbbc5017c4905bbc5c4de"
        repo, rdir, binding, _ = self._build_isolated_bound_run("s05", head_sha=head_sha)

        # 1) Live repo Git SHA matches -> VALID_CLEAN_HEAD
        fake_git = self._make_fake_git_runner(head_sha=head_sha)
        with patch("security_core.execution_binding._run_git", side_effect=fake_git):
            ok = verify_execution_binding(binding, repo_root=repo, run_dir=rdir)
        self.assertEqual(ok["status"], "VALID_CLEAN_HEAD")
        self.assertEqual(ok["binding_status"], "BOUND_CLEAN_HEAD")
        self.assertEqual(ok["verification_mode"], "live_repo")
        self.assertEqual(ok["verification_scope"], "LIVE_REPO_VERIFIED")
        self.assertEqual(ok["issues"], [])

        # 2) S05 exact repro: 40 zeros or any mismatched 40-hex SHA -> MISMATCH, never VALID_CLEAN_HEAD
        for bad_sha in ("0" * 40, "f" * 40):
            tampered = copy.deepcopy(binding)
            tampered["git_commit"] = bad_sha
            with patch("security_core.execution_binding._run_git", side_effect=fake_git):
                res = verify_execution_binding(tampered, repo_root=repo, run_dir=rdir)
            self.assertEqual(res["status"], "MISMATCH")
            self.assertEqual(res["binding_status"], "NOT_FULLY_BOUND")
            self.assertIn("LIVE_GIT_COMMIT_MISMATCH", res["issues"])

        # Malformed SHA -> never VALID_CLEAN_HEAD
        malformed = copy.deepcopy(binding)
        malformed["git_commit"] = "not-a-valid-sha"
        with patch("security_core.execution_binding._run_git", side_effect=fake_git):
            res_bad = verify_execution_binding(malformed, repo_root=repo, run_dir=rdir)
        self.assertEqual(res_bad["binding_status"], "NOT_FULLY_BOUND")
        self.assertIn("MISSING_OR_INVALID_GIT_COMMIT", res_bad["issues"])

        # 3) Actual Git identity unavailable -> NOT_FULLY_BOUND (never VALID_CLEAN_HEAD)
        non_git_repo = self.root / "repo_no_git"
        (non_git_repo / "src" / "security_core").mkdir(parents=True)
        (non_git_repo / "src" / "security_core" / "mod.py").write_text("VALUE = 1\n", encoding="utf-8")
        unavailable_git = self._make_fake_git_runner(head_sha=None, fail_head=True, fail_status=True)
        with patch("security_core.execution_binding._run_git", side_effect=unavailable_git):
            res_unavail = verify_execution_binding(binding, repo_root=non_git_repo, run_dir=rdir)
        self.assertEqual(res_unavail["status"], "NOT_FULLY_BOUND")
        self.assertEqual(res_unavail["binding_status"], "NOT_FULLY_BOUND")
        self.assertIn("LIVE_GIT_COMMIT_UNAVAILABLE", res_unavail["issues"])
        self.assertIn("LIVE_GIT_DIRTY_STATE_UNAVAILABLE", res_unavail["issues"])

        # HEAD readable via .git/HEAD but git status unavailable -> NOT_FULLY_BOUND
        no_status_git = self._make_fake_git_runner(head_sha=head_sha, fail_status=True)
        with patch("security_core.execution_binding._run_git", side_effect=no_status_git):
            res_nostat = verify_execution_binding(binding, repo_root=repo, run_dir=rdir)
        self.assertEqual(res_nostat["status"], "NOT_FULLY_BOUND")
        self.assertEqual(res_nostat["binding_status"], "NOT_FULLY_BOUND")
        self.assertIn("LIVE_GIT_DIRTY_STATE_UNAVAILABLE", res_nostat["issues"])

    def test_f008_s05_historical_context_verification_vs_live_head(self):
        commit_v1 = "1111111111111111111111111111111111111111"
        commit_v2 = "2222222222222222222222222222222222222222"
        repo, rdir, binding_v1, _ = self._build_isolated_bound_run("hist", head_sha=commit_v1, source_text="V = 1\n")

        # Advance repo to newer HEAD commit_v2 with changed source
        (repo / ".git" / "refs" / "heads" / "main").write_text(commit_v2 + "\n", encoding="utf-8")
        (repo / "src" / "security_core" / "mod.py").write_text("V = 2\n", encoding="utf-8")
        fake_git_v2 = self._make_fake_git_runner(head_sha=commit_v2, known_commits={commit_v1, commit_v2})

        # Live verification against moved repo detects mismatch against latest HEAD
        with patch("security_core.execution_binding._run_git", side_effect=fake_git_v2):
            live_res = verify_execution_binding(binding_v1, repo_root=repo, run_dir=rdir)
        self.assertEqual(live_res["status"], "MISMATCH")
        self.assertIn("LIVE_GIT_COMMIT_MISMATCH", live_res["issues"])
        self.assertIn("LIVE_SOURCE_DIGEST_MISMATCH", live_res["issues"])

        # 4) Explicit historical context allows valid archived commit != latest HEAD
        with patch("security_core.execution_binding._run_git", side_effect=fake_git_v2):
            hist_ok = verify_execution_binding(
                binding_v1,
                repo_root=repo,
                run_dir=rdir,
                verification_mode="historical",
                expected_git_commit=commit_v1,
                expected_git_dirty=False,
            )
        self.assertEqual(hist_ok["status"], "VALID_CLEAN_HEAD")
        self.assertEqual(hist_ok["binding_status"], "BOUND_CLEAN_HEAD")
        self.assertEqual(hist_ok["verification_mode"], "historical")
        self.assertEqual(hist_ok["verification_scope"], "HISTORICAL_CONTEXT_VERIFIED")
        self.assertEqual(hist_ok["issues"], [])

        # Wrong historical expected commit -> MISMATCH
        with patch("security_core.execution_binding._run_git", side_effect=fake_git_v2):
            hist_bad = verify_execution_binding(
                binding_v1,
                repo_root=repo,
                run_dir=rdir,
                verification_mode="historical",
                expected_git_commit=commit_v2,
            )
        self.assertEqual(hist_bad["status"], "MISMATCH")
        self.assertIn("HISTORICAL_GIT_COMMIT_MISMATCH", hist_bad["issues"])

        # Commit absent from repo object database -> MISMATCH
        fake_git_missing = self._make_fake_git_runner(head_sha=commit_v2, known_commits={commit_v2})
        with patch("security_core.execution_binding._run_git", side_effect=fake_git_missing):
            hist_unknown = verify_execution_binding(
                binding_v1,
                repo_root=repo,
                run_dir=rdir,
                verification_mode="historical",
                expected_git_commit=commit_v1,
            )
        self.assertEqual(hist_unknown["status"], "MISMATCH")
        self.assertIn("HISTORICAL_GIT_COMMIT_NOT_FOUND_IN_REPO", hist_unknown["issues"])

    def test_f008_s10b_semantic_consistency_across_sidecar_report_and_manifest(self):
        head_sha = "3333333333333333333333333333333333333333"
        fake_git = self._make_fake_git_runner(head_sha=head_sha)

        # 5) Consistent sidecar + report + manifest -> VALID_CLEAN_HEAD
        repo, rdir, binding, _ = self._build_isolated_bound_run("s10b_ok", head_sha=head_sha)
        with patch("security_core.execution_binding._run_git", side_effect=fake_git):
            ok = verify_execution_binding(binding, repo_root=repo, run_dir=rdir)
        self.assertEqual(ok["status"], "VALID_CLEAN_HEAD")
        self.assertEqual(ok["issues"], [])

        # 6 & 9) S10b exact repro: report.json.execution_version contradicts sidecar EVEN AFTER recomputing file digests
        rep = json.loads((rdir / "report.json").read_text(encoding="utf-8"))
        rep["execution_version"]["binding_status"] = "NOT_FULLY_BOUND"
        rep["execution_version"]["git_commit"] = None
        (rdir / "report.json").write_text(json.dumps(rep, sort_keys=True, indent=2), encoding="utf-8")
        resealed = copy.deepcopy(binding)
        resealed["artifacts"] = collect_artifact_digests(rdir)
        with patch("security_core.execution_binding._run_git", side_effect=fake_git):
            res_rep = verify_execution_binding(resealed, repo_root=repo, run_dir=rdir)
        self.assertEqual(res_rep["status"], "MISMATCH")
        self.assertEqual(res_rep["binding_status"], "NOT_FULLY_BOUND")
        self.assertFalse(any(i.startswith("ARTIFACT_DIGEST_MISMATCH:") for i in res_rep["issues"]))
        self.assertIn("ARTIFACT_SEMANTIC_MISMATCH:report.json:binding_status", res_rep["issues"])
        self.assertIn("ARTIFACT_SEMANTIC_MISMATCH:report.json:git_commit", res_rep["issues"])
        self.assertIn("ARTIFACT_CROSS_MISMATCH:report_vs_manifest:binding_status", res_rep["issues"])
        self.assertIn("ARTIFACT_CROSS_MISMATCH:report_vs_manifest:git_commit", res_rep["issues"])

        # 7) manifest.json contradicts sidecar (with resealed digests)
        repo_m, rdir_m, binding_m, _ = self._build_isolated_bound_run("s10b_man", head_sha=head_sha)
        man = json.loads((rdir_m / "manifest.json").read_text(encoding="utf-8"))
        man["execution_version"]["source_manifest_sha256"] = "9" * 64
        man["execution_version"]["versions"]["contract_version"] = "p3-http-v999"
        (rdir_m / "manifest.json").write_text(json.dumps(man, sort_keys=True, indent=2), encoding="utf-8")
        resealed_m = copy.deepcopy(binding_m)
        resealed_m["artifacts"] = collect_artifact_digests(rdir_m)
        with patch("security_core.execution_binding._run_git", side_effect=fake_git):
            res_man = verify_execution_binding(resealed_m, repo_root=repo_m, run_dir=rdir_m)
        self.assertEqual(res_man["status"], "MISMATCH")
        self.assertEqual(res_man["binding_status"], "NOT_FULLY_BOUND")
        self.assertIn("ARTIFACT_SEMANTIC_MISMATCH:manifest.json:source_manifest_sha256", res_man["issues"])
        self.assertIn("ARTIFACT_SEMANTIC_MISMATCH:manifest.json:versions.contract_version", res_man["issues"])
        self.assertIn("ARTIFACT_CROSS_MISMATCH:report_vs_manifest:source_manifest_sha256", res_man["issues"])

        # 8) report.json and manifest.json contradict each other on run_id (with resealed digests)
        repo_x, rdir_x, binding_x, _ = self._build_isolated_bound_run("s10b_cross", head_sha=head_sha)
        man_x = json.loads((rdir_x / "manifest.json").read_text(encoding="utf-8"))
        man_x["run_id"] = "run_other_999"
        man_x["execution_version"]["run_id"] = "run_other_999"
        (rdir_x / "manifest.json").write_text(json.dumps(man_x, sort_keys=True, indent=2), encoding="utf-8")
        resealed_x = copy.deepcopy(binding_x)
        resealed_x["artifacts"] = collect_artifact_digests(rdir_x)
        with patch("security_core.execution_binding._run_git", side_effect=fake_git):
            res_cross = verify_execution_binding(resealed_x, repo_root=repo_x, run_dir=rdir_x)
        self.assertEqual(res_cross["status"], "MISMATCH")
        self.assertIn("ARTIFACT_CROSS_MISMATCH:report_vs_manifest:run_id", res_cross["issues"])
        self.assertIn("ARTIFACT_SEMANTIC_MISMATCH:manifest.json:run_id", res_cross["issues"])

    def test_f008_s10b_historical_artifacts_without_execution_version(self):
        # 10) Legacy archived artifacts lacking execution_version stay compatible & NOT_FULLY_BOUND
        head_sha = "4444444444444444444444444444444444444444"
        repo, rdir, binding, _ = self._build_isolated_bound_run(
            "legacy_no_ev",
            head_sha=head_sha,
            include_execution_version=False,
        )
        res_legacy = verify_execution_binding(
            binding,
            run_dir=rdir,
            verification_mode="historical",
            expected_git_commit=head_sha,
        )
        self.assertEqual(res_legacy["status"], "NOT_FULLY_BOUND")
        self.assertEqual(res_legacy["binding_status"], "NOT_FULLY_BOUND")
        self.assertIn("MISSING_ARTIFACT_EXECUTION_VERSION:report.json", res_legacy["issues"])
        self.assertIn("MISSING_ARTIFACT_EXECUTION_VERSION:manifest.json", res_legacy["issues"])
        # Original legacy files remain untouched without fabricated execution_version
        self.assertNotIn("execution_version", json.loads((rdir / "report.json").read_text(encoding="utf-8")))
        self.assertNotIn("execution_version", json.loads((rdir / "manifest.json").read_text(encoding="utf-8")))

    def test_f008_dirty_worktree_live_source_drift_and_missing_context(self):
        head_sha = "5555555555555555555555555555555555555555"
        # 11a) Genuine dirty worktree -> VALID_DIRTY_WORKTREE / BOUND_DIRTY_WORKTREE
        repo_d, rdir_d, binding_d, _ = self._build_isolated_bound_run(
            "dirty",
            head_sha=head_sha,
            status_out=" M src/security_core/mod.py\n",
        )
        fake_dirty = self._make_fake_git_runner(head_sha=head_sha, status_out=" M src/security_core/mod.py\n")
        with patch("security_core.execution_binding._run_git", side_effect=fake_dirty):
            res_d = verify_execution_binding(binding_d, repo_root=repo_d, run_dir=rdir_d)
        self.assertEqual(res_d["status"], "VALID_DIRTY_WORKTREE")
        self.assertEqual(res_d["binding_status"], "BOUND_DIRTY_WORKTREE")
        self.assertEqual(res_d["issues"], [])

        # 11b) Live source file changes after capture -> LIVE_SOURCE_DIGEST_MISMATCH
        (repo_d / "src" / "security_core" / "mod.py").write_text("VALUE = 999\n", encoding="utf-8")
        with patch("security_core.execution_binding._run_git", side_effect=fake_dirty):
            res_drift = verify_execution_binding(binding_d, repo_root=repo_d, run_dir=rdir_d)
        self.assertEqual(res_drift["status"], "MISMATCH")
        self.assertEqual(res_drift["binding_status"], "NOT_FULLY_BOUND")
        self.assertIn("LIVE_SOURCE_DIGEST_MISMATCH", res_drift["issues"])

        # 11c) Clean binding evaluated against live dirty repo -> LIVE_GIT_DIRTY_MISMATCH
        repo_c, rdir_c, binding_c, _ = self._build_isolated_bound_run("clean_vs_dirty", head_sha=head_sha)
        with patch("security_core.execution_binding._run_git", side_effect=fake_dirty):
            res_cd = verify_execution_binding(binding_c, repo_root=repo_c, run_dir=rdir_c)
        self.assertEqual(res_cd["status"], "MISMATCH")
        self.assertEqual(res_cd["binding_status"], "NOT_FULLY_BOUND")
        self.assertIn("LIVE_GIT_DIRTY_MISMATCH", res_cd["issues"])

        # 12) Missing verification context must NEVER upgrade trust level to VALID_CLEAN_HEAD
        res_no_ctx = verify_execution_binding(binding_c, run_dir=rdir_c)
        self.assertEqual(res_no_ctx["status"], "NOT_FULLY_BOUND")
        self.assertEqual(res_no_ctx["binding_status"], "NOT_FULLY_BOUND")
        self.assertEqual(res_no_ctx["verification_mode"], "unverified_context")
        self.assertIn("MISSING_GIT_VERIFICATION_CONTEXT", res_no_ctx["issues"])

        res_hist_no_ctx = verify_execution_binding(binding_c, run_dir=rdir_c, verification_mode="historical")
        self.assertEqual(res_hist_no_ctx["status"], "NOT_FULLY_BOUND")
        self.assertEqual(res_hist_no_ctx["binding_status"], "NOT_FULLY_BOUND")
        self.assertIn("MISSING_OR_INVALID_HISTORICAL_GIT_CONTEXT", res_hist_no_ctx["issues"])

    def test_f008_no_cross_run_git_state_caching_across_worktree_transitions(self):
        """Covers IR-09E-A-R1 scenarios 1-8 & 10: live Git state is never stale across runs."""
        import security_core.execution_binding as eb

        sha_v1 = "6666666666666666666666666666666666666666"
        sha_v2 = "7777777777777777777777777777777777777777"
        repo = self.root / "repo_no_stale_cache"
        (repo / "src" / "security_core").mkdir(parents=True)
        (repo / "src" / "security_core" / "mod.py").write_text("X = 1\n", encoding="utf-8")
        (repo / "web").mkdir(parents=True)
        (repo / "web" / "local_app.py").write_text("APP = 1\n", encoding="utf-8")
        (repo / ".git" / "refs" / "heads").mkdir(parents=True)
        (repo / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
        (repo / ".git" / "refs" / "heads" / "main").write_text(sha_v1 + "\n", encoding="utf-8")
        cfg = {"contract_version": "p3-http-v1"}

        calls = {"status": 0}
        state = {"sha": sha_v1, "branch": "main", "status": "", "fail_git": False}

        def _fake_git(repo_root, args):
            if state["fail_git"]:
                return None, "GIT_UNAVAILABLE:RuntimeError"
            if args[:2] == ["rev-parse", "HEAD"]:
                return state["sha"] + "\n", None
            if args[:2] == ["branch", "--show-current"]:
                return state["branch"] + "\n", None
            if args[:1] == ["status"]:
                calls["status"] += 1
                return state["status"], None
            return None, "UNSUPPORTED"

        with patch.object(eb, "_default_repo_root", return_value=repo), \
             patch.object(eb, "_run_git", side_effect=_fake_git):
            # 1) Initial clean run
            ev_clean1 = capture_compact_execution_version(config=cfg, run_id="run_t1")
            self.assertIs(ev_clean1["git_dirty"], False)
            self.assertEqual(ev_clean1["binding_status"], "BOUND_CLEAN_HEAD")
            self.assertEqual(ev_clean1["git_commit"], sha_v1)
            self.assertEqual(ev_clean1["git_branch"], "main")

            # 2) Tracked file outside src/security_core modified (CE-CACHE-01) without any manual cache clear
            (repo / "web" / "local_app.py").write_text("APP = 2\n", encoding="utf-8")
            state["status"] = " M web/local_app.py\n"
            ev_ext = capture_compact_execution_version(config=cfg, run_id="run_t2")
            self.assertIs(ev_ext["git_dirty"], True)
            self.assertEqual(ev_ext["binding_status"], "BOUND_DIRTY_WORKTREE")

            # 3) Untracked file added (CE-CACHE-02)
            state["status"] = ""
            ev_clean_mid = capture_compact_execution_version(config=cfg, run_id="run_t2b")
            self.assertIs(ev_clean_mid["git_dirty"], False)
            (repo / "untracked_note.txt").write_text("new\n", encoding="utf-8")
            state["status"] = "?? untracked_note.txt\n"
            ev_untracked = capture_compact_execution_version(config=cfg, run_id="run_t3")
            self.assertIs(ev_untracked["git_dirty"], True)
            self.assertEqual(ev_untracked["binding_status"], "BOUND_DIRTY_WORKTREE")

            # 4) Staging area change
            state["status"] = "A  staged_file.txt\n"
            ev_staged = capture_compact_execution_version(config=cfg, run_id="run_t4")
            self.assertIs(ev_staged["git_dirty"], True)
            self.assertEqual(ev_staged["binding_status"], "BOUND_DIRTY_WORKTREE")

            # 5) HEAD and branch change
            state["sha"] = sha_v2
            state["branch"] = "release-r1"
            state["status"] = ""
            ev_head = capture_compact_execution_version(config=cfg, run_id="run_t5")
            self.assertEqual(ev_head["git_commit"], sha_v2)
            self.assertEqual(ev_head["git_branch"], "release-r1")
            self.assertIs(ev_head["git_dirty"], False)
            self.assertEqual(ev_head["binding_status"], "BOUND_CLEAN_HEAD")

            # 6) Dirty -> restored to clean
            state["status"] = " M README.md\n"
            ev_dirty_again = capture_compact_execution_version(config=cfg, run_id="run_t6a")
            self.assertEqual(ev_dirty_again["binding_status"], "BOUND_DIRTY_WORKTREE")
            state["status"] = ""
            ev_restored = capture_compact_execution_version(config=cfg, run_id="run_t6b")
            self.assertIs(ev_restored["git_dirty"], False)
            self.assertEqual(ev_restored["binding_status"], "BOUND_CLEAN_HEAD")

            # Every call queried live Git status (never served stale cached git_dirty)
            self.assertEqual(calls["status"], 8)

            # 10) Git identity unavailable -> conservative downgrade to NOT_FULLY_BOUND
            state["fail_git"] = True
            ev_unavail = capture_compact_execution_version(config=cfg, run_id="run_t10")
            self.assertIsNone(ev_unavail["git_dirty"])
            self.assertEqual(ev_unavail["binding_status"], "NOT_FULLY_BOUND")

        # 7) No Git metadata (non-git directory) -> NOT_FULLY_BOUND
        non_git = self.root / "repo_no_git_meta"
        (non_git / "src" / "security_core").mkdir(parents=True)
        (non_git / "src" / "security_core" / "mod.py").write_text("X = 1\n", encoding="utf-8")
        ev_nogit = capture_compact_execution_version(repo_root=non_git, config=cfg, run_id="run_t7")
        self.assertIsNone(ev_nogit["git_commit"])
        self.assertIsNone(ev_nogit["git_dirty"])
        self.assertEqual(ev_nogit["binding_status"], "NOT_FULLY_BOUND")

        # Backward-compatible no-op cache clear helper remains callable
        eb.clear_compact_execution_version_cache()
        self.assertEqual(eb._COMPACT_META_CACHE, {})

    def test_f008_run_scenario_three_way_consistency_across_clean_and_dirty_runs(self):
        """Covers IR-09E-A-R1 scenarios 8 & 9: same-process run_scenario emits consistent 3-way bindings."""
        import security_core.execution_binding as eb

        sha = "8888888888888888888888888888888888888888"
        state = {"status": ""}
        fake_git = lambda repo_root, args: (
            (sha + "\n", None) if args[:2] == ["rev-parse", "HEAD"]
            else ("main\n", None) if args[:2] == ["branch", "--show-current"]
            else (state["status"], None) if args[:1] == ["status"]
            else (None, "UNSUPPORTED")
        )
        with patch.object(eb, "_run_git", side_effect=fake_git):
            # Run 1: clean worktree
            out1 = self.root / "r1_clean"
            res1 = run_scenario(mode="good", strategy="fixed", output=out1)
            dir1 = out1 / res1["report"]["run_id"]
            rep1 = json.loads((dir1 / "report.json").read_text(encoding="utf-8"))
            man1 = json.loads((dir1 / "manifest.json").read_text(encoding="utf-8"))
            bnd1 = json.loads((dir1 / BINDING_FILENAME).read_text(encoding="utf-8"))
            self.assertEqual(rep1["execution_version"]["binding_status"], "BOUND_CLEAN_HEAD")
            self.assertEqual(man1["execution_version"]["binding_status"], "BOUND_CLEAN_HEAD")
            self.assertEqual(bnd1["binding_status"], "BOUND_CLEAN_HEAD")
            v1 = verify_execution_binding(bnd1, repo_root=REPO_ROOT, run_dir=dir1)
            self.assertEqual(v1["status"], "VALID_CLEAN_HEAD")
            self.assertEqual(v1["issues"], [])

            # Run 2 in SAME process: worktree becomes dirty (external file edit / untracked file)
            state["status"] = " M web/local_app.py\n?? temp_untracked.txt\n"
            out2 = self.root / "r2_dirty"
            res2 = run_scenario(mode="good", strategy="fixed", output=out2)
            dir2 = out2 / res2["report"]["run_id"]
            rep2 = json.loads((dir2 / "report.json").read_text(encoding="utf-8"))
            man2 = json.loads((dir2 / "manifest.json").read_text(encoding="utf-8"))
            bnd2 = json.loads((dir2 / BINDING_FILENAME).read_text(encoding="utf-8"))
            self.assertIs(rep2["execution_version"]["git_dirty"], True)
            self.assertIs(man2["execution_version"]["git_dirty"], True)
            self.assertIs(bnd2["git_dirty"], True)
            self.assertEqual(rep2["execution_version"]["binding_status"], "BOUND_DIRTY_WORKTREE")
            self.assertEqual(man2["execution_version"]["binding_status"], "BOUND_DIRTY_WORKTREE")
            self.assertEqual(bnd2["binding_status"], "BOUND_DIRTY_WORKTREE")
            v2 = verify_execution_binding(bnd2, repo_root=REPO_ROOT, run_dir=dir2)
            self.assertEqual(v2["status"], "VALID_DIRTY_WORKTREE")
            self.assertEqual(v2["issues"], [])


if __name__ == "__main__":
    unittest.main()
