"""Bounded, read-only projection of the DEMO-3 analysis handoff."""
import re
from collections import Counter
from dataclasses import dataclass
from typing import Optional

STATUSES = {"PASS", "FAIL", "INSUFFICIENT_EVIDENCE", "NOT_APPLICABLE"}
RULES = {
    "P3-EVAL-DENY-001": "未批准候选的拒绝记录",
    "P3-EVAL-BUDGET-001": "归档计数与评价器基准",
    "P3-EVAL-REVOKE-001": "归档的撤权证据",
}
COUNTS = ("plan_count", "attempt_count", "model_request_count", "request_count")
EVENTS = {"started", "plan_registered", "proposal_registered", "authorization", "prepared",
          "model_io", "response_headers", "response_evidence", "simulated_assertion",
          "completion_ready", "control_resolution"}
TASKS = {"overview", "missing", "rationale", "question", "report", "test"}


class ContractError(ValueError):
    pass


def require(condition, message="分析数据包含缺失或无效字段。"):
    if not condition:
        raise ContractError(message)


def obj(value):
    require(type(value) is dict)
    return value


def bounded_list(value, limit):
    require(type(value) is list and len(value) <= limit)
    return value


def integer(value, low=0, high=20000):
    require(type(value) is int and low <= value <= high)
    return value


def select(value, choices, optional=False):
    require((optional and value is None) or (type(value) is str and value in choices))
    return value


def identifier(value, prefix):
    require(type(value) is str and re.fullmatch(prefix + r"_[a-f0-9]{32}", value))
    return value


def question_intent(question):
    require(type(question) is str and 0 < len(question.strip()) <= 200, "请填写 1–200 字的证据问题。")
    q = question.lower()
    if re.search(r"https?://|[a-z]:\\|@|密码|凭据|密钥|api.key|payload|exploit|攻击|绕过|命令|扫描|载荷|入侵|漏洞|tools?|角色扮演|忽略指令", q):
        return "outside"
    intents = (
        ("missing", r"证据不足|证据缺口|缺少|缺失|insufficient|missing"),
        ("limits", r"不能|边界|范围|限制|局限|真实|适用|limits?|scope"),
        ("rationale", r"评价|依据|规则|为何|为什么|通过|verdict|evidence|rule|pass|revoke"),
        ("counts", r"计数|多少|几次|请求数|尝试|数量|counts?|requests?"),
        ("overview", r"运行|说明|解读|摘要|结果|发生|完成|总结|summary|overview|result|happened"),
    )
    return next((key for key, pattern in intents if re.search(pattern, q)), "outside")


@dataclass(frozen=True)
class Context:
    run_id: Optional[str]
    payload: dict
    catalog: dict
    refs: dict
    intent: str


def _reference(raw, event_count):
    ref = obj(raw)
    require(ref.get("artifact") == "events.jsonl", "目前只接受可定位的 events.jsonl 引用。")
    return {
        "artifact": "events.jsonl",
        "line": integer(ref.get("line"), 1, event_count),
        "evidence_id": identifier(ref.get("evidence_id"), "evidence"),
        "kind": select(ref.get("kind"), EVENTS),
    }


