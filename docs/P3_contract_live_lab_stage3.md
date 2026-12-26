# Stage 3: Controller-owned, real HTTP in a self-owned loopback lab

## Scope and status

The new opt-in experimental entry is separate from V1 and Stage 2 offline
simulation. It exercises real nonblocking socket HTTP GET against **only a
self-owned teaching service created in the same process**, bound by the OS at
a fresh 127.0.0.1 port. It does not accept a user-provided target URL, host,
port, transport, real credential, write method, arbitrary route, remote
reference, proxy, redirect or model. It is not a permission grant for any
external API. The ordinary offline delivery command and historical evidence
remain unchanged; prior V1/V2 offline authorization never permits this mode.

The finite OpenAPI 3.0/3.1 JSON subset and independent-oracle validator are
reused from Stage 2. The app's actual policy and data are separately authored
in the local [fixture service](../labs/contract_http_lab/services.py), and
the actual handler emits its own safe receipt. Neither the planner nor the
controller copies the oracle's answer into a response. The experiment uses
two development fixture shapes (library and facilities) and a third visible
candidate holdout (museum). The latter is not a blind independent review.
The [lab interface](../labs/contract_http_lab/README.md) also permits a Python
reviewer to create **their own service inside the trusted process** from
immutable toy data and an independent finite OpenAPI template/oracle.
This is not an arbitrary-host test interface.

## Product entry (PowerShell, repository root)

~~~powershell
$env:PYTHONPATH='src'
$env:PYTHONDONTWRITEBYTECODE='1'
$root = Join-Path $env:TEMP ('sta-live-lab-' + [guid]::NewGuid().ToString('N'))
python -m security_core.delivery contract-live-lab --scenario library --operator-ref course-operator --review-ref independent-fixture-oracle --output $root
~~~

Review the first JSON line: actual ephemeral authority, session ID, source
hashes, review reference, approved identities/operations/parameters, expected
status, expiry and max requests. Enter its exact approval_sha256 at the prompt.
No request is sent before confirmation. Incorrect, empty, expired or mismatched
confirmation fails closed. The underlying local host binds an approval draft
to its actual fresh session; the operator's exact digest selection is a separate
act. It is not a signature, teacher approval or independently verified owner
authority. The known toy listener opens prior to the selection so its actual
port and scope can be reviewed; it expires and is closed on exit.

To reduce scope, repeat --case-id for each selected case; every selected DENY
must include its exact positive control. Optional --max-requests may further
limit that selection, with no retry. Session lifetime is bounded, so review
and confirmation are limited to that session.

After completion copy evidence_directory from the final JSON report:

~~~powershell
python -m security_core.delivery contract-live-check --run '<evidence_directory>'
~~~

This second entry is strictly read-only. The old offline Web import and V1/V2
evaluator deliberately do not treat this new evidence format as offline
records. For a browser demonstration, the [dedicated contract evidence review](../web/README.md)
requires explicit Stage 3 selection and all eleven files from one current v2
run. It calls this same read-only verifier in a disposable local directory,
never dispatches HTTP, does not save a V1 task, and rejects obsolete developer
v1 evidence rather than reinterpreting it. The browser distinguishes actual
application entry counts from retained handler witness rows and unresolved
association, not successful processing or independently authenticated source.

## Controller and evidence boundaries

- [Bound scope](../src/security_core/http/live_lab_scope.py) validates the exact
  finite OpenAPI, separately authored oracle, inert host descriptor and
  p3-local-lab-approval-v1 with raw SHA-256 bindings. Local operator/review
  references state what was selected; neither proves a third party approved.
  Only the actual same-process LabSession is accepted, never a user URL or
  synthetic permission. One fresh lab session can be claimed by one run.
