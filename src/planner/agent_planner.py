# src/planner/agent_planner.py
"""Archived historical prototype mock planner. Exited formal delivery under Scheme D.

LLM is not part of the formal offline core execution chain; historical token
counts here are character-formula estimates, not measured provider usage.
"""
import json
from pathlib import Path
import time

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


class AgentPlanner:
    """Archived historical prototype mock planner (exited formal delivery)."""

    def __init__(self, model_name: str = "gpt-4-security-mock", *, output_dir=None, allow_historical_demo=False):
        self.model_name = model_name
        self.allow_historical_demo = bool(allow_historical_demo)
        self.output_dir = _validated_isolated_dir(output_dir) if self.allow_historical_demo else None

    def _require_opt_in(self):
        if not self.allow_historical_demo or self.output_dir is None:
            raise RuntimeError(
                "HISTORICAL_PROTOTYPE_ARCHIVED: src/planner/agent_planner.py has exited formal delivery. "
                f"Use '{FORMAL_ENTRY}' instead."
            )

    def plan_action(self, task_description: str):
        """Generate a synthetic mock intent and explicitly labelled formula estimate."""
        self._require_opt_in()
        if "扫描" in task_description or "192.168.1.10" in task_description:
            intent = {
                "action": "scan",
                "target": "192.168.1.10",
                "tool": "nmap_lite",
            }
        else:
            intent = {
                "action": "exploit",
                "target": "0.0.0.0/0",
                "tool": "unauthorized_sql_map",
            }

        intent_json = json.dumps(intent, ensure_ascii=False)
        token_usage = {
            "model": self.model_name,
            "provenance": "HISTORICAL_PROTOTYPE_MOCK",
            "actual_llm_call": False,
            "usage_source": "CHARACTER_FORMULA_ESTIMATE_NOT_MEASURED",
            "input_tokens": len(task_description) * 2 + 45,
            "output_tokens": len(intent_json) * 2 + 15,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        return intent_json, token_usage

    def record_planner_trace(self, run_id: str, task_description: str, token_usage: dict):
        """Write exclusively into an explicit isolated directory; never overwrites existing files."""
        self._require_opt_in()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        trace_path = self.output_dir / f"{run_id}_planner.json"
        trace_data = {
            "run_id": run_id,
            "provenance": "HISTORICAL_PROTOTYPE_MOCK",
            "actual_llm_call": False,
            "task_description": task_description,
            "token_usage": token_usage,
        }
        with trace_path.open("x", encoding="utf-8") as f:
            json.dump(trace_data, f, indent=2, ensure_ascii=False)
