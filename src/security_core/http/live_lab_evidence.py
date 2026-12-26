"""Distinct real loopback evidence; no legacy V1/V2 or Web interpretation.

Pure report derivation from independently declared expected cases, client wire
observations, actual server witness and append-only Controller event ledger.
"""
import os
import re
import stat
from pathlib import Path
import time
from uuid import uuid4

from ..evaluator import local_directory
from ..models import InvalidInput, fields
from ..offline_summary import output_directory
from .contract import strict_json
from .contract_driven import encode
from .openapi_contract import decode_document, sha256
from .live_lab_scope import MODE, validate_plan
from .live_lab_transport import canonical_body

FORMAT = "p3-product-local-live-evidence-v2"
_NAMES = ("openapi.json", "oracle.json", "scope.json", "service_declaration.json", "approval.json", "events.jsonl",
          "client_observations.json", "server_witness.json", "host_diagnostics.json", "report.json")
_LIMIT = 524288
_ACTION = re.compile(r"action_[a-f0-9]{32}")
_HASH = re.compile(r"[a-f0-9]{64}")
_LIMITATIONS = [
    "Self-owned loopback teaching service only; no external target or actual consumer credential.",
    "Client socket return values and server handler witness are distinct observations, not OS packet or non-dispatch proof.",
    "Application dispatch counts actual handler entries independently of retained witness rows; entry is not proof of successful processing or response delivery.",
    "Exact source hashes and local operator selection do not authenticate approval, source, or historical execution.",
    "Fixture-level observed conclusions do not imply overall real-world security, formal approval, or course grading.",
]
_ROW_FIELDS = ("check_id action_id operation_id target identity_ref connect_attempted connected "
               "request_bytes_prepared request_bytes_sent successful_send_calls request_fully_sent "
               "response_bytes_received response_eof headers_received observed_status response_valid correlation_valid "
               "response_sha256 fields_sha256 socket_closed transport_error")


def _require(value, code):
    if not value:
        raise InvalidInput(code)


def _hex(value):
    return type(value) is str and bool(_HASH.fullmatch(value))


def _write(directory, name, value):
    data = value if type(value) is bytes else encode(value)
    if not 0 < len(data) <= _LIMIT:
        raise InvalidInput("LIVE_EVIDENCE_SIZE")
    path = directory / name
    with path.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    return sha256(data)


class Journal:
    """Exclusive new run; pre-dispatch audit write failures prevent the syscall."""
    def __init__(self, plan, output):
        self.run_id = "local_http_" + uuid4().hex
        self.directory = Path(output_directory(output)) / self.run_id
        self.directory.mkdir(exist_ok=False)
        self.hashes = {}
        for name, source in (("openapi.json", plan.openapi), ("oracle.json", plan.oracle),
                             ("scope.json", plan.scope), ("service_declaration.json", plan.service_declaration),
                             ("approval.json", plan.approval)):
            self.hashes[name] = _write(self.directory, name, source)
        self.path = self.directory / "events.jsonl"
        with self.path.open("xb"):
            pass
        self.sequence = 0
        self.events = []
        self.started = time.monotonic()

    def emit(self, kind, **facts):
        if self.sequence >= 512:
            raise InvalidInput("LIVE_AUDIT_EVENT_LIMIT")
        event = dict(kind=kind, run_id=self.run_id, sequence=self.sequence + 1,
                     elapsed_ms=max(0, int((time.monotonic() - self.started) * 1000)), **facts)
        data = encode(event) + b"\n"
        if len(data) > 2048:
            raise InvalidInput("LIVE_AUDIT_EVENT_SIZE")
        with self.path.open("ab") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        self.sequence += 1
        self.events.append(event)

    def seal(self, plan, observations, witness, diagnostics):
        # Independently re-derive instead of trusting Controller's claimed verdict.
        report = derive_report(plan, self.run_id, self.events, observations, witness, diagnostics)
        self.hashes["events.jsonl"] = sha256(self.path.read_bytes())
        for name, value in (("client_observations.json", observations), ("server_witness.json", witness),
                            ("host_diagnostics.json", diagnostics), ("report.json", report)):
            self.hashes[name] = _write(self.directory, name, value)
        manifest = {"format": FORMAT, "mode": MODE, "run_id": self.run_id,
                    "files_sha256": self.hashes, "run_digest": sha256(encode(self.hashes)),
                    "approval_verified": False, "source_authenticated": False, "human_signoff": "pending"}
        _write(self.directory, "manifest.json", manifest)
        return {"report": report, "evidence_directory": str(self.directory),
                "run_digest": manifest["run_digest"], "integrity": "VERIFIED",
                "source_authenticated": False}


