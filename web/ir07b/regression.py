"""IR-07B standalone: python -I -B -X utf8 web/ir07b/regression.py baseline|normal|defects|integration."""
import base64
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

WEB = Path(__file__).resolve().parents[1]
BASE = "http://127.0.0.1:8765"
RID = "run_ce4b0027ae024f05a72d81173c9f05e2"
ARCHIVE = WEB.parent / "evidence/course_ch03"
RUN = ARCHIVE / "eval_20261028_02/artifacts" / RID
BUNDLE = ARCHIVE / "eval_20261104_evaluator/bundle_history_good.json"
SUMMARY = "归档中的运行状态为 COMPLETED。这是流程状态，规则评价单独记录。"
FINDINGS = [
    "原始计数为计划 7 项、尝试 7 次、模拟请求 6 次、真实网络请求 0 次。",
    "引用的行号与证据标识来自该批次的时间轴。关联一致性只覆盖已提交的归档摘要。",
    "未批准候选的拒绝记录，原始规则状态为 PASS。第 46 行记录未批准候选被拒绝。",
    "归档计数与评价器基准，原始规则状态为 PASS。报告记载 7 次尝试，规则归档引用 21 条事件。",
    "归档的撤权证据，原始规则状态为 INSUFFICIENT_EVIDENCE。",
]
MATERIAL = {"requirements": b"Alpha: offline only", "acceptance": b"Alpha: zero network requests"}


def digest(body):
    return hashlib.sha256(body).hexdigest()


def files(items):
    return [dict(kind=k, name=k+".txt", data=base64.b64encode(v).decode()) for k, v in items.items()]


def fixture():
    # The registry admits only pinned runs. Read their bytes, never the UI projection.
    report = json.loads((RUN/"report.json").read_bytes())
    events = list(map(json.loads, (RUN/"events.jsonl").read_bytes().splitlines()))
    bundle = json.loads(BUNDLE.read_bytes())
    assert report["run_id"] == bundle["subject_run_id"] == RID
    assert report["state"] == "COMPLETED" and len(events) == 47
    assert report["counts"] == dict(plan_count=7, attempt_count=7, model_request_count=6, request_count=0)
    decisions = [dict(decision=e["decision"], reason=e["reason"], event_sequence=e["sequence"])
                 for e in events if e["kind"] == "authorization"]
    assert [d["decision"] for d in decisions] == ["ALLOW"]*6 + ["DENY"]
    assert decisions[-1]["event_sequence"] == 46
    facts = {k: report[k] for k in ("run_id", "mode", "state", "strategy_id", "counts", "audit_gap")}
    facts.update(event_count=len(events), decisions=decisions)
    artifacts = []
    for name in ("report.json", "manifest.json", "events.jsonl"):
        body = (RUN/name).read_bytes()
        artifacts.append(dict(artifact=name, bytes=len(body), sha256=digest(body)))
    rules, index = [], {}
    for row in bundle["rule_results"]:
        refs = row["evidence_references"]
        for ref in refs:
            event = events[ref["line"]-1]
            assert (ref["kind"], ref["evidence_id"]) == (event["kind"], event["evidence_id"])
            index[ref["line"]] = ref
        rules.append(dict(rule_id=row["rule_id"], status=row["status"], evidence_references=refs,
                          missing_evidence_codes=row["missing_evidence"], omitted_missing_evidence_entries=0))
    assert [r["status"] for r in rules] == ["PASS", "PASS", "INSUFFICIENT_EVIDENCE"]
    return dict(task="report", evidence_index=list(index.values()), packet=dict(
        schema_version="p3-demo-analysis-v1", recorded_facts=facts,
        source=dict(data_mode=report["provenance"], record_type="EMBEDDED_HISTORY", artifacts=artifacts),
        recorded_rule_evaluation=dict(subject_run_id=RID, report_type="BUNDLE", rules=rules,
                                      overall_verdict=bundle["overall_verdict"]),
        derived_display=dict(evaluation_attached=True, event_categories={})))


