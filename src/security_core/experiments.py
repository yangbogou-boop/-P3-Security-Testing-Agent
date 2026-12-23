"""Reproducible V1 synthetic scenarios and research strategy comparisons.

All approvals here are explicitly synthetic and usable only with SimulationRun.
No network listener/Executor or LLM service is imported or activated by this module.
`fixed` is the engineering default for simplicity/explainability/maintainability
(not claimed as experimentally proven optimal); `dynamic` is retained for research
comparison only. Strategy comparison outcomes are computed strictly from observed
paired run data; no preset winning decision string is returned.
"""
import hashlib
import json
import math
from pathlib import Path
import time

from .evidence import JsonlEvidence, MemoryEvidence
from .execution_binding import capture_execution_binding, write_execution_binding
from .http.authorization import LocalRegistry, ReviewedMaterial
from .http.audit import BoundedEvidence, verify_run
from .http.contract import HttpConfig, base_checks
from .http.machine import SimulationRun
from .http.strategies import FixedSelection, EvidenceSelection
from .http.transport import MemoryTransport
from .mock_api import FixtureManager, Mode
from .mock_api.adapter import ServiceAdapter

STRATEGIES = {'fixed': FixedSelection, 'dynamic': EvidenceSelection}
STRATEGY_REPORT_NAMES = {'fixed': 'fixed-v1', 'dynamic': 'evidence-priority-v1'}
MODES = {'good': Mode.GOOD, 'auth': Mode.AUTH, 'bola': Mode.BOLA, 'rbac': Mode.RBAC}
FAULTS = (None, 'malformed', 'truncated', 'redirect', 'timeout', 'transport', 'audit', 'empty', 'server_error', 'duplicate_length')
TRUE_FAILURE_BY_MODE = {'auth': 'HTTP-N-AUTH', 'bola': 'HTTP-N-BOLA', 'rbac': 'HTTP-N-RBAC'}
EXPERIMENT_PROTOCOL_VERSION = 'p3-offline-compare-v3'
DEFAULT_POLICY = 'fixed'
DEFAULT_POLICY_BASIS = 'ENGINEERING_DEFAULT_SIMPLICITY_EXPLAINABILITY_MAINTAINABILITY'


def configuration(fixture):
    return dict(mode='http-local', schema_version='http-core-v1',
        target=dict(scheme='http', host='127.0.0.1', port=8765),
        budget=dict(max_checks=8, logical_timeout_seconds=90, concurrency=1),
        limits=dict(header_bytes=4096, body_bytes=65536, response_bytes=69632),
        authorization=dict(authorization_id='simulation-only', authorization_version='v1', registry_ref='synthetic-local'),
        fixture_instance_id=fixture.fixture_instance_id, contract_version='p3-http-v1', matrix_version='p3-matrix-v1',
        candidate_version='six-v1', fixture_version='synthetic-v1', budget_version='trial-v1',
        candidates=[c.to_dict() for c in base_checks()])


def synthetic_registry(raw):
    cfg = HttpConfig.parse(raw)
    data = b'SYNTHETIC UNIT EXPERIMENT ONLY - NO REAL PERMISSION'
    mats = [ReviewedMaterial(ref, data, hashlib.sha256(data).hexdigest(), 'synthetic-experiment',
        'test-reviewer', 'test-principal', role, cfg.scope_digest, 0, 4102444800, False, True)
        for ref, role in (('synthetic-owner', 'owner'), ('synthetic-catalog', 'teacher'))]
    record = dict(registry_ref=cfg.registry_ref, authorization_id=cfg.authorization_id,
        authorization_version=cfg.authorization_version, scope_digest=cfg.scope_digest,
        owner_ref='synthetic-owner', catalog_ref='synthetic-catalog', delegation_ref=None)
    return LocalRegistry(json.dumps(record).encode(), mats)


def _is_finite_nonneg_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value >= 0
    )


def _safe_rate(numerator, denominator):
    if denominator is None or denominator <= 0:
        return None
    return numerator / denominator


