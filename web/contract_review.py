"""Read-only, explicitly typed Web adapters for stage-2 simulation and stage-3 local HTTP evidence.

The browser supplies bytes, not verdicts, object IDs, filenames or server paths.
This module does not call the runner, transport, registry, or model clients.
"""
import base64
import binascii
from collections import Counter
from pathlib import Path
import re
import tempfile

from security_core.evidence_verification import (
    ARTIFACT_NAMES, MAX_ARTIFACT_BYTES, verify_run_evidence_with_report,
)
from security_core.http.contract_driven import INPUT_BINDING_NAME, verify_input_binding
from security_core.http.openapi_contract import decode_document, sha256
from security_core.http.reviewed_contract import MAX_BYTES
from security_core.http.contract import strict_json
from security_core.http.live_lab_evidence import (
    FORMAT as LIVE_FORMAT, MODE as LIVE_MODE, _NAMES as CORE_LIVE_NAMES,
    _LIMIT as LIVE_EVIDENCE_LIMIT, verify_live_run,
)
from security_core.models import InvalidInput


STAGE2_KIND = "contract-offline-stage2"
TRIPLE = {"report": "report.json", "manifest": "manifest.json", "events": "events.jsonl"}
SOURCE_KEYS = ("openapi", "oracle", "fixture", "approval")
LIMITS = {**dict.fromkeys(TRIPLE, MAX_ARTIFACT_BYTES),
          **dict.fromkeys((*SOURCE_KEYS, "input_binding"), MAX_BYTES)}
STAGE3_KIND = "contract-live-lab-stage3"
LIVE_FORMAT_EXPECTED = "p3-product-local-live-evidence-v2"
LIVE_FILES = {role: role + (".jsonl" if role == "events" else ".json") for role in
              ("openapi", "oracle", "scope", "service_declaration", "approval", "events",
               "client_observations", "server_witness", "host_diagnostics", "report", "manifest")}
LIVE_LIMITS = {role: (MAX_BYTES if role in ("openapi", "oracle", "scope", "service_declaration",
                                           "approval", "manifest") else LIVE_EVIDENCE_LIMIT)
               for role in LIVE_FILES}
MAX_REQUEST = 5 * 1024 * 1024


class ContractReviewError(ValueError):
    pass


def require(condition, code):
    if not condition:
        raise ContractReviewError(code)


