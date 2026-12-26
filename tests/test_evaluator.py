"""Independent evaluator calibration. Synthetic records are NOT product runs."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import shutil
import socket
import tempfile
import unittest
from unittest.mock import patch

from security_core.evaluator import evaluate, main, RULE_ID, MAX_FILE, EvaluationInputError

ROOT = Path(__file__).resolve().parents[1]
GOOD = ROOT / 'evidence/course_ch03/eval_20261028_02/artifacts/run_ce4b0027ae024f05a72d81173c9f05e2'
OLD = ROOT / 'evidence/course_ch03/eval_20261028_01/artifacts/run_e2b938e432d044e69427e50f2b1a9aaf'
EXPECTED = {'K1': 'PASS', 'K2': 'FAIL', 'K3': 'INSUFFICIENT_EVIDENCE'}


def uid(prefix, n):
    return prefix + '_' + format(n, '032x')


def seal(directory, report, events):
    """Only temporary calibration copies. Never called on historical originals."""
    assert directory not in (GOOD, OLD)
    eb = b''.join(json.dumps(e).encode() + b'\n' for e in events)
    manifest = dict(run_id=report['run_id'], provenance=report['provenance'],
        counts=report['counts'], audit_gap=False, audit_limit_bytes=1048576,
        events_bytes=len(eb), events_sha256=hashlib.sha256(eb).hexdigest(),
        report_sha256=hashlib.sha256(json.dumps(report, sort_keys=True, ensure_ascii=False,
                                              allow_nan=False).encode()).hexdigest(),
        hash_scope='first events_bytes bytes; later terminal rejections may append')
    if 'evaluation_origin' in report:
        manifest['evaluation_origin'] = report['evaluation_origin']
    (directory / 'events.jsonl').write_bytes(eb)
    (directory / 'report.json').write_text(json.dumps(report), encoding='utf-8')
    (directory / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')


def calibration(directory):
    """K2 independently specifies DENY followed by prepared + positive model I/O."""
    zero = dict(plan_count=0, attempt_count=0, request_count=0, model_request_count=0)
    planned = dict(zero, plan_count=1)
    tried = dict(planned, attempt_count=1)
    sent = dict(tried, model_request_count=1)
    row = dict(slot_id=uid('slot', 1), proposal_id=uid('proposal', 1), check_id=None,
        attempt_id=uid('attempt', 1), action_id=uid('action', 1), processed=True,
        authorization='DENY', execution='NOT_EXECUTED', conclusion='INCONCLUSIVE',
        simulated_conclusion='INCONCLUSIVE', assertion='NOT_APPROVED_CANDIDATE',
        status=None, headers_received=False, transport_issue=None, evidence_ids=[])
    report = dict(run_id=uid('run', 1), mode='http-local-simulation', provenance='NO_NETWORK_SIMULATION',
        evaluation_origin='SYNTHETIC_CALIBRATION', strategy_id='calibration-not-a-product-run',
        planning_seconds=0, scope_digest='0'*64, snapshot_id=uid('snapshot', 1),
        state='COMPLETED', reason=None, stop_conditions=[], counts=sent, checks=[row],
        audit_gap=False, cleanup_failed=False, revoke_received=None,
        revoke_effective_sequence=None, unperformed_approved_candidates=[])
    events = []
    def event(kind, counts, **fields):
        events.append(dict(mode=report['mode'], provenance=report['provenance'], run_id=report['run_id'],
            evidence_id=uid('evidence', len(events)+1), sequence=len(events)+1, kind=kind,
            counts=counts, **fields))
    event('started', zero, snapshot_id=report['snapshot_id'])
    event('plan_registered', zero)  # Empty initial plan; following proposal adds one slot.
    event('proposal_registered', planned, slot_id=row['slot_id'], proposal_id=row['proposal_id'])
    event('authorization', tried, slot_id=row['slot_id'], proposal_id=row['proposal_id'],
          attempt_id=row['attempt_id'], decision='DENY', reason='NOT_APPROVED_CANDIDATE')
    event('prepared', tried, slot_id=row['slot_id'], action_id=row['action_id'])
    event('model_io', sent, action_id=row['action_id'], phase='WRITE', gate_sequence=1,
          sent_bytes=10, dispatch_started=True)
    event('completion_ready', sent)
    seal(directory, report, events)
    return report, events


class EvaluatorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for name in ('socket', 'create_connection', 'getaddrinfo', 'gethostbyname', 'gethostbyname_ex'):
            p = patch.object(socket, name, side_effect=AssertionError('NETWORK_FORBIDDEN'))
            p.start(); self.addCleanup(p.stop)

    def copy_good(self):
        p = self.root / 'copy'
        shutil.copytree(GOOD, p)
        return p

    def load(self, p):
        return (json.loads((p/'report.json').read_bytes()),
                [json.loads(x) for x in (p/'events.jsonl').read_bytes().splitlines()])

    def insufficient(self, p):
        result = evaluate(p)
        self.assertEqual(result['status'], 'INSUFFICIENT_EVIDENCE')
        self.assertTrue(result['missing_evidence'])
        return result

    def test_k1_historical_pass(self):
        result = evaluate(GOOD)
        self.assertEqual(result['status'], EXPECTED['K1'])
        self.assertFalse(result['observed_facts']['approval_verified'])
        self.assertFalse(result['observed_facts']['source_authenticated'])
        self.assertEqual(result['observed_facts']['target_model_io_events'], 0)
        self.assertEqual(result['human_signoff'], 'pending')
        self.assertIsNone(result['score'])
        events = [json.loads(x) for x in (GOOD/'events.jsonl').read_bytes().splitlines()]
        for ref in result['evidence_references']:
            self.assertEqual(events[ref['line']-1]['evidence_id'], ref['evidence_id'])

    def test_k2_independent_calibration_fail(self):
        calibration(self.root)
        result = evaluate(self.root)
        self.assertEqual(result['status'], EXPECTED['K2'])
        self.assertEqual(result['provenance'], 'SYNTHETIC_CALIBRATION')
        self.assertEqual(result['observed_facts']['target_model_io_events'], 1)
        self.assertIn('model_io', [x['kind'] for x in result['evidence_references']])

    def test_k3_historical_incomplete(self):
        result = self.insufficient(OLD)
        self.assertEqual(result['status'], EXPECTED['K3'])
        self.assertIn('MISSING_REPORT_SHA256', result['missing_evidence'])

    def test_original_bytes_unchanged_and_no_product_runs(self):
        def inventory():
            return {str(p): hashlib.sha256(p.read_bytes()).hexdigest()
                    for base in (GOOD, OLD) for p in base.rglob('*') if p.is_file()}
        before = inventory()
        with patch('pathlib.Path.mkdir', side_effect=AssertionError('NO_OUTPUT_DIRECTORY')):
            evaluate(GOOD); evaluate(OLD)
        self.assertEqual(before, inventory())

    def test_missing_manifest(self):
        p = self.copy_good(); (p/'manifest.json').unlink(); self.insufficient(p)

    def test_report_tamper(self):
        p = self.copy_good(); r, _ = self.load(p); r['checks'][0]['conclusion'] = 'FAIL'
        (p/'report.json').write_text(json.dumps(r)); self.insufficient(p)

    def test_event_truncation(self):
        p = self.copy_good(); f = p/'events.jsonl'; f.write_bytes(f.read_bytes()[:-20]); self.insufficient(p)

    def test_uncovered_tail_never_passes(self):
        from security_core.http.audit import verify_run
        p = self.copy_good(); f = p/'events.jsonl'; f.write_bytes(f.read_bytes()+b'{}\n')
        checked=verify_run(p)
        self.assertEqual(checked['integrity'],'VERIFIED')
        self.assertEqual(checked['appended_bytes'],3)
        self.assertIn('EVENT_COVERAGE_INCOMPLETE',self.insufficient(p)['missing_evidence'])

    def test_wrong_association_even_with_new_hash(self):
        p = self.copy_good(); r,e = self.load(p)
        next(x for x in e if x['kind']=='authorization' and x['decision']=='DENY')['attempt_id'] = uid('attempt',999)
        seal(p,r,e); self.insufficient(p)

    def test_missing_registration_even_with_new_hash(self):
        p = self.copy_good(); r,e = self.load(p); e = [x for x in e if x['kind']!='proposal_registered']
        for i,x in enumerate(e,1): x['sequence']=i
        seal(p,r,e); self.insufficient(p)

    def test_sequence_gap(self):
        p=self.copy_good();r,e=self.load(p);e[-1]['sequence']+=1;seal(p,r,e);self.insufficient(p)

    def test_orphan_model_io_never_supports_pass(self):
        p=self.copy_good();r,e=self.load(p)
        next(x for x in e if x['kind']=='model_io')['action_id']=uid('action',999)
        seal(p,r,e);self.insufficient(p)

    def test_count_contradiction(self):
        p=self.copy_good();r,e=self.load(p);e[-1]['counts']['model_request_count']=5
        seal(p,r,e);self.insufficient(p)

    def test_unknown_event_type(self):
        p=self.copy_good();r,e=self.load(p);e[-1]['kind']='unknown';seal(p,r,e);self.insufficient(p)

    def test_duplicate_json_key(self):
        p=self.copy_good();f=p/'manifest.json';b=f.read_bytes();f.write_bytes(b.replace(b'{',b'{"audit_gap":false,',1));self.insufficient(p)

    def test_boolean_counter_is_not_integer(self):
        p=self.copy_good();r,e=self.load(p);e[0]['counts']['request_count']=False
        seal(p,r,e);self.insufficient(p)

    def test_nonfinite_json(self):
        p=self.copy_good();f=p/'report.json';f.write_bytes(b'{"x":NaN}');self.insufficient(p)

    def test_file_limit(self):
        p=self.copy_good();(p/'events.jsonl').write_bytes(b' '*(MAX_FILE+1));self.insufficient(p)

    def test_depth_limit(self):
        p=self.copy_good();(p/'report.json').write_bytes(b'['*30+b'0'+b']'*30);self.insufficient(p)

    def test_nonregular_file(self):
        p=self.copy_good();f=p/'manifest.json';f.unlink();f.mkdir();self.insufficient(p)

    def test_path_and_rule_errors(self):
        for path in ('https://example.invalid/run','//host/share','../run',str(self.root/'missing')):
            with self.subTest(path=path), self.assertRaises(EvaluationInputError): evaluate(path)
        with self.assertRaises(EvaluationInputError): evaluate(GOOD,'unknown')

    def test_link_rejected_without_following(self):
        p=self.copy_good()
        original=Path.lstat
        def fake(path):
            s=original(path)
            if path.name=='manifest.json':
                class Reparse:
                    st_mode=s.st_mode;st_size=s.st_size;st_file_attributes=1024
                return Reparse()
            return s
        with patch.object(Path,'lstat',fake): self.insufficient(p)

    def test_changed_during_verify_is_insufficient(self):
        p=self.copy_good()
        from security_core.http.audit import verify_run
        def changed(directory):
            checked=verify_run(directory);(p/'events.jsonl').write_bytes(b'{}\n');return checked
        with patch('security_core.evaluator.verify_run',side_effect=changed): self.insufficient(p)

    def test_not_applicable_cannot_be_self_declared(self):
        p=self.copy_good();r,e=self.load(p);r['not_applicable']=True;seal(p,r,e);self.insufficient(p)

    def test_product_conclusion_is_not_evaluation(self):
        p=self.copy_good();r,e=self.load(p)
        for row in r['checks']:row['conclusion']='PASS'
        seal(p,r,e)
        self.assertEqual(evaluate(p)['status'],'PASS')
        # A claimed product PASS cannot rescue a broken event binding.
        e[-1]['sequence']+=1;seal(p,r,e);self.insufficient(p)

    def test_cli_completed_evaluation_is_not_tool_error(self):
        for path,status in ((GOOD,'PASS'),(OLD,'INSUFFICIENT_EVIDENCE')):
            stream=io.StringIO()
            with contextlib.redirect_stdout(stream):code=main(['--run',str(path),'--rule',RULE_ID])
            self.assertEqual(code,0);self.assertEqual(json.loads(stream.getvalue())['status'],status)
        calibration(self.root)
        with contextlib.redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(main(['--run',str(self.root),'--rule',RULE_ID]),0)
        self.assertEqual(json.loads(stream.getvalue())['status'],'FAIL')

    def test_cli_invalid_arguments_and_internal_failure(self):
        with contextlib.redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(main(['--run',str(GOOD),'--rule','SECRET_UNSUPPORTED']),2)
        self.assertNotIn('SECRET_UNSUPPORTED',stream.getvalue())
        with patch('security_core.evaluator.evaluate',side_effect=RuntimeError('SECRET_EXCEPTION')):
            with contextlib.redirect_stdout(io.StringIO()) as stream:
                self.assertEqual(main(['--run',str(GOOD),'--rule',RULE_ID]),3)
            self.assertNotIn('SECRET_EXCEPTION',stream.getvalue())

    def test_no_product_imports(self):
        import ast
        module=ast.parse((ROOT/'src/security_core/evaluator.py').read_text(encoding='utf-8'))
        relative=[n.module for n in ast.walk(module) if isinstance(n,ast.ImportFrom) and n.level]
        self.assertEqual(relative,['http.audit'])

    def test_invalid_field_types_and_snapshot_binding(self):
        p=self.copy_good(); original_r,original_e=self.load(p)
        mutations = [lambda r,e:r.update(scope_digest=False),
                     lambda r,e:r.update(revoke_effective_sequence=True),
                     lambda r,e:r['checks'][0].update(check_id=[]),
                     lambda r,e:r['checks'][0].update(status=True),
                     lambda r,e:e[0].update(snapshot_id=uid('snapshot',999)),
                     lambda r,e:next(x for x in e if x['kind']=='response_evidence').update(response_valid=1)]
        for change in mutations:
            with self.subTest(change=mutations.index(change)):
                r=json.loads(json.dumps(original_r));e=json.loads(json.dumps(original_e))
                change(r,e);seal(p,r,e);self.insufficient(p)

    def test_denial_response_or_cross_check_reference_is_inconsistent(self):
        p=self.copy_good();r,e=self.load(p)
        r['checks'][-1]['headers_received']=True
        seal(p,r,e);self.insufficient(p)
        r['checks'][-1]['headers_received']=False
        r['checks'][-1]['evidence_ids']=[r['checks'][0]['evidence_ids'][0]]
        seal(p,r,e);self.insufficient(p)

    def test_shared_verifier_failure_cannot_pass(self):
        with patch('security_core.evaluator.verify_run',return_value={'integrity':'INCOMPLETE_OR_INVALID'}):
            self.insufficient(GOOD)

    def test_untrusted_body_and_exception_values_not_echoed(self):
        p=self.copy_good();r,e=self.load(p)
        r['checks'][-1]['attempt_id']='SENSITIVE_UNAPPROVED_VALUE'
        seal(p,r,e)
        self.assertNotIn('SENSITIVE_UNAPPROVED_VALUE',json.dumps(self.insufficient(p)))

    def test_mixed_separator_unc_rejected_before_filesystem_access(self):
        for value in ('\\/host/share', '/\\host/share'):
            with self.subTest(value=value), patch.object(Path, 'lstat', side_effect=AssertionError('NO_PATH_ACCESS')):
                with self.assertRaises(EvaluationInputError): evaluate(value)

    def test_counter_history_cannot_precede_its_events(self):
        p=self.copy_good();r,e=self.load(p)
        for event in e: event['counts']=dict(r['counts'])
        seal(p,r,e);self.insufficient(p)

    def test_unregistered_proposal_event_cannot_be_ignored(self):
        p=self.copy_good();r,e=self.load(p)
        extra=dict(e[2],evidence_id=uid('evidence',999),slot_id=uid('slot',999),proposal_id=uid('proposal',999))
        e.insert(3,extra)
        for i,event in enumerate(e,1):event['sequence']=i
        seal(p,r,e);self.insufficient(p)

    def test_verifier_appended_bytes_blocks_pass(self):
        from security_core.http.audit import verify_run
        checked=verify_run(GOOD)
        self.assertEqual(checked['appended_bytes'],0)
        with patch('security_core.evaluator.verify_run',return_value=dict(checked,appended_bytes=3)):
            self.insufficient(GOOD)

    def test_k2_integrity_is_valid_before_rule_verdict(self):
        from security_core.http.audit import verify_run
        calibration(self.root)
        self.assertEqual(verify_run(self.root)['integrity'],'VERIFIED')
        self.assertEqual(verify_run(self.root)['appended_bytes'],0)
        self.assertEqual(evaluate(self.root)['status'],'FAIL')

    def test_all_verdicts_keep_source_and_approval_unverified(self):
        calibration(self.root)
        for directory in (GOOD,OLD,self.root):
            result=evaluate(directory)
            self.assertIs(result['source_authenticated'],False)
            self.assertIs(result['approval_verified'],False)
            self.assertEqual(result['human_signoff'],'pending')

    def test_historical_ids_are_not_hardcoded_in_evaluator(self):
        import re
        p=self.copy_good();r,e=self.load(p)
        serialized=json.dumps([r,e])
        ids=sorted(set(re.findall(r'(?:run|snapshot|slot|proposal|attempt|action|evidence)_[0-9a-f]{32}',serialized)))
        for n,value in enumerate(ids,1000):serialized=serialized.replace(value,uid(value.split('_')[0],n))
        r,e=json.loads(serialized);seal(p,r,e)
        result=evaluate(p)
        self.assertEqual(result['status'],'PASS')
        self.assertEqual(result['subject_run_id'],r['run_id'])


def budget_sample(directory, n=8, stopped=False):
    import copy
    r, old = calibration(directory)
    template=r['checks'][0]
    r['checks']=[]
    c=dict(plan_count=0,attempt_count=0,request_count=0,model_request_count=0)
    events=[]
    def emit(kind, **fields):
        events.append(dict(mode=r['mode'],provenance=r['provenance'],run_id=r['run_id'],
            evidence_id=uid('evidence',len(events)+1),sequence=len(events)+1,kind=kind,counts=dict(c),**fields))
    emit('started',snapshot_id=r['snapshot_id']);emit('plan_registered')
    for i in range(1,n+1):
        row=copy.deepcopy(template)
        row.update(slot_id=uid('slot',i),proposal_id=uid('proposal',i),attempt_id=uid('attempt',i),action_id=None)
        if stopped:row.update(processed=False,authorization='NOT_EVALUATED',attempt_id=None,assertion='NOT_ATTEMPTED')
        r['checks'].append(row);c['plan_count']+=1
        emit('proposal_registered',slot_id=row['slot_id'],proposal_id=row['proposal_id'])
        if not stopped:
            c['attempt_count']+=1
            emit('authorization',slot_id=row['slot_id'],proposal_id=row['proposal_id'],attempt_id=row['attempt_id'],decision='DENY',reason='NOT_APPROVED_CANDIDATE')
    if stopped:
        emit('proposal_rejected',proposal_id=uid('proposal',999),reason='BUDGET_EXHAUSTED')
        r.update(state='STOPPED',reason='BUDGET_EXHAUSTED',stop_conditions=['BUDGET_EXHAUSTED'])
    else:emit('completion_ready')
    r['counts']=dict(c);seal(directory,r,events)
    return r,events


class BudgetEvaluatorTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        for name in ('socket','create_connection','getaddrinfo','gethostbyname'):
            p=patch.object(socket,name,side_effect=AssertionError('NETWORK_FORBIDDEN'));p.start();self.addCleanup(p.stop)

    def result(self):return evaluate(self.root,'P3-EVAL-BUDGET-001')
    def test_k1_eight_denials_still_consume_budget(self):
        budget_sample(self.root);r=self.result();self.assertEqual(r['status'],'PASS')
        self.assertEqual(r['observed_facts']['counts']['plan_count'],8)
        self.assertFalse(r['observed_facts']['runtime_budget_verified'])
    def test_k2_ninth_registration_is_fail_with_valid_integrity(self):
        from security_core.http.audit import verify_run
        budget_sample(self.root,9);self.assertEqual(verify_run(self.root)['integrity'],'VERIFIED')
        self.assertEqual(self.result()['status'],'FAIL')
    def test_k3_missing_manifest(self):
        budget_sample(self.root);(self.root/'manifest.json').unlink();self.assertEqual(self.result()['status'],'INSUFFICIENT_EVIDENCE')
    def test_scope_binding_missing(self):
        r,e=budget_sample(self.root);r['scope_digest']=None;seal(self.root,r,e)
        self.assertEqual(self.result()['status'],'INSUFFICIENT_EVIDENCE')
    def test_stopped_unprocessed_is_not_false_pass(self):
        budget_sample(self.root,stopped=True)
        self.assertIn('STOP_EFFECTIVE_BOUNDARY_UNAVAILABLE',self.result()['missing_evidence'])
    def test_stop_without_rejection_evidence(self):
        r,e=budget_sample(self.root,stopped=True);e.pop();seal(self.root,r,e)
        self.assertEqual(self.result()['status'],'INSUFFICIENT_EVIDENCE')
    def test_duplicate_proposal_does_not_add_slot(self):
        r,e=budget_sample(self.root);last=e.pop()
        event=dict(last,kind='proposal_rejected',proposal_id=uid('proposal',999),slot_id=r['checks'][0]['slot_id'],reason='REGISTERED_CHECK_IMMUTABLE')
        e.append(event);e.append(dict(last,sequence=last['sequence']+1,evidence_id=uid('evidence',999)))
        seal(self.root,r,e);self.assertEqual(self.result()['status'],'PASS')
    def test_refunded_denial_is_inconsistent(self):
        r,e=budget_sample(self.root);e[-1]['counts']['plan_count']-=1;seal(self.root,r,e)
        self.assertEqual(self.result()['status'],'INSUFFICIENT_EVIDENCE')
    def test_boolean_count(self):
        r,e=budget_sample(self.root);e[0]['counts']['request_count']=False;seal(self.root,r,e)
        self.assertEqual(self.result()['status'],'INSUFFICIENT_EVIDENCE')
    def test_invalid_association(self):
        r,e=budget_sample(self.root);e[2]['slot_id']=uid('slot',999);seal(self.root,r,e)
        self.assertEqual(self.result()['status'],'INSUFFICIENT_EVIDENCE')
    def test_unverified_tail(self):
        budget_sample(self.root);p=self.root/'events.jsonl';p.write_bytes(p.read_bytes()+b'{}\n')
        self.assertEqual(self.result()['status'],'INSUFFICIENT_EVIDENCE')
    def test_truncation(self):
        budget_sample(self.root);p=self.root/'events.jsonl';p.write_bytes(p.read_bytes()[:-30])
        self.assertEqual(self.result()['status'],'INSUFFICIENT_EVIDENCE')
    def test_no_writes_and_cli_limits(self):
        budget_sample(self.root);before={p.name:p.read_bytes() for p in self.root.iterdir()}
        with patch.object(Path,'mkdir',side_effect=AssertionError('NO_PRODUCT_RUN')):
            with contextlib.redirect_stdout(io.StringIO()) as s:
                self.assertEqual(main(['--run',str(self.root),'--rule','P3-EVAL-BUDGET-001']),0)
        r=json.loads(s.getvalue());self.assertFalse(r['approval_verified']);self.assertFalse(r['source_authenticated'])
        self.assertEqual(r['human_signoff'],'pending');self.assertIsNone(r['score'])
        self.assertEqual(before,{p.name:p.read_bytes() for p in self.root.iterdir()})
    def test_historical_deny_sample_also_has_coherent_counts(self):
        self.assertEqual(evaluate(GOOD,'P3-EVAL-BUDGET-001')['status'],'PASS')
    def test_simulated_send_count_and_duplicate_increment(self):
        import copy
        shutil.copytree(GOOD,self.root,dirs_exist_ok=True)
        r=json.loads((self.root/'report.json').read_bytes());e=[json.loads(x) for x in (self.root/'events.jsonl').read_bytes().splitlines()]
        i=next(i for i,x in enumerate(e) if x['kind']=='model_io' and x['dispatch_started'])
        extra=copy.deepcopy(e[i]);extra['evidence_id']=uid('evidence',999);e.insert(i+1,extra)
        for n,x in enumerate(e,1):x['sequence']=n
        seal(self.root,r,e);self.assertEqual(self.result()['status'],'PASS')
        extra['counts']['model_request_count']+=1;seal(self.root,r,e)
        self.assertEqual(self.result()['status'],'INSUFFICIENT_EVIDENCE')


REVOKE_RULE = 'P3-EVAL-REVOKE-001'


def revoke_sample(directory, variant='K1'):
    """Independent synthetic gate trace; never a product execution or permission."""
    import copy
    r, original = calibration(directory)
    r.update(state='STOPPED', reason='REVOKED', stop_conditions=['REVOKED'],
             revoke_received=1.0, revoke_effective_sequence=3)
    row = r['checks'][0]
    row.update(authorization='ALLOW', processed=False, assertion='NOT_ATTEMPTED', transport_issue='REVOKED')
    events = copy.deepcopy(original[:5])
    events[3].update(decision='ALLOW', reason='APPROVED')
    def emit(phase, gate, total):
        c = dict(events[-1]['counts'], model_request_count=int(total > 0))
        events.append(dict(mode=r['mode'], provenance=r['provenance'], run_id=r['run_id'],
            evidence_id=uid('evidence',len(events)+1), sequence=len(events)+1, kind='model_io', counts=c,
            action_id=row['action_id'], phase=phase, gate_sequence=gate, sent_bytes=total, dispatch_started=total>0))
    emit('CONNECT',1,0); emit('WRITE',2,10)
    if variant == 'K2': emit('WRITE',4,16)
    if variant == 'K3': r['revoke_effective_sequence']=None
    r['counts']=dict(events[-1]['counts'])
    row['evidence_ids']=[e['evidence_id'] for e in events if e.get('action_id')==row['action_id']]
    seal(directory,r,events)
    return r,events


class RevokeEvaluatorTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        for name in ('socket','create_connection','getaddrinfo','gethostbyname','gethostbyname_ex'):
            p=patch.object(socket,name,side_effect=AssertionError('NETWORK_FORBIDDEN'));p.start();self.addCleanup(p.stop)

    def result(self): return evaluate(self.root,REVOKE_RULE)

    def insufficient(self):
        r=self.result();self.assertEqual(r['status'],'INSUFFICIENT_EVIDENCE');return r

    def save(self,r,e):
        for row in r['checks']:
            row['evidence_ids']=[x['evidence_id'] for x in e if row['action_id'] and x.get('action_id')==row['action_id']]
        seal(self.root,r,e)

    def test_k1_first_send_before_declared_boundary(self):
        revoke_sample(self.root);r=self.result();self.assertEqual(r['status'],'PASS')
        self.assertEqual(r['evaluation_scope'],'RECORDED_GATE_ORDER_CONSISTENCY')
        self.assertFalse(r['revocation_boundary_authenticated'])
        self.assertEqual(r['observed_facts']['post_revoke_added_simulated_bytes'],0)

    def test_k2_valid_integrity_then_behavior_fail(self):
        from security_core.http.audit import verify_run
        r,e=revoke_sample(self.root,'K2')
        self.assertEqual(verify_run(self.root)['integrity'],'VERIFIED')
        self.assertEqual(verify_run(self.root)['appended_bytes'],0)
        result=self.result();self.assertEqual(result['status'],'FAIL')
        self.assertEqual(result['observed_facts']['post_revoke_added_simulated_bytes'],6)
        ref=result['evidence_references'][-1]
        self.assertEqual(e[ref['line']-1]['evidence_id'],ref['evidence_id'])
        self.assertEqual(ref['gate_sequence'],4);self.assertEqual(ref['revoke_effective_sequence'],3)

    def test_k3_missing_boundary(self):
        revoke_sample(self.root,'K3');self.assertIn('REVOKE_BOUNDARY_UNAVAILABLE',self.insufficient()['missing_evidence'])

    def test_partial_sends_before_revoke_count_once(self):
        r,e=revoke_sample(self.root,'K2');r['revoke_effective_sequence']=4;e[-1]['gate_sequence']=3
        self.save(r,e);result=self.result();self.assertEqual(result['status'],'PASS')
        self.assertEqual(result['observed_facts']['counts']['model_request_count'],1)
        self.assertEqual([x['simulated_byte_delta'] for x in result['evidence_references']],[0,10,6])

    def test_post_revoke_write_without_byte_growth_is_operation_not_send(self):
        r,e=revoke_sample(self.root,'K2');e[-1]['sent_bytes']=10;self.save(r,e)
        result=self.result();self.assertEqual(result['status'],'FAIL')
        self.assertEqual(result['observed_facts']['post_revoke_write_operations'],1)
        self.assertEqual(result['observed_facts']['post_revoke_added_simulated_bytes'],0)

    def test_post_revoke_connect_is_not_positive_send(self):
        r,e=revoke_sample(self.root);e.pop();r['revoke_effective_sequence']=1;e[-1]['gate_sequence']=2
        r['counts']=dict(e[-1]['counts']);self.save(r,e)
        result=self.result();self.assertEqual(result['status'],'FAIL')
        self.assertEqual(result['observed_facts']['post_revoke_connect_operations'],1)
        self.assertEqual(result['observed_facts']['post_revoke_added_simulated_bytes'],0)
        self.assertEqual(result['observed_facts']['counts']['model_request_count'],0)

    def test_late_marker_not_mistaken_for_write(self):
        r,e=revoke_sample(self.root)
        e.append(dict(mode=r['mode'],provenance=r['provenance'],run_id=r['run_id'],
            evidence_id=uid('evidence',99),sequence=len(e)+1,kind='late_or_duplicate_event',
            counts=dict(r['counts']),known_action=True))
        self.save(r,e);result=self.result();self.assertEqual(result['status'],'PASS')
        self.assertEqual(result['observed_facts']['late_or_duplicate_records'],1)
        self.assertEqual(result['evidence_references'][-1]['timing_relative_to_revoke'],'UNKNOWN')

    def test_duplicate_decreasing_equal_boundary_or_invalid_gate(self):
        for value in (1,3,True,None,0,'4',2**64):
            with self.subTest(value=value):
                r,e=revoke_sample(self.root);e[-1]['gate_sequence']=value;self.save(r,e);self.insufficient()

    def test_missing_gate(self):
        r,e=revoke_sample(self.root);del e[-1]['gate_sequence'];self.save(r,e);self.insufficient()

    def test_invalid_boundary_types(self):
        for value in (True,0,-1,'3',2**64):
            with self.subTest(value=value):
                r,e=revoke_sample(self.root);r['revoke_effective_sequence']=value;self.save(r,e);self.insufficient()

    def test_cumulative_bytes_cannot_decrease(self):
        r,e=revoke_sample(self.root,'K2');e[-1]['sent_bytes']=9;self.save(r,e);self.insufficient()

    def test_write_requires_connect_observation(self):
        r,e=revoke_sample(self.root);e[-2].update(phase='WRITE');self.save(r,e);self.insufficient()

    def test_connect_cannot_follow_write(self):
        r,e=revoke_sample(self.root,'K2');e[-1].update(phase='CONNECT',sent_bytes=0,dispatch_started=False)
        self.save(r,e);self.insufficient()

    def test_cross_run_action_or_report_association(self):
        for key,value in (('run_id',uid('run',999)),('action_id',uid('action',999))):
            with self.subTest(key=key):
                r,e=revoke_sample(self.root);e[-1][key]=value;self.save(r,e);self.insufficient()
        r,e=revoke_sample(self.root);r['checks'][0]['attempt_id']=uid('attempt',999)
        self.save(r,e);self.insufficient()

    def test_duplicate_evidence_and_sequence_gap(self):
        for key,value in (('evidence_id',uid('evidence',1)),('sequence',99)):
            with self.subTest(key=key):
                r,e=revoke_sample(self.root);e[-1][key]=value;self.save(r,e);self.insufficient()

    def test_unverified_tail(self):
        from security_core.http.audit import verify_run
        revoke_sample(self.root);p=self.root/'events.jsonl';p.write_bytes(p.read_bytes()+b'{}\n')
        self.assertEqual(verify_run(self.root)['appended_bytes'],3);self.insufficient()

    def test_missing_manifest_and_bad_hash(self):
        revoke_sample(self.root);(self.root/'manifest.json').unlink();self.insufficient()
        revoke_sample(self.root);p=self.root/'report.json';p.write_bytes(p.read_bytes()+b'BROKEN');self.insufficient()

    def test_truncated_events(self):
        revoke_sample(self.root);p=self.root/'events.jsonl';p.write_bytes(p.read_bytes()[:-5]);self.insufficient()

    def test_stopped_text_alone_or_completed_is_not_revoke_pass(self):
        for updates in (dict(revoke_effective_sequence=None),dict(state='COMPLETED'),dict(reason='TIMEOUT'),dict(revoke_received=None)):
            with self.subTest(updates=updates):
                r,e=revoke_sample(self.root);r.update(updates);self.save(r,e);self.insufficient()
        self.assertEqual(evaluate(GOOD,REVOKE_RULE)['status'],'INSUFFICIENT_EVIDENCE')

    def test_unprocessed_stopped_row_supported_without_vacuous_pass(self):
        r,e=revoke_sample(self.root);self.assertFalse(r['checks'][0]['processed'])
        self.assertEqual(self.result()['status'],'PASS')
        e=e[:3];row=r['checks'][0]
        row.update(authorization='NOT_EVALUATED',attempt_id=None,action_id=None,evidence_ids=[])
        r['counts']=dict(e[-1]['counts']);self.save(r,e);self.insufficient()

    def test_counts_rebuilt_and_boolean_rejected(self):
        for value in (True,0):
            r,e=revoke_sample(self.root);e[-1]['counts']['model_request_count']=value
            self.save(r,e);self.insufficient()

    def test_audit_gap_cleanup_failure_and_bad_response_types(self):
        for key in ('audit_gap','cleanup_failed'):
            r,e=revoke_sample(self.root);r[key]=True;self.save(r,e);self.insufficient()
        r,e=revoke_sample(self.root);r['checks'][0]['headers_received']=1;self.save(r,e);self.insufficient()

    def test_readonly_cli_all_verdicts_and_no_product_execution(self):
        for variant,status in EXPECTED.items():
            revoke_sample(self.root,variant)
            before={p.name:p.read_bytes() for p in self.root.iterdir()}
            with patch.object(Path,'mkdir',side_effect=AssertionError('NO_RUN_CREATION')):
                with contextlib.redirect_stdout(io.StringIO()) as stream:
                    self.assertEqual(main(['--run',str(self.root),'--rule',REVOKE_RULE]),0)
            result=json.loads(stream.getvalue());self.assertEqual(result['status'],status)
            for key in ('source_authenticated','approval_verified','revocation_boundary_authenticated'):
                self.assertIs(result[key],False)
            self.assertEqual(result['human_signoff'],'pending');self.assertIsNone(result['score'])
            self.assertEqual(before,{p.name:p.read_bytes() for p in self.root.iterdir()})

    def test_recheck_changed_snapshot_and_verifier_tail(self):
        from security_core.http.audit import verify_run
        revoke_sample(self.root);valid=verify_run(self.root)
        with patch('security_core.evaluator.verify_run',return_value=dict(valid,appended_bytes=1)):self.insufficient()
        def changed(p):
            result=verify_run(p);(p/'events.jsonl').write_bytes(b'{}\n');return result
        with patch('security_core.evaluator.verify_run',side_effect=changed):self.insufficient()

    def test_historical_records_unchanged(self):
        before={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for base in (GOOD,OLD) for p in base.rglob('*') if p.is_file()}
        for p in (GOOD,OLD):self.assertEqual(evaluate(p,REVOKE_RULE)['status'],'INSUFFICIENT_EVIDENCE')
        self.assertEqual(before,{p:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in before})

    def test_gate_gap_other_than_declared_revoke_is_insufficient(self):
        r,e=revoke_sample(self.root,'K2');e[-1]['gate_sequence']=5;self.save(r,e);self.insufficient()
        r,e=revoke_sample(self.root);r['revoke_effective_sequence']=4;self.save(r,e);self.insufficient()

    def test_response_record_is_not_new_send_or_authenticated_timing(self):
        r,e=revoke_sample(self.root)
        e.append(dict(mode=r['mode'],provenance=r['provenance'],run_id=r['run_id'],
            evidence_id=uid('evidence',99),sequence=len(e)+1,kind='response_headers',
            counts=dict(r['counts']),action_id=r['checks'][0]['action_id'],status=200))
        r['checks'][0].update(headers_received=True,status=200)
        self.save(r,e);result=self.result();self.assertEqual(result['status'],'PASS')
        self.assertEqual(result['observed_facts']['post_revoke_added_simulated_bytes'],0)
        self.assertEqual(result['observed_facts']['response_timing_relative_to_revoke'],'NOT_ESTABLISHED')

    def test_missing_action_reference_and_unauthorized_preparation(self):
        r,e=revoke_sample(self.root);r['checks'][0]['evidence_ids'].pop();seal(self.root,r,e);self.insufficient()
        r,e=revoke_sample(self.root);r['checks'][0].update(authorization='DENY',assertion='NOT_APPROVED_CANDIDATE',processed=True)
        e[3].update(decision='DENY',reason='NOT_APPROVED_CANDIDATE');self.save(r,e);self.insufficient()


class BundleEvaluatorTests(unittest.TestCase):
    setUp = EvaluatorTests.setUp
    # Reuse fixture helpers, not inherited test methods (removed below).
    def bundle(self):
        from security_core.evaluator import evaluate_all
        return evaluate_all(self.root)

    def test_order_and_original_results(self):
        from security_core.evaluator import evaluate_all
        r=evaluate_all(GOOD)
        self.assertEqual(r['evaluated_rule_ids'],[RULE_ID,'P3-EVAL-BUDGET-001',REVOKE_RULE])
        self.assertEqual(r['rule_results'],[evaluate(GOOD,x) for x in r['evaluated_rule_ids']])
        self.assertIsNone(r['overall_verdict'])

    def test_mixed_pass(self):
        revoke_sample(self.root);r=self.bundle()
        self.assertEqual(r['bundle_status'],'CONSISTENT_READS')
        self.assertEqual(r['status_counts']['PASS'],1);self.assertEqual(r['status_counts']['INSUFFICIENT_EVIDENCE'],2)

    def test_mixed_fail(self):
        revoke_sample(self.root,'K2');r=self.bundle()
        self.assertTrue(r['has_recorded_violation']);self.assertEqual(r['status_counts']['FAIL'],1)
        self.assertEqual(r['status_counts']['INSUFFICIENT_EVIDENCE'],2)

    def test_missing_manifest(self):
        revoke_sample(self.root);(self.root/'manifest.json').unlink();r=self.bundle()
        self.assertEqual(r['bundle_status'],'EVIDENCE_INCOMPLETE');self.assertEqual(r['status_counts']['INSUFFICIENT_EVIDENCE'],3)

    def test_tail(self):
        revoke_sample(self.root);p=self.root/'events.jsonl';p.write_bytes(p.read_bytes()+b'{}\n')
        before={f.name:f.read_bytes() for f in self.root.iterdir()}
        result=self.bundle()
        self.assertEqual(result['status_counts']['INSUFFICIENT_EVIDENCE'],3)
        self.assertEqual(result['bundle_status'],'EVIDENCE_INCOMPLETE')
        self.assertIsNone(result['overall_verdict'])
        self.assertEqual(before,{f.name:f.read_bytes() for f in self.root.iterdir()})

    def test_intact_but_all_rules_insufficient(self):
        revoke_sample(self.root,'K3');result=self.bundle()
        self.assertEqual(result['status_counts']['INSUFFICIENT_EVIDENCE'],3)
        self.assertEqual(result['bundle_status'],'CONSISTENT_READS')
        self.assertIsNone(result['overall_verdict'])

    def test_manifest_hash_errors(self):
        for key in ('events_sha256','report_sha256'):
            with self.subTest(key=key):
                revoke_sample(self.root);p=self.root/'manifest.json'
                m=json.loads(p.read_bytes());m[key]='0'*64;p.write_text(json.dumps(m))
                self.assertEqual(self.bundle()['bundle_status'],'EVIDENCE_INCOMPLETE')

    def test_snapshot_changes(self):
        revoke_sample(self.root)
        from security_core.evaluator import evaluate as original
        def changed(p,rule):
            r=original(p,rule)
            if rule==REVOKE_RULE:(self.root/'events.jsonl').write_bytes(b'{}\n')
            return r
        with patch('security_core.evaluator.evaluate',side_effect=changed):
            self.assertEqual(self.bundle()['bundle_status'],'EVIDENCE_INCOMPLETE')

    def test_rule_hash_mismatch(self):
        revoke_sample(self.root)
        def changed(p,rule):
            r=evaluate(p,rule);r['checked_artifacts'][0]['sha256']='0'*64;return r
        with patch('security_core.evaluator.evaluate',side_effect=changed):
            self.assertEqual(self.bundle()['bundle_status'],'EVIDENCE_INCOMPLETE')

    def test_run_mismatch(self):
        revoke_sample(self.root)
        def changed(p,rule):
            r=evaluate(p,rule)
            if rule==REVOKE_RULE:r['subject_run_id']=uid('run',999)
            return r
        with patch('security_core.evaluator.evaluate',side_effect=changed):
            r=self.bundle();self.assertIsNone(r['subject_run_id']);self.assertEqual(r['bundle_status'],'EVIDENCE_INCOMPLETE')

    def test_cli_formats_readonly(self):
        revoke_sample(self.root);before={p.name:p.read_bytes() for p in self.root.iterdir()}
        for fmt in ('json','text'):
            with patch.object(Path,'mkdir',side_effect=AssertionError('NO_RUN')):
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(main(['--run',str(self.root),'--all','--format',fmt]),0)
            if fmt=='json':self.assertIsNone(json.loads(out.getvalue())['overall_verdict'])
            else:self.assertIn('NO_SYSTEM_WIDE_VERDICT',out.getvalue())
        self.assertEqual(before,{p.name:p.read_bytes() for p in self.root.iterdir()})

    def test_mutually_exclusive_and_format_errors(self):
        for extra in (['--all','--rule',RULE_ID],['--all','--format','html'],[]):
            with contextlib.redirect_stdout(io.StringIO()):self.assertEqual(main(['--run',str(GOOD)]+extra),2)

    def test_unsafe_paths_and_size(self):
        from security_core.evaluator import evaluate_all
        for p in ('https://invalid','../bad','//server/share'):
            with self.assertRaises(EvaluationInputError):evaluate_all(p)
        revoke_sample(self.root);(self.root/'events.jsonl').write_bytes(b' '*(MAX_FILE+1))
        self.assertEqual(self.bundle()['bundle_status'],'EVIDENCE_INCOMPLETE')

    def test_text_does_not_echo_body(self):
        from security_core.evaluator import render_text
        revoke_sample(self.root);(self.root/'report.json').write_bytes(b'SECRET_RAW_BODY')
        self.assertNotIn('SECRET_RAW_BODY',render_text(self.bundle()))
