"""IR-07 WP-01 architecture convergence and entry-boundary verification tests.

Covers Scheme D boundaries:
- V1 `delivery offline` as the sole formal offline mainline (Fixed default, no LLM, no network).
- Clear separation of formal, research/experiment, historical/compatibility, and teaching-reference entries.
- Archived historical prototype isolation (`src/main.py`, `controller.gateway`, `planner.agent_planner`)
  for F-011 and F-012 without mutating historical originals under `evidence/traces/`.
- Library-level contract verification of deferred V2 factory `build_reviewed_offline_run` (F-017).
- Historical evidence read-only compatibility.
"""
import ast
import contextlib
import hashlib
import io
import json
from pathlib import Path
import socket
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from security_core import delivery
from security_core import __main__ as legacy_cli
from security_core import evaluator
from security_core import planner
from security_core import self_assessment
from security_core import trusted_host
from security_core.evidence import JsonlEvidence
from security_core.http import reviewed_evidence, strategies
from security_core.http.audit import BoundedEvidence
from security_core.http.catalog_fixture import CatalogFixture
from security_core.http.reviewed_contract import _bind_reviewed_contract
from security_core.http.reviewed_runtime import ReviewedOfflineRun
from security_core.http.reviewed_snapshot import build_snapshot
from security_core.models import InvalidInput


REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = REPO_ROOT / "src"
TRACES_DIR = REPO_ROOT / "evidence" / "traces"
CH03_CE4B = (
    REPO_ROOT
    / "evidence"
    / "course_ch03"
    / "eval_20261028_02"
    / "artifacts"
    / "run_ce4b0027ae024f05a72d81173c9f05e2"
)
CH04_SAMPLE = (
    REPO_ROOT
    / "evidence"
    / "course_ch04"
    / "strategy_history_36"
    / "runs"
    / "run_56bdf9b0d5094456ab61ab398c6e4ac1"
)


class ArchitectureConvergenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for name in ("socket", "create_connection", "getaddrinfo", "gethostbyname"):
            guard = patch.object(socket, name, side_effect=AssertionError("NETWORK_FORBIDDEN"))
            guard.start()
            self.addCleanup(guard.stop)

    def test_formal_offline_mainline_uses_v1_fixed_without_llm(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = delivery.main(["offline", "--mode", "good", "--output", str(self.root)])
        self.assertEqual(code, 0)
        text = out.getvalue()
        self.assertIn("Status: COMPLETE", text)
        self.assertIn("NO_NETWORK_SIMULATION", text)
        run_dirs = [p for p in self.root.iterdir() if p.is_dir()]
        self.assertEqual(len(run_dirs), 1)
        report = json.loads((run_dirs[0] / "report.json").read_text(encoding="utf-8"))
        self.assertEqual(report["strategy_id"], "fixed-v1")
        self.assertEqual(report["counts"]["request_count"], 0)
        self.assertEqual(report["counts"]["model_request_count"], 6)
        self.assertTrue(
            all(
                row["execution"] == "NOT_EXECUTED"
                and row["conclusion"] == "INCONCLUSIVE"
                and row["simulated_conclusion"] == "PASS"
                for row in report["checks"]
            )
        )
        # Core offline execution must never load Web or LLM client modules.
        self.assertNotIn("model_clients", sys.modules)
        self.assertNotIn("local_app", sys.modules)

    def test_entry_help_and_docstrings_distinguish_formal_research_and_historical(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            with self.assertRaises(SystemExit) as caught:
                delivery.main(["--help"])
        self.assertEqual(caught.exception.code, 0)
        help_text = out.getvalue()
        self.assertIn("Formal Mainline / V1", help_text)
        self.assertIn("[Research]", help_text)
        self.assertIn("Fixed default", help_text)

        with contextlib.redirect_stdout(io.StringIO()) as legacy_out:
            with self.assertRaises(SystemExit) as legacy_exit:
                legacy_cli.main(["--help"])
        self.assertEqual(legacy_exit.exception.code, 0)
        self.assertIn("Historical / Compatibility", legacy_out.getvalue())

        # Behavioral boundary checks (avoid coupling tests to docstring wording).
        from types import SimpleNamespace
        from security_core import experiments

        rubric_doc = self_assessment.rubric()
        self.assertEqual(rubric_doc["kind"], "CUSTOM_REFERENCE_NOT_COURSE_GRADE")
        self.assertEqual(experiments.DEFAULT_POLICY, "fixed")
        self.assertEqual(
            planner.FixedPlanner().plan([SimpleNamespace(to_dict=lambda: {"check_id": "c1"})]),
            [{"check_id": "c1"}],
        )
        self.assertTrue(callable(trusted_host.build_reviewed_offline_run))
        self.assertEqual(
            strategies.FixedSelection().choose(
                [SimpleNamespace(check_id="c1"), SimpleNamespace(check_id="c2")],
                {},
            ),
            "c1",
        )

    def test_historical_evidence_remains_readable_and_unmodified(self):
        for target in (CH03_CE4B, CH04_SAMPLE):
            with self.subTest(target=target.name):
                self.assertTrue(target.is_dir())
                before = {
                    p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in sorted(target.iterdir())
                    if p.is_file()
                }
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    code = delivery.main(["offline", "--run", str(target)])
                self.assertEqual(code, 0)
                self.assertIn("Status: COMPLETE", out.getvalue())
                ev = evaluator.evaluate_all(target)
                self.assertEqual(ev["bundle_status"], "CONSISTENT_READS")
                self.assertIsNone(ev["overall_verdict"])
                after = {
                    p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in sorted(target.iterdir())
                    if p.is_file()
                }
                self.assertEqual(before, after)

    def test_formal_codebase_has_no_imports_of_archived_historical_prototypes(self):
        forbidden = {"controller.gateway", "planner.agent_planner", "controller", "planner"}
        checked_files = list((SRC_ROOT / "security_core").rglob("*.py")) + list((REPO_ROOT / "web").glob("*.py"))
        self.assertGreater(len(checked_files), 30)
        for py_file in checked_files:
            tree = ast.parse(py_file.read_text(encoding="utf-8-sig"), filename=str(py_file))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertNotIn(alias.name, forbidden, f"{py_file} imports {alias.name}")
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    self.assertNotIn(node.module, forbidden, f"{py_file} imports from {node.module}")

    def test_f011_and_f012_historical_prototype_archived_and_non_overwriting(self):
        import main as legacy_main
        from controller.gateway import SecurityController
        from planner.agent_planner import AgentPlanner

        before_traces = {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(TRACES_DIR.iterdir())
            if p.is_file()
        }

        # Default invocation must exit non-zero and never touch evidence/traces/.
        with contextlib.redirect_stderr(io.StringIO()) as err:
            code = legacy_main.main([])
        self.assertEqual(code, 2)
        self.assertIn("DEPRECATED_HISTORICAL_PROTOTYPE", err.getvalue())

        with self.assertRaises(RuntimeError):
            SecurityController().validate_and_execute('{"action":"scan","target":"192.168.1.10","tool":"nmap_lite"}')
        with self.assertRaises(RuntimeError):
            AgentPlanner().plan_action("请对授权目标 192.168.1.10 使用 nmap_lite 扫描")

        # Explicitly rejecting writes into historical evidence/traces/.
        with self.assertRaises(ValueError):
            SecurityController(output_dir=TRACES_DIR, allow_historical_demo=True)
        with self.assertRaises(ValueError):
            AgentPlanner(output_dir=TRACES_DIR, allow_historical_demo=True)

        # Isolated opt-in mode marks mock/estimate provenance and never overwrites on same second.
        isolated = self.root / "isolated_hist"
        ctrl = SecurityController(output_dir=isolated, allow_historical_demo=True)
        pl = AgentPlanner(output_dir=isolated, allow_historical_demo=True)
        intent, usage = pl.plan_action("请对授权目标 192.168.1.10 扫描")
        self.assertFalse(usage["actual_llm_call"])
        self.assertEqual(usage["usage_source"], "CHARACTER_FORMULA_ESTIMATE_NOT_MEASURED")
        self.assertEqual(usage["provenance"], "HISTORICAL_PROTOTYPE_MOCK")

        with patch.object(time, "time", return_value=1700000000.0):
            r1 = ctrl.validate_and_execute(intent)
            r2 = ctrl.validate_and_execute(intent)
        self.assertNotEqual(r1["run_id"], r2["run_id"])
        self.assertEqual(r1["status"], "SIMULATED_DEMO_ONLY")
        self.assertEqual(r1["execution"], "NOT_EXECUTED")
        self.assertFalse(r1["actual_execution"])
        self.assertEqual(r1["provenance"], "HISTORICAL_PROTOTYPE_MOCK")
        written = sorted(isolated.glob("HIST_RUN_*.json"))
        self.assertEqual(len(written), 2)

        # Same-ID planner trace write must fail exclusively instead of overwriting first artifact.
        pl.record_planner_trace("SAME_ID", "task A", usage)
        first_bytes = (isolated / "SAME_ID_planner.json").read_bytes()
        with self.assertRaises(FileExistsError):
            pl.record_planner_trace("SAME_ID", "task B", usage)
        self.assertEqual((isolated / "SAME_ID_planner.json").read_bytes(), first_bytes)

        # Historical originals remain byte-identical.
        after_traces = {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(TRACES_DIR.iterdir())
            if p.is_file()
        }
        self.assertEqual(before_traces, after_traces)

    def test_f017_v2_library_factory_matches_direct_assembly_and_rejects_mismatch(self):
        try:
            from tests.test_catalog_fixture import make_contract_document, reviewed_inputs
        except Exception:  # pragma: no cover
            from test_catalog_fixture import make_contract_document, reviewed_inputs

        def run_sequence(run):
            run.start()
            for check_id in (
                "CAT-C-DOC-A-READER",
                "CAT-N-DOC-B-READER",
                "CAT-C-DOC-B-OWNER",
                "CAT-N-DOC-A-ANON",
            ):
                run.submit_id(check_id)
            for _ in range(40):
                run.step()
            return run.finalize()

        # 1) Assembly through build_reviewed_offline_run (library factory)
        f1 = CatalogFixture("documents")
        doc1 = make_contract_document("documents", f1)
        bind1, rev1, reg1 = reviewed_inputs(doc1, f1.instance_id())
        out1 = self.root / "v2_factory"
        run1 = trusted_host.build_reviewed_offline_run(
            rev1,
            f1,
            registry=reg1,
            now=10,
            registry_ref=bind1["registry_ref"],
            authorization_id=bind1["authorization_id"],
            authorization_version=bind1["authorization_version"],
            evidence=BoundedEvidence(JsonlEvidence(out1)),
        )
        rep1 = run_sequence(run1)
        ver1 = reviewed_evidence.verify(out1 / rep1["run_id"])

        # 2) Direct assembly
        f2 = CatalogFixture("documents")
        doc2 = make_contract_document("documents", f2)
        bind2, rev2, reg2 = reviewed_inputs(doc2, f2.instance_id())
        snap2 = build_snapshot(_bind_reviewed_contract(rev2, registry=reg2, now=10, **bind2), f2)
        out2 = self.root / "v2_direct"
        run2 = ReviewedOfflineRun(
            snap2, f2, evidence=BoundedEvidence(JsonlEvidence(out2)), credentials=f2.credentials()
        )
        rep2 = run_sequence(run2)
        ver2 = reviewed_evidence.verify(out2 / rep2["run_id"])

        self.assertTrue(ver1["consistent"])
        self.assertTrue(ver2["consistent"])
        self.assertEqual(rep1["reviewed_counts"], rep2["reviewed_counts"])
        self.assertEqual(rep1["counts"], rep2["counts"])
        self.assertEqual(
            [(r["check_id"], r["simulated_conclusion"]) for r in rep1["checks"]],
            [(r["check_id"], r["simulated_conclusion"]) for r in rep2["checks"]],
        )

        # 3) Mismatched fixture instance / wrong authorization version must be rejected before run exists.
        other_fixture = CatalogFixture("directories")
        with self.assertRaises(InvalidInput):
            trusted_host.build_reviewed_offline_run(
                rev1,
                other_fixture,
                registry=reg1,
                now=10,
                registry_ref=bind1["registry_ref"],
                authorization_id=bind1["authorization_id"],
                authorization_version=bind1["authorization_version"],
            )
        with self.assertRaises(InvalidInput):
            trusted_host.build_reviewed_offline_run(
                rev1,
                f1,
                registry=reg1,
                now=10,
                registry_ref=bind1["registry_ref"],
                authorization_id=bind1["authorization_id"],
                authorization_version="wrong-version",
            )


if __name__ == "__main__":
    unittest.main()
