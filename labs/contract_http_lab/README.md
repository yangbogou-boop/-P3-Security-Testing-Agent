# Stage 3 preparation: self-owned HTTP fixture lab

This independent directory is a **reference experiment fixture**, not an executor
for external APIs, course acceptance, or a replacement for the existing offline
product. All data, roles, resource identifiers, and responses are invented here.
It uses Python 3.9+ standard library only and makes real HTTP calls solely to
its own ephemeral IPv4 loopback listener. There are no models, real credentials,
target discovery, proxies, redirects, write endpoints, or external downloads.

## Cases

| Scenario | API shape | Independent oracle cases | Use |
|---|---|---:|---|
| library | one operation, one resource path parameter | 6 | development fixture |
| facilities | one operation, one path enum plus one required query enum | 8 | development fixture |
| museum | two operations, two path parameters and separate path/query operation | 8 | held-out fixture |

The application builds actual responses from separately coded business data and
role policy in services.py; it does not read or return the independent oracle.
Each expected denial has a positive control with exactly the same operation and
parameters and a different synthetic identity. The oracle has meaning only for
these fixtures. It is not a general security truth table; OpenAPI alone does not
tell us who should be authorized. The responses deliberately vary across
services without requiring a particular shared marker field.

## Reproduce on the Windows machine (from project root)

PowerShell:

~~~powershell
$env:PYTHONDONTWRITEBYTECODE='1'
python -m unittest labs.contract_http_lab.test_lab -v
$dest = Join-Path $env:TEMP ('p3-http-lab-' + [guid]::NewGuid().ToString('N'))
python -m labs.contract_http_lab selftest --output $dest
python -m labs.contract_http_lab verify (Join-Path $dest 'museum')
~~~

The output directory must be new; use a different destination for each run.
The runner creates and closes a distinct listener for each scenario and then
writes byte-bound observations and server witness into that scenario's
directory. Re-running starts entirely new state, session capability,
synthetic credentials, and ephemeral port. Ctrl+C ends the process; the
context manager also shuts down its thread and socket on normal return or error.
No fixture needs an ongoing background Windows process. Verification reads
files only. It reports fixture conformity, not product security or final grades.

## Proposed integration interface

~~~python
from labs.contract_http_lab import open_lab

with open_lab("library") as lab:
    # Pass these bytes as inert inputs to an independently reviewed controller.
    openapi_bytes = lab.openapi_bytes
    independent_oracle_bytes = lab.oracle_bytes
    descriptor = lab.scope_descriptor
    identities = lab.identity_records

    # Reference self-check path (NOT the product adapter):
    result = lab.request_case("lib-member-a")
    assert result.status == 200
~~~

- Static OpenAPI 3.0.3 JSON templates have literal placeholder port 0 so
  they cannot be used as a reviewed live target. The session materializes the
  actual loopback port before exposing bytes, and binds raw SHA-256 digests.
- Oracle conforms to p3-independent-oracle-v1; operation_id, identity_ref,
  path_params, query, expected, control_id, expected_status, expected_fields
  and evidence_fields are explicit. The reference client only accepts a known
  case ID. The app's separate dataset provides real response behavior.
- scope_descriptor is a self-owned-lab scope description (format:
  p3-self-owned-lab-scope-descriptor-v1) with exact authority, case targets,
  GET, budget, duration, concurrency, and data hashes. **It is NOT an
  authorization permit and does not represent externally verified approval.**
  Do not reuse offline-synthetic permits for HTTP. A future product adapter
  must independently authorize exact reviewed operations and parameters and
  bind the live process/loopback endpoint, approved scope, budgets and evidence
  before each dispatch. Missing or external targets must fail closed.
- lab.identity_records contains references only (lab-fixture/... or null for
  anonymous). The transient lab.headers_for(identity_ref) resolver exposes
  this session's fake Bearer credentials and binding capability to an authorized
  in-process adapter, never to the on-disk evidence. References are intentionally
  distinct from existing offline fixture credentials.
- lab.port is allocated by the OS and expires at session close or deadline;
  lab.base_url is only the exact 127.0.0.1 authority.
- lab.witness contains safe server-side receipt rows; lab.diagnostics exposes
  HTTP requests observed at the lab handler (not packet/OS send counts), independent application-handler entry count, retained witness rows, guard rejections and closure.
  These are observational counters in our same Python process, not an
  independent OS measurement or authenticated remote server evidence.

The laboratory has a single-thread HTTP server, hard request cap (max 64, default
number of cases), bounded session window (1-60 sec; default 20), socket timeout
(1 sec), method/route/authority/session guard, bounded response read (4 KiB).
The reference client rejects unknown case IDs, expiry, excess budget and
concurrency before sending and never retries or follows redirects. Application
dispatch cannot exceed the server's hard request cap. Malformed HTTP parsed
before the handler is not counted or claimed as measured OS-level traffic.
This is educational isolation, not a hardened multi-tenant server.

## Evidence boundary

Each scenario has openapi.json, oracle.json, scope.json, observations.json,
server_witness.json, diagnostics.json and a distinct manifest.json format
p3-local-http-lab-evidence-v1. No reusable session capability or fake Bearer
credential is saved. Response bytes are hashed; only values matching the
approved public synthetic projection are persisted. Exact canonical JSON bytes
are required only for this deterministic fixture self-check, not general APIs.
The verifier recomputes result per case, confirms same-run positive controls,
checks frozen oracle and materialized OpenAPI, file hashes and server witness,
and marks missing or disagreeing evidence nonpassing. The receipt summary is
not accepted as a source of truth. Manifest hashes establish byte consistency
only, not origin authentication. This evidence cannot be substituted into
historical P3 offline delivery/evaluation records as real product results.

## Remaining Stage 3 integration and acceptance

1. Connect independent live authorization, bounded dispatcher and evidence
   verifier to the new contract-driven core on the development fixtures.
2. Preserve the earlier offline engine and its original semantics; add a
   separate, explicitly scoped local-only real HTTP mode with independent
   counters (do not change NOT_EXECUTED or request_count=0 historical evidence).
3. Independently verify product handling against these two fixtures; test the
   unchanged engine on the museum holdout without adapting the production
   implementation to its field names or routes.
4. Re-run prior core/Web regression, external targets fail-closed, proof of
   timeout/budget/stop and cleanup, and validate that a fixture match is never
   called a security certification. OS-level non-dispatch, formal teacher
   authorization and general external-system readiness are outside this lab.