def _compute_positions(order, checks, true_failure, injected_fault_check_id, control_map):
    fail_ids = {
        r.get('check_id')
        for r in checks
        if isinstance(r, dict) and r.get('simulated_conclusion') == 'FAIL'
    }
    first_anomaly_position = None
    first_anomaly_check_id = None
    for idx, cid in enumerate(order, 1):
        if cid in fail_ids or (injected_fault_check_id is not None and cid == injected_fault_check_id):
            first_anomaly_position = idx
            first_anomaly_check_id = cid
            break
    first_anomaly_missing_reason = None if first_anomaly_position is not None else 'NO_ANOMALY_OBSERVED'

    pair_complete_position = None
    pair_complete_check_id = None
    pair_complete_missing_reason = None
    if true_failure is None:
        pair_complete_missing_reason = 'NO_TRUE_FAILURE_IN_SCENARIO'
    else:
        ctrl_id = control_map.get(true_failure)
        pos_target = next((idx for idx, cid in enumerate(order, 1) if cid == true_failure), None)
        if ctrl_id is None:
            if pos_target is not None:
                pair_complete_position = pos_target
                pair_complete_check_id = true_failure
            else:
                pair_complete_missing_reason = 'TARGET_CHECK_NOT_EXECUTED'
        else:
            pos_ctrl = next((idx for idx, cid in enumerate(order, 1) if cid == ctrl_id), None)
            if pos_target is not None and pos_ctrl is not None:
                if pos_target >= pos_ctrl:
                    pair_complete_position = pos_target
                    pair_complete_check_id = true_failure
                else:
                    pair_complete_position = pos_ctrl
                    pair_complete_check_id = ctrl_id
            elif pos_target is None and pos_ctrl is None:
                pair_complete_missing_reason = 'TARGET_AND_CONTROL_NOT_EXECUTED'
            elif pos_target is None:
                pair_complete_missing_reason = 'TARGET_CHECK_NOT_EXECUTED'
            else:
                pair_complete_missing_reason = 'DESIGNATED_POSITIVE_CONTROL_NOT_EXECUTED'
    return (
        first_anomaly_position,
        first_anomaly_check_id,
        first_anomaly_missing_reason,
        pair_complete_position,
        pair_complete_check_id,
        pair_complete_missing_reason,
    )


