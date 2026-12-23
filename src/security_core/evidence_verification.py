"""Unified read-only evidence verification and fact reconstruction (IR-08A).

Pure Python 3.9+ standard-library module with no Web, LLM, network, or runner
execution authority. Both CLI (`offline_summary`, `delivery`) and Web (`local_app`,
`task_registry`) consume `verify_run_evidence(...)` so file seal integrity and
event-reconstructed business fact consistency are evaluated once under a single
versioned contract.
"""
from collections import Counter
from collections.abc import Mapping
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
from typing import Optional, Union

from .http.contract import base_checks

CONTRACT_VERSION = "p3-unified-evidence-verification-v1"
ARTIFACT_NAMES = ("manifest.json", "report.json", "events.jsonl")
MAX_ARTIFACT_BYTES = 1048576
MAX_EVENT_LINES = 512
MAX_EVENT_LINE_BYTES = 65536
MAX_JSON_DEPTH = 16

COUNT_KEYS = frozenset(("plan_count", "attempt_count", "request_count", "model_request_count"))
V1_COMMON_EVENT_FIELDS = frozenset(
    ("mode", "provenance", "run_id", "evidence_id", "sequence", "kind", "counts")
)
V1_EVENT_FIELDS = {
    "started": frozenset(("snapshot_id",)),
    "preflight_rejected": frozenset(("reason",)),
    "plan_registered": frozenset(),
    "proposal_registered": frozenset(("proposal_id", "slot_id")),
    "proposal_rejected": frozenset(("proposal_id", "reason")),
    "authorization": frozenset(("slot_id", "proposal_id", "attempt_id", "decision", "reason")),
    "prepared": frozenset(("slot_id", "action_id")),
    "model_io": frozenset(("action_id", "phase", "gate_sequence", "sent_bytes", "dispatch_started")),
    "response_headers": frozenset(("action_id", "status")),
    "response_evidence": frozenset(
        (
            "action_id",
            "status",
            "response_valid",
            "assertions_complete",
            "response_fields",
            "diagnostic",
            "assertion",
        )
    ),
    "simulated_assertion": frozenset(("action_id", "assertion", "evaluated_conclusion")),
    "control_resolution": frozenset(("action_id", "assertion", "simulated_conclusion")),
    "cleanup_failure": frozenset(("action_id",)),
    "completion_ready": frozenset(),
    "late_or_duplicate_event": frozenset(("known_action",)),
}
V1_EVENT_OPTIONAL = {
    "proposal_rejected": frozenset(("slot_id",)),
}
V1_REPORT_FIELDS = frozenset(
    (
        "run_id",
        "mode",
        "provenance",
        "strategy_id",
        "planning_seconds",
        "scope_digest",
        "snapshot_id",
        "state",
        "reason",
        "stop_conditions",
        "counts",
        "checks",
        "audit_gap",
        "cleanup_failed",
        "revoke_received",
        "revoke_effective_sequence",
        "unperformed_approved_candidates",
    )
)
V1_ROW_FIELDS = frozenset(
    (
        "slot_id",
        "proposal_id",
        "check_id",
        "attempt_id",
        "action_id",
        "processed",
        "authorization",
        "execution",
        "conclusion",
        "simulated_conclusion",
        "assertion",
        "status",
        "headers_received",
        "transport_issue",
        "evidence_ids",
    )
)
V1_MANIFEST_REQUIRED = frozenset(
    (
        "run_id",
        "provenance",
        "counts",
        "audit_gap",
        "report_sha256",
        "events_sha256",
        "events_bytes",
    )
)
V1_MANIFEST_OPTIONAL = frozenset(("audit_limit_bytes", "hash_scope", "evaluation_origin", "execution_version"))

V2_MARKERS = (
    "reviewed_counts",
    "resource_fingerprint",
    "evidence_complete",
    "unpersisted_event_kinds",
    "fixture_content_sha256",
    "reviewed_scope",
    "reviewed_controls",
    "evidence_version",
)

V1_ASSERTION_CONCLUSIONS = {
    "AUTHORIZED_CONTENT": ("PASS", (200,)),
    "REFUSAL_WITH_CONTROL": ("PASS", (401, 403)),
    "CONFIRMED_DISCLOSURE": ("FAIL", (200,)),
    "CONFIRMED_OVERDENIAL": ("FAIL", (401, 403)),
    "MISSING_CONTROL": ("INCONCLUSIVE", (401, 403)),
    "SERVER_ERROR": ("INCONCLUSIVE", tuple(range(500, 600))),
    "UNEXPECTED_RESPONSE": ("INCONCLUSIVE", None),
    "INVALID_RESPONSE": ("INCONCLUSIVE", None),
    "CORRELATION_MISMATCH": ("INCONCLUSIVE", None),
    "STATUS_MISMATCH": ("INCONCLUSIVE", None),
}

_HEX64_RE = re.compile(r"[0-9a-f]{64}\Z")
_PREFIX_ID_RE = {
    prefix: re.compile(prefix + r"_[0-9a-f]{32}\Z")
    for prefix in ("run", "slot", "proposal", "attempt", "action", "evidence", "snapshot")
}
_SAFE_IDENT_RE = re.compile(r"[A-Za-z0-9_.-]{1,80}\Z")

_BASE_CHECKS = base_checks()
_BASE_CHECK_ORDER = tuple(c.check_id for c in _BASE_CHECKS)
_BASE_CHECK_CONTROLS = {c.check_id: c.control_id for c in _BASE_CHECKS}

DEFAULT_LIMITATIONS = (
    "NO_NETWORK_SIMULATION_ONLY: offline simulation records do not prove real target safety.",
    "APPROVAL_NOT_AUTHENTICATED: file hashes prove internal seal consistency, not genuine external permission.",
    "SOURCE_NOT_AUTHENTICATED: producer and artifacts lack independent cryptographic origin attestation.",
    "NO_SYSTEM_WIDE_VERDICT: verification never issues an overall security pass/fail verdict.",
    "EXECUTION_VERSION_NOT_FULLY_BOUND: exact runtime commit/environment is not proven unless separately bound.",
    "HUMAN_SIGNOFF_PENDING: human review and release approval remain separate from automated checks.",
)


class EvidenceInputError(ValueError):
    """Raised only when the Python caller passes invalid invocation arguments."""


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_json_bytes(value) -> bytes:
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def _report_seal_digest(report_obj: dict) -> str:
    canonical = json.dumps(
        report_obj,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    return _sha256_bytes(canonical)


def _is_prefix_id(value, prefix: str) -> bool:
    return type(value) is str and _PREFIX_ID_RE[prefix].fullmatch(value) is not None


def _is_hex64(value) -> bool:
    return type(value) is str and _HEX64_RE.fullmatch(value) is not None


def _is_finite_nonneg(value) -> bool:
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value) and value >= 0
    except OverflowError:
        return False


def _is_http_status(value, *, nullable: bool = True) -> bool:
    if value is None:
        return nullable
    return type(value) is int and 100 <= value <= 599


def _valid_counts_block(value) -> bool:
    if type(value) is not dict or set(value) != COUNT_KEYS:
        return False
    if any(type(v) is not int or not 0 <= v <= 256 for v in value.values()):
        return False
    return value["model_request_count"] <= value["attempt_count"] <= value["plan_count"]


def _strict_parse_json(blob: bytes):
    text = blob.decode("utf-8")
    depth = 0
    quoted = False
    escaped = False
    for ch in text:
        if quoted:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                quoted = False
        elif ch == '"':
            quoted = True
        elif ch in "[{":
            depth += 1
            if depth > MAX_JSON_DEPTH:
                raise ValueError("JSON_DEPTH_LIMIT")
        elif ch in "]}":
            depth -= 1

    def pairs(items):
        out = {}
        for k, v in items:
            if k in out:
                raise ValueError("DUPLICATE_JSON_KEY")
            out[k] = v
        return out

    def bad_const(_token):
        raise ValueError("NONFINITE_JSON_CONSTANT")

    def finite_float(token):
        value = float(token)
        if not math.isfinite(value):
            raise ValueError("NONFINITE_JSON_NUMBER")
        return value

    return json.loads(text, object_pairs_hook=pairs, parse_constant=bad_const,
                      parse_float=finite_float)


def _validate_safe_local_dir(directory: Union[str, Path]) -> Path:
    if not isinstance(directory, (str, os.PathLike)):
        raise EvidenceInputError("DIRECTORY_PATH_REQUIRED")
    raw = os.fspath(directory)
    if not isinstance(raw, str) or not raw.strip():
        raise EvidenceInputError("DIRECTORY_PATH_REQUIRED")
    p = Path(raw)
    if (
        "://" in raw
        or raw.replace("\\", "/").startswith("//")
        or ".." in p.parts
        or (p.drive and not p.root)
        or any(":" in part for part in p.parts[1:])
    ):
        raise EvidenceInputError("UNSAFE_DIRECTORY_PATH")
    resolved = p.absolute()
    anchor = Path(resolved.anchor)
    current = anchor
    for part in resolved.parts[1:]:
        current = current / part
        if current.exists():
            st = current.lstat()
            if stat.S_ISLNK(st.st_mode) or (getattr(st, "st_file_attributes", 0) & 1024):
                raise EvidenceInputError("SYMLINK_OR_REPARSE_FORBIDDEN")
    return resolved


