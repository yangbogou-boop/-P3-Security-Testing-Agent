"""Tests for our own toy service; no product, model or external connections."""
from pathlib import Path
from http.client import HTTPConnection
import time
from tempfile import TemporaryDirectory
from unittest import TestCase, main
import json
import socket
from unittest.mock import patch

from .evidence import compare_observation, run, verify_run
from .lab import Observation, SCENARIOS, build_target, digest, json_bytes, open_lab, strict_read


class LabTests(TestCase):
    def test_materialized_openapi_and_closed_restart(self):
        with open_lab("library") as lab:
            spec = strict_read(lab.openapi_bytes)
            self.assertEqual(spec["servers"], [{"url": lab.base_url}])
            self.assertTrue(lab.base_url.startswith("http://127.0.0.1:"))
            self.assertGreater(lab.port, 0)
            first_id = lab.scope_descriptor["session_id"]
            headers = lab.headers_for("librarian")
            lab.request_case("lib-librarian-a")
        self.assertTrue(lab.diagnostics["closed"])
        self.assertEqual(lab.diagnostics["application_dispatches"], 1)
        with self.assertRaisesRegex(RuntimeError, "LAB_NOT_RUNNING"):
            lab.request_case("lib-librarian-a")
        with self.assertRaisesRegex(RuntimeError, "LAB_SESSION_NOT_REUSABLE"):
            with lab:
                pass
        with open_lab("library") as new:
            self.assertNotEqual(first_id, new.scope_descriptor["session_id"])
            self.assertNotEqual(headers["Authorization"], new.headers_for("librarian")["Authorization"])
            self.assertEqual(new.diagnostics["wire_requests"], 0)

    def test_budget_prevents_second_client_dispatch(self):
        with open_lab("facilities", budget=1) as lab:
            lab.request_case("fac-observer-n-summary")
            with self.assertRaisesRegex(RuntimeError, "LAB_CLIENT_BUDGET_EXHAUSTED"):
                lab.request_case("fac-coordinator-n-detail")
        self.assertEqual(lab.diagnostics["wire_requests"], 1)
        self.assertEqual(lab.diagnostics["application_dispatches"], 1)

    def test_server_budget_rejects_more_work_inside_own_lab(self):
        # A second known GET with valid synthetic headers to our own fixture;
        # tests the server guard independently of reference-client budget.
        with open_lab("library", budget=1) as lab:
            self.assertEqual(lab.request_case("lib-member-a").status, 200)
            connection = HTTPConnection("127.0.0.1", lab.port, timeout=1)
            try:
                connection.request("GET", "/library/volumes/volume-a",
                                   headers=lab.headers_for("member"))
                response = connection.getresponse()
                response.read(4096)
                self.assertEqual(response.status, 429)
            finally:
                connection.close()
        self.assertEqual(lab.diagnostics["application_dispatches"], 1)
        self.assertEqual(lab.diagnostics["wire_requests"], 2)
        self.assertEqual(lab.diagnostics["rejected_after_budget"], 1)

    def test_session_binding_does_not_cross_own_labs(self):
        # Both listeners are ours. Use one toy session's binding at the other
        # exact local authority; the second guard must prevent app dispatch.
        with open_lab("library") as first, open_lab("library") as second:
            headers = first.headers_for("member")
            headers["Host"] = second.base_url.removeprefix("http://")
            connection = HTTPConnection("127.0.0.1", second.port, timeout=1)
            try:
                connection.request("GET", "/library/volumes/volume-a", headers=headers)
                response = connection.getresponse()
                response.read(4096)
                self.assertEqual(response.status, 403)
            finally:
                connection.close()
        self.assertEqual(first.diagnostics["application_dispatches"], 0)
        self.assertEqual(second.diagnostics["application_dispatches"], 0)
        self.assertEqual(second.diagnostics["guard_rejections"], 1)

    def test_expiry_prevents_client_attempt_before_socket(self):
        with open_lab("library") as lab:
            lab._server.deadline = time.monotonic() - 1
            with patch("labs.contract_http_lab.lab.HTTPConnection",
                       side_effect=AssertionError("expired transport")):
                with self.assertRaisesRegex(RuntimeError, "LAB_EXPIRED"):
                    lab.request_case("lib-member-a")
        self.assertEqual(lab.diagnostics["client_attempts"], 0)
        self.assertEqual(lab.diagnostics["wire_requests"], 0)

    def test_unknown_case_and_identity_fail_before_socket(self):
        with open_lab("library") as lab:
            with patch("labs.contract_http_lab.lab.HTTPConnection",
                       side_effect=AssertionError("unexpected transport")):
                with self.assertRaisesRegex(ValueError, "UNKNOWN_SELF_CHECK_CASE"):
                    lab.request_case("not-approved")
                with self.assertRaisesRegex(ValueError, "UNKNOWN_SYNTHETIC_IDENTITY"):
                    lab.headers_for("not-approved")
            self.assertEqual(lab.diagnostics["wire_requests"], 0)

    def test_unknown_scenario_and_invalid_limits(self):
        for args in (("https://example.invalid", None, 20),
                     ("library", 0, 20), ("library", 65, 20),
                     ("library", True, 20), ("library", 1, 0), ("library", 1, 61)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                open_lab(*args)

    def test_ambiguous_and_unapproved_params_are_inert(self):
        with open_lab("facilities") as lab:
            spec = strict_read(lab.openapi_bytes)
            row = strict_read(lab.oracle_bytes)["cases"][0]
            self.assertEqual(build_target(spec, row), "/facilities/north/status?view=summary")
            for change in ({"zone_id": "../south"}, {"zone_id": "east"}, {}):
                other = dict(row, path_params=change)
                with self.assertRaises(ValueError):
                    build_target(spec, other)
            self.assertEqual(lab.diagnostics["wire_requests"], 0)

    def test_wrong_oracle_results_do_not_drive_service(self):
        with open_lab("library") as lab:
            row = strict_read(lab.oracle_bytes)["cases"][0]
            observed = lab.request_case(row["check_id"])
            self.assertEqual(compare_observation(row, observed)["result"], "MATCH")
            changed = dict(row, expected_fields=dict(row["expected_fields"], state="changed"))
            self.assertEqual(compare_observation(changed, observed)["result"], "MISMATCH")
            wrong = Observation(row["check_id"], 403, observed.body, "application/json", 0)
            self.assertEqual(compare_observation(row, wrong)["result"], "MISMATCH")

    def test_body_rejects_duplicate_nonfinite_and_secrets(self):
        with open_lab("library") as lab:
            row = strict_read(lab.oracle_bytes)["cases"][0]
            for body in (b'{"state":"available","state":"available"}', b'{"new":1e400}',
                         json_bytes(dict(row["expected_fields"], unexpected_field="toy-secret"))):
                result = compare_observation(row, Observation(row["check_id"], 200, body,
                                                              "application/json", 0))
                self.assertEqual(result["result"], "MISMATCH")
                self.assertNotIn("unexpected_field", json.dumps(result))
                self.assertNotIn("toy-secret", json.dumps(result))
            self.assertEqual(lab.diagnostics["wire_requests"], 0)

    def test_actual_read_only_cases_and_readonly_verification(self):
        with TemporaryDirectory() as root:
            destination = Path(root) / "run"
            result = run(destination)
            self.assertEqual([row["scenario"] for row in result["scenario_results"]], list(SCENARIOS))
            self.assertEqual(sum(row["matched"] for row in result["scenario_results"]), 22)
            self.assertEqual(sum(row["actual_wire_requests"] for row in result["scenario_results"]), 22)
            self.assertEqual(sum(row["held_out"] for row in result["scenario_results"]), 1)
            self.assertIsNone(result["product_overall_verdict"])
            for row in result["scenario_results"]:
                self.assertEqual(row["status"], "FIXTURE_CONFORMS")
                folder = destination / row["scenario"]
                with patch("labs.contract_http_lab.lab.HTTPConnection",
                           side_effect=AssertionError("verifier must not connect")):
                    self.assertEqual(verify_run(folder), row)
                # Ephemeral synthetic bearer/session values must not persist.
                persisted = b"".join(path.read_bytes() for path in folder.iterdir())
                self.assertNotIn(b"X-P3-Lab-Session", persisted)
                self.assertNotRegex(persisted.decode("utf-8"), r"teaching-[a-f0-9]{48}")
            with self.assertRaises(FileExistsError):
                run(destination)

    def test_rehashed_changed_result_is_not_accepted(self):
        with TemporaryDirectory() as root:
            destination = Path(root) / "run"
            run(destination, "library")
            folder = destination / "library"
            path = folder / "observations.json"
            results = strict_read(path.read_bytes())
            results[0]["observed_status"] = 403
            replacement = json_bytes(results)
            path.write_bytes(replacement)
            manifest_path = folder / "manifest.json"
            manifest = strict_read(manifest_path.read_bytes())
            manifest["files_sha256"]["observations.json"] = digest(replacement)
            manifest_path.write_bytes(json_bytes(manifest))
            with self.assertRaisesRegex(ValueError, "REPORTED_RESULT_NOT_REPRODUCIBLE"):
                verify_run(folder)

    def test_rehashed_changed_oracle_is_not_accepted(self):
        with TemporaryDirectory() as root:
            destination = Path(root) / "run"
            run(destination, "library")
            folder = destination / "library"
            path = folder / "oracle.json"
            oracle = strict_read(path.read_bytes())
            oracle["cases"][0]["expected_fields"]["state"] = "wrong"
            replacement = json_bytes(oracle)
            path.write_bytes(replacement)
            manifest_path = folder / "manifest.json"
            manifest = strict_read(manifest_path.read_bytes())
            manifest["files_sha256"]["oracle.json"] = digest(replacement)
            manifest_path.write_bytes(json_bytes(manifest))
            with self.assertRaisesRegex(ValueError, "ORACLE_DRIFT"):
                verify_run(folder)

    def test_transport_audit_only_created_local_port(self):
        # Observe getaddrinfo/connect without weakening the actual listener.
        destinations = []
        original = socket.socket.connect

        def scoped(sock, address):
            if isinstance(address, tuple):
                host, port = address[0:2]
                destinations.append((host, port))
                self.assertEqual(host, "127.0.0.1")
                self.assertEqual(port, lab.port)
            return original(sock, address)

        with open_lab("museum") as lab:
            with patch.object(socket.socket, "connect", scoped):
                for case_id in lab.case_ids:
                    lab.request_case(case_id)
            self.assertEqual(len(destinations), len(lab.case_ids))

    def test_control_ids_bind_positive_to_same_operation_and_args(self):
        with open_lab("museum") as lab:
            rows = strict_read(lab.oracle_bytes)["cases"]
            allowed = {row["check_id"]: row for row in rows if row["expected"] == "ALLOW"}
            for row in rows:
                if row["expected"] == "DENY":
                    control = allowed[row["control_id"]]
                    self.assertNotEqual(row["identity_ref"], control["identity_ref"])
                    for key in ("operation_id", "path_params", "query"):
                        self.assertEqual(row[key], control[key])


if __name__ == "__main__":
    main()
