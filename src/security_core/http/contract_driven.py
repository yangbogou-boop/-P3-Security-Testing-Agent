"""Opt-in stage-2 contract-driven offline execution through the reviewed V2 gate.

The OpenAPI document declares routes; the fixture declares actual service data
and ACL; a separately authored oracle declares desired outcomes. Only cells
listed in an explicitly selected digest-bound synthetic approval can be proposed.
No caller-supplied transport, network credentials, socket, model or live API.
"""
import json
import re
import time
from typing import NamedTuple

from ..evidence import JsonlEvidence
from ..models import InvalidInput, fields, identifier, number
from ..trusted_host import build_reviewed_offline_run
from .authorization import LocalRegistry, ReviewedMaterial
from .contract import HttpCheck, digest
from .declarative_fixture import DeclarativeFixture, parse_fixture
from .openapi_contract import clean_fields, decode_document, parse_openapi, sha256
from .reviewed_contract import FORMAT, MODE, MAX_ROWS, MAX_BUDGET_SECONDS, parse_contract, review_scope_digest

ORACLE_FORMAT = 'p3-independent-oracle-v1'
APPROVAL_FORMAT = 'p3-synthetic-scope-v1'
INPUT_BINDING_FORMAT = 'p3-contract-input-binding-v1'
INPUT_BINDING_NAME = 'contract_input_binding.json'


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'),
                      allow_nan=False).encode('utf-8')


class OracleCase(NamedTuple):
    check: HttpCheck
    status: int
    expected_fields: tuple
    evidence_fields: tuple


class Approval(NamedTuple):
    reference: str
    reviewer: str
    version: str
    valid_from: float
    valid_until: float
    budget_version: str
    max_checks: int
    timeout: float
    approved_ids: tuple


class Compiled(NamedTuple):
    document: bytes
    fixture: DeclarativeFixture
    approval: Approval
    raw_approval: bytes
    input_hashes: tuple
    source_blobs: tuple


def _oracle(data, api, declaration):
    raw = decode_document(data)
    fields(raw, 'format contract_id contract_version cases')
    if raw['format'] != ORACLE_FORMAT:
        raise InvalidInput('UNSUPPORTED_ORACLE_FORMAT')
    contract_id = identifier(raw['contract_id'])
    contract_version = identifier(raw['contract_version'])
    if (not re.fullmatch(r'v[1-9][0-9]{0,7}', contract_version)
            or contract_version != declaration.contract_version):
        raise InvalidInput('CONTRACT_VERSION_MISMATCH')
    cases = raw['cases']
    if type(cases) is not list or not 1 <= len(cases) <= MAX_ROWS:
        raise InvalidInput('INVALID_ORACLE_ROWS')
    by_id, combinations = {}, set()
    identities = {row.reference: row for row in declaration.identities}
    for row in cases:
        fields(row, 'check_id operation_id identity_ref path_params query expected control_id '
                    'expected_status expected_fields evidence_fields')
        check = HttpCheck.parse(dict(check_id=row['check_id'], endpoint_id=row['operation_id'],
                                     method='GET', identity_ref=row['identity_ref'],
                                     path_params=row['path_params'], query=row['query'],
                                     expected=row['expected'], control_id=row['control_id']))
        endpoint = api.endpoint(check.endpoint_id)
        endpoint.target(dict(check.path_params), dict(check.query))
        identity = identities.get(check.identity_ref)
        if identity is None:
            raise InvalidInput('UNKNOWN_ORACLE_IDENTITY')
        status = row['expected_status']
        if (type(status) is not int or status not in endpoint.statuses
                or status != (200 if check.expected == 'ALLOW' else
                              (401 if identity.credential_ref is None else 403))
                or (check.expected == 'ALLOW' and identity.credential_ref is None)):
            raise InvalidInput('ORACLE_STATUS_MISMATCH')
        expected = clean_fields(row['expected_fields'])
        selected_fields = row['evidence_fields']
        if (type(selected_fields) is not list
                or any(type(key) is not str or key not in dict(expected) for key in selected_fields)
                or len(set(selected_fields)) != len(selected_fields)):
            raise InvalidInput('INVALID_EVIDENCE_FIELDS')
        combination = (check.endpoint_id, check.identity_ref, check.path_params, check.query)
        if check.check_id in by_id or combination in combinations:
            raise InvalidInput('DUPLICATE_ORACLE_CELL')
        combinations.add(combination)
        by_id[check.check_id] = OracleCase(check, status, expected, tuple(sorted(selected_fields)))
    for case in by_id.values():
        check = case.check
        if check.expected == 'ALLOW':
            if check.control_id is not None:
                raise InvalidInput('INVALID_CONTROL')
            continue
        other = by_id.get(check.control_id)
        if other is None or other.check.expected != 'ALLOW':
            raise InvalidInput('INVALID_CONTROL')
        control = other.check
        if (check.identity_ref == control.identity_ref
                or (check.endpoint_id, check.path_params, check.query)
                != (control.endpoint_id, control.path_params, control.query)):
            raise InvalidInput('INVALID_CONTROL')
        # Identical refusal and protected body make a 200 disclosure ambiguous.
        if case.expected_fields == other.expected_fields:
            raise InvalidInput('AMBIGUOUS_PROTECTED_RESPONSE')
    return contract_id, contract_version, by_id