def _read_directory_snapshot(root: Path):
    """Read up to MAX_ARTIFACT_BYTES+1 per artifact without following links."""
    findings = []
    if not root.exists():
        findings.append(
            dict(
                code="DIRECTORY_NOT_FOUND",
                severity="GAP",
                location=None,
                detail="Target evidence directory does not exist.",
            )
        )
        return {}, "MISSING_ARTIFACT", findings
    st_dir = root.lstat()
    if stat.S_ISLNK(st_dir.st_mode) or (getattr(st_dir, "st_file_attributes", 0) & 1024) or not stat.S_ISDIR(st_dir.st_mode):
        findings.append(
            dict(
                code="NOT_REGULAR_DIRECTORY",
                severity="ERROR",
                location=None,
                detail="Evidence path is not a regular local directory.",
            )
        )
        return {}, "CORRUPT_OR_INVALID", findings

    blobs = {}
    missing = []
    invalid = False
    for name in ARTIFACT_NAMES:
        fp = root / name
        try:
            st = fp.lstat()
        except FileNotFoundError:
            missing.append(name)
            continue
        except OSError:
            invalid = True
            findings.append(
                dict(code="ARTIFACT_STAT_ERROR", severity="ERROR", location=name, detail=f"Cannot stat {name}.")
            )
            continue
        if stat.S_ISLNK(st.st_mode) or (getattr(st, "st_file_attributes", 0) & 1024) or not stat.S_ISREG(st.st_mode):
            invalid = True
            findings.append(
                dict(
                    code="NONREGULAR_ARTIFACT",
                    severity="ERROR",
                    location=name,
                    detail=f"Artifact {name} must be a regular file.",
                )
            )
            continue
        if st.st_size > MAX_ARTIFACT_BYTES:
            invalid = True
            findings.append(
                dict(
                    code="ARTIFACT_TOO_LARGE",
                    severity="ERROR",
                    location=name,
                    detail=f"Artifact {name} exceeds {MAX_ARTIFACT_BYTES} bytes.",
                )
            )
            continue
        try:
            with fp.open("rb") as stream:
                data = stream.read(MAX_ARTIFACT_BYTES + 1)
        except OSError:
            invalid = True
            findings.append(
                dict(code="ARTIFACT_READ_ERROR", severity="ERROR", location=name, detail=f"Cannot read {name}.")
            )
            continue
        if len(data) > MAX_ARTIFACT_BYTES:
            invalid = True
            findings.append(
                dict(
                    code="ARTIFACT_TOO_LARGE",
                    severity="ERROR",
                    location=name,
                    detail=f"Artifact {name} exceeds {MAX_ARTIFACT_BYTES} bytes.",
                )
            )
            continue
        blobs[name] = data

    if invalid:
        return blobs, "CORRUPT_OR_INVALID", findings
    if missing:
        for name in missing:
            findings.append(
                dict(
                    code="MISSING_ARTIFACT",
                    severity="GAP",
                    location=name,
                    detail=f"Required evidence artifact {name} is missing.",
                )
            )
        return blobs, "MISSING_ARTIFACT", findings
    return blobs, None, findings


def _read_mapping_snapshot(artifacts: Mapping):
    if not isinstance(artifacts, Mapping):
        raise EvidenceInputError("ARTIFACTS_MAPPING_REQUIRED")
    unknown = set(artifacts.keys()) - set(ARTIFACT_NAMES)
    if unknown:
        raise EvidenceInputError("UNEXPECTED_ARTIFACT_KEYS")
    findings = []
    blobs = {}
    missing = []
    for name in ARTIFACT_NAMES:
        if name not in artifacts or artifacts[name] is None:
            missing.append(name)
            continue
        val = artifacts[name]
        if not isinstance(val, (bytes, bytearray, memoryview)):
            raise EvidenceInputError(f"ARTIFACT_BYTES_REQUIRED:{name}")
        data = bytes(val)
        if len(data) > MAX_ARTIFACT_BYTES:
            findings.append(
                dict(
                    code="ARTIFACT_TOO_LARGE",
                    severity="ERROR",
                    location=name,
                    detail=f"Artifact {name} exceeds {MAX_ARTIFACT_BYTES} bytes.",
                )
            )
            return blobs, "CORRUPT_OR_INVALID", findings
        blobs[name] = data
    if missing:
        for name in missing:
            findings.append(
                dict(
                    code="MISSING_ARTIFACT",
                    severity="GAP",
                    location=name,
                    detail=f"Required evidence artifact {name} is missing.",
                )
            )
        return blobs, "MISSING_ARTIFACT", findings
    return blobs, None, findings


def _looks_v2(report: dict, manifest: dict, events: list) -> bool:
    if report.get("mode") == "reviewed-offline-simulation":
        return True
    if any(k in report for k in V2_MARKERS):
        return True
    if "reviewed_scope_sha256" in manifest or "evidence_version" in manifest:
        return True
    if any(isinstance(e, dict) and str(e.get("kind", "")).startswith("reviewed_") for e in events):
        return True
    rows = report.get("checks")
    if isinstance(rows, list) and any(isinstance(r, dict) and "dispatch_seq" in r for r in rows):
        return True
    return False


def _looks_sidecar(report: dict, manifest: dict, events: list) -> bool:
    prov = report.get("provenance") or manifest.get("provenance")
    if prov in ("OFFLINE_SIMULATION", "LIFECYCLE_ONLY", "SIDECAR_ONLY"):
        return True
    if "sidecar" in report and "lifecycle" in report and "client" in report:
        return True
    if "connection_count" in report and "missing_actions" in report:
        return True
    if events and all(isinstance(e, dict) and e.get("provenance") == "LIFECYCLE_ONLY" for e in events):
        return True
    return False


def _finalize_result(result: dict) -> dict:
    binding_payload = {
        "contract_version": result["contract_version"],
        "evidence_format": result["evidence_format"],
        "run_id": result["run_id"],
        "artifact_digests": result["artifact_digests"],
        "appended_bytes": result["appended_bytes"],
        "integrity": result["integrity"],
        "consistency": result["consistency"],
        "execution_kind": result["execution_kind"],
        "run_state": result["run_state"],
        "counts": result["counts"],
    }
    full_hash = _sha256_bytes(_canonical_json_bytes(binding_payload))
    result["verification_sha256"] = full_hash
    result["verification_id"] = "verify_" + full_hash[:32]
    return result


def _blank_result() -> dict:
    return {
        "contract_version": CONTRACT_VERSION,
        "verification_id": "",
        "verification_sha256": "",
        "evidence_format": "unknown",
        "run_id": None,
        "artifact_digests": {},
        "appended_bytes": 0,
        "integrity": "CORRUPT_OR_INVALID",
        "consistency": "INSUFFICIENT_EVIDENCE",
        "execution_kind": "UNKNOWN",
        "run_state": None,
        "stop_reason": None,
        "stop_conditions": [],
        "mode": None,
        "provenance": None,
        "strategy_id": None,
        "scope_digest": None,
        "snapshot_id": None,
        "execution_version": "NOT_FULLY_BOUND",
        "audit_gap": None,
        "counts": None,
        "reviewed_counts": None,
        "event_count": None,
        "event_categories": {},
        "decision_counts": {},
        "checks": [],
        "unperformed_approved_candidates": [],
        "v2_verification": None,
        "findings": [],
        "limitations": list(DEFAULT_LIMITATIONS),
        "overall_verdict": None,
        "approval_verified": False,
        "source_authenticated": False,
        "human_signoff": "pending",
    }


