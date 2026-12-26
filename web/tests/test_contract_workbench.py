"""Normal Web workbench coverage for the catalogue's pure memory-only inputs.

Tests use TestClient and disposable state, no target socket, real model, external
resources, or new independent live-lab probes.
"""
import base64
from io import BytesIO
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
import warnings
from zipfile import ZipFile
from zlib import error as ZipDecodeError

from fastapi.testclient import TestClient
from local_app import create_app
from model_storage import DemoState
from contract_review import ContractReviewError
from contract_workbench import ContractWorkbench, memory_only, _audit, SOURCE_KEYS, SOURCES, RUN_FILES
from security_core.http.openapi_contract import sha256

ORIGIN = "http://127.0.0.1:8765"


def as_b64(blob):
    return base64.b64encode(blob).decode("ascii")


def unpack(blob):
    with ZipFile(BytesIO(blob)) as ar:
        return {k: ar.read(k) for k in ar.namelist()}


def pack(entries):
    out = BytesIO()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        with ZipFile(out, "w") as ar:
            for key, value in entries:
                ar.writestr(key, value)
    return out.getvalue()


class ContractWorkbenchTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.state = DemoState(self.root / "state")
        self.client = TestClient(create_app(state=self.state), base_url=ORIGIN,
                                 client=("127.0.0.1", 49999)).__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)
        self.client.headers.update({"Origin": ORIGIN,
                                    "X-P3-Session": self.client.get("/api/status").json()["session"]})

    def get(self, path, code=200):
        response = self.client.get("/api/contract-workbench"+path)
        self.assertEqual(response.status_code, code, response.text[:400] if code != 200 else "")
        return response

    def post(self, path, raw, code=200):
        response = self.client.post("/api/contract-workbench"+path, json=raw)
        self.assertEqual(response.status_code, code, response.text[:500])
        if code != 200:
            self.assertNotIn("review", response.json())
            self.assertNotIn("simulated_result_counts", response.json())
        return response.json()

    def preview(self, name="schedule"):
        return self.post("/preview", dict(sample_id=name))

    def generate(self, p):
        return self.post("/run", dict(preview_id=p["preview_id"],
                                      approved_sha256=p["input_sha256"]["approval"], confirmed=True))

    def verified(self, result, expected_approved):
        r = result["review"]
        self.assertEqual(r["run_id"], result["run_id"])
        self.assertEqual(r["execution_kind"], "OFFLINE_SIMULATION")
        self.assertEqual(r["provenance"], "NO_NETWORK_SIMULATION")
        self.assertEqual(r["integrity"], "VERIFIED")
        self.assertEqual(r["consistency"], "CONSISTENT")
        self.assertEqual(r["input_binding"], "CONSISTENT")
        self.assertEqual(r["scope"]["approved_count"], expected_approved)
        self.assertEqual(r["simulated_result_counts"], dict(PASS=expected_approved, FAIL=0, INCONCLUSIVE=0))
        self.assertEqual(r["counts"]["request_count"], 0)
        self.assertEqual(r["actual_network_requests"], "NOT_MEASURED")
        self.assertIsNone(r["overall_verdict"])
        self.assertEqual(r["human_signoff"], "pending")
        self.assertFalse(r["approval_verified"])
        self.assertFalse(r["source_authenticated"])
        self.assertFalse(r["approval_at_execution_verified"])
        self.assertEqual(len(result["timeline"]), r["event_count"])
        self.assertEqual([v["sequence"] for v in result["timeline"]],
                         list(range(1, r["event_count"] + 1)))

    def test_catalogue_preview_and_real_memory_results_all_three(self):
        self.assertIn("wb-title", self.client.get("/").text)
        original = self.client.get("/api/registry").json()
        catalog = self.get("").json()
        self.assertEqual({item["id"] for item in catalog["samples"]},
                         {"library", "schedule", "warehouse"})
        self.assertEqual(catalog["runs"], [])
        for name, approved, excluded in (("warehouse",4,0),("schedule",4,1),("library",5,0)):
            with self.subTest(sample=name):
                p = self.preview(name)
                self.assertEqual(p["state"],"REVIEW_REQUIRED")
                self.assertEqual(p["provenance"],"NO_NETWORK_SIMULATION")
                self.assertFalse(p["network_requests_permitted"])
                self.assertEqual(len(p["scope"]["approved_case_ids"]),approved)
                self.assertEqual(len(p["not_approved_cases"]),excluded)
                self.assertEqual(p["scope"]["all_candidate_count"],approved+excluded)
                self.assertEqual(len(p["reviewed_cases"]),approved)
                self.assertEqual(len(p["artifacts"]),4)
                result = self.generate(p)
                self.verified(result, approved)
                self.assertEqual(result["source"],"GENERATED_IN_THIS_SESSION")
                self.assertEqual(result["review"]["scope"]["unapproved_count"],excluded)
                self.assertEqual(len(result["review"]["artifacts"]),8)
                if excluded:
                    rows = [c for c in result["review"]["cases"] if c["scope_status"]=="NOT_APPROVED"]
                    self.assertEqual(len(rows),excluded)
                    self.assertTrue(all(c["observation"] is None and c["simulated_conclusion"]=="NOT_APPROVED"
                                        for c in rows))
        self.assertEqual(len(self.get("").json()["runs"]),3)
        self.assertEqual(self.client.get("/api/registry").json(),original)

    def test_preview_never_executes_and_requires_explicit_digest_once(self):
        with patch("contract_workbench.execute",side_effect=AssertionError("preview executed")):
            p=self.preview()
            self.assertEqual(self.get("").json()["runs"],[])
            wrong=dict(preview_id=p["preview_id"],approved_sha256="0"*64,confirmed=True)
            self.post("/run",wrong,422)
            self.post("/run",{**wrong,"approved_sha256":p["input_sha256"]["approval"],"confirmed":False},422)
            self.post("/run",{"preview_id":p["preview_id"],"confirmed":True},422)
            self.assertEqual(self.get("").json()["runs"],[])
        result=self.generate(p)
        self.verified(result,4)
        self.post("/run",dict(preview_id=p["preview_id"],approved_sha256=p["input_sha256"]["approval"],confirmed=True),422)
        self.assertEqual(len(self.get("").json()["runs"]),1)

    def test_expired_preview_cannot_execute(self):
        station=ContractWorkbench()
        p=station.preview(dict(sample_id="warehouse"))
        token=p["preview_id"]
        station._previews[token]=station._previews[token]._replace(expires=time.monotonic()-1)
        with self.assertRaisesRegex(ContractReviewError,"WORKBENCH_PREVIEW_EXPIRED"):
            station.execute(dict(preview_id=token,approved_sha256=p["input_sha256"]["approval"],confirmed=True))
        self.assertEqual(station.catalogue()["runs"],[])

    def test_source_zip_exact_catalogue_and_unknown_material_rejected(self):
        archive=self.get("/sample/library/archive").content
        contents=unpack(archive)
        self.assertEqual(set(contents),set(SOURCES.values()))
        preview=self.post("/preview",dict(sample_zip=as_b64(archive)))
        self.assertEqual(preview["sample"]["id"],"library")
        self.assertEqual(preview["source"],"EXACT_CATALOGUE_ZIP")
        for artifact in preview["artifacts"]:
            self.assertEqual(artifact["sha256"],sha256(contents[SOURCES[artifact["role"]]]))
        self.verified(self.generate(preview),5)
        # Unknown bytes are rejected before compilation/execution; no external
        # destination or actual credential is ever supplied to the runner.
        unrelated={**contents,"oracle.json":contents["oracle.json"]+b" "}
        with patch("contract_workbench.compile_bundle",side_effect=AssertionError("unknown compiled")):
            self.post("/preview",dict(sample_zip=as_b64(pack(unrelated.items()))),422)
        self.post("/preview",dict(sample_id="unknown"),422)
        self.post("/preview",dict(sample_id="library",target="not-supported"),422)

    def test_zip_exact_names_duplicate_extra_missing_and_directory(self):
        inputs=unpack(self.get("/sample/schedule/archive").content)
        examples=list(inputs.items())
        bad=[examples[:-1],examples+[(examples[0][0],examples[0][1])],
             examples+[("extra.json",b"{}")],
             [("folder/"+k,v) if k=="openapi.json" else (k,v) for k,v in examples]]
        # Malformed compressed material must produce a controlled rejection.
        with patch("contract_workbench.ZipFile",side_effect=ZipDecodeError("corrupt compressed bytes")):
            self.post("/preview",dict(sample_zip=as_b64(pack(examples))),422)
        for entries in bad:
            with self.subTest(names=[k for k,_ in entries]):
                self.post("/preview",dict(sample_zip=as_b64(pack(entries))),422)
        self.assertEqual(self.get("").json()["runs"],[])

    def test_archive_is_complete_and_reimport_read_only(self):
        result=self.generate(self.preview())
        run_id=result["run_id"]
        archive=self.get("/run/"+run_id+"/archive").content
        contents=unpack(archive)
        self.assertEqual(set(contents),set(RUN_FILES.values()))
        artifacts={row["role"]:row["sha256"] for row in result["review"]["artifacts"]}
        for role,name in RUN_FILES.items():
            self.assertEqual(sha256(contents[name]),artifacts[role])
        with patch("contract_workbench.execute",side_effect=AssertionError("archive rerun")):
            replay=self.get("/run/"+run_id).json()
            imported=self.post("/import",dict(run_zip=as_b64(archive)))
            other=ContractWorkbench().import_archive(dict(run_zip=as_b64(archive)))
        self.assertEqual(replay["review"],result["review"])
        self.assertEqual(imported["import_action"],"READ_ONLY_VERIFIED_ARCHIVE")
        self.assertEqual(other["source"],"IMPORTED_ARCHIVE_READ_ONLY")
        self.assertEqual(other["review"],result["review"])
        self.assertEqual(len(self.get("").json()["runs"]),1)

    def test_archive_changed_binding_or_missing_never_returns_pass(self):
        result=self.generate(self.preview())
        archive=unpack(self.get("/run/"+result["run_id"]+"/archive").content)
        changed={**archive,"contract_input_binding.json":b"{}"}
        missing={k:v for k,v in archive.items() if k!="events.jsonl"}
        for blob in (changed,missing):
            self.post("/import",dict(run_zip=as_b64(pack(blob.items()))),422)
        self.assertEqual(len(self.get("").json()["runs"]),1)

    def test_compare_two_actual_verified_runs_no_overall_verdict(self):
        a=self.generate(self.preview("schedule"))
        b=self.generate(self.preview("library"))
        with patch("contract_workbench.execute",side_effect=AssertionError("compare rerun")):
            value=self.post("/compare",dict(left_run_id=a["run_id"],right_run_id=b["run_id"]))
        self.assertFalse(value["same_sample"])
        self.assertIsNone(value["overall_verdict"])
        self.assertEqual(value["left"]["simulated_result_counts"]["PASS"],4)
        self.assertEqual(value["right"]["simulated_result_counts"]["PASS"],5)
        self.assertEqual(value["left"]["scope"]["unapproved_count"],1)
        self.assertEqual(value["right"]["scope"]["unapproved_count"],0)
        self.post("/compare",dict(left_run_id=a["run_id"],right_run_id=a["run_id"]),422)

    def test_context_guard_records_denied_event_even_if_caught(self):
        # Test the normal guard bookkeeping using symbolic audit event labels,
        # without creating a socket or invoking a process.
        for event in ("socket.connect","subprocess.Popen","urllib.Request"):
            with self.subTest(event=event):
                with self.assertRaisesRegex(ContractReviewError,"WORKBENCH_MEMORY_ONLY_GUARD"):
                    with memory_only():
                        try:
                            _audit(event,())
                        except ContractReviewError:
                            pass

    def test_session_token_required_and_state_never_starts_live_runner(self):
        with tempfile.TemporaryDirectory() as temp:
            client=TestClient(create_app(state=DemoState(Path(temp))),base_url=ORIGIN,
                              client=("127.0.0.1",49999))
            failure=client.post("/api/contract-workbench/preview",json=dict(sample_id="library"),
                                headers={"Origin":ORIGIN})
            self.assertEqual(failure.status_code,403)
        paths={route.path for route in create_app(state=self.state).routes}
        self.assertFalse(any("/contract-workbench/" in path and "live" in path for path in paths))
