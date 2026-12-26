"""Execution version and artifact binding for new offline experiment runs.

Scope & limits:
- Captures real Git commit/branch/dirty state, executed source manifest SHA-256,
  configuration digest, contract/evaluator versions, Python runtime info,
  command/argv, run_id, and sealed artifact digests (size + SHA-256).
- Explicitly distinguishes clean-HEAD bindings from dirty-worktree runs:
  a dirty worktree run is marked ``BOUND_DIRTY_WORKTREE`` and MUST NOT be
  treated as identical to ``git_commit``.
- Never fabricates bindings for historical runs; historical 36 runs remain
  ``NOT_FULLY_BOUND``.
- Version binding does NOT imply source authentication, real target
  authorization, or human signoff.
"""
import hashlib
import json
from pathlib import Path
import platform
import re
import subprocess
import sys

from .http.contract import strict_json
from .models import InvalidInput

EXECUTION_BINDING_SCHEMA = "p3-execution-binding-v1"
EXECUTION_VERSION_SCHEMA = "p3-execution-version-v1"
BINDING_FILENAME = "execution_binding.json"
ARTIFACT_NAMES = ("manifest.json", "report.json", "events.jsonl")
VALID_BINDING_STATUSES = ("BOUND_CLEAN_HEAD", "BOUND_DIRTY_WORKTREE", "NOT_FULLY_BOUND")
VALID_VERIFICATION_MODES = ("auto", "live_repo", "historical")
_REQUIRED_SEMANTIC_FIELDS = (
    "git_commit",
    "git_dirty",
    "binding_status",
    "source_manifest_sha256",
)
_OPTIONAL_SHARED_SEMANTIC_FIELDS = (
    "git_branch",
    "source_file_count",
    "config_digest",
    "run_id",
    "provenance",
    "python_version",
    "platform",
    "human_signoff",
)
_HEX40_RE = re.compile(r"^[0-9a-f]{40}$")
_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
_COMPACT_META_CACHE = {}

DEFAULT_SCOPE_LIMITATIONS = [
    "Version binding records local execution identity only; it does NOT authenticate external source provenance.",
    "approval_verified=false and source_authenticated=false; synthetic approvals grant zero real target permission.",
    "human_signoff=pending; automated checks do not replace owner or teacher acceptance review.",
    "Historical archived runs without execution_binding.json remain NOT_FULLY_BOUND and are never retroactively signed.",
]


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_json_bytes(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False).encode("utf-8")


def _default_repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _read_git_head_and_branch(repo_root: Path):
    """Pure-Python fallback for reading HEAD SHA and branch without subprocess."""
    git_dir = repo_root / ".git"
    if not git_dir.is_dir():
        return None, None
    try:
        head_text = (git_dir / "HEAD").read_text(encoding="utf-8").strip()
    except OSError:
        return None, None
    if head_text.startswith("ref: "):
        ref_name = head_text[5:].strip()
        branch = ref_name[len("refs/heads/"):] if ref_name.startswith("refs/heads/") else None
        ref_file = git_dir / Path(*ref_name.split("/"))
        if ref_file.is_file():
            try:
                sha = ref_file.read_text(encoding="utf-8").strip().lower()
                if _HEX40_RE.fullmatch(sha):
                    return sha, branch
            except OSError:
                pass
        packed = git_dir / "packed-refs"
        if packed.is_file():
            try:
                for line in packed.read_text(encoding="utf-8").splitlines():
                    line = line.strip()
                    if not line or line.startswith("#") or line.startswith("^"):
                        continue
                    parts = line.split(" ", 1)
                    if len(parts) == 2 and parts[1].strip() == ref_name:
                        sha = parts[0].strip().lower()
                        if _HEX40_RE.fullmatch(sha):
                            return sha, branch
            except OSError:
                pass
        return None, branch
    sha = head_text.lower()
    if _HEX40_RE.fullmatch(sha):
        return sha, None
    return None, None


