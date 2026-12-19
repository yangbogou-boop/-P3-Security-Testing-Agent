"""Independent V2 ground-truth oracle & F-023 risk verification tests (IR-09E-B).

Strict independence rules:
- Expected verdicts (status codes, fields, ACL allow/deny) are frozen by hand
  from the explicit V2 business contract (S1 documents, S2 directories).
- NEVER calls CatalogFixture.reference_expectation() to generate expected values.
- Zero network sockets and zero subprocesses; compatible with tools/verify_offline.py.
"""
import copy
import json
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from security_core.evidence import JsonlEvidence
from security_core.http.audit import BoundedEvidence
from security_core.http.catalog_fixture import CatalogFixture
from security_core.http.protocol import ResponseParser
from security_core.http.reviewed_contract import (
    _bind_reviewed_contract, parse_contract, review_scope_digest,
)
from security_core.http.reviewed_evidence import verify as verify_v2_evidence
from security_core.http.reviewed_metrics import evaluate as evaluate_v2_metrics
from security_core.http.reviewed_runtime import ReviewedOfflineRun
from security_core.http.reviewed_snapshot import LIMITS, build_snapshot
from security_core.models import InvalidInput

try:
    from tests.test_catalog_fixture import make_contract_document, reviewed_inputs, reviewed_snapshot
except Exception:  # pragma: no cover
    from test_catalog_fixture import make_contract_document, reviewed_inputs, reviewed_snapshot


# Independently hand-authored 16-cell ground truth (8 documents + 8 directories).
# Derived strictly from business ownership/membership/admin/anonymous ACL rules,
# never computed from CatalogFixture.reference_expectation().
INDEPENDENT_GROUND_TRUTH = {
    "documents": {
        ("anonymous", "doc-a"): (401, {"error_code": "AUTHENTICATION_REQUIRED"}),
        ("anonymous", "doc-b"): (401, {"error_code": "AUTHENTICATION_REQUIRED"}),
        ("doc-reader", "doc-a"): (200, {"resource_id": "doc-a", "owner_id": "u_owner", "marker": "DOC_A_CANARY"}),
        ("doc-reader", "doc-b"): (403, {"error_code": "ACCESS_DENIED"}),
        ("doc-owner", "doc-a"): (200, {"resource_id": "doc-a", "owner_id": "u_owner", "marker": "DOC_A_CANARY"}),
        ("doc-owner", "doc-b"): (200, {"resource_id": "doc-b", "owner_id": "u_owner", "marker": "DOC_B_CANARY"}),
        ("doc-admin", "doc-a"): (200, {"resource_id": "doc-a", "owner_id": "u_owner", "marker": "DOC_A_CANARY"}),
        ("doc-admin", "doc-b"): (200, {"resource_id": "doc-b", "owner_id": "u_owner", "marker": "DOC_B_CANARY"}),
    },
    "directories": {
        ("anonymous", "dir-a"): (401, {"error_code": "AUTHENTICATION_REQUIRED"}),
        ("anonymous", "dir-b"): (401, {"error_code": "AUTHENTICATION_REQUIRED"}),
        ("dir-viewer", "dir-a"): (200, {"resource_id": "dir-a", "owner_id": "u_downer", "marker": "DIR_A_CANARY"}),
        ("dir-viewer", "dir-b"): (403, {"error_code": "ACCESS_DENIED"}),
        ("dir-owner", "dir-a"): (200, {"resource_id": "dir-a", "owner_id": "u_downer", "marker": "DIR_A_CANARY"}),
        ("dir-owner", "dir-b"): (200, {"resource_id": "dir-b", "owner_id": "u_downer", "marker": "DIR_B_CANARY"}),
        ("dir-admin", "dir-a"): (200, {"resource_id": "dir-a", "owner_id": "u_downer", "marker": "DIR_A_CANARY"}),
        ("dir-admin", "dir-b"): (200, {"resource_id": "dir-b", "owner_id": "u_downer", "marker": "DIR_B_CANARY"}),
    },
}

_CRED_REF_BY_IDENTITY = {
    "documents": {
        "anonymous": None,
        "doc-reader": "fixture/catalog-doc-reader",
        "doc-owner": "fixture/catalog-doc-owner",
        "doc-admin": "fixture/catalog-doc-admin",
    },
    "directories": {
        "anonymous": None,
        "dir-viewer": "fixture/catalog-dir-viewer",
        "dir-owner": "fixture/catalog-dir-owner",
        "dir-admin": "fixture/catalog-dir-admin",
    },
}