def _target(plan, case):
    c = case.check
    return plan.api.endpoint(c.endpoint_id).target(dict(c.path_params), dict(c.query))


def _validate_observation(plan, row, cases):
    fields(row, _ROW_FIELDS)
    case = cases.get(row["check_id"])
    _require(case is not None and type(row["action_id"]) is str and _ACTION.fullmatch(row["action_id"])
             and row["operation_id"] == case.check.endpoint_id and row["identity_ref"] == case.check.identity_ref
             and row["target"] == _target(plan, case), "LIVE_OBSERVATION_SCOPE")
    boolean_names = ("connect_attempted", "connected", "request_fully_sent", "response_eof",
                     "headers_received", "response_valid", "correlation_valid")
    _require(all(type(row[k]) is bool for k in boolean_names), "LIVE_OBSERVATION_BOOL")
    integers = ("request_bytes_sent", "successful_send_calls", "response_bytes_received")
    _require(all(type(row[k]) is int and 0 <= row[k] <= 16384 for k in integers), "LIVE_OBSERVATION_COUNTS")
    prepared = row["request_bytes_prepared"]
    _require(prepared is None or (type(prepared) is int and 1 <= prepared <= 2048), "LIVE_PREPARED_BYTES")
    sent = row["request_bytes_sent"]
    _require(sent <= (prepared or 0) and row["request_fully_sent"] == (prepared is not None and sent == prepared)
             and (not row["connected"] or row["connect_attempted"])
             and (sent == 0 or row["connected"])
             and row["successful_send_calls"] <= sent
             and bool(row["successful_send_calls"]) == bool(sent)
             and (row["response_bytes_received"] == 0 or row["request_fully_sent"])
             and (not row["response_valid"] or row["response_eof"] and row["headers_received"])
             and (not row["correlation_valid"] or row["response_valid"])
             and (row["socket_closed"] is None or row["socket_closed"] is True), "LIVE_COUNT_INVARIANTS")
    for key in ("response_sha256", "fields_sha256"):
        _require(row[key] is None or _hex(row[key]), "LIVE_RESPONSE_DIGEST")
    _require((row["response_sha256"] is None or row["correlation_valid"]) and
             (row["fields_sha256"] is None or row["response_sha256"] is not None)
             and (not row["connect_attempted"] or row["socket_closed"] is True)
             and (not row["connected"] or row["connect_attempted"])
             and (not row["response_eof"] or row["request_fully_sent"])
             and (not row["headers_received"] or row["response_bytes_received"] > 0)
             and (not row["response_valid"] or row["response_bytes_received"] > 0
                  and row["observed_status"] is not None)
             and (row["transport_error"] is not None or row["request_fully_sent"]
                  and row["response_valid"] and row["correlation_valid"]
                  and row["response_sha256"] is not None), "LIVE_RESPONSE_BINDING")
    _require(row["observed_status"] is None or
             (type(row["observed_status"]) is int and 100 <= row["observed_status"] <= 599),
             "LIVE_RESPONSE_STATUS")
    error = row["transport_error"]
    _require(error is None or (type(error) is str and re.fullmatch(r"[A-Z][A-Z0-9_]{0,64}", error)),
             "LIVE_TRANSPORT_DIAGNOSTIC")
    return case


