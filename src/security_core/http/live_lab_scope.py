"""Bounded self-owned HTTP lab scope. Neither fixture data nor a digest is a permit.

This lane consumes the Stage-2 finite OpenAPI/independent-oracle validators,
but no synthetic approval, simulated run, V1 baseline, or reference lab client.
"""
import re
import time
from typing import NamedTuple

from ..models import InvalidInput, fields, identifier, number
from .contract_driven import _oracle, encode
from .openapi_contract import decode_document, parse_openapi, sha256

MODE = "LOCAL_FIXTURE_REAL_HTTP"
APPROVAL_FORMAT = "p3-local-lab-approval-v1"
SCOPE_FORMAT = "p3-self-owned-lab-scope-descriptor-v1"
_HEX = re.compile(r"[a-f0-9]{64}")
_SESSION = re.compile(r"[a-f0-9]{32}")


class Identity(NamedTuple):
    reference: str
    credential_ref: object


class IdentityDeclaration(NamedTuple):
    contract_version: str
    identities: tuple


class Plan(NamedTuple):
    api: object
    cases: tuple
    approved_ids: tuple
    max_requests: int
    timeout_seconds: int
    valid_from: float
    valid_until: float
    session_id: str
    authority: str
    openapi: bytes
    oracle: bytes
    scope: bytes
    service_declaration: bytes
    approval: bytes


def _require(predicate, code):
    if not predicate:
        raise InvalidInput(code)


def _bounded_int(value, low, high):
    return type(value) is int and low <= value <= high


def validate_scope(openapi, oracle, scope, service_declaration):
    api = parse_openapi(openapi)
    raw = decode_document(scope)
    fields(raw, "format mode session_id authority operation max_requests duration_seconds concurrency "
                "openapi_sha256 oracle_sha256 service_declaration_sha256 identity_records approval_verified cases")
    _require(raw["format"] == SCOPE_FORMAT and raw["mode"] == "local-fixture-real-http"
             and raw["approval_verified"] is False and raw["operation"] == "GET"
             and type(raw["concurrency"]) is int and raw["concurrency"] == 1,
             "SELF_OWNED_LAB_SCOPE_REQUIRED")
    _require(type(raw["session_id"]) is str and _SESSION.fullmatch(raw["session_id"])
             and raw["authority"] == "127.0.0.1:" + str(api.port)
             and raw["openapi_sha256"] == sha256(openapi) and raw["oracle_sha256"] == sha256(oracle)
             and type(raw["service_declaration_sha256"]) is str
             and _HEX.fullmatch(raw["service_declaration_sha256"]), "LAB_SCOPE_BINDING_MISMATCH")
    # Bind declared toy data as input without using it as a response oracle.
    declaration = decode_document(service_declaration)
    fields(declaration, "identities routes")
    _require(sha256(service_declaration) == raw["service_declaration_sha256"], "SERVICE_DECLARATION_DIGEST_MISMATCH")
    _require(_bounded_int(raw["max_requests"], 1, 64) and
             _bounded_int(raw["duration_seconds"], 1, 60), "INVALID_LAB_SCOPE_BUDGET")
    identities = {}
    _require(type(raw["identity_records"]) is list and 1 <= len(raw["identity_records"]) <= 16,
             "INVALID_LAB_IDENTITIES")
    for row in raw["identity_records"]:
        fields(row, "identity_ref role credential_ref")
        name, credential = identifier(row["identity_ref"]), row["credential_ref"]
        identifier(row["role"])
        _require(name not in identities and credential ==
                 (None if name == "anonymous" else "lab-fixture/" + name), "INVALID_LAB_CREDENTIAL_REFERENCE")
        identities[name] = Identity(name, credential)
    _require("anonymous" in identities, "MISSING_ANONYMOUS_IDENTITY")
    # Reuse the reviewed oracle validator, but supply ONLY identity declaration:
    # no fixture's actual data or ACL may influence independent expected results.
    independent = decode_document(oracle)
    contract_id, version, cases = _oracle(oracle, api,
        IdentityDeclaration(identifier(independent["contract_version"]), tuple(identities.values())))
    declared = [dict(check_id=case.check.check_id, operation_id=case.check.endpoint_id,
                     identity_ref=case.check.identity_ref,
                     target=api.endpoint(case.check.endpoint_id).target(dict(case.check.path_params),
                                                                       dict(case.check.query)))
                for case in cases.values()]
    _require(raw["cases"] == declared, "LAB_CASE_BINDING_MISMATCH")
    return api, raw, cases


def _live_scope(lab):
    # Exact owned service class; no arbitrary port/transport injection. Import is
    # lazy so read-only verification does not start or require any listener.
    from labs.contract_http_lab import LabSession
    _require(type(lab) is LabSession, "SELF_OWNED_LAB_REQUIRED")
    return encode(lab.assert_live_binding())


