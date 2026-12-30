"""Offline, aggregate-only OpenAPI document inventory. No execution capability."""
import argparse
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import sys


FORMAT = "p3-openapi-inventory-v1"
MODE = "DESK_REVIEW_ONLY"
EXECUTION = "NO_EXECUTION"

# These are inventory-specific resource bounds, not execution or evidence limits.
MAX_INPUT_BYTES = 4 * 1024 * 1024
MAX_DEPTH = 64
MAX_NODES = 250_000
MAX_CONTAINER_ITEMS = 20_000
MAX_NUMBER_CHARS = 128

# Snapshot of the existing narrow OpenAPI profile, for comparison ONLY.
# A matching inventory is not a validation or authorization of that profile.
PROFILE_MAX_BYTES = 64 * 1024
PROFILE_MAX_PATHS = 64
PROFILE_STATUSES = frozenset(("200", "401", "403"))
METHODS = ("get", "put", "post", "delete", "options", "head", "patch", "trace")
PARAMETER_LOCATIONS = ("path", "query", "header", "cookie")
AUTH_TYPES = ("apiKey", "http", "oauth2", "openIdConnect", "mutualTLS")
_OPENAPI_VERSION = re.compile(r"3\.[01]\.[0-9]{1,3}")
_VERSION_LABEL = re.compile(r"[0-9]{1,4}(?:\.[0-9]{1,4}){1,3}")
_LOCAL_SERVER = re.compile(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})")
_SURROGATE = re.compile(r"[\ud800-\udfff]")


class InventoryError(ValueError):
    """A fixed diagnostic code; never reflects source content or a file path."""


def _fail(code):
    raise InventoryError(code)


def _object(value):
    if type(value) is not dict:
        _fail("INVALID_DOCUMENT_STRUCTURE")
    return value


