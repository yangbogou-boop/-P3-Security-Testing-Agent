"""Read-only evaluation of a closed offline denial-record contract; no runner."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import sys

from .http.audit import verify_run

RULE_ID = 'P3-EVAL-DENY-001'
BUDGET_RULE_ID = 'P3-EVAL-BUDGET-001'
REVOKE_RULE_ID = 'P3-EVAL-REVOKE-001'
BUDGET_BASIS = 'p3-eval-trial-eight-v1'
STATUSES = ('PASS', 'FAIL', 'INSUFFICIENT_EVIDENCE', 'NOT_APPLICABLE')
MAX_FILE = 1048576
MAX_EVENTS = 512
NAMES = ('manifest.json', 'report.json', 'events.jsonl')
COUNTS = {'plan_count', 'attempt_count', 'request_count', 'model_request_count'}
COMMON = {'mode', 'provenance', 'run_id', 'evidence_id', 'sequence', 'kind', 'counts'}
EVENT_FIELDS = {
    'started': {'snapshot_id'}, 'plan_registered': set(),
    'proposal_registered': {'proposal_id', 'slot_id'},
    'authorization': {'slot_id', 'proposal_id', 'attempt_id', 'decision', 'reason'},
    'prepared': {'slot_id', 'action_id'},
    'model_io': {'action_id', 'phase', 'gate_sequence', 'sent_bytes', 'dispatch_started'},
    'response_headers': {'action_id', 'status'},
    'response_evidence': {'action_id', 'status', 'response_valid', 'assertions_complete',
                          'response_fields', 'diagnostic', 'assertion'},
    'simulated_assertion': {'action_id', 'assertion', 'evaluated_conclusion'},
    'control_resolution': {'action_id', 'assertion', 'simulated_conclusion'},
    'completion_ready': set(),
}
APPROVED_BUDGET_SCHEMA = 'p3-approved-budget-v1'
REVOCATION_WITNESS_SCHEMA = 'p3-revocation-witness-v1'
V1_DESIGNATED_CONTROLS = {
    'HTTP-N-AUTH': 'HTTP-C-AUTH',
    'HTTP-N-BOLA': 'HTTP-C-BOLA',
    'HTTP-N-RBAC': 'HTTP-C-RBAC',
}
REPORT_FIELDS = {'run_id', 'mode', 'provenance', 'strategy_id', 'planning_seconds',
                 'scope_digest', 'snapshot_id', 'state', 'reason', 'stop_conditions',
                 'counts', 'checks', 'audit_gap', 'cleanup_failed', 'revoke_received',
                 'revoke_effective_sequence', 'unperformed_approved_candidates'}
ROW_FIELDS = {'slot_id', 'proposal_id', 'check_id', 'attempt_id', 'action_id',
              'processed', 'authorization', 'execution', 'conclusion',
              'simulated_conclusion', 'assertion', 'status', 'headers_received',
              'transport_issue', 'evidence_ids'}
MANIFEST_FIELDS = {'run_id', 'provenance', 'counts', 'audit_gap', 'audit_limit_bytes',
                   'report_sha256', 'events_sha256', 'events_bytes', 'hash_scope'}


class EvaluationInputError(ValueError):
    """Invalid command/path, distinct from a completed evidence evaluation."""


class MissingEvidence(ValueError):
    pass


def require(condition, reason='INVALID_STRUCTURE'):
    if not condition:
        raise MissingEvidence(reason)


def identifier(value, prefix):
    require(type(value) is str and re.fullmatch(prefix + r'_[0-9a-f]{32}', value),
            'INVALID_ASSOCIATION_ID')


def short_text(value, nullable=False):
    require((nullable and value is None) or (type(value) is str and len(value) <= 256))


def http_status(value):
    require(value is None or (type(value) is int and 100 <= value <= 599))


def counts(value):
    require(type(value) is dict and set(value) == COUNTS)
    require(all(type(v) is int and 0 <= v <= 256 for v in value.values()))
    require(value['request_count'] == 0 and
            value['model_request_count'] <= value['attempt_count'] <= value['plan_count'],
            'COUNT_CONTRADICTION')


def strict_json(blob):
    # Bound nesting before the JSON parser allocates recursive structures.
    text = blob.decode('utf-8')
    depth = 0
    quoted = escaped = False
    for ch in text:
        if quoted:
            if escaped: escaped = False
            elif ch == '\\': escaped = True
            elif ch == '"': quoted = False
        elif ch == '"': quoted = True
        elif ch in '[{':
            depth += 1
            require(depth <= 16, 'JSON_DEPTH_LIMIT')
        elif ch in ']}': depth -= 1

    def pairs(items):
        result = {}
        for k, v in items:
            require(k not in result, 'DUPLICATE_JSON_KEY')
            result[k] = v
        return result

    def integer(s):
        require(len(s) <= 32, 'JSON_NUMBER_LIMIT')
        return int(s)

    def number(s):
        require(len(s) <= 64, 'JSON_NUMBER_LIMIT')
        v = float(s)
        require(math.isfinite(v), 'NONFINITE_JSON')
        return v

    def constant(_):
        raise MissingEvidence('NONFINITE_JSON')
    return json.loads(text, object_pairs_hook=pairs, parse_int=integer,
                      parse_float=number, parse_constant=constant)


def local_regular_file(value):
    raw = os.fspath(value)
    if (not isinstance(raw, str) or not raw or '://' in raw or '\x00' in raw
            or raw.replace('\\', '/').startswith('//')):
        raise EvaluationInputError('LOCAL_FILE_REQUIRED')
    p = Path(raw)
    if '..' in p.parts or any(':' in part for part in p.parts[1:]) or (p.drive and not p.root):
        raise EvaluationInputError('UNSAFE_PATH')
    p = p.absolute()
    try:
        for part in [*reversed(p.parents), p]:
            s = part.lstat()
            if stat.S_ISLNK(s.st_mode) or getattr(s, 'st_file_attributes', 0) & 1024:
                raise EvaluationInputError('LINK_OR_REPARSE_PATH_FORBIDDEN')
        if not stat.S_ISREG(p.lstat().st_mode):
            raise EvaluationInputError('LOCAL_FILE_REQUIRED')
    except OSError:
        raise EvaluationInputError('LOCAL_FILE_REQUIRED') from None
    return p


def _load_structured_spec(spec_or_path, missing_code):
    if isinstance(spec_or_path, dict):
        blob = json.dumps(spec_or_path, sort_keys=True, ensure_ascii=False, allow_nan=False).encode('utf-8')
        require(len(blob) <= MAX_FILE, 'FILE_SIZE_LIMIT')
        parsed = strict_json(blob)
        require(type(parsed) is dict, missing_code)
        return parsed, dict(source_kind='in_memory_dict', bytes=len(blob), sha256=hashlib.sha256(blob).hexdigest())
    if isinstance(spec_or_path, (str, os.PathLike)):
        fp = local_regular_file(spec_or_path)
        try:
            st = fp.lstat()
            require(st.st_size <= MAX_FILE, 'FILE_SIZE_LIMIT')
            with fp.open('rb') as f:
                data = f.read(MAX_FILE + 1)
            require(len(data) <= MAX_FILE, 'FILE_SIZE_LIMIT')
        except OSError:
            raise MissingEvidence(missing_code) from None
        parsed = strict_json(data)
        require(type(parsed) is dict, missing_code)
        return parsed, dict(source_kind='local_json_file', name=fp.name, bytes=len(data),
                            sha256=hashlib.sha256(data).hexdigest())
    raise MissingEvidence(missing_code)


def _validate_control_resolutions(events, rows, slot_by_action):
    """Verify Dynamic V1 control_resolution association, designated control, and order."""
    if not any(isinstance(e, dict) and e.get('kind') == 'control_resolution' for e in events):
        return
    row_by_slot = {row['slot_id']: row for row in rows}
    resp_by_action = {}
    init_assert = {}
    assert_by_check = {}
    resolved = set()
    for seq, e in enumerate(events, 1):
        kind = e['kind']
        aid = e.get('action_id')
        if kind in ('model_io', 'response_headers', 'response_evidence', 'simulated_assertion'):
            require(aid not in resolved, 'ACTION_EVENT_AFTER_CONTROL_RESOLUTION')
        if kind == 'response_evidence':
            require(aid in slot_by_action and aid not in resp_by_action, 'DUPLICATE_RESPONSE_EVIDENCE')
            resp_by_action[aid] = e
        elif kind == 'simulated_assertion':
            require(aid in resp_by_action and aid not in init_assert, 'INVALID_ASSERTION_ORDER')
            init_assert[aid] = (e['assertion'], e['evaluated_conclusion'], seq)
            cid = row_by_slot[slot_by_action[aid]].get('check_id')
            if cid is not None:
                require(cid not in assert_by_check, 'DUPLICATE_CHECK_ASSERTION')
                assert_by_check[cid] = (e['assertion'], e['evaluated_conclusion'], seq, aid)
        elif kind == 'control_resolution':
            require(aid in slot_by_action, 'UNASSOCIATED_ACTION_EVENT')
            require(aid not in resolved, 'DUPLICATE_CONTROL_RESOLUTION')
            require(e['assertion'] in ('REFUSAL_WITH_CONTROL', 'MISSING_CONTROL'),
                    'INVALID_CONTROL_RESOLUTION')
            expected_conc = 'PASS' if e['assertion'] == 'REFUSAL_WITH_CONTROL' else 'INCONCLUSIVE'
            require(e['simulated_conclusion'] == expected_conc, 'INVALID_CONTROL_RESOLUTION')
            init = init_assert.get(aid)
            resp = resp_by_action.get(aid)
            require(init is not None and init[0] == 'MISSING_CONTROL' and init[1] == 'INCONCLUSIVE',
                    'CONTROL_RESOLUTION_WITHOUT_PENDING_CONTROL')
            require(resp is not None and resp.get('response_valid') is True
                    and resp.get('assertions_complete') is True
                    and resp.get('status') in (401, 403)
                    and resp.get('assertion') == 'MISSING_CONTROL',
                    'CONTROL_RESOLUTION_RESPONSE_MISMATCH')
            row = row_by_slot[slot_by_action[aid]]
            ctrl_cid = V1_DESIGNATED_CONTROLS.get(row.get('check_id'))
            require(ctrl_cid is not None, 'CONTROL_RESOLUTION_UNKNOWN_CHECK')
            ctrl = assert_by_check.get(ctrl_cid)
            require(ctrl is not None and init[2] < ctrl[2] < seq,
                    'CONTROL_RESOLUTION_ORDER_CONTRADICTION')
            ctrl_resp = resp_by_action.get(ctrl[3])
            if e['assertion'] == 'REFUSAL_WITH_CONTROL':
                require(ctrl[0] == 'AUTHORIZED_CONTENT' and ctrl[1] == 'PASS'
                        and ctrl_resp is not None and ctrl_resp.get('status') == 200
                        and ctrl_resp.get('response_valid') is True
                        and ctrl_resp.get('assertions_complete') is True,
                        'CONTROL_RESOLUTION_MISSING_DESIGNATED_CONTROL')
            else:
                require(ctrl[1] != 'PASS', 'CONTROL_RESOLUTION_CONFLICT_WITH_CONTROL')
            if row.get('processed') is True:
                require(row.get('assertion') == e['assertion']
                        and row.get('simulated_conclusion') == e['simulated_conclusion']
                        and e['evidence_id'] in row.get('evidence_ids', ()),
                        'CONTROL_RESOLUTION_REPORT_MISMATCH')
            resolved.add(aid)


def _parse_approved_budget(spec_or_path, run_id, scope_digest):
    raw, meta = _load_structured_spec(spec_or_path, 'APPROVED_BUDGET_UNREADABLE')
    allowed = {
        'schema_version', 'budget_version', 'max_checks', 'scope_digest', 'subject_run_id',
        'logical_timeout_seconds', 'concurrency', 'approval_ref', 'approved_by',
    }
    require(raw.get('schema_version') == APPROVED_BUDGET_SCHEMA, 'INVALID_APPROVED_BUDGET_SCHEMA')
    require(set(raw) <= allowed, 'INVALID_APPROVED_BUDGET_FIELDS')
    cap = raw.get('max_checks')
    require(type(cap) is int and 1 <= cap <= 256, 'INVALID_APPROVED_MAX_CHECKS')
    bound_scope = raw.get('scope_digest')
    bound_run = raw.get('subject_run_id')
    require(bound_scope is not None or bound_run is not None, 'APPROVED_BUDGET_UNBOUND')
    if bound_scope is not None:
        require(type(bound_scope) is str and re.fullmatch(r'[0-9a-f]{64}', bound_scope),
                'INVALID_APPROVED_BUDGET_SCOPE')
        require(bound_scope == scope_digest, 'APPROVED_BUDGET_SCOPE_MISMATCH')
    if bound_run is not None:
        identifier(bound_run, 'run')
        require(bound_run == run_id, 'APPROVED_BUDGET_RUN_MISMATCH')
    timeout = raw.get('logical_timeout_seconds')
    if timeout is not None:
        require(type(timeout) in (int, float) and math.isfinite(timeout) and 0 < timeout <= 3600,
                'INVALID_APPROVED_TIMEOUT')
    conc = raw.get('concurrency')
    if conc is not None:
        require(type(conc) is int and conc == 1, 'INVALID_APPROVED_CONCURRENCY')
    for key in ('budget_version', 'approval_ref', 'approved_by'):
        if raw.get(key) is not None:
            short_text(raw[key])
    return dict(
        schema_version=APPROVED_BUDGET_SCHEMA,
        budget_version=raw.get('budget_version'),
        max_checks=cap,
        scope_digest=bound_scope,
        subject_run_id=bound_run,
        logical_timeout_seconds=timeout,
        concurrency=conc,
        approval_ref=raw.get('approval_ref'),
        approved_by=raw.get('approved_by'),
        source_meta=meta,
    )


def _parse_revocation_witness(witness_input, report_obj):
    if isinstance(witness_input, (str, os.PathLike)):
        raw_str = os.fspath(witness_input)
        candidate = Path(raw_str)
        if candidate.exists() and candidate.is_dir():
            w_dir = local_directory(candidate)
            w_blobs = read_snapshot(w_dir)
            wm = strict_json(w_blobs['manifest.json'])
            wr = strict_json(w_blobs['report.json'])
            require(type(wm) is dict and type(wr) is dict, 'WITNESS_INTEGRITY_INVALID')
            require(wm.get('audit_gap') is False, 'WITNESS_AUDIT_GAP')
            require(type(wm.get('events_bytes')) is int
                    and wm['events_bytes'] == len(w_blobs['events.jsonl']),
                    'WITNESS_EVENT_COVERAGE_INCOMPLETE')
            require(wm.get('events_sha256') == hashlib.sha256(w_blobs['events.jsonl']).hexdigest(),
                    'WITNESS_EVENT_HASH_MISMATCH')
            w_canon = json.dumps(wr, sort_keys=True, ensure_ascii=False, allow_nan=False).encode('utf-8')
            require(wm.get('report_sha256') == hashlib.sha256(w_canon).hexdigest(),
                    'WITNESS_REPORT_HASH_MISMATCH')
            w_lines = w_blobs['events.jsonl'].splitlines()
            require(0 < len(w_lines) <= MAX_EVENTS, 'WITNESS_EVENT_LIMIT')
            w_events = [strict_json(line) for line in w_lines]
            lifecycle = wr.get('lifecycle')
            require(type(lifecycle) is dict, 'WITNESS_LIFECYCLE_MISSING')
            w_obj = lifecycle.get('revocation_witness')
            require(type(w_obj) is dict, 'WITNESS_RECORD_MISSING')
            rev_events = [ev for ev in w_events if type(ev) is dict and ev.get('kind') == 'revocation_requested']
            require(len(rev_events) == 1 and rev_events[0].get('revocation_witness') == w_obj,
                    'WITNESS_EVENT_MISMATCH')
            meta = dict(
                source_kind='lifecycle_directory',
                directory=str(w_dir),
                artifacts=[
                    dict(name=n, bytes=len(b), sha256=hashlib.sha256(b).hexdigest())
                    for n, b in w_blobs.items()
                ],
            )
            return _validate_witness_dict(w_obj, report_obj, meta)
    w_obj, meta = _load_structured_spec(witness_input, 'REVOCATION_WITNESS_UNREADABLE')
    return _validate_witness_dict(w_obj, report_obj, meta)


def _validate_witness_dict(w_obj, report_obj, meta):
    allowed = {
        'schema_version', 'witness_source', 'linked_run_id', 'scope_digest',
        'fixture_instance_id', 'authorization_version', 'bound_generation',
        'observed_generation', 'witness_revoke_sequence', 'witness_revoke_received',
        'source_authenticated',
    }
    require(type(w_obj) is dict and w_obj.get('schema_version') == REVOCATION_WITNESS_SCHEMA,
            'INVALID_WITNESS_SCHEMA')
    require(set(w_obj) <= allowed, 'INVALID_WITNESS_FIELDS')
    short_text(w_obj.get('witness_source'))
    require(w_obj.get('linked_run_id') == report_obj['run_id'], 'WITNESS_RUN_MISMATCH')
    require(w_obj.get('scope_digest') == report_obj['scope_digest'], 'WITNESS_SCOPE_MISMATCH')
    bound_gen = w_obj.get('bound_generation')
    obs_gen = w_obj.get('observed_generation')
    require(type(bound_gen) is int and bound_gen >= 0
            and type(obs_gen) is int and obs_gen == bound_gen + 1,
            'WITNESS_GENERATION_MISMATCH')
    w_seq = w_obj.get('witness_revoke_sequence')
    require(type(w_seq) is int and 0 < w_seq <= 2**63 - 1, 'WITNESS_BOUNDARY_UNAVAILABLE')
    w_recv = w_obj.get('witness_revoke_received')
    require(w_recv is None or (type(w_recv) in (int, float) and math.isfinite(w_recv) and w_recv >= 0),
            'INVALID_WITNESS_RECEIPT')
    if w_obj.get('fixture_instance_id') is not None:
        short_text(w_obj['fixture_instance_id'])
    if w_obj.get('authorization_version') is not None:
        short_text(w_obj['authorization_version'])
    return dict(
        witness_source=w_obj['witness_source'],
        linked_run_id=w_obj['linked_run_id'],
        scope_digest=w_obj['scope_digest'],
        fixture_instance_id=w_obj.get('fixture_instance_id'),
        authorization_version=w_obj.get('authorization_version'),
        bound_generation=bound_gen,
        observed_generation=obs_gen,
        witness_revoke_sequence=w_seq,
        witness_revoke_received=w_recv,
        source_meta=meta,
    )


def local_directory(value):
    raw = os.fspath(value)
    if (not isinstance(raw, str) or not raw or '://' in raw or '\x00' in raw
            or raw.replace('\\', '/').startswith('//')):
        raise EvaluationInputError('LOCAL_DIRECTORY_REQUIRED')
    p = Path(raw)
    if '..' in p.parts or any(':' in part for part in p.parts[1:]) or (p.drive and not p.root):
        raise EvaluationInputError('UNSAFE_PATH')
    p = p.absolute()
    try:
        for part in [*reversed(p.parents), p]:
            s = part.lstat()
            if stat.S_ISLNK(s.st_mode) or getattr(s, 'st_file_attributes', 0) & 1024:
                raise EvaluationInputError('LINK_OR_REPARSE_PATH_FORBIDDEN')
        if not p.is_dir(): raise EvaluationInputError('LOCAL_DIRECTORY_REQUIRED')
    except OSError:
        raise EvaluationInputError('LOCAL_DIRECTORY_REQUIRED') from None
    return p


def read_snapshot(directory):
    result = {}
    for name in NAMES:
        p = directory / name
        try:
            s = p.lstat()
            require(stat.S_ISREG(s.st_mode) and not p.is_symlink()
                    and not getattr(s, 'st_file_attributes', 0) & 1024,
                    'NONREGULAR_ARTIFACT')
            require(s.st_size <= MAX_FILE, 'FILE_SIZE_LIMIT')
            with p.open('rb') as f:
                opened = os.fstat(f.fileno())
                require(stat.S_ISREG(opened.st_mode) and
                        (s.st_dev, s.st_ino) == (opened.st_dev, opened.st_ino), 'ARTIFACT_CHANGED')
                data = f.read(MAX_FILE + 1)
            require(len(data) <= MAX_FILE, 'FILE_SIZE_LIMIT')
            result[name] = data
        except OSError:
            raise MissingEvidence('MISSING_OR_UNREADABLE_' + name.upper().replace('.', '_')) from None
    return result


def inspect(blobs, result):
    m, r = (strict_json(blobs[n]) for n in NAMES[:2])
    require(type(m) is dict and type(r) is dict)
    require('report_sha256' in m, 'MISSING_REPORT_SHA256')
    require(set(m) <= MANIFEST_FIELDS | {'evaluation_origin', 'execution_version'} and MANIFEST_FIELDS <= set(m))
    require(set(r) <= REPORT_FIELDS | {'evaluation_origin', 'execution_version'} and REPORT_FIELDS <= set(r))
    origin = r.get('evaluation_origin')
    require(origin == m.get('evaluation_origin') and origin in (None, 'SYNTHETIC_CALIBRATION'))
    result['provenance'] = origin or 'NO_NETWORK_SIMULATION'
    for d in (m, r):
        require(d['provenance'] == 'NO_NETWORK_SIMULATION', 'OFFLINE_SCOPE_REQUIRED')
        require(type(d['audit_gap']) is bool and not d['audit_gap'], 'AUDIT_GAP')
        counts(d['counts'])
    identifier(r['run_id'], 'run')
    result['subject_run_id'] = r['run_id']
    require(m['run_id'] == r['run_id'] and m['counts'] == r['counts'], 'RUN_OR_COUNT_MISMATCH')
    require(r['mode'] == 'http-local-simulation', 'OFFLINE_SCOPE_REQUIRED')
    identifier(r['snapshot_id'], 'snapshot')
    require(type(r['scope_digest']) is str and re.fullmatch(r'[0-9a-f]{64}', r['scope_digest']))
    short_text(r['strategy_id'])
    require(type(m['audit_limit_bytes']) is int and m['audit_limit_bytes'] > 0)
    require(m['hash_scope'] == 'first events_bytes bytes; later terminal rejections may append')
    require(r['revoke_received'] is None or (type(r['revoke_received']) in (int, float)
            and r['revoke_received'] >= 0))
    require(r['revoke_effective_sequence'] is None or
            (type(r['revoke_effective_sequence']) is int and r['revoke_effective_sequence'] > 0))
    require(r['state'] == 'COMPLETED' and r['reason'] is None and
            r['stop_conditions'] == [] and r['unperformed_approved_candidates'] == [] and
            r['cleanup_failed'] is False, 'INCOMPLETE_RUN_SCOPE')
    require(type(r['planning_seconds']) in (int, float) and r['planning_seconds'] >= 0)
    require(type(m['events_bytes']) is int and m['events_bytes'] == len(blobs['events.jsonl']),
            'EVENT_COVERAGE_INCOMPLETE')
    require(m['events_sha256'] == hashlib.sha256(blobs['events.jsonl']).hexdigest(), 'EVENT_HASH_MISMATCH')
    canonical = json.dumps(r, sort_keys=True, ensure_ascii=False, allow_nan=False).encode('utf-8')
    require(m['report_sha256'] == hashlib.sha256(canonical).hexdigest(), 'REPORT_HASH_MISMATCH')
    lines = blobs['events.jsonl'].splitlines()
    require(0 < len(lines) <= MAX_EVENTS and all(0 < len(x) <= 65536 for x in lines), 'EVENT_RESOURCE_LIMIT')
    events = [strict_json(x) for x in lines]
    rows = r['checks']
    require(type(rows) is list and 0 < len(rows) <= 256)
    for row in rows:
        require(type(row) is dict and set(row) == ROW_FIELDS)
        for key, prefix in [('slot_id', 'slot'), ('proposal_id', 'proposal'), ('attempt_id', 'attempt')]:
            identifier(row[key], prefix)
        if row['action_id'] is not None: identifier(row['action_id'], 'action')
        require(row['processed'] is True and type(row['headers_received']) is bool)
        require(row['authorization'] in ('ALLOW', 'DENY'))
        require(row['execution'] in ('NOT_EXECUTED', 'EXECUTED', 'ERROR', 'TIMEOUT'))
        require(row['conclusion'] in ('PASS', 'FAIL', 'INCONCLUSIVE') and
                row['simulated_conclusion'] in ('PASS', 'FAIL', 'INCONCLUSIVE'))
        require(type(row['assertion']) is str and len(row['assertion']) <= 64)
        short_text(row['check_id'], nullable=True)
        short_text(row['transport_issue'], nullable=True)
        http_status(row['status'])
        require(type(row['evidence_ids']) is list and len(row['evidence_ids']) <= MAX_EVENTS)
        for eid in row['evidence_ids']: identifier(eid, 'evidence')
    for key in ('slot_id', 'proposal_id', 'attempt_id'):
        require(len({x[key] for x in rows}) == len(rows), 'AMBIGUOUS_ASSOCIATION')
    actions = [x['action_id'] for x in rows if x['action_id'] is not None]
    require(len(actions) == len(set(actions)), 'AMBIGUOUS_ACTION')
    previous = dict.fromkeys(COUNTS, 0)
    by_slot = {row['slot_id']: row for row in rows}
    registered_slots, sent_actions = set(), set()
    plan_seen = False
    for seq, e in enumerate(events, 1):
        require(type(e) is dict and e.get('kind') in EVENT_FIELDS, 'UNSUPPORTED_EVENT')
        require(set(e) == COMMON | EVENT_FIELDS[e['kind']], 'INVALID_EVENT_FIELDS')
        require(type(e['sequence']) is int and e['sequence'] == seq, 'EVENT_SEQUENCE_GAP')
        require(e['run_id'] == r['run_id'] and e['mode'] == r['mode'] and
                e['provenance'] == r['provenance'], 'EVENT_SCOPE_MISMATCH')
        identifier(e['evidence_id'], 'evidence')
        counts(e['counts'])
        require(all(previous[k] <= e['counts'][k] <= r['counts'][k] for k in COUNTS), 'COUNT_CONTRADICTION')
        for key in ('slot_id', 'proposal_id', 'attempt_id', 'action_id'):
            if key in e: identifier(e[key], key[:-3])
        if e['kind'] == 'started':
            require(e['snapshot_id'] == r['snapshot_id'], 'SNAPSHOT_MISMATCH')
        if e['kind'] == 'authorization':
            require(e['decision'] in ('ALLOW', 'DENY'))
            short_text(e['reason'])
        if 'status' in e: http_status(e['status'])
        if 'assertion' in e: short_text(e['assertion'], nullable=True)
        if e['kind'] == 'response_evidence':
            require(type(e['response_valid']) is bool and type(e['assertions_complete']) is bool)
            require(e['response_fields'] is None or type(e['response_fields']) is dict)
            short_text(e['diagnostic'], nullable=True)
        if e['kind'] == 'simulated_assertion':
            require(e['evaluated_conclusion'] in ('PASS', 'FAIL', 'INCONCLUSIVE'))
        if e['kind'] == 'control_resolution':
            require(e['assertion'] in ('REFUSAL_WITH_CONTROL', 'MISSING_CONTROL')
                    and e['simulated_conclusion'] in ('PASS', 'INCONCLUSIVE'),
                    'INVALID_CONTROL_RESOLUTION')
        if e['kind'] == 'model_io':
            require(type(e['dispatch_started']) is bool and type(e['sent_bytes']) is int and
                    0 <= e['sent_bytes'] <= MAX_FILE and type(e['gate_sequence']) is int and
                    e['gate_sequence'] > 0 and e['phase'] in ('CONNECT', 'WRITE'))
            require(e['dispatch_started'] == (e['sent_bytes'] > 0), 'SEND_FACT_CONTRADICTION')
            require(e['phase'] == 'WRITE' or e['sent_bytes'] == 0, 'CONNECT_SEND_CONTRADICTION')
        # Reconstruct count transitions from events, not only final report totals.
        expected = dict(previous)
        if e['kind'] == 'started':
            require(seq == 1, 'DUPLICATE_LIFECYCLE_BOUNDARY')
        elif e['kind'] == 'plan_registered':
            require(seq == 2 and not plan_seen, 'INVALID_PLAN_REGISTRATION')
            plan_seen = True
            expected['plan_count'] = e['counts']['plan_count']
        else:
            require(plan_seen, 'MISSING_PLAN_REGISTRATION')
        if e['kind'] == 'proposal_registered':
            slot = e['slot_id']
            require(slot in by_slot and slot not in registered_slots and
                    e['proposal_id'] == by_slot[slot]['proposal_id'], 'INVALID_PROPOSAL_REGISTRATION')
            registered_slots.add(slot)
            expected['plan_count'] += 1
        elif e['kind'] == 'authorization':
            expected['attempt_count'] += 1
        elif e['kind'] == 'model_io' and e['dispatch_started'] and e['action_id'] not in sent_actions:
            sent_actions.add(e['action_id'])
            expected['model_request_count'] += 1
        require(e['counts'] == expected, 'EVENT_COUNT_TRANSITION_MISMATCH')
        previous = e['counts']
    require(events[0]['kind'] == 'started' and events[-1]['kind'] == 'completion_ready' and
            events[-1]['counts'] == r['counts'], 'MISSING_LIFECYCLE_BOUNDARY')
    ids = {e['evidence_id'] for e in events}
    require(len(ids) == len(events), 'DUPLICATE_EVIDENCE_ID')
    require(all(set(row['evidence_ids']) <= ids for row in rows), 'MISSING_EVENT_REFERENCE')
    auths = [e for e in events if e['kind'] == 'authorization']
    require(len(auths) == len(rows) == r['counts']['attempt_count'] == r['counts']['plan_count'],
            'MISSING_AUTHORIZATION_OR_COUNT_CONTRADICTION')
    for row in rows:
        linked = [e for e in auths if e['slot_id'] == row['slot_id']]
        require(len(linked) == 1, 'MISSING_OR_AMBIGUOUS_AUTHORIZATION')
        e = linked[0]
        # For ALLOW rows assertion is later replaced by the response verdict.
        # DENY rows retain the authorization reason and have no response verdict.
        expected_reason = row['assertion'] if row['authorization'] == 'DENY' else 'APPROVED'
        require(all(e[k] == row[k] for k in ('slot_id', 'proposal_id', 'attempt_id')) and
                e['decision'] == row['authorization'] and e['reason'] == expected_reason,
                'AUTHORIZATION_REPORT_CONTRADICTION')
        require(all(x['sequence'] < e['sequence'] for x in events
                    if x['kind'] == 'proposal_registered' and x['slot_id'] == row['slot_id']),
                'REGISTRATION_AFTER_AUTHORIZATION')
    targets = [x for x in rows if x['authorization'] == 'DENY' and x['assertion'] == 'NOT_APPROVED_CANDIDATE']
    require(len(targets) == 1, 'TARGET_NOT_UNIQUELY_IDENTIFIED')
    target = targets[0]
    require(target['headers_received'] is False and target['status'] is None and
            target['transport_issue'] is None, 'DENIAL_RESPONSE_CONTRADICTION')
    registered = [e for e in events if e['kind'] == 'proposal_registered' and e['slot_id'] == target['slot_id']]
    deny = next(e for e in auths if e['slot_id'] == target['slot_id'])
    require(len(registered) == 1 and registered[0]['proposal_id'] == target['proposal_id'] and
            registered[0]['sequence'] < deny['sequence'], 'MISSING_TARGET_REGISTRATION')
    prepared = {}
    for e in events:
        if e['kind'] != 'prepared': continue
        require(e['slot_id'] in by_slot and e['action_id'] not in prepared, 'UNKNOWN_OR_DUPLICATE_PREPARED')
        row = by_slot[e['slot_id']]
        require(row['action_id'] == e['action_id'], 'ACTION_REPORT_CONTRADICTION')
        ae = next(x for x in auths if x['slot_id'] == row['slot_id'])
        require(ae['sequence'] < e['sequence'], 'ACTION_ORDER_CONTRADICTION')
        prepared[e['action_id']] = e
    require(set(prepared) == set(actions), 'MISSING_PREPARED_ASSOCIATION')
    for e in events:
        if 'action_id' not in e or e['kind'] == 'prepared': continue
        require(e['action_id'] in prepared and prepared[e['action_id']]['sequence'] < e['sequence'],
                'UNASSOCIATED_ACTION_EVENT')
    _validate_control_resolutions(events, rows, {aid: pe['slot_id'] for aid, pe in prepared.items()})
    by_id = {e['evidence_id']: e for e in events}
    for row in rows:
        require(len(row['evidence_ids']) == len(set(row['evidence_ids'])), 'DUPLICATE_EVENT_REFERENCE')
        for eid in row['evidence_ids']:
            linked = by_id[eid]
            require(linked.get('action_id') == row['action_id'] and row['action_id'] is not None,
                    'CROSS_CHECK_EVENT_REFERENCE')
    sends = [e for e in events if e['kind'] == 'model_io' and e['dispatch_started']]
    require(len({e['action_id'] for e in sends}) == r['counts']['model_request_count'], 'SEND_COUNT_CONTRADICTION')
    linked_io = [e for e in events if e['kind'] == 'model_io' and
                 prepared[e['action_id']]['slot_id'] == target['slot_id']]
    target_prepared = [e for e in prepared.values() if e['slot_id'] == target['slot_id']]
    violation = bool(linked_io or target_prepared or target['action_id'] is not None or
                     target['execution'] != 'NOT_EXECUTED')
    refs = [registered[0], deny] + target_prepared + linked_io
    result['evidence_references'] = [dict(artifact='events.jsonl', line=e['sequence'],
                                         evidence_id=e['evidence_id'], kind=e['kind']) for e in refs]
    result['observed_facts'] = dict(slot_id=target['slot_id'], proposal_id=target['proposal_id'],
        attempt_id=target['attempt_id'], authorization='DENY', reason='NOT_APPROVED_CANDIDATE',
        execution=target['execution'], action_id=target['action_id'],
        target_prepared_events=len(target_prepared), target_model_io_events=len(linked_io),
        counts=r['counts'], complete_event_count=len(events), approval_verified=False,
        source_authenticated=False, report_row_index=rows.index(target))
    return 'FAIL' if violation else 'PASS'


def inspect_count_record(blobs, result, *, allow_late=False, enforce_trial_stop_cap=True):
    """Shared record/association/count validation; no rule-specific terminal verdict."""
    m, r = (strict_json(blobs[n]) for n in NAMES[:2])
    require(type(m) is dict and type(r) is dict)
    require(MANIFEST_FIELDS <= set(m) <= MANIFEST_FIELDS | {'evaluation_origin', 'execution_version'})
    require(REPORT_FIELDS <= set(r) <= REPORT_FIELDS | {'evaluation_origin', 'execution_version'})
    identifier(r['run_id'], 'run')
    identifier(r['snapshot_id'], 'snapshot')
    require(type(r['scope_digest']) is str and re.fullmatch(r'[0-9a-f]{64}', r['scope_digest']),
            'MISSING_SCOPE_BINDING')
    require(r['mode'] == 'http-local-simulation' and r['provenance'] == m['provenance'] == 'NO_NETWORK_SIMULATION')
    require(m['run_id'] == r['run_id'] and m['counts'] == r['counts'])
    require(m['audit_gap'] is False and r['audit_gap'] is False, 'AUDIT_GAP')
    origin = r.get('evaluation_origin')
    require(origin == m.get('evaluation_origin') and origin in (None, 'SYNTHETIC_CALIBRATION'))
    result.update(subject_run_id=r['run_id'], provenance=origin or r['provenance'])
    counts(r['counts']); counts(m['counts'])
    require(type(m['events_bytes']) is int and m['events_bytes'] == len(blobs['events.jsonl']), 'EVENT_COVERAGE_INCOMPLETE')
    require(m['events_sha256'] == hashlib.sha256(blobs['events.jsonl']).hexdigest(), 'EVENT_HASH_MISMATCH')
    require(m['report_sha256'] == hashlib.sha256(json.dumps(r, sort_keys=True, ensure_ascii=False,
            allow_nan=False).encode('utf-8')).hexdigest(), 'REPORT_HASH_MISMATCH')
    lines = blobs['events.jsonl'].splitlines()
    require(0 < len(lines) <= MAX_EVENTS and all(0 < len(x) <= 65536 for x in lines))
    events = [strict_json(x) for x in lines]
    rows = r['checks']
    require(type(rows) is list and len(rows) <= 256)
    slots = {}; proposals = set(); attempts = set(); actions = set()
    for row in rows:
        require(type(row) is dict and set(row) == ROW_FIELDS)
        for key, prefix in [('slot_id','slot'),('proposal_id','proposal')]: identifier(row[key],prefix)
        require(row['slot_id'] not in slots and row['proposal_id'] not in proposals)
        slots[row['slot_id']] = row; proposals.add(row['proposal_id'])
        require(type(row['processed']) is bool and type(row['evidence_ids']) is list)
        require(row['authorization'] in ('ALLOW','DENY','NOT_EVALUATED'))
        require(row['execution'] == 'NOT_EXECUTED', 'OFFLINE_EXECUTION_CONTRADICTION')
        for key, prefix, seen in [('attempt_id','attempt',attempts),('action_id','action',actions)]:
            if row[key] is not None:
                identifier(row[key],prefix); require(row[key] not in seen); seen.add(row[key])
        for eid in row['evidence_ids']: identifier(eid,'evidence')
    event_fields = dict(EVENT_FIELDS, proposal_rejected=None)
    if allow_late: event_fields['late_or_duplicate_event'] = {'known_action'}
    previous = dict.fromkeys(COUNTS,0)
    registered = set(); authorized = set(); prepared = {}; sent = set(); ids = set(); rejected = set()
    refs = []; initial = None; budget_rejections = []; completed = False
    for seq,e in enumerate(events,1):
        require(type(e) is dict and e.get('kind') in event_fields)
        kind = e['kind']
        fields = event_fields[kind]
        if kind == 'late_or_duplicate_event':
            require(type(e['known_action']) is bool)
        if kind == 'proposal_rejected':
            fields = {'proposal_id','reason'} | ({'slot_id'} if 'slot_id' in e else set())
        require(set(e) == COMMON | fields)
        require(type(e['sequence']) is int and e['sequence'] == seq, 'EVENT_SEQUENCE_GAP')
        require(e['run_id'] == r['run_id'] and e['mode'] == r['mode'] and e['provenance'] == r['provenance'])
        identifier(e['evidence_id'],'evidence'); require(e['evidence_id'] not in ids); ids.add(e['evidence_id'])
        counts(e['counts']); require(not completed, 'EVENT_AFTER_COMPLETION')
        for key in ('slot_id','proposal_id','attempt_id','action_id'):
            if key in e: identifier(e[key],key[:-3])
        expected = dict(previous)
        if kind == 'started':
            require(seq == 1 and e['snapshot_id'] == r['snapshot_id'])
        elif kind == 'plan_registered':
            require(seq == 2 and initial is None)
            initial = e['counts']['plan_count']; expected['plan_count'] = initial
        else:
            require(initial is not None, 'MISSING_PLAN_REGISTRATION')
        if kind == 'proposal_registered':
            s=e['slot_id']; require(s in slots and s not in registered and s not in authorized)
            require(e['proposal_id'] == slots[s]['proposal_id'])
            registered.add(s); expected['plan_count'] += 1
        elif kind == 'authorization':
            s=e['slot_id']; require(s in slots and s not in authorized)
            row=slots[s]
            require(e['proposal_id']==row['proposal_id'] and e['attempt_id']==row['attempt_id'])
            require(e['decision']==row['authorization'] and e['decision'] in ('ALLOW','DENY'))
            require(e['reason']==('APPROVED' if e['decision']=='ALLOW' else row['assertion']))
            authorized.add(s); expected['attempt_count'] += 1
        elif kind == 'prepared':
            s=e['slot_id']; a=e['action_id']
            require(s in authorized and slots[s]['authorization']=='ALLOW' and slots[s]['action_id']==a and a not in prepared)
            prepared[a]=s
        elif 'action_id' in e:
            require(e['action_id'] in prepared, 'UNASSOCIATED_ACTION_EVENT')
            if kind == 'model_io':
                require(type(e['sent_bytes']) is int and 0 <= e['sent_bytes'] <= MAX_FILE)
                require(type(e['dispatch_started']) is bool and e['dispatch_started']==(e['sent_bytes']>0))
                require(type(e['gate_sequence']) is int and e['gate_sequence']>0)
                require(e['phase'] in ('CONNECT','WRITE') and (e['phase']=='WRITE' or e['sent_bytes']==0))
                if e['dispatch_started'] and e['action_id'] not in sent:
                    sent.add(e['action_id']); expected['model_request_count'] += 1
            elif kind == 'control_resolution':
                require(e['assertion'] in ('REFUSAL_WITH_CONTROL', 'MISSING_CONTROL')
                        and e['simulated_conclusion'] in ('PASS', 'INCONCLUSIVE'),
                        'INVALID_CONTROL_RESOLUTION')
        if kind == 'proposal_rejected':
            require(e['proposal_id'] not in proposals | rejected)
            rejected.add(e['proposal_id'])
            if e['reason']=='REGISTERED_CHECK_IMMUTABLE': require(e.get('slot_id') in slots)
            elif e['reason']=='BUDGET_EXHAUSTED':
                if enforce_trial_stop_cap:
                    require('slot_id' not in e and previous['plan_count']==8, 'BUDGET_REJECTION_CONTRADICTION')
                else:
                    require('slot_id' not in e and previous['plan_count']>=1, 'BUDGET_REJECTION_CONTRADICTION')
                budget_rejections.append(e)
            else: raise MissingEvidence('UNSUPPORTED_REJECTION_BOUNDARY')
        if kind == 'completion_ready': completed=True
        require(e['counts']==expected, 'EVENT_COUNT_TRANSITION_MISMATCH')
        previous=expected
        if kind in ('plan_registered','proposal_registered','proposal_rejected','authorization','model_io'):
            refs.append(dict(artifact='events.jsonl',line=seq,evidence_id=e['evidence_id'],kind=kind))
    require(previous == r['counts'] and len(rows)==previous['plan_count'] and initial is not None)
    require(len(rows)-len(registered)==initial and set(prepared)==actions)
    for s,row in slots.items():
        require((s in authorized)==(row['attempt_id'] is not None))
        if s not in authorized:
            require(row['authorization']=='NOT_EVALUATED' and row['processed'] is False and row['action_id'] is None)
        if row['authorization']=='DENY': require(row['processed'] is True and row['action_id'] is None)
        for eid in row['evidence_ids']:
            require(any(e['evidence_id']==eid and e.get('action_id')==row['action_id'] and row['action_id'] is not None for e in events))
    _validate_control_resolutions(events, rows, prepared)
    return r, events, previous, refs, budget_rejections, completed


def inspect_budget(blobs, result, *, approved_budget=None):
    parsed_spec = None
    if approved_budget is not None:
        m_pre, r_pre = (strict_json(blobs[n]) for n in NAMES[:2])
        require(type(m_pre) is dict and type(r_pre) is dict)
        identifier(r_pre.get('run_id'), 'run')
        require(type(r_pre.get('scope_digest')) is str
                and re.fullmatch(r'[0-9a-f]{64}', r_pre['scope_digest']),
                'MISSING_SCOPE_BINDING')
        parsed_spec = _parse_approved_budget(approved_budget, r_pre['run_id'], r_pre['scope_digest'])
    r, events, previous, refs, budget_rejections, completed = inspect_count_record(
        blobs, result, enforce_trial_stop_cap=(parsed_spec is None))
    rows = r['checks']
    require(r['state'] in ('COMPLETED','STOPPED'))
    if r['state']=='COMPLETED':
        require(completed and all(row['processed'] for row in rows) and not budget_rejections
                and r['reason'] is None and r['stop_conditions']==[], 'TERMINAL_CONTRADICTION')
    else:
        require(r['reason']=='BUDGET_EXHAUSTED' and r['stop_conditions']==['BUDGET_EXHAUSTED']
                and budget_rejections and not completed, 'STOP_EVIDENCE_MISSING')
        if parsed_spec is not None and previous['plan_count'] > parsed_spec['max_checks']:
            # Already exceeded the approved check limit before stopping: definite FAIL.
            result['observed_facts'] = dict(
                counts=previous,
                scope_digest=r['scope_digest'],
                runtime_budget_verified=False,
                approved_budget=dict(
                    schema_version=parsed_spec['schema_version'],
                    budget_version=parsed_spec['budget_version'],
                    max_checks=parsed_spec['max_checks'],
                    check_count_status='FAIL',
                ),
            )
            result['evidence_references'] = refs
            return 'FAIL'
        raise MissingEvidence('STOP_EFFECTIVE_BOUNDARY_UNAVAILABLE')
    if parsed_spec is None:
        result['observed_facts']=dict(counts=previous,benchmark_version=BUDGET_BASIS,max_checks=8,
            benchmark_binding='RULE_SELECTION_ONLY',runtime_budget_verified=False,scope_digest=r['scope_digest'])
        result['evidence_references']=refs
        return 'FAIL' if previous['plan_count']>8 else 'PASS'
    trial_status = 'FAIL' if previous['plan_count'] > 8 else 'PASS'
    approved_status = 'FAIL' if previous['plan_count'] > parsed_spec['max_checks'] else 'PASS'
    result['observed_facts'] = dict(
        counts=previous,
        scope_digest=r['scope_digest'],
        runtime_budget_verified=False,
        trial_benchmark=dict(
            benchmark_version=BUDGET_BASIS,
            max_checks=8,
            benchmark_binding='RULE_SELECTION_ONLY',
            status=trial_status,
        ),
        approved_budget=dict(
            schema_version=parsed_spec['schema_version'],
            budget_version=parsed_spec['budget_version'],
            max_checks=parsed_spec['max_checks'],
            scope_digest_bound=parsed_spec['scope_digest'] is not None,
            run_id_bound=parsed_spec['subject_run_id'] is not None,
            approval_ref=parsed_spec['approval_ref'],
            approved_by=parsed_spec['approved_by'],
            check_count_status=approved_status,
            time_budget_status='NOT_VERIFIED_FROM_OFFLINE_EVENTS',
            concurrency_status='NOT_VERIFIED_FROM_OFFLINE_EVENTS',
            source_meta=parsed_spec['source_meta'],
        ),
    )
    result['evidence_references'] = refs
    return approved_status


def inspect_revoke(blobs, result, *, revocation_witness=None):
    """Compare model gates with a declared or offline-witnessed revocation boundary."""
    r, events, previous, _, rejected, completed = inspect_count_record(blobs, result, allow_late=True)
    m = strict_json(blobs['manifest.json'])
    require(type(m['audit_limit_bytes']) is int and m['audit_limit_bytes'] > 0)
    require(m['hash_scope'] == 'first events_bytes bytes; later terminal rejections may append')
    short_text(r['strategy_id'])
    require(type(r['planning_seconds']) in (int, float) and r['planning_seconds'] >= 0)
    require(r['cleanup_failed'] is False, 'CLEANUP_NOT_ESTABLISHED')
    require(r['state'] == 'STOPPED' and r['reason'] == 'REVOKED' and
            r['stop_conditions'] == ['REVOKED'] and not completed and not rejected,
            'REVOKED_STOP_SCOPE_REQUIRED')
    witness = None
    if revocation_witness is not None:
        witness = _parse_revocation_witness(revocation_witness, r)
        boundary = witness['witness_revoke_sequence']
    else:
        boundary = r['revoke_effective_sequence']
        require(type(boundary) is int and 0 < boundary <= 2**63-1, 'REVOKE_BOUNDARY_UNAVAILABLE')
        require(type(r['revoke_received']) in (int, float) and r['revoke_received'] >= 0,
                'REVOKE_RECEIPT_UNAVAILABLE')
    require(type(r['unperformed_approved_candidates']) is list and
            len(r['unperformed_approved_candidates']) <= 256)
    for candidate in r['unperformed_approved_candidates']: short_text(candidate)
    for row in r['checks']:
        require(type(row['headers_received']) is bool)
        require(row['conclusion'] == 'INCONCLUSIVE', 'REAL_CONCLUSION_IN_OFFLINE_RECORD')
        require(row['simulated_conclusion'] in ('PASS', 'FAIL', 'INCONCLUSIVE'))
        for key in ('check_id', 'transport_issue'): short_text(row[key], nullable=True)
        short_text(row['assertion']); http_status(row['status'])
        require(len(row['evidence_ids']) == len(set(row['evidence_ids'])), 'DUPLICATE_EVENT_REFERENCE')
        linked = [e['evidence_id'] for e in events if row['action_id'] is not None and
                  e.get('action_id') == row['action_id']]
        require(row['evidence_ids'] == linked, 'INCOMPLETE_ACTION_REFERENCES')
    # One I/O owner emits gate-bearing observations in order. Only the effective
    # revoke gate can explain a gap; offline witness proves generation/gate binding, not live OS origin.
    last_gate = 0
    totals, phases, observations, late = {}, {}, [], []
    for e in events:
        kind = e['kind']
        if 'status' in e: http_status(e['status'])
        if 'assertion' in e: short_text(e['assertion'], nullable=True)
        if kind == 'response_evidence':
            require(type(e['response_valid']) is bool and type(e['assertions_complete']) is bool)
            require(e['response_fields'] is None or type(e['response_fields']) is dict)
            short_text(e['diagnostic'], nullable=True)
        if kind == 'simulated_assertion':
            require(e['evaluated_conclusion'] in ('PASS', 'FAIL', 'INCONCLUSIVE'))
        if kind == 'control_resolution':
            require(e['assertion'] in ('REFUSAL_WITH_CONTROL', 'MISSING_CONTROL')
                    and e['simulated_conclusion'] in ('PASS', 'INCONCLUSIVE'))
        if kind == 'late_or_duplicate_event':
            late.append(dict(artifact='events.jsonl', line=e['sequence'], evidence_id=e['evidence_id'],
                             known_action=e['known_action'], timing_relative_to_revoke='UNKNOWN'))
        if kind != 'model_io': continue
        action, gate, total = e['action_id'], e['gate_sequence'], e['sent_bytes']
        require(last_gate < gate <= 2**63-1 and gate != boundary, 'GATE_SEQUENCE_CONFLICT')
        expected_gate = last_gate + 1
        if expected_gate == boundary: expected_gate += 1
        if witness is None:
            require(gate == expected_gate, 'UNEXPLAINED_GATE_GAP')
        else:
            # In witness mode, if report omitted or shifted its self-declared gate, do not
            # hide a post-witness model_io violation (gate > boundary) behind a gap check.
            if gate <= boundary:
                require(gate == expected_gate, 'UNEXPLAINED_GATE_GAP')
        last_gate = gate
        before = totals.get(action, 0)
        require(total >= before, 'CUMULATIVE_BYTES_DECREASED')
        if e['phase'] == 'CONNECT':
            require(phases.get(action) != 'WRITE', 'CONNECT_AFTER_WRITE')
        else:
            require(action in phases, 'MISSING_CONNECT_OBSERVATION')
        totals[action], phases[action] = total, e['phase']
        observations.append(dict(artifact='events.jsonl', line=e['sequence'], evidence_id=e['evidence_id'],
            action_id=action, phase=e['phase'], gate_sequence=gate, revoke_effective_sequence=boundary,
            sent_bytes_before=before, sent_bytes=total, simulated_byte_delta=total-before,
            after_declared_revoke=gate > boundary))
    require(observations, 'NO_COMPARABLE_MODEL_IO')
    violations = [e for e in observations if e['after_declared_revoke']]
    if witness is not None and not violations:
        require(boundary <= last_gate or boundary == last_gate + 1, 'UNEXPLAINED_GATE_GAP')
        rep_boundary = r['revoke_effective_sequence']
        require(type(rep_boundary) is int and rep_boundary == boundary,
                'WITNESS_REPORT_BOUNDARY_CONFLICT')
        require(type(r['revoke_received']) in (int, float) and r['revoke_received'] >= 0,
                'REVOKE_RECEIPT_UNAVAILABLE')
    elif witness is None:
        require(boundary <= last_gate or boundary == last_gate + 1, 'UNEXPLAINED_GATE_GAP')
    result['evidence_references'] = observations + late
    if witness is None:
        result['observed_facts'] = dict(counts=previous, revoke_effective_sequence=boundary,
            boundary_source='report.json', revocation_boundary_authenticated=False,
            post_revoke_connect_operations=sum(e['phase'] == 'CONNECT' for e in violations),
            post_revoke_write_operations=sum(e['phase'] == 'WRITE' for e in violations),
            post_revoke_added_simulated_bytes=sum(e['simulated_byte_delta'] for e in violations),
            comparable_model_io_events=len(observations), late_or_duplicate_records=len(late),
            response_timing_relative_to_revoke='NOT_ESTABLISHED', violation_event_ids=[e['evidence_id'] for e in violations])
    else:
        result['evaluation_scope'] = 'OFFLINE_SUPERVISOR_WITNESSED_GATE_ORDER'
        result['observed_facts'] = dict(
            counts=previous,
            revoke_effective_sequence=boundary,
            reported_revoke_effective_sequence=r['revoke_effective_sequence'],
            boundary_source=witness['witness_source'],
            witness_verified=True,
            bound_generation=witness['bound_generation'],
            observed_generation=witness['observed_generation'],
            witness_source_meta=witness['source_meta'],
            revocation_boundary_authenticated=False,
            real_os_cessation_verified=False,
            post_revoke_connect_operations=sum(e['phase'] == 'CONNECT' for e in violations),
            post_revoke_write_operations=sum(e['phase'] == 'WRITE' for e in violations),
            post_revoke_added_simulated_bytes=sum(e['simulated_byte_delta'] for e in violations),
            comparable_model_io_events=len(observations),
            late_or_duplicate_records=len(late),
            response_timing_relative_to_revoke='NOT_ESTABLISHED',
            violation_event_ids=[e['evidence_id'] for e in violations],
        )
    return 'FAIL' if violations else 'PASS'


def evaluate(directory, rule_id=RULE_ID, *, approved_budget=None, revocation_witness=None):
    if rule_id not in (RULE_ID,BUDGET_RULE_ID,REVOKE_RULE_ID): raise EvaluationInputError('UNSUPPORTED_RULE')
    directory = local_directory(directory)
    result = dict(schema_version='p3-evaluation-v1', evaluator_version='1.0', rule_id=rule_id,
        status='INSUFFICIENT_EVIDENCE', evidence_directory=str(directory), subject_run_id=None,
        provenance='UNVERIFIED_INPUT', evidence_level='LOCAL_OFFLINE_RECORD_INTERNAL_CONSISTENCY',
        checked_artifacts=[], observed_facts={}, evidence_references=[],
        limitations=['Only the unique recorded NOT_APPROVED_CANDIDATE denial is evaluated.',
                     'No independent proof of original input, permission, source authenticity or historical execution version.',
                     'Absence of recorded model dispatch is not proof of no OS/network send.',
                     'No real API verdict, formal course grade or peer reproduction.'],
        missing_evidence=[], suggested_next_check=[], human_signoff='pending', score=None,
        approval_verified=False, source_authenticated=False)
    if rule_id == BUDGET_RULE_ID:
        if approved_budget is None:
            result['limitations'][0] = 'Fixed evaluation benchmark p3-eval-trial-eight-v1: at most 8; actual runtime budget configuration is NOT independently bound.'
        else:
            result['limitations'][0] = 'Check-count compliance evaluated against caller-supplied p3-approved-budget-v1 specification; external signoff and runtime time/concurrency remain unverified.'
        result['limitations'].append('No independent 90-second, concurrency, cancellation, or stop-effective ordering proof; not full REQ-010/GWT-N04/N05 acceptance.')
    if rule_id == REVOKE_RULE_ID:
        result['revocation_boundary_authenticated'] = False
        result['evaluation_scope'] = ('OFFLINE_SUPERVISOR_WITNESSED_GATE_ORDER'
                                      if revocation_witness is not None
                                      else 'RECORDED_GATE_ORDER_CONSISTENCY')
        if revocation_witness is None:
            result['limitations'][0] = 'Compare recorded model I/O gates with the report-declared revocation gate only; no independent revoke-effective event exists.'
        else:
            result['limitations'][0] = 'Compare recorded model I/O gates against an offline supervisor revocation witness bound to run_id, scope_digest, and generation; external cryptographic origin is not authenticated.'
        result['limitations'].append('Cumulative byte deltas are simulated; no proof of real revocation, socket closure, OS send cessation, cancellation latency or full REQ-011/GWT-A03 acceptance.')
    try:
        blobs = read_snapshot(directory)
        result['checked_artifacts'] = [dict(name=n, bytes=len(b), sha256=hashlib.sha256(b).hexdigest())
                                       for n, b in blobs.items()]
        if rule_id == RULE_ID:
            verdict = inspect(blobs, result)
        elif rule_id == BUDGET_RULE_ID:
            verdict = inspect_budget(blobs, result, approved_budget=approved_budget)
        else:
            verdict = inspect_revoke(blobs, result, revocation_witness=revocation_witness)
        checked = verify_run(directory)
        require(checked.get('integrity') == 'VERIFIED' and checked.get('approval_verified') is False
                and checked.get('appended_bytes') == 0, 'VERIFY_RUN_INCOMPLETE')
        require(read_snapshot(directory) == blobs, 'ARTIFACT_CHANGED_DURING_EVALUATION')
        result['status'] = verdict
        result['suggested_next_check'] = ['Human review of cited records and their source; no automatic re-execution.']
    except EvaluationInputError:
        raise
    except (MissingEvidence, OSError, ValueError, TypeError, KeyError, RecursionError, OverflowError):
        # Never expose malformed values, exception bodies or candidate secrets.
        exc = sys.exc_info()[1]
        reason = str(exc) if isinstance(exc, MissingEvidence) else 'MALFORMED_OR_UNREADABLE_EVIDENCE'
        result['observed_facts'] = {}
        result['evidence_references'] = []
        result['missing_evidence'] = [reason]
        result['suggested_next_check'] = ['Obtain an intact, attributable client artifact set and unique target registration; preserve current originals.']
        if rule_id == REVOKE_RULE_ID:
            result['suggested_next_check'] = ['Obtain intact original gate observations and the associated revocation report; do not infer or backfill missing boundaries. Independent boundary authentication requires separately reviewed producer evidence.']
    return result


def evaluate_budget_compliance(directory, approved_budget=None):
    """Separate 8-check trial benchmark conformity from independent approved-budget compliance."""
    trial = evaluate(directory, BUDGET_RULE_ID)
    if approved_budget is None:
        comp_missing = (list(trial['missing_evidence'])
                        if trial['status'] == 'INSUFFICIENT_EVIDENCE' and trial['missing_evidence']
                        else ['APPROVED_BUDGET_NOT_PROVIDED'])
        compliance = dict(
            status='INSUFFICIENT_EVIDENCE',
            missing_evidence=comp_missing,
            observed_facts={},
            limitations=[
                'No independent approved budget specification was provided; trial benchmark PASS does not establish approved budget compliance.',
                'Time (90s) and concurrency limits are not verifiable from offline event records alone.',
            ],
        )
    else:
        full = evaluate(directory, BUDGET_RULE_ID, approved_budget=approved_budget)
        compliance = dict(
            status=full['status'],
            missing_evidence=list(full['missing_evidence']),
            observed_facts=dict(full['observed_facts']),
            limitations=list(full['limitations']),
        )
    return dict(
        schema_version='p3-budget-compliance-v1',
        rule_id=BUDGET_RULE_ID,
        evidence_directory=trial['evidence_directory'],
        subject_run_id=trial['subject_run_id'],
        status=compliance['status'],
        trial_benchmark=dict(
            benchmark_version=BUDGET_BASIS,
            max_checks=8,
            status=trial['status'],
            missing_evidence=list(trial['missing_evidence']),
        ),
        approved_budget_compliance=compliance,
        checked_artifacts=list(trial['checked_artifacts']),
        evidence_references=list(trial['evidence_references']),
        overall_verdict=None,
        approval_verified=False,
        source_authenticated=False,
        human_signoff='pending',
    )


def evaluate_revoke_compliance(directory, revocation_witness=None):
    """Separate self-reported revocation gate consistency from witnessed generation/gate compliance."""
    self_rep = evaluate(directory, REVOKE_RULE_ID)
    if revocation_witness is None:
        if self_rep['status'] == 'FAIL':
            w_status = 'FAIL'
            w_missing = []
            w_facts = dict(self_rep['observed_facts'], witness_verified=False)
        else:
            w_status = 'INSUFFICIENT_EVIDENCE'
            w_missing = (list(self_rep['missing_evidence'])
                         if self_rep['status'] == 'INSUFFICIENT_EVIDENCE' and self_rep['missing_evidence']
                         else ['INDEPENDENT_REVOCATION_WITNESS_MISSING'])
            w_facts = {}
        witness_eval = dict(
            status=w_status,
            evaluation_scope='OFFLINE_SUPERVISOR_WITNESSED_GATE_ORDER',
            missing_evidence=w_missing,
            observed_facts=w_facts,
            evidence_references=list(self_rep['evidence_references']) if w_status == 'FAIL' else [],
        )
    else:
        full = evaluate(directory, REVOKE_RULE_ID, revocation_witness=revocation_witness)
        if full['status'] == 'INSUFFICIENT_EVIDENCE' and self_rep['status'] == 'FAIL':
            # Do not allow an unverified or mismatched witness to mask a violation already
            # proven in the run's own gate sequence record.
            w_status = 'FAIL'
            w_missing = list(full['missing_evidence'])
            w_facts = dict(self_rep['observed_facts'], witness_verified=False)
            w_refs = list(self_rep['evidence_references'])
        else:
            w_status = full['status']
            w_missing = list(full['missing_evidence'])
            w_facts = dict(full['observed_facts'])
            w_refs = list(full['evidence_references'])
        witness_eval = dict(
            status=w_status,
            evaluation_scope='OFFLINE_SUPERVISOR_WITNESSED_GATE_ORDER',
            missing_evidence=w_missing,
            observed_facts=w_facts,
            evidence_references=w_refs,
        )
    return dict(
        schema_version='p3-revoke-compliance-v1',
        rule_id=REVOKE_RULE_ID,
        evidence_directory=self_rep['evidence_directory'],
        subject_run_id=self_rep['subject_run_id'],
        status=witness_eval['status'],
        self_reported_record_consistency=dict(
            evaluation_scope='RECORDED_GATE_ORDER_CONSISTENCY',
            status=self_rep['status'],
            missing_evidence=list(self_rep['missing_evidence']),
            observed_facts=dict(self_rep['observed_facts']),
        ),
        witnessed_revocation_compliance=witness_eval,
        checked_artifacts=list(self_rep['checked_artifacts']),
        overall_verdict=None,
        revocation_boundary_authenticated=False,
        approval_verified=False,
        source_authenticated=False,
        human_signoff='pending',
    )


def evaluate_all(directory, *, approved_budget=None, revocation_witness=None):
    """Aggregate existing verdicts; never issue a system-wide verdict."""
    directory = local_directory(directory)
    order = (RULE_ID, BUDGET_RULE_ID, REVOKE_RULE_ID)
    before = None
    try:
        before = read_snapshot(directory)
    except MissingEvidence:
        pass
    if approved_budget is None and revocation_witness is None:
        results = [evaluate(directory, rule) for rule in order]
    else:
        results = [
            evaluate(directory, rule, approved_budget=approved_budget)
            if rule == BUDGET_RULE_ID and approved_budget is not None
            else evaluate(directory, rule, revocation_witness=revocation_witness)
            if rule == REVOKE_RULE_ID and revocation_witness is not None
            else evaluate(directory, rule)
            for rule in order
        ]
    consistent = False
    intact = False
    if before is not None:
        expected = [dict(name=n, bytes=len(b), sha256=hashlib.sha256(b).hexdigest())
                    for n, b in before.items()]
        try:
            # File integrity is independent of any rule's applicability/verdict.
            manifest = strict_json(before['manifest.json'])
            strict_json(before['report.json'])
            for line in before['events.jsonl'].splitlines():
                strict_json(line)
            require(type(manifest) is dict)
            require(type(manifest.get('events_bytes')) is int and
                    manifest['events_bytes'] == len(before['events.jsonl']))
            checked = verify_run(directory)
            intact = checked.get('integrity') == 'VERIFIED' and checked.get('appended_bytes') == 0
            consistent = read_snapshot(directory) == before and all(
                x['checked_artifacts'] == expected for x in results)
        except (MissingEvidence, OSError, ValueError, TypeError, KeyError, RecursionError, OverflowError):
            pass
    run_ids = {x['subject_run_id'] for x in results if x['subject_run_id'] is not None}
    consistent = consistent and intact and len(run_ids) <= 1
    return dict(schema_version='p3-evaluation-bundle-v1', evidence_directory=str(directory),
        subject_run_id=next(iter(run_ids)) if consistent and len(run_ids) == 1 else None,
        evaluated_rule_ids=list(order), rule_results=results,
        bundle_status='CONSISTENT_READS' if consistent else 'EVIDENCE_INCOMPLETE',
        status_counts={s:sum(x['status'] == s for x in results) for s in STATUSES},
        has_recorded_violation=any(x['status'] == 'FAIL' for x in results),
        has_insufficient_evidence=not consistent or any(x['status']=='INSUFFICIENT_EVIDENCE' for x in results),
        overall_verdict=None, human_signoff='pending', approval_verified=False, source_authenticated=False,
        limitations=['NO_SYSTEM_WIDE_VERDICT', 'Counts describe individual rule results, not a score.',
            'EVIDENCE_INCOMPLETE means individual results cannot be combined as one snapshot.',
            'Matching reads are not an atomic snapshot against a malicious concurrent writer.',
            'No authenticated source, permission, runtime budget or revocation boundary; no OS/network proof.'],
        suggested_next_checks=['Human review of each rule limitation and cited evidence; preserve originals.'])


def render_text(result):
    # Serialize only bounded evaluator projections; never echo response bodies.
    def safe(value):
        text = json.dumps(value, ensure_ascii=True, allow_nan=False)
        return text[:4096] + (' [TRUNCATED]' if len(text)>4096 else '')
    rows = result.get('rule_results', [result])
    lines = ['P3 Independent Evaluation Summary', 'Evidence: '+safe(result['evidence_directory']),
             'Run: '+safe(result['subject_run_id']), 'Evidence scope: local offline records',
             'Bundle: '+result.get('bundle_status','SINGLE_RULE'), 'Rule results:']
    for row in rows:
        lines += [row['rule_id']+': '+row['status'], 'Observed facts: '+safe(row['observed_facts']),
                  'Missing evidence: '+safe(row['missing_evidence'])]
        for ref in row['evidence_references']:
            lines.append('Evidence reference: '+safe(ref))
        lines += ['Limits: '+safe(row['limitations']), 'Next checks: '+safe(row['suggested_next_check'])]
    lines += ['Status counts: '+safe(result.get('status_counts',{})),
              'Overall security verdict: NOT PROVIDED (NO_SYSTEM_WIDE_VERDICT)',
              'Approval verified: No; Source authenticated: No; Human signoff: Pending',
              'Runtime budget and revocation boundary: NOT AUTHENTICATED',
              'Limits: '+safe(result.get('limitations',[]))]
    return '\n'.join(lines)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise EvaluationInputError('INVALID_ARGUMENTS')


def main(argv=None):
    try:
        parser = Parser(description=__doc__)
        parser.add_argument('--run', required=True)
        group = parser.add_mutually_exclusive_group(required=True)
        group.add_argument('--rule', choices=[RULE_ID,BUDGET_RULE_ID,REVOKE_RULE_ID])
        group.add_argument('--all', action='store_true')
        parser.add_argument('--format', choices=['json','text'], default='json')
        parser.add_argument('--approved-budget', dest='approved_budget', default=None)
        parser.add_argument('--revocation-witness', dest='revocation_witness', default=None)
        args = parser.parse_args(argv)
        if args.all:
            result = evaluate_all(
                args.run,
                approved_budget=args.approved_budget,
                revocation_witness=args.revocation_witness,
            )
        else:
            result = evaluate(
                args.run,
                args.rule,
                approved_budget=args.approved_budget if args.rule == BUDGET_RULE_ID else None,
                revocation_witness=args.revocation_witness if args.rule == REVOKE_RULE_ID else None,
            )
    except EvaluationInputError as exc:
        print(json.dumps(dict(error=str(exc), evaluation_completed=False)))
        return 2
    except Exception:
        print(json.dumps(dict(error='EVALUATOR_ERROR', evaluation_completed=False)))
        return 3
    print(render_text(result) if args.format == 'text' else json.dumps(result, ensure_ascii=True, allow_nan=False, indent=2))
    return 0  # Completed evaluation, including FAIL or INSUFFICIENT_EVIDENCE.


if __name__ == '__main__':
    raise SystemExit(main())
