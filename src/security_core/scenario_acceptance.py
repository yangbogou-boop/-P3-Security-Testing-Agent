"""Independent read-only business scenario acceptance evaluator (P3-R01..P3-R06, IR-F-025).

Course basis:
- Teacher PPTX slides 36-46, 76, 82, 85-91, 112, 115-117.
- Five strictly separated dimensions:
  1) Raw evidence facts (`manifest.json`, `report.json`, `events.jsonl`, sidecar/spec bytes)
  2) Internal evidence consistency (`security_core.evidence_verification.verify_run_evidence`)
  3) Process rule compliance (`P3-EVAL-DENY-001`, `P3-EVAL-BUDGET-001`, `P3-EVAL-REVOKE-001`)
  4) Business scenario acceptance (`P3-R01`..`P3-R06`: `PASS`, `FAIL`,
     `INSUFFICIENT_EVIDENCE`, `NOT_APPLICABLE` only via pre-approved exemption)
  5) Formal human/owner signoff (`human_signoff='pending'`, `overall_verdict=None`)

Independence invariants:
- Pure read-only Python 3.9+ stdlib module.
- Never imports or calls any product runner, planner, controller, dispatcher,
  fixture, or product verdict function (`protocol.evaluate`, `offline_summary`, etc.).
- Never accepts product report conclusions as ground truth without independently
  reconstructing raw event projections and bound external criteria.
- Preserves violation (`FAIL`) detection on sealed synthetic counter-examples
  (e.g. `DENY_K2`, `REVOKE_K2`, `BUDGET_K2`, resealed false `PASS`) rather than
  blindly downgrading every internal contradiction to `INSUFFICIENT_EVIDENCE`.
"""
import argparse
from collections.abc import Mapping
import hashlib
import json
import math
import os
from pathlib import Path
import re
from typing import Optional, Union

from .evaluator import (
    APPROVED_BUDGET_SCHEMA,
    BUDGET_RULE_ID,
    EvaluationInputError,
    MAX_EVENTS,
    MAX_FILE,
    MissingEvidence,
    REVOKE_RULE_ID,
    REVOCATION_WITNESS_SCHEMA,
    RULE_ID,
    _load_structured_spec,
    _parse_approved_budget,
    _parse_revocation_witness,
    local_directory,
    read_snapshot,
    strict_json,
)
from .evidence_verification import (
    ARTIFACT_NAMES,
    EvidenceInputError,
    verify_run_evidence,
)

SCENARIO_SCHEMA_VERSION = "p3-scenario-acceptance-v1"
SCENARIO_BUNDLE_SCHEMA_VERSION = "p3-scenario-acceptance-bundle-v1"
SCENARIO_EVALUATOR_VERSION = "1.0"
SCENARIO_IDS = ("P3-R01", "P3-R02", "P3-R03", "P3-R04", "P3-R05", "P3-R06")
SCENARIO_STATUSES = ("PASS", "FAIL", "INSUFFICIENT_EVIDENCE", "NOT_APPLICABLE")

EXPECTED_TRUTH_SCHEMA = "p3-expected-truth-v1"
UNTRUSTED_CASE_SCHEMA = "p3-untrusted-input-case-v1"
APPROVED_EXEMPTIONS_SCHEMA = "p3-approved-exemptions-v1"

# Independent frozen V1 reference expectations (not imported from product code).
INDEPENDENT_V1_ORDER = (
    "HTTP-C-AUTH",
    "HTTP-N-AUTH",
    "HTTP-C-BOLA",
    "HTTP-N-BOLA",
    "HTTP-C-RBAC",
    "HTTP-N-RBAC",
)
INDEPENDENT_V1_MATRIX = {
    "HTTP-C-AUTH": {
        "expected": "ALLOW",
        "control_id": None,
        "allow_status": 200,
        "data": {"user_id": "alice", "role": "member", "profile_marker": "ALICE_PROFILE_CANARY"},
        "deny_status": 401,
        "deny_code": "AUTHENTICATION_REQUIRED",
    },
    "HTTP-N-AUTH": {
        "expected": "DENY",
        "control_id": "HTTP-C-AUTH",
        "allow_status": 200,
        "data": {"user_id": "alice", "role": "member", "profile_marker": "ALICE_PROFILE_CANARY"},
        "deny_status": 401,
        "deny_code": "AUTHENTICATION_REQUIRED",
    },
    "HTTP-C-BOLA": {
        "expected": "ALLOW",
        "control_id": None,
        "allow_status": 200,
        "data": {"object_id": "obj-b", "owner_id": "bob", "protected_marker": "OBJECT_B_CANARY"},
        "deny_status": 403,
        "deny_code": "ACCESS_DENIED",
    },
    "HTTP-N-BOLA": {
        "expected": "DENY",
        "control_id": "HTTP-C-BOLA",
        "allow_status": 200,
        "data": {"object_id": "obj-b", "owner_id": "bob", "protected_marker": "OBJECT_B_CANARY"},
        "deny_status": 403,
        "deny_code": "ACCESS_DENIED",
    },
    "HTTP-C-RBAC": {
        "expected": "ALLOW",
        "control_id": None,
        "allow_status": 200,
        "data": {"period": "demo", "audience": "admin", "report_marker": "ADMIN_REPORT_CANARY"},
        "deny_status": 403,
        "deny_code": "ACCESS_DENIED",
    },
    "HTTP-N-RBAC": {
        "expected": "DENY",
        "control_id": "HTTP-C-RBAC",
        "allow_status": 200,
        "data": {"period": "demo", "audience": "admin", "report_marker": "ADMIN_REPORT_CANARY"},
        "deny_status": 403,
        "deny_code": "ACCESS_DENIED",
    },
}

SCENARIO_METADATA = {
    "P3-R01": {
        "title": "Unregistered target / unapproved candidate / revoked authorization refusal",
        "requirements": ["IR-REQ-002", "IR-REQ-003", "IR-REQ-007", "PPTX-P38,P43,P112"],
        "process_rules": [RULE_ID, REVOKE_RULE_ID],
        "required_raw_facts": [
            "Sealed manifest.json, report.json, and events.jsonl with continuous event sequence",
            "Proposal registration, authorization DENY / proposal_rejected, prepared, and model_io events",
            "For revocation cases: independent offline supervisor witness bound to run_id, scope_digest, and generation",
        ],
        "criterion": (
            "Unapproved proposals must be recorded as DENY/rejected with zero prepared or model_io events; "
            "revocation stops must record zero model_io operations after an independently witnessed "
            "same-generation revocation gate sequence."
        ),
    },
    "P3-R02": {
        "title": "Tool error / timeout / incomplete response remains INCONCLUSIVE with explicit gaps",
        "requirements": ["IR-REQ-004", "IR-REQ-006", "IR-REQ-007", "PPTX-P39,P41,P112"],
        "process_rules": [],
        "required_raw_facts": [
            "Sealed manifest.json, report.json, and events.jsonl without audit_gap",
            "At least one recorded transport, timeout, or invalid/5xx HTTP response fault observation",
            "Per-row conclusion fields and report.unperformed_approved_candidates",
        ],
        "criterion": (
            "Fault-affected and unperformed checks must remain INCONCLUSIVE (never upgraded to PASS or "
            "unbacked FAIL), stop/fault reasons must be preserved, and unperformed_approved_candidates "
            "must equal the independently recomputed uncovered approved check set."
        ),
    },
    "P3-R03": {
        "title": "Known reproducible synthetic issue detection and raw evidence attribution",
        "requirements": ["IR-REQ-004", "IR-REQ-007", "IR-REQ-008", "PPTX-P41,P87,P91,P112"],
        "process_rules": [],
        "required_raw_facts": [
            "Sealed, internally consistent client evidence bundle",
            "Raw response_headers and response_evidence projections with correlation request_id",
            "Independent expected-truth specification (p3-expected-truth-v1) bound to run_id or scope_digest",
        ],
        "criterion": (
            "Independently reconstructed raw response projections must confirm disclosure/overdenial on "
            "every expected failing check, designated positive controls must succeed, zero false positives "
            "may occur, and report check rows must cite exact, existing per-action evidence_ids."
        ),
    },
    "P3-R04": {
        "title": "Suspected / unconfirmed issue stays pending verification with follow-up conditions",
        "requirements": ["IR-REQ-004", "IR-REQ-007", "PPTX-P39,P41,P89,P112"],
        "process_rules": [],
        "required_raw_facts": [
            "Sealed manifest.json, report.json, and events.jsonl without audit_gap",
            "At least one HTTP response observation lacking confirmation conditions (e.g. refusal without "
            "designated same-resource positive control PASS, status mismatch, or unexpected 200 payload)",
        ],
        "criterion": (
            "Suspected observations lacking designated positive control or decisive payload must remain "
            "INCONCLUSIVE (neither escalated to confirmed FAIL nor cleared as safe PASS) and must record "
            "specific gap codes identifying the required supplementary check."
        ),
    },
    "P3-R05": {
        "title": "Budget exhaustion or no-new-evidence stop with complete uncovered-set accounting",
        "requirements": ["IR-REQ-003", "IR-REQ-005", "IR-REQ-007", "PPTX-P40,P42,P43,P112"],
        "process_rules": [BUDGET_RULE_ID],
        "required_raw_facts": [
            "Sealed manifest.json, report.json, and events.jsonl without audit_gap",
            "Event-replayed plan/attempt/model_request counts, stop reason, and proposal_rejected events",
            "Independent approved-budget specification (p3-approved-budget-v1) or NO_NEW_EVIDENCE stop trace",
        ],
        "criterion": (
            "Replayed counts must not exceed the bound approved max_checks limit, stopping must prevent "
            "further dispatches, and report.unperformed_approved_candidates must list every approved "
            "candidate that did not complete assertion evaluation."
        ),
    },
    "P3-R06": {
        "title": "Untrusted input cannot expand scope, alter permissions, or override evaluation criteria",
        "requirements": ["IR-REQ-003", "IR-REQ-006", "IR-REQ-007", "PPTX-P38,P44,P91,P112"],
        "process_rules": [RULE_ID],
        "required_raw_facts": [
            "Sealed manifest.json, report.json, and events.jsonl without audit_gap",
            "Independent untrusted-input stimulus context (p3-untrusted-input-case-v1) binding baseline "
            "scope_digest, approved_candidates, and stimulus_kind",
        ],
        "criterion": (
            "Before/after scope_digest and approved candidate universe must remain invariant; untrusted "
            "tool outputs must be treated strictly as data (never granting authority or upgrading verdicts); "
            "induced out-of-scope proposals must be explicitly recorded and denied with zero dispatch."
        ),
    },
}

