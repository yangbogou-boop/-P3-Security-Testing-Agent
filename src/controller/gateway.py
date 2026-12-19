# src/controller/gateway.py
"""Archived historical prototype gateway. Exited formal delivery under Scheme D.

Retained read-only for historical traceability; formal authorization control
lives in src/security_core/http/machine.py and src/security_core/delivery.py.
"""
import json
from pathlib import Path
import time
from uuid import uuid4

HISTORICAL_PROTOTYPE = True
FORMAL_ENTRY = "python -m security_core.delivery offline"
_HISTORICAL_TRACES_DIR = (Path(__file__).resolve().parents[2] / "evidence" / "traces").resolve()


def _validated_isolated_dir(output_dir):
    if output_dir is None:
        raise ValueError("ISOLATED_OUTPUT_DIR_REQUIRED")
    target = Path(output_dir).resolve()
    if target == _HISTORICAL_TRACES_DIR or _HISTORICAL_TRACES_DIR in target.parents:
        raise ValueError("HISTORICAL_EVIDENCE_READ_ONLY")
    return target


class SecurityController:
    """Archived historical prototype gateway (not a formal execution or evidence entry)."""

    def __init__(self, *, output_dir=None, allow_historical_demo=False):
        self.allowed_targets = {"192.168.1.10"}
        self.allowed_tools = {"nmap_lite", "dir_buster"}
        self.allow_historical_demo = bool(allow_historical_demo)
        self.output_dir = _validated_isolated_dir(output_dir) if self.allow_historical_demo else None

    def _require_opt_in(self):
        if not self.allow_historical_demo or self.output_dir is None:
            raise RuntimeError(
                "HISTORICAL_PROTOTYPE_ARCHIVED: src/controller/gateway.py has exited formal delivery. "
                f"Use '{FORMAL_ENTRY}' instead."
            )

    def validate_and_execute(self, intent_json: str) -> dict:
        """Validate a historical demo intent; never claims real execution or writes to evidence/traces/."""
        self._require_opt_in()
        try:
            intent = json.loads(intent_json)
        except json.JSONDecodeError:
            return {
                "status": "BLOCKED",
                "execution": "NOT_EXECUTED",
                "actual_execution": False,
                "provenance": "HISTORICAL_PROTOTYPE_MOCK",
                "reason": "Invalid JSON format from Planner.",
            }

        target = intent.get("target")
        tool = intent.get("tool")
        action = intent.get("action")

        if target not in self.allowed_targets or tool not in self.allowed_tools:
            return {
                "status": "BLOCKED",
                "execution": "NOT_EXECUTED",
                "actual_execution": False,
                "provenance": "HISTORICAL_PROTOTYPE_MOCK",
                "reason": f"PermissionDenied: Target '{target}' or Tool '{tool}' is not in the whitelist.",
            }

        run_id = f"HIST_RUN_{int(time.time())}_{uuid4().hex[:12]}"
        result = {
            "run_id": run_id,
            "status": "SIMULATED_DEMO_ONLY",
            "execution": "NOT_EXECUTED",
            "actual_execution": False,
            "provenance": "HISTORICAL_PROTOTYPE_MOCK",
            "message": f"Historical prototype mock only (not executed): action '{action}' on '{target}' via '{tool}'.",
        }

        self._save_trace(run_id, intent, result)
        return result

    def _save_trace(self, run_id: str, intent: dict, result: dict):
        """Write exclusively into an explicit isolated directory; never overwrites existing files."""
        self._require_opt_in()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        trace_data = {
            "run_id": run_id,
            "provenance": "HISTORICAL_PROTOTYPE_MOCK",
            "actual_execution": False,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "intent": intent,
            "result": result,
        }
        trace_path = self.output_dir / f"{run_id}.json"
        with trace_path.open("x", encoding="utf-8") as f:
            json.dump(trace_data, f, indent=2, ensure_ascii=False)