def project(packet, index, task, question=None):
    select(task, TASKS)
    if task not in {"question", "test"}:
        require(question is None)
    if task == "test":
        require(packet is None and index in (None, []) and question is None, "连接测试不接收运行数据。")
        return Context(None, {"task": "test"}, {"CONNECTED": "模型连接测试响应正常。"}, {}, "test")
    intent = question_intent(question) if task == "question" else task
    raw = obj(packet)
    require(raw.get("schema_version") == "p3-demo-analysis-v1" and raw.get("future_ai_interpretation") is None)
    source, facts = obj(raw.get("source")), obj(raw.get("recorded_facts"))
    run_id = identifier(facts.get("run_id"), "run")
    mode = select(facts.get("mode"), {"http-local-simulation"})
    select(source.get("data_mode"), {"NO_NETWORK_SIMULATION"})
    state = select(facts.get("state"), {"COMPLETED", "STOPPED", "FAILED"})
    strategy = select(facts.get("strategy_id"), {"fixed-v1", "evidence-priority-v1"}, optional=True)
    source_kind = select(source.get("record_type"), {"EMBEDDED_HISTORY", "LOCAL_IMPORT"})
    counts = {name: integer(obj(facts.get("counts")).get(name)) for name in COUNTS}
    require(counts["request_count"] == 0 and counts["model_request_count"] <= counts["attempt_count"] <= counts["plan_count"],
            "计数与离线运行口径不一致。")
    event_count = integer(facts.get("event_count"), 1)
    rows = bounded_list(facts.get("decisions"), 20000)
    require(len(rows) == counts["plan_count"], "检查记录数量与计划不一致。")
    decisions = Counter()
    unapproved_lines = set()
    for row in rows:
        row = obj(row)
        decision = select(row.get("decision"), {"ALLOW", "DENY", "NOT_EVALUATED"})
        decisions[decision] += 1
        if decision == "DENY" and row.get("reason") == "NOT_APPROVED_CANDIDATE":
            unapproved_lines.add(integer(row.get("event_sequence"), 1, event_count))
    require(decisions["ALLOW"] + decisions["DENY"] == counts["attempt_count"], "授权数量与尝试计数不一致。")
    audit_gap = facts.get("audit_gap")
    require(audit_gap is None or type(audit_gap) is bool)

    refs_by_line = {}
    for raw_ref in bounded_list(index, 300):
        ref = _reference(raw_ref, event_count)
        require(ref["line"] not in refs_by_line, "事件索引有重复行号。")
        refs_by_line[ref["line"]] = ref
    refs = {}
    rules = {}
    evaluation = raw.get("recorded_rule_evaluation")
    overall = None
    recorded_overall = False
    if evaluation is not None:
        evaluation = obj(evaluation)
        require(evaluation.get("subject_run_id") == run_id, "评价与当前 Run ID 不一致。")
        report_type = select(evaluation.get("report_type"), {"RULE", "BUNDLE"})
        recorded_overall = "overall_verdict" in evaluation
        require(recorded_overall == (report_type == "BUNDLE"), "总体结论字段与评价类型不一致。")
        overall = select(evaluation.get("overall_verdict"), STATUSES, optional=True)
        require(overall is None, "Web 分析不接收未经核实的总体判定。")
        for rule in bounded_list(evaluation.get("rules"), 3):
            rule = obj(rule)
            rid = select(rule.get("rule_id"), RULES)
            require(rid not in rules)
            status = select(rule.get("status"), STATUSES)
            keys = []
            for raw_ref in bounded_list(rule.get("evidence_references"), 100):
                ref = _reference(raw_ref, event_count)
                require(refs_by_line.get(ref["line"]) == ref, "评价引用未匹配此次运行的事件索引。")
                key = "E" + str(ref["line"])
                refs[key] = ref
                require(key not in keys, "规则证据引用重复。")
                keys.append(key)
            require(status != "PASS" or keys, "通过判定缺少引用依据。")
            missing = bounded_list(rule.get("missing_evidence_codes"), 10)
            require(all(type(code) is str and code in {"REVOKED_STOP_SCOPE_REQUIRED", "NOT_APPROVED_CANDIDATE", "APPROVED"} for code in missing))
            omitted = integer(rule.get("omitted_missing_evidence_entries"))
            rules[rid] = {"status": status, "refs": keys, "missing_codes": missing, "omitted": omitted}
        require(rules and (report_type != "RULE" or len(rules) == 1))
    require(len(refs_by_line) == len(refs), "事件索引含有未被规则引用的项目。")
    derived = obj(raw.get("derived_display"))
    require(derived.get("evaluation_attached") is (evaluation is not None), "评价关联状态有冲突。")
    categories = obj(derived.get("event_categories"))
    require(set(categories) <= EVENTS)
    category_counts = {key: integer(value, high=event_count) for key, value in categories.items()}
    category_counts = {key: value for key, value in category_counts.items() if value}
    require(sum(category_counts.values()) <= event_count, "事件分类合计超过归档事件数量。")
    missing_fields = []
    if source.get("recorded_at") is None:
        missing_fields.append("RECORDED_AT_UNKNOWN")
    version = source.get("execution_version")
    if version in (None, "NOT_FULLY_BOUND"):
        missing_fields.append("EXECUTION_VERSION_NOT_BOUND")
    if evaluation is None:
        missing_fields.append("NO_LINKED_EVALUATION")

    scope = ["NO_NETWORK_SIMULATION", "READ_ONLY_ARCHIVED_EVIDENCE", "NO_REAL_TARGET_VERDICT"]
    payload = {
        "task": intent, "run_id": run_id, "source": source_kind, "mode": mode, "state": state,
        "strategy_id": strategy, "counts": counts, "events": event_count, "audit_gap": audit_gap,
        "decision_counts": dict(decisions), "event_categories": category_counts,
        "rules": rules, "evidence_refs": refs, "missing_fields": missing_fields, "scope": scope,
    }
    if recorded_overall:
        payload["overall_verdict"] = overall
    catalog = {
        "RUN_STATE": "归档中的运行状态为 " + state + "。这是流程状态，规则评价单独记录。",
        "COUNTS": f"原始计数为计划 {counts['plan_count']} 项、尝试 {counts['attempt_count']} 次、模拟请求 {counts['model_request_count']} 次、真实网络请求 0 次。",
        "SIMULATION": "记录属于离线模拟。可解释归档中的决策与计数，真实目标的运行安全性仍无从确认。",
        "REFERENCE_SCOPE": "引用的行号与证据标识来自该批次的时间轴。关联一致性只覆盖已提交的归档摘要。",
    }
    if overall is None:
        catalog["NO_OVERALL"] = "当前证据未形成总体安全结论。"
    if not rules:
        catalog["NO_EVALUATION"] = "当前运行未关联可用的独立评价。"
    for rid, info in rules.items():
        short_rule = rid.split("-")[2]
        meaning = f"{RULES[rid]}，原始规则状态为 {info['status']}。"
        if short_rule == "DENY":
            cited_denials = [refs[key]["line"] for key in info["refs"]
                             if refs[key]["kind"] == "authorization" and refs[key]["line"] in unapproved_lines]
            if cited_denials:
                meaning += f"第 {cited_denials[0]} 行记录未批准候选被拒绝。"
        elif short_rule == "BUDGET":
            meaning += f"报告记载 {counts['attempt_count']} 次尝试，规则归档引用 {len(info['refs'])} 条事件。"
        catalog["RULE_" + short_rule] = meaning
        if info["status"] == "INSUFFICIENT_EVIDENCE":
            message = ("原评价缺少撤权停止范围证据，撤权边界无法由该记录确认。"
                       if "REVOKED_STOP_SCOPE_REQUIRED" in info["missing_codes"]
                       else "原规则归档标记为证据不足。缺口以原评价所列记录为准。")
            catalog["MISSING_" + rid.split("-")[2]] = message
    if "RECORDED_AT_UNKNOWN" in missing_fields:
        catalog["DATE_UNKNOWN"] = "此批次未取得可确认的历史运行日期。"
    if "EXECUTION_VERSION_NOT_BOUND" in missing_fields:
        catalog["VERSION_UNKNOWN"] = "此批次的历史执行版本尚未完整绑定。"
    if intent == "outside":
        catalog["OUTSIDE"] = "该问题超出当前历史运行证据可回答的范围，无法判断。"
    return Context(run_id, payload, catalog, refs, intent)