def _decode_uploads(raw):
    require(type(raw) is dict and set(raw) == {"review_kind", "files"}, "INVALID_REVIEW_REQUEST")
    kind = raw["review_kind"]
    require(type(kind) is str and kind in REVIEWERS, "UNSUPPORTED_REVIEW_KIND")
    limits, _ = REVIEWERS[kind]
    files = raw["files"]
    require(type(files) is dict and set(files) == set(limits),
            "EIGHT_FILES_REQUIRED" if kind == STAGE2_KIND else "ELEVEN_LIVE_FILES_REQUIRED")
    blobs = {}
    for role, limit in limits.items():
        encoded = files[role]
        require(type(encoded) is str and 0 < len(encoded) <= 4*((limit+2)//3), "FILE_SIZE_OR_ENCODING_INVALID")
        try:
            data = base64.b64decode(encoded, validate=True)
        except (ValueError, TypeError, binascii.Error) as exc:
            raise ContractReviewError("FILE_SIZE_OR_ENCODING_INVALID") from exc
        require(0 < len(data) <= limit, "FILE_SIZE_OR_ENCODING_INVALID")
        blobs[role] = data
    return kind, blobs


def _check_projection(row, case, cases, response):
    """Check retained, allow-listed response observations against bound oracle bytes.

    Full response bodies are intentionally not retained. This never re-executes
    the fixture or independently authenticates its response. Contradictory
    recorded fields, status or oracle intent must not be shown as verified.
    """
    assertion = row["assertion"]
    status = row["http_status"]
    if assertion == "AUTHORIZED_CONTENT":
        require(case["expected"] == "ALLOW" and status == case["expected_status"],
                "ORACLE_ASSERTION_STATUS_MISMATCH")
    elif assertion == "REFUSAL_WITH_CONTROL":
        require(case["expected"] == "DENY" and status == case["expected_status"]
                and row["control_id"] == case["control_id"], "ORACLE_ASSERTION_STATUS_MISMATCH")
    elif assertion == "CONFIRMED_DISCLOSURE":
        require(case["expected"] == "DENY" and status == 200 and case["control_id"] in cases,
                "ORACLE_ASSERTION_STATUS_MISMATCH")
    elif assertion == "CONFIRMED_OVERDENIAL":
        require(case["expected"] == "ALLOW" and status in (401, 403),
                "ORACLE_ASSERTION_STATUS_MISMATCH")
    if response is None:
        require(row["http_status"] is None and row["simulated_conclusion"] == "INCONCLUSIVE",
                "RESPONSE_EVENT_MISSING")
        return
    require(response["status"] == status, "RESPONSE_EVENT_STATUS_MISMATCH")
    if response["assertions_complete"] is True:
        # Disclosure uses the corresponding reviewed positive control's projection.
        source = cases[case["control_id"]] if assertion == "CONFIRMED_DISCLOSURE" else case
        expected = {k: source["expected_fields"][k] for k in source["evidence_fields"]}
        require(response["response_fields"] == expected, "ORACLE_RESPONSE_PROJECTION_MISMATCH")


def _stage2(blobs):
    triple = {name: blobs[role] for role, name in TRIPLE.items()}
    require(set(triple) == set(ARTIFACT_NAMES), "ARTIFACT_ROLE_MISMATCH")
    # contract-check uses a directory, so make an ephemeral fixed-name copy.
    # The original user's paths and registered task database are never accessed.
    with tempfile.TemporaryDirectory(prefix="sta-contract-review-") as tmp:
        directory = Path(tmp)
        for name, data in {**triple, INPUT_BINDING_NAME: blobs["input_binding"]}.items():
            (directory/name).write_bytes(data)
        bound = verify_input_binding(directory, *(blobs[role] for role in SOURCE_KEYS))
    # Reconstruct observations from the SAME locked bytes, not the report's labels
    # supplied in the browser. Source-binding and event verification must agree.
    checked, report = verify_run_evidence_with_report(artifacts=triple)
    require(bound.get("input_binding") == "CONSISTENT" and report is not None
            and checked["integrity"] == bound["integrity"] == "VERIFIED"
            and checked["consistency"] == bound["consistency"] == "CONSISTENT"
            and checked["run_id"] == bound["run_id"]
            and checked["verification_id"] == bound["verification_id"]
            and checked["artifact_digests"] == bound["binding"]["artifact_digests"]
            and checked["execution_kind"] == "OFFLINE_SIMULATION"
            and checked["evidence_format"] == "v2-reviewed"
            and checked["provenance"] == "NO_NETWORK_SIMULATION"
            and checked["counts"]["request_count"] == 0,
            "CONTRACT_BINDING_OR_EVIDENCE_MISMATCH")
    require(bound["binding"]["input_sha256"] == {key: sha256(blobs[key]) for key in SOURCE_KEYS},
            "SOURCE_FINGERPRINT_MISMATCH")
    # These four documents have been recompiled and validated against actual bytes
    # by verify_input_binding; they are only projected for interpretation here.
    oracle = decode_document(blobs["oracle"])
    approval = decode_document(blobs["approval"])
    cases = {row["check_id"]: row for row in oracle["cases"]}
    approved = set(bound["binding"]["approved_case_ids"])
    v2 = checked["v2_verification"]
    require(v2["axes"]["scope_binding_consistency"] == "CONSISTENT",
            "SCOPE_BINDING_NOT_VERIFIED")
    facts = v2.get("verified_facts") or {}
    totals = facts.get("final_conclusions")
    outcomes_verified = (type(totals) is dict
                         and set(totals) == {"PASS", "FAIL", "INCONCLUSIVE"}
                         and "final_conclusion_issues" not in facts)
    events = (strict_json(line) for line in triple["events.jsonl"].decode("utf-8").splitlines())
    responses = {e["action_id"]:e for e in events if e["kind"] == "reviewed_response_evidence"}
    handled = set(facts.get("handled_candidates") or [])
    results, other = {}, []
    counted = Counter()
    for row in checked["checks"]:
        cid = row["check_id"]
        observed = dict(authorization=row["authorization"], authorization_reason=row["reason"],
                        decision_sequence=row["decision_sequence"], processed=row["processed"],
                        simulated_http_status=row["http_status"], evidence_ids=row["evidence_ids"],
                        assertion=None, simulated_conclusion="NOT_CHECKABLE",
                        execution="NOT_EXECUTED", real_conclusion="INCONCLUSIVE")
        if cid is None:
            # Unknown/rejected proposals can have event references but never a
            # business conclusion attributed to an unapproved oracle cell.
            require(row["authorization"] != "ALLOW" and not row["processed"],
                    "UNAPPROVED_PROPOSAL_PROCESSED")
            other.append(observed)
            continue
        require(cid in approved and cid in cases and cid not in results, "UNAPPROVED_OR_DUPLICATE_OBSERVATION")
        if cid in handled and outcomes_verified:
            require(row["processed"] and row["simulated_conclusion"] in totals,
                    "INCONSISTENT_PROCESSED_OUTCOME")
            _check_projection(row, cases[cid], cases, responses.get(row["action_id"]))
            observed.update(assertion=row["assertion"], simulated_conclusion=row["simulated_conclusion"])
            counted[row["simulated_conclusion"]] += 1
        elif outcomes_verified:
            observed["simulated_conclusion"] = "NOT_PERFORMED"
        results[cid] = observed
    if outcomes_verified:
        require({label: counted[label] for label in totals} == totals, "OUTCOME_COUNT_MISMATCH")
    else:
        totals = None

    rows = []
    for cid, cell in cases.items():
        selected = cid in approved
        result = results.get(cid)
        rows.append(dict(check_id=cid, operation_id=cell["operation_id"],
                         identity_ref=cell["identity_ref"], expected_access=cell["expected"],
                         expected_status=cell["expected_status"], control_id=cell["control_id"],
                         scope_status="IN_SYNTHETIC_SCOPE" if selected else "NOT_APPROVED",
                         observation=result,
                         simulated_conclusion=(result["simulated_conclusion"] if result else
                                               "NOT_PERFORMED" if selected else "NOT_APPROVED")))
    artifact_rows = [dict(role=role, bytes=len(blobs[role]), sha256=sha256(blobs[role]))
                     for role in LIMITS]
    scope = report["reviewed_scope"]
    return dict(review_kind=STAGE2_KIND, run_id=checked["run_id"],
                verification_id=checked["verification_id"], input_binding="CONSISTENT",
                integrity=checked["integrity"], consistency=checked["consistency"],
                execution_kind=checked["execution_kind"], provenance=checked["provenance"],
                run_state=checked["run_state"], stop_reason=checked["stop_reason"],
                contract=dict(id=report["contract_id"], version=report["contract_version"],
                              digest=bound["binding"]["contract_digest"],
                              fixture_id=bound["binding"]["fixture_id"],
                              fixture_version=bound["binding"]["fixture_version"],
                              snapshot_id=bound["binding"]["snapshot_id"],
                              scope_digest=bound["binding"]["scope_digest"]),
                scope=dict(approval_reference=approval["reference"], approval_version=approval["version"],
                           candidate_count=len(cases), approved_count=len(approved),
                           unapproved_count=len(cases)-len(approved),
                           unperformed_approved_cases=checked["unperformed_approved_candidates"],
                           budget_version=scope["budget_version"], max_checks=scope["max_checks"],
                           logical_timeout_seconds=scope["logical_timeout_seconds"],
                           concurrency=scope["concurrency"],
                           scope_binding=v2["axes"]["scope_binding_consistency"],
                           declared_valid_from=approval["valid_from"], declared_valid_until=approval["valid_until"]),
                counts=checked["counts"], reviewed_counts=checked["reviewed_counts"],
                event_count=checked["event_count"], axes=v2["axes"], artifacts=artifact_rows,
                outcome_verification="EVENT_CHAIN_AND_RETAINED_ORACLE_PROJECTION" if outcomes_verified else "NOT_CHECKABLE",
                simulated_result_counts=totals, cases=rows, other_proposals=other,
                actual_network_requests="NOT_MEASURED", overall_verdict=None,
                human_signoff="pending", approval_verified=False, source_authenticated=False,
                approval_at_execution_verified=False,
                limitations=[
                    "仅核验同一合成离线运行的原件一致性、输入摘要、事件与留存字段；未重新执行测试。",
                    "模拟结论只表示事件及保留的 oracle 字段相符，不是实际 HTTP 响应、真实漏洞或安全认证。",
                    "响应正文未完整保留，不能证明未留存字段、实际授权发生时点、原件来源或签名真实性。",
                    "请求计数 0 源于内存模拟；真实网络请求、网络耗时与操作系统发送证明未测量。",
                    "合成审批范围与预算的内部绑定不等同于正式授权，人工最终签署仍待完成。",
                    *[str(v) for v in checked["limitations"]],
                ])


def _stage3(blobs):
    """Verify the frozen real-HTTP lab format; never start the service or connect.

    The product verifier recomputes the whole report from exact bytes, the
    source-bound local scope, controller events, client and handler receipts.
    Project only those verified facts, preserving unresolved witness states.
    """
    require(set(LIVE_FILES.values()) == {*CORE_LIVE_NAMES, "manifest.json"},
            "LIVE_FILE_ROLE_MISMATCH")
    # The obsolete development v1 used witness length as application count.
    # Never reinterpret old material under the current observer semantics.
    manifest = decode_document(blobs["manifest"])
    require(LIVE_FORMAT == LIVE_FORMAT_EXPECTED and type(manifest) is dict
            and manifest.get("format") == LIVE_FORMAT_EXPECTED, "UNSUPPORTED_LIVE_EVIDENCE_FORMAT")
    with tempfile.TemporaryDirectory(prefix="sta-live-review-") as tmp:
        directory = Path(tmp)
        for role, name in LIVE_FILES.items():
            (directory/name).write_bytes(blobs[role])
        verified = verify_live_run(directory)
    report = verified.get("report")
    require(verified.get("integrity") == "VERIFIED" and verified.get("consistency") == "CONSISTENT"
            and verified.get("mode") == LIVE_MODE and type(report) is dict
            and report.get("format") == LIVE_FORMAT_EXPECTED and report.get("mode") == LIVE_MODE
            and type(report.get("run_id")) is str and re.fullmatch(r"local_http_[a-f0-9]{32}", report["run_id"])
            and report.get("overall_verdict") is None and report.get("human_signoff") == "pending"
            and verified.get("approval_verified") is False and report.get("approval_verified") is False
            and verified.get("source_authenticated") is False and report.get("source_authenticated") is False,
            "LIVE_EVIDENCE_VERIFICATION_MISMATCH")
    hashes = {LIVE_FILES[role]: sha256(blobs[role]) for role in LIVE_FILES if role != "manifest"}
    require(hashes == manifest["files_sha256"] and verified["run_digest"] == manifest["run_digest"]
            and report["input_sha256"] == {role: sha256(blobs[role]) for role in
                                          ("openapi", "oracle", "scope", "service_declaration", "approval")},
            "LIVE_UPLOAD_FINGERPRINT_MISMATCH")
    # The same uploaded bytes were verified in a private directory above.
    oracle = decode_document(blobs["oracle"])
    scope = decode_document(blobs["scope"])
    approval = decode_document(blobs["approval"])
    client = strict_json(blobs["client_observations"])
    witness = strict_json(blobs["server_witness"])
    diagnostics = strict_json(blobs["host_diagnostics"])
    # v2 records handler entry counts independently of retained witness length.
    counts = report["observations"]
    require(counts["server_witness_rows"] == diagnostics["witness_rows"] == len(witness)
            and counts["server_application_dispatches"] == diagnostics["application_dispatches"]
            and counts["server_handler_requests"] == diagnostics["handler_requests"],
            "LIVE_HANDLER_COUNT_PROJECTION_MISMATCH")
    events = [strict_json(line) for line in blobs["events"].decode("utf-8").splitlines()]
    approved = set(report["approved_case_ids"])
    client_rows = {row["check_id"]:row for row in client}
    receipts = {row["action_id"]:row for row in witness}
    results = {row["check_id"]:row for row in report["results"]}
    scoped = {row["check_id"]:row for row in scope["cases"]}
    require(set(results) == approved and set(client_rows) <= approved,
            "LIVE_RESULT_SCOPE_MISMATCH")
    rows = []
    for cell in oracle["cases"]:
        cid = cell["check_id"]
        obs, conclusion = client_rows.get(cid), results.get(cid)
        observed = None
        if obs is not None:
            aid = obs["action_id"]
            receipt = receipts.get(aid)
            match = "MISSING"
            if receipt is not None:
                same = all(receipt[k] == obs[k] for k in ("operation_id", "target", "identity_ref", "action_id"))
                same = same and receipt["session_id"] == report["session_id"]
                conflict = ((obs["observed_status"] is not None and receipt["status"] != obs["observed_status"])
                            or (obs["response_sha256"] is not None and receipt["response_sha256"] != obs["response_sha256"]))
                if not same or conflict:
                    match = "MISMATCH"
                elif obs["observed_status"] is not None and obs["response_sha256"] is not None and obs["correlation_valid"]:
                    match = "MATCHED"
                else:
                    match = "PARTIAL"
            observed = dict(action_id=aid, connect_attempted=obs["connect_attempted"], connected=obs["connected"],
                            request_bytes_prepared=obs["request_bytes_prepared"],
                            request_bytes_sent=obs["request_bytes_sent"],
                            successful_send_calls=obs["successful_send_calls"],
                            request_fully_sent=obs["request_fully_sent"], response_bytes_received=obs["response_bytes_received"],
                            headers_received=obs["headers_received"], response_eof=obs["response_eof"],
                            response_valid=obs["response_valid"], correlation_valid=obs["correlation_valid"],
                            observed_status=obs["observed_status"], response_sha256=obs["response_sha256"],
                            fields_sha256=obs["fields_sha256"], socket_closed=obs["socket_closed"],
                            transport_error=obs["transport_error"], witness_state=match,
                            witness_sequence=receipt["sequence"] if receipt else None,
                            witness_status=receipt["status"] if receipt else None,
                            witness_response_sha256=receipt["response_sha256"] if receipt else None,
                            ledger_events=[dict(sequence=e["sequence"],kind=e["kind"]) for e in events
                                           if e.get("action_id") == aid])
        # Only the product verifier's recomputed allow-listed projection is
        # returned, never raw body or credentials or a browser-supplied verdict.
        rows.append(dict(check_id=cid, operation_id=cell["operation_id"],
                         identity_ref=cell["identity_ref"], target=scoped[cid]["target"],
                         expected_access=cell["expected"], expected_status=cell["expected_status"],
                         control_id=cell["control_id"],
                         expected_projection={k:cell["expected_fields"][k] for k in cell["evidence_fields"]},
                         scope_status="SELECTED_LOCAL_SCOPE" if cid in approved else "NOT_APPROVED",
                         observation=observed,
                         execution=conclusion["execution"] if conclusion else "NOT_ATTEMPTED",
                         conclusion=conclusion["conclusion"] if conclusion else "NOT_APPROVED",
                         assertion=conclusion["assertion"] if conclusion else None,
                         response_projection=conclusion["response_fields"] if conclusion else None))
    require(set(scoped) == {r["check_id"] for r in rows}, "LIVE_DECLARED_CASE_SCOPE_MISMATCH")
    # Explicitly refuse decisive outcomes when the core says association is
    # uncertain; a genuinely sealed transport failure remains INCONCLUSIVE.
    require(report["handler_association_consistent"] or
            all(r["conclusion"] not in ("PASS","FAIL") for r in rows), "LIVE_HANDLER_OUTCOME_CONFLICT")
    require(dict(Counter(r["conclusion"] for r in rows if r["conclusion"] in ("PASS","FAIL","INCONCLUSIVE")))
            == {k:v for k,v in report["result_counts"].items() if v}, "LIVE_RESULT_COUNT_MISMATCH")
    return dict(review_kind=STAGE3_KIND, mode=LIVE_MODE, format=LIVE_FORMAT,
                integrity=verified["integrity"], consistency=verified["consistency"],
                run_id=report["run_id"], run_digest=verified["run_digest"],
                terminal_state=report["terminal_state"], stop_reason=report["stop_reason"],
                session_id=report["session_id"], authority=report["authority"],
                contract=dict(id=oracle["contract_id"], version=oracle["contract_version"]),
                scope=dict(operator_ref=approval["operator_ref"], review_ref=approval["review_ref"],
                           selected_sha256=sha256(blobs["approval"]), scope_sha256=sha256(blobs["scope"]),
                           candidate_count=len(rows), approved_count=len(approved), unapproved_count=len(rows)-len(approved),
                           max_requests=report["max_requests"], timeout_seconds=approval["budget"]["timeout_seconds"],
                           concurrency=approval["budget"]["concurrency"],
                           declared_valid_from=approval["valid_from"], declared_valid_until=approval["valid_until"]),
                observations=report["observations"], handler_association_consistent=report["handler_association_consistent"],
                # Application entries are recorded by the host counter, not
                # inferred from retained receipts. A host entry is not proof of
                # successful processing, an external observer or source authenticity.
                processing=dict(recorded_application_dispatches=counts["server_application_dispatches"],
                                witness_records=counts["server_witness_rows"],
                                matched_witness_records=sum(r["observation"] is not None and
                                    r["observation"]["witness_state"] == "MATCHED" for r in rows),
                                witnessed_processing_count=(len(witness) if report["handler_association_consistent"]
                                                            else "UNKNOWN"),
                                independent_actual_processing_count="NOT_MEASURED"),
                diagnostics=dict(closed=diagnostics["closed"], handler_requests=diagnostics["handler_requests"],
                                 application_dispatches=diagnostics["application_dispatches"],
                                 witness_rows=diagnostics["witness_rows"],
                                 guard_rejections=diagnostics["guard_rejections"],
                                 rejected_after_budget=diagnostics["rejected_after_budget"]),
                local_elapsed_ms=report["local_elapsed_ms"], event_count=len(events),
                terminal_event=events[-1]["kind"], result_counts=report["result_counts"], cases=rows,
                artifacts=[dict(role=role, name=LIVE_FILES[role], bytes=len(blobs[role]),sha256=sha256(blobs[role]))
                           for role in LIVE_FILES],
                overall_verdict=None, human_signoff="pending", approval_verified=False, source_authenticated=False,
                limitations=[
                    "仅本机自有教学回环靶场原件复核；Web 不启动测试、不向所示地址发送请求。",
                    "实际观测来自客户端 socket 返回值和同一 action 的服务端 handler 见证，而非真实公网测试或独立 OS 数据包证明。",
                    "主机记录的实际应用进入次数独立于保留见证数，不证明成功处理或响应送达。缺失/不匹配见证时，可关联处理数未知且结论保留 INCONCLUSIVE；零见证不等于零进入。",
                    "只展示核心重新导出的已审核字段投影，实际原始响应正文、凭据不会显示。未批准候选不计入结果总数。",
                    "本机审批/哈希不证明独立授权、历史执行与来源真实性；所有记录可整体重写，不能推导总体安全通过。",
                    *[str(v) for v in report["limitations"]],
                ])


# Explicit selection is mandatory; neither verifier is a fallback for the other
# or for V1 history. Request roles and limits are bound to the selected type.
REVIEWERS = {STAGE2_KIND: (LIMITS, _stage2), STAGE3_KIND: (LIVE_LIMITS, _stage3)}


def review_contract(raw):
    kind, blobs = _decode_uploads(raw)
    try:
        return REVIEWERS[kind][1](blobs)
    except ContractReviewError:
        raise
    except InvalidInput as exc:
        # Only trusted symbolic error codes; never echo uploaded paths or bodies.
        code = str(exc)
        raise ContractReviewError(code if re.fullmatch(r"[A-Z0-9_]{1,100}", code)
                                  else "CONTRACT_INPUT_INVALID") from None
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError,
            RecursionError, OverflowError):
        raise ContractReviewError("CONTRACT_EVIDENCE_UNVERIFIABLE") from None