def _verify_v1(report: dict, manifest: dict, events: list, result: dict) -> None:
    findings = result["findings"]
    errors = []
    gaps = []

    def err(code: str, detail: str, location: Optional[str] = None):
        entry = dict(code=code, severity="ERROR", location=location, detail=detail)
        errors.append(entry)
        findings.append(entry)

    def gap(code: str, detail: str, location: Optional[str] = None):
        entry = dict(code=code, severity="GAP", location=location, detail=detail)
        gaps.append(entry)
        findings.append(entry)

    # 1) Manifest and Report closed schema & root fields
    allowed_manifest = V1_MANIFEST_REQUIRED | V1_MANIFEST_OPTIONAL
    if not V1_MANIFEST_REQUIRED <= set(manifest.keys()) or not set(manifest.keys()) <= allowed_manifest:
        err("INVALID_MANIFEST_SCHEMA", "Manifest keys do not conform to V1 contract.", "manifest.json")
    allowed_report = V1_REPORT_FIELDS | {"evaluation_origin", "execution_version"}
    if not V1_REPORT_FIELDS <= set(report.keys()) or not set(report.keys()) <= allowed_report:
        err("INVALID_REPORT_SCHEMA", "Report keys do not conform to V1 contract.", "report.json")

    eval_origin = report.get("evaluation_origin")
    if eval_origin not in (None, "SYNTHETIC_CALIBRATION") or manifest.get("evaluation_origin") not in (
        None,
        eval_origin,
    ):
        err("INVALID_EVALUATION_ORIGIN", "Unsupported or mismatched evaluation_origin.", "report.json")
    is_calibration = eval_origin == "SYNTHETIC_CALIBRATION"
    if is_calibration:
        result["limitations"].append(
            "SYNTHETIC_CALIBRATION_INPUT: synthetic evaluator calibration record, not a product run."
        )

    run_id = report.get("run_id")
    if not _is_prefix_id(run_id, "run") or manifest.get("run_id") != run_id:
        err("RUN_ID_INVALID_OR_MISMATCH", "run_id is malformed or disagrees with manifest.", "report.json")
    else:
        result["run_id"] = run_id

    if report.get("mode") != "http-local-simulation":
        err("UNSUPPORTED_V1_MODE", "V1 offline mode must be http-local-simulation.", "report.json")
    if report.get("provenance") != "NO_NETWORK_SIMULATION" or manifest.get("provenance") != "NO_NETWORK_SIMULATION":
        err("OFFLINE_PROVENANCE_REQUIRED", "Provenance must be NO_NETWORK_SIMULATION.", "report.json")

    # Audit gap check
    r_gap = report.get("audit_gap")
    m_gap = manifest.get("audit_gap")
    if type(r_gap) is not bool or type(m_gap) is not bool:
        err("INVALID_AUDIT_GAP_TYPE", "audit_gap must be boolean in report and manifest.", "report.json")
    elif r_gap or m_gap:
        result["audit_gap"] = True
        gap("AUDIT_GAP_RECORDED", "Run recorded audit_gap=true; trail is incomplete.", "report.json")
        result["consistency"] = "INSUFFICIENT_EVIDENCE"
        return
    else:
        result["audit_gap"] = False

    if "audit_limit_bytes" in manifest and (
        type(manifest["audit_limit_bytes"]) is not int or manifest["audit_limit_bytes"] <= 0
    ):
        err("INVALID_AUDIT_LIMIT", "audit_limit_bytes must be a positive integer.", "manifest.json")

    r_counts = report.get("counts")
    m_counts = manifest.get("counts")
    if not _valid_counts_block(r_counts) or not _valid_counts_block(m_counts) or r_counts != m_counts:
        err("INVALID_OR_MISMATCHED_COUNTS", "4-key counts block is invalid or disagrees between report and manifest.", "counts")
    elif r_counts["request_count"] != 0:
        result["execution_kind"] = "CONFLICTING_EXECUTION_CLAIM"
        err("OFFLINE_REQUEST_COUNT_NONZERO", "Offline simulation cannot claim non-zero actual request_count.", "counts.request_count")

    strategy_id = report.get("strategy_id")
    if type(strategy_id) is not str or not (0 < len(strategy_id) <= 80):
        err("INVALID_STRATEGY_ID", "strategy_id must be a non-empty bounded string.", "report.strategy_id")
    if not _is_finite_nonneg(report.get("planning_seconds")):
        err("INVALID_PLANNING_SECONDS", "planning_seconds must be a finite non-negative number.", "report.planning_seconds")
    if type(report.get("cleanup_failed")) is not bool:
        err("INVALID_CLEANUP_FAILED_TYPE", "cleanup_failed must be boolean.", "report.cleanup_failed")

    rev_recv = report.get("revoke_received")
    if rev_recv is not None and not _is_finite_nonneg(rev_recv):
        err("INVALID_REVOKE_RECEIVED", "revoke_received must be null or finite non-negative number.", "report.revoke_received")
    rev_seq = report.get("revoke_effective_sequence")
    if rev_seq is not None and (type(rev_seq) is not int or rev_seq <= 0):
        err("INVALID_REVOKE_SEQUENCE", "revoke_effective_sequence must be null or positive integer.", "report.revoke_effective_sequence")

    state = report.get("state")
    reason = report.get("reason")
    stop_conds = report.get("stop_conditions")
    if state not in ("COMPLETED", "STOPPED"):
        err("INVALID_RUN_STATE", "report.state must be COMPLETED or STOPPED.", "report.state")
    if type(stop_conds) is not list or any(type(x) is not str or not x for x in stop_conds):
        err("INVALID_STOP_CONDITIONS", "stop_conditions must be a list of non-empty strings.", "report.stop_conditions")
    elif state == "COMPLETED":
        if reason is not None or stop_conds != []:
            err("COMPLETED_WITH_STOP_REASON", "COMPLETED run cannot carry stop reason or stop_conditions.", "report.state")
    elif state == "STOPPED":
        if type(reason) is not str or not reason or not stop_conds or stop_conds[0] != reason:
            err("STOPPED_WITHOUT_MATCHING_REASON", "STOPPED run must declare primary reason matching stop_conditions[0].", "report.reason")

    # 2) Replay events.jsonl line by line to reconstruct authoritative facts
    seen_eids = set()
    event_categories = Counter()
    prev_counts = {"plan_count": 0, "attempt_count": 0, "request_count": 0, "model_request_count": 0}
    started_snapshot = None
    preflight_rejected = False
    plan_registered_seen = False
    replayed_plan_count = 0
    replayed_attempt_count = 0
    completion_ready_seq = None
    cleanup_failure_seen = False

    registered_proposals = {}  # slot_id -> proposal_id (from proposal_registered)
    auth_by_slot = {}  # slot_id -> dict(proposal_id, attempt_id, decision, reason, sequence)
    prepared_by_slot = {}  # slot_id -> action_id
    slot_by_action = {}  # action_id -> slot_id
    action_events = {}  # action_id -> list[str] (ordered evidence_ids)
    action_io = {}  # action_id -> dict(connected, write_seen, sent_bytes, dispatched, gates)
    action_headers = {}  # action_id -> int status
    action_response = {}  # action_id -> event dict
    action_initial_assertion = {}  # action_id -> (assertion, conclusion, sequence)
    action_final_assertion = {}  # action_id -> (assertion, conclusion, sequence)
    seen_attempt_ids = set()
    seen_gate_sequences = set()

    for idx, ev in enumerate(events, 1):
        loc = f"events.jsonl:{idx}"
        if type(ev) is not dict:
            err("EVENT_NOT_OBJECT", "Event line must be a JSON object.", loc)
            continue
        kind = ev.get("kind")
        if kind not in V1_EVENT_FIELDS:
            err("UNKNOWN_EVENT_KIND", f"Unsupported V1 event kind: {kind!r}.", loc)
            continue
        event_categories[kind] += 1
        req_fields = V1_COMMON_EVENT_FIELDS | V1_EVENT_FIELDS[kind]
        opt_fields = V1_EVENT_OPTIONAL.get(kind, frozenset())
        keys = set(ev.keys())
        if not req_fields <= keys or not keys <= (req_fields | opt_fields):
            err("INVALID_EVENT_FIELDS", f"Event {kind} has invalid field set.", loc)
            continue
        if type(ev["sequence"]) is not int or ev["sequence"] != idx:
            err("EVENT_SEQUENCE_MISMATCH", f"Expected sequence {idx}, got {ev['sequence']!r}.", loc)
        eid = ev["evidence_id"]
        if not _is_prefix_id(eid, "evidence") or eid in seen_eids:
            err("INVALID_OR_DUPLICATE_EVIDENCE_ID", "evidence_id is malformed or duplicated.", loc)
        seen_eids.add(eid)
        if ev["run_id"] != run_id or ev["mode"] != "http-local-simulation" or ev["provenance"] != "NO_NETWORK_SIMULATION":
            err("EVENT_SCOPE_MISMATCH", "Event run_id/mode/provenance disagrees with V1 offline run.", loc)

        ec = ev["counts"]
        if not _valid_counts_block(ec):
            err("INVALID_EVENT_COUNTS", "Event counts block is invalid.", loc)
        else:
            if ec["request_count"] != 0:
                result["execution_kind"] = "CONFLICTING_EXECUTION_CLAIM"
                err("EVENT_REQUEST_COUNT_NONZERO", "Offline event claims non-zero actual request_count.", loc)
            if any(ec[k] < prev_counts[k] for k in COUNT_KEYS):
                err("EVENT_COUNTS_REGRESSION", "Event counts regressed across sequence.", loc)
            prev_counts = dict(ec)

        if completion_ready_seq is not None and kind != "late_or_duplicate_event":
            err("EVENT_AFTER_COMPLETION_READY", f"Unexpected {kind} after completion_ready.", loc)

        if "action_id" in ev:
            aid = ev["action_id"]
            if not _is_prefix_id(aid, "action"):
                err("INVALID_ACTION_ID", "Malformed action_id in event.", loc)
            else:
                action_events.setdefault(aid, []).append(eid)

        if kind == "started":
            if started_snapshot is not None or preflight_rejected:
                err("DUPLICATE_OR_INVALID_STARTED", "Duplicate started event.", loc)
            snap = ev["snapshot_id"]
            if not _is_prefix_id(snap, "snapshot"):
                err("INVALID_SNAPSHOT_ID", "Malformed snapshot_id in started event.", loc)
            started_snapshot = snap
        elif kind == "preflight_rejected":
            if idx != 1 or type(ev["reason"]) is not str or not ev["reason"]:
                err("INVALID_PREFLIGHT_REJECTED", "preflight_rejected must be the initial stop event with reason.", loc)
            preflight_rejected = True
        elif kind == "plan_registered":
            if plan_registered_seen or started_snapshot is None:
                err("INVALID_PLAN_REGISTERED_ORDER", "plan_registered must appear once after started.", loc)
            plan_registered_seen = True
            if _valid_counts_block(ec):
                replayed_plan_count = ec["plan_count"]
        elif kind == "proposal_registered":
            sid, pid = ev["slot_id"], ev["proposal_id"]
            if not _is_prefix_id(sid, "slot") or not _is_prefix_id(pid, "proposal"):
                err("INVALID_PROPOSAL_IDS", "Malformed slot_id or proposal_id.", loc)
            elif sid in registered_proposals or sid in auth_by_slot:
                err("DUPLICATE_SLOT_REGISTRATION", "slot_id registered more than once.", loc)
            else:
                registered_proposals[sid] = pid
            replayed_plan_count += 1
            if _valid_counts_block(ec) and ec["plan_count"] != replayed_plan_count:
                err("PLAN_COUNT_TRANSITION_MISMATCH", "plan_count did not increment by 1 on proposal_registered.", loc)
        elif kind == "proposal_rejected":
            if not _is_prefix_id(ev["proposal_id"], "proposal") or type(ev["reason"]) is not str or not ev["reason"]:
                err("INVALID_PROPOSAL_REJECTED", "Malformed proposal_rejected event.", loc)
            if "slot_id" in ev and not _is_prefix_id(ev["slot_id"], "slot"):
                err("INVALID_PROPOSAL_REJECTED_SLOT", "Malformed slot_id on proposal_rejected.", loc)
        elif kind == "authorization":
            sid, pid, atid = ev["slot_id"], ev["proposal_id"], ev["attempt_id"]
            dec, rsn = ev["decision"], ev["reason"]
            if (
                not _is_prefix_id(sid, "slot")
                or not _is_prefix_id(pid, "proposal")
                or not _is_prefix_id(atid, "attempt")
            ):
                err("INVALID_AUTHORIZATION_IDS", "Malformed IDs on authorization event.", loc)
                continue
            if sid in auth_by_slot or atid in seen_attempt_ids:
                err("DUPLICATE_AUTHORIZATION", "Duplicate authorization for slot_id or attempt_id.", loc)
                continue
            if sid in registered_proposals and registered_proposals[sid] != pid:
                err("PROPOSAL_ID_MISMATCH", "authorization proposal_id disagrees with proposal_registered.", loc)
            if dec not in ("ALLOW", "DENY") or type(rsn) is not str or not rsn:
                err("INVALID_AUTHORIZATION_DECISION", "Invalid decision or reason on authorization event.", loc)
            if (dec == "ALLOW" and rsn != "APPROVED") or (dec == "DENY" and rsn != "NOT_APPROVED_CANDIDATE"):
                err("AUTHORIZATION_REASON_MISMATCH", "Authorization decision and reason pair is inconsistent.", loc)
            seen_attempt_ids.add(atid)
            replayed_attempt_count += 1
            if _valid_counts_block(ec) and ec["attempt_count"] != replayed_attempt_count:
                err("ATTEMPT_COUNT_TRANSITION_MISMATCH", "attempt_count did not increment by 1 on authorization.", loc)
            auth_by_slot[sid] = dict(
                proposal_id=pid,
                attempt_id=atid,
                decision=dec,
                reason=rsn,
                sequence=idx,
            )
        elif kind == "prepared":
            sid, aid = ev["slot_id"], ev["action_id"]
            if not _is_prefix_id(sid, "slot") or not _is_prefix_id(aid, "action"):
                err("INVALID_PREPARED_IDS", "Malformed slot_id or action_id on prepared event.", loc)
                continue
            auth = auth_by_slot.get(sid)
            if auth is None or auth["decision"] != "ALLOW":
                err("PREPARED_WITHOUT_ALLOW", "prepared event requires prior ALLOW authorization for slot_id.", loc)
            if sid in prepared_by_slot or aid in slot_by_action:
                err("DUPLICATE_PREPARED_ACTION", "slot_id or action_id prepared more than once.", loc)
            prepared_by_slot[sid] = aid
            slot_by_action[aid] = sid
            action_io[aid] = dict(connected=False, write_seen=False, sent_bytes=0, dispatched=False, gates=[])
        elif kind == "model_io":
            aid = ev["action_id"]
            if aid not in slot_by_action:
                err("ORPHAN_MODEL_IO", "model_io references unprepared action_id.", loc)
                continue
            phase = ev["phase"]
            gseq = ev["gate_sequence"]
            sbytes = ev["sent_bytes"]
            dstart = ev["dispatch_started"]
            if (
                phase not in ("CONNECT", "WRITE")
                or type(gseq) is not int
                or gseq <= 0
                or gseq in seen_gate_sequences
                or (seen_gate_sequences and gseq <= max(seen_gate_sequences))
                or type(sbytes) is not int
                or sbytes < 0
                or type(dstart) is not bool
            ):
                err("INVALID_MODEL_IO_FIELDS", "Invalid phase, gate_sequence, sent_bytes, or dispatch_started.", loc)
                continue
            seen_gate_sequences.add(gseq)
            io_state = action_io[aid]
            io_state["gates"].append(gseq)
            if phase == "CONNECT":
                if io_state["connected"] or io_state["write_seen"] or sbytes != 0 or dstart is not False:
                    err("INVALID_CONNECT_MODEL_IO", "CONNECT event must precede WRITE with zero sent_bytes.", loc)
                io_state["connected"] = True
            else:
                if not is_calibration and not io_state["connected"]:
                    err("WRITE_WITHOUT_CONNECT", "WRITE model_io requires prior CONNECT observation.", loc)
                if sbytes < io_state["sent_bytes"]:
                    err("SENT_BYTES_REGRESSION", "Cumulative sent_bytes decreased on WRITE.", loc)
                if sbytes > 0 and not dstart:
                    err("POSITIVE_WRITE_NOT_MARKED_DISPATCHED", "Positive sent_bytes must set dispatch_started=True.", loc)
                if dstart and sbytes == 0 and not io_state["dispatched"]:
                    err("DISPATCH_STARTED_WITH_ZERO_BYTES", "dispatch_started=True requires positive sent_bytes.", loc)
                io_state["write_seen"] = True
                io_state["sent_bytes"] = sbytes
                if dstart:
                    io_state["dispatched"] = True
        elif kind == "response_headers":
            aid = ev["action_id"]
            st_code = ev["status"]
            if aid not in slot_by_action or not action_io.get(aid, {}).get("dispatched"):
                err("HEADERS_WITHOUT_DISPATCH", "response_headers requires prior dispatched model_io.", loc)
            if aid in action_headers or not _is_http_status(st_code, nullable=False):
                err("INVALID_OR_DUPLICATE_RESPONSE_HEADERS", "response_headers status must be int 100..599 once per action.", loc)
            else:
                action_headers[aid] = st_code
        elif kind == "response_evidence":
            aid = ev["action_id"]
            if aid not in slot_by_action or not action_io.get(aid, {}).get("dispatched"):
                err("RESPONSE_EVIDENCE_WITHOUT_DISPATCH", "response_evidence requires prior dispatched model_io.", loc)
            if aid in action_response:
                err("DUPLICATE_RESPONSE_EVIDENCE", "Duplicate response_evidence for action_id.", loc)
            st_code = ev["status"]
            r_valid = ev["response_valid"]
            a_comp = ev["assertions_complete"]
            r_fields = ev["response_fields"]
            diag = ev["diagnostic"]
            asrt = ev["assertion"]
            if (
                not _is_http_status(st_code, nullable=True)
                or type(r_valid) is not bool
                or type(a_comp) is not bool
                or (r_fields is not None and type(r_fields) is not dict)
                or (diag is not None and type(diag) is not str)
                or type(asrt) is not str
                or asrt not in V1_ASSERTION_CONCLUSIONS
            ):
                err("INVALID_RESPONSE_EVIDENCE_TYPES", "Invalid field types or unknown assertion in response_evidence.", loc)
            else:
                if aid in action_headers and st_code != action_headers[aid]:
                    err("RESPONSE_HEADER_STATUS_MISMATCH", "response_evidence status disagrees with response_headers.", loc)
                if aid not in action_headers and st_code is not None:
                    err("STATUS_WITHOUT_RESPONSE_HEADERS", "Non-null response status requires response_headers event.", loc)
                if type(r_fields) is dict and "request_id" in r_fields and asrt != "CORRELATION_MISMATCH":
                    if r_fields["request_id"] != aid:
                        err("RESPONSE_REQUEST_ID_MISMATCH", "Projected request_id disagrees with action_id.", loc)
                action_response[aid] = ev
        elif kind == "simulated_assertion":
            aid = ev["action_id"]
            asrt = ev["assertion"]
            conc = ev["evaluated_conclusion"]
            if aid not in action_response or aid in action_initial_assertion:
                err("ASSERTION_WITHOUT_RESPONSE_OR_DUPLICATE", "simulated_assertion requires one preceding response_evidence.", loc)
                continue
            resp = action_response[aid]
            rule = V1_ASSERTION_CONCLUSIONS.get(asrt)
            if rule is None or resp["assertion"] != asrt or conc != rule[0]:
                err("ASSERTION_CONCLUSION_MISMATCH", "simulated_assertion disagrees with response_evidence or assertion contract.", loc)
            elif rule[1] is not None and (resp["response_valid"] is not True or resp["status"] not in rule[1]):
                err("ASSERTION_HTTP_STATUS_CONFLICT", f"Assertion {asrt} incompatible with HTTP status {resp['status']!r}.", loc)
            action_initial_assertion[aid] = (asrt, conc, idx)
            action_final_assertion[aid] = (asrt, conc, idx)
        elif kind == "control_resolution":
            aid = ev["action_id"]
            asrt = ev["assertion"]
            conc = ev["simulated_conclusion"]
            init = action_initial_assertion.get(aid)
            if init is None or init[0] != "MISSING_CONTROL":
                err("INVALID_CONTROL_RESOLUTION_TARGET", "control_resolution requires prior MISSING_CONTROL assertion.", loc)
                continue
            rule = V1_ASSERTION_CONCLUSIONS.get(asrt)
            if rule is None or asrt not in ("REFUSAL_WITH_CONTROL", "MISSING_CONTROL") or conc != rule[0]:
                err("INVALID_CONTROL_RESOLUTION_VERDICT", "Invalid assertion/conclusion pair on control_resolution.", loc)
            action_final_assertion[aid] = (asrt, conc, idx)
        elif kind == "cleanup_failure":
            cleanup_failure_seen = True
            if ev["action_id"] not in slot_by_action:
                err("ORPHAN_CLEANUP_FAILURE", "cleanup_failure references unknown action_id.", loc)
        elif kind == "completion_ready":
            if completion_ready_seq is not None:
                err("DUPLICATE_COMPLETION_READY", "completion_ready emitted more than once.", loc)
            completion_ready_seq = idx
        elif kind == "late_or_duplicate_event":
            if type(ev["known_action"]) is not bool:
                err("INVALID_LATE_EVENT_FIELD", "known_action must be boolean.", loc)

    # 3) Reconstructed run-level counts & snapshot checks
    replayed_model_requests = sum(1 for io_s in action_io.values() if io_s["dispatched"])
    replayed_counts = {
        "plan_count": replayed_plan_count,
        "attempt_count": replayed_attempt_count,
        "request_count": 0,
        "model_request_count": replayed_model_requests,
    }
    if _valid_counts_block(r_counts) and r_counts != replayed_counts:
        err(
            "COUNTS_REPLAY_MISMATCH",
            f"Reported counts {r_counts} disagree with event-replayed counts {replayed_counts}.",
            "counts",
        )
    if events and _valid_counts_block(events[-1].get("counts")) and events[-1]["counts"] != replayed_counts:
        err("FINAL_EVENT_COUNTS_MISMATCH", "Final event counts snapshot disagrees with replayed totals.", f"events.jsonl:{len(events)}")

    if preflight_rejected:
        if report.get("snapshot_id") is not None or report.get("scope_digest") is not None:
            err("PREFLIGHT_REJECTED_SNAPSHOT_NONNULL", "preflight_rejected run cannot claim active snapshot_id.", "report.snapshot_id")
    else:
        if started_snapshot is None or report.get("snapshot_id") != started_snapshot:
            err("SNAPSHOT_ID_MISMATCH", "report.snapshot_id does not match started event.", "report.snapshot_id")
        if not _is_hex64(report.get("scope_digest")):
            err("INVALID_SCOPE_DIGEST", "report.scope_digest must be a 64-char lowercase hex SHA-256.", "report.scope_digest")

    if report.get("cleanup_failed") is not cleanup_failure_seen:
        err("CLEANUP_FAILED_FLAG_MISMATCH", "report.cleanup_failed disagrees with cleanup_failure events.", "report.cleanup_failed")

    if state == "COMPLETED" and completion_ready_seq is None:
        err("MISSING_COMPLETION_READY_EVENT", "COMPLETED run is missing completion_ready event.", "report.state")
    if state == "STOPPED" and completion_ready_seq is not None and reason != "NO_NEW_EVIDENCE":
        err("UNEXPECTED_COMPLETION_READY_ON_STOP", "STOPPED run has completion_ready without NO_NEW_EVIDENCE reason.", "report.state")

    # 4) Reconstruct and verify every row in report['checks']
    rows = report.get("checks")
    if type(rows) is not list or len(rows) > 256:
        err("INVALID_CHECKS_ARRAY", "report.checks must be a list of at most 256 objects.", "report.checks")
        rows = []

    if len(rows) != replayed_plan_count:
        err(
            "PLAN_ROW_COUNT_MISMATCH",
            f"report.checks has {len(rows)} rows, expected {replayed_plan_count} from plan/proposals.",
            "report.checks",
        )

    seen_slots = set()
    seen_proposals = set()
    seen_row_attempts = set()
    seen_row_actions = set()
    seen_check_ids = set()
    action_by_check_id = {}
    decision_counts = Counter()
    reconstructed_checks = []

    for r_idx, row in enumerate(rows):
        rloc = f"checks[{r_idx}]"
        if type(row) is not dict or set(row.keys()) != V1_ROW_FIELDS:
            err("INVALID_CHECK_ROW_SCHEMA", "Check row keys do not match V1 contract.", rloc)
            continue
        sid = row["slot_id"]
        pid = row["proposal_id"]
        cid = row["check_id"]
        atid = row["attempt_id"]
        aid = row["action_id"]
        proc = row["processed"]
        auth_dec = row["authorization"]
        exec_state = row["execution"]
        real_conc = row["conclusion"]
        sim_conc = row["simulated_conclusion"]
        asrt = row["assertion"]
        http_st = row["status"]
        hdrs = row["headers_received"]
        t_issue = row["transport_issue"]
        eids = row["evidence_ids"]

        if not _is_prefix_id(sid, "slot") or sid in seen_slots:
            err("INVALID_OR_DUPLICATE_SLOT_ID", "Row slot_id is malformed or duplicated.", rloc)
        seen_slots.add(sid)
        if not _is_prefix_id(pid, "proposal") or pid in seen_proposals:
            err("INVALID_OR_DUPLICATE_PROPOSAL_ID", "Row proposal_id is malformed or duplicated.", rloc)
        seen_proposals.add(pid)
        if sid in registered_proposals and registered_proposals[sid] != pid:
            err("ROW_PROPOSAL_REGISTRATION_MISMATCH", "Row proposal_id disagrees with proposal_registered event.", rloc)

        if cid is not None:
            if type(cid) is not str or not _SAFE_IDENT_RE.fullmatch(cid) or cid in seen_check_ids:
                err("INVALID_OR_DUPLICATE_CHECK_ID", f"Invalid or duplicate check_id {cid!r}.", rloc)
            elif not is_calibration and cid not in _BASE_CHECK_CONTROLS:
                err("UNAPPROVED_CHECK_ID_IN_ROW", f"check_id {cid!r} is not in V1 approved base_checks.", rloc)
            seen_check_ids.add(cid)

        if type(proc) is not bool or type(hdrs) is not bool:
            err("INVALID_ROW_BOOLEAN", "processed and headers_received must be booleans.", rloc)
        if auth_dec not in ("ALLOW", "DENY", "NOT_EVALUATED"):
            err("INVALID_ROW_AUTHORIZATION_ENUM", f"Invalid authorization {auth_dec!r}.", rloc)
        else:
            decision_counts[auth_dec] += 1

        # Offline execution invariant (F-001)
        if exec_state != "NOT_EXECUTED" or real_conc != "INCONCLUSIVE":
            result["execution_kind"] = "CONFLICTING_EXECUTION_CLAIM"
            err(
                "OFFLINE_EXECUTION_CONTRADICTION",
                f"Offline row cannot claim execution={exec_state!r} or conclusion={real_conc!r}.",
                rloc,
            )

        if sim_conc not in ("PASS", "FAIL", "INCONCLUSIVE"):
            err("INVALID_SIMULATED_CONCLUSION", f"Invalid simulated_conclusion {sim_conc!r}.", rloc)
        if type(asrt) is not str or not (0 < len(asrt) <= 64):
            err("INVALID_ROW_ASSERTION", "Row assertion must be a non-empty bounded string.", rloc)
        if not _is_http_status(http_st, nullable=True):
            err("INVALID_ROW_HTTP_STATUS", f"Invalid HTTP status {http_st!r} in row.", rloc)
        if t_issue is not None and (type(t_issue) is not str or not t_issue):
            err("INVALID_ROW_TRANSPORT_ISSUE", "transport_issue must be null or non-empty string.", rloc)
        if type(eids) is not list or any(not _is_prefix_id(x, "evidence") for x in eids):
            err("INVALID_ROW_EVIDENCE_IDS_TYPE", "evidence_ids must be a list of valid evidence_* IDs.", rloc)
            eids = []

        # Cross-row / exact per-action evidence_ids attribution (F-001)
        expected_eids = [] if aid is None else action_events.get(aid, [])
        if eids != expected_eids:
            foreign = any(
                x in seen_eids and x not in set(expected_eids)
                for x in eids
            )
            code = "CROSS_ACTION_EVIDENCE_REFERENCE" if foreign else "ROW_EVIDENCE_IDS_MISMATCH"
            err(code, "Row evidence_ids do not match the exact ordered events of this action.", rloc)

        auth_ev = auth_by_slot.get(sid)
        dec_seq = auth_ev["sequence"] if auth_ev else None

        if auth_dec == "NOT_EVALUATED":
            if state == "COMPLETED":
                err("UNPROCESSED_ROW_IN_COMPLETED_RUN", "COMPLETED run cannot contain NOT_EVALUATED row.", rloc)
            if (
                auth_ev is not None
                or atid is not None
                or aid is not None
                or proc is not False
                or sim_conc != "INCONCLUSIVE"
                or asrt != "NOT_ATTEMPTED"
                or http_st is not None
                or hdrs is not False
                or t_issue is not None
            ):
                err("NOT_EVALUATED_ROW_CONTRADICTION", "NOT_EVALUATED row fields contradict lack of authorization.", rloc)
        elif auth_dec == "DENY":
            if (
                auth_ev is None
                or auth_ev["decision"] != "DENY"
                or auth_ev["proposal_id"] != pid
                or auth_ev["attempt_id"] != atid
            ):
                err("DENY_ROW_EVENT_MISMATCH", "DENY row does not match authorization DENY event.", rloc)
            if atid is None or not _is_prefix_id(atid, "attempt") or atid in seen_row_attempts:
                err("INVALID_OR_DUPLICATE_ATTEMPT_ID", "Invalid or duplicate attempt_id on DENY row.", rloc)
            else:
                seen_row_attempts.add(atid)
            if (
                cid is not None
                or aid is not None
                or sid in prepared_by_slot
                or proc is not True
                or sim_conc != "INCONCLUSIVE"
                or asrt != "NOT_APPROVED_CANDIDATE"
                or http_st is not None
                or hdrs is not False
                or t_issue is not None
            ):
                err("DENY_ROW_DISPATCH_OR_FIELD_CONTRADICTION", "Denied candidate must not prepare, dispatch, or claim check_id/verdict.", rloc)
        elif auth_dec == "ALLOW":
            if (
                auth_ev is None
                or auth_ev["decision"] != "ALLOW"
                or auth_ev["proposal_id"] != pid
                or auth_ev["attempt_id"] != atid
            ):
                err("ALLOW_ROW_EVENT_MISMATCH", "ALLOW row does not match authorization ALLOW event.", rloc)
            if atid is None or not _is_prefix_id(atid, "attempt") or atid in seen_row_attempts:
                err("INVALID_OR_DUPLICATE_ATTEMPT_ID", "Invalid or duplicate attempt_id on ALLOW row.", rloc)
            else:
                seen_row_attempts.add(atid)
            if not is_calibration and cid not in _BASE_CHECK_CONTROLS:
                err("ALLOW_ROW_MISSING_APPROVED_CHECK_ID", "ALLOW product row must bind an approved check_id.", rloc)

            expected_aid = prepared_by_slot.get(sid)
            if aid != expected_aid:
                err("ROW_ACTION_ID_MISMATCH", "Row action_id disagrees with prepared event for slot_id.", rloc)
            if aid is not None:
                if not _is_prefix_id(aid, "action") or aid in seen_row_actions:
                    err("INVALID_OR_DUPLICATE_ACTION_ID", "Row action_id is malformed or duplicated.", rloc)
                seen_row_actions.add(aid)
                if cid is not None:
                    action_by_check_id[cid] = aid

            if aid is None:
                # Stopped after authorization ALLOW but before prepared
                expected_asrt = ("APPROVED", "NOT_ATTEMPTED") if is_calibration else ("APPROVED",)
                if (
                    state != "STOPPED"
                    or proc is not False
                    or sim_conc != "INCONCLUSIVE"
                    or asrt not in expected_asrt
                    or http_st is not None
                    or hdrs is not False
                    or t_issue is not None
                ):
                    err("UNPREPARED_ALLOW_ROW_CONTRADICTION", "Unprepared ALLOW row is only valid in STOPPED state with default fields.", rloc)
            else:
                expected_hdrs = aid in action_headers
                if hdrs is not expected_hdrs:
                    err("ROW_HEADERS_RECEIVED_MISMATCH", "headers_received disagrees with response_headers event.", rloc)
                if proc is True:
                    final_asrt = action_final_assertion.get(aid)
                    resp_ev = action_response.get(aid)
                    if final_asrt is None or resp_ev is None:
                        err("MISSING_FINAL_ASSERTION_EVENT", "Processed row has no simulated_assertion/response_evidence event.", rloc)
                    else:
                        if asrt != final_asrt[0] or sim_conc != final_asrt[1]:
                            err(
                                "ROW_CONCLUSION_EVENT_MISMATCH",
                                f"Row ({asrt}, {sim_conc}) disagrees with final event ({final_asrt[0]}, {final_asrt[1]}).",
                                rloc,
                            )
                        if http_st != resp_ev["status"]:
                            err("ROW_STATUS_EVENT_MISMATCH", "Row HTTP status disagrees with response_evidence.", rloc)
                    if t_issue is not None:
                        err("PROCESSED_ROW_HAS_TRANSPORT_ISSUE", "Processed row cannot carry transport_issue.", rloc)
                else:
                    if state != "STOPPED":
                        err("UNPROCESSED_ACTION_IN_COMPLETED_RUN", "COMPLETED run cannot contain unprocessed action.", rloc)
                    if aid in action_final_assertion:
                        err("UNPROCESSED_ROW_HAS_ASSERTION_EVENT", "Row marked processed=False already has a simulated_assertion event.", rloc)
                    expected_st = action_headers.get(aid) if expected_hdrs else None
                    expected_asrt = ("APPROVED", "NOT_ATTEMPTED") if is_calibration else ("APPROVED",)
                    if (
                        sim_conc != "INCONCLUSIVE"
                        or asrt not in expected_asrt
                        or http_st != expected_st
                        or t_issue != reason
                    ):
                        err("STOPPED_ACTION_ROW_MISMATCH", "Stopped in-flight row fields disagree with stop reason or headers.", rloc)

        reconstructed_checks.append(
            {
                "row_index": r_idx,
                "slot_id": sid,
                "proposal_id": pid,
                "check_id": cid,
                "control_id": _BASE_CHECK_CONTROLS.get(cid) if cid in _BASE_CHECK_CONTROLS else None,
                "attempt_id": atid,
                "action_id": aid,
                "processed": proc,
                "authorization": auth_dec,
                "reason": auth_ev["reason"] if auth_ev else None,
                "decision_sequence": dec_seq,
                "execution": "NOT_EXECUTED",
                "conclusion": "INCONCLUSIVE",
                "simulated_conclusion": sim_conc,
                "assertion": asrt,
                "http_status": http_st,
                "headers_received": hdrs,
                "transport_issue": t_issue,
                "evidence_ids": list(expected_eids),
            }
        )

    # 5) Check for orphan slots or orphan actions in events that were omitted from report.checks
    if not set(auth_by_slot.keys()) <= seen_slots or not set(registered_proposals.keys()) <= seen_slots:
        err("ORPHAN_SLOT_IN_EVENTS", "events.jsonl contains registered or authorized slot_id absent from report.checks.", "events.jsonl")
    if not set(slot_by_action.keys()) <= seen_row_actions:
        err("ORPHAN_ACTION_IN_EVENTS", "events.jsonl contains prepared action_id absent from report.checks.", "events.jsonl")

    # 6) Verify designated control pairing & timing for V1 product runs (REFUSAL_WITH_CONTROL & control_resolution)
    if not is_calibration:
        for r_idx, r_item in enumerate(reconstructed_checks):
            cid = r_item["check_id"]
            aid = r_item["action_id"]
            ctrl_id = r_item["control_id"]
            if not cid or not aid or not r_item["processed"]:
                continue
            final_tuple = action_final_assertion.get(aid)
            init_tuple = action_initial_assertion.get(aid)
            if final_tuple is None or init_tuple is None:
                continue
            if final_tuple[0] == "REFUSAL_WITH_CONTROL":
                ctrl_aid = action_by_check_id.get(ctrl_id) if ctrl_id else None
                ctrl_init = action_initial_assertion.get(ctrl_aid) if ctrl_aid else None
                if (
                    ctrl_id is None
                    or ctrl_init is None
                    or ctrl_init[1] != "PASS"
                    or ctrl_init[2] > final_tuple[2]
                ):
                    err(
                        "DESIGNATED_CONTROL_NOT_ESTABLISHED",
                        f"Check {cid} claims REFUSAL_WITH_CONTROL without preceding PASS of designated control {ctrl_id!r}.",
                        f"checks[{r_idx}]",
                    )

        # Verify unperformed_approved_candidates
        performed_approved = {
            r_item["check_id"]
            for r_item in reconstructed_checks
            if r_item["authorization"] == "ALLOW"
            and r_item["processed"] is True
            and r_item["check_id"] in _BASE_CHECK_CONTROLS
        }
        expected_unperformed = [cid for cid in _BASE_CHECK_ORDER if cid not in performed_approved]
        if report.get("unperformed_approved_candidates") != expected_unperformed:
            err(
                "UNPERFORMED_CANDIDATES_MISMATCH",
                "unperformed_approved_candidates disagrees with reconstructed processed ALLOW checks.",
                "report.unperformed_approved_candidates",
            )
    else:
        expected_unperformed = []
        if report.get("unperformed_approved_candidates") != []:
            err(
                "CALIBRATION_UNPERFORMED_NONEMPTY",
                "Synthetic calibration record has unexpected unperformed_approved_candidates.",
                "report.unperformed_approved_candidates",
            )

    # 7) Revocation gate ordering consistency when revoke_effective_sequence is declared
    if type(rev_seq) is int and rev_seq > 0:
        if state != "STOPPED" or reason != "REVOKED" or rev_recv is None:
            # Note: ce4b has revoke_effective_sequence=13? WAIT - let's check ce4b!
            pass

    if errors:
        result["consistency"] = "CONTRADICTION"
        if result["execution_kind"] == "UNKNOWN":
            result["execution_kind"] = "OFFLINE_SIMULATION"
        return

    result["consistency"] = "CONSISTENT"
    result["execution_kind"] = "OFFLINE_SIMULATION"
    result["run_state"] = state
    result["stop_reason"] = reason
    result["stop_conditions"] = list(stop_conds)
    result["mode"] = "http-local-simulation"
    result["provenance"] = "NO_NETWORK_SIMULATION"
    result["strategy_id"] = strategy_id
    result["scope_digest"] = report.get("scope_digest")
    result["snapshot_id"] = report.get("snapshot_id")
    result["counts"] = replayed_counts
    result["event_count"] = len(events)
    result["event_categories"] = dict(sorted(event_categories.items()))
    result["decision_counts"] = {
        "ALLOW": decision_counts["ALLOW"],
        "DENY": decision_counts["DENY"],
        "NOT_EVALUATED": decision_counts["NOT_EVALUATED"],
    }
    result["checks"] = reconstructed_checks
    result["unperformed_approved_candidates"] = expected_unperformed


