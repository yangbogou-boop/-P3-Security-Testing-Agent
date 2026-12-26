"""Bounded OpenAPI JSON adapter for the opt-in contract-driven offline lane.

Only explicit, read-only GET operations on a numeric IPv4 loopback target are
supported; the adapter is inert and never fetches a URL or resolves a reference.
"""
import hashlib
import re
from pathlib import Path
from typing import NamedTuple

from ..models import InvalidInput, fields, identifier
from .contract import strict_json
from .reviewed_contract import MAX_BYTES, MAX_ROWS

_SEGMENT = re.compile(r'[A-Za-z0-9_-]{1,64}')
_PLACEHOLDER = re.compile(r'\{([A-Za-z0-9_-]{1,64})\}')
_TEXT = re.compile(r'[A-Za-z0-9_. -]{1,128}')
_SENSITIVE = re.compile(r'token|secret|password|credential|cookie|authorization|api[_-]?key', re.I)
_STATUSES = frozenset((200, 401, 403))


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def decode_document(data):
    if type(data) is not bytes or not 1 <= len(data) <= MAX_BYTES:
        raise InvalidInput('INVALID_DOCUMENT_BYTES')
    try:
        return strict_json(data.decode('utf-8', errors='strict'))
    except UnicodeError:
        raise InvalidInput('INVALID_DOCUMENT_ENCODING') from None


def local_bytes(value):
    """One bounded local regular-file snapshot; never follow a network path."""
    from ..evaluator import local_directory
    import os
    import stat
    raw = str(value)
    p = Path(raw)
    if ('://' in raw or raw.replace('\\', '/').startswith('//') or '\x00' in raw
            or '..' in p.parts or (p.drive and not p.root)
            or any(':' in part for part in p.parts[1:])):
        raise InvalidInput('LOCAL_INPUT_REQUIRED')
    directory = local_directory(p.absolute().parent)
    path = directory / p.name
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or path.is_symlink() or
            getattr(info, 'st_file_attributes', 0) & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0)):
        raise InvalidInput('LOCAL_REGULAR_FILE_REQUIRED')
    if info.st_size > MAX_BYTES:
        raise InvalidInput('INVALID_DOCUMENT_BYTES')
    with path.open('rb') as stream:
        opened = os.fstat(stream.fileno())
        if (not stat.S_ISREG(opened.st_mode)
                or (info.st_dev, info.st_ino) != (opened.st_dev, opened.st_ino)):
            raise InvalidInput('DOCUMENT_CHANGED')
        data = stream.read(MAX_BYTES + 1)
    decode_document(data)
    return data


def _domain(name, values):
    if (type(name) is not str or not _SEGMENT.fullmatch(name) or _SENSITIVE.search(name)
            or type(values) is not list or not 1 <= len(values) <= 16
            or any(type(v) is not str or not _SEGMENT.fullmatch(v) for v in values)
            or len(set(values)) != len(values)):
        raise InvalidInput('INVALID_PARAMETER_DOMAIN')
    return tuple(sorted(values))


