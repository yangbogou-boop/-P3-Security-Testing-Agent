"""Declarative synthetic service independent from the reviewed oracle.

Fixture records describe a small service's resources and ACL; they never take
the oracle's expected cells, outcomes, or control selection as executable input.
The only delivery surface is a bounded byte-buffer handler (no socket).
"""
import json
import re
import secrets
from typing import NamedTuple
from uuid import uuid4

from ..models import InvalidInput, fields, identifier
from .contract import digest
from .openapi_contract import clean_fields, decode_document
from .reviewed_contract import MAX_ROWS
from .reviewed_fixture import FixturePort

FORMAT = 'p3-declarative-fixture-v1'


class Identity(NamedTuple):
    reference: str
    role: str
    credential_ref: object


class Resource(NamedTuple):
    resource_id: str
    operation_id: str
    path_params: tuple
    query: tuple
    target: str
    allowed: tuple
    fields: tuple
    fingerprint: str


class FixtureDeclaration(NamedTuple):
    fixture_id: str
    version: str
    contract_version: str
    identities: tuple
    resources: tuple
    denied_401: tuple
    denied_403: tuple


def parse_fixture(data, api):
    raw = decode_document(data)
    fields(raw, 'format fixture_id version contract_version identities resources denial_fields')
    if raw['format'] != FORMAT:
        raise InvalidInput('UNSUPPORTED_FIXTURE_FORMAT')
    for key in ('fixture_id', 'version', 'contract_version'):
        identifier(raw[key])
    identities = raw['identities']
    if type(identities) is not list or not 1 <= len(identities) <= MAX_ROWS:
        raise InvalidInput('INVALID_IDENTITY_ROWS')
    by_ref, creds = {}, set()
    anonymous = 0
    for row in identities:
        fields(row, 'identity_ref role credential_ref')
        reference, role = identifier(row['identity_ref']), identifier(row['role'])
        credential_ref = row['credential_ref']
        if reference in by_ref:
            raise InvalidInput('DUPLICATE_FIXTURE_IDENTITY')
        if credential_ref is None:
            anonymous += 1
        elif (type(credential_ref) is not str
                or not re.fullmatch(r'fixture/[A-Za-z0-9_-]{1,64}', credential_ref)
                or credential_ref in creds):
            raise InvalidInput('INVALID_CREDENTIAL_REFERENCE')
        else:
            creds.add(credential_ref)
        by_ref[reference] = Identity(reference, role, credential_ref)
    if anonymous > 1:
        raise InvalidInput('AMBIGUOUS_ANONYMOUS_IDENTITY')
    deny = raw['denial_fields']
    fields(deny, '401 403')
    denied_401, denied_403 = clean_fields(deny['401']), clean_fields(deny['403'])
    resources = raw['resources']
    if type(resources) is not list or not 1 <= len(resources) <= MAX_ROWS:
        raise InvalidInput('INVALID_RESOURCE_ROWS')
    ids, routes, parsed = set(), set(), []
    for row in resources:
        fields(row, 'resource_id operation_id path_params query allowed_identities fields')
        resource_id = identifier(row['resource_id'])
        endpoint = api.endpoint(identifier(row['operation_id']))
        target = endpoint.target(row['path_params'], row['query'])
        if resource_id in ids or target in routes:
            raise InvalidInput('AMBIGUOUS_RESOURCE')
        ids.add(resource_id)
        routes.add(target)
        allowed = row['allowed_identities']
        if (type(allowed) is not list or any(type(i) is not str or i not in by_ref
                or by_ref[i].credential_ref is None for i in allowed)
                or len(set(allowed)) != len(allowed)):
            raise InvalidInput('INVALID_FIXTURE_ACL')
        response = clean_fields(row['fields'])
        fingerprint = digest(dict(target=target, fields=dict(response)))
        parsed.append(Resource(resource_id, endpoint.endpoint_id,
                               tuple(sorted(row['path_params'].items())),
                               tuple(sorted(row['query'].items())), target,
                               tuple(sorted(allowed)), response, fingerprint))
    return FixtureDeclaration(raw['fixture_id'], raw['version'], raw['contract_version'],
                              tuple(sorted(by_ref.values())), tuple(sorted(parsed)),
                              denied_401, denied_403)