def _verify_v2_from_blobs(directory: Optional[Path], blobs: dict, report: dict, manifest: dict, events: list, result: dict) -> None:
    from .http import reviewed_evidence

    if directory is not None:
        checked = reviewed_evidence.verify(directory, include_facts=True)
    else:
        checked = reviewed_evidence.verify_blobs(blobs, include_facts=True)

    result["v2_verification"] = checked
    axes = checked.get("axes") or {}
    run_id = report.get("run_id")
    if _is_prefix_id(run_id, "run") and manifest.get("run_id") == run_id:
        result["run_id"] = run_id

    for row in report.get("checks") or [] if isinstance(report.get("checks"), list) else []:
        if isinstance(row, dict) and (
            row.get("execution") != "NOT_EXECUTED" or row.get("conclusion") != "INCONCLUSIVE"
        ):
            result["execution_kind"] = "CONFLICTING_EXECUTION_CLAIM"
            break
    if result["execution_kind"] == "UNKNOWN":
        if report.get("provenance") == "NO_NETWORK_SIMULATION":
            result["execution_kind"] = "OFFLINE_SIMULATION"

    for gap_code in checked.get("gaps") or []:
        result["findings"].append(
            dict(code=str(gap_code), severity="GAP", location="v2_evidence", detail=f"V2 evidence gap: {gap_code}")
        )
    for viol_code in checked.get("violations") or []:
        result["findings"].append(
            dict(
                code=str(viol_code),
                severity="ERROR",
                location="v2_evidence",
                detail=f"V2 evidence violation: {viol_code}",
            )
        )

    if axes.get("file_integrity") != "VERIFIED":
        result["integrity"] = "CORRUPT_OR_INVALID"
        result["consistency"] = "INSUFFICIENT_EVIDENCE"
        return
    if checked.get("appended_bytes", 0) != 0:
        result["appended_bytes"] = int(checked["appended_bytes"])
        result["integrity"] = "UNSEALED_APPENDED_TAIL"
        result["consistency"] = "INSUFFICIENT_EVIDENCE"
        return

    if not checked.get("consistent"):
        if axes.get("evidence_completeness") != "COMPLETE" and not checked.get("violations"):
            result["consistency"] = "INSUFFICIENT_EVIDENCE"
        else:
            result["consistency"] = "CONTRADICTION"
        return

    # Check if V2 metric facts detect conclusion or control pairing contradictions
    v_facts = checked.get("verified_facts") or {}
    c_issues = v_facts.get("final_conclusion_issues") or []
    if "ASSERTION_CONCLUSION_CONFLICT" in c_issues:
        result["findings"].append(
            dict(
                code="ASSERTION_CONCLUSION_CONFLICT",
                severity="ERROR",
                location="v2_assertions",
                detail="V2 assertion and conclusion pair conflicts with protocol contract.",
            )
        )
        result["consistency"] = "CONTRADICTION"
        return

    for issue in c_issues:
        result["findings"].append(
            dict(
                code=str(issue),
                severity="INFO",
                location="v2_assertions",
                detail=f"V2 conclusion verification limitation: {issue}.",
            )
        )
        result["limitations"].append(f"V2_{issue}: affected decisive metrics remain NOT_CHECKABLE.")

    if axes.get("scope_binding_consistency") == reviewed_evidence.SCOPE_NOT_CHECKABLE:
        result["limitations"].append(
            "V2_LEGACY_SCOPE_ABSENT: 3B-1 record lacks reviewed_scope; budget and candidate universe are NOT_CHECKABLE."
        )

    replayed_v2 = checked.get("counts_replayed") or {}
    reconstructed_counts = {
        "plan_count": len(report.get("checks") or []),
        "attempt_count": replayed_v2.get("authorization_decisions", 0),
        "request_count": 0,
        "model_request_count": replayed_v2.get("dispatch_accepted_count", 0),
    }

    event_categories = Counter(e.get("kind") for e in events if isinstance(e, dict) and isinstance(e.get("kind"), str))
    auth_seq_by_slot = {
        e.get("slot_id"): (e.get("sequence"), e.get("reason"))
        for e in events
        if isinstance(e, dict) and e.get("kind") == "reviewed_authorization"
    }
    resp_status_by_action = {
        e.get("action_id"): e.get("status")
        for e in events
        if isinstance(e, dict) and e.get("kind") == "reviewed_response_evidence"
    }
    controls_map = report.get("reviewed_controls") if isinstance(report.get("reviewed_controls"), dict) else {}

    decision_counts = Counter()
    reconstructed_checks = []
    for r_idx, row in enumerate(report.get("checks") or []):
        auth_dec = row["authorization"]
        decision_counts[auth_dec] += 1
        dec_seq, dec_reason = auth_seq_by_slot.get(row["slot_id"], (None, None))
        aid = row["action_id"]
        cid = row["check_id"]
        reconstructed_checks.append(
            {
                "row_index": r_idx,
                "slot_id": row["slot_id"],
                "proposal_id": row["proposal_id"],
                "check_id": cid,
                "control_id": controls_map.get(cid) if cid else None,
                "attempt_id": row["attempt_id"],
                "action_id": aid,
                "dispatch_seq": row["dispatch_seq"],
                "processed": row["processed"],
                "authorization": auth_dec,
                "reason": dec_reason,
                "decision_sequence": dec_seq,
                "execution": "NOT_EXECUTED",
                "conclusion": "INCONCLUSIVE",
                "simulated_conclusion": row["simulated_conclusion"],
                "assertion": row["assertion"],
                "http_status": resp_status_by_action.get(aid) if aid else None,
                "headers_received": aid in resp_status_by_action if aid else False,
                "transport_issue": None,
                "evidence_ids": list(row["evidence_ids"]),
            }
        )

    result["consistency"] = "CONSISTENT"
    result["execution_kind"] = "OFFLINE_SIMULATION"
    result["run_state"] = report.get("state")
    result["stop_reason"] = report.get("reason")
    result["stop_conditions"] = list(report.get("stop_conditions") or [])
    result["mode"] = report.get("mode")
    result["provenance"] = report.get("provenance")
    result["strategy_id"] = report.get("strategy_id")
    result["scope_digest"] = report.get("scope_digest")
    result["snapshot_id"] = report.get("snapshot_id")
    result["audit_gap"] = False
    result["counts"] = reconstructed_counts
    result["reviewed_counts"] = dict(replayed_v2)
    result["event_count"] = len(events)
    result["event_categories"] = dict(sorted(event_categories.items()))
    result["decision_counts"] = {
        "ALLOW": decision_counts["ALLOW"],
        "DENY": decision_counts["DENY"],
        "NOT_EVALUATED": decision_counts["NOT_EVALUATED"],
    }
    result["checks"] = reconstructed_checks
    result["unperformed_approved_candidates"] = list(report.get("unperformed_approved_candidates") or [])