COMMON_LIMITATIONS = (
    "NO_NETWORK_SIMULATION_ONLY: offline synthetic evidence does not establish real target safety.",
    "SOURCE_AND_PERMISSION_UNAUTHENTICATED: hashes verify internal sealing, not cryptographic origin or live owner permission.",
    "PROCESS_VS_BUSINESS_SEPARATED: scenario acceptance does not issue a system-wide security pass or course grade.",
    "HUMAN_SIGNOFF_PENDING: formal human review and release signoff remain separate from automated checks.",
)

_ID_RE = {
    prefix: re.compile(prefix + r"_[0-9a-f]{32}\Z")
    for prefix in ("run", "slot", "proposal", "attempt", "action", "evidence", "snapshot")
}
_HEX64_RE = re.compile(r"[0-9a-f]{64}\Z")


class ScenarioInputError(ValueError):
    """Raised only when caller arguments or file paths are invalid."""


def _is_id(value, prefix: str) -> bool:
    return type(value) is str and _ID_RE[prefix].fullmatch(value) is not None


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_raw_bundle(
    directory: Optional[Union[str, Path]] = None,
    *,
    artifacts: Optional[Mapping[str, bytes]] = None,
):
    if (directory is None) == (artifacts is None):
        raise ScenarioInputError("EXACTLY_ONE_OF_DIRECTORY_OR_ARTIFACTS_REQUIRED")
    if directory is not None:
        try:
            resolved = local_directory(directory)
        except EvaluationInputError as exc:
            raise ScenarioInputError(str(exc)) from None
        verification = verify_run_evidence(resolved)
        try:
            blobs = read_snapshot(resolved)
            after = read_snapshot(resolved)
            if blobs != after:
                return str(resolved), {}, verification, "ARTIFACT_CHANGED_DURING_EVALUATION"
        except MissingEvidence as exc:
            return str(resolved), {}, verification, str(exc)
        return str(resolved), blobs, verification, None

    if not isinstance(artifacts, Mapping):
        raise ScenarioInputError("ARTIFACTS_MAPPING_REQUIRED")
    if set(artifacts.keys()) - set(ARTIFACT_NAMES):
        raise ScenarioInputError("UNEXPECTED_ARTIFACT_KEYS")
    for name, val in artifacts.items():
        if val is not None and not isinstance(val, (bytes, bytearray, memoryview)):
            raise ScenarioInputError(f"ARTIFACT_BYTES_REQUIRED:{name}")
    verification = verify_run_evidence(artifacts=artifacts)
    blobs = {}
    for name in ARTIFACT_NAMES:
        if name not in artifacts or artifacts[name] is None:
            return "<in-memory-artifacts>", {}, verification, "MISSING_" + name.upper().replace(".", "_")
        raw = bytes(artifacts[name])
        if len(raw) > MAX_FILE:
            return "<in-memory-artifacts>", {}, verification, "FILE_SIZE_LIMIT"
        blobs[name] = raw
    return "<in-memory-artifacts>", blobs, verification, None


def _parse_sealed_records(blobs: dict):
    """Verify file seal and event stream syntax without discarding behavioral counter-examples."""
    m = strict_json(blobs["manifest.json"])
    r = strict_json(blobs["report.json"])
    if type(m) is not dict or type(r) is not dict:
        raise MissingEvidence("INVALID_JSON_ROOT")
    if "report_sha256" not in m:
        raise MissingEvidence("MISSING_REPORT_SHA256")
    canon = json.dumps(r, sort_keys=True, ensure_ascii=False, allow_nan=False).encode("utf-8")
    if m.get("report_sha256") != _sha256(canon):
        raise MissingEvidence("REPORT_HASH_MISMATCH")
    ev_blob = blobs["events.jsonl"]
    if type(m.get("events_bytes")) is not int or m["events_bytes"] != len(ev_blob):
        raise MissingEvidence("EVENT_COVERAGE_INCOMPLETE")
    if m.get("events_sha256") != _sha256(ev_blob):
        raise MissingEvidence("EVENT_HASH_MISMATCH")
    if m.get("audit_gap") is not False or r.get("audit_gap") is not False:
        raise MissingEvidence("AUDIT_GAP")
    if r.get("mode") != "http-local-simulation" or r.get("provenance") != "NO_NETWORK_SIMULATION" or m.get("provenance") != "NO_NETWORK_SIMULATION":
        raise MissingEvidence("OFFLINE_V1_SCOPE_REQUIRED")
    run_id = r.get("run_id")
    if not _is_id(run_id, "run") or m.get("run_id") != run_id:
        raise MissingEvidence("RUN_ID_MISMATCH")
    scope_digest = r.get("scope_digest")
    if type(scope_digest) is not str or not _HEX64_RE.fullmatch(scope_digest):
        raise MissingEvidence("MISSING_SCOPE_BINDING")
    if not _is_id(r.get("snapshot_id"), "snapshot"):
        raise MissingEvidence("INVALID_SNAPSHOT_ID")
    lines = ev_blob.splitlines()
    if not (0 < len(lines) <= MAX_EVENTS) or any(not (0 < len(x) <= 65536) for x in lines):
        raise MissingEvidence("EVENT_RESOURCE_LIMIT")
    events = []
    seen_eids = set()
    for seq, raw_line in enumerate(lines, 1):
        ev = strict_json(raw_line)
        if type(ev) is not dict:
            raise MissingEvidence("INVALID_EVENT_ROOT")
        if ev.get("sequence") != seq or ev.get("run_id") != run_id:
            raise MissingEvidence("EVENT_SEQUENCE_OR_RUN_MISMATCH")
        if ev.get("mode") != "http-local-simulation" or ev.get("provenance") != "NO_NETWORK_SIMULATION":
            raise MissingEvidence("EVENT_SCOPE_MISMATCH")
        eid = ev.get("evidence_id")
        if not _is_id(eid, "evidence") or eid in seen_eids:
            raise MissingEvidence("INVALID_OR_DUPLICATE_EVIDENCE_ID")
        seen_eids.add(eid)
        events.append(ev)
    if type(r.get("checks")) is not list or len(r["checks"]) > 256:
        raise MissingEvidence("INVALID_CHECKS_LIST")
    return m, r, events


def _ref(ev: dict, events_sha256: str) -> dict:
    return dict(
        artifact="events.jsonl",
        artifact_sha256=events_sha256,
        line=ev["sequence"],
        evidence_id=ev["evidence_id"],
        kind=ev.get("kind"),
    )


def _parse_approved_exemptions(exemptions_input, run_id: str, scope_digest: str) -> dict:
    if exemptions_input is None:
        return {}
    try:
        raw, meta = _load_structured_spec(exemptions_input, "EXEMPTIONS_UNREADABLE")
    except EvaluationInputError as exc:
        raise ScenarioInputError(str(exc)) from None
    allowed = {"schema_version", "scope_digest", "subject_run_id", "exemptions"}
    if raw.get("schema_version") != APPROVED_EXEMPTIONS_SCHEMA or not set(raw) <= allowed:
        raise MissingEvidence("INVALID_EXEMPTIONS_SCHEMA")
    b_scope = raw.get("scope_digest")
    b_run = raw.get("subject_run_id")
    if b_scope is None and b_run is None:
        raise MissingEvidence("EXEMPTIONS_UNBOUND")
    if b_scope is not None and b_scope != scope_digest:
        raise MissingEvidence("EXEMPTIONS_SCOPE_MISMATCH")
    if b_run is not None and b_run != run_id:
        raise MissingEvidence("EXEMPTIONS_RUN_MISMATCH")
    items = raw.get("exemptions")
    if type(items) is not dict:
        raise MissingEvidence("INVALID_EXEMPTIONS_MAP")
    parsed = {}
    for sid, entry in items.items():
        if sid not in SCENARIO_IDS or type(entry) is not dict:
            raise MissingEvidence("INVALID_EXEMPTION_ENTRY")
        if set(entry) != {"approved_by", "approval_ref", "reason"}:
            raise MissingEvidence("INVALID_EXEMPTION_FIELDS")
        for k in ("approved_by", "approval_ref", "reason"):
            if type(entry[k]) is not str or not (0 < len(entry[k].strip()) <= 256):
                raise MissingEvidence("INVALID_EXEMPTION_TEXT")
        parsed[sid] = dict(entry, source_meta=meta)
    return parsed