def _title(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 256 or not value.strip():
        raise InvalidInput('INVALID_DOCUMENT_DESCRIPTION')


def clean_fields(value):
    """V2's bounded flat string response domain, excluding private field names."""
    if type(value) is not dict or not 1 <= len(value) <= 16:
        raise InvalidInput('INVALID_RESPONSE_FIELDS')
    for name, item in value.items():
        identifier(name)
        if _SENSITIVE.search(name) or type(item) is not str or not _TEXT.fullmatch(item):
            raise InvalidInput('INVALID_RESPONSE_EXPECTATION')
    return tuple(sorted(value.items()))


class Endpoint(NamedTuple):
    endpoint_id: str
    path_template: str
    path_domain: tuple
    query_domain: tuple
    statuses: tuple

    def target(self, path_params, query):
        """Render precisely one approved finite combination; never enumerate."""
        for given, domain in ((path_params, self.path_domain), (query, self.query_domain)):
            if type(given) is not dict or set(given) != {key for key, _ in domain}:
                raise InvalidInput('UNREGISTERED_PARAMETERS')
            if any(type(given[key]) is not str or given[key] not in allowed
                   for key, allowed in domain):
                raise InvalidInput('UNREGISTERED_PARAMETERS')
        path = self.path_template
        for name, value in sorted(path_params.items()):
            path = path.replace('{' + name + '}', value)
        if query:
            path += '?' + '&'.join(name + '=' + value for name, value in sorted(query.items()))
        return path

    def v2(self):
        return dict(endpoint_id=self.endpoint_id, method='GET', path_template=self.path_template,
                    path_domain={key: list(values) for key, values in self.path_domain},
                    query_domain={key: list(values) for key, values in self.query_domain})


class OpenApi(NamedTuple):
    host: str
    port: int
    endpoints: tuple
    source_sha256: str

    def endpoint(self, operation_id):
        for endpoint in self.endpoints:
            if endpoint.endpoint_id == operation_id:
                return endpoint
        raise InvalidInput('UNKNOWN_OPERATION')


def _segments(endpoint):
    domain = dict(endpoint.path_domain)
    return tuple(frozenset(domain[match[1]]) if (match := _PLACEHOLDER.fullmatch(segment))
                 else frozenset((segment,)) for segment in endpoint.path_template[1:].split('/'))


def _overlap(left, right):
    a, b = _segments(left), _segments(right)
    return len(a) == len(b) and all(x & y for x, y in zip(a, b))


def parse_openapi(data):
    raw = decode_document(data)
    fields(raw, 'openapi info servers paths')
    if type(raw['openapi']) is not str or not re.fullmatch(r'3\.[01]\.[0-9]{1,3}', raw['openapi']):
        raise InvalidInput('UNSUPPORTED_OPENAPI_VERSION')
    fields(raw['info'], 'title version')
    for value in raw['info'].values():
        _title(value)
    servers = raw['servers']
    if type(servers) is not list or len(servers) != 1:
        raise InvalidInput('LOOPBACK_SERVER_REQUIRED')
    fields(servers[0], 'url')
    url = servers[0]['url']
    match = re.fullmatch(r'http://127\.0\.0\.1:([1-9][0-9]{0,4})', url) if type(url) is str else None
    if match is None or int(match[1]) > 65535:
        raise InvalidInput('LOOPBACK_SERVER_REQUIRED')
    paths = raw['paths']
    if type(paths) is not dict or not 1 <= len(paths) <= MAX_ROWS:
        raise InvalidInput('INVALID_OPENAPI_PATHS')
    endpoints = []
    for path, item in sorted(paths.items()):
        if not 2 <= len(path) <= 256 or not path.startswith('/'):
            raise InvalidInput('INVALID_PATH_TEMPLATE')
        placeholders = []
        for part in path[1:].split('/'):
            found = _PLACEHOLDER.fullmatch(part)
            if found:
                placeholders.append(found[1])
            elif not _SEGMENT.fullmatch(part):
                raise InvalidInput('INVALID_PATH_TEMPLATE')
        if len(placeholders) != len(set(placeholders)):
            raise InvalidInput('INVALID_PATH_TEMPLATE')
        # Reject unsupported methods, path-level metadata, refs and overrides.
        fields(item, 'get')
        op = item['get']
        fields(op, 'operationId parameters responses')
        operation_id = identifier(op['operationId'])
        if any(e.endpoint_id == operation_id for e in endpoints):
            raise InvalidInput('DUPLICATE_OPERATION_ID')
        params = op['parameters']
        if type(params) is not list or len(params) > 8:
            raise InvalidInput('INVALID_PARAMETER_COUNT')
        domains = {'path': {}, 'query': {}}
        for row in params:
            fields(row, 'name in required schema')
            location = row['in']
            if location not in ('path', 'query') or row['required'] is not True:
                raise InvalidInput('UNSUPPORTED_PARAMETER')
            name = row['name']
            fields(row['schema'], 'type enum')
            if row['schema']['type'] != 'string':
                raise InvalidInput('UNSUPPORTED_PARAMETER_SCHEMA')
            domain = _domain(name, row['schema']['enum'])
            if name in domains['path'] or name in domains['query']:
                raise InvalidInput('DUPLICATE_PARAMETER')
            domains[location][name] = domain
        if set(placeholders) != set(domains['path']):
            raise InvalidInput('PATH_PARAMETER_MISMATCH')
        responses = op['responses']
        if (type(responses) is not dict or not responses
                or not set(responses) <= {str(value) for value in _STATUSES}):
            raise InvalidInput('UNSUPPORTED_RESPONSE_DECLARATION')
        for response in responses.values():
            fields(response, 'description')
            _title(response['description'])
        endpoint = Endpoint(operation_id, path, tuple(sorted(domains['path'].items())),
                            tuple(sorted(domains['query'].items())),
                            tuple(sorted(int(status) for status in responses)))
        if any(_overlap(endpoint, other) for other in endpoints):
            raise InvalidInput('AMBIGUOUS_OPERATION_PATHS')
        endpoints.append(endpoint)
    return OpenApi('127.0.0.1', int(match[1]), tuple(endpoints), sha256(data))