def _approval(data, hashes, now):
    raw = decode_document(data)
    fields(raw, 'format mode reference reviewer version valid_from valid_until input_sha256 budget '
                'approved_case_ids')
    if raw['format'] != APPROVAL_FORMAT or raw['mode'] != MODE:
        raise InvalidInput('SYNTHETIC_APPROVAL_REQUIRED')
    reference, reviewer, version = (identifier(raw[key]) for key in ('reference','reviewer','version'))
    start, end = number(raw['valid_from']), number(raw['valid_until'])
    if not start <= number(now) < end:
        raise InvalidInput('EXPIRED_SYNTHETIC_APPROVAL')
    fields(raw['input_sha256'], 'openapi oracle fixture')
    if raw['input_sha256'] != hashes:
        raise InvalidInput('APPROVAL_INPUT_DIGEST_MISMATCH')
    approved = raw['approved_case_ids']
    if type(approved) is not list or not 1 <= len(approved) <= MAX_ROWS:
        raise InvalidInput('INVALID_APPROVED_CELLS')
    ids = tuple(identifier(case_id) for case_id in approved)
    if len(set(ids)) != len(ids):
        raise InvalidInput('DUPLICATE_APPROVED_CELL')
    budget = raw['budget']
    fields(budget, 'version max_checks logical_timeout_seconds concurrency')
    budget_version = identifier(budget['version'])
    if (type(budget['max_checks']) is not int or not len(ids) <= budget['max_checks'] <= MAX_ROWS
            or not 0 < number(budget['logical_timeout_seconds']) <= MAX_BUDGET_SECONDS
            or type(budget['concurrency']) is not int or budget['concurrency'] != 1):
        raise InvalidInput('INVALID_APPROVED_BUDGET')
    return Approval(reference, reviewer, version, start, end, budget_version, budget['max_checks'],
                    budget['logical_timeout_seconds'], tuple(sorted(ids)))