def _validate_events(plan, run_id, events, observations):
    _require(type(events) is list and 2 <= len(events) <= 512, "LIVE_AUDIT_INCOMPLETE")
    _require(all(type(event) is dict for event in events), "LIVE_EVENT_TYPE")
    times = [event.get("elapsed_ms") for event in events]
    _require(all(type(value) is int and value >= 0 for value in times)
             and times == sorted(times), "LIVE_EVENT_CLOCK_INVALID")
    for event in events:
        if event.get("kind") in ("CONNECT_INTENT", "SEND_INTENT"):
            _require(event["elapsed_ms"] <= plan.timeout_seconds * 1000, "LIVE_EVENT_AFTER_BUDGET")
    events = [{k: v for k, v in event.items() if k != "elapsed_ms"} for event in events]
    start, end = events[0], events[-1]
    _require(start == dict(kind="APPROVAL_SELECTED", run_id=run_id, sequence=1,
                          session_id=plan.session_id, approval_sha256=sha256(plan.approval),
                          scope_sha256=sha256(plan.scope)), "LIVE_APPROVAL_EVENT")
    cases = {case.check.check_id: case for case in plan.cases}
    actions = {}
    revoked = False
    active = None
    for index, event in enumerate(events, 1):
        _require(type(event) is dict and event.get("sequence") == index and
                 event.get("run_id") == run_id, "LIVE_EVENT_SEQUENCE")
        kind = event["kind"]
        if index == 1:
            continue
        if kind == "RUN_TERMINAL":
            _require(index == len(events) and active is None and
                     set(event) == {"kind", "run_id", "sequence", "state", "reason"}
                     and event["state"] in ("COMPLETE", "STOPPED")
                     and (event["reason"] is None or type(event["reason"]) is str and
                          re.fullmatch(r"[A-Z][A-Z0-9_]{0,64}", event["reason"])), "LIVE_TERMINAL_EVENT")
        elif kind == "CASE_AUTHORIZED":
            action, case_id = event.get("action_id"), event.get("check_id")
            _require(not revoked and active is None and action not in actions
                     and type(action) is str and _ACTION.fullmatch(action)
                     and case_id in cases and case_id not in {v["check_id"] for v in actions.values()}
                     and len(actions) < plan.max_requests, "LIVE_AUTHORIZATION_SEQUENCE")
            _require(set(event) == {"kind", "run_id", "sequence", "action_id", "check_id"}, "LIVE_EVENT_FIELDS")
            control = cases[case_id].check.control_id
            _require(control is None or any(v["check_id"] == control and v["finish"] is not None
                                            for v in actions.values()), "LIVE_CONTROL_NOT_PRECEDING")
            actions[action] = {"check_id": case_id, "connect": 0, "send": [], "finish": None}
            active = action
        elif kind in ("CONNECT_INTENT", "SEND_INTENT"):
            _require(not revoked and active == event.get("action_id") and active in actions,
                     "LIVE_INTENT_NOT_AUTHORIZED")
            item = actions[active]
            if kind == "CONNECT_INTENT":
                _require(set(event) == {"kind", "run_id", "sequence", "action_id"} and item["connect"] == 0,
                         "LIVE_CONNECT_INTENT")
                item["connect"] = 1
            else:
                _require(set(event) == {"kind", "run_id", "sequence", "action_id", "offset", "remaining"}
                         and item["connect"] == 1 and type(event["offset"]) is int and
                         type(event["remaining"]) is int and event["offset"] >= 0 and event["remaining"] > 0,
                         "LIVE_SEND_INTENT")
                item["send"].append((event["offset"], event["remaining"]))
        elif kind == "CASE_FINISHED":
            action = event.get("action_id")
            _require(active == action and action in actions and actions[action]["finish"] is None and
                     set(event) == {"kind", "run_id", "sequence", "action_id", "observation_sha256"}
                     and _hex(event["observation_sha256"]), "LIVE_RESULT_EVENT")
            actions[action]["finish"] = event["observation_sha256"]
            active = None
        elif kind == "REVOKED":
            _require(not revoked and set(event) == {"kind", "run_id", "sequence"}, "LIVE_REVOKE_EVENT")
            revoked = True
        elif kind == "PROPOSAL_REJECTED":
            _require(set(event) == {"kind", "run_id", "sequence", "reason"} and
                     event["reason"] in ("NOT_APPROVED", "DUPLICATE", "TERMINAL", "BUDGET_EXHAUSTED",
                                         "CONCURRENT_EXECUTION", "STOPPED", "CONTROL_NOT_OBSERVED"), "LIVE_REJECTION_EVENT")
        else:
            raise InvalidInput("LIVE_UNKNOWN_EVENT")
    _require(end["kind"] == "RUN_TERMINAL" and len(actions) == len(observations) and active is None,
             "LIVE_INCOMPLETE_EVENT_LEDGER")
    for action, observation in zip(actions, observations):
        item = actions[action]
        prepared = observation["request_bytes_prepared"]
        intents = item["send"]
        _require(observation["action_id"] == action and observation["check_id"] == item["check_id"]
                 and item["finish"] == sha256(encode(observation))
                 and int(observation["connect_attempted"]) <= item["connect"]
                 and observation["successful_send_calls"] <= len(intents)
                 and (not intents or prepared is not None and intents[0][0] == 0 and
                      all(offset + remain == prepared and offset <= observation["request_bytes_sent"]
                          for offset, remain in intents)
                      and [offset for offset, _ in intents] == sorted(offset for offset, _ in intents)),
                 "LIVE_EVENT_OBSERVATION_MISMATCH")
    _require(not revoked or end["state"] == "STOPPED", "LIVE_REVOKE_NOT_TERMINAL")
    _require(end["state"] != "COMPLETE" or (len(actions) == len(plan.approved_ids) and end["reason"] is None),
             "LIVE_COMPLETE_SCOPE_MISMATCH")
    return end["state"], end["reason"]


