"""Run from any directory. No installation, service credentials or remote targets."""
import argparse
from contextlib import ExitStack
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
GROUPS = ("core", "web", "links", "browser")
REQUIRED_TEST_PREFIXES = {
    "core": (
        "test_ir09a_business_evaluation.CalibrationAndWebCompatibilityTests.",
        "test_ir09a_business_evaluation.DynamicAndProcessRuleRemediationTests.",
        "test_ir09a_business_evaluation.SixBusinessScenariosAcceptanceTests.",
        "test_ir08a_evidence_verification.CorePendingAcceptanceCriteria.",
        "test_ir07_architecture_convergence.",
        "test_evaluator.",
        "test_offline_summary.",
        "test_contract_driven.ContractDrivenTests.",
    ),
    "web": (
        "test_business_acceptance.BusinessAcceptanceWebTests.",
        "test_integration.WebIntegrationTests.",
        "ir07b.regression.Normal.",
        "ir07b.regression.Defects.",
        "ir07b.regression.Integration.",
        "ir07_web_pending_criteria.WebPendingAcceptanceCriteria.",
        "test_contract_review.ContractReviewWebTests.",
        "test_contract_workbench.ContractWorkbenchTests.",
        "test_teaching_demo.TeachingDemoTests.",
    ),
}


def cases(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from cases(item)
        else:
            yield item.id()


def _sqlite_path_allowed(raw_path, allowed_root_raw):
    raw = os.fsdecode(raw_path)
    if not raw or raw == ":memory:" or raw.lower().startswith("file:"):
        return False
    try:
        allowed_root = Path(allowed_root_raw).resolve(strict=True)
        database_path = Path(raw).resolve(strict=False)
    except OSError:
        return False
    return allowed_root in database_path.parents


def python_tests(group):
    # Install guards before application imports and discovery.
    web = group == "web"
    root = WEB if web else ROOT
    sys.path[:0] = [str(root), str(ROOT/"src")]

    def guard(event, args):
        if event == "sqlite3.connect":
            if not _sqlite_path_allowed(args[0], os.environ["LOCALAPPDATA"]):
                raise RuntimeError("unexpected SQLite path")
        if event.startswith("socket.") and event != "socket.__new__":
            if web and event in ("socket.bind","socket.connect") and args[1][0] == "127.0.0.1":
                frame = sys._getframe(1)
                while frame:
                    if frame.f_globals.get("__name__") == "socket" and frame.f_code.co_name.endswith("socketpair"):
                        return
                    frame = frame.f_back
            raise RuntimeError(event)
        if event in ("subprocess.Popen", "os.system"):
            raise RuntimeError(event)

    sys.addaudithook(guard)
    with ExitStack() as stack:
        if web:
            # Use the Python branch of the original dual-mode IR-07 test.
            # Full JS execution is mandatory in the separate browser group.
            os.environ["STA_WEB_PYTHON_ONLY"] = "1"
            from model_clients import CompatibleChatClient
            stack.enter_context(patch.object(CompatibleChatClient, "evaluate",
                                              side_effect=AssertionError("real model disabled")))
        suite = unittest.defaultTestLoader.discover(str(root/"tests"))
        ids = list(cases(suite))
        print(group, "discovered", len(ids), "unique", len(set(ids)), flush=True)
        for error in unittest.defaultTestLoader.errors:
            print(error, file=sys.stderr)
        minimum = 31 if web else 686
        if len(ids) < minimum or len(ids) != len(set(ids)):
            raise RuntimeError(f"{group} incomplete or duplicate discovery, expected at least {minimum}")
        missing_groups = [
            prefix for prefix in REQUIRED_TEST_PREFIXES[group]
            if not any(tid.startswith(prefix) for tid in ids)
        ]
        if missing_groups:
            raise RuntimeError(f"{group} missing required test groups: {', '.join(missing_groups)}")
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        if not result.wasSuccessful() or result.skipped or result.expectedFailures or result.testsRun != len(ids):
            raise RuntimeError(f"{group} incomplete or failing")


def find_chrome():
    configured = os.getenv("CHROME_PATH")
    if configured:
        candidate = Path(configured)
        return candidate.resolve() if candidate.is_file() else None
    for command in ("google-chrome", "chromium", "chromium-browser", "chrome"):
        found = shutil.which(command)
        if found:
            return Path(found).resolve()
    fallbacks = (
        Path("C:/Program Files/Google/Chrome/Application/chrome.exe"),
        Path("C:/Program Files (x86)/Google/Chrome/Application/chrome.exe"),
        Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
        Path("/usr/bin/google-chrome"),
        Path("/usr/bin/chromium"),
        Path("/usr/bin/chromium-browser"),
    )
    for candidate in fallbacks:
        if candidate.is_file():
            return candidate.resolve()
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", choices=(*GROUPS, "all"), default="all", nargs="?")
    group = parser.parse_args().group
    os.chdir(ROOT)
    if not __debug__:
        raise RuntimeError("do not use optimized Python for verification")
    for name in ("DEEPSEEK_API_KEY","STA_COMPAT_API_KEY","P3_COMPAT_API_KEY","STA_AI_ENABLE_REAL","P3_AI_ENABLE_REAL","STA_AI_ALLOWED_BASE_URL","P3_AI_ALLOWED_BASE_URL"):
        os.environ.pop(name,None)
    python = [sys.executable, "-I", "-B", "-X", "utf8"]
    with tempfile.TemporaryDirectory() as directory:
        for name in ("LOCALAPPDATA","TMP","TEMP","TMPDIR"):
            os.environ[name] = directory
        tempfile.tempdir = directory
        if group == "all":
            for name in GROUPS:
                subprocess.run([*python, str(Path(__file__).resolve()), name], check=True)
        elif group == "links":
            subprocess.run([*python,"tools/check_doc_links.py","--all"], check=True)
        elif group == "browser":
            node = shutil.which("node")
            if not node:
                raise RuntimeError("Node unavailable. Browser verification NOT RUN")
            chrome = find_chrome()
            if chrome is None:
                raise RuntimeError("Chrome unavailable. Set CHROME_PATH. Browser verification NOT RUN")
            os.environ["CHROME_PATH"] = str(chrome)
            os.environ["STA_PYTHON"] = sys.executable
            os.environ.pop("P3_PYTHON", None)
            for mode in ("normal","defects","integration","live"):
                subprocess.run([node,"web/ir07b/exports.cjs",mode], check=True)
            subprocess.run([node,"web/ir07b/offline.cjs"], check=True)
            subprocess.run([node,"web/ir07b/workbench.cjs"], check=True)
            subprocess.run([node,"web/ir07b/stage3_preview.cjs"], check=True)
        else:
            python_tests(group)
    print("PASS",group)


if __name__ == "__main__":
    main()
