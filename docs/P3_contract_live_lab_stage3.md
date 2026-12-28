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
status, expiry and max requests. The complete first JSON line stays unchanged;
for readability the CLI displays the current 64-character approval_sha256 on a
separate line immediately before the prompt. Only if you accept the reviewed
scope, enter that exact current-session digest yourself. No previous-session
digest is reusable. The Web page can only review evidence after a successful run;
it does not issue approvals or execute real HTTP.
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

## Web Stage 3 A: authorization-preview prototype

The [Web platform](../web/README.md#本机-http-授权工作台阶段-3--a-交互原型)
adds a DOM-only, explicitly PREVIEW_ONLY interface for the single positive
library teaching example. It shows proposed local-only scope, read-only GET
and a proposed one-request budget; no actual lab session, port, approval
digest, validity period, request count, run evidence or signature is created.
The explicit acknowledgement and confirmation button record only a transient
page review, never authorization for execution. The actual execution button
is disabled and does not have a dispatch handler. This does not add any
backend route, model call or target interaction; existing Stage 3 evidence
review is still a separate read-only entry.

Stage B independent static design review passed on 2026-12-27. The 2026-12-28 integration tree incorporates the limited A prototype and the read-only review entry; this does not enable execution. Stage C real execution integration is
not implemented or approved by this prototype; it requires a permitted
environment, separate independent safety validation, and regression before
release. The existing NOT_REPERFORMED independent real-run safety validation
status does not change.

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

## 课程交付与独立复验状态（2026-12-26）

本轮采用受限课程交付口径。以下是不同性质的实际记录，不能将一项检查替代另一项，也不能由普通回归通过推出独立安全复验通过：

| 检查环节 | 版本及实际记录 | 交付状态 |
| --- | --- | --- |
| 阶段 3 初次独立安全检查 | 开发版 `e809dfb04d394ee823eb5aaa7e69aba3120abea7`：32 项中 30 项通过，2 项阻断问题：常规直接传输调用的批准边界不足、见证丢失时应用进入次数错误计零。 | 初次未通过，后续已由开发侧整改。 |
| R1 开发整改与开发侧验证 | `392821dc9aa479067fd5118e44cfc5f8770da8b3`：传输许可门禁收敛，实际应用入口计数与见证条数分离；证据格式升级为 `p3-product-local-live-evidence-v2`。作者记录 31/31 项受控回环验证及普通 `verify_offline.py all` 通过（核心 782、Web 36、1,681 链接、完整浏览器组）。 | 开发侧验证通过，不是独立整改复验。 |
| R1 既有材料只读检查 | 已生成的 5 组正式 v2 原件中，manifest 登记 50/50 个原件的 SHA-256 与既有记录核对一致。开发及交叉复核记录中，丢失见证样例为主机记录实际应用入口 1 次、保留见证 0 条、关联处理数未知、6 项 INCONCLUSIVE。 | 仅既有材料内部一致性核查；不能认证来源、批准或替代独立重新执行。 |
| 综合 Web 与教学候选普通验收 | Web 接入提交 `1e352f139bf2ab0928272d6fed4ceaa708af9ab7`，综合候选 `6d11edf9b828a71bb2c01b660d3d743b4be79e77`；候选实际 `verify_offline.py all` 退出码 0：核心 782/782、Web 50/50、93 份文档 1,684 链接 0 异常，官方浏览器 normal/defects/integration/live 与 20 项离线单页场景均通过。另以真实本机 Chrome 正常核验教学、阶段 2 纯内存合成、阶段 3 已生成真实回环证据的只读展示。 | 普通软件回归与正常演示通过，不执行新增真实网络安全反例。 |
| 普通交叉复核 | Google Antigravity（反重力）独立普通回归回执报告核心 782/782、Web 50/50，历史跟踪路径共 293 个（evidence/ 内 292 个，加 web/data_provenance.json 1 个），与工作树实际字节一致，无集成冲突。 | 普通回归和只读审查，不是完整独立安全复验。 |
| R1 整改后的独立安全实跑复验 | 自动化执行环境对部分安全验证操作有限制，原定独立实跑未能重新执行。负责人于本日决定本轮不再安排该独立实跑，按受限范围交付并记录原因。 | **NOT_REPERFORMED（未重新执行、仍未独立验证）**；不得记为 PASS、全部安全验收通过或已消除风险。 |

历史版本的初次检查、旧开发版 v1 原件和其它既有证据均按原样保留；本说明仅记录当前交付边界和验收状态。新 Web 独立入口只复核正式 v2 回环原件，不将旧 v1、阶段 2 合成离线或阶段 1 历史证据重新解释为实际网络结果。

阶段 3 仅适用于明确选定范围、同进程自有本机教学回环实验，不能泛化为任意公网 API 测试、正式第三方授权、外部独立 OS 级未授权发送证明或真实业务安全认证。实际应用入口次数不证明成功处理或响应送达。总体结论仍为 `null`，人工签署 `pending`，`approval_verified=false`、`source_authenticated=false`。独立复验未完成这一限制不会因普通测试、证据哈希一致或本地合并而解除。

V1 固定六项历史检查及 Canary 保留用于复现；新版有限契约从已声明并批准的 OpenAPI/Oracle/本地范围推导候选，固定回环、GET、安全大小/并发/预算/授权门禁仍属受限协议和安全不变量。未知接口、未声明复杂语法、缺失真值/证据不形成通过结论；不宣称全功能通用 API 检查能力。

## 原件归档与交付限制（2026-12-27）

以正式已发布 `cac95cd` Git 树核对：仓库提供[阶段 2 声明样例及验证说明](P3_contract_driven_stage2.md)、阶段 3 本机教学实验入口、测试源码与证据复核器。上述阶段 2 作者实跑的原件索引 `contract_input_binding.json`，以及阶段 3 作者实跑的 `server_witness.json`、`host_diagnostics.json`、`client_observations.json` 在该公开树中均无相应运行原件。前节 31/31、5 组及 50/50 的核查以及阶段 2 的 13 项批准模拟检查为各自既有开发记录摘要，不能由该摘要或普通 CI 推定教师能够直接取得原件，也不能认为已独立验收。

2026-12-27 工作台 A（`PREVIEW_ONLY`）与 B（独立静态设计复核通过）仍为尚未合并的候选；2026-12-28 集成代码树纳入了受限 A 原型。阶段 C 网页真实执行仍为 `BLOCKED_NOT_IMPLEMENTED`，实际执行入口仍仅为独立本机 CLI，Web 限于原型及既有证据只读复核。S3 课件物理第 112 张列 P3 六项验收情境，第 117 张说明 P3 可以停在模拟器；这两页未列 Web 直接真实执行为必交项，不改变原安全、证据或正式验收边界。

如课程复核需要已有运行原件，应由实际负责人确认来源、核查版本、脱敏、授权访问及交付范围后按原件、完整清单和定位说明移交；不可公开私密材料、替代性重跑或伪造新证据。当前独立安全实跑复验仍 `NOT_REPERFORMED`。历史课程证据按[总索引](INDEX.md#原始证据evidence)访问，不混入新版测试原件。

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
