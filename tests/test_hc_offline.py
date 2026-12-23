"""HC-01 offline counterexamples; no external service or runtime network."""
import copy
import hashlib
import json
import unittest
from dataclasses import replace
from unittest.mock import patch

from security_core.experiments import (
    configuration, synthetic_registry, run_scenario, summarize_strategy_comparison,
)
from security_core.http.contract import HttpConfig
from security_core.http.protocol import build_request
from security_core.http.reviewed_fixture import FixturePort
from security_core.http.reviewed_snapshot import build_snapshot
from security_core.http.reviewed_contract import _bind_reviewed_contract
from security_core.mock_api import FixtureManager, Mode
from security_core.models import InvalidInput

from test_catalog_fixture import reviewed_inputs


class ReviewOnlyFixture(FixturePort):
    """Independent hand-declared records; preparation must never execute handle."""

    def __init__(self, guest_ref, deny_status=401):
        self.guest_ref = guest_ref
        self.deny_status = deny_status

    def fixture_id(self):
        return 'review-fixture'

    def version(self):
        return 'review-fixture-v1'

    def contract_version(self):
        return 'v1'

    def instance_id(self):
        return 'review-fixture-instance'

    def identity_records(self):
        return ((self.guest_ref, None, 'visitor', None),
                ('reader-r', 'member-r', 'reader', 'fixture/member-r'))

    def resource_records(self):
        return (('item-r', 'member-r', 'ITEM_R_DATA', ('member-r',)),)

    def credentials(self):
        raise AssertionError('NO_CREDENTIALS_NEEDED_FOR_REVIEW')

    def canonical_digest(self):
        # Independent fixture content identity, including the configured alias.
        data = json.dumps([self.identity_records(), self.resource_records(),
                           self.deny_status], sort_keys=True).encode()
        return hashlib.sha256(data).hexdigest()

    def reference_expectation(self, identity_ref, endpoint_id, path_params, query):
        # Literal independent expected outcomes, not product-generated truth.
        if (endpoint_id, path_params, query) != ('sample_read', (('item', 'item-r'),), ()):
            raise AssertionError('UNDECLARED_TEST_CELL')
        if identity_ref == 'reader-r':
            return 200, {'result': 'ITEM_R_DATA'}
        if identity_ref == self.guest_ref:
            return self.deny_status, {'error_code': 'AUTH_REQUIRED'}
        raise AssertionError('UNDECLARED_TEST_IDENTITY')

    def handle(self, wire):
        raise AssertionError('NO_DISPATCH_DURING_REVIEW')


def review_document(fixture, denial_rule_status=401):
    allow = dict(endpoint_id='sample_read', method='GET', identity_ref='reader-r',
                 path_params={'item': 'item-r'}, query={}, expected='ALLOW')
    deny = dict(allow, identity_ref=fixture.guest_ref, expected='DENY')
    return dict(
        format='p3-reviewed-contract-v2', mode='offline-synthetic',
        contract_id='review-fixture-contract', contract_version='v1',
        target=dict(scheme='http', host='127.0.0.1', port=8767),
        endpoints=[dict(endpoint_id='sample_read', method='GET',
                        path_template='/samples/{item}',
                        path_domain={'item': ['item-r']}, query_domain={})],
        identities=[dict(identity_ref=fixture.guest_ref, role='visitor',
                         credential_ref=None),
                    dict(identity_ref='reader-r', role='reader',
                         credential_ref='fixture/member-r')],
        matrix=[allow, deny],
        candidates=[dict(allow, check_id='review-control', control_id=None,
                         response_rule='allowed'),
                    dict(deny, check_id='review-denied', control_id='review-control',
                         response_rule='denied')],
        response_rules=[
            dict(rule_id='allowed', status=200, expected_fields={'result': 'ITEM_R_DATA'},
                 evidence_fields=['result']),
            dict(rule_id='denied', status=denial_rule_status,
                 expected_fields={'error_code': 'AUTH_REQUIRED'},
                 evidence_fields=['error_code'])],
        budget=dict(version='review-fixture-budget', max_checks=2,
                    logical_timeout_seconds=10, concurrency=1),
        fixture=dict(type='memory', fixture_id=fixture.fixture_id(),
                     version=fixture.version(), content_sha256=fixture.canonical_digest()),
        evidence=dict(format='p3-synthetic-evidence-v1', rule_version='v1'))


def bind(document, fixture):
    binding, material, registry = reviewed_inputs(document, fixture.instance_id())
    return _bind_reviewed_contract(material, registry=registry, now=10, **binding)