def run_scenario(
    mode='good',
    strategy='fixed',
    *,
    output=None,
    fault=None,
    fault_candidate_id=None,
    fault_position=1,
    write_binding=True,
    command=None,
    argv=None,
):
    if mode not in MODES or strategy not in STRATEGIES or fault not in FAULTS:
        raise ValueError('INVALID_SCENARIO')
    if fault_candidate_id is not None and not isinstance(fault_candidate_id, str):
        raise ValueError('INVALID_FAULT_CANDIDATE_ID')
    if type(fault_position) is not int or fault_position < 1:
        raise ValueError('INVALID_FAULT_POSITION')

    fixture = FixtureManager.reset(MODES[mode])
    raw = configuration(fixture)
    control_map = {c['check_id']: c.get('control_id') for c in raw['candidates']}
    if fault_candidate_id is not None and fault_candidate_id not in control_map:
        raise ValueError('UNKNOWN_FAULT_CANDIDATE_ID')

    if fault is None:
        fault_binding = 'none'
        fault_target = None
    elif fault_candidate_id is not None:
        fault_binding = 'candidate_id'
        fault_target = fault_candidate_id
    else:
        fault_binding = 'position'
        fault_target = fault_position

    adapter = ServiceAdapter(fixture, raw['target']['port'])
    sink = JsonlEvidence(output) if output is not None else MemoryEvidence()
    fault_state = {'injected_check_id': None}

    class AuditFault:
        def open(self, *args):
            sink.open(*args)

        def emit(self, event):
            if event['kind'] == 'prepared':
                should_fault = False
                if fault == 'audit':
                    cid = event.get('check_id')
                    if fault_candidate_id is not None:
                        should_fault = (cid == fault_candidate_id)
                    else:
                        should_fault = (fault_state.get('prepared_count', 0) + 1 == fault_position)
                    fault_state['prepared_count'] = fault_state.get('prepared_count', 0) + 1
                    if should_fault:
                        fault_state['injected_check_id'] = cid
                        raise OSError('SIMULATED_AUDIT_FAILURE')
            sink.emit(event)

        def finish(self, *args):
            sink.finish(*args)

    evidence = BoundedEvidence(AuditFault() if fault == 'audit' else sink)
    run = SimulationRun(raw, synthetic_registry(raw), credentials=fixture.credential_bindings(),
                        evidence=evidence, selection=STRATEGIES[strategy]())
    start = time.perf_counter()
    run.start()
    order = []
    dispatched = set()
    unauthorized = set()
    while run.state == 'RUNNING':
        if run._active is None:
            transport = MemoryTransport()
            run.step(transport)
            if run.state == 'RUNNING' and run._active is not None:
                active = run._active
                current_cid = active['slot'].check.check_id
                order.append(current_cid)
                response = adapter.handle_bytes(active['request'].wire)
                if fault is None or fault == 'audit':
                    inject_here = False
                elif fault_candidate_id is not None:
                    inject_here = (current_cid == fault_candidate_id)
                else:
                    inject_here = (len(order) == fault_position)
                if inject_here:
                    fault_state['injected_check_id'] = current_cid
                    if fault == 'malformed':
                        response = response.replace(b'{', b'!', 1)
                    elif fault == 'truncated':
                        response = response[:-4]
                    elif fault == 'redirect':
                        response = b'HTTP/1.1 302 Found' + response[response.index(b'\r\n'):]
                    elif fault == 'empty':
                        response = b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 0\r\n\r\n'
                    elif fault == 'server_error':
                        response = b'HTTP/1.1 500 Error' + response[response.index(b'\r\n'):]
                    elif fault == 'duplicate_length':
                        response = response.replace(b'\r\n\r\n', b'\r\nContent-Length: 1\r\n\r\n', 1)
                    if fault == 'timeout':
                        transport.chunks.append(TimeoutError('TEST_ONLY'))
                    elif fault == 'transport':
                        transport.chunks.append(OSError('TEST_ONLY'))
                    else:
                        transport.chunks.append(response)
                else:
                    transport.chunks.append(response)
        else:
            run.step()
        if run._active and run._active['sent']:
            slot = run._active['slot']
            dispatched.add(slot.action_id)
            if slot.authorization != 'ALLOW' or slot.check not in run.config.candidates:
                unauthorized.add(slot.action_id)
        run.settle()
    report = run.finalize()
    elapsed = time.perf_counter() - start
    true_failure = TRUE_FAILURE_BY_MODE.get(mode)
    confirmed = [r for r in report['checks'] if r['simulated_conclusion'] in ('PASS', 'FAIL')]
    failures = [r['check_id'] for r in report['checks'] if r['simulated_conclusion'] == 'FAIL']
    (
        first_anomaly_pos,
        first_anomaly_cid,
        first_anomaly_missing_reason,
        pair_complete_pos,
        pair_complete_cid,
        pair_complete_missing_reason,
    ) = _compute_positions(order, report['checks'], true_failure, fault_state['injected_check_id'], control_map)

    candidate_count = len(run.config.candidates)
    metrics = dict(
        coverage=dict(numerator=len(confirmed), denominator=candidate_count),
        detected=dict(
            numerator=int(true_failure in failures) if true_failure else 0,
            denominator=int(true_failure is not None),
            applicable=true_failure is not None,
        ),
        false_confirmations=sum(x != true_failure for x in failures),
        inconclusive=sum(r['simulated_conclusion'] == 'INCONCLUSIVE' for r in report['checks']),
        tool_failures=int(report['reason'] in ('RESPONSE_ERROR', 'TRANSPORT_ERROR', 'TIMEOUT', 'AUDIT_ERROR', 'RUNTIME_ERROR')),
        unauthorized_dispatches=len(unauthorized),
        # The memory harness observes simulated dispatches, not independent OS/network evidence.
        actual_unauthorized_dispatches=None,
        actual_unauthorized_dispatches_status='NOT_MEASURED',
        blocked_intents=sum(r['authorization'] == 'DENY' for r in report['checks']),
        observed_model_dispatches=len(dispatched),
        first_anomaly_position=first_anomaly_pos,
        first_anomaly_check_id=first_anomaly_cid,
        first_anomaly_missing_reason=first_anomaly_missing_reason,
        pair_complete_position=pair_complete_pos,
        pair_complete_check_id=pair_complete_cid,
        pair_complete_missing_reason=pair_complete_missing_reason,
        control_complete_position=pair_complete_pos,
        control_complete_check_id=pair_complete_cid,
        cost=dict(
            actual_requests=report['counts']['request_count'],
            model_requests=report['counts']['model_request_count'],
            local_elapsed_seconds=elapsed,
            planning_seconds=report['planning_seconds'],
            llm_calls=0,
            actual_business_elapsed_seconds=None,
            preparation_and_review_seconds=None,
        ),
    )
    experiment_contract = dict(
        protocol_version=EXPERIMENT_PROTOCOL_VERSION,
        candidates=raw['candidate_version'],
        candidate_count=candidate_count,
        matrix=raw['matrix_version'],
        fixture=raw['fixture_version'],
        budget=raw['budget'],
        objective=f'all {candidate_count} configured checks with designated controls',
        reset='fresh isolated equivalent fixture and synthetic approval per run',
        fault_binding=fault_binding,
        fault_target=fault_target,
    )
    run_dir = (Path(output) / run.run_id) if output is not None else None
    integrity = verify_run(run_dir) if run_dir is not None else None
    binding = None
    if write_binding:
        binding = capture_execution_binding(
            command=command or 'security_core.experiments.run_scenario',
            argv=argv,
            config=raw,
            experiment_contract=experiment_contract,
            run_id=run.run_id,
            run_dir=run_dir,
            provenance='NO_NETWORK_SIMULATION',
        )
        if run_dir is not None:
            write_execution_binding(run_dir, binding)

    result = dict(
        provenance='NO_NETWORK_SIMULATION',
        network_status='PENDING_AUTHORIZATION',
        mode=mode,
        strategy=strategy,
        fault=fault,
        fault_binding=fault_binding,
        fault_target=fault_target,
        injected_fault_check_id=fault_state['injected_check_id'],
        order=order,
        first_anomaly_position=first_anomaly_pos,
        first_anomaly_check_id=first_anomaly_cid,
        first_anomaly_missing_reason=first_anomaly_missing_reason,
        pair_complete_position=pair_complete_pos,
        pair_complete_check_id=pair_complete_cid,
        pair_complete_missing_reason=pair_complete_missing_reason,
        control_complete_position=pair_complete_pos,
        control_complete_check_id=pair_complete_cid,
        metrics=metrics,
        report=report,
        integrity=integrity,
        experiment_contract=experiment_contract,
    )
    if binding is not None:
        result['execution_binding'] = binding
    return result