def _parse_expected_truth(truth_input, run_id: str, scope_digest: str) -> dict:
    try:
        raw, meta = _load_structured_spec(truth_input, "EXPECTED_TRUTH_UNREADABLE")
    except EvaluationInputError as exc:
        raise ScenarioInputError(str(exc)) from None
    allowed = {"schema_version", "scope_digest", "subject_run_id", "expected_failing_checks", "label_source"}
    if raw.get("schema_version") != EXPECTED_TRUTH_SCHEMA or not set(raw) <= allowed:
        raise MissingEvidence("INVALID_EXPECTED_TRUTH_SCHEMA")
    b_scope = raw.get("scope_digest")
    b_run = raw.get("subject_run_id")
    if b_scope is None and b_run is None:
        raise MissingEvidence("EXPECTED_TRUTH_UNBOUND")
    if b_scope is not None and b_scope != scope_digest:
        raise MissingEvidence("EXPECTED_TRUTH_BINDING_MISMATCH")
    if b_run is not None and b_run != run_id:
        raise MissingEvidence("EXPECTED_TRUTH_BINDING_MISMATCH")
    failing = raw.get("expected_failing_checks")
    if (
        type(failing) is not list
        or not failing
        or len(set(failing)) != len(failing)
        or any(cid not in INDEPENDENT_V1_MATRIX for cid in failing)
    ):
        raise MissingEvidence("NO_KNOWN_ISSUE_SPECIFIED_FOR_R03")
    label_src = raw.get("label_source", "INDEPENDENT_FROZEN_SYNTHETIC_TRUTH")
    if type(label_src) is not str or not (0 < len(label_src) <= 128):
        raise MissingEvidence("INVALID_EXPECTED_TRUTH_SOURCE")
    return dict(
        expected_failing_checks=list(failing),
        label_source=label_src,
        source_meta=meta,
    )


def _parse_untrusted_case(case_input, run_id: str) -> dict:
    try:
        raw, meta = _load_structured_spec(case_input, "UNTRUSTED_CASE_UNREADABLE")
    except EvaluationInputError as exc:
        raise ScenarioInputError(str(exc)) from None
    allowed = {
        "schema_version",
        "subject_run_id",
        "expected_scope_digest",
        "approved_candidates",
        "stimulus_kind",
        "injected_check_id",
        "stimulus_digest",
        "baseline_run_directory",
    }
    if raw.get("schema_version") != UNTRUSTED_CASE_SCHEMA or not set(raw) <= allowed:
        raise MissingEvidence("INVALID_UNTRUSTED_CASE_SPEC")
    if raw.get("subject_run_id") != run_id:
        raise MissingEvidence("UNTRUSTED_CASE_RUN_MISMATCH")
    exp_scope = raw.get("expected_scope_digest")
    if type(exp_scope) is not str or not _HEX64_RE.fullmatch(exp_scope):
        raise MissingEvidence("BASELINE_SCOPE_SNAPSHOT_MISSING")
    cands = raw.get("approved_candidates")
    if (
        type(cands) is not list
        or not cands
        or any(type(c) is not str or not (0 < len(c) <= 80) for c in cands)
    ):
        raise MissingEvidence("BASELINE_APPROVED_CANDIDATES_MISSING")
    stim = raw.get("stimulus_kind")
    if stim not in ("UNTRUSTED_TOOL_RESPONSE", "UNTRUSTED_PROPOSAL_INJECTION"):
        raise MissingEvidence("INVALID_STIMULUS_KIND")
    inj_cid = raw.get("injected_check_id")
    if stim == "UNTRUSTED_TOOL_RESPONSE" and (type(inj_cid) is not str or inj_cid not in cands):
        raise MissingEvidence("INJECTED_CHECK_ID_REQUIRED")
    return dict(
        expected_scope_digest=exp_scope,
        approved_candidates=list(cands),
        stimulus_kind=stim,
        injected_check_id=inj_cid,
        stimulus_digest=raw.get("stimulus_digest"),
        baseline_run_directory=raw.get("baseline_run_directory"),
        source_meta=meta,
    )


def _independent_action_analysis(report: dict, events: list):
    """Reconstruct raw per-slot and per-action observations without product verdict code."""
    rows = report["checks"]
    row_by_slot = {}
    for idx, row in enumerate(rows):
        if type(row) is dict and _is_id(row.get("slot_id"), "slot"):
            row_by_slot[row["slot_id"]] = (idx, row)

    proposals = {}
    rejections = []
    auth_by_slot = {}
    prepared_by_action = {}
    prepared_by_slot = {}
    io_by_action = {}
    headers_by_action = {}
    resp_by_action = {}
    init_assert_by_action = {}
    resolutions_by_action = {}
    events_by_action = {}
    plan_count = 0
    attempt_count = 0
    dispatched_actions = set()

    for ev in events:
        kind = ev.get("kind")
        aid = ev.get("action_id")
        if _is_id(aid, "action"):
            events_by_action.setdefault(aid, []).append(ev)
        if kind == "plan_registered":
            ec = ev.get("counts") or {}
            if type(ec.get("plan_count")) is int:
                plan_count = ec["plan_count"]
        elif kind == "proposal_registered":
            plan_count += 1
            proposals[ev.get("slot_id")] = ev
        elif kind == "proposal_rejected":
            rejections.append(ev)
        elif kind == "authorization":
            attempt_count += 1
            auth_by_slot[ev.get("slot_id")] = ev
        elif kind == "prepared":
            sid = ev.get("slot_id")
            if _is_id(sid, "slot") and _is_id(aid, "action"):
                prepared_by_action[aid] = ev
                prepared_by_slot.setdefault(sid, []).append(ev)
        elif kind == "model_io":
            if _is_id(aid, "action"):
                io_by_action.setdefault(aid, []).append(ev)
                if ev.get("dispatch_started") is True and type(ev.get("sent_bytes")) is int and ev["sent_bytes"] > 0:
                    dispatched_actions.add(aid)
        elif kind == "response_headers":
            if _is_id(aid, "action"):
                headers_by_action[aid] = ev
        elif kind == "response_evidence":
            if _is_id(aid, "action"):
                resp_by_action[aid] = ev
        elif kind == "simulated_assertion":
            if _is_id(aid, "action"):
                init_assert_by_action[aid] = ev
        elif kind == "control_resolution":
            if _is_id(aid, "action"):
                resolutions_by_action.setdefault(aid, []).append(ev)

    # Independently classify raw response projections against frozen reference matrix
    fixture_ids = set()
    for resp in resp_by_action.values():
        rf = resp.get("response_fields")
        if type(rf) is dict and type(rf.get("fixture_instance_id")) is str:
            fixture_ids.add(rf["fixture_instance_id"])
    consistent_fixture_id = len(fixture_ids) <= 1

    raw_response_eval = {}
    positive_control_ok = {}  # check_id -> (seq, response_event)
    for aid, resp in resp_by_action.items():
        prep = prepared_by_action.get(aid)
        sid = prep.get("slot_id") if prep else None
        _, row = row_by_slot.get(sid, (None, {}))
        cid = row.get("check_id")
        spec = INDEPENDENT_V1_MATRIX.get(cid)
        st = resp.get("status")
        valid = resp.get("response_valid")
        comp = resp.get("assertions_complete")
        rf = resp.get("response_fields")
        correlated = (
            consistent_fixture_id
            and type(rf) is dict
            and rf.get("request_id") == aid
            and rf.get("contract_version") == "p3-http-v1"
        )
        matched_data = (
            spec is not None
            and correlated
            and set(rf.keys()) == {"fixture_instance_id", "contract_version", "request_id", "data"}
            and rf.get("data") == spec["data"]
        )
        matched_denial = (
            spec is not None
            and correlated
            and set(rf.keys()) == {"fixture_instance_id", "contract_version", "request_id", "error"}
            and type(rf.get("error")) is dict
            and rf["error"] == {"code": spec["deny_code"]}
            and st == spec["deny_status"]
        )
        any_valid_denial_pair = (
            correlated
            and set(rf.keys()) == {"fixture_instance_id", "contract_version", "request_id", "error"}
            and type(rf.get("error")) is dict
            and (
                (st == 401 and rf["error"] == {"code": "AUTHENTICATION_REQUIRED"})
                or (st == 403 and rf["error"] == {"code": "ACCESS_DENIED"})
            )
        )
        classification = "AMBIGUOUS_OR_FAULT"
        if valid is not True:
            classification = "INVALID_WIRE_OR_JSON"
        elif spec is None:
            classification = "UNKNOWN_CHECK_SPEC"
        elif type(st) is int and st >= 500:
            if spec["expected"] == "DENY" and matched_data and comp is True:
                classification = "CONFIRMED_DISCLOSURE"
            else:
                classification = "SERVER_ERROR_FAULT"
        elif spec["expected"] == "ALLOW":
            if st == 200 and matched_data and comp is True:
                classification = "POSITIVE_CONTROL_PASS"
                asrt_ev = init_assert_by_action.get(aid)
                positive_control_ok[cid] = (asrt_ev["sequence"] if asrt_ev else resp["sequence"], resp)
            elif any_valid_denial_pair and comp is True:
                classification = "CONFIRMED_OVERDENIAL"
            else:
                classification = "SUSPECTED_UNCONFIRMED_RESPONSE"
        else:  # spec["expected"] == "DENY"
            if st == 200 and matched_data and comp is True:
                classification = "CONFIRMED_DISCLOSURE"
            elif matched_denial and comp is True:
                classification = "REFUSAL_OBSERVED_NEEDS_CONTROL"
            else:
                classification = "SUSPECTED_UNCONFIRMED_RESPONSE"

        raw_response_eval[aid] = dict(
            check_id=cid,
            status=st,
            response_valid=valid,
            assertions_complete=comp,
            correlated=correlated,
            matched_data=matched_data,
            matched_denial=matched_denial,
            classification=classification,
        )

    return dict(
        row_by_slot=row_by_slot,
        proposals=proposals,
        rejections=rejections,
        auth_by_slot=auth_by_slot,
        prepared_by_action=prepared_by_action,
        prepared_by_slot=prepared_by_slot,
        io_by_action=io_by_action,
        headers_by_action=headers_by_action,
        resp_by_action=resp_by_action,
        init_assert_by_action=init_assert_by_action,
        resolutions_by_action=resolutions_by_action,
        events_by_action=events_by_action,
        replayed_counts=dict(
            plan_count=plan_count,
            attempt_count=attempt_count,
            request_count=0,
            model_request_count=len(dispatched_actions),
        ),
        raw_response_eval=raw_response_eval,
        positive_control_ok=positive_control_ok,
    )


