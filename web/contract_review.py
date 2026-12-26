"""Read-only, explicitly typed Web adapter for stage-2 contract evidence.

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
from security_core.models import InvalidInput


STAGE2_KIND = "contract-offline-stage2"
TRIPLE = {"report": "report.json", "manifest": "manifest.json", "events": "events.jsonl"}
SOURCE_KEYS = ("openapi", "oracle", "fixture", "approval")
LIMITS = {**dict.fromkeys(TRIPLE, MAX_ARTIFACT_BYTES),
          **dict.fromkeys((*SOURCE_KEYS, "input_binding"), MAX_BYTES)}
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
    require(type(files) is dict and set(files) == set(limits), "EIGHT_FILES_REQUIRED")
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


# An actual HTTP protocol needs a separately reviewed validator and explicit kind.
# No automatic fallback to V1, a simulation type, or a report-supplied schema.
REVIEWERS = {STAGE2_KIND: (LIMITS, _stage2)}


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
