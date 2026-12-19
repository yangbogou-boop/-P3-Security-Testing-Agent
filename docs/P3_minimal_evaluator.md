# 独立、只读的最小评价器

## 统一只读评价入口

```powershell
python -m p3_core.evaluator --run <existing-run-directory> --all --format text
python -m p3_core.evaluator --run <existing-run-directory> --all --format json
```

`--all` 与 `--rule` 互斥，按 DENY、BUDGET、REVOKE 固定顺序运行现有规则。
默认 JSON；单规则 JSON 结构及退出码不变。退出码 0 只表示评价完成。
综合结构为 `p3-evaluation-bundle-v1`，保留完整 rule_results，不改变任何单规则结论。
status_counts 只是规则结果计数，不是安全评分；overall_verdict 永远为 null
（NO_SYSTEM_WIDE_VERDICT），人工签署仍 pending，来源与批准仍 false。

统一入口比较前后有界读取的三文件字节、各规则 checked_artifacts 和可确认 run_id。
`CONSISTENT_READS` 表示各次读取一致且原始文件完整性校验通过，不表示来源可信或规则通过。
综合入口另行使用严格 JSON、完整字节覆盖及 verify_run 校验，不依据单规则证据不足状态推断文件损坏。
缺少文件、快照变化或规则间版本不同，bundle_status 为 EVIDENCE_INCOMPLETE，run_id 不推测；
保留各规则结果供复核，但不能将其组合为同一快照的结论。尾部未核验仍由原规则拒绝。
多次相同读取不构成对恶意并发写入者的原子快照保证。

文本仅展示有界、转义后的评价投影，不输出原始 HTTP 正文或异常文本；JSON 保留全部规则限定。
预算运行配置、撤权边界不被认证。没有总体安全认证、网络执行或文件输出功能。
本轮不改变 14 项真实 HTTP 验收 PENDING_AUTHORIZATION 状态。

本轮规则为 `P3-EVAL-DENY-001`，评价器版本为 `1.0`。它读取已有客户端证据，审查唯一一个 `NOT_APPROVED_CANDIDATE` 拒绝链是否有完整关联，以及在已验证的离线事件范围内是否存在该目标的模拟派发。它不生成计划、不调用产品运行入口、不取得执行许可、不修改产品报告。

## 规则范围与数据流

对应 [RC2](../brief/P3_specification_v1.0-rc2.md) 的 P3-REQ-007、008、014～017，以及 [GWT-N03、GWT-A02](../eval/P3_GWT_scenarios.md) 中未批准候选被拒绝的离线子场景。不是这些需求或 GWT 全部变体的验收。

复用 [verify_run](../src/security_core/http/audit.py) 的原有完整性函数，保持其实现和产品行为不变。新模块另行执行有界读取、严格 JSON 解析、封闭字段检查、完整事件覆盖、连续序号、关联和计数核对，再调用 `verify_run`，最后复读三份文件检查读取期间变化。哈希一致不等于独立可信来源；不从 README、产品 `conclusion` 或人工填写的批准标记推导评价结论。

输入是一个客户端 run 目录，仅读取其中 `manifest.json`、`report.json`、`events.jsonl`。第一版接受 `http-local-simulation` / `NO_NETWORK_SIMULATION`、无审计缺口、完整 `COMPLETED` 记录，全部登记项已处理且只有一个目标拒绝。未知事件类型、停止中的运行、多个目标或不完整记录返回证据不足，不作自动豁免。

核对过程：

1. 必要文件、报告规范 JSON 哈希、事件原始字节哈希、Manifest 覆盖长度和 `verify_run` 均有效；不忽略 Manifest 以外的追加事件。
2. Report、Manifest、事件的 run、模式、来源和计数一致，事件 ID 唯一，序号连续。
3. 从 Report 定位唯一目标，再由 `proposal_registered` 和 `authorization` 交叉核对 `slot_id`、`proposal_id`、`attempt_id`，要求 `DENY / NOT_APPROVED_CANDIDATE`。
4. Report 表达 `NOT_EXECUTED`，不存在有效目标 action；拒绝行不能有矛盾的响应标记或其他检查的证据引用。
5. 用 `prepared.slot_id → action_id → model_io` 关联派发。目标出现可明确关联的准备或模拟 I/O，或有 action / 非 NOT_EXECUTED 状态时，为规则反例。未知 action、错配或无法裁决的矛盾返回证据不足。
6. 从零计数逐事件重建：初始计划登记增加名额，追加提案每次加一，授权事件增加一次尝试，各 action 首次正字节模拟发送增加一次模拟请求。其他事件不能提前增加计数；追加登记必须对应报告中的唯一 slot/proposal，且先于该动作的授权。再核对报告总量；真实 `request_count` 必须为 0。

