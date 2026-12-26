"""Explicit actual loopback product tests. Deliberately outside offline discovery."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch
from hashlib import sha256
import json
import os
import socket
import subprocess
import sys
import time

from labs.contract_http_lab import open_lab, open_custom_lab
from labs.contract_http_lab.services import Route, Service, application_response
from labs.contract_http_lab.lab import _Handler, json_bytes, strict_read
from security_core.http.contract_live_lab import (LocalLabController, draft_approval, execute,
                                                  verify_live_run)
from security_core.http.contract_driven import encode
from security_core.http import live_lab_transport
from security_core.http.live_lab_scope import prepare
from security_core.models import InvalidInput


def approval_for(lab, **kwargs):
    return draft_approval(lab, operator_ref="test-operator", review_ref="independent-fixture-oracle", **kwargs)


def digest(value):
    return sha256(value).hexdigest()


def call(lab, output, **kwargs):
    approval = approval_for(lab, **kwargs)
    return execute(lab, approval, selected_approval_sha256=digest(approval), output=output)


class ProductLiveTests(TestCase):
    def test_three_structurally_different_actual_product_runs_and_replay(self):
        with TemporaryDirectory() as root:
            for scenario, expected in (("library", 6), ("facilities", 8), ("museum", 8)):
                with self.subTest(scenario=scenario), open_lab(scenario, duration_seconds=60) as lab:
                    result = call(lab, root)
                    report = result["report"]
                    self.assertEqual(report["terminal_state"], "COMPLETE")
                    self.assertEqual(report["result_counts"], dict(PASS=expected, FAIL=0, INCONCLUSIVE=0))
                    for key in ("connect_attempts", "connected", "requests_first_send", "requests_fully_sent",
                                "valid_json_responses", "correlated_responses", "server_handler_requests",
                                "server_application_dispatches", "server_witness_rows"):
                        self.assertEqual(report["observations"][key], expected, key)
                    self.assertIsNone(report["overall_verdict"])
                    self.assertFalse(report["approval_verified"])
                    self.assertEqual(report["observations"]["os_unauthorized_dispatches"], "NOT_MEASURED")
                    self.assertTrue(lab.diagnostics["closed"])
                    self.assertEqual(lab.diagnostics["client_attempts"], 0)  # reference selftest NOT used
                    with patch("socket.socket", side_effect=AssertionError("readonly verifier connected")):
                        self.assertEqual(verify_live_run(result["evidence_directory"])["report"], report)
                    raw = b"".join(p.read_bytes() for p in Path(result["evidence_directory"]).iterdir())
                    self.assertNotIn(b"X-P3-Lab-Session", raw)
                    self.assertNotRegex(raw.decode("utf-8"), "teaching-[a-f0-9]{48}")

    def test_explicit_selection_and_cross_session(self):
        with TemporaryDirectory() as root, open_lab("library") as a, open_lab("library") as b:
            approval = approval_for(a)
            for session, chosen in ((a, "0" * 64), (b, digest(approval))):
                with patch.object(socket.socket, "connect_ex", side_effect=AssertionError("unapproved connect")):
                    with self.assertRaises(InvalidInput):
                        execute(session, approval, selected_approval_sha256=chosen, output=root)
            self.assertEqual(a.diagnostics["wire_requests"], 0)
            self.assertEqual(b.diagnostics["wire_requests"], 0)
            old = dict(strict_read(approval), format="p3-synthetic-scope-v1")
            raw = encode(old)
            with self.assertRaises(InvalidInput):
                execute(a, raw, selected_approval_sha256=digest(raw), output=root)

    def test_direct_transport_callbacks_and_fake_permit_are_rejected(self):
        # Regression: e809dfb accepted caller gate/ensure and arbitrary oracle
        # case despite only one selected approval. The old API is inert now.
        with TemporaryDirectory() as root, open_lab("library") as lab:
            approval = approval_for(lab, approved_ids=["lib-member-a"])
            plan = prepare(lab, approval, digest(approval))
            full_approval = approval_for(lab)
            full = prepare(lab, full_approval, digest(full_approval))
            unselected_case = next(case for case in full.cases if case.check.check_id == "lib-librarian-b")
            callback_calls = []

            def fake_gate(*args, **kwargs):
                callback_calls.append(1)
                raise AssertionError("caller gate executed")
            with patch.object(socket.socket, "connect_ex",
                              side_effect=AssertionError("unauthorized connect")):
                with self.assertRaisesRegex(live_lab_transport.LiveStop, "CONTROLLER_DISPATCH_REQUIRED"):
                    live_lab_transport.exchange(lab, plan, unselected_case, "action_" + "a"*32,
                                                gated=fake_gate, ensure=fake_gate)
                with self.assertRaisesRegex(live_lab_transport.LiveStop, "CONTROLLER_DISPATCH_REQUIRED"):
                    live_lab_transport._exchange_bound(object(), object())
                ctl = LocalLabController(lab, approval, selected_approval_sha256=digest(approval), output=root)
                with self.assertRaisesRegex(live_lab_transport.LiveStop, "CONTROLLER_DISPATCH_REQUIRED"):
                    live_lab_transport._exchange_bound(ctl, object())
            self.assertEqual(callback_calls, [])
            self.assertEqual(lab.diagnostics["wire_requests"], 0)
            self.assertEqual(lab.diagnostics["application_dispatches"], 0)
            ctl.run_all()
            report = ctl.finish()["report"]
            self.assertEqual(report["observations"]["requests_fully_sent"], 1)
            self.assertEqual(report["observations"]["server_application_dispatches"], 1)

    def test_active_dispatch_permit_single_consumption_and_no_replay(self):
        with TemporaryDirectory() as root, open_lab("library") as lab:
            approval = approval_for(lab, approved_ids=["lib-member-a"])
            ctl = LocalLabController(lab, approval, selected_approval_sha256=digest(approval), output=root)
            original = live_lab_transport._exchange_bound
            captured = []

            def verify_one_shot(controller, permit):
                captured.append((controller, permit))
                observed = original(controller, permit)
                with self.assertRaisesRegex(live_lab_transport.LiveStop, "DISPATCH_PERMIT_ALREADY_CONSUMED"):
                    original(controller, permit)
                return observed
            with patch("security_core.http.contract_live_lab._exchange_bound", verify_one_shot):
                ctl.run_all()
            self.assertEqual(lab.diagnostics["application_dispatches"], 1)
            self.assertEqual(len(captured), 1)
            with self.assertRaisesRegex(live_lab_transport.LiveStop, "CONTROLLER_DISPATCH_REQUIRED"):
                original(*captured[0])
            report = ctl.finish()["report"]
            self.assertEqual(report["observations"]["server_application_dispatches"], 1)
            self.assertEqual(report["observations"]["server_witness_rows"], 1)

    def test_unknown_nonselected_duplicate_control_and_budget(self):
        with TemporaryDirectory() as root, open_lab("library") as lab:
            approval = approval_for(lab, approved_ids=["lib-member-a", "lib-guest-a"])
            c = LocalLabController(lab, approval, selected_approval_sha256=digest(approval), output=root)
            self.assertIsNone(c.submit("not-approved"))
            self.assertIsNone(c.submit("lib-librarian-a"))
            self.assertIsNone(c.submit("lib-guest-a"))  # ALLOW control still absent
            self.assertEqual(lab.diagnostics["wire_requests"], 0)
            self.assertIsNotNone(c.submit("lib-member-a"))
            self.assertIsNone(c.submit("lib-member-a"))
            c.run_all()
            result = c.finish()["report"]
            self.assertEqual(result["result_counts"], dict(PASS=2, FAIL=0, INCONCLUSIVE=0))
            self.assertEqual(result["observations"]["server_handler_requests"], 2)
        with TemporaryDirectory() as root, open_lab("library") as lab:
            report = call(lab, root, max_requests=1)["report"]
            self.assertEqual(report["terminal_state"], "STOPPED")
            self.assertEqual(report["stop_reason"], "BUDGET_EXHAUSTED")
            self.assertEqual(report["observations"]["requests_fully_sent"], 1)
            self.assertEqual(report["observations"]["server_application_dispatches"], 1)

    def test_revoke_before_dispatch_and_between_connect_and_send(self):
        with TemporaryDirectory() as root, open_lab("library") as lab:
            approval = approval_for(lab)
            c = LocalLabController(lab, approval, selected_approval_sha256=digest(approval), output=root)
            c.revoke()
            with patch.object(socket.socket, "connect_ex", side_effect=AssertionError("revoked connect")):
                self.assertIsNone(c.submit("lib-member-a"))
            report = c.finish()["report"]
            self.assertEqual(report["observations"]["connect_attempts"], 0)
            self.assertEqual(report["observations"]["server_handler_requests"], 0)
            self.assertEqual(report["stop_reason"], "REVOKED")
        with TemporaryDirectory() as root, open_lab("library") as lab:
            approval = approval_for(lab)
            c = LocalLabController(lab, approval, selected_approval_sha256=digest(approval), output=root)
            original = socket.socket.getpeername

            def after_connect(sock):
                peer = original(sock)
                if peer == ("127.0.0.1", lab.port):
                    c.revoke()
                return peer
            with patch.object(socket.socket, "getpeername", after_connect):
                c.submit("lib-member-a")
            report = c.finish()["report"]
            self.assertEqual(report["observations"]["connect_attempts"], 1)
            self.assertEqual(report["observations"]["requests_first_send"], 0)
            self.assertEqual(report["observations"]["server_handler_requests"], 0)
            self.assertEqual(report["stop_reason"], "REVOKED")

    def test_binding_drift_and_expiration_stop_before_connect(self):
        with TemporaryDirectory() as root, open_lab("library") as lab:
            approval = approval_for(lab)
            c = LocalLabController(lab, approval, selected_approval_sha256=digest(approval), output=root)
            lab._server.session_nonce = "a" * 48
            with patch.object(socket.socket, "connect_ex", side_effect=AssertionError("drift connect")):
                self.assertIsNone(c.submit("lib-member-a"))
            report = c.finish()["report"]
            self.assertEqual(report["stop_reason"], "LAB_BINDING_CHANGED")
            self.assertEqual(report["observations"]["server_handler_requests"], 0)
        with TemporaryDirectory() as root, open_lab("library") as lab:
            approval = approval_for(lab)
            c = LocalLabController(lab, approval, selected_approval_sha256=digest(approval), output=root)
            c._deadline = time.monotonic() - 1
            with patch.object(socket.socket, "connect_ex", side_effect=AssertionError("expired connect")):
                self.assertIsNone(c.submit("lib-member-a"))
            self.assertEqual(c.finish()["report"]["stop_reason"], "APPROVAL_OR_BUDGET_EXPIRED")

    def test_audit_failure_prevents_send_and_success_manifest(self):
        with TemporaryDirectory() as root, open_lab("library") as lab:
            approval = approval_for(lab)
            c = LocalLabController(lab, approval, selected_approval_sha256=digest(approval), output=root)
            original = c.journal.emit

            def fail_send(kind, **facts):
                if kind == "SEND_INTENT":
                    raise OSError("injected local audit failure")
                original(kind, **facts)
            with patch.object(c.journal, "emit", fail_send):
                row = c.submit("lib-member-a")
                self.assertEqual(row["request_bytes_sent"], 0)
                result = c.finish()
            self.assertEqual(result["status"], "INCOMPLETE_AUDIT")
            self.assertEqual(result["handler_requests"], 0)
            self.assertFalse((Path(result["evidence_directory"]) / "manifest.json").exists())

    def test_actual_disclosing_service_mutation_not_oracle_change(self):
        def leak(route, who, roles):
            if route.target == "/library/volumes/volume-b" and who == "member":
                return 200, dict(route.data)
            return application_response(route, who, roles)
        with TemporaryDirectory() as root, open_lab("library") as lab:
            approval = approval_for(lab)
            snapshot = (digest(lab.openapi_bytes), digest(lab.oracle_bytes), lab.scope_descriptor)
            with patch("labs.contract_http_lab.lab.application_response", leak):
                result = execute(lab, approval, selected_approval_sha256=digest(approval), output=root)
            self.assertEqual(snapshot, (digest(lab.openapi_bytes), digest(lab.oracle_bytes), lab.scope_descriptor))
            by_id = {x["check_id"]: x for x in result["report"]["results"]}
            self.assertEqual(by_id["lib-member-b"]["conclusion"], "FAIL")
            self.assertEqual(by_id["lib-member-b"]["assertion"], "CONFIRMED_DISCLOSURE")
            self.assertEqual(result["report"]["observations"]["server_application_dispatches"], 6)

    def test_actual_overdenial_mutation_and_missing_positive_control(self):
        def deny(route, who, roles):
            if route.target == "/library/volumes/volume-b" and who == "librarian":
                return 403, {"error": "FORBIDDEN"}
            return application_response(route, who, roles)
        with TemporaryDirectory() as root, open_lab("library") as lab:
            approval = approval_for(lab)
            with patch("labs.contract_http_lab.lab.application_response", deny):
                result = execute(lab, approval, selected_approval_sha256=digest(approval), output=root)
            by_id = {x["check_id"]: x for x in result["report"]["results"]}
            self.assertEqual(by_id["lib-librarian-b"]["assertion"], "CONFIRMED_OVERDENIAL")
            self.assertEqual(by_id["lib-member-b"]["assertion"], "MISSING_POSITIVE_CONTROL")
            self.assertEqual(by_id["lib-guest-b"]["conclusion"], "INCONCLUSIVE")

    def test_actual_200_refusal_and_unexpected_content_are_inconclusive(self):
        def bad(route, who, roles):
            if route.target == "/library/volumes/volume-b" and who == "member":
                return 200, {"error": "FORBIDDEN"}
            return application_response(route, who, roles)
        with TemporaryDirectory() as root, open_lab("library") as lab:
            with patch("labs.contract_http_lab.lab.application_response", bad):
                result = call(lab, root)
            by_id = {x["check_id"]: x for x in result["report"]["results"]}
            self.assertEqual(by_id["lib-member-b"]["conclusion"], "INCONCLUSIVE")

    def test_missing_witness_and_timeout_not_pass(self):
        original_reply = _Handler._reply

        def omitted_witness(self, status, body):
            if getattr(self, "_product_action", None) and self.server.witness:
                self.server.witness.pop()
            return original_reply(self, status, body)
        entries = []

        def spy_application(route, identity, roles):
            entries.append((route.target, identity))
            return application_response(route, identity, roles)

        with TemporaryDirectory() as root, open_lab("library") as lab:
            with patch("labs.contract_http_lab.lab.application_response", spy_application), \
                    patch.object(_Handler, "_reply", omitted_witness):
                result = call(lab, root)
                report = result["report"]
            self.assertEqual(len(entries), 1)
            self.assertEqual(report["terminal_state"], "STOPPED")
            self.assertEqual(report["result_counts"]["PASS"], 0)
            self.assertEqual(report["result_counts"]["INCONCLUSIVE"], 6)
            self.assertEqual(report["observations"]["server_application_dispatches"], 1)
            self.assertEqual(report["observations"]["server_witness_rows"], 0)
            self.assertFalse(report["handler_association_consistent"])
            self.assertEqual(report["observations"]["requests_fully_sent"], 1)
            self.assertEqual(verify_live_run(result["evidence_directory"])["report"], report)

        def delayed(route, who, roles):
            time.sleep(1.5)
            return application_response(route, who, roles)
        with TemporaryDirectory() as root, open_lab("library") as lab:
            with patch("labs.contract_http_lab.lab.application_response", delayed):
                report = call(lab, root)["report"]
            self.assertEqual(report["stop_reason"], "TRANSPORT_TIMEOUT")
            self.assertEqual(report["result_counts"]["PASS"], 0)
            self.assertEqual(report["observations"]["requests_fully_sent"], 1)
            self.assertEqual(report["observations"]["valid_json_responses"], 0)

    def test_rehashed_tampered_report_fails_readonly_recompute(self):
        with TemporaryDirectory() as root, open_lab("library") as lab:
            result = call(lab, root)
            folder = Path(result["evidence_directory"])
            report_path = folder / "report.json"
            changed = strict_read(report_path.read_bytes())
            changed["result_counts"]["PASS"] = 400
            data = encode(changed)
            report_path.write_bytes(data)
            manifest_path = folder / "manifest.json"
            manifest = strict_read(manifest_path.read_bytes())
            manifest["files_sha256"]["report.json"] = digest(data)
            manifest["run_digest"] = digest(encode(manifest["files_sha256"]))
            manifest_path.write_bytes(encode(manifest))
            with self.assertRaisesRegex(InvalidInput, "LIVE_REPORT_NOT_REPRODUCIBLE"):
                verify_live_run(folder)

    def test_rehashed_handler_dispatch_count_cannot_be_less_than_retained_receipts(self):
        with TemporaryDirectory() as root, open_lab("library") as lab:
            result = call(lab, root)
            folder = Path(result["evidence_directory"])
            path = folder / "host_diagnostics.json"
            data = strict_read(path.read_bytes())
            data["application_dispatches"] = 0
            changed = encode(data)
            path.write_bytes(changed)
            manifest_path = folder / "manifest.json"
            manifest = strict_read(manifest_path.read_bytes())
            manifest["files_sha256"]["host_diagnostics.json"] = digest(changed)
            manifest["run_digest"] = digest(encode(manifest["files_sha256"]))
            manifest_path.write_bytes(encode(manifest))
            with self.assertRaisesRegex(InvalidInput, "LIVE_HANDLER_DIAGNOSTICS"):
                verify_live_run(folder)

    def test_v1_development_artifacts_are_not_reinterpreted_as_v2(self):
        with TemporaryDirectory() as root, open_lab("library") as lab:
            result = call(lab, root)
            folder = Path(result["evidence_directory"])
            path = folder / "manifest.json"
            manifest = strict_read(path.read_bytes())
            self.assertEqual(manifest["format"], "p3-product-local-live-evidence-v2")
            manifest["format"] = "p3-product-local-live-evidence-v1"
            path.write_bytes(encode(manifest))
            with self.assertRaisesRegex(InvalidInput, "INVALID_LIVE_MANIFEST"):
                verify_live_run(folder)

    def test_cli_entrypoint_requires_live_selection_and_readonly_check(self):
        with TemporaryDirectory() as root:
            cmd = [sys.executable, "-B", "-m", "security_core.delivery", "contract-live-lab",
                   "--scenario", "facilities", "--operator-ref", "cli-reviewer", "--review-ref",
                   "independent-oracle", "--output", root]
            with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True, encoding="utf-8") as p:
                plan = json.loads(p.stdout.readline())
                self.assertFalse(plan["network_requests_permitted_before_selection"])
                out, err = p.communicate(plan["approval_sha256"] + "\n", timeout=30)
                self.assertEqual(p.returncode, 0, out + err)
                result = json.loads(out)
            self.assertEqual(result["report"]["result_counts"]["PASS"], 8)
            verified = subprocess.run([sys.executable, "-B", "-m", "security_core.delivery",
                                       "contract-live-check", "--run", result["evidence_directory"]],
                                      capture_output=True, text=True, encoding="utf-8", timeout=15)
            self.assertEqual(verified.returncode, 0, verified.stdout + verified.stderr)
            self.assertEqual(json.loads(verified.stdout)["report"], result["report"])
            refused = subprocess.run(cmd, input="not-approved\n", capture_output=True, text=True,
                                     encoding="utf-8", timeout=15)
            self.assertEqual(refused.returncode, 2)
            self.assertIn("EXPLICIT_LOCAL_APPROVAL_REQUIRED", refused.stdout)


if __name__ == "__main__":
    main()
