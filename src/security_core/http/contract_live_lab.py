"""Opt-in Controller-owned, self-owned teaching HTTP execution.

Not public-network authorization. No real credential, arbitrary target, scanner
or transport injection. V1/V2 retain their offline paths and evidence semantics.
"""
from contextlib import contextmanager
from threading import Lock, RLock, get_ident
from uuid import uuid4
import time

from ..models import InvalidInput
from .contract_driven import encode
from .live_lab_scope import MODE, draft_approval, prepare, preview
from .live_lab_transport import LiveStop, _exchange_bound
from .live_lab_evidence import Journal, verify_live_run
from .openapi_contract import sha256


class LocalLabController:
    """One bound fresh lab, one explicit selected scope, one socket owner."""

    def __init__(self, lab, approval, *, selected_approval_sha256, output):
        self._plan = prepare(lab, approval, selected_approval_sha256)
        self._lab = lab
        self._gate = RLock()
        self._owner = Lock()
        self._claim_token = object()
        self._active = None
        self._active_consumed = False
        self._accepted = set()
        self._observations = []
        self._state = "RUNNING"
        self._reason = None
        self._revoked = False
        self._audit_gap = False
        self._finalized = False
        self._deadline = time.monotonic() + self._plan.timeout_seconds
        lab.claim_product_run(self._claim_token)
        try:
            self.journal = Journal(self._plan, output)
            self._emit("APPROVAL_SELECTED", session_id=self._plan.session_id,
                       approval_sha256=sha256(approval), scope_sha256=sha256(self._plan.scope))
        except BaseException:
            lab.close()
            raise

    @property
    def state(self):
        with self._gate:
            return self._state

    @property
    def approved_ids(self):
        return self._plan.approved_ids

    def _stop(self, reason):
        if self._state == "RUNNING":
            self._state, self._reason = "STOPPED", reason

    def _emit(self, kind, **facts):
        try:
            self.journal.emit(kind, **facts)
        except (OSError, ValueError, TypeError):
            self._audit_gap = True
            self._stop("AUDIT_FAILURE")
            raise LiveStop("AUDIT_FAILURE") from None

    def _ensure_locked(self):
        if self._revoked:
            raise LiveStop("REVOKED")
        if self._state != "RUNNING":
            raise LiveStop(self._reason or "RUN_TERMINAL")
        now = time.time()
        if not self._plan.valid_from <= now < self._plan.valid_until or time.monotonic() >= self._deadline:
            self._stop("APPROVAL_OR_BUDGET_EXPIRED")
            raise LiveStop("APPROVAL_OR_BUDGET_EXPIRED")
        try:
            if encode(self._lab.assert_product_claim(self._claim_token)) != self._plan.scope:
                raise InvalidInput("LAB_BINDING_CHANGED")
        except (RuntimeError, OSError, ValueError, KeyError, TypeError):
            self._stop("LAB_BINDING_CHANGED")
            raise LiveStop("LAB_BINDING_CHANGED") from None

    def _bound_dispatch_locked(self, permit):
        active = self._active
        # An opaque permit is bound to one admitted proposal and the actual
        # single I/O owner. It is never returned from any public Controller API.
        if (active is None or active["permit"] is not permit
                or active["owner"] != get_ident() or not self._owner.locked()
                or active["case"] not in self._plan.cases
                or active["case"].check.check_id not in self._plan.approved_ids
                or active["case"].check.check_id not in self._accepted
                or not 1 <= len(self._accepted) <= self._plan.max_requests):
            raise LiveStop("CONTROLLER_DISPATCH_REQUIRED")
        return active

    def _consume_transport(self, permit):
        # Consuming the private one-shot handle is bookkeeping, not socket
        # permission. The first live checkpoint still checks current authority,
        # allowing a revocation race to produce an observed zero-send record.
        with self._gate:
            active = self._bound_dispatch_locked(permit)
            if self._active_consumed:
                raise LiveStop("DISPATCH_PERMIT_ALREADY_CONSUMED")
            self._active_consumed = True
            return self._lab, self._plan, active["case"], active["action"]

    def _transport_checkpoint(self, permit):
        with self._gate:
            self._bound_dispatch_locked(permit)
            if not self._active_consumed:
                raise LiveStop("DISPATCH_PERMIT_NOT_CONSUMED")
            self._ensure_locked()

    @contextmanager
    def _wire_gate(self, permit, kind, **facts):
        # Only the internal transport knows this one-use permit and owns the
        # socket. No external callbacks or callers' request/target are accepted.
        # Revocation and each actual nonblocking syscall share this same gate.
        with self._gate:
            active = self._bound_dispatch_locked(permit)
            if not self._active_consumed or facts.get("action_id") != active["action"]:
                raise LiveStop("CONTROLLER_DISPATCH_REQUIRED")
            self._ensure_locked()
            if kind == "CONNECT":
                if set(facts) != {"action_id"} or active["connect_intent"]:
                    raise LiveStop("DUPLICATE_CONNECTION_FORBIDDEN")
                self._emit("CONNECT_INTENT", **facts)
                active["connect_intent"] = True
            elif kind == "SEND":
                if (not active["connect_intent"] or set(facts) != {"action_id", "offset", "remaining"}
                        or type(facts["offset"]) is not int or type(facts["remaining"]) is not int
                        or facts["offset"] < 0 or facts["remaining"] <= 0
                        or facts["offset"] + facts["remaining"] > 2048):
                    raise LiveStop("INVALID_SEND_INTENT")
                size = facts["offset"] + facts["remaining"]
                if (active["wire_size"] is not None and active["wire_size"] != size) or (
                        active["last_offset"] is not None and facts["offset"] < active["last_offset"]) or (
                        active["last_offset"] is None and facts["offset"] != 0):
                    raise LiveStop("REQUEST_BYTES_CHANGED")
                self._emit("SEND_INTENT", **facts)
                active["wire_size"] = size
                active["last_offset"] = facts["offset"]
            elif kind == "RECEIVE":
                if set(facts) != {"action_id"} or active["wire_size"] is None:
                    raise LiveStop("INVALID_RECEIVE_INTENT")
            else:
                raise LiveStop("UNKNOWN_WIRE_OPERATION")
            self._ensure_locked()
            yield

    def _reject(self, reason):
        if not self._finalized and not self._audit_gap:
            self._emit("PROPOSAL_REJECTED", reason=reason)
        return None

    def revoke(self):
        with self._gate:
            if not self._finalized and not self._revoked:
                self._revoked = True
                self._stop("REVOKED")
                if not self._audit_gap:
                    self._emit("REVOKED")

    def submit(self, case_id):
        """Only reviewed IDs. Unknown/duplicate/unpaired/terminal never dispatch."""
        if not self._owner.acquire(blocking=False):
            with self._gate:
                return self._reject("CONCURRENT_EXECUTION")
        try:
            with self._gate:
                if self._state != "RUNNING" or self._finalized:
                    return self._reject("TERMINAL")
                case = next((case for case in self._plan.cases
                             if case.check.check_id == case_id), None) if type(case_id) is str else None
                if case is None:
                    return self._reject("NOT_APPROVED")
                if case_id in self._accepted:
                    return self._reject("DUPLICATE")
                if case.check.control_id is not None and case.check.control_id not in self._accepted:
                    return self._reject("CONTROL_NOT_OBSERVED")
                if len(self._accepted) >= self._plan.max_requests:
                    self._stop("BUDGET_EXHAUSTED")
                    return self._reject("BUDGET_EXHAUSTED")
                try:
                    self._ensure_locked()
                    action = "action_" + uuid4().hex
                    self._emit("CASE_AUTHORIZED", action_id=action, check_id=case_id)
                except LiveStop:
                    return None
                self._accepted.add(case_id)
                permit = object()
                self._active = {"permit": permit, "owner": get_ident(), "case": case, "action": action,
                                "connect_intent": False, "wire_size": None, "last_offset": None}
                self._active_consumed = False
            try:
                row = _exchange_bound(self, permit)
            except LiveStop:
                # Internal binding failure after CASE_AUTHORIZED: preserve the
                # incomplete ledger and never seal a success report.
                with self._gate:
                    self._audit_gap = True
                    self._stop("TRANSPORT_BINDING_FAILURE")
                return None
            with self._gate:
                self._observations.append(row)
                if not self._audit_gap:
                    try:
                        self._emit("CASE_FINISHED", action_id=action, observation_sha256=sha256(encode(row)))
                    except LiveStop:
                        pass
                if row["transport_error"] is not None:
                    self._stop(row["transport_error"])
                else:
                    # A real, separately emitted handler witness is necessary.
                    witness = [item for item in self._lab.witness if item.get("action_id") == action]
                    expected = dict(operation_id=row["operation_id"], target=row["target"],
                                    identity_ref=row["identity_ref"], status=row["observed_status"],
                                    response_sha256=row["response_sha256"], action_id=action,
                                    session_id=self._plan.session_id)
                    if len(witness) != 1 or {k: v for k, v in witness[0].items() if k != "sequence"} != expected:
                        self._stop("WITNESS_MISSING_OR_MISMATCH")
                return dict(row)
        except LiveStop:
            return None
        finally:
            with self._gate:
                self._active = None
                self._active_consumed = False
            self._owner.release()

    def run_all(self):
        # Positive controls before negative checks. Plans contain finite IDs only.
        ordered = sorted(self._plan.cases, key=lambda case: case.check.expected != "ALLOW")
        for case in ordered:
            if self.state != "RUNNING":
                break
            if case.check.check_id not in self._accepted:
                self.submit(case.check.check_id)

    def finish(self):
        if not self._owner.acquire(blocking=False):
            raise InvalidInput("ACTIVE_IO_OWNER")
        try:
            with self._gate:
                if self._finalized:
                    raise InvalidInput("ALREADY_FINALIZED")
                self._finalized = True
                if self._state == "RUNNING":
                    if len(self._accepted) == len(self._plan.approved_ids):
                        self._state = "COMPLETE"
                    else:
                        self._stop("NOT_ALL_CASES_ATTEMPTED")
                if not self._audit_gap:
                    try:
                        self._emit("RUN_TERMINAL", state=self._state, reason=self._reason)
                    except LiveStop:
                        pass
            # No active owner and state terminal before close; no more dispatch.
            self._lab.close()
            d = self._lab.diagnostics
            diagnostics = dict(session_id=d["session_id"], bind=d["bind"], closed=d["closed"],
                               reference_client_attempts=d["client_attempts"],
                               handler_requests=d["wire_requests"], application_dispatches=d["application_dispatches"],
                               witness_rows=d["witness_rows"], guard_rejections=d["guard_rejections"], rejected_after_budget=d["rejected_after_budget"])
            if self._audit_gap:
                # Do not write a success manifest when audit was interrupted.
                return dict(status="INCOMPLETE_AUDIT", mode=MODE, integrity="INCOMPLETE",
                            evidence_directory=str(self.journal.directory), overall_verdict=None,
                            handler_requests=diagnostics["handler_requests"], approval_verified=False)
            self.journal.seal(self._plan, self._observations, list(self._lab.witness), diagnostics)
            result = verify_live_run(self.journal.directory)
            result["evidence_directory"] = str(self.journal.directory)
            return result
        finally:
            self._owner.release()


