"""Windows-friendly localhost launcher; use --setup to create the analysis environment."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import warnings
import webbrowser
from getpass import GetPassWarning, getpass

ROOT = Path(__file__).resolve().parent
_DLLS = None
if os.name == "nt":
    conda_dlls = Path(sys.base_prefix) / "Library" / "bin"
    if conda_dlls.is_dir():
        _DLLS = os.add_dll_directory(str(conda_dlls))


def main():
    parser = argparse.ArgumentParser(description="P3 local evidence viewer")
    parser.add_argument("--setup", action="store_true", help="Create .venv and install the pinned dependencies")
    parser.add_argument("--port", default=8765, type=int)
    parser.add_argument("--open", action="store_true", help="Open the local page after startup")
    keys = parser.add_mutually_exclusive_group()
    keys.add_argument("--set-key", choices=("deepseek", "compatible"))
    keys.add_argument("--clear-key", choices=("deepseek", "compatible"))
    parser.add_argument("--base-url", help="Approved base URL for --set-key")
    args = parser.parse_args()
    if args.set_key or args.clear_key:
        if args.setup or args.open or (args.clear_key and args.base_url):
            parser.error("Use the credential command by itself.")
        from model_storage import DemoState
        state = DemoState()
        if args.clear_key:
            try:
                state.clear_key(args.clear_key)
            except OSError:
                parser.exit(1, "Could not remove the local credential.\n")
            print("Local credential cleared. Use the app status refresh. Environment credentials are unchanged.")
            return
        from model_clients import DEEPSEEK_BASE, normalize_url
        try:
            fallback = DEEPSEEK_BASE if args.set_key == "deepseek" else ""
            base = normalize_url(args.base_url or fallback)
            if args.set_key == "deepseek" and base not in (DEEPSEEK_BASE, DEEPSEEK_BASE+"/v1"):
                raise ValueError()
        except ValueError:
            parser.exit(1, "Provide the approved HTTPS Base URL for this provider.\n")
        if state.contains_secret(base):
            parser.exit(1, "The Base URL must not contain a credential.\n")
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", GetPassWarning)
                key = getpass("API Key for " + base + " (hidden): ").strip()
            state.save_key(args.set_key, base, key)
        except (GetPassWarning, EOFError, KeyboardInterrupt):
            parser.exit(1, "\nA secure interactive terminal is required. Credential was not saved.\n")
        except (OSError, ValueError):
            parser.exit(1, "Could not protect and save the credential for this Windows user.\n")
        print("Credential saved for this provider and Base URL. Use the app status refresh.")
        return
    if args.base_url:
        parser.error("--base-url requires --set-key")
    if args.setup:
        venv = ROOT / ".venv"
        subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
        launcher = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        bootstrap = (
            "import os,runpy,sys,pathlib;"
            "p=pathlib.Path(sys.base_prefix)/'Library'/'bin';"
            "dll=os.add_dll_directory(str(p)) if os.name=='nt' and p.is_dir() else None;"
            "req=sys.argv[1];sys.argv=['pip','install','--isolated','--index-url','https://pypi.org/simple','--disable-pip-version-check','--retries','1','--timeout','15','-r',req];"
            "runpy.run_module('pip',run_name='__main__')"
        )
        subprocess.run([str(launcher), "-c", bootstrap, str(ROOT / "requirements.txt")], check=True)
        return
    if not 1024 <= args.port <= 65535:
        parser.error("port must be between 1024 and 65535")
    try:
        import uvicorn
        from local_app import create_app
    except ImportError:
        parser.exit(1, "Run setup and use the virtual environment's Python to start this application.\n")
    server = uvicorn.Server(uvicorn.Config(create_app(args.port), host="127.0.0.1", port=args.port,
                                          access_log=False, log_level="info", server_header=False,
                                          proxy_headers=False))
    if args.open:
        def open_when_ready():
            deadline = time.monotonic() + 15
            while not server.started and not server.should_exit and time.monotonic() < deadline:
                time.sleep(0.1)
            if server.started:
                webbrowser.open(f"http://127.0.0.1:{args.port}/")
        threading.Thread(target=open_when_ready, daemon=True).start()
    server.run()


if __name__ == "__main__":
    main()