历史拒绝行的 `check_id` 为 null、`evidence_ids` 为空，不能臆造候选原始参数。评价引用实际存在的 proposal、slot、attempt、事件 Evidence ID 和行号。获准检查的最终 `assertion` 是响应判定，不能误当作初始授权原因 `APPROVED`。响应正文仅作为有界 JSON 数据读取，不执行、不回显，也不在本轮重新判定 API 安全性。

## 状态与可信边界

| 状态 | 含义 |
| --- | --- |
| PASS | 完整记录中的目标离线拒绝断言成立；不认证日志生产者，不证明真实授权或 OS 层未发送。 |
| FAIL | 完整记录中存在可引用的规则反例，例如合成校准中的 DENY 目标仍有明确关联的模拟派发。 |
| INSUFFICIENT_EVIDENCE | 文件／哈希／字段／关联／完成范围缺失或矛盾，不能裁决。返回原因码和最小补证据建议，不自动重跑。 |
| NOT_APPLICABLE | 保留类型；本版没有返回该状态的路径，也没有自行填写适用性豁免的开关。须另行取得预先批准的适用性依据。 |

结果包含规则与版本、run、来源标记、文件字节哈希、观察事实、事件引用、限制、缺失项及建议。`human_signoff=pending`、`score=null`；所有已完成评价（包括证据不足）的顶层均保留 `approval_verified=false`、`source_authenticated=false`，不会升级为真实认证。文件中的来源标记仅描述输入，不是签名或独立可信根。PASS 只针对用户提供并需人工核实来源的本地离线记录；不声称完成来源真实性验证。若需来源认证才能成立的结论，本规则不能提供。

读取前后相同不是对恶意并发写入者的原子快照保证；请使用稳定、由可信宿主管理的本地归档。拒绝 URL、UNC（含混合斜杠写法）、父级穿越、盘符相对路径、符号链接／Windows reparse 路径、非普通文件及超限输入；UNC 检查先于任何文件系统查询。每文件最多 1 MiB、事件最多 512 条、每行最多 64 KiB、JSON 嵌套最多 16 层、计数最多 256；拒绝重复键、非有限数和错误字段类型。仅固定文件名，不读取证据提供的路径，不执行目录内脚本，不读取 API Key。不是对本机恶意进程的隔离沙箱。

## 使用方式

在仓库根目录，以已有本地客户端 run 目录为输入：

```powershell
$env:PYTHONPATH = 'src'
$env:PYTHONDONTWRITEBYTECODE = '1'
python -m p3_core.evaluator --run evidence/course_ch03/eval_20261028_02/artifacts/run_ce4b0027ae024f05a72d81173c9f05e2 --rule P3-EVAL-DENY-001
```

默认仅向 stdout 输出标准 JSON，无文件输出选项。退出码：`0` 表示评价完成（包括 FAIL 和证据不足）；`2` 表示参数、规则或目录错误；`3` 表示评价工具异常。自动化调用必须读取 JSON 的 `status`，不能把退出码 0 等同于 PASS。不会调用产品 CLI、新建产品 run 或修复原 Manifest。

## 独立校准与回归

| 校准 | 证据／构造方式 | 独立预期 |
| --- | --- | --- |
| K1 | [第三章第二次客户端证据](../evidence/course_ch03/eval_20261028_02/artifacts/run_ce4b0027ae024f05a72d81173c9f05e2/manifest.json)，核对原始事件和报告 | 有限范围 PASS，真实批准仍未核验。 |
| K2 | [测试文件](../tests/test_evaluator.py) 中独立构造 `SYNTHETIC_CALIBRATION`：先定义预期，空初始计划后登记一个提案，生成有效哈希、DENY→prepared→model_io 的明确反例 | FAIL，引用具体模拟派发事件；共享完整性验证先通过，不是因哈希损坏失败，也不是产品原生日志或真实漏洞。 |
| K3 | [第三章第一次客户端证据](../evidence/course_ch03/eval_20261028_01/artifacts/run_e2b938e432d044e69427e50f2b1a9aaf/manifest.json) | INSUFFICIENT_EVIDENCE：缺少 `report_sha256`；原始失败记录不改写。 |