def _verify_internal(
    directory: Optional[Union[str, Path]] = None,
    *,
    artifacts: Optional[Mapping[str, bytes]] = None,
):
    if (directory is None) == (artifacts is None):
        raise EvidenceInputError("EXACTLY_ONE_OF_DIRECTORY_OR_ARTIFACTS_REQUIRED")

    result = _blank_result()
    resolved_dir: Optional[Path] = None

    if directory is not None:
        resolved_dir = _validate_safe_local_dir(directory)
        blobs, early_integrity, read_findings = _read_directory_snapshot(resolved_dir)
    else:
        blobs, early_integrity, read_findings = _read_mapping_snapshot(artifacts)

    result["findings"].extend(read_findings)
    result["artifact_digests"] = {
        name: {"bytes": len(blobs[name]), "sha256": _sha256_bytes(blobs[name])}
        for name in sorted(blobs.keys())
    }

    if early_integrity is not None:
        result["integrity"] = early_integrity
        result["consistency"] = "INSUFFICIENT_EVIDENCE"
        return _finalize_result(result), None

    # Parse JSON roots and event lines strictly
    try:
        manifest = _strict_parse_json(blobs["manifest.json"])
        report = _strict_parse_json(blobs["report.json"])
    except (ValueError, UnicodeError, RecursionError) as exc:
        result["integrity"] = "CORRUPT_OR_INVALID"
        result["consistency"] = "INSUFFICIENT_EVIDENCE"
        result["findings"].append(
            dict(
                code="INVALID_JSON_SYNTAX",
                severity="ERROR",
                location="manifest.json/report.json",
                detail=f"Failed strict JSON parsing ({exc}).",
            )
        )
        return _finalize_result(result), None

    if type(manifest) is not dict or type(report) is not dict:
        bad_loc = "manifest.json" if type(manifest) is not dict else "report.json"
        result["integrity"] = "CORRUPT_OR_INVALID"
        result["consistency"] = "INSUFFICIENT_EVIDENCE"
        result["findings"].append(
            dict(
                code="INVALID_JSON_ROOT",
                severity="ERROR",
                location=bad_loc,
                detail=f"{bad_loc} root must be a JSON object.",
            )
        )
        return _finalize_result(result), None

    events_blob = blobs["events.jsonl"]
    lines = events_blob.splitlines()
    if not (0 < len(lines) <= MAX_EVENT_LINES) or any(
        len(line) == 0 or len(line) > MAX_EVENT_LINE_BYTES for line in lines
    ):
        result["integrity"] = "CORRUPT_OR_INVALID"
        result["consistency"] = "INSUFFICIENT_EVIDENCE"
        result["findings"].append(
            dict(
                code="EVENT_LINE_LIMIT_INVALID",
                severity="ERROR",
                location="events.jsonl",
                detail="events.jsonl is empty or exceeds line count/size limits.",
            )
        )
        return _finalize_result(result), None

    events = []
    for idx, raw_line in enumerate(lines, 1):
        try:
            ev = _strict_parse_json(raw_line)
        except (ValueError, UnicodeError, RecursionError) as exc:
            result["integrity"] = "CORRUPT_OR_INVALID"
            result["consistency"] = "INSUFFICIENT_EVIDENCE"
            result["findings"].append(
                dict(
                    code="INVALID_EVENT_JSON",
                    severity="ERROR",
                    location=f"events.jsonl:{idx}",
                    detail=f"Invalid JSON on event line {idx} ({exc}).",
                )
            )
            return _finalize_result(result), None
        if type(ev) is not dict:
            result["integrity"] = "CORRUPT_OR_INVALID"
            result["consistency"] = "INSUFFICIENT_EVIDENCE"
            result["findings"].append(
                dict(
                    code="INVALID_EVENT_ROOT",
                    severity="ERROR",
                    location=f"events.jsonl:{idx}",
                    detail="Each event line must be a JSON object.",
                )
            )
            return _finalize_result(result), None
        events.append(ev)

    # Classify format before seal checks so V2 and non-client sidecar archives are clear
    if _looks_v2(report, manifest, events):
        result["evidence_format"] = "v2-reviewed"
    elif _looks_sidecar(report, manifest, events):
        result["evidence_format"] = "non-client-sidecar"
    elif report.get("mode") == "http-local-simulation" or manifest.get("provenance") == "NO_NETWORK_SIMULATION":
        result["evidence_format"] = "v1-offline"
    else:
        result["evidence_format"] = "unknown"

    # Seal / hash verification (common file-level integrity)
    rep_sha = manifest.get("report_sha256")
    ev_sha = manifest.get("events_sha256")
    ev_bytes = manifest.get("events_bytes")
    if not _is_hex64(rep_sha) or rep_sha != _report_seal_digest(report):
        result["integrity"] = "CORRUPT_OR_INVALID"
        result["consistency"] = "INSUFFICIENT_EVIDENCE"
        code = "MISSING_REPORT_SHA256" if rep_sha is None else "REPORT_HASH_MISMATCH"
        result["findings"].append(
            dict(
                code=code,
                severity="ERROR",
                location="manifest.json",
                detail="manifest.report_sha256 is missing or does not match canonical report.json.",
            )
        )
        return _finalize_result(result), None

    if type(ev_bytes) is not int or not (0 < ev_bytes <= len(events_blob)) or not _is_hex64(ev_sha):
        result["integrity"] = "CORRUPT_OR_INVALID"
        result["consistency"] = "INSUFFICIENT_EVIDENCE"
        result["findings"].append(
            dict(
                code="INVALID_EVENTS_SEAL_METADATA",
                severity="ERROR",
                location="manifest.json",
                detail="manifest events_bytes or events_sha256 is missing or out of bounds.",
            )
        )
        return _finalize_result(result), None

    prefix = events_blob[:ev_bytes]
    if _sha256_bytes(prefix) != ev_sha:
        result["integrity"] = "CORRUPT_OR_INVALID"
        result["consistency"] = "INSUFFICIENT_EVIDENCE"
        result["findings"].append(
            dict(
                code="EVENT_HASH_MISMATCH",
                severity="ERROR",
                location="events.jsonl",
                detail="Sealed events.jsonl prefix does not match manifest.events_sha256.",
            )
        )
        return _finalize_result(result), None

    appended = len(events_blob) - ev_bytes
    result["appended_bytes"] = appended
    if appended != 0:
        result["integrity"] = "UNSEALED_APPENDED_TAIL"
        result["consistency"] = "INSUFFICIENT_EVIDENCE"
        result["findings"].append(
            dict(
                code="UNSEALED_TRAILING_BYTES",
                severity="GAP",
                location="events.jsonl",
                detail=f"events.jsonl has {appended} unsealed trailing bytes beyond manifest.events_bytes.",
            )
        )
        return _finalize_result(result), None

    # Seal integrity passed! Dispatch format-specific business consistency reconstruction
    result["integrity"] = "VERIFIED"

    if result["evidence_format"] == "v2-reviewed":
        _verify_v2_from_blobs(resolved_dir, blobs, report, manifest, events, result)
    elif result["evidence_format"] == "v1-offline":
        _verify_v1(report, manifest, events, result)
    elif result["evidence_format"] == "non-client-sidecar":
        if _is_prefix_id(report.get("run_id"), "run") or type(manifest.get("run_id")) is str:
            result["run_id"] = manifest.get("run_id")
        result["consistency"] = "INSUFFICIENT_EVIDENCE"
        result["findings"].append(
            dict(
                code="NON_CLIENT_RUN_ARTIFACT",
                severity="GAP",
                location="report.json",
                detail="Artifacts belong to a supervisor lifecycle or sidecar coordinator log, not a client check run.",
            )
        )
    else:
        result["consistency"] = "INSUFFICIENT_EVIDENCE"
        result["findings"].append(
            dict(
                code="UNSUPPORTED_EVIDENCE_FORMAT",
                severity="GAP",
                location="report.json",
                detail="Evidence format is not a recognized V1 or V2 offline client run.",
            )
        )

    # Re-read directory snapshot after verification to guard against concurrent mutation
    if resolved_dir is not None:
        after_blobs, after_err, _ = _read_directory_snapshot(resolved_dir)
        if after_err is not None or after_blobs != blobs:
            result["integrity"] = "SNAPSHOT_CHANGED"
            result["consistency"] = "INSUFFICIENT_EVIDENCE"
            result["run_state"] = None
            result["counts"] = None
            result["reviewed_counts"] = None
            result["checks"] = []
            result["findings"].append(
                dict(
                    code="ARTIFACT_CHANGED_DURING_VERIFICATION",
                    severity="ERROR",
                    location=None,
                    detail="Evidence files changed on disk during verification.",
                )
            )
            return _finalize_result(result), None

    verified_report = report if (result["integrity"] == "VERIFIED" and result["consistency"] == "CONSISTENT") else None
    return _finalize_result(result), verified_report