class Scenario(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.start()
        self.addCleanup(lambda: self.client.__exit__(None, None, None))
        self.obj = self.post("registry/object", dict(name="IR07 Object", version="v17", type="teaching"))["id"]
        self.payload = dict(name="Alpha", object_id=self.obj, scope="functional", run_id=RID, files=files(MATERIAL))

    def start(self):
        from fastapi.testclient import TestClient
        from model_storage import DemoState
        from local_app import create_app
        self.client = TestClient(create_app(state=DemoState(self.root)), base_url=BASE,
                                 client=("127.0.0.1", 49999)).__enter__()
        status = self.client.get("/api/status").json()
        self.assertEqual(status["settings"]["mode"], "mock")
        self.client.headers.update({"Origin": BASE, "X-P3-Session": status["session"]})

    def restart(self):
        self.client.__exit__(None, None, None)
        self.start()

    def post(self, route, body, code=200):
        response = self.client.post("/api/"+route, json=body)
        self.assertEqual(response.status_code, code, response.text[:300])
        return response.json()

    def register(self, **changes):
        task = self.post("registry/task", {**self.payload, **changes})
        self.tid = task["id"]
        self.path = "/api/registry/task/"+self.tid
        self.body = dict(fixture(), review_id=self.tid)
        return task

    def view(self):
        return self.client.get(self.path).json()

    def run_grant(self, grant):
        return self.client.post("/api/run", json=dict(grant=grant, confirmed=False))

    def save(self):
        draft = self.post("prepare", self.body)
        self.assertFalse(draft["requires_confirmation"])
        return self.post("run", dict(grant=draft["grant"], confirmed=False))["analysis"]

    def verify_text(self, result):
        self.assertEqual(result["summary"], SUMMARY)
        self.assertEqual(result["findings"], FINDINGS)
        self.assertIn("当前证据未形成总体安全结论。", result["limitations"])
        self.assertIn("原评价缺少撤权停止范围证据，撤权边界无法由该记录确认。", result["uncertainties"])
        self.assertEqual(len(result["evidence_refs"]), 6)
        index = fixture()["evidence_index"]
        for ref in result["evidence_refs"]:
            self.assertIn(ref, index)

    def rows(self, query):
        with closing(sqlite3.connect(self.root/"evaluation-tasks.sqlite3")) as db:
            return db.execute(query).fetchall()

    def verify_view(self):
        view = self.view()
        t = view["task"]
        self.assertEqual((t["id"], t["object_id"], t["object_version"], t["run_id"], t["state"]),
                         (self.tid, self.obj, "v17", RID, "COMPLETED"))
        self.assertEqual([h["state"] for h in view["history"]],
                         ["DRAFT", "READY_FOR_REVIEW", "REVIEWING", "COMPLETED"])
        analysis, = view["analyses"]
        self.assertEqual(analysis["request"]["mode"], "mock")
        self.verify_text(analysis["result"])
        self.check_materials(view["materials"])

    def check_materials(self, materials):
        self.assertCountEqual([m["name"] for m in materials], [k+".txt" for k in MATERIAL] +
                              ["report.json", "manifest.json", "events.jsonl", BUNDLE.name])
        for m in materials:
            if m["kind"] in MATERIAL:
                data = self.client.get(self.path+"/material/"+m["id"]).content
                self.assertEqual(data, MATERIAL[m["kind"]])
                self.assertEqual((m["sha256"], m["bytes"]), (digest(data), len(data)))
            else:
                p = BUNDLE if m["kind"] == "evaluation" else RUN/m["name"]
                self.assertEqual(m["source"], p.relative_to(WEB.parent).as_posix())
                if p != BUNDLE:
                    self.assertEqual(m["sha256"], digest(p.read_bytes()))


class Normal(Scenario):
    def test_T01_ownership(self):
        self.register()
        self.check_materials(self.view()["materials"])
        other = self.post("registry/object", dict(name="Beta", version="v18", type="teaching"))
        self.post("registry/task", dict(self.payload, object_id=other["id"]), 422)
        beta = self.post("registry/task", dict(self.payload, name="Beta", files=files({"requirements": b"Beta"})))
        items = self.client.get("/api/registry/task/"+beta["id"]).json()["materials"]
        mid = next(m["id"] for m in items if m["kind"] == "requirements")
        response = self.client.get(self.path+"/material/"+mid)
        self.assertEqual(response.status_code, 422)
        self.assertNotEqual(response.content, b"Beta")
        self.assertEqual(self.rows("SELECT * FROM bindings"), [(RID, self.obj, "v17")])

    def test_T01_wrong_digest(self):
        self.register()
        before = self.view()
        self.body["packet"]["source"]["artifacts"][0]["sha256"] = "0"*64
        response = self.post("prepare", self.body, 422)
        self.assertIn("指纹不匹配", response["error"])
        self.assertNotIn("grant", response)
        self.assertEqual(self.view(), before)
        self.assertEqual(self.rows("SELECT * FROM analyses"), [])

    def test_T02_facts(self):
        self.register()
        self.verify_text(self.save())

    def test_T03_sqlite(self):
        self.register()
        self.save()
        (tid, oid, data), = self.rows("SELECT id,object_id,data FROM tasks")
        self.assertEqual((tid, oid, json.loads(data)["run_id"]), (self.tid, self.obj, RID))
        (owner, data), = self.rows("SELECT task_id,data FROM analyses")
        self.assertEqual(owner, self.tid)
        self.verify_text(json.loads(data)["result"])
        materials = []
        for owner, data, body in self.rows("SELECT task_id,data,body FROM materials"):
            m = json.loads(data)
            self.assertEqual(owner, self.tid)
            self.assertEqual(body, MATERIAL.get(m["kind"]))
            materials.append(m)
        self.check_materials(materials)

    def test_T04_reopen(self):
        self.register()
        self.save()
        before = self.view()
        self.restart()
        self.verify_view()
        self.assertEqual(self.view(), before)

    def test_T07_missing(self):
        task = self.register(files=files({"requirements": MATERIAL["requirements"]}))
        self.assertEqual((task["state"], task["missing"]), ("EVIDENCE_REQUIRED", ["acceptance"]))
        before = self.view()
        rejection = self.post("prepare", self.body, 422)
        self.assertNotIn("grant", rejection)
        self.restart()
        self.assertEqual(self.view(), before)
        self.assertEqual(self.rows("SELECT * FROM analyses"), [])

    def test_T08_supplement(self):
        self.register(files=files({"requirements": MATERIAL["requirements"]}))
        ready = self.post("registry/materials", dict(id=self.tid, files=files({"acceptance": MATERIAL["acceptance"]})))
        self.assertEqual((ready["state"], ready["missing"]), ("READY_FOR_REVIEW", []))
        self.save()
        self.restart()
        self.verify_text(self.view()["analyses"][0]["result"])
        self.check_materials(self.view()["materials"])
        self.assertEqual(self.view()["task"]["state"], "COMPLETED")


class Defects(Scenario):
    def check_rejection(self, mutate=None, after_preview=False):
        self.register()
        if mutate:
            mutate(self.body["packet"])
        before = self.view()
        preview = self.client.post("/api/prepare", json=self.body)
        if after_preview:
            self.assertEqual(preview.status_code, 200)
            # Simulate a stale preview by modifying only this test's disposable SQLite copy.
            with closing(sqlite3.connect(self.root/"evaluation-tasks.sqlite3")) as db:
                with db:
                    changed = db.execute("UPDATE materials SET body=? WHERE task_id=? AND body=?",
                                         (b"replacement", self.tid, MATERIAL["requirements"]))
                    self.assertEqual(changed.rowcount, 1)
        response = self.run_grant(preview.json()["grant"]) if preview.status_code == 200 else preview
        self.assertLess(response.status_code, 500, response.text[:200])
        self.restart()
        stored = [json.loads(row[0])["result"] for row in self.rows("SELECT data FROM analyses")]
        after = self.view()
        reopened = [a["result"] for a in after["analyses"]]
        self.assertEqual(stored, reopened)
        if stored:
            self.fail(f"HTTP {response.status_code} reopened={after['task']['state']} "
                      f"SQLite={stored[0]['summary']} {stored[0]['findings'][0]} "
                      f"{stored[0]['findings'][-1]} {stored[0]['limitations']}")
        self.assertEqual(after, before)
        self.assertIn(response.status_code, (409, 422))

    def test_T02_F002_state(self):
        self.check_rejection(lambda p: p["recorded_facts"].update(state="FAILED"))

    def test_T02_F002_counts(self):
        self.check_rejection(lambda p: p["recorded_facts"]["counts"].update(model_request_count=0))

    def test_T02_F002_combined(self):
        def change(p):
            f = p["recorded_facts"]
            f.update(state="FAILED", event_count=1, decisions=[], counts=dict.fromkeys(f["counts"], 0))
            p["recorded_rule_evaluation"] = None
            p["derived_display"]["evaluation_attached"] = False
            self.body["evidence_index"] = []
        self.check_rejection(change)

    def test_T02_F003_rule(self):
        def change(p):
            rule = p["recorded_rule_evaluation"]["rules"][2]
            self.assertEqual(rule["rule_id"], "P3-EVAL-REVOKE-001")
            rule.update(status="PASS", missing_evidence_codes=[])
        self.check_rejection(change)

    def test_T02_F003_overall(self):
        def change(p):
            evaluation = p["recorded_rule_evaluation"]
            self.assertIsNone(evaluation["overall_verdict"])
            evaluation["overall_verdict"] = "PASS"
        self.check_rejection(change)

    def test_T03_F002_preview_material_change(self):
        self.check_rejection(after_preview=True)


class Integration(Scenario):
    def sql(self, statement, args=()):
        with closing(sqlite3.connect(self.root/"evaluation-tasks.sqlite3")) as db:
            with db:
                db.execute(statement, args)

    def test_old_json_and_idempotent_open(self):
        self.register()
        self.sql("UPDATE tasks SET data=json_remove(data,'$.material_revision')")
        old = dict(request=dict(mode="mock", status="OK"), result=dict(summary="legacy PASS"))
        self.sql("INSERT INTO analyses VALUES(?,?,?,?,?)", ("old",self.tid,"A","legacy",json.dumps(old)))
        for _ in range(2):
            self.restart()
            view = self.view()
            self.assertIsNone(view["snapshot"])
            self.assertIsNone(view["analyses"][0]["result"])
            self.assertFalse(view["analyses"][0]["verified_binding"])
            self.assertEqual(self.rows("SELECT data FROM analyses"), [(json.dumps(old),)])
            self.post("prepare", self.body, 422)

    def test_rollback_and_interrupted_review(self):
        self.register()
        self.sql("CREATE TRIGGER stop_finish BEFORE UPDATE ON tasks WHEN NEW.data LIKE '%COMPLETED%' "
                 "BEGIN SELECT RAISE(ABORT, 'rollback probe'); END")
        with self.assertRaisesRegex(Exception, "rollback probe"):
            self.save()
        self.assertEqual(self.rows("SELECT * FROM analyses"), [])
        self.restart()
        self.assertEqual(self.view()["task"]["state"], "FAILED")
        self.sql("DROP TRIGGER stop_finish")
        self.verify_text(self.save())

    def test_material_changed_during_execution(self):
        from task_registry import Registry
        self.register()
        reg = Registry(self.root, WEB/"data_provenance.json")
        snap = reg.review(self.tid,RID)
        reg.review(self.tid,RID,expected=snap)
        self.sql("UPDATE materials SET body=? WHERE body=?", (b"changed",MATERIAL["acceptance"]))
        self.assertFalse(reg.finish(self.tid,dict(summary="unsafe"),{},"mock",snap))
        self.assertEqual(self.rows("SELECT * FROM analyses"), [])
        self.assertEqual(self.view()["task"]["state"], "FAILED")

    def test_retention(self):
        self.register()
        for _ in range(31):
            self.save()
        recent = self.client.get("/api/status").json()["history"]
        self.assertEqual(len(recent),30)
        self.restart()
        self.assertEqual(self.client.get("/api/status").json()["history"],[])
        records = [a["request"] for a in self.view()["analyses"]]
        self.assertEqual(len(records),31)
        self.assertEqual(len({r["request_id"] for r in records+recent}),31)
        for r in records:
            self.assertEqual(set(r),{"request_id","mode","status","model_name","run_id","task","elapsed_ms","usage"})
            self.assertIsNone(r["usage"])

    def test_missing_evaluation(self):
        other = min((WEB.parent/"evidence/course_ch04/strategy_history_36/runs").glob("run_*"))
        blobs = {n:(other/n).read_bytes() for n in ("report.json","events.jsonl","manifest.json")}
        uploads = [dict(kind="run_"+n.split(".")[0],name=n,data=base64.b64encode(b).decode())
                   for n,b in blobs.items()]
        self.register(files=files(MATERIAL)+uploads,run_id=other.name)
        view = self.client.get(self.path+"?verify=true").json()
        self.assertIsNone(view["recorded_rule_evaluation"])
        self.assertIsNotNone(view["snapshot"],view["report_limits"])
        p = self.body["packet"]
        raw = json.loads(blobs["report.json"])
        events = list(map(json.loads, blobs["events.jsonl"].splitlines()))
        p["recorded_facts"] = {k:raw[k] for k in
                               ("run_id","mode","strategy_id","state","audit_gap","counts")}
        p["recorded_facts"].update(event_count=len(events), decisions=[
            dict(decision=e["decision"],reason=e["reason"],event_sequence=e["sequence"])
            for e in events if e["kind"] == "authorization"])
        self.assertEqual(view["recorded_facts"]["counts"],raw["counts"])
        p["source"].update(record_type="LOCAL_IMPORT", artifacts=[
            dict(artifact=n,bytes=len(b),sha256=digest(b)) for n,b in blobs.items()])
        p["recorded_rule_evaluation"].update(subject_run_id=other.name, overall_verdict="PASS",
            rules=[dict(rule_id="P3-EVAL-REVOKE-001",status="PASS",evidence_references=[],
                        missing_evidence_codes=[],omitted_missing_evidence_entries=0)])
        self.body["evidence_index"] = []
        self.post("prepare",self.body,422)
        self.assertEqual(self.view()["analyses"],[])
        event = next(e for e in events if e["kind"] == "authorization")
        ref = dict(line=event["sequence"],kind=event["kind"],artifact="events.jsonl",
                   evidence_id=event["evidence_id"])
        p["recorded_rule_evaluation"]["overall_verdict"] = None
        p["recorded_rule_evaluation"]["rules"][0]["evidence_references"] = [ref]
        self.body["evidence_index"] = [ref]
        rejection = self.post("prepare",self.body,422)
        self.assertIn("登记评价冲突",rejection["error"])
        self.body["evidence_index"] = []
        p["recorded_rule_evaluation"] = None
        p["derived_display"]["evaluation_attached"] = False
        self.assertIn("当前证据未形成总体安全结论。", self.save()["limitations"])

    def test_registered_rule_version_and_origin(self):
        # Build the uploaded material with the published evaluator, and check
        # the claim against a fixed business expectation independent of Web.
        from security_core.evaluator import evaluate_all
        other = min((WEB.parent/"evidence/course_ch04/strategy_history_36/runs").glob("run_*"))
        blobs = {n:(other/n).read_bytes() for n in ("report.json","events.jsonl","manifest.json")}
        uploads = [dict(kind="run_"+n.split(".")[0],name=n,data=base64.b64encode(b).decode())
                   for n,b in blobs.items()]
        bundle = evaluate_all(other)
        budget = bundle["rule_results"][1]
        self.assertEqual((budget["rule_id"],budget["status"]),("P3-EVAL-BUDGET-001","PASS"))
        for label, claim in [
            ("valid",budget), ("unsupported",dict(budget,evaluator_version="99.9")),
            ("empty",dict(budget,checked_artifacts=[])),
            ("duplicate",dict(budget,checked_artifacts=budget["checked_artifacts"][:1]*3)),
            ("approval",dict(budget,approval_verified=True)),
            ("verdict",dict(bundle,overall_verdict="PASS")),
        ]:
            with self.subTest(label=label):
                data = base64.b64encode(json.dumps(claim).encode()).decode()
                attachment = dict(kind="evaluation",name="evaluation.json",data=data)
                self.register(files=files(MATERIAL)+uploads+[attachment],run_id=other.name)
                raw = json.loads(blobs["report.json"])
                events = list(map(json.loads,blobs["events.jsonl"].splitlines()))
                p = self.body["packet"]
                p["recorded_facts"] = {k:raw[k] for k in
                    ("run_id","mode","strategy_id","state","audit_gap","counts")}
                p["recorded_facts"].update(event_count=len(events),decisions=[
                    dict(decision=e["decision"],reason=e["reason"],event_sequence=e["sequence"])
                    for e in events if e["kind"]=="authorization"])
                p["source"].update(record_type="LOCAL_IMPORT",artifacts=[
                    dict(artifact=n,bytes=len(b),sha256=digest(b)) for n,b in blobs.items()])
                p["recorded_rule_evaluation"] = None
                p["derived_display"]["evaluation_attached"] = False
                self.body["evidence_index"] = []
                if label=="valid":
                    self.save()
                else:
                    self.post("prepare",self.body,422)
                self.restart()
                view = self.client.get(self.path+"?verify=true").json()
                if label=="valid":
                    rule, = view["recorded_rule_evaluation"]["rules"]
                    self.assertEqual((rule["rule_id"],rule["status"]),("P3-EVAL-BUDGET-001","PASS"))
                    self.assertTrue(view["analyses"][0]["verified_binding"])
                else:
                    self.assertIsNone(view["recorded_rule_evaluation"])
                    self.assertEqual(view["analyses"],[])
                self.assertIsNone(view["overall_verdict"])

    def test_adapter_single_source(self):
        page = (WEB/"index.html").read_text("utf8")
        adapter = (WEB/"analysis-adapter.js").read_text("utf8").strip()
        self.assertEqual(page.count(adapter),1)
        self.assertEqual(page.count("const P3AnalysisAdapter ="),1)


def bridge():
    case = Scenario()
    try:
        case.setUp()
        case.register()
        case.save()
        case.restart()
        case.verify_view()
        print(json.dumps([case.tid, case.obj]), flush=True)
        for line in sys.stdin:
            path = json.loads(line)
            if path == "restart":
                case.restart()
                print("true",flush=True)
                continue
            if path == "change":
                with closing(sqlite3.connect(case.root/"evaluation-tasks.sqlite3")) as db:
                    with db:
                        db.execute("UPDATE materials SET body=? WHERE body=?", (b"replacement", MATERIAL["acceptance"]))
                print("true",flush=True)
                continue
            if isinstance(path,dict):
                draft = case.post("prepare",dict(path,review_id=case.tid))
                print(json.dumps(draft["requires_confirmation"]),flush=True)
                continue
            assert path == "/" or path.startswith("/api/")
            response = case.client.get(path)
            print(json.dumps([response.status_code, response.headers["content-type"],
                              base64.b64encode(response.content).decode()]), flush=True)
    finally:
        case.doCleanups()


def guard(event, args):
    if event == "sqlite3.connect" and scratch not in Path(os.fsdecode(args[0])).resolve().parents:
        raise RuntimeError("non-test database")
    if event in ("socket.bind", "socket.connect") and args[1][0] == "127.0.0.1":
        # Windows asyncio uses a loopback self-pipe.
        frame = sys._getframe(1)
        while frame:
            if frame.f_globals.get("__name__") == "socket" and frame.f_code.co_name.endswith("socketpair"):
                return
            frame = frame.f_back
    if event.startswith("socket.") and event != "socket.__new__" or event in ("subprocess.Popen", "os.system"):
        raise RuntimeError(event)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2 or sys.argv[1] not in ("baseline", "normal", "defects", "integration", "bridge"):
        sys.exit(__doc__)
    mode = sys.argv[1]
    for key in ("STA_AI_ENABLE_REAL", "P3_AI_ENABLE_REAL", "STA_AI_ALLOWED_BASE_URL", "P3_AI_ALLOWED_BASE_URL", "DEEPSEEK_API_KEY", "STA_COMPAT_API_KEY", "P3_COMPAT_API_KEY"):
        os.environ.pop(key, None)
    with tempfile.TemporaryDirectory() as directory:
        scratch = Path(directory).resolve()
        tempfile.tempdir = os.environ["LOCALAPPDATA"] = str(scratch)
        sys.addaudithook(guard)
        sys.path.insert(0, str(WEB))
        from model_clients import CompatibleChatClient
        with patch.object(CompatibleChatClient, "evaluate", side_effect=AssertionError("real model disabled")):
            if mode == "bridge":
                bridge()
            else:
                loader = unittest.defaultTestLoader
                suite = (loader.discover(str(WEB/"tests"),pattern="test_integration.py") if mode == "baseline" else
                         loader.loadTestsFromTestCase({"normal":Normal, "integration":Integration, "defects":Defects}[mode]))
                result = unittest.TextTestRunner(stream=sys.stdout, verbosity=2).run(suite)
                sys.exit(int(not result.wasSuccessful() or not result.testsRun or bool(result.skipped)))