def _run_git(repo_root: Path, args: list):
    try:
        proc = subprocess.run(
            ["git", *args],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if proc.returncode != 0:
            return None, (proc.stderr or proc.stdout or "GIT_COMMAND_FAILED").strip()[:200]
        return proc.stdout, None
    except (OSError, subprocess.SubprocessError, RuntimeError) as exc:
        return None, f"GIT_UNAVAILABLE:{type(exc).__name__}"


def collect_git_metadata(repo_root: Path) -> dict:
    commit_out, commit_err = _run_git(repo_root, ["rev-parse", "HEAD"])
    if not commit_err and commit_out:
        commit = commit_out.strip().lower()
        if not _HEX40_RE.fullmatch(commit):
            return dict(
                git_commit=None,
                git_branch=None,
                git_dirty=None,
                git_status_short=None,
                git_error="INVALID_GIT_HEAD_SHA",
            )
        branch_out, _ = _run_git(repo_root, ["branch", "--show-current"])
        branch = branch_out.strip() if branch_out is not None and branch_out.strip() else None
    else:
        commit, branch = _read_git_head_and_branch(repo_root)
        if commit is None:
            return dict(
                git_commit=None,
                git_branch=branch,
                git_dirty=None,
                git_status_short=None,
                git_error=commit_err or "GIT_HEAD_MISSING",
            )
    status_out, status_err = _run_git(repo_root, ["status", "--short", "--untracked-files=normal"])
    if status_err or status_out is None:
        return dict(
            git_commit=commit,
            git_branch=branch,
            git_dirty=None,
            git_status_short=None,
            git_error=status_err or "GIT_STATUS_FAILED",
        )
    status_lines = [line for line in status_out.splitlines() if line.strip()]
    return dict(
        git_commit=commit,
        git_branch=branch,
        git_dirty=bool(status_lines),
        git_status_short=status_lines,
        git_error=None,
    )


def collect_source_manifest(repo_root: Path, source_files=None) -> dict:
    src_root = repo_root / "src" / "security_core"
    legacy_root = repo_root / "src" / "p3_core"
    entries = []
    if source_files is not None:
        targets = [Path(p) for p in source_files]
    elif src_root.is_dir():
        targets = sorted(
            p for p in src_root.rglob("*.py")
            if "__pycache__" not in p.parts
        )
    elif legacy_root.is_dir():
        # Historical checkout / archived repo compatibility (pre-NAMING-01).
        targets = sorted(
            p for p in legacy_root.rglob("*.py")
            if "__pycache__" not in p.parts
        )
    else:
        return dict(source_manifest_sha256=None, source_file_count=0, source_files=[], source_error="SOURCE_ROOT_MISSING")

    digest_map = {}
    try:
        for path in targets:
            abs_path = path if path.is_absolute() else (repo_root / path)
            data = abs_path.read_bytes()
            try:
                rel = abs_path.resolve().relative_to(repo_root.resolve()).as_posix()
            except ValueError:
                rel = abs_path.as_posix()
            path_sha = _sha256_bytes(rel.encode("utf-8"))
            sha = _sha256_bytes(data)
            digest_map[path_sha] = sha
            entries.append(dict(path_sha256=path_sha, bytes=len(data), sha256=sha))
    except OSError as exc:
        return dict(
            source_manifest_sha256=None,
            source_file_count=0,
            source_files=[],
            source_error=f"SOURCE_READ_ERROR:{type(exc).__name__}",
        )
    entries.sort(key=lambda item: item["path_sha256"])
    manifest_sha = _sha256_bytes(_canonical_json_bytes(digest_map)) if digest_map else None
    return dict(
        source_manifest_sha256=manifest_sha,
        source_file_count=len(entries),
        source_files=entries,
        source_error=None,
    )


def collect_artifact_digests(run_dir: Path) -> list:
    out = []
    for name in ARTIFACT_NAMES:
        p = Path(run_dir) / name
        if p.is_file():
            data = p.read_bytes()
            out.append(dict(name=name, bytes=len(data), sha256=_sha256_bytes(data)))
    return out


def _detect_versions(config=None) -> dict:
    versions = {}
    if isinstance(config, dict):
        for key in ("contract_version", "matrix_version", "candidate_version", "fixture_version", "budget_version"):
            if key in config:
                versions[key] = config[key]
    try:
        from . import evaluator
        versions["process_evaluator_version"] = getattr(evaluator, "EVALUATOR_VERSION", None)
    except Exception:
        versions["process_evaluator_version"] = None
    try:
        from . import scenario_acceptance
        versions["scenario_evaluator_version"] = getattr(scenario_acceptance, "SCENARIO_EVALUATOR_VERSION", None)
    except Exception:
        versions["scenario_evaluator_version"] = None
    return versions


def _detect_dependencies() -> dict:
    return dict(stdlib_only=True, external_packages={})


def capture_execution_binding(
    *,
    repo_root=None,
    command=None,
    argv=None,
    config=None,
    experiment_contract=None,
    run_id=None,
    artifacts=None,
    run_dir=None,
    source_files=None,
    provenance="NO_NETWORK_SIMULATION",
) -> dict:
    root = Path(repo_root) if repo_root is not None else _default_repo_root()
    git_meta = collect_git_metadata(root)
    src_meta = collect_source_manifest(root, source_files=source_files)
    try:
        cfg_digest = _sha256_bytes(_canonical_json_bytes(config)) if isinstance(config, dict) else None
    except (TypeError, ValueError):
        cfg_digest = None
    if artifacts is not None:
        artifact_list = list(artifacts)
    elif run_dir is not None and Path(run_dir).is_dir():
        artifact_list = collect_artifact_digests(Path(run_dir))
    else:
        artifact_list = []

    has_artifacts = len(artifact_list) == len(ARTIFACT_NAMES) if (artifacts is not None or run_dir is not None) else True
    complete_meta = (
        git_meta["git_commit"] is not None
        and git_meta["git_dirty"] is not None
        and src_meta["source_manifest_sha256"] is not None
        and cfg_digest is not None
        and has_artifacts
    )
    if not complete_meta:
        binding_status = "NOT_FULLY_BOUND"
    elif git_meta["git_dirty"]:
        binding_status = "BOUND_DIRTY_WORKTREE"
    else:
        binding_status = "BOUND_CLEAN_HEAD"

    limitations = list(DEFAULT_SCOPE_LIMITATIONS)
    if git_meta["git_dirty"] is True:
        limitations.append(
            "DIRTY_WORKTREE: executed source differs from git_commit; rely on source_manifest_sha256 and git_status_short rather than HEAD alone."
        )

    return dict(
        schema_version=EXECUTION_BINDING_SCHEMA,
        binding_status=binding_status,
        git_commit=git_meta["git_commit"],
        git_branch=git_meta["git_branch"],
        git_dirty=git_meta["git_dirty"],
        git_status_short=git_meta["git_status_short"],
        git_error=git_meta["git_error"],
        source_manifest_sha256=src_meta["source_manifest_sha256"],
        source_file_count=src_meta["source_file_count"],
        source_files=src_meta["source_files"],
        source_error=src_meta["source_error"],
        config_digest=cfg_digest,
        experiment_contract=experiment_contract,
        versions=_detect_versions(config),
        python_version=sys.version,
        python_implementation=platform.python_implementation(),
        platform=sys.platform,
        dependencies=_detect_dependencies(),
        command=command,
        argv=list(argv) if argv is not None else None,
        run_id=run_id,
        artifacts=artifact_list,
        provenance=provenance,
        scope_limitations=limitations,
        source_authenticated=False,
        approval_verified=False,
        human_signoff="pending",
    )


def clear_compact_execution_version_cache() -> None:
    """Backward-compatible no-op; authoritative Git metadata is never cached across runs."""
    _COMPACT_META_CACHE.clear()


def capture_compact_execution_version(
    *,
    repo_root=None,
    config=None,
    run_id=None,
    provenance="NO_NETWORK_SIMULATION",
) -> dict:
    """Compact per-run execution version record embedded in report.json / manifest.json.

    Always queries live Git and source metadata for each new run so that
    tracked edits outside ``src/security_core/``, untracked files, staging changes,
    or branch/HEAD switches can never inherit a stale ``BOUND_CLEAN_HEAD``
    status from a prior run in the same process.
    """
    root = Path(repo_root) if repo_root is not None else _default_repo_root()
    git_meta = collect_git_metadata(root)
    src_meta = collect_source_manifest(root)
    try:
        cfg_digest = _sha256_bytes(_canonical_json_bytes(config)) if isinstance(config, dict) else None
    except (TypeError, ValueError):
        cfg_digest = None
    safe_versions = {}
    for k, v in _detect_versions(config).items():
        if v is None or (isinstance(v, str) and len(v) <= 64):
            safe_versions[k] = v
    complete = (
        git_meta["git_commit"] is not None
        and git_meta["git_dirty"] is not None
        and src_meta["source_manifest_sha256"] is not None
        and cfg_digest is not None
    )
    if not complete:
        binding_status = "NOT_FULLY_BOUND"
    elif git_meta["git_dirty"]:
        binding_status = "BOUND_DIRTY_WORKTREE"
    else:
        binding_status = "BOUND_CLEAN_HEAD"
    return dict(
        schema_version=EXECUTION_VERSION_SCHEMA,
        binding_status=binding_status,
        git_commit=git_meta["git_commit"],
        git_branch=git_meta["git_branch"],
        git_dirty=git_meta["git_dirty"],
        source_manifest_sha256=src_meta["source_manifest_sha256"],
        source_file_count=src_meta["source_file_count"],
        config_digest=cfg_digest,
        versions=safe_versions,
        python_version=sys.version,
        platform=sys.platform,
        run_id=run_id,
        provenance=provenance,
        source_authenticated=False,
        approval_verified=False,
        human_signoff="pending",
    )


def write_execution_binding(run_dir: Path, binding: dict) -> Path:
    """Write execution_binding.json exclusively (never overwrites existing files)."""
    target = Path(run_dir) / BINDING_FILENAME
    payload = json.dumps(binding, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")
    with target.open("xb") as stream:
        stream.write(payload)
    return target


def _same_value(left, right) -> bool:
    return type(left) is type(right) and left == right


def _check_git_commit_exists(repo_root: Path, commit_sha: str):
    out, err = _run_git(repo_root, ["cat-file", "-t", commit_sha])
    if err is None and out is not None and out.strip() == "commit":
        return True
    if err is not None and err.startswith("GIT_UNAVAILABLE:"):
        return None
    return False


def _load_json_dict(path: Path):
    try:
        obj = strict_json(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, InvalidInput):
        return None, "PARSE_ERROR"
    if type(obj) is not dict:
        return None, "NOT_DICT"
    return obj, None


def _compare_versions_map(left_versions, right_versions, prefix: str, issues: list):
    if left_versions is None and right_versions is None:
        return
    if type(left_versions) is not dict or type(right_versions) is not dict:
        issues.append(f"{prefix}:versions")
        return
    shared_keys = sorted(set(left_versions.keys()) & set(right_versions.keys()))
    for key in shared_keys:
        if not _same_value(left_versions[key], right_versions[key]):
            issues.append(f"{prefix}:versions.{key}")


def _verify_artifact_semantics(binding: dict, rdir: Path, issues: list):
    """Cross-check semantic consistency across sidecar binding, report.json, and manifest.json."""
    loaded = {}
    for name in ("report.json", "manifest.json"):
        path = rdir / name
        if not path.is_file():
            continue
        obj, err = _load_json_dict(path)
        if err is not None:
            issues.append(f"INVALID_ARTIFACT_JSON:{name}")
            continue
        loaded[name] = obj

    for name, obj in loaded.items():
        if binding.get("run_id") is not None and "run_id" in obj and not _same_value(obj.get("run_id"), binding.get("run_id")):
            issues.append(f"ARTIFACT_SEMANTIC_MISMATCH:{name}:run_id")
        if binding.get("provenance") is not None and "provenance" in obj and not _same_value(obj.get("provenance"), binding.get("provenance")):
            issues.append(f"ARTIFACT_SEMANTIC_MISMATCH:{name}:provenance")

    rep_obj = loaded.get("report.json")
    man_obj = loaded.get("manifest.json")
    if rep_obj is not None and man_obj is not None:
        if ("run_id" in rep_obj or "run_id" in man_obj) and not _same_value(rep_obj.get("run_id"), man_obj.get("run_id")):
            issues.append("ARTIFACT_CROSS_MISMATCH:report_vs_manifest:run_id")
        if "provenance" in rep_obj and "provenance" in man_obj and not _same_value(rep_obj.get("provenance"), man_obj.get("provenance")):
            issues.append("ARTIFACT_CROSS_MISMATCH:report_vs_manifest:provenance")

    ev_map = {}
    for name, obj in loaded.items():
        if "execution_version" not in obj or obj["execution_version"] is None:
            issues.append(f"MISSING_ARTIFACT_EXECUTION_VERSION:{name}")
            ev_map[name] = None
            continue
        ev = obj["execution_version"]
        if type(ev) is not dict:
            issues.append(f"INVALID_ARTIFACT_EXECUTION_VERSION:{name}")
            ev_map[name] = None
            continue
        ev_map[name] = ev

        if "schema_version" in ev and ev.get("schema_version") != EXECUTION_VERSION_SCHEMA:
            issues.append(f"ARTIFACT_SEMANTIC_MISMATCH:{name}:schema_version")
        if ("source_authenticated" in ev and ev["source_authenticated"] is not False) or (
            "approval_verified" in ev and ev["approval_verified"] is not False
        ):
            issues.append(f"UNAUTHORIZED_AUTHENTICATION_CLAIM:{name}")
        if ev.get("git_dirty") is True and ev.get("binding_status") in ("BOUND_CLEAN_HEAD", "FULLY_BOUND"):
            issues.append(f"ARTIFACT_SEMANTIC_MISMATCH:{name}:dirty_claimed_clean")
        if "run_id" in obj and "run_id" in ev and not _same_value(ev.get("run_id"), obj.get("run_id")):
            issues.append(f"ARTIFACT_SEMANTIC_MISMATCH:{name}:embedded_run_id")
        if "provenance" in obj and "provenance" in ev and not _same_value(ev.get("provenance"), obj.get("provenance")):
            issues.append(f"ARTIFACT_SEMANTIC_MISMATCH:{name}:embedded_provenance")

        for field in _REQUIRED_SEMANTIC_FIELDS:
            if not _same_value(ev.get(field), binding.get(field)):
                issues.append(f"ARTIFACT_SEMANTIC_MISMATCH:{name}:{field}")
        for field in _OPTIONAL_SHARED_SEMANTIC_FIELDS:
            if field in ev and field in binding and not _same_value(ev.get(field), binding.get(field)):
                issues.append(f"ARTIFACT_SEMANTIC_MISMATCH:{name}:{field}")
        if "versions" in ev and "versions" in binding:
            _compare_versions_map(
                binding.get("versions"),
                ev.get("versions"),
                f"ARTIFACT_SEMANTIC_MISMATCH:{name}",
                issues,
            )

    if "report.json" in ev_map and "manifest.json" in ev_map:
        rep_ev = ev_map["report.json"]
        man_ev = ev_map["manifest.json"]
        if type(rep_ev) is dict and type(man_ev) is dict:
            for field in _REQUIRED_SEMANTIC_FIELDS:
                if not _same_value(rep_ev.get(field), man_ev.get(field)):
                    issues.append(f"ARTIFACT_CROSS_MISMATCH:report_vs_manifest:{field}")
            shared_other = sorted((set(rep_ev.keys()) & set(man_ev.keys())) - set(_REQUIRED_SEMANTIC_FIELDS) - {"versions"})
            for field in shared_other:
                if not _same_value(rep_ev.get(field), man_ev.get(field)):
                    issues.append(f"ARTIFACT_CROSS_MISMATCH:report_vs_manifest:{field}")
            if "versions" in rep_ev and "versions" in man_ev:
                _compare_versions_map(
                    rep_ev.get("versions"),
                    man_ev.get("versions"),
                    "ARTIFACT_CROSS_MISMATCH:report_vs_manifest",
                    issues,
                )
        elif (rep_ev is None) != (man_ev is None):
            issues.append("ARTIFACT_CROSS_MISMATCH:report_vs_manifest:execution_version_presence")


def verify_execution_binding(
    binding,
    *,
    repo_root=None,
    run_dir=None,
    verification_mode="auto",
    expected_git_commit=None,
    expected_git_dirty=None,
    expected_source_manifest_sha256=None,
) -> dict:
    """Independently verify completeness, repo identity, and artifact semantic consistency.

    Verification modes:
    - ``auto`` (default): uses ``historical`` when ``expected_git_commit`` is provided,
      ``live_repo`` when ``repo_root`` is provided, and ``unverified_context`` when
      neither external version context is supplied (never upgrading trust level without
      verification context).
    - ``live_repo``: requires ``repo_root`` and checks live Git HEAD commit, live Git
      dirty state, and live source manifest SHA-256 against the binding.
    - ``historical``: verifies archived runs against an explicit historical version
      context (``expected_git_commit``, plus optional ``expected_git_dirty`` and
      ``expected_source_manifest_sha256``) without requiring the archived commit to equal
      the repository's latest HEAD.
    """
    issues = []
    if type(binding) is not dict:
        return dict(
            status="NOT_FULLY_BOUND",
            binding_status="NOT_FULLY_BOUND",
            verification_mode="invalid",
            verification_scope="INSUFFICIENT_CONTEXT",
            issues=["INVALID_BINDING_ROOT"],
        )
    if binding.get("schema_version") != EXECUTION_BINDING_SCHEMA:
        issues.append("UNSUPPORTED_BINDING_SCHEMA")
    if binding.get("source_authenticated") is not False or binding.get("approval_verified") is not False:
        issues.append("UNAUTHORIZED_AUTHENTICATION_CLAIM")
    commit = binding.get("git_commit")
    dirty = binding.get("git_dirty")
    if not isinstance(commit, str) or not _HEX40_RE.fullmatch(commit):
        issues.append("MISSING_OR_INVALID_GIT_COMMIT")
    if type(dirty) is not bool:
        issues.append("MISSING_GIT_DIRTY_FLAG")
    declared_status = binding.get("binding_status")
    if declared_status in ("BOUND_CLEAN_HEAD", "FULLY_BOUND") and dirty is True:
        issues.append("DIRTY_WORKTREE_CLAIMED_CLEAN")
    elif declared_status == "BOUND_DIRTY_WORKTREE" and dirty is False:
        issues.append("CLEAN_WORKTREE_CLAIMED_DIRTY")
    elif declared_status == "NOT_FULLY_BOUND":
        issues.append("DECLARED_NOT_FULLY_BOUND")
    elif declared_status not in VALID_BINDING_STATUSES:
        issues.append("INVALID_DECLARED_BINDING_STATUS")

    src_sha = binding.get("source_manifest_sha256")
    src_files = binding.get("source_files")
    if not isinstance(src_sha, str) or not _HEX64_RE.fullmatch(src_sha):
        issues.append("MISSING_OR_INVALID_SOURCE_MANIFEST_SHA256")
    elif isinstance(src_files, list) and src_files:
        try:
            digest_map = {(item.get("path_sha256") or item["path"]): item["sha256"] for item in src_files}
            recomputed = _sha256_bytes(_canonical_json_bytes(digest_map))
            if recomputed != src_sha:
                issues.append("SOURCE_MANIFEST_SHA256_MISMATCH")
        except (KeyError, TypeError):
            issues.append("INVALID_SOURCE_FILES_LIST")
    else:
        issues.append("MISSING_SOURCE_FILES_LIST")

    if not isinstance(binding.get("config_digest"), str) or not _HEX64_RE.fullmatch(binding["config_digest"]):
        issues.append("MISSING_OR_INVALID_CONFIG_DIGEST")

    if verification_mode not in VALID_VERIFICATION_MODES:
        issues.append("UNSUPPORTED_VERIFICATION_MODE")
        resolved_mode = "invalid"
    elif verification_mode == "historical":
        resolved_mode = "historical"
    elif verification_mode == "live_repo":
        resolved_mode = "live_repo"
    elif expected_git_commit is not None:
        resolved_mode = "historical"
    elif repo_root is not None:
        resolved_mode = "live_repo"
    else:
        resolved_mode = "unverified_context"

    if resolved_mode == "live_repo":
        if repo_root is None:
            issues.append("MISSING_REPO_ROOT_FOR_LIVE_VERIFICATION")
        else:
            live_root = Path(repo_root)
            live_git = collect_git_metadata(live_root)
            if live_git["git_commit"] is None:
                issues.append("LIVE_GIT_COMMIT_UNAVAILABLE")
            elif isinstance(commit, str) and live_git["git_commit"] != commit:
                issues.append("LIVE_GIT_COMMIT_MISMATCH")
            if live_git["git_dirty"] is None:
                issues.append("LIVE_GIT_DIRTY_STATE_UNAVAILABLE")
            elif type(dirty) is bool and live_git["git_dirty"] is not dirty:
                issues.append("LIVE_GIT_DIRTY_MISMATCH")
            live_src = collect_source_manifest(live_root)
            if live_src["source_manifest_sha256"] is None:
                issues.append("LIVE_SOURCE_MANIFEST_UNAVAILABLE")
            elif isinstance(src_sha, str) and live_src["source_manifest_sha256"] != src_sha:
                issues.append("LIVE_SOURCE_DIGEST_MISMATCH")
    elif resolved_mode == "historical":
        if not isinstance(expected_git_commit, str) or not _HEX40_RE.fullmatch(expected_git_commit.strip().lower()):
            issues.append("MISSING_OR_INVALID_HISTORICAL_GIT_CONTEXT")
        else:
            exp_commit = expected_git_commit.strip().lower()
            if isinstance(commit, str) and commit != exp_commit:
                issues.append("HISTORICAL_GIT_COMMIT_MISMATCH")
            if repo_root is not None:
                exists = _check_git_commit_exists(Path(repo_root), exp_commit)
                if exists is False:
                    issues.append("HISTORICAL_GIT_COMMIT_NOT_FOUND_IN_REPO")
        if expected_git_dirty is not None:
            if type(expected_git_dirty) is not bool:
                issues.append("INVALID_EXPECTED_GIT_DIRTY")
            elif type(dirty) is bool and dirty is not expected_git_dirty:
                issues.append("HISTORICAL_GIT_DIRTY_MISMATCH")
        if expected_source_manifest_sha256 is not None:
            if not isinstance(expected_source_manifest_sha256, str) or not _HEX64_RE.fullmatch(
                expected_source_manifest_sha256.strip().lower()
            ):
                issues.append("INVALID_EXPECTED_SOURCE_MANIFEST_SHA256")
            elif isinstance(src_sha, str) and src_sha != expected_source_manifest_sha256.strip().lower():
                issues.append("HISTORICAL_SOURCE_DIGEST_MISMATCH")
    elif resolved_mode == "unverified_context":
        issues.append("MISSING_GIT_VERIFICATION_CONTEXT")

    if run_dir is not None:
        rdir = Path(run_dir)
        declared_arts = binding.get("artifacts")
        if not isinstance(declared_arts, list) or len(declared_arts) != len(ARTIFACT_NAMES):
            issues.append("MISSING_OR_INCOMPLETE_ARTIFACT_DIGESTS")
        else:
            live_arts = {a["name"]: a for a in collect_artifact_digests(rdir)}
            for art in declared_arts:
                name = art.get("name")
                live_a = live_arts.get(name)
                if live_a is None:
                    issues.append(f"MISSING_ARTIFACT:{name}")
                elif live_a["bytes"] != art.get("bytes") or live_a["sha256"] != art.get("sha256"):
                    issues.append(f"ARTIFACT_DIGEST_MISMATCH:{name}")
        _verify_artifact_semantics(binding, rdir, issues)

    if issues:
        is_mismatch = any(
            (
                "MISMATCH" in i
                or "CLAIMED_CLEAN" in i
                or "CLAIMED_DIRTY" in i
                or "AUTHENTICATION" in i
                or "NOT_FOUND_IN_REPO" in i
                or "INVALID_ARTIFACT_" in i
            )
            for i in issues
        )
        status = "MISMATCH" if is_mismatch else "NOT_FULLY_BOUND"
        return dict(
            status=status,
            binding_status="NOT_FULLY_BOUND",
            declared_binding_status=declared_status,
            verification_mode=resolved_mode,
            verification_scope="FAILED" if is_mismatch else "INSUFFICIENT_CONTEXT",
            issues=issues,
        )

    scope = "HISTORICAL_CONTEXT_VERIFIED" if resolved_mode == "historical" else "LIVE_REPO_VERIFIED"
    if dirty:
        return dict(
            status="VALID_DIRTY_WORKTREE",
            binding_status="BOUND_DIRTY_WORKTREE",
            declared_binding_status=declared_status,
            verification_mode=resolved_mode,
            verification_scope=scope,
            issues=[],
        )
    return dict(
        status="VALID_CLEAN_HEAD",
        binding_status="BOUND_CLEAN_HEAD",
        declared_binding_status=declared_status,
        verification_mode=resolved_mode,
        verification_scope=scope,
        issues=[],
    )