class DeclarativeFixture(FixturePort):
    """Only immutable declaration, bindings, and ephemeral synthetic credentials."""
    __slots__ = ('_data', '_instance', '_source_hashes', '_port', '_credential_rows')

    def __init__(self, declaration, *, port, source_hashes):
        if type(declaration) is not FixtureDeclaration:
            raise InvalidInput('FIXTURE_DECLARATION_REQUIRED')
        object.__setattr__(self, '_data', declaration)
        object.__setattr__(self, '_instance', 'fixture_' + uuid4().hex)
        object.__setattr__(self, '_source_hashes', tuple(sorted(source_hashes.items())))
        object.__setattr__(self, '_port', port)
        object.__setattr__(self, '_credential_rows', tuple(
            (row.credential_ref, 'synthetic_' + secrets.token_hex(24))
            for row in declaration.identities if row.credential_ref is not None))

    def __setattr__(self, name, value):
        raise AttributeError('FIXTURE_DATA_IMMUTABLE')

    def __delattr__(self, name):
        raise AttributeError('FIXTURE_DATA_IMMUTABLE')

    def fixture_id(self):
        return self._data.fixture_id

    def version(self):
        return self._data.version

    def contract_version(self):
        return self._data.contract_version

    def instance_id(self):
        return self._instance

    def identity_records(self):
        return tuple((row.reference, row.reference if row.credential_ref else None,
                      row.role, row.credential_ref) for row in self._data.identities)

    def credentials(self):
        return dict(self._credential_rows)

    def resource_records(self):
        # Comparison-only V2 binding: do not expose response fields themselves.
        return tuple((row.resource_id, row.operation_id, row.fingerprint, row.allowed)
                     for row in self._data.resources)

    def canonical_digest(self):
        # Bind all exact input bytes, via separately witnessed hashes, into the
        # V2 fixture-content digest. Hashes do not prove approval authenticity.
        return digest(dict(format=FORMAT, declaration=self._data,
                           source_hashes=dict(self._source_hashes), port=self._port))

    def reference_expectation(self, identity_ref, endpoint_id, path_params, query):
        """Closed declarative expectation; no call into the handler."""
        identity = next((row for row in self._data.identities if row.reference == identity_ref), None)
        if identity is None:
            raise InvalidInput('UNKNOWN_FIXTURE_IDENTITY')
        resource = next((row for row in self._data.resources
                         if row.operation_id == endpoint_id and row.path_params == tuple(path_params)
                         and row.query == tuple(query)), None)
        if resource is None:
            raise InvalidInput('MISSING_FIXTURE_RESOURCE')
        if identity.credential_ref is None:
            return 401, dict(self._data.denied_401)
        if identity_ref not in resource.allowed:
            return 403, dict(self._data.denied_403)
        return 200, dict(resource.fields)

    def _request(self, wire):
        if type(wire) is not bytes or len(wire) > 16384 or not wire.endswith(b'\r\n\r\n'):
            raise InvalidInput('INVALID_FIXTURE_REQUEST')
        lines = wire[:-4].split(b'\r\n')
        match = re.fullmatch(rb'GET ([\x21-\x7e]+) HTTP/1\.1', lines[0])
        if not match:
            raise InvalidInput('INVALID_FIXTURE_REQUEST')
        headers = {}
        for line in lines[1:]:
            part = line.split(b':', 1)
            if len(part) != 2 or not re.fullmatch(rb'[A-Za-z0-9-]+', part[0]):
                raise InvalidInput('INVALID_FIXTURE_HEADER')
            key = part[0].lower()
            if key in headers:
                raise InvalidInput('DUPLICATE_FIXTURE_HEADER')
            headers[key] = part[1].strip()
        if (not {b'host', b'accept', b'connection', b'user-agent', b'x-p3-action-id'} <= set(headers)
                or set(headers) - {b'host', b'accept', b'connection', b'user-agent',
                                   b'x-p3-action-id', b'authorization'}
                or headers[b'host'] != ('127.0.0.1:' + str(self._port)).encode('ascii')):
            raise InvalidInput('INVALID_FIXTURE_HEADER')
        action_id = headers[b'x-p3-action-id'].decode('ascii')
        identifier(action_id)
        credential = headers.get(b'authorization')
        if credential is not None:
            if not credential.startswith(b'Bearer '):
                raise InvalidInput('INVALID_FIXTURE_AUTHORIZATION')
            credential = credential[7:].decode('ascii')
        return match[1].decode('ascii'), action_id, credential

    def _identity(self, credential):
        if credential is None:
            return None
        match = next((ref for ref, secret in self._credential_rows
                      if secrets.compare_digest(secret, credential)), None)
        return next((row.reference for row in self._data.identities
                     if match is not None and row.credential_ref == match), None)

    def handle(self, wire):
        # Request target and credential determine the actual observed result.
        # In particular, the oracle is not consulted here, even for denial.
        target, action_id, bearer = self._request(wire)
        resource = next((row for row in self._data.resources if row.target == target), None)
        if resource is None:
            raise InvalidInput('UNKNOWN_FIXTURE_TARGET')
        reference = self._identity(bearer)
        if reference is None:
            status, response = 401, self._data.denied_401
        elif reference not in resource.allowed:
            status, response = 403, self._data.denied_403
        else:
            status, response = 200, resource.fields
        return self._response(status, response, action_id)

    def _response(self, status, response, action_id):
        body = json.dumps(dict(request_id=action_id, fixture_instance_id=self.instance_id(),
                               contract_version=self.contract_version(), fields=dict(response)),
                          sort_keys=True, allow_nan=False).encode('ascii')
        reason = {200: 'OK', 401: 'Unauthorized', 403: 'Forbidden'}[status]
        head = ('HTTP/1.1 %d %s\r\nContent-Type: application/json\r\n'
                'Content-Length: %d\r\nConnection: close\r\n\r\n' % (status, reason, len(body)))
        return head.encode('ascii') + body
