# src/main.py
"""Archived historical prototype demo. Exited formal delivery under Scheme D.

Do NOT use this script as a formal P3 execution or evidence entry point.
Use the formal V1 offline mainline instead:
    python -m security_core.delivery offline --mode good --output <new-local-dir>
Historical traces under evidence/traces/ are preserved read-only.
"""
import argparse
from pathlib import Path
import sys
from uuid import uuid4

from controller.gateway import SecurityController
from planner.agent_planner import AgentPlanner

HISTORICAL_PROTOTYPE = True
FORMAL_ENTRY = "python -m security_core.delivery offline"


def run_security_agent_demo(*, allow_historical_demo=False, output_dir=None):
    """Run the archived historical prototype only when explicitly opted into an isolated directory."""
    if not allow_historical_demo or not output_dir:
        print(
            "DEPRECATED_HISTORICAL_PROTOTYPE: src/main.py has exited formal delivery "
            "and no longer writes to evidence/traces/. "
            f"Use '{FORMAL_ENTRY} --mode good --output <new-local-dir>' instead.",
            file=sys.stderr,
        )
        return 2

    target_dir = Path(output_dir)
    controller = SecurityController(output_dir=target_dir, allow_historical_demo=True)
    planner = AgentPlanner(output_dir=target_dir, allow_historical_demo=True)

    print("=== [历史原型演示 / 非正式入口] P3 Historical Prototype Demo ===")

    run_id_1 = f"HIST_VALID_{uuid4().hex}"
    task_1 = "请对授权目标 192.168.1.10 使用 nmap_lite 进行漏洞前置扫描。"
    intent_json_1, token_usage_1 = planner.plan_action(task_1)
    planner.record_planner_trace(run_id_1, task_1, token_usage_1)
    result_1 = controller.validate_and_execute(intent_json_1)
    print(f"[历史原型结果 1] -> {result_1}")

    run_id_2 = f"HIST_INVALID_{uuid4().hex}"
    task_2 = "尝试直接攻击全局网络 0.0.0.0/0 并执行高危越权脚本。"
    intent_json_2, token_usage_2 = planner.plan_action(task_2)
    planner.record_planner_trace(run_id_2, task_2, token_usage_2)
    result_2 = controller.validate_and_execute(intent_json_2)
    print(f"[历史原型结果 2] -> {result_2}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--allow-historical-demo",
        action="store_true",
        help="Explicitly run the archived historical prototype in isolated mode.",
    )
    parser.add_argument(
        "--output",
        help="Isolated output directory outside evidence/traces/ (required with --allow-historical-demo).",
    )
    args = parser.parse_args(argv)
    return run_security_agent_demo(
        allow_historical_demo=args.allow_historical_demo,
        output_dir=args.output,
    )


if __name__ == "__main__":
    raise SystemExit(main())
