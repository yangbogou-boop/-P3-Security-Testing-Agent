"""Life-cycle and wire-safe interface for self-owned local teaching services.

No caller-provided host, port, arbitrary path, redirect, proxy, model, or actual
credential. This is a lab fixture, not an execution authorization or a scanner.
"""
from dataclasses import dataclass
from hashlib import sha256
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Lock, Thread
from types import MappingProxyType
from uuid import uuid4
import json
import math
import re
import secrets
import time
from urllib.parse import urlencode

from .services import SCENARIOS, Route, Service, application_response, service_for

_FIXTURES = Path(__file__).parent / "fixtures"
_TOKEN_HEADER = "X-P3-Lab-Session"
_HOST = "127.0.0.1"
_SEGMENT = re.compile(r"[A-Za-z0-9_-]{1,64}")
_MAX_BODY = 4096
_MAX_BUDGET = 64
_SOCKET_TIMEOUT = 1.0


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def _constant(_):
    raise ValueError("NONFINITE_JSON_NUMBER")


def _finite_float(value):
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError("NONFINITE_JSON_NUMBER")
    return parsed


def strict_read(data):
    return json.loads(data.decode("utf-8", errors="strict"), object_pairs_hook=_pairs,
                      parse_constant=_constant, parse_float=_finite_float)


