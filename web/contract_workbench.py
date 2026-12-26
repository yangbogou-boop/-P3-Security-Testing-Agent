"""Explicit, catalogue-bound Web workflow for the Stage-2 memory-only runner.

No path, URL, command, model, target, credential, or transport is supplied by a
browser. Only the three frozen teaching inputs are admitted, including ZIP input
when its four exact bytes identify one of those same samples. An archive can
only be replayed through the existing Stage-2 evidence verifier, never executed.
"""
import base64
import binascii
from collections import OrderedDict
from contextlib import contextmanager
from contextvars import ContextVar
from io import BytesIO
from pathlib import Path
import re
import secrets
import stat
import sys
import tempfile
import time
from typing import NamedTuple
from zipfile import BadZipFile, ZipFile, ZIP_DEFLATED, ZIP_STORED
from zlib import error as ZipDecodeError

from contract_review import (ContractReviewError, LIMITS, SOURCE_KEYS, STAGE2_KIND,
                             TRIPLE, review_contract, require)
from security_core.http.contract import strict_json
from security_core.http.contract_driven import INPUT_BINDING_NAME, compile_bundle, execute, plan
from security_core.http.openapi_contract import decode_document, local_bytes, sha256
from security_core.models import InvalidInput


# A deliberately restricted admission policy, not an oracle or expected score.
# Exact repository input bytes prevent unknown packages or credentials disguised
# as arbitrary synthetic fields from being accepted by this Web execution lane.
CATALOG = {
    "warehouse": ("仓储资源", "路径参数与查询参数", (
        "e4540f8ff4204e9f18b39e4b279d8acf6383e4efd2db3c0804ad88bcda3a59e5",
        "f2b75fce751b3363bbd73f87da8715be31ca4de61bff73d1faad11a837bedfdd",
        "51514671f3004872b89f55ef634e0f53d499296dbd3d8be2a28bcad2515b18ee",
        "a2412aa5b5032fcd970d6941178195ec6d3f218e199c1b4a3bf7d9c9207aa129")),
    "schedule": ("排班与健康状态", "查询参数、无参接口与部分批准范围", (
        "bbf41da29798e4fd48bcca8effee7d40487c4526fb0d0846b8352e7f54dd491f",
        "8e54b1323c4c4170d8c64772c561f3edeed1ae1f10b8baadc5eb57feccefe038",
        "0e4ae1023a707b5c6b94b79ea08b889f1a2f5a0d02edc693bd3ab73310ee172d",
        "806c7065578bc4e59df09cc0555722521b5822e8845a9d9acbedf03436c2c5a0")),
    "library": ("图书资料", "两类路径与不同响应字段", (
        "e416f141c694b501d7b4d7a44fc156db7dbc99397d72373e4dd0992184df0a91",
        "6de40232475d3de97c193e25d1306551880e012dfccecd0c93c287c6d7e0e9a1",
        "abb3aeb2fd6636f4217bfc4d2119635383a8cc2dc6be56925c3123644b504bfb",
        "5ee32f98568e3c63b50009e8bfecfd7ab750b05ab5f3f292de63fa991bc3ec87")),
}
ROOT = Path(__file__).resolve().parents[1]
SOURCES = {role: role + ".json" for role in SOURCE_KEYS}
RUN_FILES = {**TRIPLE, "input_binding": INPUT_BINDING_NAME, **SOURCES}
SOURCE_LIMITS = {role: LIMITS[role] for role in SOURCE_KEYS}
MAX_ARCHIVE = 4 * 1024 * 1024
MAX_ARCHIVE_REQUEST = 4*((MAX_ARCHIVE+2)//3) + 4096
MAX_PREVIEWS = 8
MAX_RUNS = 8
PREVIEW_SECONDS = 300

# Context-local audit guard: synchronous core work is done entirely within the
# guarded call, with no awaits or workers. Existing localhost viewer HTTP and
# other unrelated app requests are outside it. This is application-level
# defense in depth, NOT an external OS syscall monitor or arbitrary-code jail.
_guard = ContextVar("contract_workbench_memory_only", default=None)
_FORBIDDEN = ("subprocess.", "os.system", "os.exec", "os.spawn", "os.posix_spawn",
              "os.fork", "os.startfile", "ctypes.", "urllib.Request", "winreg.")


def _audit(event, _args):
    active = _guard.get()
    if active is not None and (event.startswith("socket.") or any(event.startswith(p) for p in _FORBIDDEN)):
        active.append(event)
        raise ContractReviewError("WORKBENCH_MEMORY_ONLY_GUARD")


sys.addaudithook(_audit)


@contextmanager
def memory_only():
    if _guard.get() is not None:
        yield
        return
    blocked = []
    token = _guard.set(blocked)
    try:
        yield
    finally:
        _guard.reset(token)
        # Also fail closed if an internal handler caught a forbidden operation.
        if blocked:
            raise ContractReviewError("WORKBENCH_MEMORY_ONLY_GUARD")


@contextmanager
def safe_operation():
    try:
        with memory_only():
            yield
    except ContractReviewError:
        raise
    except InvalidInput as exc:
        code = str(exc)
        raise ContractReviewError(code if re.fullmatch(r"[A-Z0-9_]{1,100}", code)
                                  else "WORKBENCH_INPUT_INVALID") from None
    except (OSError, ValueError, TypeError, AttributeError, KeyError, IndexError,
            RecursionError, OverflowError, BadZipFile, RuntimeError):
        raise ContractReviewError("WORKBENCH_MATERIAL_UNVERIFIABLE") from None


class Preview(NamedTuple):
    sample: str
    source: str
    blobs: tuple
    expires: float
    approval_sha256: str
    contract_digest: str


class SavedRun(NamedTuple):
    sample: str
    source: str
    blobs: tuple


def _require_object(raw, keys):
    require(type(raw) is dict and set(raw) == set(keys), "INVALID_WORKBENCH_REQUEST")


def _sample(sample):
    require(type(sample) is str and sample in CATALOG, "UNKNOWN_SYNTHETIC_SAMPLE")
    name, description, _ = CATALOG[sample]
    return dict(id=sample, title=name, description=description,
                source="examples/contract_driven/" + sample)


def _identify_source(blobs):
    hashes = tuple(sha256(blobs[role]) for role in SOURCE_KEYS)
    found = [sample for sample, (_, _, digest) in CATALOG.items() if hashes == digest]
    require(len(found) == 1, "UNKNOWN_SYNTHETIC_SOURCE_BYTES")
    return found[0]


def _load_sample(sample):
    _sample(sample)
    blobs = {role: local_bytes(ROOT / "examples" / "contract_driven" / sample / name)
             for role, name in SOURCES.items()}
    require(_identify_source(blobs) == sample, "SYNTHETIC_CATALOG_CHANGED")
    return blobs


def _archive_bytes(raw):
    require(type(raw) is str and 0 < len(raw) <= 4*((MAX_ARCHIVE+2)//3),
            "WORKBENCH_ARCHIVE_SIZE")
    try:
        data = base64.b64decode(raw, validate=True)
    except (ValueError, TypeError, binascii.Error):
        raise ContractReviewError("WORKBENCH_ARCHIVE_ENCODING") from None
    require(0 < len(data) <= MAX_ARCHIVE, "WORKBENCH_ARCHIVE_SIZE")
    return data


def _unzip(data, names, limits):
    """Exact flat filenames only, never extract ZIP or accept caller paths."""
    try:
        with ZipFile(BytesIO(data)) as archive:
            members = archive.infolist()
            lookup = {name: role for role, name in names.items()}
            require(len(members) == len(names) and len({m.filename for m in members}) == len(names)
                    and {m.filename for m in members} == set(lookup), "WORKBENCH_ARCHIVE_ROLES")
            result = {}
            for member in members:
                role, limit = lookup[member.filename], limits[lookup[member.filename]]
                file_type = stat.S_IFMT(member.external_attr >> 16)
                require(member.orig_filename == member.filename and not member.is_dir()
                        and file_type in (0, stat.S_IFREG) and not (member.flag_bits & 1)
                        and member.compress_type in (ZIP_STORED, ZIP_DEFLATED)
                        and 0 < member.file_size <= limit,
                        "WORKBENCH_ARCHIVE_MEMBER_INVALID")
                with archive.open(member, "r") as f:
                    content = f.read(limit + 1)
                    require(0 < len(content) == member.file_size <= limit and not f.read(1),
                            "WORKBENCH_ARCHIVE_MEMBER_SIZE")
                result[role] = content
            return result
    except (BadZipFile, OSError, RuntimeError, NotImplementedError, EOFError, ZipDecodeError):
        raise ContractReviewError("WORKBENCH_ARCHIVE_UNREADABLE") from None


def _zip(blobs, names):
    buffer = BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_STORED) as archive:
        for role, name in names.items():
            archive.writestr(name, blobs[role])
    data = buffer.getvalue()
    require(len(data) <= MAX_ARCHIVE, "WORKBENCH_ARCHIVE_SIZE")
    return data


def _review(blobs):
    require(set(blobs) == set(RUN_FILES)
            and all(type(blob) is bytes and 0 < len(blob) <= LIMITS[role]
                    for role, blob in blobs.items()), "WORKBENCH_EIGHT_FILES_REQUIRED")
    # Exactly the same verifier used by the standalone eight-file review page.
    result = review_contract(dict(review_kind=STAGE2_KIND,
                                 files={role: base64.b64encode(blob).decode("ascii")
                                        for role, blob in blobs.items()}))
    require(result["review_kind"] == STAGE2_KIND
            and result["execution_kind"] == "OFFLINE_SIMULATION"
            and result["provenance"] == "NO_NETWORK_SIMULATION"
            and result["input_binding"] == "CONSISTENT"
            and result["integrity"] == "VERIFIED" and result["consistency"] == "CONSISTENT"
            and result["actual_network_requests"] == "NOT_MEASURED"
            and result["counts"]["request_count"] == 0
            and result["overall_verdict"] is None and result["human_signoff"] == "pending"
            and result["approval_verified"] is False and result["source_authenticated"] is False
            and result["approval_at_execution_verified"] is False
            and re.fullmatch(r"run_[a-f0-9]{32}", result["run_id"]),
            "WORKBENCH_VERIFIED_SCOPE_REQUIRED")
    return result


def _timeline(blobs, verified):
    # Only safe fields from the very bytes the verifier just checked. No
    # supplied business verdict or raw response text is copied into this list.
    records = [strict_json(line) for line in blobs["events"].decode("utf-8").splitlines()]
    require(len(records) == verified["event_count"], "WORKBENCH_EVENT_COUNT")
    return [dict(sequence=e["sequence"], kind=e["kind"], evidence_id=e["evidence_id"],
                 action_id=e.get("action_id")) for e in records]


class ContractWorkbench:
    """Bounded in-process session memory; never touch task registry/user DB."""
    def __init__(self):
        self._previews = OrderedDict()
        self._runs = OrderedDict()

    def catalogue(self):
        return dict(samples=[_sample(s) for s in CATALOG],
                    run_limit=MAX_RUNS, preview_seconds=PREVIEW_SECONDS,
                    runs=[dict(run_id=k, sample=_sample(v.sample), source=v.source)
                          for k, v in reversed(self._runs.items())],
                    execution="OFFLINE_SIMULATION", actual_network_requests="NOT_MEASURED")

    def sample_archive(self, sample):
        with safe_operation():
            return _zip(_load_sample(sample), SOURCES)

    def preview(self, raw):
        with safe_operation():
            require(type(raw) is dict and set(raw) in ({"sample_id"}, {"sample_zip"}),
                    "INVALID_WORKBENCH_REQUEST")
            if "sample_id" in raw:
                sample, source = raw["sample_id"], "REPOSITORY_SAMPLE"
                blobs = _load_sample(sample)
            else:
                blobs = _unzip(_archive_bytes(raw["sample_zip"]), SOURCES, SOURCE_LIMITS)
                sample, source = _identify_source(blobs), "EXACT_CATALOGUE_ZIP"
                require(blobs == _load_sample(sample), "SYNTHETIC_CATALOG_CHANGED")
            compiled = compile_bundle(*(blobs[role] for role in SOURCE_KEYS))
            review = plan(compiled)
            approval = decode_document(blobs["approval"])
            oracle = decode_document(blobs["oracle"])
            ids = review["approved_case_ids"]
            require(review["state"] == "REVIEW_REQUIRED" and review["network_requests_permitted"] is False
                    and review["input_sha256"]["approval"] == sha256(blobs["approval"]),
                    "WORKBENCH_PLAN_INVALID")
            scope = dict(approval_reference=approval["reference"], version=approval["version"],
                         declared_valid_from=approval["valid_from"], declared_valid_until=approval["valid_until"],
                         reviewer=approval["reviewer"], budget=approval["budget"],
                         all_candidate_count=len(oracle["cases"]), approved_case_ids=ids,
                         not_approved_case_ids=[c["check_id"] for c in oracle["cases"]
                                                if c["check_id"] not in ids])
            all_case_ids = {c["check_id"]: c for c in oracle["cases"]}
            rows = [dict(row, expected_status=all_case_ids[row["check_id"]]["expected_status"])
                    for row in review["reviewed_cases"]]
            unselected = [dict(check_id=c["check_id"], operation_id=c["operation_id"],
                               identity_ref=c["identity_ref"], expected=c["expected"], expected_status=c["expected_status"])
                          for c in oracle["cases"] if c["check_id"] not in ids]
            ticket = secrets.token_hex(16)
            snapshot = Preview(sample, source, tuple(blobs.items()), time.monotonic()+PREVIEW_SECONDS,
                               review["input_sha256"]["approval"], review["contract_digest"])
            response = dict(preview_id=ticket, preview_seconds=PREVIEW_SECONDS, sample=_sample(sample),
                            source=source, state="REVIEW_REQUIRED", provenance=review["provenance"],
                            input_sha256=review["input_sha256"], contract_digest=review["contract_digest"],
                            synthetic_target=review["target"], scope=scope, reviewed_cases=rows,
                            not_approved_cases=unselected,
                            artifacts=[dict(role=k, bytes=len(v), sha256=sha256(v)) for k, v in blobs.items()],
                            actual_network_requests="NOT_MEASURED", network_requests_permitted=False,
                            approval_verified=False, source_authenticated=False,
                            approval_at_execution_verified=False, overall_verdict=None, human_signoff="pending")
        while len(self._previews) >= MAX_PREVIEWS:
            self._previews.popitem(last=False)
        self._previews[ticket] = snapshot
        return response

    def execute(self, raw):
        _require_object(raw, ("preview_id", "approved_sha256", "confirmed"))
        ticket, selected = raw["preview_id"], raw["approved_sha256"]
        require(type(ticket) is str and re.fullmatch(r"[a-f0-9]{32}", ticket)
                and type(selected) is str and re.fullmatch(r"[a-f0-9]{64}", selected)
                and raw["confirmed"] is True, "WORKBENCH_EXPLICIT_CONFIRMATION_REQUIRED")
        snapshot = self._previews.get(ticket)
        require(snapshot is not None and time.monotonic() < snapshot.expires, "WORKBENCH_PREVIEW_EXPIRED")
        require(secrets.compare_digest(selected, snapshot.approval_sha256), "WORKBENCH_APPROVAL_DIGEST_MISMATCH")
        # Consume the grant before attempting execution. The same preview cannot
        # perform multiple runs; another run requires a fresh user review.
        del self._previews[ticket]
        with safe_operation():
            blobs = dict(snapshot.blobs)
            require(blobs == _load_sample(snapshot.sample), "SYNTHETIC_CATALOG_CHANGED")
            compiled = compile_bundle(*(blobs[role] for role in SOURCE_KEYS))
            fresh = plan(compiled)
            require(fresh["contract_digest"] == snapshot.contract_digest
                    and fresh["input_sha256"]["approval"] == selected, "WORKBENCH_PREVIEW_CHANGED")
            with tempfile.TemporaryDirectory(prefix="sta-contract-workbench-") as temp:
                root = Path(temp)
                output = execute(compiled, selected_approval_sha256=selected, output=root)
                run_id = output["run_id"]
                require(type(run_id) is str and re.fullmatch(r"run_[a-f0-9]{32}", run_id)
                        and output["provenance"] == "NO_NETWORK_SIMULATION"
                        and output["input_binding"] == "CONSISTENT", "WORKBENCH_RUN_UNSEALED")
                directory = root / run_id
                require(directory.is_dir() and not directory.is_symlink()
                        and {f.name for f in directory.iterdir()} == {*TRIPLE.values(), INPUT_BINDING_NAME},
                        "WORKBENCH_RUN_ARTIFACTS")
                for role, name in {**TRIPLE, "input_binding": INPUT_BINDING_NAME}.items():
                    p = directory / name
                    info = p.lstat()
                    require(stat.S_ISREG(info.st_mode) and not p.is_symlink()
                            and 0 < info.st_size <= LIMITS[role], "WORKBENCH_RUN_ARTIFACTS")
                    with p.open("rb") as f:
                        blob = f.read(LIMITS[role] + 1)
                    require(0 < len(blob) <= LIMITS[role], "WORKBENCH_RUN_ARTIFACTS")
                    blobs[role] = blob
                checked = _review(blobs)
                require(checked["run_id"] == run_id and checked["verification_id"] == output["verification_id"],
                        "WORKBENCH_RUN_BINDING")
            saved = SavedRun(snapshot.sample, "GENERATED_IN_THIS_SESSION", tuple(blobs.items()))
            response = self._projection(saved, checked)
        self._save(run_id, saved)
        return response

    def import_archive(self, raw):
        _require_object(raw, ("run_zip",))
        with safe_operation():
            blobs = _unzip(_archive_bytes(raw["run_zip"]), RUN_FILES, LIMITS)
            sample = _identify_source(blobs)
            checked = _review(blobs)
            run_id = checked["run_id"]
            saved = SavedRun(sample, "IMPORTED_ARCHIVE_READ_ONLY", tuple(blobs.items()))
            existing = self._runs.get(run_id)
            if existing is not None:
                require(dict(existing.blobs) == blobs, "WORKBENCH_RUN_ID_CONFLICT")
                saved = existing
            response = self._projection(saved, checked)
            response["import_action"] = "READ_ONLY_VERIFIED_ARCHIVE"
        self._save(run_id, saved)
        return response

    def _save(self, run_id, saved):
        if run_id in self._runs:
            require(dict(self._runs[run_id].blobs) == dict(saved.blobs), "WORKBENCH_RUN_ID_CONFLICT")
            return
        while len(self._runs) >= MAX_RUNS:
            self._runs.popitem(last=False)
        self._runs[run_id] = saved

    def _get(self, run_id):
        require(type(run_id) is str and re.fullmatch(r"run_[a-f0-9]{32}", run_id)
                and run_id in self._runs, "WORKBENCH_RUN_NOT_FOUND")
        return self._runs[run_id]

    def _projection(self, saved, checked):
        return dict(run_id=checked["run_id"], sample=_sample(saved.sample), source=saved.source,
                    review=checked, timeline=_timeline(dict(saved.blobs), checked))

    def replay(self, run_id):
        with safe_operation():
            saved = self._get(run_id)
            return self._projection(saved, _review(dict(saved.blobs)))

    def archive(self, run_id):
        with safe_operation():
            saved = self._get(run_id)
            blobs = dict(saved.blobs)
            _review(blobs)
            return _zip(blobs, RUN_FILES)

    def compare(self, raw):
        _require_object(raw, ("left_run_id", "right_run_id"))
        require(raw["left_run_id"] != raw["right_run_id"], "WORKBENCH_DIFFERENT_RUNS_REQUIRED")
        with safe_operation():
            left = self.replay(raw["left_run_id"])
            right = self.replay(raw["right_run_id"])
            def summary(value):
                review = value["review"]
                return dict(run_id=value["run_id"], sample=value["sample"], source=value["source"],
                            scope=review["scope"], counts=review["counts"],
                            simulated_result_counts=review["simulated_result_counts"],
                            outcome_verification=review["outcome_verification"],
                            actual_network_requests=review["actual_network_requests"],
                            verification_id=review["verification_id"], run_state=review["run_state"],
                            approval_sha256=next(a["sha256"] for a in review["artifacts"] if a["role"]=="approval"),
                            cases=[dict(check_id=c["check_id"], scope_status=c["scope_status"],
                                        simulated_conclusion=c["simulated_conclusion"])
                                   for c in review["cases"]])
            return dict(left=summary(left), right=summary(right),
                        same_sample=left["sample"]["id"] == right["sample"]["id"],
                        overall_verdict=None, human_signoff="pending",
                        limitation="两个独立运行的已核实结果仅用于教学对照，不证明统计优劣或真实系统安全。")
