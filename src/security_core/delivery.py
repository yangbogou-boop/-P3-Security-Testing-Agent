"""Offline delivery CLI (Scheme D: V1 formal offline mainline, no LLM, no live network).

Entry classification:
- Formal offline mainline: `offline` (V1 SimulationRun, Fixed engineering default, read-only summary).
- Read-only inspection / governance: `verify`, `validate`, `network-plan`, `supervisor-plan`,
  `integration-status`, `authorization-preflight`, `evidence-check`.
- Research / experiment comparison: `simulate`, `compare` (Dynamic retained for research only).
Independent read-only evaluation uses `python -m security_core.evaluator`.
Only explicit contract-live-lab activates a self-owned loopback teaching fixture;
no command accepts an arbitrary live target or enables an LLM service.
"""
import argparse
import json
from pathlib import Path

from .evidence_verification import verify_run_evidence
from .experiments import run_scenario, compare_strategies, MODES, STRATEGIES, FAULTS
from .http.audit import verify_run
from .http.contract import HttpConfig
from .http.contract import strict_json
from .preflight import authorization_preflight
from .acceptance import acceptance_plan
from .coordination import check_sidecar
import time


def integration_plan():
    return dict(network_status='PENDING_AUTHORIZATION', cases=[
        dict(case=name, status='PENDING_AUTHORIZATION') for name in (
            'GOOD_PAIRED_CONTROLS','AUTH_DISCLOSURE','BOLA_DISCLOSURE','RBAC_DISCLOSURE',
            'CONNECTION_FAILURE','UNEXPECTED_STATUS','INVALID_JSON','TRUNCATION',
            'TIMEOUT','REVOKE_CONNECT','REVOKE_FIRST_SEND','REVOKE_PARTIAL_SEND',
            'LATE_RESPONSE','AUDIT_FAILURE')],
        required=['Verified target-owner/delegate permission','Teacher catalog record',
                  'Exact version/scope binding','Trusted fixture supervisor'])


class SafeParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, 'INVALID_ARGUMENTS: use --help; input values are not echoed.\n')


def _command_failed(result):
    if not isinstance(result, dict):
        return True
    integ = result.get('integrity')
    if isinstance(integ, str):
        if integ != 'VERIFIED' or result.get('appended_bytes', 0) != 0:
            return True
        if 'consistency' in result and result.get('consistency') != 'CONSISTENT':
            return True
    elif isinstance(integ, dict):
        if (integ.get('integrity') != 'VERIFIED'
                or integ.get('appended_bytes', 0) != 0
                or ('consistency' in integ and integ.get('consistency') != 'CONSISTENT')):
            return True
    rep = result.get('report')
    if isinstance(rep, dict):
        if rep.get('audit_gap') or rep.get('state') == 'STOPPED':
            return True
    return False


