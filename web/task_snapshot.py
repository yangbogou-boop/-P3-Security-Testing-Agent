"""Bind a Web task to a byte snapshot verified by the shared core."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from security_core.evidence_verification import EvidenceInputError, verify_run_evidence
from security_core.http.contract import strict_json
from security_core.models import InvalidInput
from security_core.evaluator import (
    APPROVED_BUDGET_SCHEMA,
    REVOCATION_WITNESS_SCHEMA,
    evaluate_all,
)
from security_core.scenario_acceptance import (
    APPROVED_EXEMPTIONS_SCHEMA,
    EXPECTED_TRUTH_SCHEMA,
    SCENARIO_BUNDLE_SCHEMA_VERSION as SCENARIO_BUNDLE_SCHEMA,
    SCENARIO_IDS as SCENARIO_ORDER,
    SCENARIO_SCHEMA_VERSION as SCENARIO_ITEM_SCHEMA,
    UNTRUSTED_CASE_SCHEMA,
    evaluate_scenarios,
)

BUSINESS_BASIS_SCHEMAS = {
    "expected_truth": EXPECTED_TRUTH_SCHEMA,
    "approved_budget": APPROVED_BUDGET_SCHEMA,
    "revocation_witness": REVOCATION_WITNESS_SCHEMA,
    "untrusted_case": UNTRUSTED_CASE_SCHEMA,
    "approved_exemptions": APPROVED_EXEMPTIONS_SCHEMA,
}
SCENARIO_CONTRACT_SCHEMAS = {SCENARIO_ITEM_SCHEMA, SCENARIO_BUNDLE_SCHEMA}


class RegistryError(ValueError):
    pass


def need(ok, message):
    if not ok:
        raise RegistryError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def parse_strict_json(raw):
    try:
        return strict_json(raw)
    except InvalidInput as exc:
        raise ValueError(str(exc)) from None


def fingerprint(value):
    return digest(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())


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
        return None, None
    supplied = parse_strict_json(raw)
    need(isinstance(supplied, dict), "独立评价格式无效。")
    need(
        supplied.get("schema_version") not in SCENARIO_CONTRACT_SCHEMAS,
        "六项业务验收契约与三项过程规则评价分离，不能作为过程规则评价附件导入。",
    )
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
             [row["rule_id"] for row in rows] == actual["evaluated_rule_ids"], "评价版本或规则数量不符。")
    expected = {r["rule_id"]: r for r in actual["rule_results"]}
    rules = []
    for row in rows:
        rule = expected.pop(row["rule_id"])
        need(row.get("overall_verdict") is None, "单项规则不能给出总评。")
        for k in ("schema_version", "evaluator_version", "subject_run_id", "status",
                  "evidence_references", "missing_evidence", "checked_artifacts",
                  "observed_facts", "limitations", "provenance", "human_signoff",
                  "approval_verified", "source_authenticated"):
            need(fingerprint(row[k]) == fingerprint(rule[k]), "登记评价与独立复核不一致。")
        rules.append(dict(rule_id=rule["rule_id"], status=rule["status"],
                          evidence_references=rule["evidence_references"],
                          missing_evidence_codes=rule["missing_evidence"],
                          omitted_missing_evidence_entries=0))
    result = dict(subject_run_id=rid, report_type="RULE" if single else "BUNDLE", rules=rules)
    if not single:
        for k in ("bundle_status","human_signoff","approval_verified","source_authenticated",
                  "status_counts","limitations","overall_verdict","evaluated_rule_ids",
                  "has_recorded_violation","has_insufficient_evidence"):
            need(fingerprint(supplied[k]) == fingerprint(actual[k]), "评价包限制或统计不一致。")
        result["overall_verdict"] = None
    meta = dict(
        schema_version=actual["schema_version"] if not single else rows[0]["schema_version"],
        item_schema_version="p3-evaluation-v1",
        evaluator_version=rows[0]["evaluator_version"],
        report_type=result["report_type"],
        overall_verdict=None,
        human_signoff="pending",
        approval_verified=False,
        source_authenticated=False,
    )
    return result, meta


def business_evaluation(blobs, rid, identity, rev, verification, external_rows):
    kwargs = {}
    external_meta = {}
    for kind, expected_schema in BUSINESS_BASIS_SCHEMAS.items():
        entry = external_rows.get(kind)
        if entry is None:
            external_meta[kind] = None
            continue
        meta, body = entry
        try:
            parsed = parse_strict_json(body)
        except (ValueError, TypeError):
            parsed = None
        kwargs[kind] = parsed if parsed is not None else []
        external_meta[kind] = dict(
            id=meta["id"],
            name=meta["name"],
            source=meta["source"],
            bytes=meta["bytes"],
            sha256=meta["sha256"],
            schema_version=parsed.get("schema_version") if isinstance(parsed, dict) else None,
        )
    bundle = evaluate_scenarios(artifacts=blobs, **kwargs)
    need(
        bundle.get("schema_version") == SCENARIO_BUNDLE_SCHEMA
        and bundle.get("subject_run_id") == rid
        and bundle.get("evaluated_scenario_ids") == list(SCENARIO_ORDER)
        and bundle.get("overall_verdict") is None
        and bundle.get("human_signoff") == "pending"
        and bundle.get("approval_verified") is False
        and bundle.get("source_authenticated") is False,
        "六项业务验收评价输出不符合只读契约或安全边界。",
    )
    scenarios = []
    for row in bundle["scenario_results"]:
        need(
            row.get("schema_version") == SCENARIO_ITEM_SCHEMA
            and row.get("subject_run_id") == rid
            and row.get("human_signoff") == "pending"
            and row.get("approval_verified") is False
            and row.get("source_authenticated") is False,
            "单项业务验收评价不符合独立契约边界。",
        )
        scenarios.append(
            dict(
                schema_version=row["schema_version"],
                evaluator_version=row["evaluator_version"],
                scenario_id=row["scenario_id"],
                scenario_title=row["scenario_title"],
                related_requirements=row["related_requirements"],
                related_process_rules=row["related_process_rules"],
                applicable_scope=row["applicable_scope"],
                required_raw_facts=row["required_raw_facts"],
                independent_criterion=row["independent_criterion"],
                observed_facts=row["observed_facts"],
                status=row["status"],
                actual_verdict=row["actual_verdict"],
                evidence_references=row["evidence_references"],
                missing_evidence=row["missing_evidence"],
                auxiliary_input_diagnostics=list(row.get("auxiliary_input_diagnostics") or []),
                limitations=row["limitations"],
                suggested_next_check=row["suggested_next_check"],
                human_signoff="pending",
                approval_verified=False,
                source_authenticated=False,
            )
        )
    return dict(
        schema_version=bundle["schema_version"],
        item_schema_version=SCENARIO_ITEM_SCHEMA,
        evaluator_version=bundle["evaluator_version"],
        subject_run_id=rid,
        bundle_status=bundle["bundle_status"],
        evaluated_scenario_ids=bundle["evaluated_scenario_ids"],
        status_counts=bundle["status_counts"],
        has_recorded_violation=bundle["has_recorded_violation"],
        has_insufficient_evidence=bundle["has_insufficient_evidence"],
        overall_verdict=None,
        human_signoff="pending",
        approval_verified=False,
        source_authenticated=False,
        binding=dict(
            task_id=identity["id"],
            object_id=identity["object_id"],
            object_version=identity["object_version"],
            run_id=rid,
            material_revision=rev,
            verification_id=verification["verification_id"],
            artifact_digests=verification["artifact_digests"],
            evaluator_version=bundle["evaluator_version"],
            external_inputs=external_meta,
        ),
        evidence_consistency=bundle["evidence_consistency"],
        limitations=bundle["limitations"],
        suggested_next_checks=bundle["suggested_next_checks"],
        scenarios=scenarios,
    )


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
    external_rows = {}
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
        elif kind in BUSINESS_BASIS_SCHEMAS:
            need(kind not in external_rows, f"同一任务仅允许登记一份 {kind} 外部业务依据。")
            external_rows[kind] = (m, body)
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
    rule_eval, rule_meta = evaluation(raw, blobs, rid)
    biz_eval = business_evaluation(blobs, rid, identity, rev, v, external_rows)
    return dict(record_type="EMBEDDED_HISTORY" if rid == reg.sample else "LOCAL_IMPORT", identity=identity, material_revision=rev, materials=[m for m,_ in rows],
                verification=v, recorded_facts=facts, evaluation_source=origin,
                recorded_rule_evaluation=rule_eval, rule_evaluation_meta=rule_meta,
                business_scenario_evaluation=biz_eval,
                overall_verdict=None, human_signoff="pending",
                approval_verified=False, source_authenticated=False)