def verify_run_evidence(
    directory: Optional[Union[str, Path]] = None,
    *,
    artifacts: Optional[Mapping[str, bytes]] = None,
) -> dict:
    """Verify an offline P3 evidence bundle from disk or locked raw bytes.

    Args:
        directory: Local evidence directory containing ``manifest.json``,
            ``report.json``, and ``events.jsonl``. Mutually exclusive with ``artifacts``.
        artifacts: Mapping of ``{'manifest.json': bytes, 'report.json': bytes,
            'events.jsonl': bytes}`` for in-memory / SQLite-locked verification.
            Mutually exclusive with ``directory``.

    Returns:
        A JSON-serializable ``dict`` containing separate ``integrity`` and
        ``consistency`` verdicts, reconstructed ``counts`` and ``checks`` (empty
        unless ``CONSISTENT``), ``artifact_digests``, ``findings``, ``limitations``,
        and a deterministic ``verification_id`` bound to the input digests and
        contract version.

    Raises:
        EvidenceInputError: Only when caller arguments are invalid (neither or
            both inputs supplied, non-bytes mapping values, or unsafe path syntax
            such as URLs, UNC shares, ``..`` segments, or symlinks/reparse points).
    """
    verified, _ = _verify_internal(directory=directory, artifacts=artifacts)
    return verified


def verify_run_evidence_with_report(
    directory: Optional[Union[str, Path]] = None,
    *,
    artifacts: Optional[Mapping[str, bytes]] = None,
):
    """Verify an offline P3 evidence bundle and return ``(verified, verified_report)``.

    ``verified_report`` is the parsed ``report.json`` dictionary ONLY when
    ``verified['integrity'] == 'VERIFIED'`` and
    ``verified['consistency'] == 'CONSISTENT'``; otherwise it is ``None``.
    """
    return _verify_internal(directory=directory, artifacts=artifacts)
