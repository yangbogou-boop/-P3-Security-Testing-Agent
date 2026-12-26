"""Self-check runner and read-only verifier for a distinct lab evidence format.

This is not the Security Testing Agent's production delivery/evaluator format.
The independent oracle comes from frozen fixture material, not the service code.
"""
from pathlib import Path
from uuid import uuid4
import re

from .lab import SCENARIOS, build_target, digest, json_bytes, open_lab, strict_read

_FIXTURES = Path(__file__).parent / "fixtures"
_FORMAT = "p3-local-http-lab-evidence-v1"
_MODE = "LOCAL_FIXTURE_REAL_HTTP"
_FIELDS = ("openapi.json", "oracle.json", "scope.json", "observations.json",
           "server_witness.json", "diagnostics.json")
_MAX_FILE = 131072
_LIMITATIONS = [
    "Self-owned synthetic loopback fixture only; no external target or real credentials.",
    "Server witness and reference client ran in the same host process; no independent OS proof.",
    "Hashes bind bytes but do not authenticate source or grant approval.",
    "Fixture conformity is not a product safety verdict or teacher approval.",
]


def compare_observation(row, observation):
    expected = row["expected_fields"]
    projection = {}
    exact = False
    try:
        body = strict_read(observation.body)
        if type(body) is dict:
            # Never persist unexpected field names or values. Matched values are
            # known public synthetic constants, all pinned by the oracle.
            projection = {key: value for key, value in expected.items()
                          if key in row["evidence_fields"] and body.get(key) == value}
            exact = body == expected and all(type(value) is str for value in body.values())
    except (UnicodeError, ValueError):
        pass
    verdict = ("MATCH" if observation.status == row["expected_status"] and exact and
               observation.content_type == "application/json" and
               observation.body == json_bytes(expected) else "MISMATCH")
    return {"check_id": row["check_id"], "observed_status": observation.status,
            "response_sha256": digest(observation.body), "response_bytes": len(observation.body),
            "content_type": ("application/json" if observation.content_type == "application/json" else "OTHER"),
            "elapsed_ms": observation.elapsed_ms, "matched_projection": projection,
            "result": verdict}


def _save(directory, name, data):
    # Create-only. Never overwrite an older execution record.
    with (directory / name).open("xb") as handle:
        handle.write(data)
    return digest(data)


def _read(directory, name):
    path = directory / name
    if not path.is_file() or path.stat().st_size > _MAX_FILE:
        raise ValueError("INVALID_EVIDENCE_FILE")
    return path.read_bytes()


def run_scenario(scenario, directory):
    directory = Path(directory)
    directory.mkdir(parents=False, exist_ok=False)
    file_hashes = {}
    observations = []
    with open_lab(scenario) as lab:
        for filename, contents in (
                ("openapi.json", lab.openapi_bytes), ("oracle.json", lab.oracle_bytes),
                ("scope.json", json_bytes(lab.scope_descriptor))):
            file_hashes[filename] = _save(directory, filename, contents)
        rows = strict_read(lab.oracle_bytes)["cases"]
        for row in rows:
            try:
                observation = lab.request_case(row["check_id"])
                observations.append(compare_observation(row, observation))
            except (OSError, ValueError, RuntimeError) as exc:
                # No sensitive details, no retry. Later cases are not executed.
                observations.append({"check_id": row["check_id"], "result": "INCOMPLETE",
                                     "error_type": type(exc).__name__})
                break
    for name, obj in (
            ("observations.json", observations), ("server_witness.json", list(lab.witness)),
            ("diagnostics.json", lab.diagnostics)):
        file_hashes[name] = _save(directory, name, json_bytes(obj))
    manifest = {"format": _FORMAT, "mode": _MODE, "scenario": scenario,
                "files_sha256": file_hashes, "approval_verified": False,
                "source_authenticated": False, "product_overall_verdict": None,
                "limitations": _LIMITATIONS}
    _save(directory, "manifest.json", json_bytes(manifest))
    return verify_run(directory)


def _require(condition, code):
    if not condition:
        raise ValueError(code)