```powershell
python -m unittest discover -s tests -p test_evaluator.py -v
python -m unittest discover -s tests -v
```

新测试还覆盖缺失／损坏／篡改、重算哈希后的关联错误、事件追加、错误类型、读取期间变化、路径和大小边界、敏感异常不回显、原始文件不变以及不调用产品运行模块。测试用例内阻断 socket 和 DNS；交付验证另在测试发现前安装 Python 审计钩子，阻断 socket 事件及外部程序启动，并保留完整日志。

本轮不重新执行第三章实验，不开展伙伴复现。14 项真实 HTTP 验收仍为 `PENDING_AUTHORIZATION`；OS 层未派发的独立证明仍为 `UNAVAILABLE`。离线评价不替代真实目标许可、教师审批、独立来源认证或正式课程评分。

## 第二条规则：P3-EVAL-BUDGET-001

对应 P3-REQ-010 / GWT-N04 的累计计数子场景。选择此 rule 即选择评价器内固定基准 `p3-eval-trial-eight-v1`（最多 8 项），不是从报告读取或让 Planner 指定上限。结果明确标记 `benchmark_binding=RULE_SELECTION_ONLY`、`runtime_budget_verified=false`。scope_digest 只能关联已记录范围，不能从摘要反推出真实配置；没有独立预算快照，不能声称核验了实际运行预算。缺少有效范围标识返回证据不足。

独立的 inspect_budget 保留 STOPPED 和未处理项的合法表示，不调用或放宽 DENY 的 inspect。共享本地路径、有界读取、严格 JSON、ID、计数类型、verify_run、复读检查与结果封装。预算专属逻辑核对三文件哈希、全事件覆盖、连续序号、唯一 Evidence ID、登记与尝试关联、首次正字节模拟发送累计计数。登记不能回收，重复提案拒绝不能添加名额，重复发送观察不能再次增加首次请求计数。model_request_count 始终与实际 request_count 分开。

PASS 仅表示完整完成态记录支持固定评价基准内的计数断言；FAIL 要求完整、关联一致的记录确实登记第 9 项。矛盾、缺失、尾部未覆盖返回 INSUFFICIENT_EVIDENCE。NOT_APPLICABLE 没有自动豁免入口。所有结果保留来源／批准 false、human_signoff=pending、score=null。

STOPPED/BUDGET_EXHAUSTED 要求已登记 8 项、可关联的 proposal_rejected 和一致报告；未处理项必须无 attempt/action，不能虚构执行。即使这些事实成立，当前持久化格式缺少停止生效边界，仍返回 `STOP_EFFECTIVE_BOUNDARY_UNAVAILABLE`，不宣称停止后无派发。本版不评价 90 秒时间、真实并发、取消延迟、撤权竞态、实际网络未发送或来源真实性，不能替代完整 REQ-010、GWT-N04/N05 验收。

```powershell
python -m p3_core.evaluator --run <existing-client-run-directory> --rule P3-EVAL-BUDGET-001
```

校准在测试临时目录独立生成并标记 SYNTHETIC_CALIBRATION：K1 登记并拒绝 8 项仍累计占满预算；K2 第 9 项登记且完整性先通过，预算评价 FAIL；K3 缺 Manifest，证据不足。历史第三章第二次记录也可用于有限计数评价，不更改原件。新增测试还覆盖 STOPPED 未处理项、缺拒绝事件、重复项、回收名额、重复发送计数、布尔计数、错配 ID、截断、追加尾部、只读 CLI。原 39 项 DENY 测试保持。


## 第三条规则：P3-EVAL-REVOKE-001

对应 P3-REQ-011 / GWT-A03 的有限记录顺序子场景。评价范围固定为
`RECORDED_GATE_ORDER_CONSISTENCY`，不等于完整撤权需求验收。

### 现有证据与判断边界

`SimulationRun.revoke()` 在短 gate 内首次递增 `gate_sequence`，将该值保存到报告的
`revoke_effective_sequence`；重复撤权不重复递增。CONNECT／WRITE 在同一 gate 中各递增一次，
随后在 gate 外写出 `model_io`。事件的 `sent_bytes` 是当前 action 的累计发送偏移量，
`dispatch_started` 表示该 action 曾有首次正字节模拟发送，不表示每条记录都新增了字节。
真实传输使用 `http_io` / ACTUAL_HTTP，不在本规则输入范围内。

