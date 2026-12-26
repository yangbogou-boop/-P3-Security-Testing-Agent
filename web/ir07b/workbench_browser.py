"""Browser driver for the normal memory-only workbench UI.

Reuse the repository's disposable localhost viewer launcher. This serves the
Web page, never starts a Stage-3 lab service or any external target.
"""
import json
from pathlib import Path
import socket
import sys
import tempfile

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))
from live import running


def main():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    with tempfile.TemporaryDirectory(prefix="sta-workbench-browser-") as directory:
        (Path(directory)/".p3-disposable").touch(exist_ok=False)
        with running(port, directory) as client:
            initial = client.get("/api/registry").raise_for_status().json()
            print(json.dumps({"port": port}), flush=True)
            command = sys.stdin.readline().strip()
            if command == "check":
                assert client.get("/api/registry").raise_for_status().json() == initial
                summary = client.get("/api/contract-workbench").raise_for_status().json()
                assert len(summary["runs"]) == 2
                print("true", flush=True)
                sys.stdin.readline()
    print("workbench disposable state removed", file=sys.stderr)


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Assertions required")
    main()