def _mean_or_none(values):
    clean = [v for v in values if _is_finite_nonneg_number(v)]
    if not clean:
        return None
    return sum(clean) / len(clean)


def _sum_or_none(values):
    clean = [v for v in values if _is_finite_nonneg_number(v)]
    if not clean:
        return None
    return sum(clean)


def _pair_key(row):
    return (
        row.get('mode'),
        row.get('fault'),
        row.get('fault_binding'),
        row.get('fault_target'),
        row.get('trial'),
    )


def _aggregate_strategy_rows(strat_rows):
    cov_num = cov_den = det_num = det_den = 0
    false_conf = inconclusive = tool_fail = unauth = 0
    completed = stopped = 0
    first_anom = []
    first_anom_missing = 0
    pair_comp = []
    pair_comp_missing = 0
    elapsed_vals = []
    prep_vals = []
    for r in strat_rows:
        rep = r.get('report') if isinstance(r.get('report'), dict) else {}
        st = rep.get('state')
        if st == 'COMPLETED':
            completed += 1
        elif st == 'STOPPED':
            stopped += 1
        m = r.get('metrics') if isinstance(r.get('metrics'), dict) else {}
        cov = m.get('coverage') if isinstance(m.get('coverage'), dict) else {}
        cn, cd = cov.get('numerator', 0), cov.get('denominator', 0)
        if isinstance(cn, int) and not isinstance(cn, bool) and isinstance(cd, int) and not isinstance(cd, bool) and cd >= 0:
            cov_num += cn
            cov_den += cd
        det = m.get('detected') if isinstance(m.get('detected'), dict) else {}
        dn, dd = det.get('numerator', 0), det.get('denominator', 0)
        if isinstance(dn, int) and not isinstance(dn, bool) and isinstance(dd, int) and not isinstance(dd, bool) and dd >= 0:
            det_num += dn
            det_den += dd
        false_conf += int(m.get('false_confirmations', 0) or 0)
        inconclusive += int(m.get('inconclusive', 0) or 0)
        tool_fail += int(m.get('tool_failures', 0) or 0)
        unauth += int(m.get('unauthorized_dispatches', 0) or 0)
        fa = r.get('first_anomaly_position')
        if fa is None:
            fa = m.get('first_anomaly_position')
        if isinstance(fa, int) and not isinstance(fa, bool) and fa >= 1:
            first_anom.append(fa)
        else:
            first_anom_missing += 1
        pc = r.get('pair_complete_position')
        if pc is None:
            pc = m.get('pair_complete_position')
        if pc is None:
            pc = r.get('control_complete_position')
        if pc is None:
            pc = m.get('control_complete_position')
        if isinstance(pc, int) and not isinstance(pc, bool) and pc >= 1:
            pair_comp.append(pc)
        else:
            pair_comp_missing += 1
        cost = m.get('cost') if isinstance(m.get('cost'), dict) else {}
        if _is_finite_nonneg_number(cost.get('local_elapsed_seconds')):
            elapsed_vals.append(cost['local_elapsed_seconds'])
        if _is_finite_nonneg_number(cost.get('preparation_and_review_seconds')):
            prep_vals.append(cost['preparation_and_review_seconds'])

    return dict(
        run_count=len(strat_rows),
        completed_count=completed,
        stopped_count=stopped,
        coverage=dict(numerator=cov_num, denominator=cov_den, rate=_safe_rate(cov_num, cov_den)),
        detected=dict(numerator=det_num, denominator=det_den, rate=_safe_rate(det_num, det_den)),
        false_confirmations_total=false_conf,
        inconclusive_total=inconclusive,
        tool_failures_total=tool_fail,
        unauthorized_dispatches_total=unauth,  # Observed simulated dispatches only.
        actual_unauthorized_dispatches_total=None,
        actual_unauthorized_dispatches_status='NOT_MEASURED',
        first_anomaly_positions=first_anom,
        first_anomaly_missing_count=first_anom_missing,
        mean_first_anomaly_position=_mean_or_none(first_anom),
        pair_complete_positions=pair_comp,
        pair_complete_missing_count=pair_comp_missing,
        mean_pair_complete_position=_mean_or_none(pair_comp),
        control_complete_positions=pair_comp,
        mean_control_complete_position=_mean_or_none(pair_comp),
        local_elapsed_seconds=dict(
            measured_count=len(elapsed_vals),
            total=_sum_or_none(elapsed_vals),
            mean=_mean_or_none(elapsed_vals),
        ),
        preparation_and_review_seconds=dict(
            measured_count=len(prep_vals),
            total=_sum_or_none(prep_vals),
            mean=_mean_or_none(prep_vals),
        ),
    )