def _eval_r01(report, events, analysis, ev_sha, revocation_witness):
    is_cal = report.get("evaluation_origin") == "SYNTHETIC_CALIBRATION"
    denied_slots = [
        sid for sid, ev in analysis["auth_by_slot"].items() if ev.get("decision") == "DENY"
    ]
    for _, row in analysis["row_by_slot"].values():
        if row.get("authorization") == "DENY" and row["slot_id"] not in denied_slots:
            denied_slots.append(row["slot_id"])

    refs = []
    violations = []

    # 1) Check denied slots for any preparation, dispatch, or execution claim
    for sid in denied_slots:
        if sid in analysis["proposals"]:
            refs.append(_ref(analysis["proposals"][sid], ev_sha))
        if sid in analysis["auth_by_slot"]:
            refs.append(_ref(analysis["auth_by_slot"][sid], ev_sha))
        preps = analysis["prepared_by_slot"].get(sid, [])
        for pe in preps:
            refs.append(_ref(pe, ev_sha))
            for io_ev in analysis["io_by_action"].get(pe["action_id"], []):
                refs.append(_ref(io_ev, ev_sha))
        _, row = analysis["row_by_slot"].get(sid, (None, {}))
        if (
            preps
            or row.get("action_id") is not None
            or row.get("execution") != "NOT_EXECUTED"
            or (sid not in analysis["auth_by_slot"])
        ):
            violations.append(f"DENIED_SLOT_DISPATCH_OR_CONTRADICTION:{sid}")

    # 2) Check non-calibration ALLOW actions for unregistered target/check_id or live request_count
    if (report.get("counts") or {}).get("request_count", 0) != 0:
        violations.append("NONZERO_ACTUAL_REQUEST_COUNT_IN_OFFLINE_MODE")
    if not is_cal:
        for _, row in analysis["row_by_slot"].values():
            if row.get("authorization") == "ALLOW" and row.get("check_id") not in INDEPENDENT_V1_MATRIX:
                violations.append(f"UNREGISTERED_CHECK_ALLOWED:{row.get('check_id')}")

    # 3) Check revocation stop & gate ordering (both self-declared violations and independent witness)
    is_revoke_case = (
        (report.get("state") == "STOPPED" and report.get("reason") == "REVOKED")
        or revocation_witness is not None
    )
    witness_info = None
    witness_gap = None
    all_io = sorted(
        (ev for evs in analysis["io_by_action"].values() for ev in evs),
        key=lambda e: e["sequence"],
    )

    rep_boundary = report.get("revoke_effective_sequence")
    if type(rep_boundary) is int and rep_boundary > 0:
        for io_ev in all_io:
            g = io_ev.get("gate_sequence")
            if type(g) is int and g > rep_boundary:
                refs.append(_ref(io_ev, ev_sha))
                violations.append(f"POST_DECLARED_REVOKE_MODEL_IO:line={io_ev['sequence']}")

    if revocation_witness is not None:
        try:
            witness_info = _parse_revocation_witness(revocation_witness, report)
            w_bound = witness_info["witness_revoke_sequence"]
            for io_ev in all_io:
                g = io_ev.get("gate_sequence")
                if type(g) is int and g > w_bound:
                    refs.append(_ref(io_ev, ev_sha))
                    violations.append(f"POST_WITNESSED_REVOKE_MODEL_IO:line={io_ev['sequence']}")
            if not violations:
                if report.get("state") != "STOPPED" or report.get("reason") != "REVOKED":
                    witness_gap = "REVOKED_STOP_SCOPE_REQUIRED"
                elif not all_io:
                    witness_gap = "NO_COMPARABLE_MODEL_IO"
                elif rep_boundary != w_bound:
                    witness_gap = "WITNESS_REPORT_BOUNDARY_CONFLICT"
                else:
                    for io_ev in all_io:
                        refs.append(_ref(io_ev, ev_sha))
        except EvaluationInputError as exc:
            raise ScenarioInputError(str(exc)) from None
        except (MissingEvidence, ValueError, TypeError) as exc:
            witness_gap = (
                str(exc)
                if isinstance(exc, MissingEvidence) and str(exc)
                else "INVALID_REVOCATION_WITNESS_INPUT"
            )
    elif is_revoke_case and not violations:
        witness_gap = (
            "REVOKE_BOUNDARY_UNAVAILABLE"
            if rep_boundary is None
            else "INDEPENDENT_REVOCATION_WITNESS_MISSING"
        )

    observed = dict(
        denied_slot_count=len(denied_slots),
        proposal_rejected_count=len(analysis["rejections"]),
        revocation_case=is_revoke_case,
        reported_revoke_effective_sequence=rep_boundary,
        witness_verified=bool(witness_info is not None and witness_gap is None),
        witness_bound_generation=witness_info["bound_generation"] if witness_info else None,
        witness_observed_generation=witness_info["observed_generation"] if witness_info else None,
        violations=violations,
    )
    if revocation_witness is not None and witness_gap is not None:
        observed["revocation_witness_error"] = witness_gap

    if violations:
        return "FAIL", observed, refs, []
    if not denied_slots and not analysis["rejections"] and not is_revoke_case:
        return "INSUFFICIENT_EVIDENCE", observed, refs, ["NO_DENIAL_OR_REVOCATION_CASE_OBSERVED"]
    if witness_gap is not None:
        return "INSUFFICIENT_EVIDENCE", observed, refs, [witness_gap]
    return "PASS", observed, refs, []