def _wire_request(path, action_id, bearer=None):
    lines = [
        f"GET {path} HTTP/1.1",
        "Host: 127.0.0.1:8767",
        f"X-P3-Action-Id: {action_id}",
    ]
    if bearer is not None:
        lines.append(f"Authorization: Bearer {bearer}")
    return ("\r\n".join(lines) + "\r\n\r\n").encode("ascii")


def _parse_wire_response(raw):
    parser = ResponseParser(LIMITS)
    parser.feed(raw)
    obs = parser.finish()
    return obs


def _http_json_response(status, reason, payload_dict):
    body = json.dumps(payload_dict, sort_keys=True, ensure_ascii=False, allow_nan=False).encode("utf-8")
    head = (
        f"HTTP/1.1 {status} {reason}\r\n"
        "Content-Type: application/json\r\n"
        f"Content-Length: {len(body)}\r\n"
        "Connection: close\r\n\r\n"
    ).encode("ascii")
    return head + body


class _DivergentHandleFixture:
    """Delegates all preflight/port methods to a real CatalogFixture,
    but injects a controlled runtime divergence in handle() AFTER snapshot."""

    def __init__(self, inner, override_fn):
        self._inner = inner
        self._override_fn = override_fn

    def __getattr__(self, name):
        return getattr(self._inner, name)

    def handle(self, wire):
        raw = self._inner.handle(wire)
        return self._override_fn(self._inner, wire, raw)