def _no_duplicate_keys(rows):
    result = {}
    for key, value in rows:
        if key in result:
            _fail("DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def _integer(token):
    if len(token) > MAX_NUMBER_CHARS:
        _fail("NUMBER_LENGTH_LIMIT")
    return int(token)


def _floating(token):
    if len(token) > MAX_NUMBER_CHARS:
        _fail("NUMBER_LENGTH_LIMIT")
    value = float(token)
    if not math.isfinite(value):
        _fail("NONFINITE_JSON_NUMBER")
    return value


def _constant(_token):
    _fail("NONFINITE_JSON_NUMBER")


def _check_text_depth(text):
    """Bound nesting before calling the recursive standard JSON decoder."""
    depth = 0
    in_string = escaped = False
    for character in text:
        if in_string:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == '"':
                in_string = False
        elif character == '"':
            in_string = True
        elif character in "[{":
            depth += 1
            if depth > MAX_DEPTH:
                _fail("JSON_DEPTH_LIMIT")
        elif character in "]}":
            depth -= 1
            if depth < 0:
                _fail("INVALID_JSON")
    # Mismatched delimiters and other JSON syntax are rejected by json.loads.


def _decode(data):
    if type(data) is not bytes or not 1 <= len(data) <= MAX_INPUT_BYTES:
        _fail("DOCUMENT_SIZE_LIMIT")
    try:
        text = data.decode("utf-8", errors="strict")
    except UnicodeError:
        _fail("INVALID_UTF8")
    _check_text_depth(text)
    try:
        value = json.loads(text, object_pairs_hook=_no_duplicate_keys,
                           parse_int=_integer, parse_float=_floating,
                           parse_constant=_constant)
    except (json.JSONDecodeError, RecursionError):
        _fail("INVALID_JSON")
    return _object(value)


def _check_tree_and_count_refs(document):
    refs = dict(same_document_fragment=0, other_reference=0, nonstring=0)
    stack = [document]
    nodes = 0
    while stack:
        item = stack.pop()
        nodes += 1
        if nodes > MAX_NODES:
            _fail("JSON_NODE_LIMIT")
        if type(item) in (dict, list) and len(item) > MAX_CONTAINER_ITEMS:
            _fail("JSON_CONTAINER_LIMIT")
        if type(item) is dict:
            nodes += len(item)  # Include object member names in the node budget.
            if nodes > MAX_NODES:
                _fail("JSON_NODE_LIMIT")
            for key in item:
                if _SURROGATE.search(key):
                    _fail("INVALID_UNICODE_SCALAR")
            if "$ref" in item:
                ref = item["$ref"]
                category = ("same_document_fragment" if type(ref) is str and ref.startswith("#")
                            else "other_reference" if type(ref) is str else "nonstring")
                refs[category] += 1
            stack.extend(item.values())
        elif type(item) is list:
            stack.extend(item)
        elif type(item) is str and _SURROGATE.search(item):
            _fail("INVALID_UNICODE_SCALAR")
    return nodes, refs


def _stat_key(value, choices):
    return value if type(value) is str and value in choices else "other"


def _count_parameters(parameters, stats):
    """Classify declarations, without enumerating values or resolving refs."""
    if type(parameters) is not list:
        _fail("INVALID_DOCUMENT_STRUCTURE")
    # Existing profile limits operation parameter declarations to eight.
    outside = len(parameters) > 8
    for param in parameters:
        _object(param)
        stats["total"] += 1
        if "$ref" in param:
            stats["reference_declarations"] += 1
            outside = True
            continue
        location = _stat_key(param.get("in"), PARAMETER_LOCATIONS)
        stats["by_location"][location] += 1
        if param.get("required") is True:
            stats["required"] += 1
        schema = param.get("schema")
        if type(schema) is dict:
            stats["with_inline_schema"] += 1
        if "content" in param:
            stats["with_content"] += 1
        # Broad profile comparison, not complete domain/identifier validation.
        if (set(param) != {"name", "in", "required", "schema"}
                or location not in ("path", "query") or param.get("required") is not True
                or type(schema) is not dict or set(schema) != {"type", "enum"}
                or schema.get("type") != "string"
                or type(schema.get("enum")) is not list
                or not 1 <= len(schema["enum"]) <= 16
                or any(type(value) is not str for value in schema["enum"])):
            outside = True
    return outside


def _server_counts(servers):
    if type(servers) is not list:
        _fail("INVALID_DOCUMENT_STRUCTURE")
    result = dict(declared=len(servers), narrow_loopback_form=0, other_form=0)
    for server in servers:
        url = _object(server).get("url")
        match = _LOCAL_SERVER.fullmatch(url) if type(url) is str else None
        if match is not None and int(match[1]) <= 65535 and set(server) == {"url"}:
            result["narrow_loopback_form"] += 1
        else:
            result["other_form"] += 1
    return result


def _response_counts(responses, stats):
    _object(responses)
    outside = not responses
    details = False
    outside_status = False
    for status, response in responses.items():
        if status.startswith("x-"):
            stats["extension_entries"] += 1
            outside = True
            continue
        _object(response)
        stats["total"] += 1
        if status in PROFILE_STATUSES:
            stats["by_status"][status] += 1
        elif status == "default":
            stats["by_status"]["default"] += 1
            outside_status = True
        elif re.fullmatch(r"[1-5][0-9]{2}", status):
            stats["by_status"]["other_numeric"] += 1
            outside_status = True
        elif re.fullmatch(r"[1-5]XX", status):
            stats["by_status"]["range"] += 1
            outside_status = True
        else:
            stats["by_status"]["other"] += 1
            outside_status = True
        details |= any(key in response for key in ("content", "schema", "$ref"))
        outside |= set(response) != {"description"}
    return outside or outside_status, outside_status, details


def inspect_document(data):
    """Return a deterministic summary containing counts, not source addresses."""
    root = _decode(data)
    nodes, refs = _check_tree_and_count_refs(root)
    openapi_version = root.get("openapi")
    if type(openapi_version) is not str or not _OPENAPI_VERSION.fullmatch(openapi_version):
        _fail("UNSUPPORTED_OPENAPI_VERSION")
    info = _object(root.get("info"))
    product_version = info.get("version")
    if type(product_version) is not str or not product_version:
        _fail("INVALID_DOCUMENT_STRUCTURE")
    # Do not echo arbitrary free-form metadata, descriptions or examples.
    version_label = product_version if _VERSION_LABEL.fullmatch(product_version) else None

    paths = _object(root.get("paths", {}))
    components = _object(root.get("components", {}))
    schemas = _object(components.get("schemas", {}))
    auth = _object(components.get("securitySchemes", {}))
    auth_types = dict.fromkeys((*AUTH_TYPES, "reference", "other"), 0)
    for scheme in auth.values():
        _object(scheme)
        category = "reference" if "$ref" in scheme else _stat_key(scheme.get("type"), AUTH_TYPES)
        auth_types[category] += 1

    servers = _server_counts(root.get("servers", []))
    path_stats = dict(declared=0, extension_entries=0, without_declared_operations=0,
                      outside_narrow_item_fields=0, with_path_parameters=0,
                      with_server_overrides=0, with_references=0)
    operations = dict(total=0, by_method=dict.fromkeys(METHODS, 0),
                      outside_narrow_fields=0, with_parameters=0,
                      with_parameters_outside_narrow_profile=0,
                      with_request_body=0, with_security_declaration=0,
                      with_server_overrides=0, with_callbacks=0,
                      missing_or_empty_responses=0,
                      with_status_outside_narrow_profile=0,
                      with_detailed_responses=0,
                      with_responses_outside_narrow_profile=0)
    parameters = dict(total=0, reference_declarations=0,
                      by_location=dict.fromkeys((*PARAMETER_LOCATIONS, "other"), 0),
                      required=0, with_inline_schema=0, with_content=0)
    responses = dict(total=0, extension_entries=0,
                     by_status=dict.fromkeys(("200", "401", "403", "default",
                                             "other_numeric", "range", "other"), 0))

    for path, item in paths.items():
        if path.startswith("x-"):
            path_stats["extension_entries"] += 1
            continue
        if not path.startswith("/"):
            _fail("INVALID_PATH_KEY")
        _object(item)
        path_stats["declared"] += 1
        path_stats["outside_narrow_item_fields"] += set(item) != {"get"}
        path_stats["with_references"] += "$ref" in item
        if "parameters" in item:
            path_stats["with_path_parameters"] += 1
            _count_parameters(item["parameters"], parameters)
        if "servers" in item:
            path_stats["with_server_overrides"] += 1
            _server_counts(item["servers"])
        method_count = 0
        for method in METHODS:
            if method not in item:
                continue
            method_count += 1
            op = _object(item[method])
            operations["total"] += 1
            operations["by_method"][method] += 1
            operations["outside_narrow_fields"] += set(op) != {"operationId", "parameters", "responses"}
            if "parameters" in op:
                operations["with_parameters"] += 1
                operations["with_parameters_outside_narrow_profile"] += _count_parameters(
                    op["parameters"], parameters)
            if "requestBody" in op:
                operations["with_request_body"] += 1
            if "security" in op:
                operations["with_security_declaration"] += 1
            if "servers" in op:
                operations["with_server_overrides"] += 1
                _server_counts(op["servers"])
            if "callbacks" in op:
                operations["with_callbacks"] += 1
            if not op.get("responses"):
                operations["missing_or_empty_responses"] += 1
            outside, status_outside, details = _response_counts(op.get("responses", {}), responses)
            operations["with_responses_outside_narrow_profile"] += outside
            operations["with_status_outside_narrow_profile"] += status_outside
            operations["with_detailed_responses"] += details
        path_stats["without_declared_operations"] += method_count == 0

    gaps = []
    conditions = (
        ("SOURCE_BYTES_OVER_CURRENT_PROFILE_LIMIT", len(data) > PROFILE_MAX_BYTES),
        ("PATH_COUNT_OUTSIDE_CURRENT_PROFILE", not 1 <= path_stats["declared"] <= PROFILE_MAX_PATHS),
        ("ROOT_FIELDS_OUTSIDE_CURRENT_PROFILE", set(root) != {"openapi", "info", "servers", "paths"}),
        ("INFO_FIELDS_OUTSIDE_CURRENT_PROFILE", set(info) != {"title", "version"}),
        ("SERVER_DECLARATION_OUTSIDE_CURRENT_PROFILE",
         servers["declared"] != 1 or servers["narrow_loopback_form"] != 1),
        ("PATH_ITEM_FIELDS_OUTSIDE_CURRENT_PROFILE", path_stats["outside_narrow_item_fields"] > 0
         or path_stats["extension_entries"] > 0),
        ("NON_GET_OPERATIONS", operations["total"] != operations["by_method"]["get"]),
        ("OPERATION_FIELDS_OUTSIDE_CURRENT_PROFILE", operations["outside_narrow_fields"] > 0),
        ("PARAMETER_DECLARATIONS_OUTSIDE_CURRENT_PROFILE",
         operations["with_parameters_outside_narrow_profile"] > 0),
        ("RESPONSE_DECLARATIONS_OUTSIDE_CURRENT_PROFILE",
         operations["with_responses_outside_narrow_profile"] > 0),
        ("REFERENCES_PRESENT_NOT_RESOLVED", any(refs.values())),
        ("SECURITY_DECLARATIONS_PRESENT", "security" in root or bool(auth)
         or operations["with_security_declaration"] > 0),
        ("REQUEST_BODY_DECLARATIONS_PRESENT", operations["with_request_body"] > 0),
        ("SERVER_OVERRIDES_PRESENT", path_stats["with_server_overrides"] > 0
         or operations["with_server_overrides"] > 0),
        ("CALLBACK_OR_WEBHOOK_DECLARATIONS_PRESENT", "webhooks" in root
         or operations["with_callbacks"] > 0),
        ("NO_DECLARED_OPERATIONS", not operations["total"]),
    )
    for code, present in conditions:
        if present:
            gaps.append(code)
    return {
        "format": FORMAT,
        "mode": MODE,
        "execution": EXECUTION,
        "source": {"sha256": hashlib.sha256(data).hexdigest(), "byte_length": len(data),
                   "openapi_version": openapi_version, "declared_product_version": version_label,
                   "product_version_omitted": version_label is None, "provenance": "NOT_VERIFIED"},
        "resource_bounds": {"max_input_bytes": MAX_INPUT_BYTES, "max_depth": MAX_DEPTH,
                            "max_nodes": MAX_NODES, "max_container_items": MAX_CONTAINER_ITEMS,
                            "max_number_chars": MAX_NUMBER_CHARS, "json_nodes": nodes},
        "inventory": {"paths": path_stats, "operations": operations, "parameters": parameters,
                      "responses": responses, "root_servers": servers,
                      "component_schema_count": len(schemas), "security_scheme_types": auth_types,
                      "root_security_declared": "security" in root,
                      "syntactic_ref_occurrences": refs},
        "narrow_profile_comparison": {
            "classification": "KNOWN_STATIC_GAPS" if gaps else "NO_OBSERVED_PROFILE_GAPS",
            "max_source_bytes": PROFILE_MAX_BYTES, "max_paths": PROFILE_MAX_PATHS,
            "method": "GET", "response_statuses": sorted(PROFILE_STATUSES),
            "observed_gap_codes": gaps,
            "scope": "PARTIAL_STATIC_COMPARISON_NOT_A_GATE",
        },
        "full_openapi_validation": "NOT_PERFORMED",
        "execution_compatibility": "NOT_EVALUATED",
        "reference_resolution": "NOT_PERFORMED",
        "authorization": "NOT_ASSESSED",
        "evidence_verification": "NOT_PERFORMED",
        "security_detection": "NOT_MEASURED",
    }


def _linked(info):
    return (stat.S_ISLNK(info.st_mode)
            or bool(getattr(info, "st_file_attributes", 0)
                    & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 1024)))


