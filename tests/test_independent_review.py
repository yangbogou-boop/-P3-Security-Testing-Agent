"""Only bounded local data-comparison fixtures. No runner, HTTP, or security trial."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from security_core import independent_review as ir


def encoded(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def fixture(kind=ir.CALIBRATION, *, second_artifact=False):
    subject = dict(subject_ref="example-document", subject_version="1.0", scope_sha256="a"*64)
    rubric = dict(
        schema_version=ir.RUBRIC_SCHEMA, review_id="review-example", subject=dict(subject),
        reviewer_ref="reader-a", source_kind=kind, frozen_at_utc="2026-01-01T00:00:00Z",
        rules=[
            dict(rule_id="R1", basis_ref="basis-1", artifact_id="record-a", fact_id="count", expected=12),
            dict(rule_id="R2", basis_ref="basis-2", artifact_id="record-a", fact_id="state", expected="READY"),
        ],
    )
    if second_artifact:
        rubric["rules"].append(dict(rule_id="R3", basis_ref="basis-3", artifact_id="record-b",
                                    fact_id="present", expected=True))
    records = {}
    for art, facts in [("record-a", dict(count=12, state="INCOMPLETE"))] + (
            [("record-b", dict(present=True))] if second_artifact else []):
        records[art] = dict(
            schema_version=ir.OBSERVATION_SCHEMA, review_id=rubric["review_id"],
            subject=dict(subject), rubric_sha256=sha(encoded(rubric)),
            artifact_id=art, producer_ref="author-b", source_kind=kind,
            observed_at_utc="2026-01-01T00:00:01Z", facts=facts,
        )
    index = dict(
        schema_version=ir.INDEX_SCHEMA, review_id=rubric["review_id"], subject=dict(subject),
        rubric_sha256=sha(encoded(rubric)), custodian_ref="holder-c", source_kind=kind,
        registered_at_utc="2026-01-01T00:00:02Z", artifacts=[],
    )
    return rubric, index, records


def package(rubric, index, records, *, bind_observations=True):
    """Build test bytes; resealing an invalid declaration is deliberately testable."""
    rblob = encoded(rubric)
    index["rubric_sha256"] = sha(rblob)
    blobs = {}
    index["artifacts"] = []
    for key, record in sorted(records.items()):
        if bind_observations:
            record["rubric_sha256"] = sha(rblob)
        blob = encoded(record)
        blobs[key] = blob
        index["artifacts"].append(dict(artifact_id=key, producer_ref="author-b",
                                       bytes=len(blob), sha256=sha(blob)))
    iblob = encoded(index)
    return rblob, iblob, blobs, dict(rubric_sha256=sha(rblob), index_sha256=sha(iblob))


def evaluate(package_data):
    rblob, iblob, blobs, pins = package_data
    return ir.review_materials(rblob, iblob, blobs, **pins)


class IndependentReviewTests(unittest.TestCase):
    def assert_formal_pending(self, result):
        self.assertEqual("NO_EXECUTION", result["execution"])
        self.assertEqual("NOT_VERIFIED", result["source_authentication"])
        self.assertEqual("NOT_VERIFIED", result["independent_reviewer_identity"])
        self.assertEqual("NOT_ASSESSED", result["scope_authorization"])
        self.assertEqual("INSUFFICIENT_EVIDENCE", result["formal_evaluation_status"])
        self.assertIsNone(result["overall_verdict"])
        self.assertEqual("pending", result["human_signoff"])
        self.assertTrue(all(x["formal_evaluation_status"] == "INSUFFICIENT_EVIDENCE"
                            for x in result["comparisons"]))

    def assert_rejected(self, result, reason=None):
        self.assertEqual("REJECTED", result["input_status"])
        if reason:
            self.assertEqual(reason, result["reason"])
        self.assertEqual([], result["comparisons"])
        self.assertEqual([], result["artifacts"])
        self.assertIsNone(result["comparison_id"])
        self.assert_formal_pending(result)

    def test_01_exact_byte_comparison_matches_and_differs(self):
        data = package(*fixture(second_artifact=True))
        result = evaluate(data)
        self.assertEqual("BYTE_BINDING_VERIFIED", result["input_status"])
        self.assertEqual("MATCHED_SUPPLIED_DIGESTS", result["supplied_digest_binding"])
        self.assertEqual("CLAIMED_ORDER_ONLY", result["freeze_chronology"])
        self.assertEqual({"MATCH": 2, "MISMATCH": 1, "NOT_COMPARABLE": 0},
                         result["comparison_counts"])
        self.assertEqual(["MATCH", "MISMATCH", "MATCH"],
                         [x["comparison"] for x in result["comparisons"]])
        self.assertEqual(2, len(result["artifacts"]))
        self.assertEqual(result, evaluate(data))
        self.assert_formal_pending(result)

    def test_02_declared_external_source_cannot_authenticate_itself(self):
        rubric, index, observations = fixture(ir.EXTERNAL)
        observations["record-a"]["facts"]["state"] = "READY"
        result = evaluate(package(rubric, index, observations))
        self.assertEqual("BYTE_BINDING_VERIFIED", result["input_status"])
        self.assertEqual(2, result["comparison_counts"]["MATCH"])
        self.assertEqual(ir.EXTERNAL, result["source_kind"])
        self.assertEqual("DECLARED_DISTINCT_NOT_AUTHENTICATED", result["declared_role_separation"])
        self.assert_formal_pending(result)

    def test_03_missing_digest_is_not_freeze_proof(self):
        r, i, b, pins = package(*fixture())
        for omit in pins:
            with self.subTest(omit=omit):
                result = ir.review_materials(r, i, b, **{k: v for k, v in pins.items() if k != omit})
                self.assertEqual("INSUFFICIENT_EVIDENCE", result["input_status"])
                self.assertEqual("MISSING_SUPPLIED_DIGEST", result["reason"])
                self.assertEqual([], result["comparisons"])
                self.assert_formal_pending(result)

    def test_04_rubric_pin_mismatch(self):
        r, i, b, pins = package(*fixture())
        self.assert_rejected(ir.review_materials(r+b" ", i, b, **pins), "SUPPLIED_DIGEST_MISMATCH")

    def test_05_index_pin_mismatch(self):
        r, i, b, pins = package(*fixture())
        self.assert_rejected(ir.review_materials(r, i+b" ", b, **pins), "SUPPLIED_DIGEST_MISMATCH")

    def test_06_bad_pin_syntax(self):
        r, i, b, pins = package(*fixture())
        pins["rubric_sha256"] = "A"*64
        self.assert_rejected(ir.review_materials(r, i, b, **pins), "INVALID_SUPPLIED_DIGEST")

    def test_07_artifact_tamper(self):
        r, i, b, pins = package(*fixture())
        b["record-a"] = b["record-a"].replace(b"INCOMPLETE", b"READY")
        self.assert_rejected(ir.review_materials(r, i, b, **pins),
                             "EVIDENCE_LENGTH_OR_DIGEST_MISMATCH")

    def test_08_absent_artifact_is_insufficient(self):
        r, i, _, pins = package(*fixture())
        result = ir.review_materials(r, i, {}, **pins)
        self.assertEqual("INSUFFICIENT_EVIDENCE", result["input_status"])
        self.assertEqual("MISSING_EVIDENCE_ARTIFACT", result["reason"])
        self.assertEqual([], result["comparisons"])
        self.assert_formal_pending(result)

    def test_09_unreferenced_artifact_rejected(self):
        r, i, b, pins = package(*fixture())
        b["unreferenced"] = b"{}"
        self.assert_rejected(ir.review_materials(r, i, b, **pins), "UNREFERENCED_EVIDENCE")

    def test_10_missing_fact_is_not_match(self):
        r, i, obs = fixture()
        del obs["record-a"]["facts"]["state"]
        result = evaluate(package(r, i, obs))
        self.assertEqual("INSUFFICIENT_EVIDENCE", result["input_status"])
        self.assertEqual("MATCHED_SUPPLIED_DIGESTS", result["supplied_digest_binding"])
        self.assertEqual({"MATCH": 1, "MISMATCH": 0, "NOT_COMPARABLE": 1}, result["comparison_counts"])
        self.assert_formal_pending(result)

    def test_11_boolean_not_equal_integer(self):
        r, i, obs = fixture()
        r["rules"][0]["expected"] = 1
        obs["record-a"]["facts"]["count"] = True
        result = evaluate(package(r, i, obs))
        self.assertEqual("MISMATCH", result["comparisons"][0]["comparison"])

    def test_12_subject_identity_binding_not_just_digest(self):
        r, i, obs = fixture()
        obs["record-a"]["subject"]["subject_version"] = "2.0"
        self.assert_rejected(evaluate(package(r, i, obs)), "OBSERVATION_BINDING_MISMATCH")

    def test_13_reviewer_cannot_be_declared_producer(self):
        r, i, obs = fixture()
        r["reviewer_ref"] = "AUTHOR-B"
        self.assert_rejected(evaluate(package(r, i, obs)), "DECLARED_REVIEWER_PRODUCER_CONFLICT")

    def test_14_resealed_observation_wrong_rubric(self):
        r, i, obs = fixture()
        obs["record-a"]["rubric_sha256"] = "b"*64
        self.assert_rejected(evaluate(package(r, i, obs, bind_observations=False)),
                             "OBSERVATION_BINDING_MISMATCH")

    def test_15_resealed_observation_wrong_producer(self):
        r, i, obs = fixture()
        obs["record-a"]["producer_ref"] = "different"
        self.assert_rejected(evaluate(package(r, i, obs)), "OBSERVATION_BINDING_MISMATCH")

    def test_16_resealed_observation_wrong_review_identity(self):
        r, i, obs = fixture()
        obs["record-a"]["review_id"] = "different"
        self.assert_rejected(evaluate(package(r, i, obs)), "OBSERVATION_BINDING_MISMATCH")

    def test_17_resealed_index_wrong_subject(self):
        r, i, obs = fixture()
        i["subject"]["scope_sha256"] = "c"*64
        self.assert_rejected(evaluate(package(r, i, obs)), "INDEX_RUBRIC_BINDING_MISMATCH")

    def test_18_observation_source_type_mismatch(self):
        r, i, obs = fixture()
        obs["record-a"]["source_kind"] = ir.EXTERNAL
        self.assert_rejected(evaluate(package(r, i, obs)), "SOURCE_KIND_MISMATCH")

    def test_19_claimed_observation_before_freeze_or_after_registration(self):
        for time in ("2025-12-31T23:59:59Z", "2026-01-01T00:00:03Z"):
            with self.subTest(time=time):
                r, i, obs = fixture()
                obs["record-a"]["observed_at_utc"] = time
                self.assert_rejected(evaluate(package(r, i, obs)), "CLAIMED_TIME_ORDER_MISMATCH")

    def test_20_invalid_time_values_fail_closed(self):
        r, i, obs = fixture()
        r["frozen_at_utc"] = "2026-02-30T00:00:00Z"
        self.assert_rejected(evaluate(package(r, i, obs)), "INVALID_TIME")

    def test_21_duplicate_rule_or_fact_rejected(self):
        for field, value in (("rule_id", "r1"), ("fact_id", "COUNT")):
            with self.subTest(field=field):
                r, i, obs = fixture()
                r["rules"][1][field] = value
                self.assert_rejected(evaluate(package(r, i, obs)), "DUPLICATE_RULE_OR_FACT_REFERENCE")

    def test_22_unknown_rule_keys_not_executable(self):
        r, i, obs = fixture()
        r["rules"][0]["script"] = "example"
        self.assert_rejected(evaluate(package(r, i, obs)), "INVALID_RULE")

    def test_23_extra_facts_and_unknown_envelope_fields_rejected(self):
        r, i, obs = fixture()
        obs["record-a"]["facts"]["extra"] = "UNRELATED"
        self.assert_rejected(evaluate(package(r, i, obs)), "UNREFERENCED_OBSERVATION_FACT")
        r, i, obs = fixture()
        obs["record-a"]["attestation"] = "SIGNED"
        self.assert_rejected(evaluate(package(r, i, obs)), "INVALID_OBSERVATION")

    def test_24_duplicate_json_keys_depth_and_unsupported_numbers(self):
        _, i, b, pins = package(*fixture())
        for raw, reason in (
            (b'{"x":1,"x":2}', "DUPLICATE_JSON_KEY"),
            (b"["*17+b"0"+b"]"*17, "JSON_DEPTH_LIMIT"),
            (b'{"x":NaN}', "JSON_NUMBER_NOT_SUPPORTED"),
            (b'{"x":1e400}', "JSON_NUMBER_NOT_SUPPORTED"),
            (b'{"x":1.0}', "JSON_NUMBER_NOT_SUPPORTED"),
            (b'{"x":1000000001}', "JSON_INTEGER_LIMIT"),
            (b'\xff', "INVALID_JSON"),
        ):
            with self.subTest(reason=reason):
                self.assert_rejected(ir.review_materials(raw, i, b,
                    rubric_sha256=sha(raw), index_sha256=pins["index_sha256"]), reason)

    def test_25_strict_scalar_and_count_bounds(self):
        for bad in (None, {}, [], "contains space", "x"*65):
            with self.subTest(bad=bad):
                r, i, obs = fixture()
                r["rules"][0]["expected"] = bad
                self.assert_rejected(evaluate(package(r, i, obs)), "INVALID_RULE")
        self.assertRaises(ir.ReviewInputError, ir._strict_json, b" "* (ir.MAX_BYTES+1))

    def test_26_invalid_structure_is_not_an_exception_escape(self):
        r, i, obs = fixture()
        r["rules"] = ["not-a-rule"]
        self.assert_rejected(evaluate(package(r, i, obs)), "INVALID_RULE")
        r, i, obs = fixture()
        r["source_kind"] = []
        self.assert_rejected(evaluate(package(r, i, obs)), "INVALID_SOURCE_KIND")

    def test_27_output_does_not_echo_values_or_actor_subject(self):
        r, i, obs = fixture()
        r["rules"][0]["expected"] = "EXPECTED_HIDDEN"
        obs["record-a"]["facts"]["count"] = "ACTUAL_HIDDEN"
        result = evaluate(package(r, i, obs))
        out = encoded(result)
        for hidden in ("EXPECTED_HIDDEN", "ACTUAL_HIDDEN", "reader-a", "holder-c",
                       "author-b", "example-document"):
            self.assertNotIn(hidden.encode(), out)

    def test_28_rejected_extra_path_not_read(self):
        r, i, b, pins = package(*fixture())
        mapping = {"r.json": r, "i.json": i}
        with patch.object(ir, "_read_local", side_effect=lambda path: mapping[path]) as reader:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = ir.main(["--rubric", "r.json", "--rubric-sha256", pins["rubric_sha256"],
                    "--index", "i.json", "--index-sha256", pins["index_sha256"],
                    "--evidence", "record-a=present.json", "--evidence", "extra=never-read.json"])
            self.assertEqual(2, code)
            self.assertEqual(["r.json", "i.json"], [call.args[0] for call in reader.call_args_list])
            self.assert_rejected(json.loads(out.getvalue()), "UNREFERENCED_EVIDENCE")

    def test_29_cli_local_files_no_write_and_no_raw_output(self):
        r, i, b, pins = package(*fixture())
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entries = {"r.json": r, "i.json": i, "observation.json": b["record-a"]}
            for name, data in entries.items():
                (root/name).write_bytes(data)
            arguments = ["--rubric", str(root/"r.json"), "--rubric-sha256", pins["rubric_sha256"],
                         "--index", str(root/"i.json"), "--index-sha256", pins["index_sha256"],
                         "--evidence", "record-a="+str(root/"observation.json")]
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(0, ir.main(arguments))
            actual = json.loads(out.getvalue())
            self.assertEqual(evaluate((r, i, b, pins)), actual)
            self.assertEqual(entries, {f.name: f.read_bytes() for f in root.iterdir()})
            self.assertNotIn(str(root), out.getvalue())

    def test_30_path_syntax_fail_closed(self):
        for path in ("https://example.invalid/a", "//example.invalid/share/file", r"\\host\share\file",
                     "dir/../file", "name:stream", "NUL", "another. ", ""):
            with self.subTest(path=path):
                with self.assertRaises(ir.ReviewInputError):
                    ir._local_path(path)

    def test_31_missing_pins_prevent_all_file_reads(self):
        with patch.object(ir, "_read_local", side_effect=AssertionError("no read")):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(3, ir.main(["--rubric", "not-read", "--index", "not-read"]))
            self.assertEqual("MISSING_SUPPLIED_DIGEST", json.loads(out.getvalue())["reason"])

    def test_32_invalid_artifact_declared_length_rejects_even_resealed_index(self):
        r, i, b, pins = package(*fixture())
        index = json.loads(i)
        index["artifacts"][0]["bytes"] += 1
        i = encoded(index)
        pins["index_sha256"] = sha(i)
        self.assert_rejected(ir.review_materials(r, i, b, **pins),
                             "EVIDENCE_LENGTH_OR_DIGEST_MISMATCH")

    def test_33_duplicate_artifact_arguments_reject(self):
        for entries in (["v=a", "v=b"], ["v=a", "V=b"], ["v=a", "no-separator"]):
            with self.subTest(entries=entries):
                with self.assertRaises(ir.ReviewInputError):
                    ir._artifact_arguments(entries)


if __name__ == "__main__":
    unittest.main()
