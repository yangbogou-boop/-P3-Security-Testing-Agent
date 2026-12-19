"""IR-07 Web acceptance criteria, retained as positive regression gates.

Run from web/ with python -B -m unittest discover -s tests -v.
For just these three cases use -p ir07_web_pending_criteria.py.
"""
import base64
import os
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from local_app import create_app
from model_clients import CompatibleChatClient
from model_storage import DemoState


WEB = Path(__file__).resolve().parents[1]
ORIGIN = "http://127.0.0.1:8765"


def _create_client(state):
    return TestClient(create_app(state=state), base_url=ORIGIN, client=("127.0.0.1", 49999))


def _embedded_dataset():
    page = (WEB / "index.html").read_text(encoding="utf-8")
    return page, json.loads(
        re.search(r'<script type="application/json" id="dataset">(.*?)</script>', page, re.DOTALL).group(1)
    )


def _packet_from_embedded(embedded):
    report = embedded["report"]
    artifacts = [
        dict(artifact=Path(path).name, **meta)
        for path, meta in embedded["fingerprints"].items()
        if path.startswith(embedded["run_dir"])
    ]
    return {
        "schema_version": "p3-demo-analysis-v1",
        "source": dict(data_mode=report["provenance"], record_type="EMBEDDED_HISTORY", artifacts=artifacts),
        "recorded_facts": dict(
            run_id=report["run_id"],
            mode=report["mode"],
            state=report["state"],
            strategy_id=report["strategy_id"],
            counts=dict(report["counts"]),
            event_count=len(embedded["events"]),
            decisions=[
                dict(
                    decision=row["authorization"],
                    reason=row.get("reason"),
                    event_sequence=row.get("decision_seq"),
                )
                for row in embedded["checks"]
            ],
            audit_gap=report["audit_gap"],
        ),
        "recorded_rule_evaluation": None,
        "derived_display": dict(evaluation_attached=False, event_categories={}),
    }


def _extract_export_task_function(page_text: str) -> str:
    start = page_text.index("function exportTask(view,format){")
    end = page_text.index("\nasync function openTask(id){", start)
    return page_text[start:end]


