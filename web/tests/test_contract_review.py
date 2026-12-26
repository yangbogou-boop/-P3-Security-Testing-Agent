"""Stage-2 Web review checks only real sealed synthetic fixture evidence."""
import base64
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

from fastapi.testclient import TestClient
from local_app import create_app
from model_storage import DemoState
from contract_review import STAGE2_KIND, STAGE3_KIND, TRIPLE, SOURCE_KEYS, LIMITS, LIVE_LIMITS
from security_core.evidence import JsonlEvidence
from security_core.evidence_verification import verify_run_evidence_with_report
from security_core.http.contract_driven import (
    INPUT_BINDING_NAME, _assemble_reviewed_run, _binding_document, compile_bundle, encode, execute,
)
from security_core.http.openapi_contract import sha256

WEB = Path(__file__).resolve().parents[1]
ROOT = WEB.parent
sys.path.insert(0, str(ROOT/"tests"))
from test_contract_driven import (
    LeakyHandler, WrongBodyHandler, OverdenyHandler, blobs, mutant, run_all,
)

ORIGIN = "http://127.0.0.1:8765"


def payload(directory, source):
    raw = {role: (directory/name).read_bytes() for role, name in TRIPLE.items()}
    raw["input_binding"] = (directory/INPUT_BINDING_NAME).read_bytes()
    raw.update(zip(SOURCE_KEYS, source))
    return dict(review_kind=STAGE2_KIND,
                files={role:base64.b64encode(data).decode("ascii") for role,data in raw.items()})


class ContractReviewWebTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.state = DemoState(self.root/"web-state")
        self.client = TestClient(create_app(state=self.state), base_url=ORIGIN,
                                 client=("127.0.0.1",49999)).__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)
        self.client.headers.update({"Origin":ORIGIN,
                                    "X-P3-Session":self.client.get("/api/status").json()["session"]})

    def post(self, raw, status=200):
        r = self.client.post("/api/contract-review", json=raw)
        self.assertEqual(r.status_code, status, r.text[:500])
        value = r.json()
        if status != 200:
            self.assertNotIn("simulated_result_counts", value)
            self.assertNotIn("cases", value)
        return value

    def generate(self, name="schedule", handler=None):
        source = blobs(name)
        compiled = compile_bundle(*source)
        parent = Path(tempfile.mkdtemp(dir=self.root))
        if handler is None:
            result = execute(compiled, selected_approval_sha256=sha256(source[3]), output=parent)
            return Path(result["evidence_directory"]), source
        # Trusted test-only injected fixture behavior (not an upload-selectable
        # path). Use the same source declaration, approval and digest.
        run = _assemble_reviewed_run(mutant(compiled, handler),
                                     selected_approval_sha256=sha256(source[3]), evidence=JsonlEvidence(parent))
        run_all(run)
        directory = parent/run.run_id
        self.rebind(directory, compiled)
        return directory, source

    def rebind(self, directory, compiled):
        checked, report = verify_run_evidence_with_report(directory)
        self.assertIsNotNone(report)
        (directory/INPUT_BINDING_NAME).write_bytes(encode(_binding_document(compiled, checked, report))+b"\n")

    def test_real_source_binding_three_unrelated_examples_and_read_only(self):
        self.assertIn("contract-review-submit", self.client.get("/").text)
        for name,count in (("warehouse",4),("schedule",4),("library",5)):
            with self.subTest(sample=name):
                directory,src = self.generate(name)
                before = {f.name: f.read_bytes() for f in directory.iterdir()}
                request = payload(directory, src)
                value = self.post(request)
                self.assertEqual(value["review_kind"], STAGE2_KIND)
                self.assertEqual(value["run_id"], directory.name)
                self.assertEqual(value["input_binding"], "CONSISTENT")
                self.assertEqual(value["simulated_result_counts"], dict(PASS=count,FAIL=0,INCONCLUSIVE=0))
                self.assertEqual(value["scope"]["approved_count"], count)
                self.assertEqual(value["scope"]["unapproved_count"], 1 if name=="schedule" else 0)
                self.assertEqual(value["counts"]["request_count"], 0)
                self.assertEqual(value["actual_network_requests"],"NOT_MEASURED")
                self.assertIsNone(value["overall_verdict"])
                self.assertFalse(value["approval_verified"])
                self.assertFalse(value["source_authenticated"])
                self.assertFalse(value["approval_at_execution_verified"])
                self.assertEqual(value["human_signoff"],"pending")
                self.assertEqual(len(value["artifacts"]),8)
                for entry in value["artifacts"]:
                    role=entry["role"]
                    actual=base64.b64decode(request["files"][role])
                    self.assertEqual((entry["bytes"],entry["sha256"]),(len(actual),hashlib.sha256(actual).hexdigest()))
                for cell in value["cases"]:
                    if cell["scope_status"]=="NOT_APPROVED":
                        self.assertIsNone(cell["observation"])
                        self.assertEqual(cell["simulated_conclusion"],"NOT_APPROVED")
                    else:
                        self.assertEqual(cell["observation"]["execution"], "NOT_EXECUTED")
                        self.assertEqual(cell["observation"]["real_conclusion"], "INCONCLUSIVE")
                self.assertEqual(before,{f.name:f.read_bytes() for f in directory.iterdir()})
        self.assertFalse(self.state.directory.joinpath("evaluation-tasks.sqlite3").exists())
        self.assertEqual(self.client.get("/api/status").json()["history"],[])

    def test_actual_mutated_handler_pass_fail_and_inconclusive(self):
        for handler, expected in ((LeakyHandler,"CONFIRMED_DISCLOSURE"),
                                  (OverdenyHandler,"CONFIRMED_OVERDENIAL"),
                                  (WrongBodyHandler,"UNEXPECTED_RESPONSE")):
            with self.subTest(handler=handler.__name__):
                directory,src=self.generate("warehouse",handler)
                data=self.post(payload(directory,src))
                obs=[c["observation"] for c in data["cases"] if c["observation"]]
                self.assertIn(expected,[o["assertion"] for o in obs])
                totals=data["simulated_result_counts"]
                self.assertGreater(totals["FAIL"] if handler is not WrongBodyHandler else totals["INCONCLUSIVE"],0)
                self.assertIsNone(data["overall_verdict"])

    def test_missing_cross_run_tampered_and_wrong_type_fail_closed(self):
        first,src=self.generate("schedule")
        second,_=self.generate("schedule")
        orig=payload(first,src)
        missing=copy.deepcopy(orig);del missing["files"]["input_binding"]
        self.post(missing,422)
        bad=copy.deepcopy(orig);bad["files"]["manifest"]=base64.b64encode((second/"manifest.json").read_bytes()).decode()
        self.post(bad,422)
        bad=copy.deepcopy(orig);bad["files"]["input_binding"]=base64.b64encode((second/INPUT_BINDING_NAME).read_bytes()).decode()
        self.post(bad,422)
        bad=copy.deepcopy(orig);bad["files"]["oracle"]=base64.b64encode(src[1]+b" ").decode()
        self.post(bad,422)
        bad=copy.deepcopy(orig);bad["files"]["events"]=base64.b64encode((first/"events.jsonl").read_bytes()+b" ").decode()
        self.post(bad,422)
        bad=copy.deepcopy(orig);bad["review_kind"]="contract-real-http-stage3"
        self.post(bad,422)
        bad=copy.deepcopy(orig);bad["overall_verdict"]="PASS"
        self.post(bad,422)
        self.post({"review_kind":STAGE2_KIND,"files":{"run_path":"D:/user"}},422)
        bad=copy.deepcopy(orig);bad["files"]["openapi"]=base64.b64encode(b"x"*(LIMITS["openapi"]+1)).decode()
        self.post(bad,422)
        bad=copy.deepcopy(orig);bad["files"]["fixture"]="!not-base64"
        self.post(bad,422)
        legacy=ROOT/"evidence/course_ch03/eval_20261028_02/artifacts/run_ce4b0027ae024f05a72d81173c9f05e2"
        bad=copy.deepcopy(orig)
        for role,name in TRIPLE.items():
            bad["files"][role]=base64.b64encode((legacy/name).read_bytes()).decode()
        self.post(bad,422)

    def test_live_upload_type_gates_without_executing_network(self):
        self.assertIn(STAGE3_KIND,self.client.get("/").text)
        raw=dict(review_kind=STAGE3_KIND, files={role:"eA==" for role in LIVE_LIMITS})
        self.post(raw,422)
        incomplete=copy.deepcopy(raw);del incomplete["files"]["server_witness"]
        self.assertEqual(self.post(incomplete,422)["error"],"ELEVEN_LIVE_FILES_REQUIRED")
        fake=copy.deepcopy(raw);fake["review_kind"]=STAGE2_KIND
        self.assertEqual(self.post(fake,422)["error"],"EIGHT_FILES_REQUIRED")
        excessive=copy.deepcopy(raw)
        excessive["files"]["events"]=base64.b64encode(b"x"*(LIVE_LIMITS["events"]+1)).decode()
        self.post(excessive,422)
        self.assertFalse(self.state.directory.joinpath("evaluation-tasks.sqlite3").exists())

    def test_local_session_and_upload_json_gate(self):
        directory,src=self.generate()
        raw=payload(directory,src)
        bad=self.client.post("/api/contract-review",json=raw,headers={"X-P3-Session":"invalid"})
        self.assertEqual(bad.status_code,403)
        bad=self.client.post("/api/contract-review",content=b'{"review_kind":"x","files":{},"files":{}}',
                             headers={"Content-Type":"application/json"})
        self.assertEqual(bad.status_code,400)

    def test_stopped_scope_shows_unperformed_without_invented_fail(self):
        src=blobs("schedule")
        compiled=compile_bundle(*src)
        parent=Path(tempfile.mkdtemp(dir=self.root))
        run=_assemble_reviewed_run(compiled,selected_approval_sha256=sha256(src[3]),evidence=JsonlEvidence(parent))
        self.assertTrue(run.start())
        run.revoke()
        run.finalize()
        directory=parent/run.run_id
        self.rebind(directory,compiled)
        output=self.post(payload(directory,src))
        self.assertEqual(output["run_state"],"STOPPED")
        self.assertEqual(len(output["scope"]["unperformed_approved_cases"]),4)
        self.assertEqual({r["simulated_conclusion"] for r in output["cases"]},{"NOT_PERFORMED","NOT_APPROVED"})
        self.assertTrue(output["simulated_result_counts"] is None
                        or sum(output["simulated_result_counts"].values())==0)

    def test_unverifiable_conclusion_chain_never_shows_decisive_counts(self):
        directory,src=self.generate("warehouse")
        events_path=directory/"events.jsonl"
        events=[json.loads(line) for line in events_path.read_bytes().splitlines()]
        response=next(e for e in events if e["kind"]=="reviewed_response_evidence" and e["assertion"]=="AUTHORIZED_CONTENT")
        response.update(response_valid=False,assertions_complete=False,response_fields=None)
        updated=b"".join(encode(e)+b"\n" for e in events)
        events_path.write_bytes(updated)
        manifest_path=directory/"manifest.json"
        manifest=json.loads(manifest_path.read_bytes());manifest["events_sha256"]=sha256(updated);manifest["events_bytes"]=len(updated)
        manifest_path.write_bytes(encode(manifest)+b"\n")
        self.rebind(directory,compile_bundle(*src))
        result=self.post(payload(directory,src))
        self.assertEqual(result["outcome_verification"],"NOT_CHECKABLE")
        self.assertIsNone(result["simulated_result_counts"])
        self.assertNotIn("PASS",[c["simulated_conclusion"] for c in result["cases"]])

    def test_resealed_but_oracle_projection_contradiction_rejected(self):
        directory,src=self.generate("warehouse")
        events_path=directory/"events.jsonl"
        events=[json.loads(line) for line in events_path.read_bytes().splitlines()]
        response=next(e for e in events if e["kind"]=="reviewed_response_evidence" and e["response_fields"])
        key=next(iter(response["response_fields"]))
        response["response_fields"][key]="not-the-bound-oracle"
        updated=b"".join(encode(e)+b"\n" for e in events)
        events_path.write_bytes(updated)
        manifest_path=directory/"manifest.json"
        manifest=json.loads(manifest_path.read_bytes());manifest["events_sha256"]=sha256(updated);manifest["events_bytes"]=len(updated)
        manifest_path.write_bytes(encode(manifest)+b"\n")
        self.rebind(directory,compile_bundle(*src))
        self.assertEqual(self.post(payload(directory,src),422)["error"],"ORACLE_RESPONSE_PROJECTION_MISMATCH")


if __name__=="__main__":
    unittest.main()
