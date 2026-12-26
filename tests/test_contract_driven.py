"""Independent-input stage-2 contract adapter, runtime and mutation regressions."""
import contextlib
import copy
import io
import json
from pathlib import Path
import tempfile
import unittest

from security_core.delivery import main
from security_core.evidence import JsonlEvidence
from security_core.evidence_verification import verify_run_evidence
from security_core.http.contract_driven import (
    INPUT_BINDING_NAME, _assemble_reviewed_run, compile_bundle, encode, plan, reviewed_run,
    verify_input_binding,
)
from security_core.http.declarative_fixture import DeclarativeFixture
from security_core.http.openapi_contract import local_bytes, parse_openapi, sha256
from security_core.models import InvalidInput

EXAMPLES = Path(__file__).resolve().parents[1] / 'examples' / 'contract_driven'
NAMES = ('openapi', 'oracle', 'fixture', 'approval')


def blobs(name='warehouse'):
    return tuple((EXAMPLES / name / (part + '.json')).read_bytes() for part in NAMES)


def mutable(name='warehouse'):
    return [json.loads(data.decode('utf-8')) for data in blobs(name)]


def resign(documents):
    """Synthetic test operator explicitly reselects modified bytes; no true approval."""
    contents = tuple(encode(row) for row in documents[:3])
    approval = copy.deepcopy(documents[3])
    approval['input_sha256'] = {name: sha256(data) for name, data in zip(NAMES, contents)}
    return (*contents, encode(approval))


def run_all(run):
    if run.start():
        scope = run.snapshot
        candidates = sorted(scope.candidate_ids(),
                            key=lambda cid: (scope.candidate(cid).expected == 'DENY', cid))
        for cid in candidates:
            if not run.submit_id(cid):
                raise AssertionError('approved proposal rejected')
        for _ in range(4 * len(candidates) + 2):
            if run.state != 'RUNNING':
                break
            run.step()
    return run.finalize()


def conclusions(report):
    return {row['check_id']: (row['simulated_conclusion'], row['assertion'])
            for row in report['checks']}


class LeakyHandler(DeclarativeFixture):
    """Bug exists in response behavior only, not the oracle or declaration."""
    __slots__ = ()

    def handle(self, wire):
        target, action, bearer = self._request(wire)
        reference = self._identity(bearer)
        resource = next(row for row in self._data.resources if row.target == target)
        if reference is not None and reference not in resource.allowed:
            return self._response(200, resource.fields, action)
        return super().handle(wire)


class OverdenyHandler(DeclarativeFixture):
    __slots__ = ()

    def handle(self, wire):
        target, action, bearer = self._request(wire)
        reference = self._identity(bearer)
        resource = next(row for row in self._data.resources if row.target == target)
        if reference is not None and reference in resource.allowed:
            return self._response(403, self._data.denied_403, action)
        return super().handle(wire)


class WrongBodyHandler(DeclarativeFixture):
    """A 200 containing the denial body is neither a passing denial nor exposure."""
    __slots__ = ()

    def handle(self, wire):
        target, action, bearer = self._request(wire)
        reference = self._identity(bearer)
        resource = next(row for row in self._data.resources if row.target == target)
        if reference is not None and reference not in resource.allowed:
            return self._response(200, self._data.denied_403, action)
        return super().handle(wire)


def mutant(compiled, cls):
    # Trusted test-only fault injection. Public reviewed_run reconstructs the
    # fixture from immutable inputs and does not accept an arbitrary handler.
    prior = compiled.fixture
    service = cls(prior._data, port=prior._port, source_hashes=dict(prior._source_hashes))
    assert service.canonical_digest() == prior.canonical_digest()
    return compiled._replace(fixture=service)


class ContractDrivenTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def invoke(self, command, name, output=None, selected=None, run=None):
        args = [command]
        for part in NAMES:
            args += ['--' + part, str(EXAMPLES / name / (part + '.json'))]
        if selected is not None:
            args += ['--approved-sha256', selected]
        if output is not None:
            args += ['--output', str(output)]
        if run is not None:
            args += ['--run', str(run)]
        with contextlib.redirect_stdout(io.StringIO()) as visible:
            code = main(args)
        return code, json.loads(visible.getvalue())

    def test_three_distinct_contracts_through_product_cli(self):
        expected_counts = {'warehouse':4, 'schedule':4, 'library':5}
        fingerprints = set()
        operations = set()
        for name, amount in expected_counts.items():
            with self.subTest(name=name):
                source = blobs(name)
                operations.add(tuple(e.endpoint_id for e in parse_openapi(source[0]).endpoints))
                code, preview = self.invoke('contract-plan', name)
                self.assertEqual(code, 0)
                self.assertEqual(preview['state'], 'REVIEW_REQUIRED')
                self.assertFalse(preview['network_requests_permitted'])
                self.assertFalse(preview['approval_verified'])
                code, result = self.invoke('contract-offline', name, self.root / name, sha256(source[3]))
                self.assertEqual(code, 0)
                self.assertEqual(result['state'], 'COMPLETED')
                self.assertEqual(result['provenance'], 'NO_NETWORK_SIMULATION')
                self.assertEqual(result['simulated_result_counts'],
                                 dict(PASS=amount, FAIL=0, INCONCLUSIVE=0))
                self.assertEqual(result['integrity'], 'VERIFIED')
                self.assertEqual(result['consistency'], 'CONSISTENT')
                self.assertEqual(result['input_binding'], 'CONSISTENT')
                code, binding = self.invoke('contract-check', name, run=result['evidence_directory'])
                self.assertEqual(code, 0)
                self.assertEqual(binding['input_binding'], 'CONSISTENT')
                self.assertEqual(binding['binding'], result['binding'])
                self.assertEqual(binding['binding']['input_sha256'],
                                 {part: sha256(data) for part, data in zip(NAMES,source)})
                self.assertFalse(binding['approval_at_execution_verified'])
                self.assertEqual(result['report']['contract_digest'], preview['contract_digest'])
                self.assertEqual(result['report']['counts']['request_count'], 0)
                self.assertEqual(result['report']['counts']['model_request_count'], amount)
                self.assertFalse(result['approval_verified'])
                self.assertIsNone(result['overall_verdict'])
                self.assertEqual(result['human_signoff'], 'pending')
                self.assertTrue(all(row['execution'] == 'NOT_EXECUTED' and
                                    row['conclusion'] == 'INCONCLUSIVE'
                                    for row in result['report']['checks']))
                checked = verify_run_evidence(Path(result['evidence_directory']))
                self.assertEqual(checked['integrity'], 'VERIFIED')
                self.assertEqual(checked['consistency'], 'CONSISTENT')
                fingerprints.add(preview['contract_digest'])
        self.assertEqual(len(fingerprints), 3)
        self.assertEqual(len(operations), 3)

    def test_unapproved_cell_excluded_and_controller_rejects_unknown(self):
        source = blobs('schedule')
        bundle = compile_bundle(*source)
        run = reviewed_run(bundle, selected_approval_sha256=sha256(source[3]))
        self.assertNotIn('feb-not-reviewed', run.snapshot.candidate_ids())
        self.assertTrue(run.start())
        self.assertTrue(run.submit_id('feb-not-reviewed'))
        for _ in range(8):
            run.step()
        report = run.finalize()
        self.assertEqual(report['checks'][0]['authorization'], 'DENY')
        self.assertEqual(report['reviewed_counts']['fixture_handled_count'], 0)
        self.assertEqual(report['counts']['model_request_count'], 0)

    def test_explicit_digest_wrong_never_creates_output(self):
        path = self.root / 'no-output'
        code, result = self.invoke('contract-offline', 'library', path, '0' * 64)
        self.assertEqual((code, result['error']), (2, 'EXPLICIT_APPROVAL_DIGEST_REQUIRED'))
        self.assertFalse(path.exists())

    def test_raw_input_change_rejects_prior_approval(self):
        source = list(blobs())
        source[0] += b' '
        with self.assertRaisesRegex(InvalidInput, 'APPROVAL_INPUT_DIGEST_MISMATCH'):
            compile_bundle(*source)

    def test_expired_approval_rejected(self):
        with self.assertRaisesRegex(InvalidInput, 'EXPIRED_SYNTHETIC_APPROVAL'):
            compile_bundle(*blobs(), now=1893456001)

    def test_recompile_ignores_caller_supplied_compiled_handler(self):
        source = blobs()
        bundle = mutant(compile_bundle(*source), LeakyHandler)._replace(document=b'forged')
        run = reviewed_run(bundle, selected_approval_sha256=sha256(source[3]))
        report = run_all(run)
        self.assertTrue(all(row['simulated_conclusion'] == 'PASS' for row in report['checks']))

    def test_independent_behavioral_disclosure_mutant_not_preflight_failure(self):
        source = blobs()
        bundle = compile_bundle(*source)
        changed = mutant(bundle, LeakyHandler)
        run = _assemble_reviewed_run(changed, selected_approval_sha256=sha256(source[3]),
                                     evidence=JsonlEvidence(self.root))
        report = run_all(run)
        self.assertEqual(report['contract_digest'], plan(bundle)['contract_digest'])
        self.assertEqual(conclusions(report)['south-washer-other'],
                         ('FAIL','CONFIRMED_DISCLOSURE'))
        self.assertEqual(conclusions(report)['south-washer-control'], ('PASS','AUTHORIZED_CONTENT'))
        self.assertEqual(verify_run_evidence(self.root/run.run_id)['consistency'],'CONSISTENT')

    def test_independent_behavioral_overdenial_mutant_and_missing_control(self):
        source = blobs()
        bundle = compile_bundle(*source)
        run = _assemble_reviewed_run(mutant(bundle, OverdenyHandler),
                                     selected_approval_sha256=sha256(source[3]))
        report = run_all(run)
        self.assertEqual(conclusions(report)['north-bolt-owner'],
                         ('FAIL','CONFIRMED_OVERDENIAL'))
        self.assertEqual(conclusions(report)['north-bolt-guest'],
                         ('INCONCLUSIVE','MISSING_CONTROL'))

    def test_wrong_body_mutant_is_inconclusive_not_fabricated_disclosure(self):
        source = blobs()
        bundle = compile_bundle(*source)
        run = _assemble_reviewed_run(mutant(bundle, WrongBodyHandler),
                                     selected_approval_sha256=sha256(source[3]))
        result = conclusions(run_all(run))
        self.assertEqual(result['south-washer-other'], ('INCONCLUSIVE','UNEXPECTED_RESPONSE'))

    def test_inconsistent_oracle_is_preflight_error_not_discovered_vulnerability(self):
        docs = mutable()
        docs[1]['cases'][0]['expected_fields']['quantity'] = '173'
        with self.assertRaisesRegex(InvalidInput, 'INDEPENDENT_ORACLE_FIXTURE_MISMATCH'):
            compile_bundle(*resign(docs))

    def test_revocation_between_preparation_and_dispatch_never_handles(self):
        source = blobs()
        run = reviewed_run(compile_bundle(*source), selected_approval_sha256=sha256(source[3]))
        run.start()
        run.submit_id('north-bolt-owner')
        run.step()
        run.step()
        run.revoke()
        run.step()
        report = run.finalize()
        self.assertEqual(report['state'],'STOPPED')
        self.assertEqual(report['reviewed_counts']['dispatch_accepted_count'],0)
        self.assertEqual(report['reviewed_counts']['fixture_handled_count'],0)

    def test_projected_evidence_has_no_fixture_credentials(self):
        source = blobs()
        bundle = compile_bundle(*source)
        run = _assemble_reviewed_run(bundle, selected_approval_sha256=sha256(source[3]),
                                     evidence=JsonlEvidence(self.root))
        report = run_all(run)
        recorded = b''.join((self.root/run.run_id/name).read_bytes() for name in
                            ('events.jsonl','manifest.json','report.json'))
        for secret in bundle.fixture.credentials().values():
            self.assertNotIn(secret.encode(), recorded)
        self.assertNotIn(b'Southern Depot', (self.root/run.run_id/'report.json').read_bytes())
        self.assertEqual(report['counts']['request_count'],0)

    def test_tampering_original_run_bytes_is_not_consistent(self):
        source = blobs()
        run = reviewed_run(compile_bundle(*source), selected_approval_sha256=sha256(source[3]),
                           evidence=JsonlEvidence(self.root))
        run_all(run)
        path = self.root/run.run_id/'events.jsonl'
        path.write_bytes(path.read_bytes().replace(b'AUTHORIZED_CONTENT', b'BROKEN_CONTENT', 1))
        checked = verify_run_evidence(self.root/run.run_id)
        self.assertNotEqual(checked['consistency'],'CONSISTENT')

    def test_input_binding_index_tampering_and_missing_fail_closed(self):
        source = blobs()
        code, result = self.invoke('contract-offline', 'warehouse', self.root,sha256(source[3]))
        self.assertEqual(code,0)
        directory = Path(result['evidence_directory'])
        index = directory / INPUT_BINDING_NAME
        before = index.read_bytes()
        verified = verify_input_binding(directory, *source)
        self.assertEqual(verified['input_binding'],'CONSISTENT')
        altered = json.loads(before.decode('utf-8'))
        altered['input_sha256']['oracle'] = '0'*64
        index.write_bytes(encode(altered))
        with self.assertRaisesRegex(InvalidInput,'INPUT_BINDING_INDEX_MISMATCH'):
            verify_input_binding(directory,*source)
        # Three-file V2 format remains valid; this is a separate extra gate.
        self.assertEqual(verify_run_evidence(directory)['consistency'],'CONSISTENT')
        index.unlink()
        code, _ = self.invoke('contract-check','warehouse',run=directory)
        self.assertNotEqual(code,0)

    def test_input_binding_recomputed_with_other_semantically_equal_source_bytes(self):
        source = blobs()
        code,result=self.invoke('contract-offline','warehouse',self.root,sha256(source[3]))
        self.assertEqual(code,0)
        directory=Path(result['evidence_directory'])
        changed = list(source)
        changed[0] += b' '
        chosen = json.loads(changed[3].decode('utf-8'))
        chosen['input_sha256']['openapi'] = sha256(changed[0])
        changed[3] = encode(chosen)
        with self.assertRaisesRegex(InvalidInput,'INPUT_SCOPE_BINDING_MISMATCH'):
            verify_input_binding(directory,*changed)

    def test_historical_binding_read_only_does_not_require_unexpired_approval(self):
        from unittest.mock import patch
        source = blobs()
        code,result=self.invoke('contract-offline','warehouse',self.root,sha256(source[3]))
        self.assertEqual(code,0)
        directory=Path(result['evidence_directory'])
        with patch('security_core.http.contract_driven.time.time', return_value=2000000000):
            checked = verify_input_binding(directory,*source)
            self.assertEqual(checked['input_binding'],'CONSISTENT')
            self.assertFalse(checked['approval_at_execution_verified'])
            with self.assertRaisesRegex(InvalidInput,'EXPIRED_SYNTHETIC_APPROVAL'):
                compile_bundle(*source)
        # No original file modified by the checker.
        self.assertEqual(verify_run_evidence(directory)['verification_id'],result['verification_id'])

    def test_fail_closed_variants(self):
        def api(doc):
            return doc[0]['paths']['/stock/{warehouse}/{sku}']['get']
        def identical_case(doc):
            doc[1]['cases'].append(dict(doc[1]['cases'][0],check_id='duplicate-cell'))
        def overlap(doc):
            doc[0]['paths']['/stock/north/{sku}']={'get':{'operationId':'ambiguous',
                    'parameters':[api(doc)['parameters'][1],api(doc)['parameters'][2]],
                    'responses':{'200':{'description':'OK'}}}}
        def duplicate_operation(doc):
            doc[0]['paths']['/other']={'get':{'operationId':'inventory.inspect',
                    'parameters':[],'responses':{'200':{'description':'OK'}}}}
        variants = {
            'external server':lambda d:d[0]['servers'][0].update(url='https://example.invalid:443'),
            'DNS name':lambda d:d[0]['servers'][0].update(url='http://localhost:18761'),
            'port zero':lambda d:d[0]['servers'][0].update(url='http://127.0.0.1:0'),
            'IPv6':lambda d:d[0]['servers'][0].update(url='http://[::1]:18761'),
            'server path':lambda d:d[0]['servers'][0].update(url='http://127.0.0.1:18761/v1'),
            'multiple servers':lambda d:d[0]['servers'].append(dict(url=d[0]['servers'][0]['url'])),
            'write method':lambda d:d[0]['paths']['/stock/{warehouse}/{sku}'].update(post=api(d)),
            'operation ref':lambda d:api(d).update({'$ref':'https://example.invalid/schema'}),
            'missing enum':lambda d:api(d)['parameters'][0]['schema'].pop('enum'),
            'duplicate enum':lambda d:api(d)['parameters'][0]['schema']['enum'].append('north'),
            'optional query':lambda d:api(d)['parameters'][2].update(required=False),
            'path injection enum':lambda d:api(d)['parameters'][0]['schema']['enum'].append('../x'),
            'duplicate operation':duplicate_operation,
            'route overlap':overlap,
            'undeclared response':lambda d:api(d)['responses'].pop('403'),
            'unknown operation':lambda d:d[1]['cases'][0].update(operation_id='missing'),
            'unknown identity':lambda d:d[1]['cases'][0].update(identity_ref='missing'),
            'foreign path value':lambda d:d[1]['cases'][0]['path_params'].update(warehouse='west'),
            'extra query':lambda d:d[1]['cases'][0]['query'].update(extra='x'),
            'missing query':lambda d:d[1]['cases'][0]['query'].clear(),
            'duplicate matrix cell':identical_case,
            'unknown control':lambda d:d[1]['cases'][2].update(control_id='missing'),
            'different control target':lambda d:d[1]['cases'][2].update(control_id='north-bolt-owner'),
            'control not approved':lambda d:d[3]['approved_case_ids'].remove('south-washer-control'),
            'bad approval mode':lambda d:d[3].update(mode='real-http'),
            'unknown approval id':lambda d:d[3]['approved_case_ids'].append('missing'),
            'duplicate approval id':lambda d:d[3]['approved_case_ids'].append('north-bolt-owner'),
            'over budget':lambda d:d[3]['budget'].update(max_checks=1),
            'parallel budget':lambda d:d[3]['budget'].update(concurrency=2),
            'credential in expected':lambda d:d[1]['cases'][0]['expected_fields'].update(password='secret'),
            'shape mismatch':lambda d:d[1]['cases'][0].update(expected_fields={'quantity':18}),
            'bad evidence field':lambda d:d[1]['cases'][0]['evidence_fields'].append('missing'),
            'fixture undeclared route':lambda d:d[2]['resources'][0].update(operation_id='missing'),
            'ambiguous identity':lambda d:d[2]['identities'].append(dict(identity_ref='guest2',role='guest',credential_ref=None)),
            'fixture unknown ACL':lambda d:d[2]['resources'][0]['allowed_identities'].append('unknown'),
            'fixture duplicate identity':lambda d:d[2]['identities'].append(copy.deepcopy(d[2]['identities'][0])),
            'different contract versions':lambda d:d[2].update(contract_version='v2'),
        }
        for name, mutate in variants.items():
            with self.subTest(name=name):
                docs = mutable()
                mutate(docs)
                with self.assertRaises(InvalidInput):
                    compile_bundle(*resign(docs))

    def test_duplicate_json_and_nonfinite_rejected(self):
        source=list(blobs())
        source[0]=source[0].replace(b'"openapi": "3.0.3"',b'"openapi": "3.0.3", "openapi": "3.0.3"')
        with self.assertRaises(InvalidInput):
            parse_openapi(source[0])
        with self.assertRaises(InvalidInput):
            parse_openapi(b'{"openapi":1e400}')

    def test_external_input_paths_rejected_without_resolution(self):
        for path in ('https://example.invalid/openapi.json','\\\\example.invalid\\share\\x.json','../x.json'):
            with self.subTest(path=path),self.assertRaises(InvalidInput):
                local_bytes(path)


if __name__ == '__main__':
    unittest.main()
