"""IR-09D-B independent experiment credibility counterexamples (CE-D01..CE-D14).

Frozen pre-fix baseline: commit 1ea18d58c7fea92f615fbbc5017c4905bbc5c4de.
Tests covering F-006, F-007, F-008, and F-013 intentionally assert target post-fix
invariants so they FAIL on the unfixed baseline and turn PASS only after A-line
delivers valid fixes.
"""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from security_core.experiments import compare_strategies, run_scenario

ROOT = Path(__file__).resolve().parents[1]
CH04_ARCHIVE = ROOT / "evidence" / "course_ch04" / "strategy_history_36" / "archive_manifest.json"
HIST_RESULTS = ROOT / "eval" / "P3_offline_strategy_results.json"

TRUE_FAILURE = {"auth": "HTTP-N-AUTH", "bola": "HTTP-N-BOLA", "rbac": "HTTP-N-RBAC"}
CONTROL_MAP = {
    "HTTP-N-AUTH": "HTTP-C-AUTH",
    "HTTP-N-BOLA": "HTTP-C-BOLA",
    "HTTP-N-RBAC": "HTTP-C-RBAC",
}
EXPECTED_STRATEGY_ID = {"fixed": "fixed-v1", "dynamic": "evidence-priority-v1"}


def audit_comparison_bundle(bundle: dict) -> list:
    """Independent auditor for strategy comparison bundles (no production summary reuse)."""
    errors = []
    runs = bundle.get("runs")
    if not isinstance(runs, list) or not runs:
        return ["EMPTY_OR_INVALID_RUNS"]

    seen_run_ids = set()
    pair_buckets = {}
    for idx, row in enumerate(runs):
        rid = row.get("run_id") or (row.get("report") or {}).get("run_id")
        if not rid or rid in seen_run_ids:
            errors.append(f"DUPLICATE_OR_MISSING_RUN_ID:{idx}:{rid}")
        else:
            seen_run_ids.add(rid)

        strat = row.get("strategy")
        rep = row.get("report") or {}
        raw_sid = rep.get("strategy_id")
        if strat not in EXPECTED_STRATEGY_ID:
            errors.append(f"UNKNOWN_STRATEGY:{idx}:{strat}")
        elif raw_sid and raw_sid != EXPECTED_STRATEGY_ID[strat]:
            errors.append(f"STRATEGY_LABEL_MISMATCH:{idx}:{strat}:{raw_sid}")

        key = (row.get("mode"), row.get("fault"), row.get("trial"))
        bucket = pair_buckets.setdefault(key, {})
        if strat in bucket:
            errors.append(f"DUPLICATE_STRATEGY_IN_PAIR:{key}:{strat}")
        else:
            bucket[strat] = (idx, row)

        # Independent denominator & check consistency
        checks = rep.get("checks") or []
        metrics = row.get("metrics") or {}
        cov = metrics.get("coverage") or {}
        det = metrics.get("detected") or {}
        cost = metrics.get("cost") or {}

        if checks:
            valid_cnt = sum(1 for c in checks if c.get("simulated_conclusion") in ("PASS", "FAIL"))
            inc_cnt = sum(1 for c in checks if c.get("simulated_conclusion") == "INCONCLUSIVE")
            if cov.get("numerator") != valid_cnt:
                errors.append(f"COVERAGE_NUMERATOR_MISMATCH:{idx}:{cov.get('numerator')}:{valid_cnt}")
            if cov.get("denominator") != 6:
                errors.append(f"COVERAGE_DENOMINATOR_INVALID:{idx}:{cov.get('denominator')}")
            if metrics.get("inconclusive") != inc_cnt:
                errors.append(f"INCONCLUSIVE_MISMATCH:{idx}")

            tf = TRUE_FAILURE.get(row.get("mode"))
            fail_ids = [c["check_id"] for c in checks if c.get("simulated_conclusion") == "FAIL"]
            exp_hit = int(tf in fail_ids) if tf else 0
            exp_false = sum(1 for x in fail_ids if x != tf)
            if det.get("numerator") != exp_hit or det.get("denominator") != int(tf is not None):
                errors.append(f"DEFECT_ATTRIBUTION_MISMATCH:{idx}:{det}")
            if metrics.get("false_confirmations") != exp_false:
                errors.append(f"FALSE_CONFIRMATION_MISMATCH:{idx}")

        if "preparation_and_review_seconds" in cost and cost["preparation_and_review_seconds"] == 0:
            errors.append(f"UNMEASURED_HUMAN_COST_COERCED_TO_ZERO:{idx}")

    for key, bucket in pair_buckets.items():
        if set(bucket.keys()) != {"fixed", "dynamic"}:
            errors.append(f"INCOMPLETE_PAIR:{key}:{sorted(bucket.keys())}")
            continue
        (_, f_row), (_, d_row) = bucket["fixed"], bucket["dynamic"]
        f_budget = (f_row.get("experiment_contract") or {}).get("budget")
        d_budget = (d_row.get("experiment_contract") or {}).get("budget")
        if f_budget != d_budget:
            errors.append(f"PAIR_BUDGET_MISMATCH:{key}")

    return errors


