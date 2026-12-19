"""Private control pipe for exports.cjs live. All application traffic uses HTTP."""
import _thread
from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import runpy
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time


HERE = Path(__file__).resolve()
WEB = HERE.parents[1]


def serve(port):
    # Use the product launcher and its own signal handling, with a parent-owned stdin.
    root = Path(os.environ["LOCALAPPDATA"]).resolve()
    if not (root/".p3-disposable").is_file():
        raise RuntimeError("requires a disposable test directory")

    def restrict(event, args):
        if event == "sqlite3.connect" and root not in Path(os.fsdecode(args[0])).resolve().parents:
            raise RuntimeError("non-test database")
        if event in ("socket.bind", "socket.connect") and args[1][0] != "127.0.0.1":
            raise RuntimeError("loopback only")
        if event == "socket.getaddrinfo" and args[0] != "127.0.0.1":
            raise RuntimeError("no external resolution")

    def shutdown():
        sys.stdin.readline()
        _thread.interrupt_main()

    sys.addaudithook(restrict)
    sys.path.insert(0, str(WEB))
    sys.argv = ["start_demo.py", "--port", str(port)]
    threading.Thread(target=shutdown, daemon=True).start()
    try:
        runpy.run_path(str(WEB/"start_demo.py"), run_name="__main__")
    except KeyboardInterrupt:
        pass


@contextmanager
def running(port, directory):
    import httpx
    env = {k:v for k,v in os.environ.items()
           if k.upper() in {"SYSTEMROOT","PATH","WINDIR","COMSPEC","SYSTEMDRIVE"}}
    env.update(TEMP=directory, TMP=directory, TMPDIR=directory, LOCALAPPDATA=directory,
               HOME=directory, USERPROFILE=directory)
    command = [sys.executable, "-I", "-B", "-X", "utf8", str(HERE), str(port)]
    origin = f"http://127.0.0.1:{port}"
    with subprocess.Popen(command, cwd=WEB, env=env, stdin=subprocess.PIPE, stdout=sys.stderr) as proc:
        try:
            with httpx.Client(base_url=origin, trust_env=False) as client:
                for _ in range(150):
                    if proc.poll() is not None:
                        raise RuntimeError("launcher exited")
                    try:
                        status = client.get("/api/status").raise_for_status().json()
                        break
                    except httpx.ConnectError:
                        time.sleep(.1)
                else:
                    raise TimeoutError("localhost startup")
                assert status["settings"]["mode"] == "mock" and not status["api_key_configured"]
                assert not status["history"] and client.get("/").status_code == 200
                client.headers.update({"Origin":origin, "X-P3-Session":status["session"]})
                yield client
        finally:
            proc.stdin.close()
            try:
                proc.wait(12)
            except subprocess.TimeoutExpired:
                proc.terminate()
                proc.wait(5)
                raise
            if proc.returncode:
                raise RuntimeError(f"launcher exit {proc.returncode}")
            with socket.socket() as probe:
                assert probe.connect_ex(("127.0.0.1",port)) != 0, "listener still active"
            print("released", port, file=sys.stderr)


def driver():
    sys.path.insert(0, str(HERE.parent))
    import regression as t
    with socket.socket() as probe:
        probe.bind(("127.0.0.1",0))
        port = probe.getsockname()[1]
    with tempfile.TemporaryDirectory() as directory:
        (Path(directory)/".p3-disposable").touch(exist_ok=False)
        db = Path(directory)/"P3-Agent-Web"/"evaluation-tasks.sqlite3"
        assert not db.exists()
        for phase in ("create","reopen"):
            with running(port,directory) as client:
                def post(route, **body):
                    return client.post("/api/"+route,json=body).raise_for_status().json()

                if phase == "create":
                    obj = post("registry/object",name="IR07 Object",version="v17",type="teaching")["id"]
                    tid = post("registry/task",object_id=obj,name="Alpha",scope="functional",
                               run_id=t.RID,files=t.files(t.MATERIAL))["id"]
                    bad = t.fixture()
                    bad["packet"]["recorded_facts"]["state"] = "FAILED"
                    assert client.post("/api/prepare",json=dict(bad,review_id=tid)).status_code == 422
                    draft = post("prepare",**t.fixture(),review_id=tid)
                    assert draft["requires_confirmation"] is False
                    answer = post("run",grant=draft["grant"],confirmed=False)
                    assert answer["analysis"]["findings"] == t.FINDINGS and db.is_file()
                    print(json.dumps([tid,obj,port]),flush=True)
                else:
                    view = client.get("/api/registry/task/"+tid).raise_for_status().json()
                    analysis, = view["analyses"]
                    assert analysis["verified_binding"] and analysis["result"] == answer["analysis"]
                    print("true",flush=True)
                for line in sys.stdin:
                    command = json.loads(line)
                    if command == "restart" and phase == "create":
                        break
                    if command == "change" and phase == "reopen":
                        with closing(sqlite3.connect(db)) as cx:
                            with cx:
                                changed = cx.execute("UPDATE materials SET body=? WHERE task_id=? AND body=?",
                                                     (b"replacement",tid,t.MATERIAL["acceptance"]))
                                assert changed.rowcount == 1
                        print("true",flush=True)
                    elif command == "unsupported" and phase == "reopen":
                        # Register the raw attachment through the real API. A valid file
                        # association alone cannot authorize its reported PASS.
                        from base64 import b64encode
                        sys.path.insert(0, str(WEB.parent/"src"))
                        from security_core.evaluator import evaluate_all
                        other = min((WEB.parent/"evidence/course_ch04/strategy_history_36/runs").glob("run_*"))
                        claim = evaluate_all(other)["rule_results"][1]
                        assert claim["status"] == "PASS"
                        claim["evaluator_version"] = "99.9"
                        uploads = t.files(t.MATERIAL)
                        for name in ("report.json","manifest.json","events.jsonl"):
                            uploads.append(dict(kind="run_"+name.split(".")[0], name=name,
                                                data=b64encode((other/name).read_bytes()).decode()))
                        uploads.append(dict(kind="evaluation",name="claim.json",
                                            data=b64encode(json.dumps(claim).encode()).decode()))
                        bad_task = post("registry/task",object_id=obj,name="Unsupported",scope="functional",
                                        run_id=other.name,files=uploads)
                        print(json.dumps([bad_task["id"],other.name]), flush=True)
                    elif isinstance(command,dict):
                        print(json.dumps(post("prepare",**command,review_id=tid)["requires_confirmation"]),flush=True)
                    else:
                        raise ValueError("unknown test command")
                else:
                    break
    assert not Path(directory).exists()
    print("temporary data removed", file=sys.stderr)


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Assertions required")
    if len(sys.argv) == 1:
        driver()
    else:
        serve(int(sys.argv[1]))