class WebPendingAcceptanceCriteria(unittest.TestCase):
    # ---- F-002: Web task fact attribution & persistence ----

    def test_f002_normal_valid_archived_facts_persist_consistently(self):
        _, embedded = _embedded_dataset()
        packet = _packet_from_embedded(embedded)
        report = embedded["report"]
        with tempfile.TemporaryDirectory() as directory:
            state = DemoState(directory)
            with _create_client(state) as client, patch.object(
                CompatibleChatClient, "evaluate", side_effect=AssertionError("REAL_MODEL_FORBIDDEN")
            ):
                status = client.get("/api/status").json()
                headers = {"Origin": ORIGIN, "X-P3-Session": status["session"]}
                obj = client.post(
                    "/api/registry/object",
                    json=dict(name="Offline Teaching", version="1.0", type="teaching"),
                    headers=headers,
                ).json()
                files = [
                    dict(kind=k, name=k + ".txt", data=base64.b64encode(b"sample").decode())
                    for k in ("requirements", "acceptance")
                ]
                task = client.post(
                    "/api/registry/task",
                    json=dict(
                        object_id=obj["id"],
                        name="Valid fact attribution check",
                        scope="functional",
                        run_id=report["run_id"],
                        files=files,
                    ),
                    headers=headers,
                ).json()
                prep = client.post(
                    "/api/prepare",
                    json=dict(task="report", packet=packet, evidence_index=[], review_id=task["id"]),
                    headers=headers,
                )
                self.assertEqual(prep.status_code, 200, prep.text)
                run_resp = client.post(
                    "/api/run",
                    json=dict(grant=prep.json()["grant"], confirmed=False),
                    headers=headers,
                )
                self.assertEqual(run_resp.status_code, 200, run_resp.text)
                self.assertIn("COMPLETED", run_resp.json()["analysis"]["summary"])

            with _create_client(state) as restarted:
                view = restarted.get("/api/registry/task/" + task["id"]).json()
                self.assertEqual(view["task"]["state"], "COMPLETED")
                self.assertEqual(len(view["analyses"]), 1)
                self.assertIn("COMPLETED", view["analyses"][0]["result"]["summary"])

    def test_f002_contradicting_facts_under_valid_fingerprints_must_be_rejected(self):
        _, embedded = _embedded_dataset()
        packet = _packet_from_embedded(embedded)
        report = embedded["report"]
        # Keep genuine 3-artifact fingerprints unchanged, but forge conflicting recorded_facts.
        self.assertEqual(packet["recorded_facts"]["state"], "COMPLETED")
        packet["recorded_facts"]["state"] = "STOPPED"
        packet["recorded_facts"]["counts"]["model_request_count"] = 0

        with tempfile.TemporaryDirectory() as directory:
            state = DemoState(directory)
            with _create_client(state) as client, patch.object(
                CompatibleChatClient, "evaluate", side_effect=AssertionError("REAL_MODEL_FORBIDDEN")
            ):
                status = client.get("/api/status").json()
                headers = {"Origin": ORIGIN, "X-P3-Session": status["session"]}
                obj = client.post(
                    "/api/registry/object",
                    json=dict(name="Offline Teaching", version="1.0", type="teaching"),
                    headers=headers,
                ).json()
                files = [
                    dict(kind=k, name=k + ".txt", data=base64.b64encode(b"sample").decode())
                    for k in ("requirements", "acceptance")
                ]
                task = client.post(
                    "/api/registry/task",
                    json=dict(
                        object_id=obj["id"],
                        name="Contradicting fact probe",
                        scope="functional",
                        run_id=report["run_id"],
                        files=files,
                    ),
                    headers=headers,
                ).json()
                prep = client.post(
                    "/api/prepare",
                    json=dict(task="report", packet=packet, evidence_index=[], review_id=task["id"]),
                    headers=headers,
                )
                # Strict target criterion: server must rebuild/verify facts from bound originals
                # and reject contradicting client facts BEFORE granting or persisting analysis.
                if prep.status_code == 200:
                    client.post(
                        "/api/run",
                        json=dict(grant=prep.json()["grant"], confirmed=False),
                        headers=headers,
                    )
            with _create_client(state) as restarted:
                view = restarted.get("/api/registry/task/" + task["id"]).json()
                self.assertEqual(
                    prep.status_code,
                    422,
                    f"F-002: contradicting client facts with genuine fingerprints were accepted (HTTP {prep.status_code})",
                )
                self.assertEqual(
                    len(view["analyses"]),
                    0,
                    "F-002: contradicting STOPPED analysis was persisted into SQLite for a COMPLETED run",
                )
                self.assertEqual(view["task"]["state"], "READY_FOR_REVIEW")

    # ---- F-024: Same-task export stability across batch switching ----

    def test_f024_task_export_must_remain_stable_after_switching_batch(self):
        page_text, embedded = _embedded_dataset()
        export_fn = _extract_export_task_function(page_text)
        report = embedded["report"]
        node = None if (os.getenv("STA_WEB_PYTHON_ONLY") == "1" or os.getenv("P3_WEB_PYTHON_ONLY") == "1") else shutil.which("node")

        if node:
            harness = (
                "const captured = [];\n"
                "const esc = s => String(s ?? '');\n"
                "const code = s => '<code>' + esc(s) + '</code>';\n"
                "const kv = rows => rows.map(([k,v]) => k + ':' + v).join(';');\n"
                "const ul = items => '<ul>' + items.map(x => '<li>' + x + '</li>').join('') + '</ul>';\n"
                "const scopes = {functional: '功能'};\n"
                "const kinds = {requirements: '需求', evaluation: '独立评价'};\n"
                "class Blob { constructor(parts, opts){ this.text = parts.join(''); this.type = opts.type; } }\n"
                "const URL = { createObjectURL: f => { captured.push(f); return 'blob:test'; }, revokeObjectURL: () => {} };\n"
                "const document = { createElement: () => ({ click(){}, remove(){} }), body: { append(){} } };\n"
                "const boundRecord = { id: 'rec-bound' };\n"
                "const otherRecord = { id: 'rec-other' };\n"
                "let selectedRecord = boundRecord;\n"
                "const current = () => selectedRecord;\n"
                "const bound = { task: { id: 'task-1' }, materials: [], record: boundRecord };\n"
                "const window = { p3TaskContext: rec => (bound.record === rec ? { task: bound.task, materials: bound.materials } : null) };\n"
                "const registered = { rules: [\n"
                "  { rule_id: 'P3-EVAL-DENY-001', status: 'PASS' },\n"
                "  { rule_id: 'P3-EVAL-BUDGET-001', status: 'PASS' },\n"
                "  { rule_id: 'P3-EVAL-REVOKE-001', status: 'INSUFFICIENT_EVIDENCE' }\n"
                "] };\n"
                + export_fn
                + "\nconst view = {\n"
                "  task: { id: 'task-1', name: 'T1', object_name: 'Obj', object_version: '1.0', state: 'COMPLETED', scope: 'functional', scope_note: '', run_id: 'run_a' },\n"
                "  materials: [{ kind: 'evaluation', name: 'bundle.json', source: 'archive' }],\n"
                "  recorded_rule_evaluation: registered, report_limits: [], recorded_facts: { run_id: 'run_a' },\n"
                "  analyses: [{ request: { mode: 'mock', status: 'OK' }, result: { summary: 'S', findings: ['fact'], limitations: ['offline'], uncertainties: [] } }],\n"
                "  history: [{ state: 'COMPLETED', time: '2026-12-16T00:00:00Z' }]\n"
                "};\n"
                "selectedRecord = boundRecord; exportTask(view, 'json'); exportTask(view, 'html');\n"
                "selectedRecord = otherRecord; exportTask(view, 'json'); exportTask(view, 'html');\n"
                "process.stdout.write(JSON.stringify({\n"
                "  bound_json: JSON.parse(captured[0].text),\n"
                "  bound_html: captured[1].text,\n"
                "  switched_json: JSON.parse(captured[2].text),\n"
                "  switched_html: captured[3].text\n"
                "}));\n"
            )
            proc = subprocess.run([node, "-e", harness], capture_output=True, text=True, check=True)
            out = json.loads(proc.stdout)

            self.assertEqual(len(out["bound_json"]["recorded_rule_evaluation"]["rules"]), 3)
            self.assertEqual(out["bound_json"]["recorded_facts"], {"run_id": "run_a"})
            self.assertEqual(out["bound_json"], out["switched_json"])
            self.assertEqual(out["bound_html"], out["switched_html"])
            for rid in ("P3-EVAL-DENY-001", "P3-EVAL-BUDGET-001", "P3-EVAL-REVOKE-001"):
                self.assertIn(rid, out["bound_html"])

            self.assertIn(
                "recorded_rule_evaluation",
                out["switched_json"],
                "F-024: switching active batch dropped recorded_rule_evaluation from same-task JSON export",
            )
            self.assertEqual(
                out["switched_json"]["recorded_rule_evaluation"],
                out["bound_json"]["recorded_rule_evaluation"],
            )
            for rid in ("P3-EVAL-DENY-001", "P3-EVAL-BUDGET-001", "P3-EVAL-REVOKE-001"):
                self.assertIn(
                    rid,
                    out["switched_html"],
                    f"F-024: switching active batch dropped {rid} from same-task HTML export",
                )
            return

        # Without a local Node runtime, verify both backend task-view self-sufficiency
        # and the extracted exportTask source dependency on global active batch `current()`.
        with tempfile.TemporaryDirectory() as directory:
            state = DemoState(directory)
            with _create_client(state) as client:
                status = client.get("/api/status").json()
                headers = {"Origin": ORIGIN, "X-P3-Session": status["session"]}
                obj = client.post(
                    "/api/registry/object",
                    json=dict(name="Offline Teaching", version="1.0", type="teaching"),
                    headers=headers,
                ).json()
                files = [
                    dict(kind=k, name=k + ".txt", data=base64.b64encode(b"sample").decode())
                    for k in ("requirements", "acceptance")
                ]
                task = client.post(
                    "/api/registry/task",
                    json=dict(
                        object_id=obj["id"],
                        name="Export stability check",
                        scope="functional",
                        run_id=report["run_id"],
                        files=files,
                    ),
                    headers=headers,
                ).json()
                view = client.get("/api/registry/task/" + task["id"]).json()
                # Task view has an attached evaluation material (`bundle_history_good.json`).
                self.assertTrue(any(m["kind"] == "evaluation" for m in view["materials"]))
                # Strict target criterion: task export must be self-contained from the task's
                # bound snapshot rather than gating `exportData` on the currently browsed batch `current()`.
                self.assertNotIn(
                    "p3TaskContext(current())",
                    export_fn,
                    "F-024: exportTask gates rule/evidence inclusion on currently browsed batch `current()` instead of task-bound snapshot",
                )
                self.assertIn(
                    "recorded_rule_evaluation",
                    view,
                    "F-024: task detail API does not supply self-contained bound evaluation snapshot for stable export",
                )


if __name__ == "__main__":
    unittest.main()
