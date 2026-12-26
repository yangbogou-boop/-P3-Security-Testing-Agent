"""CLI for the self-owned fixture, not a user-selectable target scanner."""
import argparse
import json
from .lab import SCENARIOS
from .evidence import run, verify_run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    execute = commands.add_parser("selftest", help="start, check, stop fixture(s); create fresh evidence")
    execute.add_argument("--scenario", choices=("all",) + SCENARIOS, default="all")
    execute.add_argument("--output", required=True, help="new directory whose parent already exists")
    verify = commands.add_parser("verify", help="verify an existing scenario's bytes and oracle, without HTTP")
    verify.add_argument("directory")
    args = parser.parse_args()
    if args.command == "selftest":
        result = run(args.output, args.scenario)
        ok = all(item["status"] == "FIXTURE_CONFORMS" for item in result["scenario_results"])
    else:
        result = verify_run(args.directory)
        ok = result["status"] == "FIXTURE_CONFORMS"
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