def compile_bundle(openapi, oracle, fixture, approval, *, now=None):
    """Pure preparation/validation: no registry permit, output or delivery."""
    now = time.time() if now is None else now
    api = parse_openapi(openapi)
    hashes = dict(openapi=api.source_sha256, oracle=sha256(oracle), fixture=sha256(fixture))
    grant = _approval(approval, hashes, now)
    declaration = parse_fixture(fixture, api)
    contract_id, contract_version, cases = _oracle(oracle, api, declaration)
    if not set(grant.approved_ids) <= set(cases):
        raise InvalidInput('UNKNOWN_APPROVED_CELL')
    selected = [cases[case_id] for case_id in grant.approved_ids]
    if any(case.check.control_id is not None and case.check.control_id not in grant.approved_ids
           for case in selected):
        raise InvalidInput('CONTROL_NOT_APPROVED')
    hashes['approval'] = sha256(approval)
    service = DeclarativeFixture(declaration, port=api.port, source_hashes=hashes)
    matrix, candidates, rules = [], [], {}
    identity_refs, endpoint_ids = set(), set()
    # Exactly one authored oracle drives both the V2 compatibility matrix and
    # candidates. No fixed operation names/marker answers copied from V1.
    for case in selected:
        check = case.check
        observed_status, declared_fields = service.reference_expectation(
            check.identity_ref, check.endpoint_id, check.path_params, check.query)
        if observed_status != case.status or clean_fields(declared_fields) != case.expected_fields:
            raise InvalidInput('INDEPENDENT_ORACLE_FIXTURE_MISMATCH')
        row = check.to_dict()
        matrix.append({key: value for key, value in row.items() if key not in ('check_id', 'control_id')})
        rule = dict(status=case.status, expected_fields=dict(case.expected_fields),
                    evidence_fields=list(case.evidence_fields))
        rule_id = 'rule.' + digest(rule)
        rules[rule_id] = dict(rule, rule_id=rule_id)
        row['response_rule'] = rule_id
        candidates.append(row)
        identity_refs.add(check.identity_ref)
        endpoint_ids.add(check.endpoint_id)
    # Include only reviewed endpoints and identities in the executable scope.
    document = dict(format=FORMAT, mode=MODE, contract_id=contract_id,
                    contract_version=contract_version,
                    target=dict(scheme='http', host=api.host, port=api.port),
                    endpoints=[e.v2() for e in api.endpoints if e.endpoint_id in endpoint_ids],
                    identities=[dict(identity_ref=r.reference, role=r.role, credential_ref=r.credential_ref)
                                for r in declaration.identities if r.reference in identity_refs],
                    matrix=matrix, candidates=candidates, response_rules=list(rules.values()),
                    budget=dict(version=grant.budget_version, max_checks=grant.max_checks,
                                logical_timeout_seconds=grant.timeout, concurrency=1),
                    fixture=dict(type='memory', fixture_id=service.fixture_id(),
                                 version=service.version(), content_sha256=service.canonical_digest()),
                    evidence=dict(format='p3-synthetic-evidence-v1', rule_version='v1'))
    content = encode(document)
    parse_contract(content)
    return Compiled(content, service, grant, approval, tuple(sorted(hashes.items())),
                    (openapi, oracle, fixture, approval))


def plan(compiled):
    contract = parse_contract(compiled.document)
    reviewed_cases = [
        dict(check_id=row['check_id'], operation_id=row['endpoint_id'], method=row['method'],
             identity_ref=row['identity_ref'], path_params=dict(row['path_params']),
             query=dict(row['query']), expected=row['expected'], control_id=row['control_id'])
        for row in contract.document['candidates']]
    return dict(state='REVIEW_REQUIRED', provenance='NO_NETWORK_SIMULATION',
                input_sha256=dict(compiled.input_hashes), contract_digest=contract.contract_digest,
                target=dict(contract.document['target']), reviewed_cases=reviewed_cases,
                approved_case_ids=list(compiled.approval.approved_ids),
                candidate_count=len(compiled.approval.approved_ids),
                max_checks=compiled.approval.max_checks, network_requests_permitted=False,
                approval_verified=False, source_authenticated=False, human_signoff='pending')


def _assemble_reviewed_run(compiled, *, selected_approval_sha256, evidence=None):
    """Assemble through the trusted V2 host only after explicit synthetic selection.

    The separate local approval document and matching operator-selected digest
    restrict this memory-only run. The existing LocalRegistry models a synthetic
    catalog/owner slot; these are not real course or teacher approvals.
    """
    if type(compiled) is not Compiled:
        raise InvalidInput('COMPILED_BUNDLE_REQUIRED')
    if (type(selected_approval_sha256) is not str
            or selected_approval_sha256.lower() != sha256(compiled.raw_approval)):
        raise InvalidInput('EXPLICIT_APPROVAL_DIGEST_REQUIRED')
    now = time.time()
    a = compiled.approval
    if not a.valid_from <= now < a.valid_until:
        raise InvalidInput('EXPIRED_SYNTHETIC_APPROVAL')
    # Reconfirm local approved bytes and exact reviewed scope, bind one fixture
    # instance, and use only synthetic registry records. Never bypass Controller.
    binding = dict(registry_ref='contract-offline-registry', authorization_id=a.reference,
                   authorization_version=a.version)
    scope = review_scope_digest(parse_contract(compiled.document),
                                fixture_instance_id=compiled.fixture.instance_id(), **binding)

    def material(ref, role, data):
        return ReviewedMaterial(ref, data, sha256(data), 'local-operator-synthetic-selection',
                                a.reviewer, a.reviewer, role, scope, a.valid_from,
                                a.valid_until, synthetic=True)
    registration = dict(**binding, scope_digest=scope, owner_ref='synthetic-owner',
                        catalog_ref='synthetic-catalog', delegation_ref=None)
    registry = LocalRegistry(encode(registration), (
        material('synthetic-owner', 'owner', compiled.raw_approval),
        material('synthetic-catalog', 'teacher', compiled.raw_approval)))
    return build_reviewed_offline_run(material('synthetic-review', 'contract-review', compiled.document),
                                      compiled.fixture, registry=registry, now=now,
                                      evidence=evidence, **binding)