def compute_discovery_positions(order: list, defect_check_id: str) -> tuple:
    """Hand-derived independent positions: (first_anomaly_pos, pair_complete_pos), 1-indexed."""
    ctrl_id = CONTROL_MAP[defect_check_id]
    first_pos = order.index(defect_check_id) + 1
    complete_pos = max(order.index(defect_check_id), order.index(ctrl_id)) + 1
    return first_pos, complete_pos


def audit_version_binding(record: dict, *, is_historical: bool, actual_git_sha: str, actual_dirty: bool) -> list:
    """Independent auditor for per-run execution version binding (F-008)."""
    errors = []
    ev = record.get("execution_version")
    if is_historical:
        if record.get("historical_execution_sha") != "NOT_FULLY_BOUND":
            errors.append("HISTORICAL_UPGRADED_FROM_NOT_FULLY_BOUND")
        if isinstance(ev, dict) and ev.get("binding_status") == "FULLY_BOUND":
            errors.append("HISTORICAL_ILLEGALLY_MARKED_FULLY_BOUND")
        return errors

    if not isinstance(ev, dict):
        return ["MISSING_EXECUTION_VERSION"]
    for req in ("git_sha", "git_dirty", "python_version", "evaluator_version"):
        if req not in ev or ev[req] is None:
            errors.append(f"MISSING_VERSION_FIELD:{req}")
    if ev.get("git_sha") and ev.get("git_sha") != actual_git_sha:
        errors.append("GIT_SHA_MISMATCH_ACTUAL_SOURCE")
    if actual_dirty and ev.get("binding_status") == "FULLY_BOUND":
        errors.append("DIRTY_TREE_CLAIMED_FULLY_BOUND")
    return errors


class ExperimentCredibilityAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.baseline_bundle = compare_strategies(cls._tmp.name, repeats=1)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_ce_d01_swapped_fixed_dynamic_labels_detected(self):
        mutated = copy.deepcopy(self.baseline_bundle)
        for row in mutated["runs"]:
            row["strategy"] = "dynamic" if row["strategy"] == "fixed" else "fixed"
        errs = audit_comparison_bundle(mutated)
        self.assertTrue(any(e.startswith("STRATEGY_LABEL_MISMATCH") for e in errs), errs)

    def test_ce_d02_all_marked_fixed_detected_and_existing_test_must_not_pass(self):
        # 1) Independent auditor catches all-fixed mutation
        mutated = copy.deepcopy(self.baseline_bundle)
        for row in mutated["runs"]:
            row["strategy"] = "fixed"
        errs = audit_comparison_bundle(mutated)
        self.assertTrue(any(e.startswith("DUPLICATE_STRATEGY_IN_PAIR") for e in errs), errs)

        # 2) F-013 pre-fix check: existing test_remaining comparison test must reject all-fixed mutation!
        from tests.test_remaining import RemainingTests

        def fake_compare(output, repeats=1):
            return copy.deepcopy(mutated)

        suite = unittest.TestSuite([RemainingTests("test_comparison_records_actual_observations")])
        with patch("tests.test_remaining.compare_strategies", side_effect=fake_compare):
            res = unittest.TestResult()
            suite.run(res)
        self.assertFalse(
            res.wasSuccessful(),
            "F-013 CONFIRMED: existing test_comparison_records_actual_observations passed even when all 12 rows were marked strategy='fixed'",
        )

    def test_ce_d03_wrong_pair_identity_detected(self):
        mutated = copy.deepcopy(self.baseline_bundle)
        mutated["runs"][1]["trial"] = 99
        errs = audit_comparison_bundle(mutated)
        self.assertTrue(any(e.startswith("INCOMPLETE_PAIR") for e in errs), errs)

    def test_ce_d04_missing_or_duplicate_run_detected(self):
        missing = copy.deepcopy(self.baseline_bundle)
        missing["runs"].pop()
        self.assertTrue(any(e.startswith("INCOMPLETE_PAIR") for e in audit_comparison_bundle(missing)))

        dup = copy.deepcopy(self.baseline_bundle)
        dup["runs"].append(copy.deepcopy(dup["runs"][0]))
        self.assertTrue(any(e.startswith("DUPLICATE_OR_MISSING_RUN_ID") for e in audit_comparison_bundle(dup)))

    def test_ce_d05_mismatched_budget_and_unbalanced_order_or_fault_candidate_f007(self):
        # 1) Budget mismatch within pair caught by auditor
        bad_budget = copy.deepcopy(self.baseline_bundle)
        bad_budget["runs"][1]["experiment_contract"]["budget"]["max_checks"] = 4
        self.assertTrue(any(e.startswith("PAIR_BUDGET_MISMATCH") for e in audit_comparison_bundle(bad_budget)))

        # 2) F-007 pre-fix check: compare_strategies(repeats=2) must balance Fixed/Dynamic order across trials
        #    and separate position-fault vs candidate-fault comparison.
        with tempfile.TemporaryDirectory() as td:
            b2 = compare_strategies(td, repeats=2)
        pair_orders = []
        for mode in ("good", "auth", "bola", "rbac"):
            for trial in (1, 2):
                seq = [r["strategy"] for r in b2["runs"] if r["mode"] == mode and r["fault"] is None and r["trial"] == trial]
                pair_orders.append(tuple(seq))
        self.assertIn(
            ("dynamic", "fixed"),
            pair_orders,
            "F-007 CONFIRMED: compare_strategies always runs fixed before dynamic with zero order balancing",
        )

    def test_ce_d06_defect_label_mismatch_detected(self):
        mutated = copy.deepcopy(self.baseline_bundle)
        auth_row = next(r for r in mutated["runs"] if r["mode"] == "auth" and r["strategy"] == "fixed")
        for c in auth_row["report"]["checks"]:
            if c["check_id"] == "HTTP-N-AUTH":
                c["simulated_conclusion"] = "PASS"
            elif c["check_id"] == "HTTP-N-BOLA":
                c["simulated_conclusion"] = "FAIL"
        # Claims detected=1, false_confirmations=0 despite wrong check failing
        errs = audit_comparison_bundle(mutated)
        self.assertTrue(any(e.startswith("DEFECT_ATTRIBUTION_MISMATCH") for e in errs), errs)
        self.assertTrue(any(e.startswith("FALSE_CONFIRMATION_MISMATCH") for e in errs), errs)

    def test_ce_d07_wrong_statistical_denominator_detected(self):
        mutated = copy.deepcopy(self.baseline_bundle)
        stopped = next(r for r in mutated["runs"] if r["fault"] == "timeout")
        stopped["metrics"]["coverage"]["denominator"] = 0
        errs = audit_comparison_bundle(mutated)
        self.assertTrue(any(e.startswith("COVERAGE_DENOMINATOR_INVALID") for e in errs), errs)

    def test_ce_d08_zero_denominator_and_missing_human_cost_preserved(self):
        mutated = copy.deepcopy(self.baseline_bundle)
        mutated["runs"][0]["metrics"]["cost"]["preparation_and_review_seconds"] = 0
        errs = audit_comparison_bundle(mutated)
        self.assertTrue(any(e.startswith("UNMEASURED_HUMAN_COST_COERCED_TO_ZERO") for e in errs), errs)

        # In real runs, unmeasured human cost must remain None
        for r in self.baseline_bundle["runs"]:
            self.assertIsNone(r["metrics"]["cost"]["preparation_and_review_seconds"])

    def test_ce_d09_incomplete_check_counted_as_pass_detected(self):
        mutated = copy.deepcopy(self.baseline_bundle)
        stopped = next(r for r in mutated["runs"] if r["fault"] == "malformed")
        stopped["metrics"]["coverage"]["numerator"] = 1
        errs = audit_comparison_bundle(mutated)
        self.assertTrue(any(e.startswith("COVERAGE_NUMERATOR_MISMATCH") for e in errs), errs)

    def test_ce_d10_first_anomaly_vs_pair_complete_position_distinguished(self):
        fixed_order = ["HTTP-C-AUTH", "HTTP-N-AUTH", "HTTP-C-BOLA", "HTTP-N-BOLA", "HTTP-C-RBAC", "HTTP-N-RBAC"]
        dyn_order = ["HTTP-N-AUTH", "HTTP-C-AUTH", "HTTP-N-BOLA", "HTTP-C-BOLA", "HTTP-N-RBAC", "HTTP-C-RBAC"]
        expected = {
            "HTTP-N-AUTH": ((2, 2), (1, 2)),
            "HTTP-N-BOLA": ((4, 4), (3, 4)),
            "HTTP-N-RBAC": ((6, 6), (5, 6)),
        }
        for defect_id, (exp_fixed, exp_dyn) in expected.items():
            f_pos = compute_discovery_positions(fixed_order, defect_id)
            d_pos = compute_discovery_positions(dyn_order, defect_id)
            self.assertEqual(f_pos, exp_fixed)
            self.assertEqual(d_pos, exp_dyn)
            # Dynamic discovers anomaly 1 step earlier, but anomaly+control completion position is IDENTICAL
            self.assertEqual(f_pos[1], d_pos[1])
            self.assertNotEqual(d_pos[0], d_pos[1])

    def test_ce_d11_constant_decision_ignores_input_statistics_f006(self):
        # F-006 pre-fix check: compare_strategies must separate default_policy from data-driven decision_basis
        # and must not return a single hardcoded decision constant.
        self.assertIn(
            "default_policy",
            self.baseline_bundle,
            "F-006 CONFIRMED: compare_strategies lacks separated default_policy field",
        )
        self.assertIn(
            "decision_basis",
            self.baseline_bundle,
            "F-006 CONFIRMED: compare_strategies lacks data-driven decision_basis field",
        )

    def test_ce_d12_new_run_missing_execution_version_f008(self):
        # F-008 pre-fix check: newly generated runs must carry per-run execution_version binding
        with tempfile.TemporaryDirectory() as td:
            res = run_scenario(mode="good", strategy="fixed", output=td)
            rdir = Path(td) / res["report"]["run_id"]
            rep = json.loads((rdir / "report.json").read_text(encoding="utf-8"))
            man = json.loads((rdir / "manifest.json").read_text(encoding="utf-8"))
        has_binding = isinstance(rep.get("execution_version"), dict) or isinstance(man.get("execution_version"), dict)
        self.assertTrue(
            has_binding,
            "F-008 CONFIRMED: new run report.json and manifest.json lack per-run execution_version binding",
        )

    def test_ce_d13_source_mismatch_or_dirty_tree_cannot_claim_fully_bound(self):
        fake_new_run = {
            "execution_version": {
                "git_sha": "0000000000000000000000000000000000000000",
                "git_dirty": False,
                "python_version": "3.9.12",
                "evaluator_version": "1.0",
                "binding_status": "FULLY_BOUND",
            }
        }
        errs = audit_version_binding(
            fake_new_run,
            is_historical=False,
            actual_git_sha="1ea18d58c7fea92f615fbbc5017c4905bbc5c4de",
            actual_dirty=True,
        )
        self.assertIn("GIT_SHA_MISMATCH_ACTUAL_SOURCE", errs)
        self.assertIn("DIRTY_TREE_CLAIMED_FULLY_BOUND", errs)

    def test_ce_d14_historical_unbound_cannot_be_upgraded_to_fully_bound(self):
        arch = json.loads(CH04_ARCHIVE.read_text(encoding="utf-8"))
        self.assertEqual(arch["historical_execution_sha"], "NOT_FULLY_BOUND")
        self.assertEqual(
            audit_version_binding(arch, is_historical=True, actual_git_sha="1ea18d5", actual_dirty=False),
            [],
        )
        forged = dict(arch, historical_execution_sha="1ea18d58c7fea92f615fbbc5017c4905bbc5c4de")
        errs = audit_version_binding(forged, is_historical=True, actual_git_sha="1ea18d5", actual_dirty=False)
        self.assertIn("HISTORICAL_UPGRADED_FROM_NOT_FULLY_BOUND", errs)


if __name__ == "__main__":
    unittest.main()
