"""Bind a Web task to a byte snapshot verified by the shared core."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from p3_core.evidence_verification import EvidenceInputError, verify_run_evidence
from p3_core.evaluator import evaluate_all


class RegistryError(ValueError):
    pass


def need(ok, message):
    if not ok:
        raise RegistryError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(value):
    return digest(json.dumps(value, sort_keys=True, separators=(",", ":")).encode())


def materials(cx, tid):
    rows = []
    for row in cx.execute("SELECT id,data,body FROM materials WHERE task_id=? ORDER BY id", (tid,)):
        m = json.loads(row["data"])
        need(row["id"] == m["id"], "材料身份不匹配。")
        rows.append((m, row["body"]))
    return rows


def revision(rows):
    return fingerprint([(m, digest(body) if body is not None else None) for m, body in rows])


def evaluation(raw, blobs, rid):
    if raw is None:
        return None
    supplied = json.loads(raw)
    # The existing evaluator accepts directories only. Never follow a path from an upload.
    with tempfile.TemporaryDirectory() as tmp:
        for name, body in blobs.items():
            (Path(tmp)/name).write_bytes(body)
        actual = evaluate_all(Path(tmp))
    need(supplied.get("subject_run_id") == actual["subject_run_id"] == rid
         and supplied.get("overall_verdict") is None, "评价身份或总体判定冲突。")
    single = "rule_id" in supplied
    rows = [supplied] if single else supplied["rule_results"]
    if not single:
        need(supplied["schema_version"] == actual["schema_version"] and
             len(rows) == len(actual["rule_results"]), "评价版本或规则数量不符。")
    expected = {r["rule_id"]: r for r in actual["rule_results"]}
    rules = []
    for row in rows:
        rule = expected.pop(row["rule_id"])
        need(row.get("overall_verdict") is None, "单项规则不能给出总评。")
        for k in ("schema_version", "evaluator_version", "subject_run_id", "status",
                  "evidence_references", "missing_evidence", "checked_artifacts",
                  "observed_facts", "limitations", "provenance"):
            need(fingerprint(row[k]) == fingerprint(rule[k]), "登记评价与独立复核不一致。")
        rules.append(dict(rule_id=rule["rule_id"], status=rule["status"],
                          evidence_references=rule["evidence_references"],
                          missing_evidence_codes=rule["missing_evidence"],
                          omitted_missing_evidence_entries=0))
    result = dict(subject_run_id=rid, report_type="RULE" if single else "BUNDLE", rules=rules)
    if not single:
        for k in ("bundle_status","human_signoff","approval_verified","source_authenticated",
                  "status_counts","limitations","overall_verdict"):
            need(fingerprint(supplied[k]) == fingerprint(actual[k]), "评价包限制或统计不一致。")
        result["overall_verdict"] = None
    return result


def rebuild(reg, cx, task):
    try:
        return _snapshot(reg, cx, task)
    except RegistryError:
        raise
    except (EvidenceInputError, OSError, KeyError, TypeError, ValueError, AttributeError,
            IndexError, RecursionError) as exc:
        raise RegistryError("原件缺失或无法核验，未取得可信快照。") from exc


def _snapshot(reg, cx, task):
    rid = task["run_id"]
    need(rid and not task["missing"], "任务缺少运行或必要材料。")
    owner = cx.execute("SELECT object_id FROM tasks WHERE id=?", (task["id"],)).fetchone()
    need(owner and owner[0] == task["object_id"], "任务归属冲突。")
    obj = reg._one(cx, "objects", task["object_id"])
    binding = cx.execute("SELECT object_id,version FROM bindings WHERE run_id=?", (rid,)).fetchone()
    need(binding and tuple(binding) == (obj["id"], obj["version"]) ==
         (task["object_id"], task["object_version"]) and obj["type"] == "teaching", "对象或版本不匹配。")
    rows = materials(cx, task["id"])
    rev = revision(rows)
    need(task.get("material_revision") == rev, "缺少登记快照或材料已变化，请重新登记。")
    blobs, raw, origin = {}, None, None
    kinds = set()
    for m, body in rows:
        kind = m["kind"]
        kinds.add(kind)
        if body is None:
            name = m["name"]
            path = reg.sample_evaluation if kind == "evaluation" else reg.sample_sources[name]
            need(rid == reg.sample and m["source"] == path, "归档路径不匹配。")
            body = (ROOT/path).read_bytes()
            meta = reg.sources[path]
        else:
            meta = m
        need(len(body) == meta["bytes"] and digest(body) == meta["sha256"], "材料指纹不匹配。")
        if kind == "evaluation":
            raw = body
            origin = dict(source=m["source"], id=m["id"], sha256=digest(body))
        for name, role in reg.run_files.items():
            if kind == role:
                blobs[name] = body
    need({"requirements","acceptance"} <= kinds and
         (task["scope"] != "interface" or "openapi" in kinds), "必要材料不全。")
    v = verify_run_evidence(artifacts=blobs)
    need(v["contract_version"] == "p3-unified-evidence-verification-v1" and
         v["integrity"] == "VERIFIED" and v["consistency"] == "CONSISTENT" and
         v["run_id"] == rid and v["artifact_digests"] == {
             n:dict(bytes=m["bytes"],sha256=m["sha256"]) for n,m in reg.archive[rid].items()} and
         v["execution_kind"] == "OFFLINE_SIMULATION", "核心核验未通过或运行不匹配。")
    facts = {k:v[k] for k in ("run_id","mode","strategy_id","counts","event_count","audit_gap")}
    facts.update(state=v["run_state"], decisions=[
        dict(decision=c["authorization"], reason=c["reason"], event_sequence=c["decision_sequence"],
             attempt_id=c["attempt_id"], evidence_ids=c["evidence_ids"]) for c in v["checks"]])
    identity = {k:task[k] for k in ("id","object_id","object_version","run_id","scope","scope_note","name","object_name")}
    return dict(record_type="EMBEDDED_HISTORY" if rid == reg.sample else "LOCAL_IMPORT", identity=identity, material_revision=rev, materials=[m for m,_ in rows],
                verification=v, recorded_facts=facts, evaluation_source=origin,
                recorded_rule_evaluation=evaluation(raw, blobs, rid), overall_verdict=None)