def _recompile(compiled, selected_approval_sha256):
    # Public run boundary: do not trust caller-constructed Compiled objects,
    # replaced fixture objects or the retained approval snapshot alone.
    if type(compiled) is not Compiled or type(compiled.source_blobs) is not tuple or len(compiled.source_blobs) != 4:
        raise InvalidInput('COMPILED_BUNDLE_REQUIRED')
    if (type(selected_approval_sha256) is not str or type(compiled.source_blobs[3]) is not bytes
            or selected_approval_sha256.lower() != sha256(compiled.source_blobs[3])):
        raise InvalidInput('EXPLICIT_APPROVAL_DIGEST_REQUIRED')
    return compile_bundle(*compiled.source_blobs)


def reviewed_run(compiled, *, selected_approval_sha256, evidence=None):
    fresh = _recompile(compiled, selected_approval_sha256)
    return _assemble_reviewed_run(fresh, selected_approval_sha256=selected_approval_sha256,
                                  evidence=evidence)


def _binding_document(compiled, checked, report):
    # Recompute exact source association, not just equality with a claim in the
    # new sidecar. The V2 verifier independently checks its original three files.
    if (report is None or checked['integrity'] != 'VERIFIED'
            or checked['consistency'] != 'CONSISTENT'
            or checked['evidence_format'] != 'v2-reviewed'):
        raise InvalidInput('V2_EVIDENCE_NOT_CONSISTENT')
    contract = parse_contract(compiled.document)
    a = compiled.approval
    binding = dict(registry_ref='contract-offline-registry', authorization_id=a.reference,
                   authorization_version=a.version, fixture_instance_id=report['fixture_instance_id'])
    scope = review_scope_digest(contract, **binding)
    doc = contract.document
    controls = {row['check_id']: row['control_id'] for row in doc['candidates']}
    if (report['contract_digest'] != contract.contract_digest or report['scope_digest'] != scope
            or report['contract_id'] != doc['contract_id']
            or report['contract_version'] != doc['contract_version']
            or report['fixture_content_sha256'] != compiled.fixture.canonical_digest()
            or report['fixture_id'] != compiled.fixture.fixture_id()
            or report['fixture_version'] != compiled.fixture.version()
            or report['reviewed_scope']['candidates'] != list(a.approved_ids)
            or report['reviewed_controls'] != controls
            or report['reviewed_scope']['max_checks'] != a.max_checks
            or report['reviewed_scope']['budget_version'] != a.budget_version
            or report['reviewed_scope']['logical_timeout_seconds'] != a.timeout
            or report['reviewed_scope']['concurrency'] != 1):
        raise InvalidInput('INPUT_SCOPE_BINDING_MISMATCH')
    return dict(format=INPUT_BINDING_FORMAT, run_id=report['run_id'],
                snapshot_id=report['snapshot_id'], scope_digest=scope,
                contract_digest=contract.contract_digest,
                fixture_id=report['fixture_id'], fixture_version=report['fixture_version'],
                fixture_instance_id=report['fixture_instance_id'],
                fixture_content_sha256=report['fixture_content_sha256'],
                input_sha256=dict(compiled.input_hashes),
                approved_case_ids=list(a.approved_ids), approval_reference=a.reference,
                approval_version=a.version, verification_id=checked['verification_id'],
                artifact_digests=checked['artifact_digests'],
                provenance='NO_NETWORK_SIMULATION', approval_verified=False,
                source_authenticated=False, approval_at_execution_verified=False,
                human_signoff='pending')