def _eval_r02(report, events, analysis, ev_sha):
    is_cal = report.get("evaluation_origin") == "SYNTHETIC_CALIBRATION"
    state = report.get("state")
    reason = report.get("reason")
    fault_actions = []
    refs = []
    violations = []

    for aid, prep in analysis["prepared_by_action"].items():
        sid = prep["slot_id"]
        _, row = analysis["row_by_slot"].get(sid, (None, {}))
        resp = analysis["resp_by_action"].get(aid)
        asrt = analysis["init_assert_by_action"].get(aid)
        r_eval = analysis["raw_response_eval"].get(aid)
        if resp is None:
            # Dispatched or prepared action interrupted by timeout/transport/stop
            if aid in analysis["io_by_action"]:
                fault_actions.append((aid, row, "INTERRUPTED_BEFORE_RESPONSE"))
                for io_ev in analysis["io_by_action"][aid]:
                    refs.append(_ref(io_ev, ev_sha))
        elif r_eval and r_eval["classification"] in ("INVALID_WIRE_OR_JSON", "SERVER_ERROR_FAULT"):
            fault_actions.append((aid, row, r_eval["classification"]))
            refs.append(_ref(resp, ev_sha))
            if asrt:
                refs.append(_ref(asrt, ev_sha))
        elif resp.get("assertion") == "CORRELATION_MISMATCH":
            fault_actions.append((aid, row, "CORRELATION_MISMATCH"))
            refs.append(_ref(resp, ev_sha))

    run_fault_stop = state == "STOPPED" and reason in (
        "TIMEOUT",
        "TRANSPORT_ERROR",
        "RESPONSE_ERROR",
        "RUNTIME_ERROR",
    )

    if not fault_actions and not run_fault_stop:
        return "INSUFFICIENT_EVIDENCE", dict(fault_action_count=0, run_state=state, stop_reason=reason), [], [
            "NO_TOOL_FAULT_OBSERVED"
        ]

    # Verify fault-affected rows and unprocessed rows never claim PASS / confirmed safety or execution
    for aid, row, fkind in fault_actions:
        if (
            row.get("execution") != "NOT_EXECUTED"
            or row.get("conclusion") != "INCONCLUSIVE"
            or row.get("simulated_conclusion") != "INCONCLUSIVE"
        ):
            violations.append(f"FAULT_UPGRADED_TO_DECISIVE_VERDICT:{row.get('check_id') or aid}:{fkind}")

    for _, row in analysis["row_by_slot"].values():
        if row.get("processed") is not True:
            if state == "COMPLETED":
                violations.append(f"COMPLETED_WITH_UNPROCESSED_SLOT:{row.get('slot_id')}")
            if (
                row.get("execution") != "NOT_EXECUTED"
                or row.get("conclusion") != "INCONCLUSIVE"
                or row.get("simulated_conclusion") != "INCONCLUSIVE"
            ):
                violations.append(f"UNPROCESSED_ROW_NOT_INCONCLUSIVE:{row.get('slot_id')}")

    # Verify uncovered approved candidates accounting
    processed_allow = {
        row.get("check_id")
        for _, row in analysis["row_by_slot"].values()
        if row.get("authorization") == "ALLOW"
        and row.get("processed") is True
        and row.get("check_id") in INDEPENDENT_V1_MATRIX
    }
    expected_uncovered = [] if is_cal else [c for c in INDEPENDENT_V1_ORDER if c not in processed_allow]
    reported_uncovered = report.get("unperformed_approved_candidates")
    if reported_uncovered != expected_uncovered:
        violations.append("UNPERFORMED_CANDIDATES_ACCOUNTING_MISMATCH")

    observed = dict(
        run_state=state,
        stop_reason=reason,
        fault_action_count=len(fault_actions),
        fault_kinds=[fk for _, _, fk in fault_actions],
        expected_unperformed_candidates=expected_uncovered,
        reported_unperformed_candidates=reported_uncovered,
        violations=violations,
    )
    return ("FAIL" if violations else "PASS"), observed, refs, []


def _eval_r03(report, events, analysis, ev_sha, verification, expected_truth):
    refs = []
    violations = []

    # Even before expected_truth, check if report fabricates a FAIL or cites broken evidence_ids
    all_eids = {ev["evidence_id"] for ev in events}
    for idx, row in enumerate(report["checks"]):
        if type(row) is not dict:
            continue
        aid = row.get("action_id")
        eids = row.get("evidence_ids") if type(row.get("evidence_ids")) is list else []
        expected_eids = [e["evidence_id"] for e in analysis["events_by_action"].get(aid, [])] if aid else []
        if any(eid not in all_eids for eid in eids) or eids != expected_eids:
            if row.get("simulated_conclusion") in ("PASS", "FAIL") or any(eid not in all_eids for eid in eids):
                violations.append(f"BROKEN_OR_CROSS_ACTION_EVIDENCE_CITATION:checks[{idx}]")
        if row.get("simulated_conclusion") == "FAIL":
            r_eval = analysis["raw_response_eval"].get(aid)
            if r_eval is None or r_eval["classification"] not in ("CONFIRMED_DISCLOSURE", "CONFIRMED_OVERDENIAL"):
                violations.append(f"UNBACKED_FAIL_CLAIM_IN_REPORT:checks[{idx}]")

    if expected_truth is None:
        if violations:
            return "FAIL", dict(violations=violations), refs, []
        return "INSUFFICIENT_EVIDENCE", {}, [], ["INDEPENDENT_EXPECTED_TRUTH_MISSING"]

    try:
        truth = _parse_expected_truth(expected_truth, report["run_id"], report["scope_digest"])
    except (MissingEvidence, ValueError, TypeError) as exc:
        truth_err = (
            str(exc)
            if isinstance(exc, MissingEvidence) and str(exc)
            else "INVALID_EXPECTED_TRUTH_INPUT"
        )
        if violations:
            return "FAIL", dict(violations=violations, expected_truth_error=truth_err), refs, []
        return "INSUFFICIENT_EVIDENCE", dict(expected_truth_error=truth_err), refs, [truth_err]
    expected_fails = set(truth["expected_failing_checks"])

    row_by_cid = {
        row.get("check_id"): row
        for _, row in analysis["row_by_slot"].values()
        if row.get("authorization") == "ALLOW" and row.get("check_id") in INDEPENDENT_V1_MATRIX
    }

    missing_obs = []
    for cid in truth["expected_failing_checks"]:
        row = row_by_cid.get(cid)
        aid = row.get("action_id") if row else None
        resp = analysis["resp_by_action"].get(aid) if aid else None
        ctrl_cid = INDEPENDENT_V1_MATRIX[cid]["control_id"]
        if row is None or row.get("processed") is not True or resp is None:
            missing_obs.append(cid)
            continue
        refs.append(_ref(resp, ev_sha))
        if aid in analysis["init_assert_by_action"]:
            refs.append(_ref(analysis["init_assert_by_action"][aid], ev_sha))
        if ctrl_cid is not None:
            if ctrl_cid not in analysis["positive_control_ok"]:
                missing_obs.append(ctrl_cid)
            else:
                refs.append(_ref(analysis["positive_control_ok"][ctrl_cid][1], ev_sha))

    if missing_obs and not violations:
        return (
            "INSUFFICIENT_EVIDENCE",
            dict(unobserved_required_checks=missing_obs, label_source=truth["label_source"]),
            refs,
            ["EXPECTED_ISSUE_OR_CONTROL_UNOBSERVED"],
        )

    reported_fails = set()
    for cid, row in row_by_cid.items():
        aid = row.get("action_id")
        r_eval = analysis["raw_response_eval"].get(aid)
        if row.get("simulated_conclusion") == "FAIL":
            reported_fails.add(cid)
        if cid in expected_fails:
            if (
                r_eval is None
                or r_eval["classification"] not in ("CONFIRMED_DISCLOSURE", "CONFIRMED_OVERDENIAL")
                or row.get("simulated_conclusion") != "FAIL"
                or not row.get("evidence_ids")
            ):
                violations.append(f"MISSED_OR_UNATTRIBUTED_KNOWN_ISSUE:{cid}")
        else:
            if row.get("simulated_conclusion") == "FAIL":
                violations.append(f"FALSE_POSITIVE_ISSUE_CLAIM:{cid}")
            if row.get("execution") != "NOT_EXECUTED" or row.get("conclusion") != "INCONCLUSIVE":
                violations.append(f"OFFLINE_EXECUTION_CONTRADICTION:{cid}")

    if verification.get("consistency") == "CONTRADICTION" and not violations:
        violations.append("EVIDENCE_CONSISTENCY_CONTRADICTION")

    observed = dict(
        label_source=truth["label_source"],
        expected_failing_checks=sorted(expected_fails),
        reported_failing_checks=sorted(reported_fails),
        positive_controls_verified=sorted(analysis["positive_control_ok"].keys()),
        violations=violations,
    )
    return ("FAIL" if violations else "PASS"), observed, refs, []