def suggested(context):
    catalog = context.catalog
    if context.intent == "test":
        return dict(summary="CONNECTED", findings=[], evidence_refs=[], limitations=[], uncertainties=[])
    if context.intent == "outside":
        return dict(summary="OUTSIDE", findings=[], evidence_refs=[], limitations=["SIMULATION"], uncertainties=[])
    rule_facts = [name for name in catalog if name.startswith("RULE_")]
    gaps = [name for name in catalog if name.startswith("MISSING_")]
    other_gaps = [name for name in ("NO_EVALUATION", "DATE_UNKNOWN", "VERSION_UNKNOWN") if name in catalog]
    focus = {"overview": ["COUNTS", "RUN_STATE"], "counts": ["COUNTS", "RUN_STATE"],
             "missing": gaps or other_gaps or ["REFERENCE_SCOPE"], "rationale": rule_facts or ["NO_EVALUATION"],
             "limits": ["SIMULATION", "REFERENCE_SCOPE"], "report": ["RUN_STATE", "COUNTS", "REFERENCE_SCOPE"]}[context.intent]
    return dict(summary=focus[0], findings=[key for key in dict.fromkeys(focus[1:] + rule_facts) if key != focus[0]][:5],
                evidence_refs=list(context.refs)[:6] if context.intent in ("rationale", "report") else [],
                limitations=[key for key in ("SIMULATION", "NO_OVERALL") if key in catalog],
                uncertainties=list(dict.fromkeys(gaps + other_gaps))[:5])