def read_local_document(value):
    """Snapshot one explicit regular file, never a URL or a referenced document."""
    try:
        raw = os.fspath(value)
    except TypeError:
        _fail("LOCAL_FILE_REQUIRED")
    if (type(raw) is not str or not raw or "://" in raw or "\x00" in raw
            or raw.replace("\\", "/").startswith("//")):
        _fail("LOCAL_FILE_REQUIRED")
    path = Path(raw)
    if (".." in path.parts or (path.drive and not path.root)
            or any(":" in part for part in path.parts if part != path.anchor)):
        _fail("LOCAL_FILE_REQUIRED")
    path = path.absolute()
    if os.name == "nt":
        # Reject network/mapped or unknown volumes before reading the path.
        import ctypes
        get_drive_type = ctypes.windll.kernel32.GetDriveTypeW
        get_drive_type.argtypes = (ctypes.c_wchar_p,)
        get_drive_type.restype = ctypes.c_uint
        drive_type = get_drive_type(path.anchor)
        if drive_type not in (2, 3, 6):  # removable, fixed, RAM disk
            _fail("LOCAL_VOLUME_REQUIRED")
    try:
        for parent in reversed(path.parents):
            info = parent.lstat()
            if _linked(info) or not stat.S_ISDIR(info.st_mode):
                _fail("LINK_OR_NON_DIRECTORY_FORBIDDEN")
        info = path.lstat()
        if _linked(info) or not stat.S_ISREG(info.st_mode):
            _fail("REGULAR_FILE_REQUIRED")
        if not 1 <= info.st_size <= MAX_INPUT_BYTES:
            _fail("DOCUMENT_SIZE_LIMIT")
        with path.open("rb") as stream:
            opened = os.fstat(stream.fileno())
            if not stat.S_ISREG(opened.st_mode) or _snapshot_identity(info) != _snapshot_identity(opened):
                _fail("DOCUMENT_CHANGED")
            data = stream.read(MAX_INPUT_BYTES + 1)
            after = os.fstat(stream.fileno())
        if _snapshot_identity(after) != _snapshot_identity(opened) or len(data) != opened.st_size:
            _fail("DOCUMENT_CHANGED")
    except OSError:
        _fail("LOCAL_FILE_UNAVAILABLE")
    return data


def _snapshot_identity(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


class _FixedErrorParser(argparse.ArgumentParser):
    def error(self, _message):
        _fail("INVALID_CLI_ARGUMENTS")


def main(argv=None):
    parser = _FixedErrorParser(
        description="DESK_REVIEW_ONLY: aggregate inventory of one local OpenAPI JSON document.")
    parser.add_argument("source", help="explicit local regular JSON file")
    try:
        args = parser.parse_args(argv)
        result = inspect_document(read_local_document(args.source))
    except InventoryError as error:
        result = {"format": FORMAT, "mode": MODE, "execution": EXECUTION,
                  "error": str(error), "execution_compatibility": "NOT_EVALUATED",
                  "security_detection": "NOT_MEASURED"}
        print(json.dumps(result, ensure_ascii=True, indent=2, sort_keys=True))
        return 2
    print(json.dumps(result, ensure_ascii=True, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
