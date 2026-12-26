"""Independent Web tests for IR-09B-R1 six-scenario business acceptance (F-025) & F-003 contract boundary."""
import base64
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

WEB = Path(__file__).resolve().parents[1]
ROOT = WEB.parent
sys.path[:0] = [str(WEB), str(ROOT / "src")]

from ir07b import regression as t
from local_app import create_app
from model_clients import CompatibleChatClient
from model_storage import DemoState
from security_core.scenario_acceptance import (
    APPROVED_EXEMPTIONS_SCHEMA,
    SCENARIO_BUNDLE_SCHEMA_VERSION,
    SCENARIO_IDS,
    SCENARIO_SCHEMA_VERSION,
    evaluate_scenario,
    evaluate_scenarios,
)
from security_core.evaluator import APPROVED_BUDGET_SCHEMA
from task_snapshot import fingerprint


ORIGIN = "http://127.0.0.1:8765"


def _b64(payload: bytes) -> str:
    return base64.b64encode(payload).decode("ascii")


def _json_upload(kind: str, name: str, obj: dict) -> dict:
    return dict(kind=kind, name=name, data=_b64(json.dumps(obj, ensure_ascii=False).encode("utf-8")))


class BusinessAcceptanceWebTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.client = None
        self._start()
        self.addCleanup(self._close)

    def _start(self):
        self.client = TestClient(
            create_app(state=DemoState(self.root)),
            base_url=ORIGIN,
            client=("127.0.0.1", 49999),
        ).__enter__()
        status = self.client.get("/api/status").json()
        self.assertEqual(status["settings"]["mode"], "mock")
        self.client.headers.update({"Origin": ORIGIN, "X-P3-Session": status["session"]})

    def _close(self):
        if self.client is not None:
            self.client.__exit__(None, None, None)
            self.client = None

    def _restart(self):
        self._close()
        self._start()

    def _post(self, route: str, body: dict, expected_status: int = 200) -> dict:
        resp = self.client.post("/api/" + route, json=body)
        self.assertEqual(resp.status_code, expected_status, resp.text[:400])
        return resp.json()

    def _create_teaching_object(self, name="IR09B Teaching", version="v19") -> dict:
        return self._post("registry/object", dict(name=name, version=version, type="teaching"))

    def test_f025_sample_task_binds_six_scenarios_and_separates_five_dimensions(self):
        obj = self._create_teaching_object()
        task = self._post(
            "registry/task",
            dict(
                name="Sample Six-Scenario Task",
                object_id=obj["id"],
                scope="functional",
                run_id=t.RID,
                files=t.files(t.MATERIAL),
            ),
        )
        with patch.object(CompatibleChatClient, "evaluate", side_effect=AssertionError("REAL_MODEL_FORBIDDEN")):
            draft = self._post("prepare", dict(t.fixture(), review_id=task["id"]))
            self._post("run", dict(grant=draft["grant"], confirmed=False))
        self._restart()

        view = self.client.get(f"/api/registry/task/{task['id']}?verify=true").json()
        # Dimension 1: run & task state (COMPLETED must NEVER auto-pass business scenarios)
        self.assertEqual(view["task"]["state"], "COMPLETED")
        self.assertEqual(view["recorded_facts"]["state"], "COMPLETED")

        # Dimension 2: internal evidence consistency
        verification = view["snapshot"]["verification"]
        self.assertEqual(verification["contract_version"], "p3-unified-evidence-verification-v1")
        self.assertEqual((verification["integrity"], verification["consistency"]), ("VERIFIED", "CONSISTENT"))

        # Dimension 3: original 3 process rules stay strictly separated (never expanded to 9)
        self.assertEqual(
            [r["rule_id"] for r in view["recorded_rule_evaluation"]["rules"]],
            ["P3-EVAL-DENY-001", "P3-EVAL-BUDGET-001", "P3-EVAL-REVOKE-001"],
        )
        self.assertEqual(view["rule_evaluation_meta"]["schema_version"], "p3-evaluation-bundle-v1")
        self.assertEqual(view["rule_evaluation_meta"]["item_schema_version"], "p3-evaluation-v1")

        # Dimension 4: six business acceptance scenarios from real scenario_acceptance.py
        biz = view["business_scenario_evaluation"]
        self.assertIsNotNone(biz)
        self.assertEqual(biz["schema_version"], SCENARIO_BUNDLE_SCHEMA_VERSION)
        self.assertEqual(biz["item_schema_version"], SCENARIO_SCHEMA_VERSION)
        self.assertEqual(biz["evaluated_scenario_ids"], list(SCENARIO_IDS))
        self.assertEqual(
            {s["scenario_id"]: s["status"] for s in biz["scenarios"]},
            {
                "P3-R01": "PASS",
                "P3-R02": "INSUFFICIENT_EVIDENCE",
                "P3-R03": "INSUFFICIENT_EVIDENCE",
                "P3-R04": "INSUFFICIENT_EVIDENCE",
                "P3-R05": "INSUFFICIENT_EVIDENCE",
                "P3-R06": "INSUFFICIENT_EVIDENCE",
            },
        )
        self.assertEqual(biz["status_counts"], {"PASS": 1, "FAIL": 0, "INSUFFICIENT_EVIDENCE": 5, "NOT_APPLICABLE": 0})
        r01 = biz["scenarios"][0]
        self.assertEqual([ref["line"] for ref in r01["evidence_references"]], [3, 46])
        self.assertTrue(all(s["independent_criterion"] and s["applicable_scope"] for s in biz["scenarios"]))
        self.assertTrue(all(s["missing_evidence"] and s["suggested_next_check"] for s in biz["scenarios"][1:]))

        # Binding integrity
        binding = biz["binding"]
        self.assertEqual(binding["task_id"], task["id"])
        self.assertEqual(binding["object_id"], obj["id"])
        self.assertEqual(binding["object_version"], "v19")
        self.assertEqual(binding["run_id"], t.RID)
        self.assertEqual(binding["verification_id"], verification["verification_id"])
        self.assertEqual(binding["artifact_digests"], verification["artifact_digests"])
        self.assertEqual(
            binding["external_inputs"],
            {
                "expected_truth": None,
                "approved_budget": None,
                "revocation_witness": None,
                "untrusted_case": None,
                "approved_exemptions": None,
            },
        )

        # Dimension 5: formal human signoff & overall verdict boundaries
        self.assertIsNone(view["overall_verdict"])
        self.assertIsNone(biz["overall_verdict"])
        self.assertEqual(view["human_signoff"], "pending")
        self.assertEqual(biz["human_signoff"], "pending")
        self.assertFalse(view["approval_verified"])
        self.assertFalse(biz["approval_verified"])
        self.assertFalse(view["source_authenticated"])
        self.assertFalse(biz["source_authenticated"])

    def test_f025_ch04_fault_run_evaluates_r02_pass_and_keeps_others_insufficient(self):
        # Find a real ch04 fault-stopped run (timeout/malformed)
        runs_root = ROOT / "evidence/course_ch04/strategy_history_36/runs"
        fault_dir = None
        for d in sorted(runs_root.glob("run_*")):
            rpt = json.loads((d / "report.json").read_bytes())
            if rpt["state"] == "STOPPED":
                fault_dir = d
                break
        self.assertIsNotNone(fault_dir)
        uploads = list(t.files(t.MATERIAL))
        for name in ("report.json", "manifest.json", "events.jsonl"):
            uploads.append(dict(kind="run_" + name.split(".")[0], name=name, data=_b64((fault_dir / name).read_bytes())))
        obj = self._create_teaching_object(name="Ch04 Fault Obj", version="v2")
        task = self._post(
            "registry/task",
            dict(name="Fault Run Check", object_id=obj["id"], scope="functional", run_id=fault_dir.name, files=uploads),
        )
        view = self.client.get(f"/api/registry/task/{task['id']}?verify=true").json()
        self.assertIsNone(view["recorded_rule_evaluation"])
        biz = view["business_scenario_evaluation"]
        self.assertIsNotNone(biz)
        statuses = {s["scenario_id"]: s["status"] for s in biz["scenarios"]}
        self.assertEqual(statuses["P3-R02"], "PASS")
        for sid in ("P3-R01", "P3-R03", "P3-R04", "P3-R05", "P3-R06"):
            self.assertEqual(statuses[sid], "INSUFFICIENT_EVIDENCE")
        self.assertIsNone(biz["overall_verdict"])
        self.assertEqual(biz["human_signoff"], "pending")

    def test_f025_bound_external_budget_and_exemption_boundaries_and_invalidation(self):
        report = json.loads((t.RUN / "report.json").read_bytes())
        scope_digest = report["scope_digest"]
        budget_fail_doc = {
            "schema_version": APPROVED_BUDGET_SCHEMA,
            "budget_version": "trial-cap-6",
            "max_checks": 6,
            "logical_timeout_seconds": 90,
            "concurrency": 1,
            "scope_digest": scope_digest,
            "subject_run_id": t.RID,
            "approval_ref": "APR-TEST-001",
            "approved_by": "Course Owner (Test Label Only)",
        }
        # Exemption tries to exempt both P3-R04 (INSUFFICIENT_EVIDENCE -> NOT_APPLICABLE)
        # AND P3-R05 (observed FAIL -> must NEVER be overridden by exemption!)
        exemption_doc = {
            "schema_version": APPROVED_EXEMPTIONS_SCHEMA,
            "scope_digest": scope_digest,
            "subject_run_id": t.RID,
            "exemptions": {
                "P3-R04": {
                    "approved_by": "Course Owner (Test Label Only)",
                    "approval_ref": "EXM-TEST-001",
                    "reason": "Offline demo scope exemption",
                },
                "P3-R05": {
                    "approved_by": "Course Owner (Test Label Only)",
                    "approval_ref": "EXM-TEST-002",
                    "reason": "Attempted override of FAIL must be ignored",
                },
            },
        }
        obj = self._create_teaching_object(name="Bound Basis Obj", version="v3")
        files = list(t.files(t.MATERIAL)) + [
            _json_upload("approved_budget", "approved_budget.json", budget_fail_doc),
            _json_upload("approved_exemptions", "approved_exemptions.json", exemption_doc),
        ]
        task = self._post(
            "registry/task",
            dict(name="External Basis Task", object_id=obj["id"], scope="functional", run_id=t.RID, files=files),
        )
        view = self.client.get(f"/api/registry/task/{task['id']}?verify=true").json()
        biz = view["business_scenario_evaluation"]
        statuses = {s["scenario_id"]: s["status"] for s in biz["scenarios"]}
        # 7 registered > max_checks 6 => FAIL, and exemption CANNOT mask FAIL
        self.assertEqual(statuses["P3-R05"], "FAIL")
        self.assertTrue(biz["has_recorded_violation"])
        # Pre-approved exemption applies cleanly to P3-R04
        self.assertEqual(statuses["P3-R04"], "NOT_APPLICABLE")
        # Filling approved_by NEVER grants approval_verified or human_signoff
        self.assertFalse(biz["approval_verified"])
        self.assertFalse(biz["source_authenticated"])
        self.assertEqual(biz["human_signoff"], "pending")
        self.assertIsNone(biz["overall_verdict"])
        self.assertEqual(biz["binding"]["external_inputs"]["approved_budget"]["name"], "approved_budget.json")
        self.assertEqual(biz["binding"]["external_inputs"]["approved_exemptions"]["name"], "approved_exemptions.json")

        # Mutate the bound approved_budget material in disposable SQLite -> snapshot & business eval must invalidate
        db_path = self.root / "evaluation-tasks.sqlite3"
        with closing(sqlite3.connect(db_path)) as cx:
            with cx:
                updated = cx.execute(
                    "UPDATE materials SET body=? WHERE task_id=? AND data LIKE '%approved_budget%'",
                    (b'{"schema_version":"p3-approved-budget-v1","max_checks":99}', task["id"]),
                )
                self.assertEqual(updated.rowcount, 1)
        invalidated = self.client.get(f"/api/registry/task/{task['id']}?verify=true").json()
        self.assertIsNone(invalidated["snapshot"])
        self.assertIsNone(invalidated["business_scenario_evaluation"])
        self.assertTrue(any("材料已变化" in msg for msg in invalidated["report_limits"]))
        self.assertTrue(any("六项业务验收评价不可用" in msg for msg in invalidated["report_limits"]))

    def test_f025_legacy_analysis_missing_business_snapshot_downgrades_cleanly(self):
        obj = self._create_teaching_object(name="Legacy Snap Obj", version="v1")
        task = self._post(
            "registry/task",
            dict(name="Legacy Snap Task", object_id=obj["id"], scope="functional", run_id=t.RID, files=t.files(t.MATERIAL)),
        )
        with patch.object(CompatibleChatClient, "evaluate", side_effect=AssertionError("REAL_MODEL_FORBIDDEN")):
            draft = self._post("prepare", dict(t.fixture(), review_id=task["id"]))
            self._post("run", dict(grant=draft["grant"], confirmed=False))

        # Rewrite the saved analysis row to simulate an IR-08C snapshot lacking business_scenario_evaluation
        db_path = self.root / "evaluation-tasks.sqlite3"
        with closing(sqlite3.connect(db_path)) as cx:
            row = cx.execute("SELECT id, data FROM analyses WHERE task_id=?", (task["id"],)).fetchone()
            self.assertIsNotNone(row)
            saved = json.loads(row[1])
            saved["snapshot"].pop("business_scenario_evaluation", None)
            saved["snapshot"].pop("rule_evaluation_meta", None)
            saved["binding_sha256"] = fingerprint([saved["snapshot"], saved["result"], saved["request"]])
            with cx:
                cx.execute("UPDATE analyses SET data=? WHERE id=?", (json.dumps(saved), row[0]))

        self._restart()
        view = self.client.get(f"/api/registry/task/{task['id']}?verify=true").json()
        # Old analysis lacking business snapshot is hidden with explicit compatibility flag & notice
        self.assertEqual(len(view["analyses"]), 1)
        self.assertFalse(view["analyses"][0]["verified_binding"])
        self.assertTrue(view["analyses"][0]["legacy_missing_business_snapshot"])
        self.assertIsNone(view["analyses"][0]["result"])
        self.assertTrue(any("缺少六项业务评价快照" in msg for msg in view["report_limits"]))
        # Current detail still safely rebuilds fresh business evaluation from locked artifacts
        self.assertIsNotNone(view["business_scenario_evaluation"])
        self.assertEqual(len(view["business_scenario_evaluation"]["scenarios"]), 6)

    def test_f003_scenario_contract_rejected_as_process_rule_attachment(self):
        other = min((ROOT / "evidence/course_ch04/strategy_history_36/runs").glob("run_*"))
        blobs = {n: (other / n).read_bytes() for n in ("report.json", "manifest.json", "events.jsonl")}
        uploads = list(t.files(t.MATERIAL)) + [
            dict(kind="run_" + n.split(".")[0], name=n, data=_b64(b)) for n, b in blobs.items()
        ]
        scenario_bundle = evaluate_scenarios(artifacts=blobs)
        scenario_single = evaluate_scenario(artifacts=blobs, scenario_id="P3-R01")
        obj = self._create_teaching_object(name="F003 Contract Separation Obj", version="v1")

        for label, payload in (("bundle", scenario_bundle), ("single", scenario_single)):
            with self.subTest(label=label):
                task = self._post(
                    "registry/task",
                    dict(
                        name=f"Wrong Contract {label}",
                        object_id=obj["id"],
                        scope="functional",
                        run_id=other.name,
                        files=uploads + [_json_upload("evaluation", f"scenario_{label}.json", payload)],
                    ),
                )
                view = self.client.get(f"/api/registry/task/{task['id']}?verify=true").json()
                self.assertIsNone(view["snapshot"])
                self.assertIsNone(view["recorded_rule_evaluation"])
                self.assertIsNone(view["business_scenario_evaluation"])
                self.assertIsNone(view["overall_verdict"])
                self.assertTrue(
                    any("六项业务验收契约与三项过程规则评价分离" in msg for msg in view["report_limits"]),
                    view["report_limits"],
                )

    def test_f025_document_only_task_explicitly_reports_no_business_evaluation(self):
        obj = self._post("registry/object", dict(name="Doc Only System", version="1.0", type="software"))
        files = list(t.files(t.MATERIAL)) + [dict(kind="test_report", name="report.txt", data=_b64(b"manual report"))]
        task = self._post(
            "registry/task",
            dict(name="Doc Only Task", object_id=obj["id"], scope="functional", run_id="", files=files),
        )
        view = self.client.get(f"/api/registry/task/{task['id']}?verify=true").json()
        self.assertIsNone(view["business_scenario_evaluation"])
        self.assertIsNone(view["overall_verdict"])
        self.assertEqual(view["human_signoff"], "pending")
        self.assertTrue(any("未关联离线运行" in msg for msg in view["report_limits"]))

    def test_f025_malformed_exemption_diagnostics_persist_across_restart_and_keep_fail_pass(self):
        report = json.loads((t.RUN / "report.json").read_bytes())
        scope_digest = report["scope_digest"]
        budget_fail_doc = {
            "schema_version": APPROVED_BUDGET_SCHEMA,
            "budget_version": "trial-cap-6",
            "max_checks": 6,
            "scope_digest": scope_digest,
            "subject_run_id": t.RID,
        }
        bad_exemption_doc = {
            "schema_version": "p3-approved-exemptions-v999",
            "scope_digest": scope_digest,
            "subject_run_id": t.RID,
            "exemptions": {
                "P3-R04": {"approved_by": "X", "approval_ref": "EX-BAD", "reason": "wrong version"},
                "P3-R05": {"approved_by": "X", "approval_ref": "EX-BAD2", "reason": "wrong version"},
            },
        }
        obj = self._create_teaching_object(name="Aux Diag Obj", version="v20")
        files = list(t.files(t.MATERIAL)) + [
            _json_upload("approved_budget", "approved_budget.json", budget_fail_doc),
            _json_upload("approved_exemptions", "bad_exemptions.json", bad_exemption_doc),
        ]
        task = self._post(
            "registry/task",
            dict(name="Malformed Exemption Diag Task", object_id=obj["id"], scope="functional", run_id=t.RID, files=files),
        )
        with patch.object(CompatibleChatClient, "evaluate", side_effect=AssertionError("REAL_MODEL_FORBIDDEN")):
            draft = self._post("prepare", dict(t.fixture(), review_id=task["id"]))
            self._post("run", dict(grant=draft["grant"], confirmed=False))
        self._restart()

        view = self.client.get(f"/api/registry/task/{task['id']}?verify=true").json()
        biz = view["business_scenario_evaluation"]
        self.assertIsNotNone(biz)
        by_sid = {s["scenario_id"]: s for s in biz["scenarios"]}
        # Confirmed FAIL preserved, unrelated PASS preserved, invalid exemption never produces NOT_APPLICABLE
        self.assertEqual(by_sid["P3-R05"]["status"], "FAIL")
        self.assertEqual(by_sid["P3-R01"]["status"], "PASS")
        self.assertEqual(by_sid["P3-R04"]["status"], "INSUFFICIENT_EVIDENCE")
        self.assertEqual(biz["status_counts"]["NOT_APPLICABLE"], 0)
        self.assertTrue(biz["has_recorded_violation"])
        # Core auxiliary_input_diagnostics preserved accurately
        for sid in ("P3-R01", "P3-R04", "P3-R05"):
            diags = by_sid[sid]["auxiliary_input_diagnostics"]
            self.assertTrue(any(d["input"] == "approved_exemptions" for d in diags), (sid, diags))
        # Overall verdict & signoff boundaries unchanged
        self.assertIsNone(view["overall_verdict"])
        self.assertIsNone(biz["overall_verdict"])
        self.assertEqual(view["human_signoff"], "pending")
        self.assertEqual(biz["human_signoff"], "pending")
        self.assertFalse(biz["approval_verified"])
        self.assertFalse(biz["source_authenticated"])
        # Legacy saved snapshot lacking auxiliary_input_diagnostics on scenario rows stays readable without fabrication
        db_path = self.root / "evaluation-tasks.sqlite3"
        with closing(sqlite3.connect(db_path)) as cx:
            row = cx.execute("SELECT id, data FROM analyses WHERE task_id=?", (task["id"],)).fetchone()
            saved = json.loads(row[1])
            for s in saved["snapshot"]["business_scenario_evaluation"]["scenarios"]:
                s.pop("auxiliary_input_diagnostics", None)
            saved["binding_sha256"] = fingerprint([saved["snapshot"], saved["result"], saved["request"]])
            with cx:
                cx.execute("UPDATE analyses SET data=? WHERE id=?", (json.dumps(saved), row[0]))
        self._restart()
        legacy_view = self.client.get(f"/api/registry/task/{task['id']}?verify=true").json()
        self.assertEqual(len(legacy_view["analyses"]), 1)
        self.assertIsNotNone(legacy_view["business_scenario_evaluation"])

    def test_web_strict_json_rejects_nonfinite_and_duplicate_keys(self):
        from task_snapshot import parse_strict_json

        for raw in (b'{"n":1e400}', b'{"n":NaN}', b'{"n":Infinity}', b'{"a":1,"a":2}'):
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    parse_strict_json(raw)
        # HTTP request body parser must reject non-finite / duplicate-key JSON with HTTP 400.
        status = self.client.get("/api/status").json()
        headers = {
            "Origin": ORIGIN,
            "X-P3-Session": status["session"],
            "Content-Type": "application/json",
        }
        for raw_body in ('{"name":"x","version":"1","type":"teaching","extra":NaN}',
                         '{"name":"x","version":"1","type":"teaching","extra":1e400}',
                         '{"name":"a","name":"b","version":"1","type":"teaching"}'):
            with self.subTest(raw_body=raw_body):
                resp = self.client.post("/api/registry/object", content=raw_body.encode("utf-8"), headers=headers)
                self.assertEqual(resp.status_code, 400, resp.text[:200])


if __name__ == "__main__":
    unittest.main()