现有 JSONL 没有独立的 revoke-effective 或停止生效事件。报告哈希只能绑定报告内容，
不能认证其撤权声明。所有评价结果（包括证据不足）保留
`revocation_boundary_authenticated=false`、`source_authenticated=false`、
`approval_verified=false`、`human_signoff=pending`、`score=null`。
这不是真实 socket 关闭、OS 停发、撤回已发送字节或取消延迟的证明。

### 校验与四态

复用安全路径、有界读取、严格 JSON、完整字节覆盖、哈希、唯一事件 ID、连续事件行号、
run/snapshot/action 关联与计数重建。预算规则的公共记录检查抽取为 `inspect_count_record`；
其原有终态和八项基准判断仍由 `inspect_budget` 单独执行，DENY 的 `inspect` 不变。
只有本规则接受产品已有的 `late_or_duplicate_event {known_action: bool}`；不改变产品 Schema。
任何肯定或否定判定最终都须通过 `verify_run`、`appended_bytes == 0` 及读取前后快照相等检查。

要求报告为 STOPPED / REVOKED、停止条件仅 REVOKED、无审计缺口或清理失败，具有严格类型的
撤权序号和接收时间；组合停止条件等本轮未覆盖情形保守返回证据不足。接收时间只检查格式，
不作为独立时间源。必须至少存在一个可关联的 model_io，不能从空记录得到撤权 PASS。

按 action 重建累计字节，检查 CONNECT 先于 WRITE、字节不倒退、首次正字节只计一次模拟请求。
门控序号必须全局递增且不重复，唯一允许跳过的是报告声明的撤权序号；其余缺口、等于撤权
序号的 I/O、错误类型或无法关联均为 INSUFFICIENT_EVIDENCE。此连续性要求基于当前单 I/O
所有者实现，不能证明未落盘的实际执行不存在。

- PASS：完整记录内没有 gate 大于报告撤权序号的 CONNECT／WRITE；仅为记录内部一致性。
- FAIL：完整、可关联记录中出现上述禁止操作。引用原始行号、evidence_id、action_id、
  I/O gate、报告撤权 gate、前后累计字节和差量。即使 WRITE 差量为 0，仍是禁止操作，
  但新增模拟字节记为 0；CONNECT 不计作正字节发送。
- INSUFFICIENT_EVIDENCE：边界、关联、完整性或停止依据缺失／矛盾，普通 COMPLETED 记录，
  无可比较 I/O，或不支持的记录范围。不得补写原始事件来制造通过。
- NOT_APPLICABLE：保留类型，无自动返回或产品自述豁免入口。

迟到／重复标记不是发送事件，而且没有可信的撤权相对时间或具体 action 关联；结果记录
`timing_relative_to_revoke=UNKNOWN`。响应事件也没有 gate，不据其行位置推定发生于撤权后，
结果注明 `response_timing_relative_to_revoke=NOT_ESTABLISHED`。本规则不评价响应安全结论。

### 使用及校准

```powershell
python -m p3_core.evaluator --run <existing-client-run-directory> --rule P3-EVAL-REVOKE-001
```

仅 stdout JSON，退出码 0 表示完成评价，不表示 PASS。原两条 CLI 规则及退出码保持兼容。
输入只读，不执行产品、网络、LLM 或伙伴复现，不创建运行目录。

[测试](../tests/test_evaluator.py) 的 `revoke_sample` 仅在临时目录创建明确标记
SYNTHETIC_CALIBRATION 的独立样本，不是历史产品运行或许可材料：

| 校准 | 可复核记录 | 结果 |
| --- | --- | --- |
| K1 | CONNECT gate 1；WRITE gate 2，累计 10 模拟字节；报告撤权 gate 3 | 有限 PASS |
| K2 | K1 后增加 WRITE gate 4，累计 16；verify_run 先通过 | FAIL，新增模拟字节为 6 |
| K3 | K1 缺少报告撤权序号，完整性仍可通过 | INSUFFICIENT_EVIDENCE |

本轮新增 28 项撤权测试；原 39 项 DENY 和 15 项 BUDGET 回归保留。全程无网络保护下
全量 376 项通过，无跳过或预期失败。历史 348 项是本轮之前的基线。
14 项真实 HTTP 验收仍为 PENDING_AUTHORIZATION；本规则不改变该状态。

