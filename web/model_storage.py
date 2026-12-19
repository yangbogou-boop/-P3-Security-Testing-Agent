"""Security Testing Agent private state and Windows current-user credential storage."""
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import re
import tempfile

# Unified new prefix is STA_*; legacy P3_* names are read-only fallback aliases.
KEY_VARIABLES = {"deepseek": ("DEEPSEEK_API_KEY",), "compatible": ("STA_COMPAT_API_KEY", "P3_COMPAT_API_KEY")}
ENV_AI_ENABLE_REAL = ("STA_AI_ENABLE_REAL", "P3_AI_ENABLE_REAL")
ENV_AI_ALLOWED_BASE_URL = ("STA_AI_ALLOWED_BASE_URL", "P3_AI_ALLOWED_BASE_URL")
KEY_LIKE = re.compile(r"(?i)(?:sk-|api[-_]?key[-_])[a-z0-9_-]{16,}")


def resolve_env(primary, legacy=None, *, default=None, environ=None):
    """Resolve a unified STA_* variable with optional legacy P3_* fallback.

    Returns (value, conflict).
    - Only primary set -> (primary_value, False)
    - Only legacy set -> (legacy_value, False)
    - Both set and equal -> (primary_value, False)
    - Both set and different -> (None, True)  # conservative deny
    - Neither set -> (default, False)
    """
    env = os.environ if environ is None else environ
    has_primary = primary in env
    has_legacy = legacy is not None and legacy in env
    if has_primary and has_legacy:
        if env[primary] == env[legacy]:
            return env[primary], False
        return None, True
    if has_primary:
        return env[primary], False
    if has_legacy:
        return env[legacy], False
    return default, False


def _resolve_pair(names, *, default=None):
    if len(names) == 1:
        return os.environ.get(names[0], default), False
    return resolve_env(names[0], names[1], default=default)


def state_root():
    folder = os.environ.get("LOCALAPPDATA")
    return Path(folder) / "P3-Agent-Web" if folder else Path.home() / ".p3-agent-web"


def read_small(path, limit):
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Stored record exceeds its size limit.")
    return data


def write_private(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".p3-")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


class Blob(ctypes.Structure):
    _fields_ = [("length", wintypes.DWORD), ("data", ctypes.c_void_p)]


def dpapi(data, provider, decrypt=False):
    if os.name != "nt":
        raise OSError("Windows DPAPI is unavailable.")
    win = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    pointer = ctypes.POINTER(Blob)
    flags = 1  # CRYPTPROTECT_UI_FORBIDDEN. Use the default current-user scope.
    protect = win.CryptProtectData
    unprotect = win.CryptUnprotectData
    protect.argtypes = [pointer, wintypes.LPCWSTR, pointer, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, pointer]
    unprotect.argtypes = [pointer, ctypes.c_void_p, pointer, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, pointer]
    protect.restype = unprotect.restype = wintypes.BOOL
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    kernel.LocalFree.restype = ctypes.c_void_p
    data_buffer = ctypes.create_string_buffer(data)
    entropy = ctypes.create_string_buffer(("P3-Agent-Demo/key/v1/" + provider).encode("ascii"))
    source = Blob(len(data), ctypes.addressof(data_buffer))
    purpose = Blob(len(entropy.raw) - 1, ctypes.addressof(entropy))
    output = Blob()
    try:
        call = unprotect if decrypt else protect
        if not call(ctypes.byref(source), None, ctypes.byref(purpose), None, None, flags, ctypes.byref(output)):
            raise ctypes.WinError(ctypes.get_last_error())
        return ctypes.string_at(output.data, output.length)
    finally:
        ctypes.memset(source.data, 0, source.length)
        if output.data:
            ctypes.memset(output.data, 0, output.length)
            kernel.LocalFree(output.data)


def key_valid(value):
    return isinstance(value, str) and 8 <= len(value) <= 1024 and all(33 <= ord(c) <= 126 for c in value)


class DemoState:
    def __init__(self, directory=None):
        self.directory = state_root() if directory is None else Path(directory)

    def read_settings(self):
        return json.loads(read_small(self.directory / "model-settings.json", 8192))

    def write_settings(self, settings):
        data = json.dumps(settings, ensure_ascii=False, indent=2).encode("utf-8")
        write_private(self.directory / "model-settings.json", data)

    def _path(self, provider):
        if provider not in KEY_VARIABLES:
            raise ValueError("Unsupported provider.")
        return self.directory / (provider + ".dpapi")

    def save_key(self, provider, base_url, key):
        if not key_valid(key):
            raise ValueError("Use a nonempty API Key without spaces.")
        payload = json.dumps({"version": 1, "base_url": base_url, "key": key}).encode("utf-8")
        write_private(self._path(provider), dpapi(payload, provider))

    def clear_key(self, provider):
        self._path(provider).unlink(missing_ok=True)

    def stored_key(self, provider):
        try:
            content = read_small(self._path(provider), 16384)
        except FileNotFoundError:
            return "missing", None
        except (OSError, ValueError):
            return "unreadable", None
        try:
            value = json.loads(dpapi(content, provider, decrypt=True))
            if type(value) is dict and value.get("version") == 1 and isinstance(value.get("base_url"), str) and key_valid(value.get("key")):
                return "protected", value
        except (OSError, ValueError):
            pass
        return "unreadable", None

    def credential(self, provider, base_url, normalize_url):
        status, saved = self.stored_key(provider)
        if saved:
            if saved["base_url"] == base_url:
                return status, saved["key"]
            return "address_mismatch", None
        if status == "unreadable":
            return status, None
        # Environment credentials remain an explicit opt-in, bound to the approved URL.
        # Conflict between STA_* and legacy P3_* conservatively denies real access.
        enable_val, enable_conflict = _resolve_pair(ENV_AI_ENABLE_REAL)
        url_val, url_conflict = _resolve_pair(ENV_AI_ALLOWED_BASE_URL, default="")
        if enable_conflict or url_conflict:
            return "missing", None
        if enable_val == "1":
            try:
                approved_url = normalize_url(url_val or "")
            except ValueError:
                return "missing", None
            if base_url and approved_url == base_url:
                raw_key, key_conflict = _resolve_pair(KEY_VARIABLES[provider], default="")
                if key_conflict:
                    return "missing", None
                key = (raw_key or "").strip()
                if key_valid(key):
                    return "environment", key
        return "missing", None

    def contains_secret(self, value):
        if KEY_LIKE.search(value):
            return True
        enable_val, enable_conflict = _resolve_pair(ENV_AI_ENABLE_REAL)
        for provider, variables in KEY_VARIABLES.items():
            _, payload = self.stored_key(provider)
            if payload and payload["key"] in value:
                return True
            if not enable_conflict and enable_val == "1":
                for variable in variables:
                    key = os.environ.get(variable, "")
                    if key_valid(key) and key in value:
                        return True
        return False