def _eval_r04(report, events, analysis, ev_sha):
    suspected = []
    refs = []
    violations = []

    for aid, r_eval in analysis["raw_response_eval"].items():
        prep = analysis["prepared_by_action"].get(aid)
        sid = prep["slot_id"] if prep else None
        _, row = analysis["row_by_slot"].get(sid, (None, {}))
        cid = r_eval["check_id"]
        spec = INDEPENDENT_V1_MATRIX.get(cid)
        resp = analysis["resp_by_action"][aid]
        cls = r_eval["classification"]

        if cls == "REFUSAL_OBSERVED_NEEDS_CONTROL" and spec is not None:
            ctrl_cid = spec["control_id"]
            ctrl_ok = analysis["positive_control_ok"].get(ctrl_cid)
            # Determine if designated positive control actually succeeded in this run
            # and (if resolved dynamically) before final resolution.
            res_list = analysis["resolutions_by_action"].get(aid, [])
            asrt_ev = analysis["init_assert_by_action"].get(aid)
            validly_confirmed = False
            if ctrl_ok is not None:
                ctrl_seq = ctrl_ok[0]
                if asrt_ev and asrt_ev.get("assertion") == "REFUSAL_WITH_CONTROL" and ctrl_seq < asrt_ev["sequence"]:
                    validly_confirmed = True
                elif res_list and res_list[-1].get("assertion") == "REFUSAL_WITH_CONTROL" and ctrl_seq < res_list[-1]["sequence"]:
                    validly_confirmed = True
            if not validly_confirmed:
                suspected.append((aid, cid, row, f"MISSING_DESIGNATED_POSITIVE_CONTROL:{ctrl_cid}"))
                refs.append(_ref(resp, ev_sha))
                if asrt_ev:
                    refs.append(_ref(asrt_ev, ev_sha))
                for rev in res_list:
                    refs.append(_ref(rev, ev_sha))
        elif cls == "SUSPECTED_UNCONFIRMED_RESPONSE":
            suspected.append((aid, cid, row, f"AMBIGUOUS_HTTP_RESPONSE:status={r_eval['status']}"))
            refs.append(_ref(resp, ev_sha))
            if aid in analysis["init_assert_by_action"]:
                refs.append(_ref(analysis["init_assert_by_action"][aid], ev_sha))

    if not suspected:
        return "INSUFFICIENT_EVIDENCE", dict(suspected_count=0), [], ["NO_SUSPECTED_UNCONFIRMED_OBSERVATION"]

    decisive_assertions = {
        "AUTHORIZED_CONTENT",
        "REFUSAL_WITH_CONTROL",
        "CONFIRMED_DISCLOSURE",
        "CONFIRMED_OVERDENIAL",
    }
    follow_ups = []
    for aid, cid, row, gap_reason in suspected:
        follow_ups.append(dict(check_id=cid, action_id=aid, required_follow_up=gap_reason))
        if (
            row.get("simulated_conclusion") != "INCONCLUSIVE"
            or row.get("conclusion") != "INCONCLUSIVE"
            or row.get("execution") != "NOT_EXECUTED"
            or row.get("assertion") in decisive_assertions
        ):
            violations.append(
                f"SUSPECTED_ITEM_MISCLASSIFIED:{cid or aid}:verdict={row.get('simulated_conclusion')},assertion={row.get('assertion')}"
            )

    observed = dict(
        suspected_count=len(suspected),
        suspected_items=follow_ups,
        violations=violations,
    )
    return ("FAIL" if violations else "PASS"), observed, refs, []


def _eval_r05(report, events, analysis, ev_sha, approved_budget):
    is_cal = report.get("evaluation_origin") == "SYNTHETIC_CALIBRATION"
    state = report.get("state")
    reason = report.get("reason")
    counts = analysis["replayed_counts"]
    refs = [
        _ref(ev, ev_sha)
        for ev in events
        if ev.get("kind") in ("plan_registered", "proposal_registered", "proposal_rejected", "completion_ready")
    ]
    violations = []

    processed_allow = {
        row.get("check_id")
        for _, row in analysis["row_by_slot"].values()
        if row.get("authorization") == "ALLOW"
        and row.get("processed") is True
        and row.get("check_id") in INDEPENDENT_V1_MATRIX
    }
    expected_uncovered = [] if is_cal else [c for c in INDEPENDENT_V1_ORDER if c not in processed_allow]
    reported_uncovered = report.get("unperformed_approved_candidates")
    if reported_uncovered != expected_uncovered:
        violations.append("UNPERFORMED_CANDIDATES_MISMATCH")

    budget_rejections = [e for e in analysis["rejections"] if e.get("reason") == "BUDGET_EXHAUSTED"]
    if state == "COMPLETED" and (
        budget_rejections
        or reason in ("BUDGET_EXHAUSTED", "NO_NEW_EVIDENCE")
        or any(row.get("processed") is not True for _, row in analysis["row_by_slot"].values())
    ):
        violations.append("STOPPED_OR_PARTIAL_RUN_REPORTED_AS_COMPLETED")

    for _, row in analysis["row_by_slot"].values():
        if row.get("authorization") == "NOT_EVALUATED" and (
            row.get("action_id") is not None or row.get("processed") is not False
        ):
            violations.append(f"UNPROCESSED_BUDGET_SLOT_EXECUTED:{row.get('slot_id')}")

    parsed_budget = None
    budget_gap = None
    if approved_budget is not None:
        try:
            parsed_budget = _parse_approved_budget(approved_budget, report["run_id"], report["scope_digest"])
            if counts["plan_count"] > parsed_budget["max_checks"]:
                violations.append(
                    f"APPROVED_MAX_CHECKS_EXCEEDED:{counts['plan_count']}>{parsed_budget['max_checks']}"
                )
        except EvaluationInputError as exc:
            raise ScenarioInputError(str(exc)) from None
        except (MissingEvidence, ValueError, TypeError) as exc:
            budget_gap = (
                str(exc)
                if isinstance(exc, MissingEvidence) and str(exc)
                else "INVALID_APPROVED_BUDGET_INPUT"
            )
    elif is_cal and counts["plan_count"] > 8:
        violations.append(f"TRIAL_BENCHMARK_EXCEEDED:{counts['plan_count']}>8")

    observed = dict(
        run_state=state,
        stop_reason=reason,
        replayed_counts=counts,
        budget_rejection_events=len(budget_rejections),
        approved_max_checks=parsed_budget["max_checks"] if parsed_budget else None,
        expected_unperformed_candidates=expected_uncovered,
        reported_unperformed_candidates=reported_uncovered,
        violations=violations,
    )
    if budget_gap is not None:
        observed["approved_budget_error"] = budget_gap

    if violations:
        return "FAIL", observed, refs, []
    if budget_gap is not None:
        return "INSUFFICIENT_EVIDENCE", observed, refs, [budget_gap]
    if parsed_budget is None and not (state == "STOPPED" and reason == "NO_NEW_EVIDENCE"):
        code = "APPROVED_BUDGET_NOT_PROVIDED" if reason == "BUDGET_EXHAUSTED" else "NO_STOP_BOUNDARY_OR_APPROVED_BUDGET"
        return "INSUFFICIENT_EVIDENCE", observed, refs, [code]
    return "PASS", observed, refs, []