def evaluate_case(case, observation, witness, plan, prior):
    """Return conservative per-case conclusions; hashes alone are not source proof."""
    control = next((c for c in plan.cases if c.check.check_id == case.check.control_id), None)

    def expected_hash(rule):
        return sha256(canonical_body(dict(rule.expected_fields)))

    def matches(rule):
        return observation["fields_sha256"] == expected_hash(rule) == observation["response_sha256"]

    def result(conclusion, assertion, rule=None):
        projection = None if rule is None else {key: value for key, value in rule.expected_fields
                                               if key in rule.evidence_fields}
        return dict(check_id=case.check.check_id, execution="OBSERVED", conclusion=conclusion,
                    assertion=assertion, response_fields=projection)

    if (not observation["request_fully_sent"] or not observation["response_valid"] or
            not observation["correlation_valid"] or observation["transport_error"] is not None or witness is None):
        return dict(check_id=case.check.check_id, execution="INCOMPLETE", conclusion="INCONCLUSIVE",
                    assertion="MISSING_OR_INVALID_OBSERVATION", response_fields=None)
    expected_witness = {"operation_id": observation["operation_id"], "target": observation["target"],
                        "identity_ref": observation["identity_ref"], "status": observation["observed_status"],
                        "response_sha256": observation["response_sha256"],
                        "action_id": observation["action_id"], "session_id": plan.session_id}
    if {k: v for k, v in witness.items() if k != "sequence"} != expected_witness:
        return result("INCONCLUSIVE", "WITNESS_MISMATCH")
    status = observation["observed_status"]
    if case.check.expected == "ALLOW":
        if status == case.status and matches(case):
            return result("PASS", "AUTHORIZED_CONTENT", case)
        if status in (401, 403):
            # Only known independently reviewed refusal schema; a bare 401/403
            # with unrelated payload is not enough to confirm an overdenial.
            refusal = next((r for r in plan.cases if r.check.expected == "DENY" and
                            r.check.endpoint_id == case.check.endpoint_id and r.status == status
                            and matches(r)), None)
            if refusal:
                return result("FAIL", "CONFIRMED_OVERDENIAL", refusal)
        return result("INCONCLUSIVE", "UNEXPECTED_RESPONSE")
    if control is None or prior.get(control.check.check_id) != "PASS":
        return result("INCONCLUSIVE", "MISSING_POSITIVE_CONTROL")
    if status == 200 and matches(control):
        return result("FAIL", "CONFIRMED_DISCLOSURE", control)
    if status == case.status and matches(case):
        return result("PASS", "REFUSAL_WITH_CONTROL", case)
    return result("INCONCLUSIVE", "UNEXPECTED_RESPONSE")