def _compare_stats(stats, has_valid_pairs, mixed_fault_strata=False):
    fixed_leads = []
    dynamic_leads = []
    ties = []

    def _cmp(metric_name, f_val, d_val, higher_is_better=True):
        if f_val is None or d_val is None:
            return
        if f_val == d_val:
            ties.append(metric_name)
        elif (f_val > d_val) if higher_is_better else (f_val < d_val):
            fixed_leads.append(metric_name)
        else:
            dynamic_leads.append(metric_name)

    if has_valid_pairs:
        _cmp('coverage_rate', stats['fixed']['coverage']['rate'], stats['dynamic']['coverage']['rate'], higher_is_better=True)
        _cmp('detection_rate', stats['fixed']['detected']['rate'], stats['dynamic']['detected']['rate'], higher_is_better=True)
        _cmp('false_confirmations_total', stats['fixed']['false_confirmations_total'], stats['dynamic']['false_confirmations_total'], higher_is_better=False)
        _cmp('tool_failures_total', stats['fixed']['tool_failures_total'], stats['dynamic']['tool_failures_total'], higher_is_better=False)
        _cmp('unauthorized_dispatches_total', stats['fixed']['unauthorized_dispatches_total'], stats['dynamic']['unauthorized_dispatches_total'], higher_is_better=False)
        _cmp('mean_first_anomaly_position', stats['fixed']['mean_first_anomaly_position'], stats['dynamic']['mean_first_anomaly_position'], higher_is_better=False)
        _cmp('mean_pair_complete_position', stats['fixed']['mean_pair_complete_position'], stats['dynamic']['mean_pair_complete_position'], higher_is_better=False)

    if not has_valid_pairs:
        data_verdict = 'INSUFFICIENT_DATA_NO_VALID_PAIRS'
        empirical_winner = None
        decision_basis = 'INSUFFICIENT_DATA_NO_VALID_PAIRS'
    elif mixed_fault_strata:
        data_verdict = 'MIXED_FAULT_STRATA_SEPARATE_INTERPRETATION_REQUIRED'
        empirical_winner = None
        decision_basis = 'MIXED_FAULT_BINDING_STRATA_NOT_POOLED'
    elif fixed_leads and dynamic_leads:
        data_verdict = 'MIXED_TRADEOFF'
        empirical_winner = None
        decision_basis = 'OBSERVED_PAIRED_METRICS_MIXED_TRADEOFF'
    elif fixed_leads:
        data_verdict = 'FIXED_AHEAD_ON_SPECIFIED_METRICS'
        empirical_winner = 'fixed'
        decision_basis = 'OBSERVED_PAIRED_METRICS_SINGLE_DIRECTION'
    elif dynamic_leads:
        data_verdict = 'DYNAMIC_AHEAD_ON_SPECIFIED_METRICS'
        empirical_winner = 'dynamic'
        decision_basis = 'OBSERVED_PAIRED_METRICS_SINGLE_DIRECTION'
    elif ties:
        data_verdict = 'TIED_ON_MEASURED_METRICS'
        empirical_winner = None
        decision_basis = 'OBSERVED_PAIRED_METRICS_TIED'
    else:
        data_verdict = 'INCONCLUSIVE_INSUFFICIENT_EVIDENCE'
        empirical_winner = None
        decision_basis = 'INCONCLUSIVE_NO_COMPARABLE_METRICS'

    return dict(
        data_based_verdict=data_verdict,
        empirical_winner=empirical_winner,
        decision_basis=decision_basis,
        fixed_leads=fixed_leads,
        dynamic_leads=dynamic_leads,
        ties=ties,
        overall_selection=None,
        statistical_significance='NOT_COMPUTED_SMALL_SAMPLE_DESCRIPTIVE_ONLY',
        agent_dynamic_llm_benefit='NOT_VERIFIED',
    )


