"""One-click teaching demo is an explicit, checked local registration."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from local_app import create_app
from model_storage import DemoState
from task_registry import TEACHING_MATERIALS
import task_snapshot

WEB = Path(__file__).resolve().parents[1]
ROOT = WEB.parent
ORIGIN = "http://127.0.0.1:8765"
RUN = "run_ce4b0027ae024f05a72d81173c9f05e2"


class TeachingDemoTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.state_dir = Path(self.temp.name)
        self.client = None
        self.start()
        self.addCleanup(self.close)

    def start(self):
        self.client = TestClient(create_app(state=DemoState(self.state_dir)), base_url=ORIGIN,
                                 client=("127.0.0.1", 49999)).__enter__()
        self.client.headers.update({"Origin": ORIGIN,
                                    "X-P3-Session": self.client.get("/api/status").json()["session"]})

    def close(self):
        if self.client:
            self.client.__exit__(None, None, None)
            self.client = None

    def post(self, route, payload, status=200):
        answer = self.client.post("/api/registry/" + route, json=payload)
        self.assertEqual(answer.status_code, status, answer.text[:400])
        return answer.json()

    def catalog(self):
        return self.client.get("/api/registry").json()

    def detail(self, tid):
        answer = self.client.get("/api/registry/task/" + tid + "?verify=true")
        self.assertEqual(answer.status_code, 200, answer.text[:400])
        return answer.json()

    def test_explicit_load_real_materials_and_independent_evaluation(self):
        self.assertIn("load-teaching-demo", self.client.get("/").text)
        self.assertEqual(self.catalog(), dict(objects=[], tasks=[]))
        answer = self.post("teaching-demo", {})
        task = answer["task"]
        self.assertTrue(answer["created"])
        self.assertEqual((task["scope"], task["run_id"], task["state"], task["missing"]),
                         ("evidence", RUN, "READY_FOR_REVIEW", []))
        self.assertEqual(self.catalog()["objects"][0]["type"], "teaching")
        detail = self.detail(task["id"])
        self.assertEqual(len(detail["materials"]), 7)
        docs = {m["kind"]:m for m in detail["materials"]}
        for kind, path in TEACHING_MATERIALS.items():
            original = (ROOT/path).read_bytes()
            m = docs[kind]
            self.assertEqual(m["source"], "仓库教学材料：" + path)
            self.assertEqual(m["sha256"], hashlib.sha256(original).hexdigest())
            download = self.client.get("/api/registry/task/"+task["id"]+"/material/"+m["id"])
            self.assertEqual(download.status_code, 200)
            self.assertEqual(download.content, original)
        self.assertEqual({r["rule_id"]:r["status"] for r in detail["recorded_rule_evaluation"]["rules"]},
                         {"P3-EVAL-DENY-001":"PASS", "P3-EVAL-BUDGET-001":"PASS",
                          "P3-EVAL-REVOKE-001":"INSUFFICIENT_EVIDENCE"})
        self.assertEqual(detail["snapshot"]["verification"]["integrity"], "VERIFIED")
        self.assertEqual(len(detail["business_scenario_evaluation"]["scenarios"]), 6)
        self.assertIsNone(detail["overall_verdict"])
        self.assertFalse(detail["approval_verified"])
        self.assertFalse(detail["source_authenticated"])
        self.assertEqual(detail["human_signoff"], "pending")
        self.assertEqual(detail["analyses"], [])
        self.assertEqual(self.client.get("/api/status").json()["history"], [])

    def test_repeat_and_reopen_reuse_one_task(self):
        a = self.post("teaching-demo", {})
        db = self.catalog()
        self.assertEqual(self.post("teaching-demo", {}), dict(task=a["task"], created=False))
        self.close()
        self.start()
        self.assertEqual(self.post("teaching-demo", {}), dict(task=a["task"], created=False))
        self.assertEqual(self.catalog(), db)
        self.assertEqual(len(self.detail(a["task"]["id"])["history"]), 2)

    def test_manual_bound_owner_and_unrelated_records_are_unchanged(self):
        external = self.post("object", dict(name="Unrelated", type="api", version="E"))
        self.post("task", dict(name="Manual unrelated", scope="interface", object_id=external["id"], draft=True))
        obj = self.post("object", dict(name="Manual teaching", type="teaching", version="my-v",
                                       description="Owner's own description"))
        manual = self.post("task", dict(name="My original task", scope="evidence", object_id=obj["id"],
                                        run_id=RUN, draft=True))
        before = self.catalog()
        demo = self.post("teaching-demo", {})["task"]
        after = self.catalog()
        self.assertEqual(demo["object_id"], obj["id"])
        self.assertEqual(demo["object_version"], "my-v")
        self.assertEqual(after["objects"], before["objects"])
        self.assertEqual(after["tasks"][1:], before["tasks"])
        self.assertEqual(self.detail(manual["id"])["task"], manual)

    def test_cannot_bind_to_external_or_accept_request_payload(self):
        ext = self.post("object", dict(name="External API", type="api", version="1"))
        before = self.catalog()
        self.post("teaching-demo", dict(object_id=ext["id"]), 422)
        self.post("teaching-demo", dict(path="../../anything"), 422)
        self.assertEqual(self.catalog(), before)
        response = self.client.post("/api/registry/teaching-demo", json={}, headers={"X-P3-Session":"wrong"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.catalog(), before)
        task = self.post("teaching-demo", {})["task"]
        self.assertNotEqual(task["object_id"], ext["id"])

    def test_archived_task_retained_and_archived_object_blocks_rebinding(self):
        old = self.post("teaching-demo", {})["task"]
        self.post("archive", dict(table="tasks", id=old["id"]))
        new = self.post("teaching-demo", {})["task"]
        self.assertNotEqual(new["id"], old["id"])
        self.assertEqual(old["object_id"], new["object_id"])
        self.assertEqual(self.detail(old["id"])["task"]["state"], "ARCHIVED")
        self.assertEqual(len(self.catalog()["objects"]), 1)
        self.post("archive", dict(table="objects", id=new["object_id"]))
        before = self.catalog()
        self.post("teaching-demo", {}, 422)
        self.assertEqual(self.catalog(), before)

    def test_missing_material_or_unverifiable_archive_rolls_back(self):
        before = self.catalog()
        with patch.dict(TEACHING_MATERIALS, requirements="no-such-template.md"):
            self.post("teaching-demo", {}, 422)
        self.assertEqual(self.catalog(), before)
        with patch.object(task_snapshot, "ROOT", self.state_dir):
            self.post("teaching-demo", {}, 422)
        self.assertEqual(self.catalog(), before)
        self.assertTrue(self.post("teaching-demo", {})["created"])


if __name__ == "__main__":
    unittest.main()
