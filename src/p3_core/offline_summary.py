"""Read-only presentation of local offline evidence; no execution authority."""
import json
from pathlib import Path
from .evaluator import local_directory, read_snapshot, strict_json
from .evidence_verification import _verify_internal
from .http.audit import verify_run

REVIEWED_MODE = 'reviewed-offline-simulation'
REVIEWED_MARKERS = ('reviewed_counts', 'resource_fingerprint', 'evidence_complete',
                    'unpersisted_event_kinds', 'fixture_content_sha256', 'reviewed_scope',
                    'reviewed_controls', 'evidence_version')
TRUSTED_DISPLAY_STATUSES = frozenset((
    'COMPLETE', 'SAFETY_STOP', 'NO_VALID_TESTS', 'V2_EVIDENCE_CONSISTENT',
))


def _looks_reviewed(report, manifest, rows, events):
    """Classify V2 evidence by structure, never by a single mutable field."""
    if report.get('mode') == REVIEWED_MODE:
        return True
    if any(name in report for name in REVIEWED_MARKERS):
        return True
    if 'reviewed_scope_sha256' in manifest or 'evidence_version' in manifest:
        return True
    if any(str(event.get('kind', '')).startswith('reviewed_') for event in events):
        return True
    return any(isinstance(row, dict) and 'dispatch_seq' in row for row in rows)


def output_directory(value):
    # Validate existing ancestors before creating a new local output directory.
    raw = str(value)
    p = Path(raw)
    if ('://' in raw or raw.replace('\\', '/').startswith('//') or '..' in p.parts
            or (p.drive and not p.root) or any(':' in part for part in p.parts[1:])):
        raise ValueError('LOCAL_OUTPUT_REQUIRED')
    absolute = p.absolute()
    current = local_directory(absolute.anchor)
    for component in absolute.parts[1:]:
        candidate = current / component
        try:
            candidate.lstat()
        except FileNotFoundError:
            candidate.mkdir()
        current = local_directory(candidate)
    return current


def summarize(directory):
    directory = local_directory(directory)
    out = dict(status='INSUFFICIENT_EVIDENCE', evidence_directory=str(directory),
               provenance='unknown', integrity='unknown',
               consistency='INSUFFICIENT_EVIDENCE', verification_id=None,
               findings=[], report=None,
               approval_verified=False, source_authenticated=False,
               human_signoff='pending')
    try:
        verified, verified_report = _verify_internal(directory=directory)
        out['verification_id'] = verified['verification_id']
        out['consistency'] = verified['consistency']
        out['findings'] = list(verified['findings'])

        if verified['evidence_format'] == 'v2-reviewed':
            v2 = verified.get('v2_verification')
            if v2 is None:
                if verified['integrity'] != 'VERIFIED':
                    out['status'] = 'INSUFFICIENT_EVIDENCE'
                else:
                    out['status'] = 'V2_UNVERIFIED'
                return out
            axes = v2.get('axes') or {}
            out['reviewed_evidence'] = dict(
                consistent=v2.get('consistent'), axes=axes,
                gaps=v2.get('gaps'), violations=v2.get('violations'),
                approval_verified=False, source_authenticated=False,
                runtime_authorisation_verified=False)
            prov = verified['provenance'] or (
                'NO_NETWORK_SIMULATION' if axes.get('provenance') == 'NO_NETWORK_SIMULATION' else 'unknown')
            out['provenance'] = prov
            out['integrity'] = dict(
                integrity='VERIFIED' if verified['integrity'] == 'VERIFIED' else 'INCOMPLETE_OR_INVALID',
                run_id=verified['run_id'], provenance=prov,
                approval_verified=False, appended_bytes=verified['appended_bytes'])
            if (verified['integrity'] == 'VERIFIED'
                    and verified['consistency'] == 'CONSISTENT'
                    and v2.get('consistent')):
                out['status'] = 'V2_EVIDENCE_CONSISTENT'
                out['report'] = verified_report
            elif (verified['integrity'] != 'VERIFIED'
                  or axes.get('file_integrity') != 'VERIFIED'
                  or axes.get('evidence_completeness') != 'COMPLETE'):
                out['status'] = 'INSUFFICIENT_EVIDENCE'
                out['report'] = None
            else:
                out['status'] = 'V2_EVIDENCE_INCONSISTENT'
                out['report'] = None
            return out

        if verified['evidence_format'] != 'v1-offline':
            out['status'] = 'INSUFFICIENT_EVIDENCE'
            out['report'] = None
            return out

        if verified['integrity'] != 'VERIFIED':
            out['status'] = 'INSUFFICIENT_EVIDENCE'
            out['report'] = None
            return out

        out['provenance'] = 'NO_NETWORK_SIMULATION'
        out['integrity'] = dict(
            integrity='VERIFIED', run_id=verified['run_id'],
            provenance='NO_NETWORK_SIMULATION',
            approval_verified=False, appended_bytes=0)

        if verified['consistency'] == 'CONTRADICTION':
            out['status'] = 'EVIDENCE_INCONSISTENT'
            out['report'] = None
            return out
        if verified['consistency'] != 'CONSISTENT' or verified_report is None:
            out['status'] = 'INSUFFICIENT_EVIDENCE'
            out['report'] = None
            return out

        out['report'] = verified_report
        valid = [r for r in verified['checks'] if r.get('simulated_conclusion') in ('PASS', 'FAIL')]
        out['status'] = ('SAFETY_STOP' if verified['run_state'] == 'STOPPED' else
                         'NO_VALID_TESTS' if not valid else
                         'COMPLETE' if verified['run_state'] == 'COMPLETED' else 'INSUFFICIENT_EVIDENCE')
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
        out['report'] = None
    return out


