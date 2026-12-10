"""P3 Demo private state and Windows current-user credential storage."""
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import re
import tempfile

KEY_VARIABLES = {"deepseek": "DEEPSEEK_API_KEY", "compatible": "P3_COMPAT_API_KEY"}
KEY_LIKE = re.compile(r"(?i)(?:sk-|api[-_]?key[-_])[a-z0-9_-]{16,}")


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
        # DEMO-4 environment credentials remain an explicit opt-in, bound to the approved URL.
        if os.environ.get("P3_AI_ENABLE_REAL") == "1":
            try:
                approved_url = normalize_url(os.environ.get("P3_AI_ALLOWED_BASE_URL", ""))
            except ValueError:
                return "missing", None
            if base_url and approved_url == base_url:
                key = os.environ.get(KEY_VARIABLES[provider], "").strip()
                if key_valid(key):
                    return "environment", key
        return "missing", None

    def contains_secret(self, value):
        if KEY_LIKE.search(value):
            return True
        for provider, variable in KEY_VARIABLES.items():
            _, payload = self.stored_key(provider)
            if payload and payload["key"] in value:
                return True
            if os.environ.get("P3_AI_ENABLE_REAL") == "1":
                key = os.environ.get(variable, "")
                if key_valid(key) and key in value:
                    return True
        return False