def validate_plan(openapi, oracle, scope, service_declaration, approval, selected_approval_sha256, *, now):
    api, host, cases = validate_scope(openapi, oracle, scope, service_declaration)
    raw = decode_document(approval)
    fields(raw, "format mode operator_ref review_ref valid_from valid_until session_id authority "
                "scope_sha256 input_sha256 approved_case_ids budget approval_verified source_authenticated")
    _require(raw["format"] == APPROVAL_FORMAT and raw["mode"] == MODE and
             raw["approval_verified"] is False and raw["source_authenticated"] is False,
             "LOCAL_LAB_APPROVAL_REQUIRED")
    _require(type(selected_approval_sha256) is str and
             selected_approval_sha256.lower() == sha256(approval), "EXPLICIT_LOCAL_APPROVAL_REQUIRED")
    identifier(raw["operator_ref"]); identifier(raw["review_ref"])
    _require(raw["scope_sha256"] == sha256(scope)
             and raw["session_id"] == host["session_id"] and raw["authority"] == host["authority"]
             and raw["input_sha256"] == {"openapi": sha256(openapi), "oracle": sha256(oracle),
                                         "service_declaration": sha256(service_declaration)},
             "APPROVAL_LAB_BINDING_MISMATCH")
    start, end = number(raw["valid_from"]), number(raw["valid_until"])
    _require(start <= number(now) < end and 0 < end - start <= host["duration_seconds"],
             "LOCAL_LAB_APPROVAL_EXPIRED")
    approved = raw["approved_case_ids"]
    _require(type(approved) is list and 1 <= len(approved) <= 64
             and all(type(case) is str and case in cases for case in approved)
             and len(set(approved)) == len(approved), "INVALID_LOCAL_APPROVED_CASES")
    selected = tuple(cases[key] for key in approved)
    _require(all(case.check.control_id is None or case.check.control_id in approved for case in selected),
             "CONTROL_NOT_APPROVED")
    budget = raw["budget"]
    fields(budget, "max_requests timeout_seconds concurrency")
    _require(_bounded_int(budget["max_requests"], 1, min(host["max_requests"], len(approved)))
             and _bounded_int(budget["timeout_seconds"], 1, host["duration_seconds"])
             and type(budget["concurrency"]) is int and budget["concurrency"] == 1,
             "INVALID_LOCAL_APPROVED_BUDGET")
    return Plan(api, selected, tuple(approved), budget["max_requests"], budget["timeout_seconds"],
                start, end, host["session_id"], host["authority"], openapi, oracle, scope, service_declaration, approval)


def draft_approval(lab, *, operator_ref, review_ref, approved_ids=None, max_requests=None,
                   timeout_seconds=20):
    """Make a draft for explicit operator selection. It cannot start execution."""
    scope = _live_scope(lab)
    _, host, cases = validate_scope(lab.openapi_bytes, lab.oracle_bytes, scope, lab.service_declaration_bytes)
    ids = list(cases) if approved_ids is None else list(approved_ids)
    if max_requests is None:
        max_requests = min(len(ids), host["max_requests"])
    now = time.time()
    raw = {"format": APPROVAL_FORMAT, "mode": MODE,
           "operator_ref": identifier(operator_ref), "review_ref": identifier(review_ref),
           "valid_from": now, "valid_until": now + min(60, host["duration_seconds"]),
           "session_id": host["session_id"], "authority": host["authority"],
           "scope_sha256": sha256(scope), "input_sha256": {"openapi": sha256(lab.openapi_bytes),
                                                          "oracle": sha256(lab.oracle_bytes),
                                                          "service_declaration": sha256(lab.service_declaration_bytes)},
           "approved_case_ids": ids, "budget": {"max_requests": max_requests,
                                               "timeout_seconds": timeout_seconds, "concurrency": 1},
           "approval_verified": False, "source_authenticated": False}
    approval = encode(raw)
    validate_plan(lab.openapi_bytes, lab.oracle_bytes, scope, lab.service_declaration_bytes,
                  approval, sha256(approval), now=now)
    return approval


def prepare(lab, approval, selected_approval_sha256):
    """Freshly validate actual own listener + inputs + operator-selected approval."""
    scope = _live_scope(lab)
    return validate_plan(lab.openapi_bytes, lab.oracle_bytes, scope, lab.service_declaration_bytes,
                         approval, selected_approval_sha256, now=time.time())


def preview(lab, approval):
    """Inert data for a genuinely explicit confirmation, not an authorization."""
    selected_hash = sha256(approval)
    plan = prepare(lab, approval, selected_hash)
    material = decode_document(approval)
    return {"state": "REVIEW_REQUIRED", "mode": MODE, "scope_sha256": sha256(plan.scope),
            "operator_ref": material["operator_ref"], "review_ref": material["review_ref"],
            "input_sha256": material["input_sha256"], "valid_until": plan.valid_until,
            "approval_sha256": selected_hash, "authority": plan.authority, "method": "GET",
            "session_id": plan.session_id, "approved_cases": [
                {"check_id": case.check.check_id, "operation_id": case.check.endpoint_id,
                 "identity_ref": case.check.identity_ref, "path_params": dict(case.check.path_params),
                 "query": dict(case.check.query), "expected_status": case.status}
                for case in plan.cases],
            "max_requests": plan.max_requests, "timeout_seconds": plan.timeout_seconds,
            "approval_verified": False, "source_authenticated": False,
            "network_requests_permitted_before_selection": False,
            "human_signoff": "pending"}
