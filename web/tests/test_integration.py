"""Read-only integration checks using the embedded archive and Mock."""
import base64
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from local_app import create_app
from model_clients import CompatibleChatClient
from model_storage import DemoState


WEB = Path(__file__).resolve().parents[1]
ORIGIN = "http://127.0.0.1:8765"


def create_client(state):
    return TestClient(create_app(state=state), base_url=ORIGIN, client=("127.0.0.1", 49999))


class WebIntegrationTests(unittest.TestCase):
    def test_static_page_and_archived_inputs(self):
        page = (WEB / "index.html").read_text(encoding="utf-8")
        self.assertNotRegex(page, r"<script[^>]+src=")
        embedded = json.loads(re.search(r'<script type="application/json" id="dataset">(.*?)</script>',
                                        page, re.DOTALL).group(1))
        self.assertGreater(len(embedded["events"]), 0)
        self.assertEqual(embedded["report"]["counts"]["request_count"], 0)
        self.assertIn("export-json", page)
        self.assertIn("export-html", page)
        self.assertIn("import-run", page)
        sources = json.loads((WEB / "data_provenance.json").read_bytes())["source_files"]
        for path in sources:
            self.assertTrue((WEB.parent / path).is_file(), path)

    def test_mock_archived_task_survives_restart(self):
        page = (WEB / "index.html").read_text(encoding="utf-8")
        embedded = json.loads(re.search(r'<script type="application/json" id="dataset">(.*?)</script>',
                                        page, re.DOTALL).group(1))
        report = embedded["report"]
        artifacts = [
            dict(artifact=Path(path).name, **meta)
            for path, meta in embedded["fingerprints"].items()
            if path.startswith(embedded["run_dir"])
        ]
        self.assertEqual(len(artifacts), 3)
        packet = {
            "schema_version": "p3-demo-analysis-v1",
            "source": dict(data_mode=report["provenance"], record_type="EMBEDDED_HISTORY", artifacts=artifacts),
            "recorded_facts": dict(
                run_id=report["run_id"], mode=report["mode"], state=report["state"],
                strategy_id=report["strategy_id"], counts=report["counts"], event_count=len(embedded["events"]),
                decisions=[dict(decision=row["authorization"], reason=row.get("reason"),
                                event_sequence=row.get("decision_seq")) for row in embedded["checks"]],
                audit_gap=report["audit_gap"],
            ),
            "recorded_rule_evaluation": None,
            "derived_display": dict(evaluation_attached=False, event_categories={}),
        }
        with tempfile.TemporaryDirectory() as directory:
            state = DemoState(directory)
            with create_client(state) as client, patch.object(
                CompatibleChatClient, "evaluate", side_effect=AssertionError("Unexpected real model call")
            ) as real:
                self.assertEqual(client.get("/").status_code, 200)
                status = client.get("/api/status").json()
                self.assertEqual(status["settings"]["mode"], "mock")
                headers = {"Origin": ORIGIN, "X-P3-Session": status["session"]}

                def post(path, data):
                    response = client.post("/api/" + path, json=data, headers=headers)
                    self.assertEqual(response.status_code, 200, response.text)
                    return response.json()

                obj = post("registry/object", dict(name="Offline Demo", version="1", type="teaching"))
                files = [dict(kind=kind, name=kind + ".txt", data=base64.b64encode(b"Demo material").decode())
                         for kind in ("requirements", "acceptance")]
                task = post("registry/task", dict(object_id=obj["id"], name="Evidence review",
                                                   scope="functional", run_id=report["run_id"], files=files))
                self.assertEqual(task["state"], "READY_FOR_REVIEW")
                detail = "registry/task/" + task["id"]
                draft = post("prepare", dict(task="report", packet=packet, evidence_index=[],
                                              review_id=task["id"]))
                self.assertFalse(draft["requires_confirmation"])
                result = post("run", dict(grant=draft["grant"], confirmed=False))
                self.assertEqual(result["request"]["mode"], "mock")
                self.assertIsNone(result["request"]["usage"])
                real.assert_not_called()

            with create_client(state) as restarted:
                view = restarted.get("/api/" + detail).json()
                self.assertEqual(view["task"]["state"], "COMPLETED")
                self.assertEqual(view["analyses"][0]["model_slot"], "A")
                self.assertEqual(view["analyses"][0]["request"]["mode"], "mock")
                material = next(row for row in view["materials"] if row["kind"] == "requirements")
                self.assertEqual(restarted.get("/api/" + detail + "/material/" + material["id"]).content,
                                 b"Demo material")


if __name__ == "__main__":
    unittest.main()