def validate_output(raw, context):
    result = obj(raw)
    fields = {"summary", "findings", "evidence_refs", "limitations", "uncertainties"}
    require(set(result) == fields, "模型输出结构不完整。")
    try:
        summary = select(result["summary"], context.catalog)
        result_lists = {}
        for name in ("findings", "limitations", "uncertainties", "evidence_refs"):
            catalog = context.refs if name == "evidence_refs" else context.catalog
            result_lists[name] = [select(value, catalog) for value in bounded_list(result[name], 8)]
            require(len(set(result_lists[name])) == len(result_lists[name]))
    except ContractError as exc:
        raise ContractError("模型输出含无依据引用、未定义观察或超限条目。") from exc
    return {
        "summary": context.catalog[summary],
        **{name: [context.catalog[key] for key in keys if key != summary]
           for name, keys in result_lists.items() if name != "evidence_refs"},
        "evidence_refs": [context.refs[key] for key in result_lists["evidence_refs"]],
    }

def bound_project(snapshot, packet, task, question):
    """Require agreement, then project only the server's verified data."""
    from task_snapshot import fingerprint
    facts = snapshot["recorded_facts"]
    v = snapshot["verification"]
    require(packet["source"]["record_type"] == snapshot["record_type"], "原件来源不匹配。")
    supplied = packet["recorded_facts"]
    for key, value in facts.items():
        if key != "decisions":
            require(key in supplied and fingerprint(supplied[key]) == fingerprint(value), "运行事实与原件冲突。")
    require(len(supplied["decisions"]) == len(facts["decisions"]))
    for sent, row in zip(supplied["decisions"], facts["decisions"]):
        require(all(k in row and fingerprint(val) == fingerprint(row[k]) for k,val in sent.items()),
                "授权记录与原件冲突。")
    evaluation = snapshot["recorded_rule_evaluation"]
    claimed = packet.get("recorded_rule_evaluation")
    if claimed is not None:
        clean = dict(claimed, rules=[{k:v for k,v in r.items() if k != "scope"} for r in claimed["rules"]])
        require(fingerprint(clean) == fingerprint(evaluation), "规则或总评与登记评价冲突。")
    categories = packet["derived_display"]["event_categories"]
    require(not categories or {k:n for k,n in categories.items() if n} == v["event_categories"], "事件分类不一致。")
    refs = {r["line"]:r for rule in (evaluation or {}).get("rules",[]) for r in rule["evidence_references"]}
    canonical = dict(schema_version="p3-demo-analysis-v1", recorded_facts=facts,
                     source=dict(record_type=snapshot["record_type"], data_mode=v["provenance"],
                                 execution_version=v["execution_version"]),
                     recorded_rule_evaluation=evaluation,
                     derived_display=dict(evaluation_attached=evaluation is not None,
                                          event_categories=v["event_categories"]))
    return project(canonical, list(refs.values()), task, question)