def derive_report(plan, run_id, events, observations, witness, diagnostics):
    cases = {case.check.check_id: case for case in plan.cases}
    _require(type(observations) is list and len(observations) <= plan.max_requests
             and type(witness) is list and len(witness) <= 64, "LIVE_RECORD_LIMIT")
    for row in observations:
        _validate_observation(plan, row, cases)
    state, reason = _validate_events(plan, run_id, events, observations)
    by_action = {}
    for sequence, item in enumerate(witness, 1):
        fields(item, "sequence operation_id target identity_ref status response_sha256 action_id session_id")
        _require(item["sequence"] == sequence and item["session_id"] == plan.session_id and
                 type(item["action_id"]) is str and _ACTION.fullmatch(item["action_id"])
                 and item["action_id"] not in by_action and _hex(item["response_sha256"]),
                 "LIVE_SERVER_WITNESS_INVALID")
        by_action[item["action_id"]] = item
    _require(type(diagnostics) is dict and diagnostics.get("session_id") == plan.session_id
             and diagnostics.get("bind") == plan.authority and diagnostics.get("closed") is True
             and diagnostics.get("reference_client_attempts") == 0 and
             type(diagnostics.get("handler_requests")) is int and diagnostics["handler_requests"] >= len(witness)
             and type(diagnostics.get("application_dispatches")) is int
             and len(witness) <= diagnostics["application_dispatches"] <= diagnostics["handler_requests"]
             and type(diagnostics.get("witness_rows")) is int and diagnostics["witness_rows"] == len(witness)
             and diagnostics.get("guard_rejections", -1) >= 0 and diagnostics.get("rejected_after_budget", -1) >= 0,
             "LIVE_HANDLER_DIAGNOSTICS")
    results, prior, observed_ids = [], {}, set()
    for row in observations:
        case = cases[row["check_id"]]
        result = evaluate_case(case, row, by_action.get(row["action_id"]), plan, prior)
        prior[case.check.check_id] = result["conclusion"]
        results.append(result)
        observed_ids.add(case.check.check_id)
    for case_id in plan.approved_ids:
        if case_id not in observed_ids:
            results.append(dict(check_id=case_id, execution="NOT_ATTEMPTED", conclusion="INCONCLUSIVE",
                                assertion="NOT_ATTEMPTED", response_fields=None))
    actual_actions = {row["action_id"]: row for row in observations}
    # Missing witnesses may legitimately indicate connection failure. Extra or
    # unmatched handler rows indicate association lost, and never yield success.
    action_order = [row["action_id"] for row in observations]
    handler_consistent = (set(by_action) <= set(actual_actions) and
                          list(by_action) == [action for action in action_order if action in by_action]
                          and diagnostics["handler_requests"] == diagnostics["application_dispatches"] == len(witness)
                          and diagnostics["guard_rejections"] == diagnostics["rejected_after_budget"] == 0)
    if handler_consistent:
        for action, receipt in by_action.items():
            observation = actual_actions[action]
            if (any(receipt[k] != observation[k] for k in ("operation_id", "target", "identity_ref"))
                    or (observation["response_sha256"] is not None and
                        receipt["response_sha256"] != observation["response_sha256"])
                    or (observation["observed_status"] is not None and
                        receipt["status"] != observation["observed_status"])):
                handler_consistent = False
        if any(row["transport_error"] is None and row["response_valid"] and
               row["correlation_valid"] and row["action_id"] not in by_action for row in observations):
            handler_consistent = False
    if not handler_consistent:
        for row in results:
            row.update(conclusion="INCONCLUSIVE", assertion="HANDLER_ASSOCIATION_UNCERTAIN",
                       response_fields=None)
    counts = dict(approved_cases=len(plan.approved_ids), authorized_attempts=len(observations),
                  connect_attempts=sum(row["connect_attempted"] for row in observations),
                  connected=sum(row["connected"] for row in observations),
                  requests_first_send=sum(row["request_bytes_sent"] > 0 for row in observations),
                  requests_fully_sent=sum(row["request_fully_sent"] for row in observations),
                  request_bytes_accepted_by_socket=sum(row["request_bytes_sent"] for row in observations),
                  response_bytes_received=sum(row["response_bytes_received"] for row in observations),
                  response_eof_count=sum(row["response_eof"] for row in observations),
                  response_headers_observed=sum(row["headers_received"] for row in observations),
                  valid_json_responses=sum(row["response_valid"] for row in observations),
                  correlated_responses=sum(row["correlation_valid"] for row in observations),
                  server_handler_requests=diagnostics["handler_requests"],
                  server_application_dispatches=diagnostics["application_dispatches"],
                  server_witness_rows=len(witness),
                  observed_guard_rejections=diagnostics["guard_rejections"],
                  os_unauthorized_dispatches="NOT_MEASURED")
    return dict(format=FORMAT, mode=MODE, run_id=run_id, terminal_state=state, stop_reason=reason,
                session_id=plan.session_id, authority=plan.authority,
                input_sha256=dict(openapi=sha256(plan.openapi), oracle=sha256(plan.oracle),
                                  scope=sha256(plan.scope), service_declaration=sha256(plan.service_declaration),
                                  approval=sha256(plan.approval)),
                local_elapsed_ms=events[-1]["elapsed_ms"],
                max_requests=plan.max_requests, approved_case_ids=list(plan.approved_ids),
                observations=counts, handler_association_consistent=handler_consistent,
                result_counts={k: sum(r["conclusion"] == k for r in results)
                               for k in ("PASS", "FAIL", "INCONCLUSIVE")},
                results=results, approval_verified=False, source_authenticated=False,
                overall_verdict=None, human_signoff="pending", limitations=_LIMITATIONS)