def verify_input_binding(directory, openapi, oracle, fixture, approval):
    """Read-only recomputation against the exact input bytes and sealed V2 evidence.

    Use the approval's declared lower validity bound for schema validation:
    historical association must remain checkable after it expires. This neither
    authenticates historical approval nor supplies a runtime permit.
    """
    from ..evaluator import local_directory
    from ..evidence_verification import verify_run_evidence_with_report
    from .openapi_contract import local_bytes

    raw_approval = decode_document(approval)
    if type(raw_approval) is not dict or 'valid_from' not in raw_approval:
        raise InvalidInput('SYNTHETIC_APPROVAL_REQUIRED')
    compiled = compile_bundle(openapi, oracle, fixture, approval, now=number(raw_approval['valid_from']))
    directory = local_directory(directory)
    checked, report = verify_run_evidence_with_report(directory)
    expected = _binding_document(compiled, checked, report)
    try:
        observed = decode_document(local_bytes(directory / INPUT_BINDING_NAME))
    except FileNotFoundError:
        raise InvalidInput('MISSING_INPUT_BINDING_INDEX') from None
    if encode(observed) != encode(expected):
        raise InvalidInput('INPUT_BINDING_INDEX_MISMATCH')
    return dict(input_binding='CONSISTENT', integrity=checked['integrity'],
                consistency=checked['consistency'], run_id=report['run_id'],
                verification_id=checked['verification_id'], binding=expected,
                approval_verified=False, source_authenticated=False,
                approval_at_execution_verified=False, human_signoff='pending')


def execute(compiled, *, selected_approval_sha256, output):
    from ..offline_summary import output_directory
    from ..evidence_verification import verify_run_evidence_with_report
    # Re-parse the exact four immutable input snapshots before touching disk.
    compiled = _recompile(compiled, selected_approval_sha256)
    directory = output_directory(output)
    run = _assemble_reviewed_run(compiled, selected_approval_sha256=selected_approval_sha256,
                       evidence=JsonlEvidence(directory))
    if run.start():
        # Controller authorizes candidate IDs independently at runtime. Only
        # reviewed content is submitted; positive controls are evaluated first.
        scope = run.snapshot
        candidates = sorted(scope.candidate_ids(),
                            key=lambda cid: (scope.candidate(cid).expected == 'DENY', cid))
        for cid in candidates:
            if not run.submit_id(cid):
                run.revoke()
                break
        # At most four step transitions per candidate + final completion. The
        # extra guard is a safety ceiling, not execution budget or a pass rule.
        for _ in range(4 * len(candidates) + 2):
            if run.state != 'RUNNING':
                break
            run.step()
        if run.state == 'RUNNING':
            run.revoke()
    report = run.finalize()
    run_directory = directory / run.run_id
    checked, verified_report = verify_run_evidence_with_report(run_directory)
    binding_state = 'NOT_SEALED'
    binding = None
    if verified_report is not None:
        # Never alter an existing run, historical manifest or previous format.
        # The new sidecar is an additional association record, not part of the
        # V2 three-file verifier, and the check command recomputes it.
        try:
            binding = _binding_document(compiled, checked, verified_report)
            with (run_directory / INPUT_BINDING_NAME).open('xb') as stream:
                stream.write(encode(binding) + b'\n')
            binding_state = 'CONSISTENT'
        except (InvalidInput, OSError, KeyError, TypeError):
            binding = None
    counts = {label: sum(row['simulated_conclusion'] == label for row in report['checks'])
              for label in ('PASS', 'FAIL', 'INCONCLUSIVE')}
    return dict(state=report['state'], evidence_directory=str(directory / run.run_id),
                run_id=run.run_id, provenance='NO_NETWORK_SIMULATION',
                report=report, integrity=checked['integrity'], consistency=checked['consistency'],
                verification_id=checked['verification_id'], simulated_result_counts=counts,
                input_binding=binding_state, binding=binding,
                input_sha256=dict(compiled.input_hashes), approval_verified=False,
                source_authenticated=False, real_network_requests='NOT_MEASURED',
                overall_verdict=None, human_signoff='pending')