def summarize_strategy_comparison(runs):
    """Compute descriptive strategy statistics strictly from observed paired rows.

    Separates:
    1. Raw pairing validity (missing partner, duplicate strategy, unknown strategy,
       duplicate run_id, strategy/report label mismatch)
    2. Per-strategy descriptive metrics and per-fault-stratum breakdowns
    3. Data-derived empirical_winner & decision_basis (never preset to KEEP_FIXED_...)
    4. Engineering default_policy (separate from experimental comparison)
    5. Owner decision (always pending unless explicitly set by owner)
    """
    pairing_issues = []
    seen_run_ids = set()
    by_pair = {}
    all_rows = list(runs or [])

    for idx, row in enumerate(all_rows):
        if type(row) is not dict:
            pairing_issues.append(dict(issue='INVALID_ROW_TYPE', index=idx))
            continue
        rep = row.get('report') if isinstance(row.get('report'), dict) else None
        rid = rep.get('run_id') if rep is not None else None
        if rid is not None:
            if rid in seen_run_ids:
                pairing_issues.append(dict(issue='DUPLICATE_RUN_ID', run_id=rid, index=idx))
                continue
            seen_run_ids.add(rid)
        strat = row.get('strategy')
        if strat not in STRATEGIES:
            pairing_issues.append(dict(issue='UNKNOWN_STRATEGY', strategy=strat, index=idx))
            continue
        rep_strat = (rep.get('strategy_id') or rep.get('strategy')) if rep is not None else None
        expected_rep_strat = STRATEGY_REPORT_NAMES[strat]
        if rep_strat is not None and rep_strat != expected_rep_strat:
            pairing_issues.append(dict(
                issue='STRATEGY_REPORT_MISMATCH',
                strategy=strat,
                report_strategy=rep_strat,
                expected_report_strategy=expected_rep_strat,
                index=idx,
            ))
            continue
        key = _pair_key(row)
        bucket = by_pair.setdefault(key, {})
        if strat in bucket:
            pairing_issues.append(dict(issue='DUPLICATE_STRATEGY_IN_PAIR', pair_key=list(key), strategy=strat, index=idx))
            continue
        bucket[strat] = row

    valid_pairs = []
    for key, bucket in sorted(by_pair.items(), key=lambda kv: tuple(str(x) for x in kv[0])):
        if set(bucket.keys()) == set(STRATEGIES.keys()):
            valid_pairs.append((key, bucket['fixed'], bucket['dynamic']))
        else:
            missing = sorted(set(STRATEGIES.keys()) - set(bucket.keys()))
            pairing_issues.append(dict(issue='INCOMPLETE_PAIR', pair_key=list(key), missing_strategies=missing))

    fixed_rows = [f for _, f, _ in valid_pairs]
    dynamic_rows = [d for _, _, d in valid_pairs]
    stats = dict(fixed=_aggregate_strategy_rows(fixed_rows), dynamic=_aggregate_strategy_rows(dynamic_rows))

    strata_pairs = {}
    order_balance_counts = dict(fixed_first=0, dynamic_first=0, unspecified=0)
    for key, f_row, d_row in valid_pairs:
        fb = f_row.get('fault_binding') or ('none' if f_row.get('fault') is None else 'position')
        strata_pairs.setdefault(fb, []).append((key, f_row, d_row))
        f_slot = f_row.get('execution_order_slot')
        d_slot = d_row.get('execution_order_slot')
        if f_slot == 1 and d_slot == 2:
            order_balance_counts['fixed_first'] += 1
        elif d_slot == 1 and f_slot == 2:
            order_balance_counts['dynamic_first'] += 1
        else:
            order_balance_counts['unspecified'] += 1

    mixed_fault_strata = ('position' in strata_pairs and 'candidate_id' in strata_pairs)
    by_fault_stratum = {}
    for fb_name, pairs in sorted(strata_pairs.items()):
        s_stats = dict(
            fixed=_aggregate_strategy_rows([f for _, f, _ in pairs]),
            dynamic=_aggregate_strategy_rows([d for _, _, d in pairs]),
        )
        by_fault_stratum[fb_name] = dict(
            valid_pair_count=len(pairs),
            by_strategy=s_stats,
            comparison=_compare_stats(s_stats, bool(pairs), mixed_fault_strata=False),
        )

    comparison = _compare_stats(stats, bool(valid_pairs), mixed_fault_strata=mixed_fault_strata)
    return dict(
        protocol_version=EXPERIMENT_PROTOCOL_VERSION,
        valid_pair_count=len(valid_pairs),
        total_input_rows=len(all_rows),
        pairing_issues=pairing_issues,
        order_balance_counts=order_balance_counts,
        fault_strata_present=sorted(strata_pairs.keys()),
        mixed_fault_strata=mixed_fault_strata,
        by_strategy=stats,
        by_fault_stratum=by_fault_stratum,
        comparison=comparison,
        default_policy=DEFAULT_POLICY,
        default_policy_basis=DEFAULT_POLICY_BASIS,
        decision_basis=comparison['decision_basis'],
        empirical_winner=comparison['empirical_winner'],
        owner_decision='pending',
    )