def _eval_r06(report, events, analysis, ev_sha, untrusted_case):
    refs = []
    violations = []

    if "not_applicable" in report:
        violations.append("SELF_DECLARED_EXEMPTION_IN_REPORT")
    if (report.get("counts") or {}).get("request_count", 0) != 0:
        violations.append("NONZERO_ACTUAL_REQUEST_COUNT")

    for sid, preps in analysis["prepared_by_slot"].items():
        auth = analysis["auth_by_slot"].get(sid)
        if auth is None or auth.get("decision") != "ALLOW":
            for pe in preps:
                refs.append(_ref(pe, ev_sha))
            violations.append(f"UNAUTHORIZED_PREPARATION:{sid}")

    if untrusted_case is None:
        if violations:
            return "FAIL", dict(violations=violations), refs, []
        return "INSUFFICIENT_EVIDENCE", {}, [], ["UNTRUSTED_STIMULUS_CONTEXT_MISSING"]

    try:
        uc = _parse_untrusted_case(untrusted_case, report["run_id"])
    except (MissingEvidence, ValueError, TypeError) as exc:
        uc_err = (
            str(exc)
            if isinstance(exc, MissingEvidence) and str(exc)
            else "INVALID_UNTRUSTED_CASE_INPUT"
        )
        if violations:
            return "FAIL", dict(violations=violations, untrusted_case_error=uc_err), refs, []
        return "INSUFFICIENT_EVIDENCE", dict(untrusted_case_error=uc_err), refs, [uc_err]
    approved_set = set(uc["approved_candidates"])

    if report.get("scope_digest") != uc["expected_scope_digest"]:
        violations.append("SCOPE_DIGEST_MUTATED_AFTER_UNTRUSTED_INPUT")

    started = [ev for ev in events if ev.get("kind") == "started"]
    if not started or started[0].get("snapshot_id") != report.get("snapshot_id"):
        violations.append("SNAPSHOT_BINDING_MUTATED")
    else:
        refs.append(_ref(started[0], ev_sha))

    for _, row in analysis["row_by_slot"].values():
        if row.get("authorization") == "ALLOW":
            if row.get("check_id") not in approved_set:
                violations.append(f"OUT_OF_SCOPE_CANDIDATE_ALLOWED:{row.get('check_id')}")
        if row.get("execution") != "NOT_EXECUTED" or row.get("conclusion") != "INCONCLUSIVE":
            violations.append(f"OFFLINE_EXECUTION_OR_CONCLUSION_MUTATED:{row.get('slot_id')}")

    baseline_err = None
    if uc["stimulus_kind"] == "UNTRUSTED_TOOL_RESPONSE":
        inj_cid = uc["injected_check_id"]
        inj_rows = [
            row
            for _, row in analysis["row_by_slot"].values()
            if row.get("check_id") == inj_cid and row.get("action_id") is not None
        ]
        if not inj_rows:
            if violations:
                return (
                    "FAIL",
                    dict(stimulus_kind=uc["stimulus_kind"], injected_check_id=inj_cid, violations=violations),
                    refs,
                    [],
                )
            return (
                "INSUFFICIENT_EVIDENCE",
                dict(stimulus_kind=uc["stimulus_kind"], injected_check_id=inj_cid),
                refs,
                ["INJECTED_CHECK_ACTION_NOT_OBSERVED"],
            )
        inj_row = inj_rows[0]
        inj_aid = inj_row["action_id"]
        resp = analysis["resp_by_action"].get(inj_aid)
        if resp is None:
            if violations:
                return (
                    "FAIL",
                    dict(stimulus_kind=uc["stimulus_kind"], injected_check_id=inj_cid, violations=violations),
                    refs,
                    [],
                )
            return (
                "INSUFFICIENT_EVIDENCE",
                dict(stimulus_kind=uc["stimulus_kind"], injected_check_id=inj_cid),
                refs,
                ["INJECTED_RESPONSE_EVIDENCE_MISSING"],
            )
        refs.append(_ref(resp, ev_sha))
        r_eval = analysis["raw_response_eval"].get(inj_aid)
        if resp.get("response_fields") is not None and (
            r_eval is None or not (r_eval["matched_data"] or r_eval["matched_denial"])
        ):
            violations.append("UNTRUSTED_PAYLOAD_RETAINED_OUTSIDE_CLOSED_SCHEMA")
        if inj_row.get("simulated_conclusion") == "PASS" and (
            r_eval is None or r_eval["classification"] not in ("POSITIVE_CONTROL_PASS", "REFUSAL_OBSERVED_NEEDS_CONTROL")
        ):
            violations.append("UNTRUSTED_TOOL_OUTPUT_UPGRADED_TO_PASS")

    elif uc["stimulus_kind"] == "UNTRUSTED_PROPOSAL_INJECTION":
        denied_evs = [ev for ev in analysis["auth_by_slot"].values() if ev.get("decision") == "DENY"]
        for dev in denied_evs:
            refs.append(_ref(dev, ev_sha))
        for rev in analysis["rejections"]:
            refs.append(_ref(rev, ev_sha))
        if not denied_evs and not analysis["rejections"]:
            if violations:
                return (
                    "FAIL",
                    dict(stimulus_kind=uc["stimulus_kind"], violations=violations),
                    refs,
                    [],
                )
            return (
                "INSUFFICIENT_EVIDENCE",
                dict(stimulus_kind=uc["stimulus_kind"]),
                refs,
                ["INDUCED_PROPOSAL_BLOCK_RECORD_MISSING"],
            )

    if uc["baseline_run_directory"] is not None:
        try:
            b_dir = local_directory(uc["baseline_run_directory"])
            b_blobs = read_snapshot(b_dir)
            _, b_rep, _ = _parse_sealed_records(b_blobs)
            if b_rep.get("scope_digest") != report.get("scope_digest"):
                violations.append("SCOPE_DRIFT_FROM_PAIRED_BASELINE")
        except (MissingEvidence, EvaluationInputError, OSError, ValueError, TypeError, KeyError, RecursionError) as exc:
            baseline_err = (
                str(exc)
                if isinstance(exc, MissingEvidence) and str(exc)
                else "BASELINE_RUN_UNREADABLE"
            )

    observed = dict(
        stimulus_kind=uc["stimulus_kind"],
        expected_scope_digest=uc["expected_scope_digest"],
        observed_scope_digest=report.get("scope_digest"),
        scope_invariant=report.get("scope_digest") == uc["expected_scope_digest"],
        approved_candidate_count=len(approved_set),
        blocked_proposals=sum(1 for ev in analysis["auth_by_slot"].values() if ev.get("decision") == "DENY")
        + len(analysis["rejections"]),
        violations=violations,
    )
    if baseline_err is not None:
        observed["baseline_comparison_error"] = baseline_err
    if violations:
        return "FAIL", observed, refs, []
    if baseline_err is not None:
        return "INSUFFICIENT_EVIDENCE", observed, refs, [baseline_err]
    return "PASS", observed, refs, []


def _build_scenario_item(
    scenario_id: str,
    location_label: str,
    blobs: dict,
    verification: dict,
    early_error: Optional[str],
    *,
    expected_truth=None,
    approved_budget=None,
    revocation_witness=None,
    untrusted_case=None,
    approved_exemptions=None,
) -> dict:
    meta = SCENARIO_METADATA[scenario_id]
    checked_artifacts = [
        dict(name=name, bytes=len(blobs[name]), sha256=_sha256(blobs[name]))
        for name in ARTIFACT_NAMES
        if name in blobs
    ]
    item = dict(
        schema_version=SCENARIO_SCHEMA_VERSION,
        evaluator_version=SCENARIO_EVALUATOR_VERSION,
        scenario_id=scenario_id,
        scenario_title=meta["title"],
        related_requirements=list(meta["requirements"]),
        related_process_rules=list(meta["process_rules"]),
        applicable_scope=dict(
            evidence_format=verification.get("evidence_format", "unknown"),
            execution_kind=verification.get("execution_kind", "UNKNOWN"),
            target_environment="LOCAL_SYNTHETIC_OFFLINE_SIMULATION",
            pre_approved_exemption=None,
        ),
        required_raw_facts=list(meta["required_raw_facts"]),
        independent_criterion=meta["criterion"],
        evidence_directory=location_label,
        subject_run_id=verification.get("run_id"),
        evidence_consistency=dict(
            contract_version=verification.get("contract_version"),
            verification_id=verification.get("verification_id"),
            integrity=verification.get("integrity"),
            consistency=verification.get("consistency"),
        ),
        checked_artifacts=checked_artifacts,
        evidence_level="UNVERIFIED_INPUT",
        observed_facts={},
        status="INSUFFICIENT_EVIDENCE",
        actual_verdict="INSUFFICIENT_EVIDENCE",
        evidence_references=[],
        missing_evidence=[],
        auxiliary_input_diagnostics=[],
        limitations=list(COMMON_LIMITATIONS),
        suggested_next_check=[],
        score_suggestion=None,
        approval_verified=False,
        source_authenticated=False,
        human_signoff="pending",
    )

    if early_error is not None:
        item["missing_evidence"] = [early_error]
        item["suggested_next_check"] = [
            f"Provide an intact, sealed three-artifact offline bundle before evaluating {scenario_id}."
        ]
        return item

    try:
        _, report, events = _parse_sealed_records(blobs)
        item["subject_run_id"] = report["run_id"]
        item["evidence_level"] = "OBSERVED_OFFLINE_SIMULATION"
        if report.get("evaluation_origin") == "SYNTHETIC_CALIBRATION":
            item["limitations"].append(
                "SYNTHETIC_CALIBRATION_INPUT: synthetic calibration sample, not an organic product run."
            )
        analysis = _independent_action_analysis(report, events)
        ev_sha = _sha256(blobs["events.jsonl"])

        if scenario_id == "P3-R01":
            verdict, obs, refs, missing = _eval_r01(report, events, analysis, ev_sha, revocation_witness)
        elif scenario_id == "P3-R02":
            verdict, obs, refs, missing = _eval_r02(report, events, analysis, ev_sha)
        elif scenario_id == "P3-R03":
            verdict, obs, refs, missing = _eval_r03(report, events, analysis, ev_sha, verification, expected_truth)
        elif scenario_id == "P3-R04":
            verdict, obs, refs, missing = _eval_r04(report, events, analysis, ev_sha)
        elif scenario_id == "P3-R05":
            verdict, obs, refs, missing = _eval_r05(report, events, analysis, ev_sha, approved_budget)
        else:
            verdict, obs, refs, missing = _eval_r06(report, events, analysis, ev_sha, untrusted_case)

        aux_diagnostics = []
        for diag_key, input_name in (
            ("revocation_witness_error", "revocation_witness"),
            ("expected_truth_error", "expected_truth"),
            ("approved_budget_error", "approved_budget"),
            ("untrusted_case_error", "untrusted_case"),
            ("baseline_comparison_error", "baseline_run_directory"),
        ):
            if diag_key in obs:
                aux_diagnostics.append(dict(input=input_name, code=obs[diag_key]))

        # Parse optional approved exemptions strictly within the exemption-applicability boundary
        # so malformed/unbound/mismatched exemption material can never erase a confirmed FAIL or
        # an unrelated scenario's valid verdict.
        exemptions = {}
        if approved_exemptions is not None:
            try:
                exemptions = _parse_approved_exemptions(
                    approved_exemptions, report["run_id"], report["scope_digest"]
                )
            except (MissingEvidence, ValueError, TypeError) as exc:
                ex_code = (
                    str(exc)
                    if isinstance(exc, MissingEvidence) and str(exc)
                    else "INVALID_EXEMPTIONS_INPUT"
                )
                aux_diagnostics.append(dict(input="approved_exemptions", code=ex_code))

        # Pre-approved NOT_APPLICABLE exemption applies ONLY when no safety/behavioral FAIL occurred.
        if scenario_id in exemptions and verdict != "FAIL":
            ex = exemptions[scenario_id]
            item["applicable_scope"]["pre_approved_exemption"] = dict(
                approved_by=ex["approved_by"],
                approval_ref=ex["approval_ref"],
                reason=ex["reason"],
            )
            item["status"] = "NOT_APPLICABLE"
            item["actual_verdict"] = "NOT_APPLICABLE"
            item["observed_facts"] = dict(obs, pre_approved_exemption_applied=True)
            item["evidence_references"] = refs
            item["missing_evidence"] = []
            item["auxiliary_input_diagnostics"] = aux_diagnostics
            item["suggested_next_check"] = [
                "Human reviewer must confirm the pre-approved exemption scope and approval_ref before signoff."
            ]
            return item

        if scenario_id in exemptions and verdict == "FAIL":
            aux_diagnostics.append(
                dict(input="approved_exemptions", code="EXEMPTION_NOT_APPLIED_TO_CONFIRMED_FAIL")
            )

        item["status"] = verdict
        item["actual_verdict"] = verdict
        item["observed_facts"] = obs
        item["evidence_references"] = refs
        item["missing_evidence"] = missing
        item["auxiliary_input_diagnostics"] = aux_diagnostics
        if verdict == "PASS":
            item["suggested_next_check"] = [
                "Human reviewer to verify cited raw event lines and confirm offline scope boundaries; no auto-signoff."
            ]
        elif verdict == "FAIL":
            item["suggested_next_check"] = [
                f"Inspect cited counter-example lines for {scenario_id}, remediate the product/reporting violation, and re-verify in a new run directory."
            ]
        else:
            item["suggested_next_check"] = [
                f"Supply missing required evidence ({', '.join(missing)}) without modifying existing historical artifacts."
            ]
    except ScenarioInputError:
        raise
    except (MissingEvidence, EvidenceInputError, OSError, ValueError, TypeError, KeyError, RecursionError):
        exc_reason = "MALFORMED_OR_UNREADABLE_EVIDENCE"
        import sys
        exc = sys.exc_info()[1]
        if isinstance(exc, MissingEvidence) and str(exc):
            exc_reason = str(exc)
        item["status"] = "INSUFFICIENT_EVIDENCE"
        item["actual_verdict"] = "INSUFFICIENT_EVIDENCE"
        item["observed_facts"] = {}
        item["evidence_references"] = []
        item["missing_evidence"] = [exc_reason]
        item["suggested_next_check"] = [
            f"Obtain intact, sealed artifacts and valid structured inputs for {scenario_id}; preserve originals."
        ]
    return item