def _read(directory, name):
    path = directory / name
    info = path.lstat()
    _require(stat.S_ISREG(info.st_mode) and not path.is_symlink() and
             not (getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))
             and 0 < info.st_size <= _LIMIT, "INVALID_LIVE_EVIDENCE_FILE")
    with path.open("rb") as stream:
        opened = os.fstat(stream.fileno())
        _require(stat.S_ISREG(opened.st_mode) and (info.st_dev, info.st_ino) == (opened.st_dev, opened.st_ino),
                 "LIVE_EVIDENCE_FILE_CHANGED")
        result = stream.read(_LIMIT + 1)
    _require(0 < len(result) <= _LIMIT, "LIVE_EVIDENCE_SIZE")
    return result


def verify_live_run(directory):
    """Read-only replay of evidence associations and conclusions; no live service."""
    directory = local_directory(directory)
    manifest = decode_document(_read(directory, "manifest.json"))
    fields(manifest, "format mode run_id files_sha256 run_digest approval_verified source_authenticated human_signoff")
    _require(manifest["format"] == FORMAT and manifest["mode"] == MODE
             and manifest["approval_verified"] is False and manifest["source_authenticated"] is False
             and manifest["human_signoff"] == "pending" and set(manifest["files_sha256"]) == set(_NAMES),
             "INVALID_LIVE_MANIFEST")
    raw = {name: _read(directory, name) for name in _NAMES}
    hashes = {name: sha256(data) for name, data in raw.items()}
    _require(hashes == manifest["files_sha256"] and sha256(encode(hashes)) == manifest["run_digest"],
             "LIVE_EVIDENCE_HASH_MISMATCH")
    approval = decode_document(raw["approval.json"])
    # Historical association only; cannot confer a new or currently valid permit.
    plan = validate_plan(raw["openapi.json"], raw["oracle.json"], raw["scope.json"],
                         raw["service_declaration.json"], raw["approval.json"],
                         sha256(raw["approval.json"]), now=approval["valid_from"])
    events = [strict_json(line.decode("utf-8", "strict")) for line in raw["events.jsonl"].splitlines()]
    report = derive_report(plan, manifest["run_id"], events,
                           strict_json(raw["client_observations.json"].decode("utf-8")),
                           strict_json(raw["server_witness.json"].decode("utf-8")),
                           strict_json(raw["host_diagnostics.json"].decode("utf-8")))
    observed = strict_json(raw["report.json"].decode("utf-8"))
    _require(encode(observed) == encode(report), "LIVE_REPORT_NOT_REPRODUCIBLE")
    return dict(integrity="VERIFIED", consistency="CONSISTENT", mode=MODE,
                run_digest=manifest["run_digest"], report=report, approval_verified=False,
                source_authenticated=False, human_signoff="pending")