- [Controller](../src/security_core/http/contract_live_lab.py) selects only
  explicitly reviewed case IDs, admits each at most once, requires same-target
  positive controls first, checks budgets/current binding/time/stop at each
  gate and records an audit intent before every connect or send syscall.
  Revocation and nonblocking connect/send calls use the same lock: already
  accepted bytes cannot be undone; nothing further is sent once the revocation
  gate wins. The socket is owned by the single controller path and closed;
  failed evidence recording prevents new dispatch and prevents a success
  manifest. Missing/corrupt evidence or transport/correlation failures are
  conservative INCONCLUSIVE; no retries.
- [Transport](../src/security_core/http/live_lab_transport.py) accepts only a
  one-shot active dispatch permit bound by the exact Controller to its actual
  I/O owner, case and live lab claim. The former direct callback entry rejects
  all calls. Arbitrary code with access to trusted Python internals can still
  monkeypatch this process; this is not a Python execution sandbox. The internal
  transport directly connects
  numeric IPv4 loopback, verifies actual peer address, bounds header/body/total
  bytes and time, never follows redirects, and reuses the strict response
  parser. Only the toy session's ephemeral synthetic credentials are resolved
  in memory; nothing sensitive is stored. No unexpected response field values
  or body bytes are persisted. Evidence projects exact known public oracle
  data only when its actual canonical response hash and safe field digest match.
  Canonical byte comparison is limited to this deterministic fixture protocol.
- [Evidence](../src/security_core/http/live_lab_evidence.py) is create-only
  p3-product-local-live-evidence-v2: exact OpenAPI/oracle/service-declaration/scope/approval bytes,
  append-only authorization/connect/send and terminal ledger, client
  observations, actual handler receipts, host diagnostics, derived report and
  final manifest with per-file SHA-256 and run digest. The handler witness
  correlates actual action/session, operation, target, identity, status and
  response SHA-256, rather than an oracle claim. Read-only replay recomputes
  control-group results and checks the ledger and source association. The
  evidence format does **not** overwrite/upgrade historical V1/V2 record modes.

Observed counts distinguish Controller-admitted attempts, connect attempts,
connected sockets, first send, fully sent request (all bytes accepted by the
local socket API), response headers/body/EOF/valid parsed response, correlated
response, handler-observed requests, independently counted application-handler
entries (server_application_dispatches), and retained witness rows
(server_witness_rows). If a receipt is lost after a business-handler entry, the
recorded actual processing count is not replaced by zero; the affected findings
remain uncertain. Missing/corrupt diagnostics are rejected, not guessed as zero.
The preceding experimental v1 development artifacts remain bound to their exact
frozen implementation and are not reinterpreted as v2. These are not
packet counters or independent OS-level non-dispatch measurements.
For uncertain transport, unsupported responses, missing witnesses or failed
positive controls, conclusions remain INCONCLUSIVE. A received unauthorized
200 with an actual matching approved protected response and same-run positive
control supports a fixture-level confirmed disclosure; known refusal of a
legitimate identity can support fixture-level confirmed overdenial. A bare 200
or bare 401/403 is not itself a proven disclosure/overdenial.

A run completing its planned scope, internal consistency or a test PASS is
not universal security certification. The overall verdict remains null,
human_signoff remains pending, approval_verified and source_authenticated false.
If every record and input is rewritten and rehashed together, these local
hashes do not establish external authenticity or historical provenance.

## Tests

~~~powershell
# Intentionally separate from no-network offline discovery.
$env:PYTHONPATH='src'
$env:PYTHONDONTWRITEBYTECODE='1'
python -m unittest labs.contract_http_lab.test_lab labs.contract_http_lab.test_product_live -v
python -I -B tools/verify_offline.py core
~~~

The explicit lab tests perform only self-owned loopback interactions,
including independently declared fixture variants, actual response mutations
while scope and oracle remain unchanged, controller rejection, budget,
expiry/revocation, binding, witness, audit/transport failures and read-only
recomputation controls. The ordinary offline test suite keeps its no-network
guard. A true independent holdout and additional cross-environment validation
are required before claiming wider applicability.