def execute(lab, approval, *, selected_approval_sha256, output):
    controller = LocalLabController(lab, approval, selected_approval_sha256=selected_approval_sha256,
                                    output=output)
    try:
        controller.run_all()
        return controller.finish()
    except BaseException:
        lab.close()
        raise


def cli_run(scenario, operator_ref, review_ref, output, approved_ids=None, max_requests=None):
    """Explicit self-owned lab choice; confirm exact live-bound draft on stdin."""
    from labs.contract_http_lab import open_lab
    import json
    import sys
    with open_lab(scenario, duration_seconds=60) as lab:
        approval = draft_approval(lab, operator_ref=operator_ref, review_ref=review_ref,
                                  approved_ids=approved_ids, max_requests=max_requests)
        reviewed = preview(lab, approval)
        print(json.dumps(reviewed, ensure_ascii=False), flush=True)
        print("\nReview the JSON above. Current-session approval_sha256 (64 hex characters):", file=sys.stderr, flush=True)
        print(reviewed["approval_sha256"], file=sys.stderr, flush=True)
        print("Confirm exact approval_sha256 for only this self-owned local lab:", file=sys.stderr, flush=True)
        from queue import Queue, Empty
        from threading import Thread
        choice = Queue(maxsize=1)

        def read_selection():
            import os
            data = bytearray()
            try:
                while len(data) < 100:
                    piece = os.read(sys.stdin.fileno(), 1)
                    if piece in (b"", b"\n"):
                        break
                    data.extend(piece)
                choice.put(data.decode("ascii").strip())
            except (OSError, ValueError, UnicodeError):
                choice.put("")

        # A daemon input reader does not hold an expired lab process alive.
        Thread(target=read_selection, daemon=True).start()
        try:
            selected = choice.get(timeout=max(0.01, min(59, reviewed["valid_until"] - time.time())))
        except (Empty, KeyboardInterrupt):
            selected = ""
        if selected.lower() != reviewed["approval_sha256"]:
            raise InvalidInput("EXPLICIT_LOCAL_APPROVAL_REQUIRED")
        return execute(lab, approval, selected_approval_sha256=selected, output=output)