def main(argv=None):
    parser=SafeParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True,parser_class=SafeParser)
    sim=sub.add_parser('simulate', help='[Research] Run V1 synthetic simulation with selectable fixed/dynamic strategy or fault');sim.add_argument('--mode',choices=MODES,default='good')
    sim.add_argument('--strategy',choices=STRATEGIES,default='fixed')
    sim.add_argument('--fault',choices=[f for f in FAULTS if f])
    sim.add_argument('--output',required=True)
    offline=sub.add_parser('offline', help='[Formal Mainline / V1] Recommended offline execution (Fixed default, no LLM) and read-only summary')
    target=offline.add_mutually_exclusive_group(required=True)
    target.add_argument('--output')
    target.add_argument('--run')
    offline.add_argument('--mode',choices=MODES,default='good')
    offline.add_argument('--fault',choices=[f for f in FAULTS if f])
    # Opt-in stage 2: bounded, reviewed contract-driven memory execution.
    for command, help_text in (
            ('contract-plan', '[Read-only] Validate OpenAPI, fixture, independent oracle and synthetic scope'),
            ('contract-check', '[Read-only] Recompute contract source binding against a V2 run'),
            ('contract-offline', '[Experimental / V2] Execute explicitly selected reviewed synthetic scope in memory')):
        scoped = sub.add_parser(command, help=help_text)
        for name in ('openapi', 'oracle', 'fixture', 'approval'):
            scoped.add_argument('--' + name, required=True)
        if command == 'contract-offline':
            scoped.add_argument('--approved-sha256', required=True)
            scoped.add_argument('--output', required=True)
        if command == 'contract-check':
            scoped.add_argument('--run', required=True)
    live=sub.add_parser('contract-live-lab', help='[Experimental] Confirm and exercise only a Controller-owned local teaching lab')
    live.add_argument('--scenario', choices=('library','facilities','museum'), required=True)
    live.add_argument('--operator-ref', required=True)
    live.add_argument('--review-ref', required=True)
    live.add_argument('--case-id', action='append')
    live.add_argument('--max-requests', type=int)
    live.add_argument('--output', required=True)
    live_check=sub.add_parser('contract-live-check', help='[Read-only] Replay self-owned lab actual HTTP evidence associations')
    live_check.add_argument('--run', required=True)
    compare=sub.add_parser('compare', help='[Research] Paired Fixed vs Dynamic synthetic comparison (Fixed is engineering default, not proven optimal)');compare.add_argument('--output',required=True)
    compare.add_argument('--repeats',type=int,default=3)
    validate=sub.add_parser('validate', help='[Read-only] Validate http-local config schema (grants no permission)');validate.add_argument('config')
    verify=sub.add_parser('verify', help='[Read-only] Check V1 offline evidence internal hash and association consistency');verify.add_argument('directory')
    sub.add_parser('network-plan', help='[Governance] Show real HTTP cases currently PENDING_AUTHORIZATION')
    sub.add_parser('supervisor-plan', help='[Governance] Show C-3C supervisor lifecycle plan (no execution entry)')
    sub.add_parser('integration-status', help='[Governance] Show offline/real integration acceptance plan')
    pre=sub.add_parser('authorization-preflight', help='[Read-only] Run authorization document preflight without granting authority');pre.add_argument('document')
    side=sub.add_parser('evidence-check', help='[Read-only] Inspect C-3D sidecar evidence directory');side.add_argument('directory')
    args=parser.parse_args(argv)
    try:
        if args.command in ('contract-live-lab', 'contract-live-check'):
            from .http.contract_live_lab import cli_run, verify_live_run
            from .models import InvalidInput
            import re
            try:
                if args.command == 'contract-live-lab':
                    result = cli_run(args.scenario, args.operator_ref, args.review_ref, args.output,
                                     approved_ids=args.case_id, max_requests=args.max_requests)
                else:
                    result = verify_live_run(args.run)
            except (InvalidInput, OSError, ValueError, TypeError, KeyError, RuntimeError, RecursionError) as error:
                label = str(error)
                if not re.fullmatch(r'[A-Z][A-Z0-9_]{0,79}', label):
                    label = 'LOCAL_LAB_INPUT_OR_EVIDENCE_INCOMPLETE'
                print(json.dumps(dict(error=label, network_status='SELF_OWNED_LOCAL_LAB_ONLY')))
                return 2
            print(json.dumps(result, ensure_ascii=False, indent=2))
            report = result.get('report', {})
            return 0 if (result.get('integrity') == 'VERIFIED' and
                         report.get('handler_association_consistent') and
                         (args.command == 'contract-live-check' or report.get('terminal_state') == 'COMPLETE')) else 1
        if args.command in ('contract-plan', 'contract-offline', 'contract-check'):
            from .http.contract_driven import compile_bundle, execute, plan, verify_input_binding
            from .http.openapi_contract import local_bytes
            from .models import InvalidInput
            try:
                inputs = tuple(local_bytes(getattr(args, name)) for name in
                               ('openapi', 'oracle', 'fixture', 'approval'))
                if args.command == 'contract-check':
                    result = verify_input_binding(args.run, *inputs)
                else:
                    bundle = compile_bundle(*inputs)
                    if args.command == 'contract-plan':
                        result = plan(bundle)
                    else:
                        result = execute(bundle, selected_approval_sha256=args.approved_sha256,
                                         output=args.output)
            except InvalidInput as error:
                # Exceptions in this lane are generated locally by validators.
                # Do not echo arbitrary input or filesystem values.
                label = str(error)
                import re
                if not re.fullmatch(r'[A-Z][A-Z0-9_]{0,79}', label):
                    label = 'INVALID_CONTRACT_INPUT'
                print(json.dumps(dict(error=label, network_status='NO_NETWORK_SIMULATION')))
                return 2
            except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
                print(json.dumps(dict(error='INVALID_CONTRACT_INPUT_OR_INCOMPLETE_BINDING',
                                      network_status='NO_NETWORK_SIMULATION')))
                return 2
            print(json.dumps(result, ensure_ascii=False, indent=2))
            incomplete_binding = (args.command != 'contract-plan'
                                  and result.get('input_binding') != 'CONSISTENT')
            return 1 if incomplete_binding or _command_failed(result) else 0
        if args.command=='offline':
            from .offline_summary import summarize, render, output_directory
            if args.run and (args.mode!='good' or args.fault):
                raise ValueError()
            directory=args.run
            if directory is None:
                args.output=output_directory(args.output)
                current=run_scenario(args.mode,'fixed',output=args.output,fault=args.fault)
                directory=Path(args.output)/current['report']['run_id']
            summary=summarize(directory)
            print(render(summary))
            return 0 if summary['status'] in ('COMPLETE', 'V2_EVIDENCE_CONSISTENT') else 1
        if args.command=='simulate': result=run_scenario(args.mode,args.strategy,output=args.output,fault=args.fault)
        elif args.command=='compare':
            result=compare_strategies(args.output,args.repeats)
        elif args.command=='verify':
            checked=verify_run_evidence(args.directory)
            result=dict(
                integrity='VERIFIED' if checked['integrity']=='VERIFIED' else 'INCOMPLETE_OR_INVALID',
                consistency=checked['consistency'],
                verification_id=checked['verification_id'],
                contract_version=checked['contract_version'],
                evidence_format=checked['evidence_format'],
                run_id=checked['run_id'],
                provenance=checked['provenance'],
                approval_verified=False,
                appended_bytes=checked['appended_bytes'],
                findings=checked['findings'],
            )
        elif args.command=='integration-status':result=acceptance_plan()
        elif args.command=='supervisor-plan':
            result=dict(states=['BOUND','STOPPING','STOPPED','FAILED','RETIRED'],
                        network_status='PENDING_AUTHORIZATION',execution_entrypoint=None,
                        steps=['bind exact run/fixture/scope/version/generation','revoke both independent gates',
                               'poll owner cleanup without waiting in locks','invalidate after cleanup','prepare new fixture'])
        elif args.command=='evidence-check':result=check_sidecar(args.directory)
        elif args.command=='authorization-preflight':
            with Path(args.document).open('rb') as stream:data=stream.read(1048577)
            if len(data)>1048576:raise ValueError()
            result=authorization_preflight(strict_json(data),now=time.time())
        elif args.command=='validate':
            def pairs(items):
                out={}
                for k,v in items:
                    if k in out: raise ValueError()
                    out[k]=v
                return out
            with Path(args.config).open('rb') as stream: data=stream.read(1048577)
            if len(data)>1048576: raise ValueError()
            cfg=HttpConfig.parse(json.loads(data,object_pairs_hook=pairs))
            result=dict(schema='VALID',scope_digest=cfg.scope_digest,network_status='PENDING_AUTHORIZATION')
        else: result=integration_plan()
        print(json.dumps(result,ensure_ascii=False,indent=2))
        return 1 if _command_failed(result) else 0
    except (OSError,ValueError,TypeError,KeyError):
        print(json.dumps(dict(error='INVALID_INPUT_OR_INCOMPLETE_OUTPUT',network_status='PENDING_AUTHORIZATION')))
        return 2


if __name__=='__main__':
    raise SystemExit(main())