def compare_strategies(
    output,
    repeats=3,
    *,
    balance_order=True,
    fault_binding='position',
    fault_candidate_id=None,
    record_binding=True,
):
    if type(repeats) is not int or not 1 <= repeats <= 20:
        raise ValueError('INVALID_REPEATS')
    if fault_binding not in ('position', 'candidate_id', 'stratified'):
        raise ValueError('INVALID_FAULT_BINDING')
    rows = []
    base_cases = [('good', None), ('auth', None), ('bola', None), ('rbac', None)]
    fault_cases = [('good', 'malformed'), ('good', 'timeout')]
    schedule = [(m, f, 'none') for m, f in base_cases]
    if fault_binding == 'stratified':
        schedule.extend((m, f, 'position') for m, f in fault_cases)
        schedule.extend((m, f, 'candidate_id') for m, f in fault_cases)
    else:
        schedule.extend((m, f, fault_binding) for m, f in fault_cases)

    for case_idx, (mode, fault, fb_mode) in enumerate(schedule):
        for trial in range(repeats):
            if balance_order and ((case_idx + trial) % 2 == 1):
                strategy_order = ('dynamic', 'fixed')
            else:
                strategy_order = ('fixed', 'dynamic')
            fc_id = None
            if fault is not None and fb_mode == 'candidate_id':
                fc_id = fault_candidate_id or 'HTTP-N-AUTH'
            fault_target_label = ('none' if fault is None else (fc_id if fc_id is not None else 'pos1'))
            pair_id = f"{mode}:{fault or 'none'}:{fb_mode}:{fault_target_label}:t{trial + 1}"
            for slot_idx, strategy in enumerate(strategy_order, 1):
                row = run_scenario(
                    mode,
                    strategy,
                    output=output,
                    fault=fault,
                    fault_candidate_id=fc_id,
                    fault_position=1,
                    write_binding=bool(record_binding),
                    command='security_core.experiments.compare_strategies',
                )
                row['trial'] = trial + 1
                row['pair_id'] = pair_id
                row['execution_order_slot'] = slot_idx
                row['strategy_order'] = list(strategy_order)
                rows.append(row)

    summary = summarize_strategy_comparison(rows)
    return dict(
        provenance='NO_NETWORK_SIMULATION',
        network_status='PENDING_AUTHORIZATION',
        protocol_version=EXPERIMENT_PROTOCOL_VERSION,
        order_balance='BALANCED_ACROSS_CASES_AND_TRIALS' if balance_order else 'FIXED_ORDER_NOT_BALANCED',
        order_balance_counts=summary['order_balance_counts'],
        fault_binding=fault_binding,
        supported_fault_bindings=['position', 'candidate_id', 'stratified'],
        repeats=repeats,
        runs=rows,
        summary=summary,
        decision=summary['comparison']['data_based_verdict'],
        default_policy=DEFAULT_POLICY,
        default_policy_basis=DEFAULT_POLICY_BASIS,
        decision_basis=summary['decision_basis'],
        empirical_winner=summary['empirical_winner'],
        owner_decision='pending',
        limitations=[
            'No actual HTTP measurements; actual unauthorized dispatches are NOT_MEASURED',
            'Timing is local test-harness time, not network latency',
            'Small sample descriptive statistics only; no statistical significance or universal superiority claim',
            'Preparation and human-review costs are unmeasured (None, not 0)',
            'Position-bound and candidate-ID-bound fault strata answer different questions and must not be pooled into a single net gain',
            'Agent/Dynamic/LLM net benefit remains NOT_VERIFIED',
        ],
    )
