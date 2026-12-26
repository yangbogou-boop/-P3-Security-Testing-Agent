"""Local registry for document-only evidence review."""
import base64
import binascii
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

TYPES = {"software", "website", "api", "teaching"}
BUSINESS_BASIS_KINDS = {"expected_truth", "approved_budget", "revocation_witness", "untrusted_case", "approved_exemptions"}
KINDS = {"requirements", "openapi", "acceptance", "test_report", "run_report",
         "run_manifest", "run_events", "evaluation", "authorization", *BUSINESS_BASIS_KINDS}
RUN_FILES = {"report.json": "run_report", "manifest.json": "run_manifest", "events.jsonl": "run_events"}
SCOPES = {"functional", "interface", "evidence"}
TEACHING_MATERIALS = {
    "requirements": "brief/P3_specification_v1.0-rc2.md",
    "acceptance": "eval/P3_GWT_scenarios.md",
    "authorization": "brief/P3_authorization_boundary.md",
}
TEACHING_DEMO = "embedded-history-v1"


from task_snapshot import (BUSINESS_BASIS_SCHEMAS, RegistryError, need, parse_strict_json,
                           rebuild, revision, materials, fingerprint)


def clean(raw, key, limit, required=False):
    v = raw.get(key, "")
    need(isinstance(v, str) and len(v) <= limit and (not required or v.strip()), "请核对字段 " + key + " 的内容和长度。")
    return v.strip()


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Registry:
    def __init__(self, state_dir, provenance):
        self.path = Path(state_dir) / "evaluation-tasks.sqlite3"
        source = json.loads(provenance.read_bytes())
        self.sources = source["source_files"]
        self.run_files = RUN_FILES
        self.sample = source["sections"]["运行总览"]["record"] if "运行总览" in source["sections"] else None
        if not self.sample:
            self.sample = next(part.split("/")[-2] for part in source["source_files"] if part.endswith("/report.json"))
        self.archive = {}
        for path, entry in source["sections"]["历史实验"]["archived_artifacts"].items():
            rid, name = path.split("/")
            self.archive.setdefault(rid, {})[name] = entry
        self.archive[self.sample] = {p.rsplit("/", 1)[-1]: v for p, v in source["source_files"].items()
                                     if "/" + self.sample + "/" in p}
        self.sample_sources = {p.rsplit("/", 1)[-1]: p for p in source["source_files"] if "/" + self.sample + "/" in p}
        self.sample_evaluation = next(p for p in source["source_files"] if p.endswith("/bundle_history_good.json"))

    @contextmanager
    def db(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        cx = sqlite3.connect(self.path)
        cx.row_factory = sqlite3.Row
        try:
            cx.execute("PRAGMA foreign_keys=ON")
            cx.executescript("""
            CREATE TABLE IF NOT EXISTS objects(id TEXT PRIMARY KEY, data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS bindings(run_id TEXT PRIMARY KEY, object_id TEXT NOT NULL REFERENCES objects(id), version TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY, object_id TEXT NOT NULL REFERENCES objects(id), data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS materials(id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(id), data TEXT NOT NULL, body BLOB);
            CREATE TABLE IF NOT EXISTS history(seq INTEGER PRIMARY KEY, task_id TEXT NOT NULL, state TEXT NOT NULL, time TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS analyses(id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(id),
              model_slot TEXT NOT NULL, model_config_id TEXT NOT NULL, data TEXT NOT NULL);
            """)
            with cx:
                yield cx
        finally:
            cx.close()

    def _one(self, cx, table, id):
        row = cx.execute(f"SELECT data FROM {table} WHERE id=?", (id,)).fetchone()
        need(row is not None, "未找到对象或任务。")
        return json.loads(row["data"])

    def index(self):
        with self.db() as cx:
            return {k: [json.loads(r[0]) for r in cx.execute(f"SELECT data FROM {k} ORDER BY rowid DESC")]
                    for k in ("objects", "tasks")}

    def object_save(self, raw):
        with self.db() as cx:
            cx.execute("BEGIN IMMEDIATE")
            return self._save_object(cx, raw)

    def _save_object(self, cx, raw):
        text = {k: clean(raw,k,n,k in {"name","type","version"}) for k,n in
                (("name",100),("type",20),("version",80),("description",2000),("reference",400),
                 ("scope",2000),("acceptance",2000),("evidence",1000),("authorization",1000))}
        need(text["type"] in TYPES, "请选择对象类型。")
        oid = raw.get("id")
        old = self._one(cx, "objects", oid) if isinstance(oid,str) and oid else None
        need(not old or not old["archived"], "归档对象不可编辑。")
        if old and old["type"] == "teaching" and text["type"] != "teaching":
            need(cx.execute("SELECT 1 FROM bindings WHERE object_id=?", (oid,)).fetchone() is None, "已关联教学归档的对象不能变为真实对象。")
        item = dict(text,id=oid if old else uuid4().hex,archived=False,updated_at=now(),created_at=old["created_at"] if old else now())
        cx.execute("INSERT INTO objects VALUES (?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data", (item["id"],json.dumps(item)))
        return item

    def archive_item(self, table, id):
        with self.db() as cx:
            cx.execute("BEGIN IMMEDIATE")
            item = self._one(cx,table,id)
            if table == "tasks":
                need(item["state"] != "REVIEWING", "请等待本次分析结束。")
                if item["state"] == "ARCHIVED": return item
                self._move(cx,item,"ARCHIVED")
            else:
                item.update(archived=True,updated_at=now())
                cx.execute("UPDATE objects SET data=? WHERE id=?", (json.dumps(item), id))
            return item

    def _move(self,cx,task,state):
        task.update(state=state,updated_at=now())
        cx.execute("UPDATE tasks SET data=? WHERE id=?", (json.dumps(task),task["id"]))
        cx.execute("INSERT INTO history(task_id,state,time) VALUES (?,?,?)",(task["id"],state,task["updated_at"]))

    def _uploads(self, files):
        need(type(files) is list and len(files) <= 16,"每项任务最多 16 个材料。")
        uploads = []
        total = 0
        for raw in files:
            need(type(raw) is dict,"材料格式无效。")
            kind = clean(raw,"kind",40,True)
            name = clean(raw,"name",230,True)
            need(kind in KINDS and not any(c in name for c in "/\\") and all(ord(c)>=32 for c in name),"材料类别或名称无效。")
            try:
                data = base64.b64decode(raw.get("data",""),validate=True)
            except (ValueError, TypeError, binascii.Error) as exc:
                raise RegistryError("材料编码无效。") from exc
            total += len(data)
            need(0 < len(data) <= 8*1024*1024 and total <= 24*1024*1024,"单文件限 8 MiB，任务材料合计限 24 MiB。")
            uploads.append((dict(id=uuid4().hex,kind=kind,name=name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),source="本地选取副本"),data))
        return uploads

    def create_task(self, raw):
        uploads = self._uploads(raw.get("files",[]))
        with self.db() as cx:
            cx.execute("BEGIN IMMEDIATE")
            return self._create_task(cx, raw, uploads)

    def _create_task(self, cx, raw, uploads, teaching_demo=False):
        task_name = clean(raw,"name",120,True)
        scope = clean(raw,"scope",20,True)
        need(scope in SCOPES,"请选择评价范围。")
        scope_note = clean(raw,"scope_note",2000)
        oid = clean(raw,"object_id",40,True)
        run_id = clean(raw,"run_id",40)
        obj = self._one(cx,"objects",oid)
        need(not obj["archived"], "归档对象不可创建新任务。")
        if run_id:
            need(obj["type"] == "teaching" and run_id in self.archive,
                 "该运行是教学归档或缺少可信对象身份，无法关联到此对象。")
            found = cx.execute("SELECT object_id,version FROM bindings WHERE run_id=?", (run_id,)).fetchone()
            need(not found or tuple(found) == (oid,obj["version"]),"该运行已绑定到另一教学对象。")
            if run_id == self.sample:
                need(not any(m["kind"] in RUN_FILES.values() or m["kind"] == "evaluation" for m,_ in uploads),
                     "内置示例已包含三件套及原始规则评价。")
                for name,meta in self.archive[run_id].items():
                    uploads.append((dict(id=uuid4().hex,kind=RUN_FILES[name],name=name,source=self.sample_sources[name],**meta),None))
                uploads.append((dict(id=uuid4().hex,kind="evaluation",name="bundle_history_good.json",source=self.sample_evaluation),None))
            else:
                for name,kind in RUN_FILES.items():
                    matches = [m for m,_ in uploads if m["kind"] == kind]
                    expected = self.archive[run_id][name]
                    need(len(matches)==1 and matches[0]["sha256"]==expected["sha256"] and matches[0]["bytes"]==expected["bytes"],
                         "运行三件套与该 Run ID 的归档指纹不符。")
                evaluations = [data for m,data in uploads if m["kind"]=="evaluation"]
                need(len(evaluations)<=1,"同一运行仅关联一个独立评价文件。")
                if evaluations:
                    try: value = parse_strict_json(evaluations[0])
                    except (ValueError,RecursionError) as exc: raise RegistryError("独立评价 JSON 无法解析。") from exc
                    need(isinstance(value,dict) and value.get("subject_run_id")==run_id,"独立评价与运行身份不符。")
            cx.execute("INSERT OR IGNORE INTO bindings VALUES (?,?,?)",(run_id,oid,obj["version"]))
        for bkind in BUSINESS_BASIS_SCHEMAS:
            bdocs = [data for m, data in uploads if m["kind"] == bkind]
            if not bdocs:
                continue
            need(bool(run_id), f"外部业务依据 {bkind} 须关联离线运行。")
            need(len(bdocs) == 1, f"同一任务仅允许登记一份 {bkind} 外部业务依据。")
            try:
                parse_strict_json(bdocs[0])
            except (ValueError, RecursionError) as exc:
                raise RegistryError(f"外部业务依据 {bkind} JSON 无法解析。") from exc
        kinds = {m["kind"] for m,_ in uploads}
        missing = [key for key in ("requirements","acceptance") if key not in kinds]
        if scope == "interface" or obj["type"] == "api":
            if "openapi" not in kinds: missing.append("openapi")
        if not run_id and "test_report" not in kinds: missing.append("test_report")
        task = dict(id=uuid4().hex,name=task_name,object_id=oid,object_name=obj["name"],object_version=obj["version"],
                    scope=scope,scope_note=scope_note,run_id=run_id,missing=missing,
                    created_at=now(),updated_at=now(),state="DRAFT")
        if teaching_demo:
            task["teaching_demo"] = TEACHING_DEMO
        cx.execute("INSERT INTO tasks VALUES (?,?,?)",(task["id"],oid,json.dumps(task)))
        cx.execute("INSERT INTO history(task_id,state,time) VALUES (?,?,?)",(task["id"],"DRAFT",task["created_at"]))
        for m,data in uploads:
            cx.execute("INSERT INTO materials VALUES (?,?,?,?)",(m["id"],task["id"],json.dumps(m),data))
        task["material_revision"] = revision(materials(cx, task["id"]))
        cx.execute("UPDATE tasks SET data=? WHERE id=?", (json.dumps(task),task["id"]))
        if not raw.get("draft"):
            self._move(cx,task,"EVIDENCE_REQUIRED" if missing else "READY_FOR_REVIEW")
        return task

    def load_teaching_demo(self):
        """Explicitly register this repository's sample, without evaluating any external system."""
        with self.db() as cx:
            cx.execute("BEGIN IMMEDIATE")
            found = cx.execute("SELECT object_id,version FROM bindings WHERE run_id=?", (self.sample,)).fetchone()
            if found:
                obj = self._one(cx, "objects", found["object_id"])
                need(obj["type"] == "teaching" and not obj["archived"] and obj["version"] == found["version"],
                     "内置教学运行已绑定的对象归档或身份已变化；不能自动改绑。")
                # The binding cannot be changed. Reuse an active demo only on that owner.
                for row in cx.execute("SELECT data FROM tasks WHERE object_id=? ORDER BY rowid DESC", (obj["id"],)):
                    task = json.loads(row[0])
                    if (task.get("teaching_demo") == TEACHING_DEMO and task["run_id"] == self.sample
                            and task["state"] != "ARCHIVED"):
                        rebuild(self, cx, task)
                        return dict(task=task, created=False)
            else:
                # Do not select by user-supplied names or overwrite manually registered objects.
                obj = self._save_object(cx, dict(
                    name="内置教学示例 · V1 离线模拟靶场", type="teaching", version="V1",
                    description="复核本仓库冻结的离线模拟工件和独立规则评价，不重新执行测试。",
                    reference="仅本地合成夹具标识；不访问真实外部目标。",
                    scope="教学归档证据、授权控制、预算控制和撤权边界。",
                    acceptance="候选规格及 GWT 验收场景；不等同于真实系统或教师批准。",
                    evidence="原始运行三件套和历史独立评价，须由统一核验器重新核验。",
                    authorization="仅教学边界草案；正式授权、独立见证和人工签署未核实。"))
            root = Path(__file__).resolve().parents[1]
            try:
                files = [dict(kind=kind, name=Path(path).name,
                              data=base64.b64encode((root/path).read_bytes()).decode("ascii"))
                         for kind, path in TEACHING_MATERIALS.items()]
            except OSError as exc:
                raise RegistryError("仓库教学材料缺失或不可读，未加载演示任务。") from exc
            uploads = self._uploads(files)
            for meta, _ in uploads:
                meta["source"] = "仓库教学材料：" + TEACHING_MATERIALS[meta["kind"]]
            task = self._create_task(cx, dict(
                name="内置教学演示 · V1 离线运行证据复核", scope="evidence",
                scope_note="历史离线模拟；候选验收规范与授权边界草案不证明正式授权或总体通过。",
                object_id=obj["id"], run_id=self.sample, draft=False), uploads, teaching_demo=True)
            # Use exactly the regular task's fingerprint, artifact and evaluator verification.
            # Any missing or changed original rolls back the whole registration.
            rebuild(self, cx, task)
            return dict(task=task, created=True)

    def detail(self,id,include_run=False,verify=False):
        with self.db() as cx:
            cx.execute("BEGIN")
            task=self._one(cx,"tasks",id)
            materials = [json.loads(r[0]) for r in cx.execute("SELECT data FROM materials WHERE task_id=?",(id,))]
            view=dict(task=task,materials=materials,history=[dict(r) for r in cx.execute("SELECT state,time FROM history WHERE task_id=? ORDER BY seq",(id,))],
                      analyses=[dict(json.loads(r["data"]),model_slot=r["model_slot"],model_config_id=r["model_config_id"])
                                for r in cx.execute("SELECT * FROM analyses WHERE task_id=? ORDER BY rowid DESC",(id,))])
            snap = None
            limits = []
            verified_attempted = bool(verify or view["analyses"])
            if verified_attempted:
                try:
                    snap = rebuild(self,cx,task)
                except RegistryError as exc:
                    limits.append(str(exc))
                    limits.append("未取得可信任务快照，六项业务验收评价不可用或已失效。" if task["run_id"]
                                  else "任务未关联离线运行，未生成六项业务验收评价。")
            else:
                limits.append("尚未执行详情核验。")
            for item in view["analyses"]:
                bound = item.pop("snapshot", None)
                seal = item.pop("binding_sha256", None)
                legacy_missing_biz = isinstance(bound, dict) and "business_scenario_evaluation" not in bound
                valid = bool(snap and bound == snap and seal == fingerprint([bound,item["result"],item["request"]]))
                item["verified_binding"] = valid
                if legacy_missing_biz:
                    item["legacy_missing_business_snapshot"] = True
                if not valid:
                    item["result"] = None
                    if legacy_missing_biz and snap is not None:
                        limits.append("历史分析记录缺少六项业务评价快照，已按兼容降级策略隐藏旧分析结论。")
                    else:
                        limits.append("历史分析缺少有效绑定或原件已变化，已隐藏结论。")
            if snap:
                limits.extend(snap["verification"]["limitations"])
                limits.extend(snap["business_scenario_evaluation"]["limitations"])
                if not snap["evaluation_source"]:
                    limits.append("未登记独立评价，不能形成规则判定。")
                if snap["business_scenario_evaluation"]["has_insufficient_evidence"]:
                    limits.append("六项业务验收评价存在证据不足项，缺失外部真值、批准预算、独立撤权见证或预批豁免时保留未定，人工签署待完成。")
            view.update(snapshot=snap, recorded_facts=(snap or {}).get("recorded_facts"),
                        recorded_rule_evaluation=(snap or {}).get("recorded_rule_evaluation"),
                        rule_evaluation_meta=(snap or {}).get("rule_evaluation_meta"),
                        business_scenario_evaluation=(snap or {}).get("business_scenario_evaluation"),
                        overall_verdict=None, human_signoff="pending",
                        approval_verified=False, source_authenticated=False,
                        report_limits=list(dict.fromkeys(limits)))
            if include_run and snap and task["run_id"] and task["run_id"]!=self.sample:
                view["run_files"]={m["kind"]:dict(name=m["name"],data=base64.b64encode(r[1]).decode("ascii"))
                                   for r in cx.execute("SELECT data,body FROM materials WHERE task_id=?",(id,))
                                   if (m:=json.loads(r[0]))["kind"] in [*RUN_FILES.values(),"evaluation"]}
            return view

    def review(self,id,run_id,expected=None):
        with self.db() as cx:
            cx.execute("BEGIN IMMEDIATE")
            task=self._one(cx,"tasks",id)
            need(task["run_id"] and task["run_id"]==run_id, "任务与当前运行身份不匹配。")
            need(task["state"] in {"READY_FOR_REVIEW","FAILED","COMPLETED"}, "任务尚未满足分析条件。")
            snap = rebuild(self,cx,task)
            if expected is not None:
                need(snap == expected, "预览已失效，请重新核验材料。")
                self._move(cx,task,"REVIEWING")
            return snap

    def finish(self,id,analysis,record,config_id,snapshot):
        with self.db() as cx:
            cx.execute("BEGIN IMMEDIATE")
            task=self._one(cx,"tasks",id)
            need(task["state"]=="REVIEWING","任务当前不在分析状态。")
            try:
                need(rebuild(self,cx,task) == snapshot, "执行期间材料已变化。")
            except RegistryError:
                self._move(cx,task,"FAILED")
                return False
            cx.execute("INSERT INTO analyses VALUES (?,?,?,?,?)",
                       (uuid4().hex,id,"A",config_id,json.dumps(dict(result=analysis,request=record,time=now(),snapshot=snapshot,
                            binding_sha256=fingerprint([snapshot,analysis,record])))))
            self._move(cx,task,"COMPLETED" if analysis is not None else "FAILED")

            return True

    def recover(self):
        if not self.path.exists(): return
        with self.db() as cx:
            cx.execute("BEGIN IMMEDIATE")
            for row in cx.execute("SELECT data FROM tasks").fetchall():
                task=json.loads(row[0])
                if task["state"]=="REVIEWING":self._move(cx,task,"FAILED")

    def supplement(self,raw):
        id=clean(raw,"id",40,True)
        uploads=self._uploads(raw.get("files",[]))
        need(all(m["kind"] not in [*RUN_FILES.values(),"evaluation",*BUSINESS_BASIS_KINDS] for m,_ in uploads),
             "关联运行、规则评价及外部业务依据在任务建立时锁定。")
        with self.db() as cx:
            cx.execute("BEGIN IMMEDIATE")
            task=self._one(cx,"tasks",id)
            need(task["state"] in {"DRAFT","EVIDENCE_REQUIRED","READY_FOR_REVIEW"},"此状态不可追加材料。")
            count, size=cx.execute("SELECT COUNT(*),COALESCE(SUM(length(body)),0) FROM materials WHERE task_id=?",(id,)).fetchone()
            need(count+len(uploads)<=20 and size+sum(len(b) for _,b in uploads)<=24*1024*1024,"任务材料数量或容量超限。")
            for m,data in uploads:
                cx.execute("INSERT INTO materials VALUES (?,?,?,?)",(m["id"],id,json.dumps(m),data))
            if "material_revision" in task:
                task["material_revision"] = revision(materials(cx,id))
            added={m["kind"] for m,_ in uploads}
            task["missing"]=[kind for kind in task["missing"] if kind not in added]
            self._move(cx,task,"EVIDENCE_REQUIRED" if task["missing"] else "READY_FOR_REVIEW")
            return task

    def material(self, task_id, material_id):
        with self.db() as cx:
            row=cx.execute("SELECT data,body FROM materials WHERE task_id=? AND id=?",(task_id,material_id)).fetchone()
            need(row is not None and row["body"] is not None,"未取得此材料的本地副本。")
            return json.loads(row["data"]),row["body"]
