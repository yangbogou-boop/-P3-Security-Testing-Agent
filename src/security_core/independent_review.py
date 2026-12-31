"""Offline review of externally supplied, bounded structured evidence. No runner.

Byte equality and declared role separation are not authentication, independent
signoff or proof of what took place. This module implements only a material
comparison, not a security-test verdict.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys


RUBRIC_SCHEMA = "p3-external-review-rubric-v1"
INDEX_SCHEMA = "p3-external-review-index-v1"
OBSERVATION_SCHEMA = "p3-external-review-observation-v1"
RESULT_SCHEMA = "p3-external-review-comparison-v1"
EXTERNAL = "EXTERNAL_DECLARED"
CALIBRATION = "SYNTHETIC_CALIBRATION"
MAX_BYTES = 256 * 1024
MAX_DEPTH = 16
MAX_ITEMS = 128
MAX_ARTIFACTS = 32
MAX_NODES = 8192
MAX_INTEGER = 10**9

TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z")
HEX64 = re.compile(r"[a-f0-9]{64}\Z")
UTC_TIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\Z", re.ASCII)


class ReviewInputError(ValueError):
    """A sanitized, bounded public reason code; no input content."""

    def __init__(self, reason, *, insufficient=False):
        super().__init__(reason)
        self.reason = reason
        self.insufficient = insufficient


def _require(condition, reason, *, insufficient=False):
    if not condition:
        raise ReviewInputError(reason, insufficient=insufficient)


def _sha(blob):
    return hashlib.sha256(blob).hexdigest()


def _strict_json(blob):
    _require(type(blob) is bytes and 0 < len(blob) <= MAX_BYTES, "FILE_SIZE_OR_TYPE")
    try:
        source = blob.decode("utf-8")
        depth = 0
        in_string = escaped = False
        for ch in source:
            if in_string:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == '"':
                    in_string = False
            elif ch == '"':
                in_string = True
            elif ch in "[{":
                depth += 1
                _require(depth <= MAX_DEPTH, "JSON_DEPTH_LIMIT")
            elif ch in "]}":
                depth -= 1

        def pairs(items):
            _require(len(items) <= MAX_ITEMS, "JSON_OBJECT_LIMIT")
            result = {}
            for key, value in items:
                _require(key not in result, "DUPLICATE_JSON_KEY")
                result[key] = value
            return result

        def integer(value):
            _require(len(value) <= 11, "JSON_INTEGER_LIMIT")
            value = int(value)
            _require(abs(value) <= MAX_INTEGER, "JSON_INTEGER_LIMIT")
            return value

        def reject_number(_value):
            raise ReviewInputError("JSON_NUMBER_NOT_SUPPORTED")

        parsed = json.loads(
            source, object_pairs_hook=pairs, parse_int=integer,
            parse_float=reject_number, parse_constant=reject_number,
        )
        stack = [parsed]
        count = 0
        while stack:
            node = stack.pop()
            count += 1
            _require(count <= MAX_NODES, "JSON_NODE_LIMIT")
            if type(node) is list:
                _require(len(node) <= MAX_ITEMS, "JSON_ARRAY_LIMIT")
                stack.extend(node)
            elif type(node) is dict:
                stack.extend(node.values())
        return parsed
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        raise ReviewInputError("INVALID_JSON") from None


def _keys(value, fields, reason):
    _require(type(value) is dict and set(value) == set(fields), reason)


def _token(value):
    return type(value) is str and TOKEN.fullmatch(value) is not None


def _sha_value(value):
    return type(value) is str and HEX64.fullmatch(value) is not None


def _scalar(value):
    return (type(value) is bool or
            (type(value) is int and abs(value) <= MAX_INTEGER) or _token(value))


def _unique(values):
    return len({value.casefold() for value in values}) == len(values)


def _time(value):
    _require(type(value) is str and UTC_TIME.fullmatch(value), "INVALID_TIME")
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        raise ReviewInputError("INVALID_TIME") from None


def _subject(value):
    _keys(value, ("subject_ref", "subject_version", "scope_sha256"), "INVALID_SUBJECT")
    _require(_token(value["subject_ref"]) and _token(value["subject_version"])
             and _sha_value(value["scope_sha256"]), "INVALID_SUBJECT")


def _pin(value, supplied):
    _require(value is not None, "MISSING_SUPPLIED_DIGEST", insufficient=True)
    _require(_sha_value(value), "INVALID_SUPPLIED_DIGEST")
    _require(type(supplied) is bytes and 0 < len(supplied) <= MAX_BYTES, "FILE_SIZE_OR_TYPE")
    _require(_sha(supplied) == value, "SUPPLIED_DIGEST_MISMATCH")


def _prepare(rubric_blob, index_blob, rubric_sha256, index_sha256):
    # Check both caller-supplied pins before interpreting either JSON document.
    _pin(rubric_sha256, rubric_blob)
    _pin(index_sha256, index_blob)
    rubric = _strict_json(rubric_blob)
    index = _strict_json(index_blob)

    _keys(rubric, ("schema_version", "review_id", "subject", "reviewer_ref",
                   "source_kind", "frozen_at_utc", "rules"), "INVALID_RUBRIC")
    _require(rubric["schema_version"] == RUBRIC_SCHEMA, "INVALID_RUBRIC_SCHEMA")
    _require(_token(rubric["review_id"]) and _token(rubric["reviewer_ref"]),
             "INVALID_RUBRIC_IDENTIFIERS")
    _subject(rubric["subject"])
    _require(rubric["source_kind"] in (EXTERNAL, CALIBRATION), "INVALID_SOURCE_KIND")
    frozen = _time(rubric["frozen_at_utc"])
    rules = rubric["rules"]
    _require(type(rules) is list and 1 <= len(rules) <= MAX_ITEMS, "INVALID_RULE_COUNT")
    refs = {}
    rule_ids = []
    for rule in rules:
        _keys(rule, ("rule_id", "basis_ref", "artifact_id", "fact_id", "expected"),
              "INVALID_RULE")
        _require(all(_token(rule[key]) for key in ("rule_id", "basis_ref", "artifact_id", "fact_id"))
                 and _scalar(rule["expected"]), "INVALID_RULE")
        rule_ids.append(rule["rule_id"])
        refs.setdefault(rule["artifact_id"], []).append(rule["fact_id"])
    _require(_unique(rule_ids) and _unique(list(refs)) and
             all(_unique(facts) for facts in refs.values()), "DUPLICATE_RULE_OR_FACT_REFERENCE")
    _require(len(refs) <= MAX_ARTIFACTS, "ARTIFACT_LIMIT")

    _keys(index, ("schema_version", "review_id", "subject", "rubric_sha256",
                  "custodian_ref", "source_kind", "registered_at_utc", "artifacts"),
          "INVALID_EVIDENCE_INDEX")
    _require(index["schema_version"] == INDEX_SCHEMA, "INVALID_INDEX_SCHEMA")
    _subject(index["subject"])
    _require(index["review_id"] == rubric["review_id"] and index["subject"] == rubric["subject"]
             and index["rubric_sha256"] == rubric_sha256, "INDEX_RUBRIC_BINDING_MISMATCH")
    _require(index["source_kind"] == rubric["source_kind"], "SOURCE_KIND_MISMATCH")
    _require(_token(index["custodian_ref"]), "INVALID_CUSTODIAN_REFERENCE")
    registered = _time(index["registered_at_utc"])
    _require(registered >= frozen, "CLAIMED_TIME_ORDER_MISMATCH")
    artifacts = index["artifacts"]
    _require(type(artifacts) is list and 1 <= len(artifacts) <= MAX_ARTIFACTS,
             "INVALID_ARTIFACT_COUNT")
    declarations = {}
    for item in artifacts:
        _keys(item, ("artifact_id", "producer_ref", "bytes", "sha256"), "INVALID_ARTIFACT")
        _require(_token(item["artifact_id"]) and _token(item["producer_ref"])
                 and type(item["bytes"]) is int and 0 < item["bytes"] <= MAX_BYTES
                 and _sha_value(item["sha256"]), "INVALID_ARTIFACT")
        _require(item["producer_ref"].casefold() != rubric["reviewer_ref"].casefold(),
                 "DECLARED_REVIEWER_PRODUCER_CONFLICT")
        _require(item["artifact_id"] not in declarations, "DUPLICATE_ARTIFACT")
        declarations[item["artifact_id"]] = item
    _require(_unique(list(declarations)), "DUPLICATE_ARTIFACT")
    _require(set(declarations) == set(refs), "INDEX_RULE_REFERENCES_MISMATCH")
    return rubric, index, refs, declarations, frozen, registered


def _blank_result():
    return {
        "schema_version": RESULT_SCHEMA,
        "mode": "OFFLINE_MATERIAL_REVIEW_ONLY",
        "execution": "NO_EXECUTION",
        "input_status": "INSUFFICIENT_EVIDENCE",
        "reason": None,
        "supplied_digest_binding": "NOT_VERIFIED",
        "source_kind": None,
        "source_authentication": "NOT_VERIFIED",
        "independent_reviewer_identity": "NOT_VERIFIED",
        "declared_role_separation": "NOT_CHECKED",
        "freeze_chronology": "NOT_VERIFIED",
        "scope_authorization": "NOT_ASSESSED",
        "basis_content": "NOT_VERIFIED",
        "review_id": None,
        "comparison_id": None,
        "rubric_sha256": None,
        "evidence_index_sha256": None,
        "artifacts": [],
        "comparisons": [],
        "comparison_counts": {"MATCH": 0, "MISMATCH": 0, "NOT_COMPARABLE": 0},
        "formal_evaluation_status": "INSUFFICIENT_EVIDENCE",
        "overall_verdict": None,
        "human_signoff": "pending",
        "limitations": [
            "Equal bytes do not authenticate their source.",
            "Supplied hashes do not prove that the rubric was frozen before observation.",
            "Claimed subject, scope, roles, basis and record times are not independently certified.",
            "MATCH/MISMATCH compare supplied structured scalar claims only; they are not PASS/FAIL.",
            "No runner, command execution, target access, network or approval is provided.",
        ],
    }


def _failure(error):
    result = _blank_result()
    result["input_status"] = "INSUFFICIENT_EVIDENCE" if error.insufficient else "REJECTED"
    result["reason"] = error.reason
    # No partially compared results or echoed input on any rejected/incomplete package.
    return result


def _check_evidence_keys(supplied, declarations):
    _require(type(supplied) is dict and len(supplied) <= MAX_ARTIFACTS,
             "INVALID_EVIDENCE_MAPPING")
    _require(all(_token(key) for key in supplied), "INVALID_EVIDENCE_MAPPING")
    _require(set(supplied) <= set(declarations), "UNREFERENCED_EVIDENCE")
    _require(set(supplied) == set(declarations), "MISSING_EVIDENCE_ARTIFACT",
             insufficient=True)


def _compare(prepared, supplied, rubric_sha256, index_sha256):
    rubric, index, refs, declarations, frozen, registered = prepared
    _check_evidence_keys(supplied, declarations)
    records = {}
    actual_digests = {}
    for artifact_id in sorted(declarations):
        entry = declarations[artifact_id]
        blob = supplied[artifact_id]
        _require(type(blob) is bytes and 0 < len(blob) <= MAX_BYTES, "FILE_SIZE_OR_TYPE")
        actual_sha = _sha(blob)
        _require(len(blob) == entry["bytes"] and actual_sha == entry["sha256"],
                 "EVIDENCE_LENGTH_OR_DIGEST_MISMATCH")
        record = _strict_json(blob)
        _keys(record, ("schema_version", "review_id", "subject", "rubric_sha256",
                       "artifact_id", "producer_ref", "source_kind", "observed_at_utc",
                       "facts"), "INVALID_OBSERVATION")
        _require(record["schema_version"] == OBSERVATION_SCHEMA, "INVALID_OBSERVATION_SCHEMA")
        _subject(record["subject"])
        _require(record["review_id"] == rubric["review_id"] and
                 record["subject"] == rubric["subject"] and
                 record["rubric_sha256"] == rubric_sha256 and
                 record["artifact_id"] == artifact_id and
                 record["producer_ref"] == entry["producer_ref"],
                 "OBSERVATION_BINDING_MISMATCH")
        _require(record["source_kind"] == rubric["source_kind"], "SOURCE_KIND_MISMATCH")
        _require(frozen <= _time(record["observed_at_utc"]) <= registered,
                 "CLAIMED_TIME_ORDER_MISMATCH")
        facts = record["facts"]
        _require(type(facts) is dict and len(facts) <= MAX_ITEMS
                 and all(_token(key) and _scalar(value) for key, value in facts.items()),
                 "INVALID_OBSERVATION_FACTS")
        _require(set(facts) <= set(refs[artifact_id]), "UNREFERENCED_OBSERVATION_FACT")
        records[artifact_id] = facts
        actual_digests[artifact_id] = actual_sha

    result = _blank_result()
    result.update(
        input_status="BYTE_BINDING_VERIFIED",
        supplied_digest_binding="MATCHED_SUPPLIED_DIGESTS",
        source_kind=rubric["source_kind"],
        declared_role_separation="DECLARED_DISTINCT_NOT_AUTHENTICATED",
        freeze_chronology="CLAIMED_ORDER_ONLY",
        review_id=rubric["review_id"],
        rubric_sha256=rubric_sha256,
        evidence_index_sha256=index_sha256,
    )
    result["artifacts"] = [
        {"artifact_id": artifact_id, "bytes": declarations[artifact_id]["bytes"],
         "sha256": actual_digests[artifact_id]}
        for artifact_id in sorted(declarations)
    ]
    binding = json.dumps(
        [RESULT_SCHEMA, rubric_sha256, index_sha256, sorted(actual_digests.items())],
        ensure_ascii=True, separators=(",", ":"), allow_nan=False,
    ).encode("ascii")
    result["comparison_id"] = "compare_" + _sha(binding)
    for rule in rubric["rules"]:
        facts = records[rule["artifact_id"]]
        key = rule["fact_id"]
        if key not in facts:
            conclusion, reason = "NOT_COMPARABLE", "FACT_MISSING"
            result["input_status"] = "INSUFFICIENT_EVIDENCE"
            result["reason"] = "MISSING_FACTS"
        else:
            actual, expected = facts[key], rule["expected"]
            equal = type(actual) is type(expected) and actual == expected
            conclusion, reason = ("MATCH", "EXACT_EQUAL") if equal else ("MISMATCH", "DIFFERENT")
        result["comparisons"].append({
            "rule_id": rule["rule_id"],
            "basis_ref": rule["basis_ref"],
            "artifact_id": rule["artifact_id"],
            "fact_id": key,
            "artifact_sha256": actual_digests[rule["artifact_id"]],
            "comparison": conclusion,
            "reason": reason,
            "formal_evaluation_status": "INSUFFICIENT_EVIDENCE",
        })
        result["comparison_counts"][conclusion] += 1
    return result


def review_materials(rubric_blob, index_blob, evidence, *, rubric_sha256=None, index_sha256=None):
    """Compare a locked set of local bytes. No filesystem or network I/O."""
    try:
        prepared = _prepare(rubric_blob, index_blob, rubric_sha256, index_sha256)
        return _compare(prepared, evidence, rubric_sha256, index_sha256)
    except ReviewInputError as exc:
        return _failure(exc)


def _local_path(raw):
    _require(type(raw) is str and raw and "\x00" not in raw and "://" not in raw
             and not raw.replace("\\", "/").startswith("//"), "LOCAL_FILE_REQUIRED")
    if os.name != "nt":
        _require("\\" not in raw and ":" not in raw, "UNSAFE_PATH")
    path = Path(raw)
    _require(".." not in path.parts and not (path.drive and not path.root)
             and not (path.root and not path.drive and os.name == "nt"), "UNSAFE_PATH")
    _require(all(":" not in part and not part.endswith((".", " ")) and
                 not re.fullmatch(r"(?i)(CON|NUL|PRN|AUX|COM[0-9]|LPT[0-9])(?:\..*)?", part)
                 for part in path.parts[1 if path.anchor else 0:]), "UNSAFE_PATH")
    path = path.absolute()
    if os.name == "nt":
        # Reject mapped remote/unknown volumes before any stat or read.
        import ctypes
        try:
            _require(ctypes.windll.kernel32.GetDriveTypeW(str(path.anchor)) in (2, 3),
                     "LOCAL_VOLUME_REQUIRED")
        except (AttributeError, OSError):
            raise ReviewInputError("LOCAL_VOLUME_REQUIRED") from None
    return path


def _checked_stat(path):
    for part in [*reversed(path.parents), path]:
        info = part.lstat()
        _require(not stat.S_ISLNK(info.st_mode) and
                 not (getattr(info, "st_file_attributes", 0) & 1024),
                 "LINK_OR_REPARSE_PATH_FORBIDDEN")
    _require(stat.S_ISREG(info.st_mode), "LOCAL_FILE_REQUIRED")
    return info


def _stat_key(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _read_local(raw):
    path = _local_path(raw)
    try:
        before = _checked_stat(path)
        _require(0 < before.st_size <= MAX_BYTES, "FILE_SIZE_OR_TYPE")
        with path.open("rb") as f:
            start = os.fstat(f.fileno())
            _require(stat.S_ISREG(start.st_mode) and _stat_key(start) == _stat_key(before),
                     "FILE_CHANGED_DURING_READ")
            blob = f.read(MAX_BYTES + 1)
            end = os.fstat(f.fileno())
            _require(0 < len(blob) <= MAX_BYTES, "FILE_SIZE_OR_TYPE")
            _require(_stat_key(start) == _stat_key(end) and len(blob) == end.st_size,
                     "FILE_CHANGED_DURING_READ")
        _require(_stat_key(_checked_stat(path)) == _stat_key(end), "FILE_CHANGED_DURING_READ")
        return blob
    except OSError:
        raise ReviewInputError("LOCAL_FILE_UNAVAILABLE", insufficient=True) from None


def _artifact_arguments(entries):
    _require(len(entries) <= MAX_ARTIFACTS, "ARTIFACT_LIMIT")
    result = {}
    for entry in entries:
        artifact_id, separator, path = entry.partition("=")
        _require(separator and path and _token(artifact_id)
                 and artifact_id not in result, "INVALID_EVIDENCE_MAPPING")
        result[artifact_id] = path
    _require(_unique(list(result)), "DUPLICATE_ARTIFACT")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description="Offline external review material comparison; no runner.")
    parser.add_argument("--rubric", required=True, help="Explicit local rubric JSON")
    parser.add_argument("--rubric-sha256", help="Separately supplied expected rubric SHA-256")
    parser.add_argument("--index", required=True, help="Explicit local evidence index JSON")
    parser.add_argument("--index-sha256", help="Separately supplied expected evidence index SHA-256")
    parser.add_argument("--evidence", action="append", default=[], metavar="ID=LOCAL_JSON",
                        help="Explicit original structured observation file; repeat for each artifact")
    args = parser.parse_args(argv)
    try:
        _require(args.rubric_sha256 is not None and args.index_sha256 is not None,
                 "MISSING_SUPPLIED_DIGEST", insufficient=True)
        paths = _artifact_arguments(args.evidence)
        rubric_blob = _read_local(args.rubric)
        index_blob = _read_local(args.index)
        prepared = _prepare(rubric_blob, index_blob, args.rubric_sha256, args.index_sha256)
        _check_evidence_keys(paths, prepared[3])
        # No path dereferenced from a document, and no extra files read.
        evidence = {key: _read_local(path) for key, path in paths.items()}
        result = _compare(prepared, evidence, args.rubric_sha256, args.index_sha256)
    except ReviewInputError as exc:
        result = _failure(exc)
    print(json.dumps(result, indent=2, ensure_ascii=True, allow_nan=False))
    return {"BYTE_BINDING_VERIFIED": 0, "REJECTED": 2, "INSUFFICIENT_EVIDENCE": 3}[result["input_status"]]


if __name__ == "__main__":
    sys.exit(main())