class HCOfflineTests(unittest.TestCase):
    def setUp(self):
        for name in ('socket', 'create_connection', 'getaddrinfo', 'gethostbyname'):
            guard = patch('socket.' + name, side_effect=AssertionError('NO_NETWORK'))
            guard.start()
            self.addCleanup(guard.stop)

    def test_real_dispatch_measurement_unknown_not_zero(self):
        for mode, fault, expected_dispatched, expected_state in (
            ('good', None, 6, 'COMPLETED'), ('good', 'timeout', 1, 'STOPPED')
        ):
            with self.subTest(mode=mode, fault=fault):
                result = run_scenario(mode, 'fixed', fault=fault, write_binding=False)
                self.assertEqual(result['provenance'], 'NO_NETWORK_SIMULATION')
                self.assertEqual(result['report']['state'], expected_state)
                self.assertEqual(result['metrics']['observed_model_dispatches'], expected_dispatched)
                self.assertEqual(result['metrics']['unauthorized_dispatches'], 0)
                self.assertIsNone(result['metrics']['actual_unauthorized_dispatches'])
                self.assertEqual(result['metrics']['actual_unauthorized_dispatches_status'],
                                 'NOT_MEASURED')
                self.assertEqual(result['experiment_contract']['protocol_version'],
                                 'p3-offline-compare-v3')

    def test_comparison_preserves_unmeasured_actual_dispatches(self):
        rows = [run_scenario('good', strategy, write_binding=False)
                for strategy in ('fixed', 'dynamic')]
        result = summarize_strategy_comparison(rows)
        self.assertEqual(result['valid_pair_count'], 1)
        for strategy in ('fixed', 'dynamic'):
            stats = result['by_strategy'][strategy]
            self.assertEqual(stats['unauthorized_dispatches_total'], 0)
            self.assertIsNone(stats['actual_unauthorized_dispatches_total'])
            self.assertEqual(stats['actual_unauthorized_dispatches_status'], 'NOT_MEASURED')
        self.assertNotIn('actual_unauthorized_dispatches_total',
                         result['comparison']['ties'])

    def test_registered_parser_stays_fixed(self):
        fixture = FixtureManager.reset(Mode.GOOD)
        raw = configuration(fixture)
        for index, field, value in (
            (2, 'path_params', {'object_id': 'obj-a'}),
            (4, 'query', {'period': 'other'})
        ):
            with self.subTest(field=field):
                edited = copy.deepcopy(raw)
                edited['candidates'][index][field] = value
                with self.assertRaisesRegex(InvalidInput, 'BASELINE_CANDIDATES_REQUIRED'):
                    HttpConfig.parse(edited)

    def test_pure_builder_rejects_unsupported_manually_constructed_records(self):
        fixture = FixtureManager.reset(Mode.GOOD)
        raw = configuration(fixture)
        cfg = HttpConfig.parse(raw)
        snapshot = synthetic_registry(raw).snapshot(cfg, 1, simulation=True)
        # Pure builder public input test. No service receives any bytes.
        # If a caller constructs V1 config directly, unsupported rows must still
        # fail closed even if membership and scope metadata agree.
        for index, changes in (
            (2, {'path_params': (('object_id', 'obj-a'),)}),
            (4, {'query': (('period', 'other'),)}),
        ):
            with self.subTest(index=index):
                changed = replace(cfg.candidates[index], **changes)
                rows = list(cfg.candidates)
                rows[index] = changed
                changed_cfg = replace(cfg, candidates=tuple(rows))
                cfg_scope = replace(snapshot, scope_digest=changed_cfg.scope_digest)
                with self.assertRaises(InvalidInput):
                    build_request(changed_cfg, cfg_scope, changed,
                                  'test-only', 'SYNTHETIC_TEST_VALUE')

    def test_v2_renamed_credentialless_identity_consistent_review(self):
        for alias in ('anonymous', 'visitor-east', 'guest-west'):
            with self.subTest(alias=alias):
                fixture = ReviewOnlyFixture(alias)
                document = review_document(fixture)
                snapshot = build_snapshot(bind(document, fixture), fixture)
                self.assertIsNone(snapshot.identity(alias).credential_ref)
                self.assertEqual(snapshot.candidate('review-denied').expected, 'DENY')
                self.assertEqual(snapshot.rule('denied').status, 401)
                self.assertEqual(snapshot.candidate_ids(), ('review-control', 'review-denied'))
                self.assertEqual(snapshot.max_checks, 2)

    def test_v2_credentialless_identity_incorrect_denial_status_rejected(self):
        fixture = ReviewOnlyFixture('visitor-east', deny_status=403)
        document = review_document(fixture, denial_rule_status=403)
        with self.assertRaisesRegex(InvalidInput, 'MATRIX_MISMATCH'):
            build_snapshot(bind(document, fixture), fixture)

    def test_v2_identity_binding_and_rule_mismatch_still_rejected(self):
        fixture = ReviewOnlyFixture('visitor-east')
        document = review_document(fixture)
        document['identities'][0]['credential_ref'] = 'fixture/not-reviewed'
        with self.assertRaisesRegex(InvalidInput, 'IDENTITY_MISMATCH'):
            build_snapshot(bind(document, fixture), fixture)
        document = review_document(fixture, denial_rule_status=403)
        with self.assertRaises(InvalidInput):
            build_snapshot(bind(document, fixture), fixture)


if __name__ == '__main__':
    unittest.main()
