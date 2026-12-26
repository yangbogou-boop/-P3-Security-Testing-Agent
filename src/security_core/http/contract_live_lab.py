"""Opt-in Controller-owned, self-owned teaching HTTP execution.

Not public-network authorization. No real credential, arbitrary target, scanner
or transport injection. V1/V2 retain their offline paths and evidence semantics.
"""
from threading import Lock, RLock
from uuid import uuid4
import time

from ..models import InvalidInput
from .contract_driven import encode
from .live_lab_scope import MODE, draft_approval, prepare, preview
from .live_lab_transport import LiveStop, exchange
from .live_lab_evidence import Journal, verify_live_run
from .openapi_contract import sha256


class LocalLabController:
    """One bound fresh lab, one explicit selected scope, one socket owner."""

    def __init__(self, lab, approval, *, selected_approval_sha256, output):
        self._plan = prepare(lab, approval, selected_approval_sha256)
        self._lab = lab
        self._gate = RLock()
        self._owner = Lock()
        self._accepted = set()
        self._observations = []
        self._state = "RUNNING"
        self._reason = None
        self._revoked = False
        self._audit_gap = False
        self._finalized = False
        self._deadline = time.monotonic() + self._plan.timeout_seconds
        lab.claim_product_run()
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
            if encode(self._lab.assert_live_binding()) != self._plan.scope:
                raise InvalidInput("LAB_BINDING_CHANGED")
        except (RuntimeError, OSError, ValueError, KeyError, TypeError):
            self._stop("LAB_BINDING_CHANGED")
            raise LiveStop("LAB_BINDING_CHANGED") from None

    def _ensure(self):
        with self._gate:
            self._ensure_locked()

    def _gated(self, kind, fn, **facts):
        # Linearization boundary, including actual non-blocking syscall.
        # Revocation wins if it reaches the gate before the connect/send; once a
        # send wins the gate, bytes already accepted by OS cannot be undone.
        with self._gate:
            self._ensure_locked()
            if kind in ("CONNECT", "SEND"):
                self._emit(kind + "_INTENT", **facts)
                self._ensure_locked()
            return fn()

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
            row = exchange(self._lab, self._plan, case, action, gated=self._gated, ensure=self._ensure)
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
                               guard_rejections=d["guard_rejections"], rejected_after_budget=d["rejected_after_budget"])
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