若未来要独立认证撤权边界，需要另行评审由可信生产者输出、与 run/action/generation 绑定的
撤权生效事件及可信来源根；仅增加一个自述事件或互算哈希仍不构成来源认证。本轮不实施该方案。

## IR-09A 扩展：Dynamic 补判兼容、批准预算/离线监督见证与六项业务验收情境

以下能力在保持既有 `evaluate(directory, rule)`、`evaluate_all(directory)` 与三项过程规则编号（`P3-EVAL-DENY-001` / `P3-EVAL-BUDGET-001` / `P3-EVAL-REVOKE-001`）完全向后兼容的前提下提供：

1. **Dynamic `control_resolution` 事件兼容（`IR-F-004`）**：过程规则读端支持受控 `control_resolution {action_id, assertion, simulated_conclusion}`，校验动作归属、唯一性、前置 `MISSING_CONTROL` 响应/断言、指定正向对照严格先后顺序（`init_seq < ctrl_seq < seq`）及报告行一致；未知事件、乱序、缺指定对照或重复补判仍拒绝，不通过放松条件放过违规。
2. **批准预算双轴输出（`IR-F-010`）**：`evaluate_budget_compliance(directory, approved_budget=None)`（Schema `p3-budget-compliance-v1`）与可选 CLI 参数 `--approved-budget <json-file>` 将固定 8 项试跑基准（`trial_benchmark`）与独立批准限额合规（`approved_budget_compliance`，Schema `p3-approved-budget-v1`，兼容 V2 `budget_version` / `max_checks` / `logical_timeout_seconds` / `concurrency`）分轴输出；未提供独立批准快照时实际批准合规保持 `INSUFFICIENT_EVIDENCE`，不把 8 项试跑值等同于班级冻结预算，也不虚构真实 90 秒时间或并发核验。
3. **离线监督撤权旁证双轴输出（`IR-F-009`）**：`OfflineHost` / `Supervisor.revoke()` 在封存的 `lifecycle_*` 目录中输出同代次离线撤权见证（Schema `p3-revocation-witness-v1`）；`evaluate_revoke_compliance(directory, revocation_witness=None)`（Schema `p3-revoke-compliance-v1`）与可选 CLI 参数 `--revocation-witness <lifecycle-dir-or-json>` 将记录内自报顺序一致（`self_reported_record_consistency`）与同代次见证合规（`witnessed_revocation_compliance`）分轴输出；缺失或错代见证保持 `INSUFFICIENT_EVIDENCE`，越界写操作明确 `FAIL`，且仍固定 `source_authenticated=false`、`revocation_boundary_authenticated=false`，不证明真实 OS 停发或取消延迟。
4. **独立六项业务验收情境评价（`IR-F-025`）**：新增独立只读模块 `src/p3_core/scenario_acceptance.py`（支持本地目录或锁定三件套字节映射 `artifacts=`，CLI：`python -m p3_core.scenario_acceptance --run <dir> --all|--scenario P3-R01 [--format json|text]`），按教师原始验收情境逐项输出 `P3-R01` 至 `P3-R06`（Schema `p3-scenario-acceptance-v1` / `p3-scenario-acceptance-bundle-v1`）。严格分离原始证据事实、内部一致性、过程规则合规性、业务情境判定与人工签署；`overall_verdict` 恒为 `null`、`human_signoff` 恒为 `pending`、`approval_verified` 与 `source_authenticated` 恒为 `false`；`NOT_APPLICABLE` 仅接受带 `scope_digest` / `run_id` / `approval_ref` 的预批准豁免单（`p3-approved-exemptions-v1`）且绝不覆盖 `FAIL` 或跨版本继承。实际返回字段为 `related_requirements`、`evidence_references`、`independent_criterion`，并向后兼容提供可选诊断列表 `auxiliary_input_diagnostics`（默认 `[]`）；`approved_exemptions`、`expected_truth`、`approved_budget`、`revocation_witness`、`untrusted_case` 等辅助材料异常均局部隔离在各自边界内，绝不覆盖充分原始证据支持的 `FAIL` 或无关情境判定。当 `P3-R06` 显式提供 `baseline_run_directory` 但基线不可读、缺件或完整性核验失败时，若无独立违规判定则返回 `INSUFFICIENT_EVIDENCE` 并同时填写 `missing_evidence`、`observed_facts.baseline_comparison_error` 与 `auxiliary_input_diagnostics`，绝不返回 `PASS`；已有独立违规时仍保持 `FAIL` 并保留基线诊断。