def json_bytes(data):
    return (json.dumps(data, ensure_ascii=True, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("utf-8")


def digest(data):
    return sha256(data).hexdigest()


def build_target(spec, row):
    """Exact OpenAPI enum-bound request, not taken from caller URL text."""
    found = [(path, item["get"]) for path, item in spec["paths"].items()
             if item["get"]["operationId"] == row["operation_id"]]
    if len(found) != 1:
        raise ValueError("UNKNOWN_OR_AMBIGUOUS_OPERATION")
    path, operation = found[0]
    if not path.startswith("/") or path.startswith("//") or not re.fullmatch(
            r"/[A-Za-z0-9_{}/-]+", path):
        raise ValueError("INVALID_LAB_PATH")
    params = {"path": row["path_params"], "query": row["query"]}
    domains = {"path": {}, "query": {}}
    for parameter in operation["parameters"]:
        name, where = parameter["name"], parameter["in"]
        if where not in domains or name in domains[where] or not parameter["required"]:
            raise ValueError("INVALID_PARAMETER")
        domains[where][name] = parameter["schema"]["enum"]
    for where, domain in domains.items():
        if set(params[where]) != set(domain):
            raise ValueError("PARAMETER_MISMATCH")
        for name, value in params[where].items():
            if type(value) is not str or not _SEGMENT.fullmatch(value) or value not in domain[name]:
                raise ValueError("UNAPPROVED_PARAMETER")
            if where == "path":
                if path.count("{" + name + "}") != 1:
                    raise ValueError("PARAMETER_PATH_MISMATCH")
                path = path.replace("{" + name + "}", value)
    if "{" in path or "}" in path:
        raise ValueError("UNRESOLVED_PATH")
    return path + (("?" + urlencode(sorted(params["query"].items()))) if params["query"] else "")


@dataclass(frozen=True)
class LabCase:
    check_id: str
    operation_id: str
    identity_ref: str
    target: str


@dataclass(frozen=True)
class Observation:
    check_id: str
    status: int
    body: bytes
    content_type: str
    elapsed_ms: int


class _BoundServer(HTTPServer):
    allow_reuse_address = False

    def handle_error(self, request, client_address):
        # A late write after bounded client timeout is not a reason to print
        # response bytes, header values, or raw exception text.
        pass

    def get_request(self):
        sock, address = super().get_request()
        sock.settimeout(_SOCKET_TIMEOUT)
        return sock, address


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "TeachingLab"
    sys_version = ""

    def log_message(self, *_):
        # No raw path, IP, credential or header is logged.
        pass

    def _reply(self, status, body):
        data = json_bytes(body)
        self.close_connection = True
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        if getattr(self, "_product_action", None) is not None:
            self.send_header("X-P3-Lab-Action", self._product_action)
            self.send_header("X-P3-Lab-Instance", self.server.session_id)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _handle(self):
        s = self.server
        # A hard upper bound on application work; repeated out-of-budget requests
        # are counted only in a scalar and never create unbounded trace rows.
        s.wire_requests += 1
        if s.wire_requests > s.budget:
            s.rejected_after_budget += 1
            return self._reply(429, {"error": "LAB_BUDGET_EXHAUSTED"})
        if time.monotonic() >= s.deadline:
            s.guard_rejections += 1
            return self._reply(408, {"error": "LAB_EXPIRED"})
        if self.command != "GET":
            s.guard_rejections += 1
            return self._reply(405, {"error": "LAB_READ_ONLY"})
        host = self.headers.get_all("Host") or []
        binding = self.headers.get_all(_TOKEN_HEADER) or []
        if (host != [s.authority] or len(binding) != 1 or
                not binding[0].isascii() or
                not secrets.compare_digest(binding[0], s.session_nonce) or
                self.headers.get("Transfer-Encoding") is not None or
                self.headers.get_all("Content-Length") not in (None, ["0"])):
            s.guard_rejections += 1
            return self._reply(403, {"error": "LAB_SESSION_REJECTED"})
        route = s.routes.get(self.path)
        if route is None:
            s.guard_rejections += 1
            return self._reply(404, {"error": "LAB_ROUTE_REJECTED"})
        authorization = self.headers.get_all("Authorization") or []
        if not authorization:
            who = "anonymous"
        elif len(authorization) == 1:
            who = s.credentials.get(authorization[0])
            if who is None:
                s.guard_rejections += 1
                return self._reply(401, {"error": "LAB_IDENTITY_REJECTED"})
        else:
            s.guard_rejections += 1
            return self._reply(401, {"error": "LAB_IDENTITY_REJECTED"})
        actions = self.headers.get_all("X-P3-Lab-Action") or []
        self._product_action = None
        if actions:
            if len(actions) != 1 or not _SEGMENT.fullmatch(actions[0]):
                s.guard_rejections += 1
                return self._reply(403, {"error": "LAB_ACTION_REJECTED"})
            self._product_action = actions[0]
        # Count the actual application-handler entry independently of a later
        # receipt write or response delivery. Missing receipt is never zero work.
        s.application_dispatches += 1
        status, payload = application_response(route, who, s.roles)
        # Real handler witness: emitted from actual server processing, not oracle.
        witness = {"sequence": len(s.witness) + 1, "operation_id": route.operation_id,
                   "target": route.target, "identity_ref": who, "status": status,
                   "response_sha256": digest(json_bytes(payload))}
        if self._product_action is not None:
            witness.update(action_id=self._product_action, session_id=s.session_id)
        s.witness.append(witness)
        return self._reply(status, payload)

    do_GET = _handle
    do_POST = _handle
    do_HEAD = _handle
    do_PUT = _handle
    do_DELETE = _handle
    do_PATCH = _handle
    do_OPTIONS = _handle
    do_CONNECT = _handle
    do_TRACE = _handle


class LabSession:
    """A one-use context manager. No production grant is created.

    open_lab(scenario) starts exactly one fixture on 127.0.0.1:ephemeral_port.
    Integration may use openapi_bytes, oracle_bytes, approved_scope_descriptor,
    identity_records and headers_for(); these are fixture materials, not a permit.
    The supplied request_case() is only a reference self-check transport for this
    session. A real product adapter must independently authorize and account.
    """

    def __init__(self, scenario, budget=None, duration_seconds=20, *, custom=None):
        if custom is None and scenario not in SCENARIOS:
            raise ValueError("UNKNOWN_LAB_SCENARIO")
        if custom is not None and (type(scenario) is not str or not _SEGMENT.fullmatch(scenario)):
            raise ValueError("INVALID_CUSTOM_LAB_NAME")
        if type(duration_seconds) is not int or not 1 <= duration_seconds <= 60:
            raise ValueError("INVALID_LAB_DURATION")
        self.scenario = scenario
        if custom is None:
            self._service = service_for(scenario)
            template = (_FIXTURES / (scenario + ".openapi.template.json")).read_bytes()
            self.oracle_bytes = (_FIXTURES / (scenario + ".oracle.json")).read_bytes()
        else:
            template, self.oracle_bytes, self._service = custom
        validate_service(self._service)
        if (type(template) is not bytes or type(self.oracle_bytes) is not bytes
                or not 1 <= len(template) <= 65536 or not 1 <= len(self.oracle_bytes) <= 65536):
            raise ValueError("INVALID_LAB_INPUT_SIZE")
        self._template = strict_read(template)
        oracle = strict_read(self.oracle_bytes)
        rows = oracle["cases"]
        if budget is None:
            budget = len(rows)
        if type(budget) is not int or not 1 <= budget <= _MAX_BUDGET:
            raise ValueError("INVALID_LAB_BUDGET")
        self._budget, self._duration_seconds = budget, duration_seconds
        self._cases = {}
        routes = {route.target: route for route in self._service.routes}
        roles = dict(self._service.identities)
        if self._template["servers"] != [{"url": "http://127.0.0.1:0"}]:
            raise ValueError("INVALID_INERT_TEMPLATE")
        for row in rows:
            key = row["check_id"]
            target = build_target(self._template, row)
            route = routes.get(target)
            if (type(key) is not str or not _SEGMENT.fullmatch(key) or key in self._cases or
                    route is None or route.operation_id != row["operation_id"] or
                    row["identity_ref"] not in roles):
                raise ValueError("INVALID_SELF_CHECK_SCOPE")
            self._cases[key] = LabCase(key, row["operation_id"], row["identity_ref"], target)
        self._cases = MappingProxyType(self._cases)
        self._session_id = uuid4().hex
        self._nonce = secrets.token_hex(24)
        self._bearers = {identity: "teaching-" + secrets.token_hex(24)
                         for identity, _ in self._service.identities if identity != "anonymous"}
        self._attempts = 0
        self._client_gate = Lock()
        self._product_claimed = False
        self._product_owner = None
        self._server = None
        self._thread = None
        self._used = False
        self._closed = False

    def __enter__(self):
        if self._used:
            raise RuntimeError("LAB_SESSION_NOT_REUSABLE")
        self._used = True
        server = _BoundServer((_HOST, 0), _Handler)
        self._server = server
        try:
            # Verify the actual socket, not merely the requested bind.
            host, port = server.socket.getsockname()
            if host != _HOST or not 1 <= port <= 65535:
                raise RuntimeError("INVALID_ACTUAL_BIND")
            self._authority = host + ":" + str(port)
            server.authority = self._authority
            server.session_id = self._session_id
            server.session_nonce = self._nonce
            server.budget = self._budget
            server.deadline = time.monotonic() + self._duration_seconds
            server.routes = {route.target: route for route in self._service.routes}
            server.roles = dict(self._service.identities)
            server.credentials = {"Bearer " + token: identity for identity, token in self._bearers.items()}
            server.witness = []
            server.wire_requests = server.guard_rejections = server.rejected_after_budget = 0
            server.application_dispatches = 0
            spec = dict(self._template)
            spec["servers"] = [{"url": self.base_url}]
            self.openapi_bytes = json_bytes(spec)
            self._thread = Thread(target=server.serve_forever,
                                  kwargs={"poll_interval": 0.05}, daemon=True, name="p3-lab-" + self.scenario)
            self._thread.start()
        except BaseException:
            server.server_close()
            self._closed = True
            raise
        return self

    @property
    def port(self):
        if self._server is None:
            raise RuntimeError("LAB_NOT_STARTED")
        return self._server.server_address[1]

    @property
    def base_url(self):
        return "http://" + _HOST + ":" + str(self.port)

    @property
    def case_ids(self):
        return tuple(self._cases)

    @property
    def identity_records(self):
        return tuple({"identity_ref": ref, "role": role,
                      "credential_ref": None if ref == "anonymous" else "lab-fixture/" + ref}
                     for ref, role in self._service.identities)

    @property
    def scope_descriptor(self):
        if self._server is None:
            raise RuntimeError("LAB_NOT_STARTED")
        return {
            "format": "p3-self-owned-lab-scope-descriptor-v1",
            "mode": "local-fixture-real-http",
            "session_id": self._session_id,
            "authority": self._authority,
            "operation": "GET",
            "max_requests": self._budget,
            "duration_seconds": self._duration_seconds,
            "concurrency": 1,
            "openapi_sha256": digest(self.openapi_bytes),
            "oracle_sha256": digest(self.oracle_bytes),
            "service_declaration_sha256": self._service_digest(),
            "identity_records": list(self.identity_records),
            # Inert declaration: no official decision, signature or production grant.
            "approval_verified": False,
            "cases": [dict(vars(case)) for case in self._cases.values()],
        }

    @property
    def service_declaration_bytes(self):
        """Safe synthetic service data, not expected outcomes or credentials."""
        return json_bytes({"identities": self._service.identities,
                           "routes": [vars(route) for route in self._service.routes]})

    def _service_digest(self):
        return digest(self.service_declaration_bytes)

    def assert_live_binding(self):
        """Trusted in-process host observation, not a claim of external provenance."""
        self._ensure_live()
        server = self._server
        if (self._thread is None or not self._thread.is_alive()
                or server.socket.getsockname() != (_HOST, self.port)
                or server.authority != self._authority or server.session_id != self._session_id
                or server.session_nonce != self._nonce
                or server.routes != {route.target: route for route in self._service.routes}
                or server.roles != dict(self._service.identities)
                or server.credentials != {"Bearer " + token: ref for ref, token in self._bearers.items()}):
            raise RuntimeError("LAB_BINDING_CHANGED")
        return self.scope_descriptor

    def claim_product_run(self, owner_token):
        """Bind a single product run's opaque owner. Does not grant permission."""
        with self._client_gate:
            self.assert_live_binding()
            if (type(owner_token) is not object or self._product_claimed
                    or self._attempts or self._server.wire_requests):
                raise RuntimeError("LAB_NOT_FRESH")
            self._product_owner = owner_token
            self._product_claimed = True

    def assert_product_claim(self, owner_token):
        if not self._product_claimed or self._product_owner is not owner_token:
            raise RuntimeError("LAB_PRODUCT_OWNER_MISMATCH")
        return self.assert_live_binding()

    def _ensure_live(self):
        if self._server is None or self._closed:
            raise RuntimeError("LAB_NOT_RUNNING")
        if time.monotonic() >= self._server.deadline:
            raise RuntimeError("LAB_EXPIRED")

    def headers_for(self, identity_ref):
        """Transient self-owned test headers; never put them in stored evidence."""
        self._ensure_live()
        if identity_ref not in dict(self._service.identities):
            raise ValueError("UNKNOWN_SYNTHETIC_IDENTITY")
        headers = {"Host": self._authority, _TOKEN_HEADER: self._nonce, "Connection": "close"}
        if identity_ref != "anonymous":
            headers["Authorization"] = "Bearer " + self._bearers[identity_ref]
        return headers

    def request_case(self, check_id):
        """Known, self-owned case only. No retries; client hard bound before socket."""
        if not self._client_gate.acquire(blocking=False):
            raise RuntimeError("LAB_CONCURRENT_REQUEST_REJECTED")
        try:
            return self._request_case(check_id)
        finally:
            self._client_gate.release()

    def _request_case(self, check_id):
        self._ensure_live()
        if self._product_claimed:
            raise RuntimeError("LAB_RESERVED_FOR_PRODUCT")
        case = self._cases.get(check_id)
        if case is None:
            raise ValueError("UNKNOWN_SELF_CHECK_CASE")
        if self._attempts >= self._budget:
            raise RuntimeError("LAB_CLIENT_BUDGET_EXHAUSTED")
        self._attempts += 1
        started = time.monotonic()
        connection = HTTPConnection(_HOST, self.port, timeout=_SOCKET_TIMEOUT)
        try:
            connection.request("GET", case.target, headers=self.headers_for(case.identity_ref))
            response = connection.getresponse()
            if response.status in (301, 302, 303, 307, 308):
                raise RuntimeError("LAB_REDIRECT_REJECTED")
            data = response.read(_MAX_BODY + 1)
            if len(data) > _MAX_BODY:
                raise RuntimeError("LAB_RESPONSE_TOO_LARGE")
            return Observation(check_id, response.status, data, response.getheader("Content-Type", ""),
                               max(0, int((time.monotonic() - started) * 1000)))
        finally:
            connection.close()

    @property
    def diagnostics(self):
        if self._server is None:
            raise RuntimeError("LAB_NOT_STARTED")
        return {"session_id": self._session_id, "bind": self._authority,
                "client_attempts": self._attempts,
                "wire_requests": self._server.wire_requests,
                "application_dispatches": self._server.application_dispatches,
                "witness_rows": len(self._server.witness),
                "guard_rejections": self._server.guard_rejections,
                "rejected_after_budget": self._server.rejected_after_budget,
                "closed": self._closed}

    @property
    def witness(self):
        if self._server is None:
            raise RuntimeError("LAB_NOT_STARTED")
        return tuple(dict(row) for row in self._server.witness)

    def close(self):
        if self._closed:
            return
        if self._server is not None:
            if self._thread is not None and self._thread.is_alive():
                self._server.shutdown()
                self._thread.join(timeout=3)
            self._server.server_close()
        self._closed = True
        if self._thread is not None and self._thread.is_alive():
            raise RuntimeError("LAB_THREAD_DID_NOT_STOP")

    def __exit__(self, *_):
        self.close()


def open_lab(scenario, budget=None, duration_seconds=20):
    return LabSession(scenario, budget, duration_seconds)


def validate_service(service):
    # Plain immutable fixture data only; never user callables/socket/URL.
    if (type(service) is not Service or type(service.identities) is not tuple
            or not 1 <= len(service.identities) <= 16 or type(service.routes) is not tuple
            or not 1 <= len(service.routes) <= 64):
        raise ValueError("INVALID_SELF_OWNED_SERVICE")
    roles = {}
    for row in service.identities:
        if (type(row) is not tuple or len(row) != 2 or
                any(type(v) is not str or not _SEGMENT.fullmatch(v) for v in row) or row[0] in roles):
            raise ValueError("INVALID_SELF_OWNED_IDENTITIES")
        roles[row[0]] = row[1]
    if "anonymous" not in roles:
        raise ValueError("MISSING_ANONYMOUS_IDENTITY")
    known = set()
    for route in service.routes:
        if (type(route) is not Route or type(route.target) is not str or not 2 <= len(route.target) <= 512
                or not re.fullmatch(r"/[A-Za-z0-9_/?=&-]+", route.target)
                or route.target.startswith("//") or route.target in known
                or type(route.operation_id) is not str or not _SEGMENT.fullmatch(route.operation_id)
                or type(route.allow_roles) is not tuple or not set(route.allow_roles) <= set(roles.values())
                or type(route.data) is not tuple or not 1 <= len(route.data) <= 16):
            raise ValueError("INVALID_SELF_OWNED_ROUTE")
        keys = set()
        for field in route.data:
            if (type(field) is not tuple or len(field) != 2 or type(field[0]) is not str
                    or not _SEGMENT.fullmatch(field[0]) or field[0] in keys
                    or re.search(r"token|secret|password|credential|cookie|authorization|api[_-]?key", field[0], re.I)
                    or type(field[1]) is not str or not re.fullmatch(r"[A-Za-z0-9_. -]{1,128}", field[1])):
                raise ValueError("INVALID_SELF_OWNED_DATA")
            keys.add(field[0])
        known.add(route.target)


def open_custom_lab(openapi_template, oracle, service, *, name="independent-lab", budget=None,
                    duration_seconds=60):
    """Only in-process self-owned teaching service; no independent target URL."""
    return LabSession(name, budget, duration_seconds, custom=(openapi_template, oracle, service))