def render(summary):
    def value(v):
        return 'unknown' if v is None else json.dumps(v, ensure_ascii=True, sort_keys=True)
    status = summary.get('status', 'INSUFFICIENT_EVIDENCE')
    trusted = status in TRUSTED_DISPLAY_STATUSES and isinstance(summary.get('report'), dict)
    r = summary['report'] if trusted else {}
    lines = ['P3 offline summary', 'Status: ' + str(status),
             'Evidence directory: ' + value(summary.get('evidence_directory')),
             'Source/provenance: ' + str(summary.get('provenance', 'unknown')),
             'Integrity: ' + value(summary.get('integrity')),
             'State / stop reason: ' + value(r.get('state')) + ' / ' + value(r.get('reason')),
             'Counts (model vs actual): ' + value(r.get('counts')),
             'Unperformed approved checks: ' + value(r.get('unperformed_approved_candidates'))]
    if trusted:
        lines.append('Checks (recorded values only):')
        for row in r.get('checks', []):
            lines.append('  ' + ' | '.join(k + '=' + value(row.get(k)) for k in
                         ('check_id', 'authorization', 'execution', 'simulated_conclusion', 'conclusion')))
    else:
        lines.append('Checks: suppressed (unverified or inconsistent evidence)')
        issues = [
            (f.get('location') + ':' if f.get('location') else '') + str(f.get('code'))
            for f in (summary.get('findings') or [])
            if isinstance(f, dict) and f.get('severity') in ('ERROR', 'GAP')
        ]
        if issues:
            lines.append('Verification findings: ' + value(issues))
    lines += ['Not covered: real HTTP, LLM, OS send observation, source authenticity, real authorization, peer reproduction.',
              'COMPLETE: completed offline record with at least one simulated verdict; not whole-system safety or real HTTP acceptance.',
              'model_request_count counts simulated requests; request_count counts actual HTTP requests.',
              'VERIFIED means internal hash/association consistency only; not independent security evaluation.',
              'simulated_conclusion is synthetic; execution/conclusion are separate recorded fields.',
              'approval_verified=false; source_authenticated=false; human_signoff=pending',
              '14 real HTTP acceptance cases: PENDING_AUTHORIZATION']
    return '\n'.join(lines)
