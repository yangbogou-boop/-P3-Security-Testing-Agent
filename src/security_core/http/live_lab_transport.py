"""Internal one-shot numeric loopback transport for the owned-lab Controller.

Every connect/send operation is authorized by the Controller gate; no DNS,
proxy, redirects, caller URL or transport adapter. Bounded strict HTTP parser.
"""
import errno
import json
import re
import select
import socket
import time

from ..models import InvalidInput
from .contract import Limits
from .openapi_contract import clean_fields, sha256
from .protocol import ResponseParser

_LIMITS = Limits(4096, 4096, 8192)
_PENDING = {errno.EINPROGRESS, errno.EWOULDBLOCK, errno.EALREADY, 10035, 10036, 10037}


class LiveStop(RuntimeError):
    pass


def canonical_body(fields):
    # Deterministic self-owned lab protocol (not a general API restriction).
    return (json.dumps(fields, ensure_ascii=True, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("utf-8")


def _request(lab, plan, case, target, action):
    headers = lab.headers_for(case.check.identity_ref)
    allowed = {"Host", "X-P3-Lab-Session", "Connection"}
    if case.check.identity_ref != "anonymous":
        allowed.add("Authorization")
    if (set(headers) != allowed or headers["Host"] != plan.authority or
            headers["Connection"] != "close" or
            not re.fullmatch(r"[a-f0-9]{48}", headers["X-P3-Lab-Session"]) or
            ("Authorization" in headers and not re.fullmatch(r"Bearer teaching-[a-f0-9]{48}", headers["Authorization"]))):
        raise LiveStop("IDENTITY_BINDING_INVALID")
    headers.update({"Accept": "application/json", "X-P3-Lab-Action": action})
    wire = ["GET " + target + " HTTP/1.1"] + [name + ": " + value for name, value in headers.items()]
    return ("\r\n".join(wire) + "\r\n\r\n").encode("ascii")


def _correlated(data, action, session):
    # ResponseParser already validated status, framing, unique headers, syntax.
    head = data.split(b"\r\n\r\n", 1)[0]
    headers = dict((key.lower(), value.strip()) for key, value in
                   (line.split(b":", 1) for line in head.split(b"\r\n")[1:]))
    return (headers.get(b"x-p3-lab-action") == action.encode("ascii")
            and headers.get(b"x-p3-lab-instance") == session.encode("ascii"))


def exchange(*_args, **_kwargs):
    """Former development entry is deliberately non-executable."""
    raise LiveStop("CONTROLLER_DISPATCH_REQUIRED")


def _exchange_bound(controller, permit):
    """Internal transport: no caller-supplied gate, plan, case, URL or wire."""
    # Lazy import avoids circular module initialization and forbids ordinary
    # duck-typed controllers. This is an operational Python trust boundary,
    # not a sandbox against arbitrary code running in the trusted host.
    from .contract_live_lab import LocalLabController
    if type(controller) is not LocalLabController:
        raise LiveStop("CONTROLLER_DISPATCH_REQUIRED")
    lab, plan, case, action = controller._consume_transport(permit)
    check = case.check
    target = plan.api.endpoint(check.endpoint_id).target(dict(check.path_params), dict(check.query))
    row = {"check_id": check.check_id, "action_id": action, "operation_id": check.endpoint_id,
           "target": target, "identity_ref": check.identity_ref, "connect_attempted": False,
           "connected": False, "request_bytes_prepared": None, "request_bytes_sent": 0,
           "successful_send_calls": 0, "request_fully_sent": False, "response_bytes_received": 0,
           "response_eof": False, "headers_received": False, "observed_status": None,
           "response_valid": False, "correlation_valid": False, "response_sha256": None,
           "fields_sha256": None, "socket_closed": None, "transport_error": None}
    sock = None
    parser = ResponseParser(_LIMITS)
    chunks = bytearray()
    # Finite overall Controller deadline AND per-request limit.
    deadline = time.monotonic() + 1.25

    def checkpoint():
        controller._transport_checkpoint(permit)
        if time.monotonic() >= deadline:
            raise LiveStop("TRANSPORT_TIMEOUT")

    def waiting(read=False, write=False):
        checkpoint()
        wait = min(.025, max(0.0, deadline - time.monotonic()))
        return select.select([sock] if read else [], [sock] if write else [], [sock], wait)

    try:
        checkpoint()
        wire = _request(lab, plan, case, target, action)
        row["request_bytes_prepared"] = len(wire)

        def connect():
            nonlocal sock
            # Gate surrounds the actual syscall; port is never supplied by caller.
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.setblocking(False)
            row["connect_attempted"] = True
            return sock.connect_ex(("127.0.0.1", plan.api.port))

        with controller._wire_gate(permit, "CONNECT", action_id=action):
            code = connect()
        if code != 0 and code not in _PENDING:
            raise LiveStop("CONNECT_FAILED")
        if code:
            while True:
                _, ready, failed = waiting(write=True)
                if ready or failed:
                    if sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR) != 0:
                        raise LiveStop("CONNECT_FAILED")
                    break
        checkpoint()
        if sock.getpeername() != ("127.0.0.1", plan.api.port):
            raise LiveStop("PEER_BINDING_MISMATCH")
        row["connected"] = True

        while row["request_bytes_sent"] < len(wire):
            checkpoint()
            offset = row["request_bytes_sent"]
            try:
                def send():
                    sent = sock.send(wire[offset:])
                    if sent > 0:
                        row["request_bytes_sent"] += sent
                        row["successful_send_calls"] += 1
                    return sent
                with controller._wire_gate(permit, "SEND", action_id=action, offset=offset, remaining=len(wire)-offset):
                    count = send()
            except BlockingIOError:
                waiting(write=True)
                continue
            if count <= 0:
                raise LiveStop("SEND_FAILED")
        row["request_fully_sent"] = True

        while not row["response_eof"]:
            checkpoint()
            ready, _, failed = waiting(read=True)
            if failed and not ready:
                raise LiveStop("RECEIVE_FAILED")
            if not ready:
                continue
            try:
                with controller._wire_gate(permit, "RECEIVE", action_id=action):
                    data = sock.recv(4096)
            except BlockingIOError:
                continue
            if not data:
                row["response_eof"] = True
                break
            row["response_bytes_received"] += len(data)
            parser.feed(data)
            if len(chunks) + len(data) > _LIMITS.response_bytes:
                raise LiveStop("RESPONSE_LIMIT")
            chunks.extend(data)
        observed = parser.finish()
        row["response_valid"] = observed.valid
        row["headers_received"] = observed.headers_received or parser.headers_observed
        row["observed_status"] = observed.status if observed.status is not None else parser.status_observed
        if not observed.valid:
            raise LiveStop("RESPONSE_INVALID")
        row["correlation_valid"] = _correlated(bytes(chunks), action, plan.session_id)
        if not row["correlation_valid"]:
            raise LiveStop("CORRELATION_MISMATCH")
        rawbody = bytes(chunks).split(b"\r\n\r\n", 1)[1]
        row["response_sha256"] = sha256(rawbody)
        try:
            # Retain digest only. No unexpected response values/header/body.
            row["fields_sha256"] = sha256(canonical_body(dict(clean_fields(observed.body))))
        except (InvalidInput, ValueError, TypeError):
            pass
    except LiveStop as exc:
        row["transport_error"] = str(exc)
    except (OSError, ValueError, TypeError, KeyError, RuntimeError):
        row["transport_error"] = "TRANSPORT_OR_BINDING_FAILURE"
    finally:
        row["headers_received"] = row["headers_received"] or parser.headers_observed
        if row["observed_status"] is None:
            row["observed_status"] = parser.status_observed
        chunks.clear()
        if sock is not None:
            sock.close()
            row["socket_closed"] = True
    return row
