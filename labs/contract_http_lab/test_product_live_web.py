"""Actual self-owned loopback Web-evidence regressions, outside offline discovery."""
import base64
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/"web"), str(ROOT/"src")]
from local_app import create_app
from model_storage import DemoState
from contract_review import LIVE_FILES, STAGE2_KIND, STAGE3_KIND, review_contract
from labs.contract_http_lab import open_lab
from labs.contract_http_lab.lab import _Handler
from labs.contract_http_lab.services import application_response
from labs.contract_http_lab.test_product_live import call
from security_core.http.contract_driven import encode
from security_core.http.openapi_contract import sha256

ORIGIN = "http://127.0.0.1:8765"


def upload(directory):
    return dict(review_kind=STAGE3_KIND, files={
        role:base64.b64encode((directory/name).read_bytes()).decode("ascii")
        for role,name in LIVE_FILES.items()})


class ProductLiveWebTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.state = DemoState(self.root/"web-state")
        self.client = TestClient(create_app(state=self.state),base_url=ORIGIN,
                                 client=("127.0.0.1",49999)).__enter__()
        self.addCleanup(self.client.__exit__,None,None,None)
        self.client.headers.update({"Origin":ORIGIN,
                                    "X-P3-Session":self.client.get("/api/status").json()["session"]})

    def post(self, raw, status=200):
        r = self.client.post("/api/contract-review",json=raw)
        self.assertEqual(r.status_code,status,r.text[:500])
        value = r.json()
        if status != 200:
            self.assertNotIn("result_counts",value)
            self.assertNotIn("cases",value)
        return value

    def actual(self, scenario="library", **kwargs):
        with open_lab(scenario) as lab:
            outcome = call(lab,self.root/"lab",**kwargs)
        return Path(outcome["evidence_directory"]), outcome["report"]

    def test_actual_three_live_shapes_replayed_without_network_or_database(self):
        for name,count in (("library",6),("facilities",8),("museum",8)):
            with self.subTest(scenario=name):
                d,report=self.actual(name)
                original={f.name:f.read_bytes() for f in d.iterdir()}
                raw=upload(d)
                # No socket constructor is allowed in the adapter's direct
                # read-only operation. Web uses the same function.
                with patch("socket.socket",side_effect=AssertionError("review attempted a network operation")):
                    direct=review_contract(raw)
                data=self.post(raw)
                self.assertEqual(data,direct)
                self.assertEqual(data["mode"],"LOCAL_FIXTURE_REAL_HTTP")
                self.assertEqual(data["format"],"p3-product-local-live-evidence-v2")
                self.assertEqual(data["result_counts"],report["result_counts"])
                self.assertEqual(data["observations"]["authorized_attempts"],count)
                self.assertEqual(data["observations"]["requests_fully_sent"],count)
                self.assertEqual(data["observations"]["server_witness_rows"],count)
                self.assertEqual(data["processing"]["recorded_application_dispatches"],count)
                self.assertEqual(data["processing"]["witness_records"],count)
                self.assertEqual(data["processing"]["matched_witness_records"],count)
                self.assertEqual(data["processing"]["witnessed_processing_count"],count)
                self.assertEqual(data["processing"]["independent_actual_processing_count"],"NOT_MEASURED")
                self.assertEqual(data["observations"]["os_unauthorized_dispatches"],"NOT_MEASURED")
                self.assertTrue(all(x["observation"]["witness_state"]=="MATCHED" for x in data["cases"]))
                self.assertEqual(len(data["artifacts"]),11)
                self.assertFalse(data["approval_verified"])
                self.assertFalse(data["source_authenticated"])
                self.assertIsNone(data["overall_verdict"])
                self.assertEqual(data["human_signoff"],"pending")
                self.assertEqual(original,{f.name:f.read_bytes() for f in d.iterdir()})
        self.assertFalse(self.state.directory.joinpath("evaluation-tasks.sqlite3").exists())
        self.assertEqual(self.client.get("/api/status").json()["history"],[])

    def test_actual_disclosure_and_overdenial_not_mislabeled_simulation(self):
        def leak(route, who, roles):
            if route.target=="/library/volumes/volume-b" and who=="member":
                return 200,dict(route.data)
            return application_response(route,who,roles)
        def deny(route, who, roles):
            if route.target=="/library/volumes/volume-b" and who=="librarian":
                return 403,{"error":"FORBIDDEN"}
            return application_response(route,who,roles)
        for mutation,case,expected in ((leak,"lib-member-b","CONFIRMED_DISCLOSURE"),
                                       (deny,"lib-librarian-b","CONFIRMED_OVERDENIAL")):
            with patch("labs.contract_http_lab.lab.application_response",mutation):
                d,report=self.actual()
            data=self.post(upload(d))
            row=next(x for x in data["cases"] if x["check_id"]==case)
            self.assertEqual(row["assertion"],expected)
            self.assertEqual(row["conclusion"],"FAIL")
            self.assertEqual(row["execution"],"OBSERVED")
            self.assertEqual(row["observation"]["witness_state"],"MATCHED")
            self.assertEqual(data["result_counts"],report["result_counts"])

    def test_subset_budget_and_missing_witness_remain_inconclusive(self):
        d,_=self.actual(approved_ids=["lib-member-a","lib-guest-a"])
        data=self.post(upload(d))
        self.assertEqual(data["scope"]["unapproved_count"],4)
        self.assertEqual(data["result_counts"],dict(PASS=2,FAIL=0,INCONCLUSIVE=0))
        self.assertEqual(sum(x["conclusion"]=="NOT_APPROVED" for x in data["cases"]),4)
        d,_=self.actual(max_requests=1)
        data=self.post(upload(d))
        self.assertEqual(data["terminal_state"],"STOPPED")
        self.assertEqual(sum(x["execution"]=="NOT_ATTEMPTED" for x in data["cases"]),5)
        original_reply=_Handler._reply
        def omit(self,status,body):
            if getattr(self,"_product_action",None) and self.server.witness:self.server.witness.pop()
            return original_reply(self,status,body)
        with patch.object(_Handler,"_reply",omit):
            d,_=self.actual()
        data=self.post(upload(d))
        self.assertEqual(data["result_counts"]["PASS"],0)
        self.assertEqual(data["result_counts"]["FAIL"],0)
        self.assertFalse(data["handler_association_consistent"])
        self.assertEqual(data["observations"]["server_application_dispatches"],1)
        self.assertEqual(data["observations"]["server_witness_rows"],0)
        self.assertEqual(data["processing"]["recorded_application_dispatches"],1)
        self.assertEqual(data["processing"]["witness_records"],0)
        self.assertEqual(data["processing"]["matched_witness_records"],0)
        self.assertEqual(data["processing"]["witnessed_processing_count"],"UNKNOWN")
        self.assertGreater(data["observations"]["requests_fully_sent"],0)

    def test_missing_mixed_forged_reports_and_type_mismatch_fail_closed(self):
        a,_=self.actual()
        b,_=self.actual()
        original=upload(a)
        missing=copy.deepcopy(original);del missing["files"]["server_witness"]
        self.post(missing,422)
        changed=copy.deepcopy(original);changed["files"]["server_witness"]=upload(b)["files"]["server_witness"]
        self.post(changed,422)
        changed=copy.deepcopy(original);changed["review_kind"]=STAGE2_KIND
        self.post(changed,422)
        old=copy.deepcopy(original)
        old_manifest=json.loads(base64.b64decode(old["files"]["manifest"]))
        old_manifest["format"]="p3-product-local-live-evidence-v1"
        old["files"]["manifest"]=base64.b64encode(encode(old_manifest)).decode()
        self.assertEqual(self.post(old,422)["error"],"UNSUPPORTED_LIVE_EVIDENCE_FORMAT")
        changed=copy.deepcopy(original)
        report=json.loads(base64.b64decode(changed["files"]["report"]))
        report["result_counts"]["PASS"]=1000
        raw_report=encode(report)
        changed["files"]["report"]=base64.b64encode(raw_report).decode()
        manifest=json.loads(base64.b64decode(changed["files"]["manifest"]))
        manifest["files_sha256"]["report.json"]=sha256(raw_report)
        manifest["run_digest"]=sha256(encode(manifest["files_sha256"]))
        changed["files"]["manifest"]=base64.b64encode(encode(manifest)).decode()
        self.assertEqual(self.post(changed,422)["error"],"LIVE_REPORT_NOT_REPRODUCIBLE")
        self.assertEqual(self.post(original)["result_counts"]["PASS"],6)


if __name__=="__main__":
    unittest.main()