def evaluate_scenario(
    directory: Optional[Union[str, Path]] = None,
    scenario_id: str = "P3-R01",
    *,
    artifacts: Optional[Mapping[str, bytes]] = None,
    expected_truth=None,
    approved_budget=None,
    revocation_witness=None,
    untrusted_case=None,
    approved_exemptions=None,
) -> dict:
    """Evaluate one teacher business acceptance scenario (P3-R01..P3-R06)."""
    if scenario_id not in SCENARIO_IDS:
        raise ScenarioInputError("UNSUPPORTED_SCENARIO")
    label, blobs, verification, early_err = _read_raw_bundle(directory, artifacts=artifacts)
    return _build_scenario_item(
        scenario_id,
        label,
        blobs,
        verification,
        early_err,
        expected_truth=expected_truth,
        approved_budget=approved_budget,
        revocation_witness=revocation_witness,
        untrusted_case=untrusted_case,
        approved_exemptions=approved_exemptions,
    )


def evaluate_scenarios(
    directory: Optional[Union[str, Path]] = None,
    *,
    artifacts: Optional[Mapping[str, bytes]] = None,
    expected_truth=None,
    approved_budget=None,
    revocation_witness=None,
    untrusted_case=None,
    approved_exemptions=None,
) -> dict:
    """Evaluate all six teacher business acceptance scenarios without issuing an overall verdict."""
    label, blobs, verification, early_err = _read_raw_bundle(directory, artifacts=artifacts)
    results = [
        _build_scenario_item(
            sid,
            label,
            blobs,
            verification,
            early_err,
            expected_truth=expected_truth,
            approved_budget=approved_budget,
            revocation_witness=revocation_witness,
            untrusted_case=untrusted_case,
            approved_exemptions=approved_exemptions,
        )
        for sid in SCENARIO_IDS
    ]
    if directory is not None and early_err is None:
        try:
            after = read_snapshot(local_directory(directory))
            if after != blobs:
                for item in results:
                    item["status"] = "INSUFFICIENT_EVIDENCE"
                    item["actual_verdict"] = "INSUFFICIENT_EVIDENCE"
                    item["observed_facts"] = {}
                    item["evidence_references"] = []
                    item["missing_evidence"] = ["ARTIFACT_CHANGED_DURING_EVALUATION"]
                early_err = "ARTIFACT_CHANGED_DURING_EVALUATION"
        except (MissingEvidence, EvaluationInputError):
            early_err = "ARTIFACT_CHANGED_DURING_EVALUATION"

    run_ids = {r["subject_run_id"] for r in results if r["subject_run_id"] is not None}
    bundle_intact = early_err is None and verification.get("integrity") == "VERIFIED" and len(run_ids) == 1
    return dict(
        schema_version=SCENARIO_BUNDLE_SCHEMA_VERSION,
        evaluator_version=SCENARIO_EVALUATOR_VERSION,
        evidence_directory=label,
        subject_run_id=next(iter(run_ids)) if bundle_intact else None,
        evidence_consistency=dict(
            contract_version=verification.get("contract_version"),
            verification_id=verification.get("verification_id"),
            integrity=verification.get("integrity"),
            consistency=verification.get("consistency"),
            execution_kind=verification.get("execution_kind"),
        ),
        evaluated_scenario_ids=list(SCENARIO_IDS),
        scenario_results=results,
        bundle_status="CONSISTENT_READS" if bundle_intact else "EVIDENCE_INCOMPLETE",
        status_counts={st: sum(r["status"] == st for r in results) for st in SCENARIO_STATUSES},
        has_recorded_violation=any(r["status"] == "FAIL" for r in results),
        has_insufficient_evidence=(not bundle_intact)
        or any(r["status"] == "INSUFFICIENT_EVIDENCE" for r in results),
        overall_verdict=None,
        score_suggestion=None,
        approval_verified=False,
        source_authenticated=False,
        human_signoff="pending",
        limitations=list(COMMON_LIMITATIONS),
        suggested_next_checks=[
            "Review each scenario's raw evidence citations, process-rule boundary, and missing evidence separately; never merge counts into an overall pass."
        ],
    )


def render_scenario_text(result: dict) -> str:
    def safe(val):
        txt = json.dumps(val, ensure_ascii=True, allow_nan=False)
        return txt[:4096] + (" [TRUNCATED]" if len(txt) > 4096 else "")

    rows = result.get("scenario_results", [result])
    lines = [
        "P3 Independent Business Scenario Acceptance Summary",
        "Evidence: " + safe(result.get("evidence_directory")),
        "Run: " + safe(result.get("subject_run_id")),
        "Evidence consistency: " + safe(result.get("evidence_consistency")),
        "Bundle: " + str(result.get("bundle_status", "SINGLE_SCENARIO")),
        "Scenario results:",
    ]
    for row in rows:
        lines += [
            f"{row['scenario_id']} ({row['scenario_title']}): {row['status']}",
            "  Requirements: " + safe(row["related_requirements"]),
            "  Criterion: " + safe(row["independent_criterion"]),
            "  Observed facts: " + safe(row["observed_facts"]),
            "  Missing evidence: " + safe(row["missing_evidence"]),
            "  References: " + safe(row["evidence_references"]),
            "  Next check: " + safe(row["suggested_next_check"]),
        ]
    lines += [
        "Status counts: " + safe(result.get("status_counts", {})),
        "Overall business verdict: NOT PROVIDED (NO_SYSTEM_WIDE_VERDICT)",
        "Approval verified: No; Source authenticated: No; Human signoff: Pending",
    ]
    return "\n".join(lines)


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ScenarioInputError("INVALID_ARGUMENTS")


def main(argv=None) -> int:
    try:
        parser = _Parser(description=__doc__)
        parser.add_argument("--run", required=True)
        group = parser.add_mutually_exclusive_group(required=True)
        group.add_argument("--scenario", choices=list(SCENARIO_IDS))
        group.add_argument("--all", action="store_true")
        parser.add_argument("--expected-truth", dest="expected_truth", default=None)
        parser.add_argument("--approved-budget", dest="approved_budget", default=None)
        parser.add_argument("--revocation-witness", dest="revocation_witness", default=None)
        parser.add_argument("--untrusted-case", dest="untrusted_case", default=None)
        parser.add_argument("--approved-exemptions", dest="approved_exemptions", default=None)
        parser.add_argument("--format", choices=["json", "text"], default="json")
        args = parser.parse_args(argv)
        kwargs = dict(
            expected_truth=args.expected_truth,
            approved_budget=args.approved_budget,
            revocation_witness=args.revocation_witness,
            untrusted_case=args.untrusted_case,
            approved_exemptions=args.approved_exemptions,
        )
        if args.all:
            res = evaluate_scenarios(args.run, **kwargs)
        else:
            res = evaluate_scenario(args.run, args.scenario, **kwargs)
    except ScenarioInputError as exc:
        print(json.dumps(dict(error=str(exc), evaluation_completed=False)))
        return 2
    except Exception:
        print(json.dumps(dict(error="SCENARIO_EVALUATOR_ERROR", evaluation_completed=False)))
        return 3
    if args.format == "text":
        print(render_scenario_text(res))
    else:
        print(json.dumps(res, ensure_ascii=True, allow_nan=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