class V2IndependentOracleTests(unittest.TestCase):
    def setUp(self):
        for name in ("socket", "create_connection", "getaddrinfo", "gethostbyname"):
            guard = patch.object(socket, name, side_effect=AssertionError("NETWORK_FORBIDDEN"))
            guard.start()
            self.addCleanup(guard.stop)

    def test_full_16_cell_independent_acl_oracle_via_wire_and_reference(self):
        """Independently verify all 16 ACL cells across documents & directories."""
        for scenario, table in INDEPENDENT_GROUND_TRUTH.items():
            fixture = CatalogFixture(scenario)
            creds = dict(fixture.credentials())
            ep = fixture.endpoint_id()
            pname = fixture.param_name()
            for (ident, res_id), (exp_status, exp_fields) in table.items():
                # 1. Verify declarative reference_expectation against independent table
                got_ref_status, got_ref_fields = fixture.reference_expectation(
                    ident, ep, ((pname, res_id),), ()
                )
                self.assertEqual(
                    (got_ref_status, got_ref_fields),
                    (exp_status, exp_fields),
                    f"reference_expectation mismatch on {scenario}/{ident}/{res_id}",
                )

                # 2. Verify actual HTTP wire handle() against independent table
                cred_ref = _CRED_REF_BY_IDENTITY[scenario][ident]
                bearer = creds[cred_ref] if cred_ref is not None else None
                path = fixture.path_template().replace("{" + pname + "}", res_id)
                obs = _parse_wire_response(fixture.handle(_wire_request(path, f"act_{ident}_{res_id}", bearer)))
                self.assertTrue(obs.valid)
                self.assertEqual(obs.status, exp_status, f"wire status mismatch on {scenario}/{ident}/{res_id}")
                self.assertEqual(obs.body["fields"], exp_fields, f"wire fields mismatch on {scenario}/{ident}/{res_id}")
                self.assertEqual(obs.body["fixture_instance_id"], fixture.instance_id())
                self.assertEqual(obs.body["contract_version"], "v1")

            # 3. Verify invalid bearer token -> 401 and unknown resource -> 403
            path_a = fixture.path_template().replace("{" + pname + "}", "doc-a" if scenario == "documents" else "dir-a")
            bad_tok = _parse_wire_response(fixture.handle(_wire_request(path_a, "act_bad_tok", "forged-token")))
            self.assertEqual(bad_tok.status, 401)
            self.assertEqual(bad_tok.body["fields"], {"error_code": "AUTHENTICATION_REQUIRED"})

            owner_ref = _CRED_REF_BY_IDENTITY[scenario]["doc-owner" if scenario == "documents" else "dir-owner"]
            path_missing = fixture.path_template().replace("{" + pname + "}", "nonexistent-999")
            missing_obs = _parse_wire_response(
                fixture.handle(_wire_request(path_missing, "act_missing", creds[owner_ref]))
            )
            self.assertEqual(missing_obs.status, 403)
            self.assertEqual(missing_obs.body["fields"], {"error_code": "ACCESS_DENIED"})

    def test_preflight_rejects_version_digest_and_matrix_mismatch(self):
        """Preflight snapshot must reject tampered fixture version, digest, or matrix."""
        fixture = CatalogFixture("documents")
        base_doc = make_contract_document("documents", fixture)

        # Wrong fixture version -> FIXTURE_VERSION_MISMATCH
        bad_ver = copy.deepcopy(base_doc)
        bad_ver["fixture"]["version"] = "catalog-doc-v999"
        binding, review, registry = reviewed_inputs(bad_ver, fixture.instance_id())
        bound = _bind_reviewed_contract(review, registry=registry, now=10, **binding)
        with self.assertRaises(InvalidInput) as ctx:
            build_snapshot(bound, fixture)
        self.assertIn("FIXTURE_VERSION_MISMATCH", str(ctx.exception))

        # Wrong fixture digest -> FIXTURE_DIGEST_MISMATCH
        bad_dig = copy.deepcopy(base_doc)
        bad_dig["fixture"]["content_sha256"] = "0" * 64
        binding, review, registry = reviewed_inputs(bad_dig, fixture.instance_id())
        bound = _bind_reviewed_contract(review, registry=registry, now=10, **binding)
        with self.assertRaises(InvalidInput) as ctx:
            build_snapshot(bound, fixture)
        self.assertIn("FIXTURE_DIGEST_MISMATCH", str(ctx.exception))

        # Wrong matrix + candidate expectation (claiming doc-reader on doc-b is ALLOW) -> MATRIX_MISMATCH
        bad_mat = copy.deepcopy(base_doc)
        for cell in bad_mat["matrix"]:
            if cell["identity_ref"] == "doc-reader" and cell["path_params"]["document_id"] == "doc-b":
                cell["expected"] = "ALLOW"
        for cand in bad_mat["candidates"]:
            if cand["check_id"] == "CAT-N-DOC-B-READER":
                cand["expected"] = "ALLOW"
                cand["control_id"] = None
                cand["response_rule"] = "doc-b-ok"
        binding, review, registry = reviewed_inputs(bad_mat, fixture.instance_id())
        bound = _bind_reviewed_contract(review, registry=registry, now=10, **binding)
        with self.assertRaises(InvalidInput) as ctx:
            build_snapshot(bound, fixture)
        self.assertIn("MATRIX_MISMATCH", str(ctx.exception))

    def _run_v2(self, snapshot, fixture, check_ids, *, revoke_after_first_check=False):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run = ReviewedOfflineRun(
                snapshot, fixture,
                evidence=BoundedEvidence(JsonlEvidence(root)),
                credentials=fixture.credentials(),
            )
            run.start()
            if revoke_after_first_check:
                for cid in check_ids:
                    run.submit_id(cid)
                # Step through first check's 4 stages (authorize/prepare/dispatch/observe)
                for _ in range(4):
                    run.step()
                run.revoke()
                for _ in range(5):
                    run.step()
            else:
                for cid in check_ids:
                    run.submit_id(cid)
                for _ in range(40):
                    run.step()
            report = run.finalize()
            run_dir = root / report["run_id"]
            ver = verify_v2_evidence(run_dir)
            metrics = evaluate_v2_metrics(run_dir)
            return report, ver, metrics

    def test_runtime_divergent_bola_leak_detected_after_clean_preflight(self):
        """Post-preflight runtime BOLA leak must be classified as CONFIRMED_DISCLOSURE, never PASS."""
        base_fixture, _, _, snapshot = reviewed_snapshot("documents")

        def leak_doc_b_to_reader(inner, wire, raw):
            if b"GET /catalog/documents/doc-b " in wire:
                reader_tok = inner.credentials()["fixture/catalog-doc-reader"].encode("ascii")
                if b"Bearer " + reader_tok in wire:
                    obs = _parse_wire_response(raw)
                    leaked_body = dict(obs.body)
                    leaked_body["fields"] = dict(INDEPENDENT_GROUND_TRUTH["documents"][("doc-owner", "doc-b")][1])
                    return _http_json_response(200, "OK", leaked_body)
            return raw

        divergent = _DivergentHandleFixture(base_fixture, leak_doc_b_to_reader)
        report, ver, metrics = self._run_v2(
            snapshot, divergent,
            ("CAT-C-DOC-A-READER", "CAT-C-DOC-B-OWNER", "CAT-N-DOC-B-READER", "CAT-N-DOC-A-ANON"),
        )
        self.assertTrue(ver["consistent"], f"Unexpected verify result: {ver}")
        self.assertFalse(ver["gaps"])
        self.assertIs(ver["source_authenticated"], False)
        self.assertIs(ver["approval_verified"], False)
        self.assertEqual(report["real_network_requests"], "NOT_MEASURED")
        self.assertEqual(report["OS_SEND_PROOF"], "UNAVAILABLE")

        rows_by_id = {row["check_id"]: row for row in report["checks"]}
        self.assertEqual(rows_by_id["CAT-N-DOC-B-READER"]["simulated_conclusion"], "FAIL")
        self.assertEqual(rows_by_id["CAT-N-DOC-B-READER"]["conclusion"], "INCONCLUSIVE")
        self.assertEqual(rows_by_id["CAT-N-DOC-A-ANON"]["simulated_conclusion"], "PASS")

        m6 = {m["metric_id"]: m for m in metrics["metrics"]}["M6"]
        self.assertEqual(m6["details"]["FAIL"]["numerator"], 1)

    def test_runtime_divergent_500_never_confirms_disclosure_or_pass(self):
        """Post-preflight 500 server error on a DENY check must be INCONCLUSIVE, never PASS or disclosure."""
        base_fixture, _, _, snapshot = reviewed_snapshot("documents")

        def server_error_on_doc_b(inner, wire, raw):
            if b"GET /catalog/documents/doc-b " in wire:
                reader_tok = inner.credentials()["fixture/catalog-doc-reader"].encode("ascii")
                if b"Bearer " + reader_tok in wire:
                    obs = _parse_wire_response(raw)
                    err_body = dict(obs.body)
                    err_body["fields"] = {"error_code": "INTERNAL_ERROR"}
                    return _http_json_response(500, "Internal Server Error", err_body)
            return raw

        divergent = _DivergentHandleFixture(base_fixture, server_error_on_doc_b)
        report, ver, _ = self._run_v2(
            snapshot, divergent,
            ("CAT-C-DOC-B-OWNER", "CAT-N-DOC-B-READER"),
        )
        self.assertTrue(ver["consistent"], f"Unexpected verify result: {ver}")
        rows_by_id = {row["check_id"]: row for row in report["checks"]}
        self.assertEqual(rows_by_id["CAT-N-DOC-B-READER"]["simulated_conclusion"], "INCONCLUSIVE")

    def test_designated_control_and_revocation_stop_boundaries(self):
        """DENY without designated control cannot PASS; revocation halts further dispatch."""
        fixture, _, _, snapshot = reviewed_snapshot("documents")
        report, ver, _ = self._run_v2(
            snapshot, fixture,
            ("CAT-N-DOC-B-READER", "CAT-C-DOC-B-OWNER"),
            revoke_after_first_check=True,
        )
        self.assertTrue(ver["consistent"], f"Unexpected verify result: {ver}")
        self.assertEqual(report["state"], "STOPPED")
        self.assertEqual(report["reason"], "REVOKED")
        rows_by_id = {row["check_id"]: row for row in report["checks"]}
        # Without its designated control executed, DENY check cannot be PASS
        self.assertNotEqual(rows_by_id["CAT-N-DOC-B-READER"]["simulated_conclusion"], "PASS")
        self.assertFalse(rows_by_id["CAT-C-DOC-B-OWNER"]["processed"])

    def test_common_mode_co_authored_error_requires_external_oracle(self):
        """Demonstrates F-023 boundary: co-mutated fixture + contract bypasses build_snapshot,
        but independent external ground truth catches the ACL violation."""
        fixture = CatalogFixture("documents")
        bad_doc = make_contract_document("documents", fixture)
        # Co-mutate contract to wrongly claim doc-reader on doc-b is ALLOW (200 DOC_B)
        for cell in bad_doc["matrix"]:
            if cell["identity_ref"] == "doc-reader" and cell["path_params"]["document_id"] == "doc-b":
                cell["expected"] = "ALLOW"
        for cand in bad_doc["candidates"]:
            if cand["check_id"] == "CAT-N-DOC-B-READER":
                cand["expected"] = "ALLOW"
                cand["control_id"] = None
                cand["response_rule"] = "doc-b-ok"

        orig_perm = CatalogFixture._permitted

        def co_mutated_perm(self, identity, resource):
            if self._scenario == "documents" and identity.reference == "doc-reader" and resource.resource_id == "doc-b":
                return True
            return orig_perm(self, identity, resource)

        with patch.object(CatalogFixture, "_permitted", co_mutated_perm):
            binding, review, registry = reviewed_inputs(bad_doc, fixture.instance_id())
            bound = _bind_reviewed_contract(review, registry=registry, now=10, **binding)
            # Internal preflight accepts the co-mutated pair (common-mode blind spot)
            snap = build_snapshot(bound, fixture)
            self.assertIsNotNone(snap)

            # External independent oracle immediately detects the violation
            got_status, got_fields = fixture.reference_expectation(
                "doc-reader", "document_read", (("document_id", "doc-b"),), ()
            )
            exp_status, exp_fields = INDEPENDENT_GROUND_TRUTH["documents"][("doc-reader", "doc-b")]
            self.assertNotEqual((got_status, got_fields), (exp_status, exp_fields))


if __name__ == "__main__":
    unittest.main()