def _controls(rows):
    by_id = {row["check_id"]: row for row in rows}
    _require(len(by_id) == len(rows), "DUPLICATE_CASE")
    for row in rows:
        _require(set(row["evidence_fields"]) == set(row["expected_fields"]),
                 "LAB_REQUIRES_FULL_SAFE_SYNTHETIC_PROJECTION")
        _require(all(type(value) is str for value in row["expected_fields"].values()),
                 "INVALID_SYNTHETIC_FIELDS")
        if row["expected"] == "ALLOW":
            _require(row["expected_status"] == 200 and row["control_id"] is None,
                     "INVALID_POSITIVE_ORACLE")
        else:
            control = by_id.get(row["control_id"])
            _require(row["expected"] == "DENY" and row["expected_status"] in (401, 403)
                     and control is not None and control["expected"] == "ALLOW"
                     and control["identity_ref"] != row["identity_ref"]
                     and all(row[field] == control[field] for field in
                             ("operation_id", "path_params", "query")), "INVALID_DENY_CONTROL")


def verify_run(directory):
    """Recompute findings from the byte-bound files; refuse precomputed PASS.

    For a failure/incomplete case, return nonpassing rather than claim safety.
    No network, credentials, service or controller are invoked by this verifier.
    """
    directory = Path(directory)
    manifest = strict_read(_read(directory, "manifest.json"))
    scenario = manifest["scenario"]
    _require(manifest["format"] == _FORMAT and manifest["mode"] == _MODE and
             scenario in SCENARIOS and manifest["approval_verified"] is False and
             manifest["source_authenticated"] is False and manifest["product_overall_verdict"] is None,
             "INVALID_LAB_MANIFEST")
    _require(set(manifest["files_sha256"]) == set(_FIELDS), "INVALID_MANIFEST_FILE_SET")
    raw = {name: _read(directory, name) for name in _FIELDS}
    _require(all(digest(content) == manifest["files_sha256"][name] for name, content in raw.items()),
             "EVIDENCE_HASH_MISMATCH")
    # Check pinned independently authored oracle and materialized API shape.
    expected_oracle = (_FIXTURES / (scenario + ".oracle.json")).read_bytes()
    _require(raw["oracle.json"] == expected_oracle, "ORACLE_DRIFT")
    oracle = strict_read(raw["oracle.json"])
    _require(oracle["format"] == "p3-independent-oracle-v1"
             and oracle["contract_id"] == "lab-" + scenario, "INVALID_ORACLE")
    rows = oracle["cases"]
    _controls(rows)
    scope = strict_read(raw["scope.json"])
    authority = scope["authority"]
    bind = re.fullmatch(r"127\.0\.0\.1:([1-9][0-9]{0,4})", authority)
    _require(bind is not None and int(bind[1]) <= 65535, "INVALID_BIND")
    template = strict_read((_FIXTURES / (scenario + ".openapi.template.json")).read_bytes())
    template["servers"] = [{"url": "http://" + authority}]
    _require(raw["openapi.json"] == json_bytes(template), "OPENAPI_DRIFT")
    _require(scope["format"] == "p3-self-owned-lab-scope-descriptor-v1"
             and scope["mode"] == "local-fixture-real-http" and scope["approval_verified"] is False
             and scope["operation"] == "GET" and scope["concurrency"] == 1
             and scope["openapi_sha256"] == digest(raw["openapi.json"])
             and scope["oracle_sha256"] == digest(raw["oracle.json"]), "INVALID_SCOPE_DESCRIPTOR")
    cases = [{"check_id": row["check_id"], "operation_id": row["operation_id"],
              "identity_ref": row["identity_ref"], "target": build_target(template, row)}
             for row in rows]
    _require(scope["cases"] == cases and scope["max_requests"] == len(rows), "SCOPE_DRIFT")
    observations = strict_read(raw["observations.json"])
    witness = strict_read(raw["server_witness.json"])
    diagnostics = strict_read(raw["diagnostics.json"])
    _require(type(observations) is list and len(observations) <= len(rows) and
             type(witness) is list and len(witness) <= len(rows), "INVALID_RECORD_COUNTS")
    _require(diagnostics["closed"] is True and diagnostics["bind"] == authority and
             diagnostics["session_id"] == scope["session_id"] and
             diagnostics["application_dispatches"] == len(witness) and
             type(diagnostics["client_attempts"]) is int and
             0 <= diagnostics["client_attempts"] <= scope["max_requests"] and
             type(diagnostics["wire_requests"]) is int and
             0 <= diagnostics["wire_requests"] <= scope["max_requests"] and
             len(witness) <= diagnostics["wire_requests"], "INVALID_DIAGNOSTICS")
    per_case = []
    for index, (row, case) in enumerate(zip(rows, cases)):
        outcome = "INCOMPLETE"
        if index < len(observations):
            item = observations[index]
            _require(item["check_id"] == row["check_id"], "CASE_ORDER_MISMATCH")
            if item["result"] != "INCOMPLETE":
                expected_body = json_bytes(row["expected_fields"])
                expected_witness = {"sequence": index + 1,
                                    "operation_id": case["operation_id"], "target": case["target"],
                                    "identity_ref": case["identity_ref"], "status": item["observed_status"],
                                    "response_sha256": item["response_sha256"]}
                witness_ok = index < len(witness) and witness[index] == expected_witness
                response_ok = (item["observed_status"] == row["expected_status"] and
                               item["matched_projection"] == row["expected_fields"] and
                               item["content_type"] == "application/json" and
                               item["response_bytes"] == len(expected_body) and
                               item["response_sha256"] == digest(expected_body))
                outcome = "MATCH" if witness_ok and response_ok else "MISMATCH"
                _require(item["result"] == outcome, "REPORTED_RESULT_NOT_REPRODUCIBLE")
        existing = {"check_id": row["check_id"], "expected": row["expected"],
                    "fixture_conformance": outcome}
        per_case.append(existing)
    # Do not claim a denial matched its business policy if its positive control
    # was not observed as a match within this exact run.
    outcomes = {row["check_id"]: row["fixture_conformance"] for row in per_case}
    for row, finding in zip(rows, per_case):
        if row["expected"] == "DENY" and finding["fixture_conformance"] == "MATCH":
            if outcomes[row["control_id"]] != "MATCH":
                finding["fixture_conformance"] = "INCOMPLETE_CONTROL"
    matches = sum(row["fixture_conformance"] == "MATCH" for row in per_case)
    closed_counts = (len(observations) == len(witness) == len(rows) ==
                     diagnostics["wire_requests"] == diagnostics["client_attempts"] and
                     diagnostics["guard_rejections"] == diagnostics["rejected_after_budget"] == 0)
    status = "FIXTURE_CONFORMS" if matches == len(rows) and closed_counts else "FIXTURE_NONPASS_OR_INCOMPLETE"
    return {"scenario": scenario, "mode": _MODE, "status": status, "matched": matches,
            "total": len(rows), "held_out": scenario == "museum", "per_case": per_case,
            "actual_application_dispatches": len(witness), "actual_wire_requests": diagnostics["wire_requests"],
            "wire_requests_observed_at_handler": diagnostics["wire_requests"],
            "reference_client_attempts": diagnostics["client_attempts"],
            "reference_responses_received": sum(row["result"] != "INCOMPLETE" for row in observations),
            "product_overall_verdict": None, "approval_verified": False,
            "source_authenticated": False, "limitations": _LIMITATIONS}


def run(output, scenario="all"):
    output = Path(output)
    output.mkdir(parents=False, exist_ok=False)
    selected = SCENARIOS if scenario == "all" else (scenario,)
    results = [run_scenario(name, output / name) for name in selected]
    summary = {"format": "p3-local-http-lab-selfcheck-summary-v1",
               "run_id": "lab-" + uuid4().hex, "scenario_results": results,
               "product_overall_verdict": None, "approval_verified": False}
    _save(output, "selfcheck_summary.json", json_bytes(summary))
    return summary
