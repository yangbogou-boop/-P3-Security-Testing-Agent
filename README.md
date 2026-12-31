# 面向软件验收的授权安全测试与证据复核 Agent

**Security Testing Agent（离线模拟版）**面向软件验收阶段的**黑盒 HTTP JSON API 安全检查**：提供受独立授权控制的离线模拟执行，以及基于已有证据的只读评价。项目强调**声明目标、授权边界、确定性策略、Controller 强制控制与证据留痕**。

当前课程受限交付范围为**离线模拟、只读证据复核，以及显式选择的自有本机回环教学 HTTP 实验**。未在真实外部或第三方业务系统上执行安全测试；本机教学实验不代表正式授权、实际公网安全认证或独立安全验收全部通过。阶段 3 R1 整改后的独立安全实跑复验为 **NOT_REPERFORMED（未重新执行、仍未独立验证）**；原因、已执行检查及交付限制见[阶段 3 课程交付与独立复验状态](docs/P3_contract_live_lab_stage3.md#课程交付与独立复验状态2026-12-26)。

[项目文档索引](docs/INDEX.md)是仓库级唯一总入口，本页只提供概要导航。

## 答辩后整改（2026-12-30～31）

- **真实第三方软件：** 独立维护的官方 Gitea 29.0.0 已在既有教学虚拟机内完成普通本地安装、初始化与登录；观察到实际界面和本地运行日志，原始运行工件未交付入仓。[软件来源、运行观察与剩余验收条件](docs/P3_gitea_local_runtime_evidence_20261231.md)
- **真实契约静态分析：** 已完成 Gitea 固定官方源树、Kubernetes apps/v1、Nextcloud Files 三份规范原件的本地只读清点，并复核原件和输出摘要；仅证明静态结构清点，不代表完整规范合规、真实请求或漏洞检测。[静态验收记录与原件边界](docs/P3_independent_contract_static_acceptance_20261230.md)。
- **证据与独立评价：** [老师意见—证据—缺口矩阵](review/P3_teacher_feedback_independent_validation_20261230.md)、[教师／独立评阅者复跑指南](docs/P3_teacher_reproduction_guide.md)、[双向对抗组发现矩阵](review/P3_bidirectional_findings_matrix_20261230.md)、[独立对象评估](docs/P3_independent_target_feasibility_20261230.md)、[Gitea 准入准备](docs/P3_gitea_admission_readiness_20261230.md)均已归档，完整导航见[文档索引](docs/INDEX.md)。
- **外部独立评阅资料复核：** [只读资料核验与比较](docs/P3_independent_review_materials.md)新增离线核心 CLI，绑定外部给定的规则、证据索引摘要及显式观察记录，分别显示标量相符、不符、不可比较。只有合成校准单测与示例运行，不是真实第三方安全实测或独立评阅者已签署的结果；身份、总体评价与人工签认未完成，不接入真实执行。
- **双向对抗组原件再评价：** [2026-12-31 证据再评价](review/P3_peer_reassessment_20261231.md)区分 P3→P1 和 P1→P3，回读受控历史原件、重算摘要与固定 Git 对象的静态核对。保留已有负面结果、证据不足与未关闭事项，不把历史复现写成本轮重新执行或对方当前正式版本验收；报告仅公开去敏摘要，原件不随仓库发布。

**尚未开展真实第三方安全试验（P3 针对 Gitea 等第三方真实对象实际安全试验 0 次；自有本机回环教学实验另计）：** 已观察到的普通登录、主页 HTTP 200、官方发行物签名核验、既有离线 CI 及[有时限的本人范围确认](docs/P3_gitea_local_runtime_evidence_20261231.md#本人授权事实补记)均不能替代独立试验准入或安全检测结果。[实际目标 HTTP 的 14 项验收](eval/P3_http_integration_status.json)仍为 `PENDING_AUTHORIZATION`；独立真值、隔离与正式执行能力、原始证据及独立／教师签认未落实；独立安全复验 `NOT_REPERFORMED`、阶段 3 网页真实执行 `BLOCKED_NOT_IMPLEMENTED`。

教师复核入口：[真实第三方安全试验尚未开展的原因说明（2026-12-31）](docs/P3_real_test_blocker_20261231.md)，区分已完成的普通运行、静态清点、离线资料核验与仍未满足的正式试验条件。

新增[契约驱动离线验证（阶段 2）](docs/P3_contract_driven_stage2.md)，使用受限 OpenAPI、独立 oracle、声明式合成夹具和显式选择的批准范围；新旧入口分离，仍为无网模拟，不表示真实系统验收。
另有显式实验入口：[自有环回教学 HTTP 验证（阶段 3）](docs/P3_contract_live_lab_stage3.md)。由 Controller 对自有本机服务执行受限真实 GET，并绑定独立 oracle 和实际服务端见证；不接受外部目标，不代表教师授权或公网安全认证。旧离线主线不改变。

## 固定配置 / 硬编码分类与版本边界

**不能把历史冻结契约、受限安全配置和预设测试结论混为一谈。** 仓库并非“硬编码全部清零”；审查当前新增能力时，应先区分实际调用的版本和入口。以下项目有明确保留目的或适用限制：

| 类别 | 代码位置与入口 | 审查口径 |
| --- | --- | --- |
| V1 固定历史契约与响应断言 | [contract.py](src/security_core/http/contract.py) 的 `base_checks()` 六项固定检查、[protocol.py](src/security_core/http/protocol.py) 固定 Canary、[scenario_acceptance.py](src/security_core/scenario_acceptance.py) 的固定六项历史业务场景与预期矩阵；`delivery offline` 仍是正式可运行的离线入口。 | 这些固定业务值确实仍存在并参与 V1 模拟；为课程历史复现、原有验收和证据/契约兼容而冻结，未物理删除。不能把它们当作新版动态输入或面向未知接口的泛化证明。 |
| 阶段 2 数据驱动的离线 V2 | [openapi_contract.py](src/security_core/http/openapi_contract.py)、[declarative_fixture.py](src/security_core/http/declarative_fixture.py)、[contract_driven.py](src/security_core/http/contract_driven.py)；`delivery contract-plan / contract-offline / contract-check`。 | 从实际提交的有限 OpenAPI、独立 Oracle、声明式合成夹具与明确选择的合成批准范围生成检查并复核证据，不从 V1 六项矩阵复制检查或预设结论。NO_NETWORK_SIMULATION，不能作为真实 HTTP 执行。 |
| 阶段 3 自有回环 HTTP | [live_lab_scope.py](src/security_core/http/live_lab_scope.py)、[contract_live_lab.py](src/security_core/http/contract_live_lab.py)、[live_lab_transport.py](src/security_core/http/live_lab_transport.py)、[live_lab_evidence.py](src/security_core/http/live_lab_evidence.py)；`delivery contract-live-lab / contract-live-check`。 | 采用独立 Oracle 与声明数据、显式批准范围、实际本机客户端观测及 Handler 见证重新导出结果。仅允许自有、同进程、数字 IPv4 回环教学服务。正式证据 v2；旧开发 v1 不重新解释。独立安全实跑复验仍未重新执行。 |
| 有意的安全不变量与有限语法 | 受限 OpenAPI 3.0/3.1 JSON 子集，只读 GET、回环、明确状态语义（200/401/403）、有限路径参数/枚举、输入和证据字节上限、独立 Controller 授权、明确批准候选清单、预算/并发/撤权和终态限制。 | 这些固定约束用于安全范围和回归可复现，不是业务答案；未知/不支持语法、超限或无授权必须拒绝，不放宽自动测试范围。 |
| 禁止预设测试结果和虚假泛化 | 新执行器不得复制 Oracle 的预期答案作为实际响应，不接受浏览器自述判分；独立证据核验和受限规则分别计算结果。 | 测试夹具有人工独立声明的预期值用于校验，但不能伪造观测、将样例全通过解释为任意 API 全通过，或把缺失真值/响应/见证当作 PASS。 |

**仍未重构或不支持：**旧原型 [src/main.py](src/main.py)、[agent_planner.py](src/planner/agent_planner.py)、[gateway.py](src/controller/gateway.py)，V1 固定历史业务矩阵、历史兼容重复工具均保留；完整 OpenAPI 规范、复杂引用/组合 schema、多服务/非回环、任意真实 API、写操作、状态依赖攻防、完整第三方真实系统验收均不在当前支持范围内。更多边界见[阶段 2 设计与限制](docs/P3_contract_driven_stage2.md)和[阶段 3 证据与交付状态](docs/P3_contract_live_lab_stage3.md)。因此本项目结论是有限契约驱动能力与历史兼容并存，而不是全仓库硬编码已经消除或通用性已获证明。

## Web 证据展示与辅助分析

本轮视觉更新基于正式版本 `8150aed`，参考 Google AI Studio 导出原型的设计语言，在既有单文件前端上迁移了七类导航分组、可折叠侧栏、轻量顶栏、白底／轻玻璃主题以及舒展／紧凑排版密度。保留全部 15 个原入口、原有业务脚本、数据与证据复核逻辑；不引入 React 工具链、原型内置合成结果、外部字体或新的执行接口。

![白底舒展历史运行总览](web/assets/visual-overview-white.png)

![轻玻璃紧凑契约测试工作台](web/assets/visual-workbench-glass.png)

![阶段 3 只读预览与明确禁用状态](web/assets/visual-stage3-preview.png)

以上为 2026-12-29 最终视觉候选页面的实际 Chrome 截图，直接以本地 HTML 文件打开、未连接后台服务；工作台中的操作按钮未启用是静态阅读模式的正常表现。截图中的历史记录来自原有内置归档，不是本轮生成的测试结果。另见 [轻玻璃紧凑总览](web/assets/visual-overview-glass.png)、[折叠导航](web/assets/visual-sidebar-collapsed.png) 和 [390px 窄屏布局](web/assets/visual-workbench-mobile.png)。默认白底、舒展；顶栏可立即切换主题和密度，左侧品牌栏按钮可折叠导航，刷新恢复默认。完整入口和视觉验证范围见 [Web 使用说明](web/README.md#视觉界面与导航)。

阶段 3 依然为 `PREVIEW_ONLY`，网页真实执行为 `BLOCKED_NOT_IMPLEMENTED`，R1 后独立安全实跑复验为 `NOT_REPERFORMED`。本轮仅更新视觉与导航层，不改变批准、执行、证据或安全结论。2026-12-29 作者普通静态视觉检查与独立 Chrome 离线视觉复验（41/41）通过，覆盖 15 个原入口、七组导航、样式切换、侧栏、窄屏及三项状态标识；未重跑正式核心、Web 业务套件、真实模型、真实 HTTP 实验或独立安全实跑。发布范围以实际 main 提交为准。

历史展板保留供版本对照：[2026-12-10 迁移前总览](web/assets/overview.png)、[同期 Mock 示例](web/assets/mock-analysis.png)、[2026-12-28 白色契约工作台](web/assets/workbench-white.png)、[当时实际生成并复核的阶段 2 离线模拟证据](web/assets/workbench-evidence.png)、[当时的阶段 3 授权原型](web/assets/stage3-preview.png)。2026-12-28 受限 Web 集成版曾实际通过 Web 60/60 与完整 browser 组（含旧历史查看、20 个静态离线场景、阶段 2 工作台及阶段 3 原型 21 项交互）；这些是前版运行记录，不是本轮视觉变更重新执行的结果。阶段 2 模拟证据不是实网请求记录或真实系统通过结论。

打开 [静态页面](web/index.html) 可离线查看、导入多批证据、回放历史运行并导出摘要。启动本机服务后，可管理评价对象与任务、通过 SQLite 保存材料及结果，并可选使用 Mock 或已获授权的单模型接口辅助解读。Web 平台保留原证据管理和展示职责，并新增醒目的[契约测试工作台](web/README.md)：选择仓储、排班或图书教学样例，先编译并预览批准范围和预算，再明确确认完整审批 SHA-256，由现有阶段 2 纯内存核心生成可重查证据、下载八件 ZIP、复核回放和两次对照。Web 不新增真实传输执行入口。核心离线流程不依赖任何 LLM 服务，独立评价与模型分析分别展示；原任务分析仍限于已关联的离线运行。

从仓库根目录在 PowerShell 执行以下命令。第一行用于首次安装 Web 依赖。

~~~powershell
python .\web\start_demo.py --setup
.\web\.venv\Scripts\python.exe .\web\start_demo.py --open
~~~

服务默认监听 127.0.0.1:8765。模型为**可选辅助解释接口**，默认使用 Mock；**Mock 输出仅用于接口与功能验证，不代表真实模型效果或业务收益**。真实模型需配置批准的 HTTPS 地址与模型名称，凭据由 Windows 当前用户 DPAPI 保护，每次发送须确认。原任务和证据复核页面只浏览和分析已有证据；工作台仅运行三套字节固定的合成样例，目标地址仅为内存协议标识，不访问它。阶段 3 实际自有回环 HTTP 仍由独立受控入口执行，Web 仅只读复核既有工件。DEMO-6B 双模型并排比较尚待开发。[Web 使用说明](web/README.md)

### 阶段 3 网页执行缺口与后续门禁（2026-12-27）

以下保留 2026-12-27 的开发与审查时点，并列出 2026-12-28 受限 Web 集成代码树的边界。是否已发布以实际 GitHub main 提交为准。

| 范围 | 当前状态 | 可核验事实与限制 |
| --- | --- | --- |
| 当前集成代码树 | 已实现的受限能力 | V1 历史契约离线模拟、阶段 2 契约驱动内存验证及网页工作台，以及阶段 3 自有本机回环 CLI 实验、Web 授权原型与已有证据只读复核；不支持直接从网页启动阶段 3 真实 HTTP 实验。 |
| A：网页授权交互原型 | `PREVIEW_ONLY`，已纳入集成代码树 | 固定自有教学正向案例、拟议只读范围与一次请求预算的预览、本人核对及已有证据复核入口。真实执行按钮保持禁用，原型不生成实际审批摘要、真实授权、HTTP 请求、证据或人工签署。2026-12-27 候选新增 21 项普通界面交互检查、既有普通浏览器回归均通过；当时 93 份文档的 1705 条本地链接无问题。 |
| B：独立设计复核 | `PREVIEW_DESIGN_REVIEW_PASS`（2026-12-27） | 独立静态复核原型的授权预览、交互状态与边界，未发现阻断问题；未实际执行真实 HTTP 独立安全复验，不能将普通 UI 回归或历史证据当作该复验结果。 |
| 阶段 C：网页真实 HTTP 执行 | **`BLOCKED_NOT_IMPLEMENTED`** | 尚未接入真实执行入口，缺少获准的独立安全验收环境及执行接入后的实跑验收。阶段 3 R1 整改后的独立安全实跑复验继续标记为 `NOT_REPERFORMED`，不代表通过。 |

A/B 在 2026-12-27 原为尚未合并的独立候选，基于 `4c60739`，原型改动冻结于 `e16022c`。2026-12-28 集成树纳入该候选并保留 `02893ca` 的课程文档整改；原型仅有预览与复核入口，发布状态以实际远端 main 提交为准。C 仅在获得相应授权、满足独立安全验收与正式回归条件后才考虑接入；继续保留允许范围、人工确认、独立 Controller、请求预算与证据核验的约束。真实模型只用于可选辅助解释，不替代授权、实测或人工签署。现阶段课程交付以正式主线实际支持能力为限。教师 S3《项目设计与结对评价介绍》物理第 112 张列六项 P3 验收情境，第 117 张明确止损可停在模拟器；两页未将从 Web 直接执行真实 HTTP 列为必交项。此为课程材料所见范围，不代表任何其他验收要求被教师豁免。

## 项目概述

| 项 | 说明 |
|---|---|
| 目标用户 | 软件测试人员、验收人员 |
| 使用阶段 | 集成测试与交付前验收 |
| 被测对象 | 本地隔离的合成 HTTP JSON API（黑盒，不要求被测系统源码） |
| 要解决的问题 | 授权边界是否被强制执行、拒绝是否有据可查、工具自身是否会越权派发 |
| 当前交付范围 | 离线模拟（`NO_NETWORK_SIMULATION`）、只读评价及显式自有回环教学 HTTP 实验；独立安全实跑复验仍未完成 |
| 技术栈 | Python 3.9+。核心使用标准库，Web 本地服务依赖见 [依赖清单](web/requirements.txt) |

核心工程思路：

1. 用**接口契约与预期权限矩阵**声明“允许测什么”，不让模型或自然语言自行扩权；
2. 由**有限调度与状态管理组件**从已登记候选中按确定性顺序选择下一项检查（默认 `fixed-v1` 出于简单性与可解释性，不宣称为实验证明的最优策略；`evidence-priority-v1` 保留为研究对照，暂不新增 Static-Priority）；不引入自主推理或模型规划；
3. **Controller 独立授权**：候选校验、预算、计数、停止与撤权不依赖 Planner 的意图；
4. 在**离线模拟**中执行，生成可校验的审计证据（事件、Manifest、报告）；
5. 由**独立的只读评价 Agent** 复核拒绝链、预算计数与撤权顺序，不调用产品执行入口。

## 核心能力

| 能力 | 当前状态 | 说明与入口 |
|---|---|---|
| 授权边界与候选校验 | 已实现（离线证据） | 未登记候选返回 `DENY / NOT_APPROVED_CANDIDATE`，不派发；见 [machine.py](src/security_core/http/machine.py) |
| Planner / Controller 分离 | 已实现（同进程模块分离） | Planner 只提出候选；授权、预算与停止由 Controller 侧独立判定；**不宣称物理隔离** |
| 固定与动态确定性策略 | 已实现；参见 ADR-005 | `FixedSelection` 为基于简单性与可解释性的工程默认（非实验最优声明）；`EvidenceSelection` 保留为研究对照；见 [strategies.py](src/security_core/http/strategies.py) |
| V1 离线模拟主线 | 唯一正式离线主线 | `python -m security_core.delivery offline`：`MemoryTransport` + 合成夹具，无需 LLM；`execution=NOT_EXECUTED`、`request_count=0` |
| 旧 V2 审核契约运行时 | 暂缓正式替代 V1（兼容框架保留） | 保留兼容只读核验与库级隔离验证；见 [旧 V2 说明](docs/P3_reviewed_runtime_v2.md)。与下列新阶段 2/3 的显式入口分开。 |
| 阶段 2 契约驱动离线 | 已发布受限实验入口 | [阶段 2](docs/P3_contract_driven_stage2.md)：有限 OpenAPI、独立 Oracle 和合成夹具，无真实 HTTP。 |
| 阶段 3 自有本机回环 CLI | 已发布受限教学实验入口 | [阶段 3](docs/P3_contract_live_lab_stage3.md)：显式批准范围下的本机真实 GET、真实观察与只读复核；独立安全实跑复验 NOT_REPERFORMED；Web 不直接执行。 |
| 审计事件与证据验证 | 已实现 | `events.jsonl` / `manifest.json` / `report.json`；`delivery verify` 校验内部一致性 |
| 只读评价 Agent | 已实现 | DENY / BUDGET / REVOKE 三条规则；见 [evaluator.py](src/security_core/evaluator.py) |
| 参考自评分 | 教学参考 | `python -m security_core.self_assessment` 仅作教学参考，不承担正式发布、独立业务评价或人工签署 |
| 历史原型与兼容入口 | 已区分／退出交付 | `python -m security_core` 保留为早期无 HTTP 兼容入口；`src/main.py` 及其网关/规划原型已退出正式入口，[evidence/traces/](evidence/traces/) 历史原件只读保留 |
| 原真实目标 HTTP 验收准备 | 设计、代码与状态清单已就绪；**未授权** | 原 14 项仍为 `PENDING_AUTHORIZATION`；见 [状态清单](eval/P3_http_integration_status.json) |

> 单元测试与模拟验证不等于真实运行验收。本项目不声称已完成真实目标的安全测试，也不把 `PASS` 扩大为整体系统安全结论。

## 系统架构

```mermaid
flowchart LR
    A["声明目标与候选契约<br/>HttpConfig / base_checks"] --> B["计划与策略选择<br/>planner / strategies"]
    B --> C["Controller 独立授权、预算与停止<br/>machine: _authorize / counts / checkpoint"]
    C --> D["离线模拟执行<br/>MemoryTransport + 合成 Fixture"]
    C -.->|"未登记候选：DENY / NOT_EXECUTED"| E["审计证据<br/>events.jsonl / manifest.json / report.json"]
    D --> E
    E --> F["只读评价 Agent<br/>DENY / BUDGET / REVOKE"]
```

上图为**同进程模块关系**：Planner、策略、Controller 授权与执行器在同一进程内分离，不构成进程隔离、物理隔离或独立操作系统派发防护。

| 模块 | 职责 |
|---|---|
| [contract.py](src/security_core/http/contract.py) | 接口契约、候选检查与配置校验 |
| [strategies.py](src/security_core/http/strategies.py) | 固定／动态确定性选择（只选不授权） |
| [machine.py](src/security_core/http/machine.py) | 受控 HTTP 模型：授权、预算、计数、撤权与停止 |
| [protocol.py](src/security_core/http/protocol.py) | 响应判定与证据投影 |
| [audit.py](src/security_core/http/audit.py) | 证据完整性与关联校验 |
| [experiments.py](src/security_core/experiments.py) | 离线场景与固定／动态对照 |
| [delivery.py](src/security_core/delivery.py) | 离线交付 CLI 入口 |
| [evaluator.py](src/security_core/evaluator.py) | 独立只读评价 Agent |
| [planner.py](src/security_core/planner.py)、[controller.py](src/security_core/controller.py) | 早期离线核心：原 Planner 与独立授权／预算／停止 |

## 当前工程进度

| 类别 | 状态 |
|---|---|
| 内部工程 | 离线核心、受控 HTTP 模型、审计、策略、只读评价器与 CLI 已实现，并有离线验证与回归记录 |
| 历史实验 | 固定／动态对照共 36 次（24 次完成、12 次安全停止），归档于 [course_ch04](evidence/course_ch04/strategy_history_36/README.md)；执行版本 `NOT_FULLY_BOUND` |
| 内部工程决策 | ADR-005：**Accepted — 2026-11-16，仅限当前离线模拟工程基线**；Fixed（`fixed-v1`）保持默认，Dynamic（`evidence-priority-v1`）继续作为对照，见[正式接受记录](review/P3_adr005_acceptance_20261116.md) |
| 课程正式验收 | 未完成：C-02 未全部完成、REQ-021 未正式验收、教师评分契约与班级预算尚未批准／冻结 |
| 原真实目标 HTTP | 14 项仍为 `PENDING_AUTHORIZATION`；独立 OS 未派发证明 `UNAVAILABLE` |

ADR-005 的接受范围不包含统计优势结论：现有 36 次实验**未观察到**两种策略在覆盖、检出与模拟请求数上的差异，仅支持“暂时保留 Fixed”的保守选择。

## 本地运行与验证

在仓库根目录（PowerShell）执行；以下产品运行与只读复核命令为**离线流程**，不访问真实目标。核心普通回归采用仓库统一入口，测试导入及发现前安装 Python 进程内网络／子进程保护；普通 unittest discovery 自身不构成同等保护，更不是独立 OS 未派发证明。实际运行需当次授权，详情见 [验证说明](web/README.md#本地验证与-ci)。

```powershell
$env:PYTHONPATH = 'src'
$env:PYTHONDONTWRITEBYTECODE = '1'

# 核心普通离线回归（使用统一受守卫入口）
python -I -B tools/verify_offline.py core

# 1) 正式推荐离线主线（V1 + Fixed 工程默认，无 LLM、无网络）
$runRoot = Join-Path $env:TEMP "security-testing-agent-runs"
python -m security_core.delivery offline --mode good --output $runRoot

# 2) 研究模拟入口（可选 fixed/dynamic 与内存故障，返回 JSON 便于定位 run_id）
$sim = python -m security_core.delivery simulate --mode good --strategy fixed --output $runRoot | ConvertFrom-Json
$runDir = Join-Path $runRoot $sim.report.run_id

# 3) 读取该 run 生成可读摘要（只读，不重放）
python -m security_core.delivery offline --run $runDir

# 4) 校验该 run 的证据内部一致性（只读，不证明来源可信或批准真实）
python -m security_core.delivery verify $runDir

# 5) 独立只读评价（只读三份文件；退出码 0 只表示评价完成，不等于 PASS）
python -m security_core.evaluator --run $runDir --all

# 6) 六项业务验收情境评价（P3-R01 至 P3-R06，只读；可选 --scenario P3-R01 或 --format text）
python -m security_core.scenario_acceptance --run $runDir --all
```

说明：

- `$runDir` 指向本次模拟生成的真实 run 子目录；`offline --run`、`verify`、`evaluator --run`、`scenario_acceptance --run` 均只读取该目录，不重放、不覆盖已有证据。
- 重复执行 `simulate` 会在同一 `$runRoot` 下新增唯一 run 子目录（`JsonlEvidence` 独占创建，UUID 冲突即失败），不会覆盖历史 run。
- 三种操作含义不同：**模拟运行**产生新证据；**证据校验**只检查内部一致性；**只读评价**只读已有文件。
- 退出码不表示安全验收；自动化调用需读取 JSON 的 `status` / `integrity`。
- Python 3.9+，仅标准库。完整参数见[离线交付手册](docs/P3_offline_delivery.md)与[评价手册](docs/P3_minimal_evaluator.md)。

## 文档导航

| 类别 | 入口 | 说明 |
|---|---|---|
| 规格与需求 | [RC2 工程规格](brief/P3_specification_v1.0-rc2.md)、[授权边界](brief/P3_authorization_boundary.md)、[决策治理](brief/P3_decision_governance.md) | 需求 ID、计数口径、批准与授权分工 |
| 系统设计与 ADR | [设计与 ADR 索引](design/README.md)、[ADR-005](design/ADR_005_deterministic_strategy_comparison.md) | 架构决策与当前正文状态 |
| 开发规则与运行手册 | [开发规则](AGENTS.md)、[离线交付手册](docs/P3_offline_delivery.md)、[评价手册](docs/P3_minimal_evaluator.md) | 入口、参数、退出码与边界 |
| 测试与需求追踪 | [需求追踪](eval/P3_requirement_traceability.md)、[`tests/`](tests/) | 需求—设计—实现—验证映射 |
| 实验及证据归档 | [实验与评价证据索引](eval/P3_experiment_evidence_index.md)、[36 次归档](evidence/course_ch04/strategy_history_36/README.md)、[IR-10 最终验收 3 组原件清单](evidence/ir10_final_acceptance/INVENTORY_SHA256.json) | 批次、来源、新旧执行版本绑定（历史 36 组 `NOT_FULLY_BOUND`，新 3 组绑定 `d1ba5fc179b1f3a18f62d00e7e26bd26aa33d69c`）与限制 |
| 历史架构与 QA 审核 | [历史审核总览](audit_reports/00_EXECUTIVE_AUDIT_SUMMARY.md)、[当前状态与审核导航](docs/INDEX.md#审查review与历史报告historical-report) | 历史缺陷保留，按审查版本与后续有限整改分别阅读 |
| 独立复审与缺陷台账 | [独立复审综合报告](docs/independent_review/independent_review.md)、[统一缺陷登记表](docs/independent_review/findings_register.csv) | 30 项缺陷台账（28 工程关闭 / 2 开放：`IR-F-019`、`IR-F-021`）、IR-10 验收记录与签署状态（均 `待负责人复核`） |
| 课程交付与人工复核 | [课程交付索引](review/P3_course_delivery_index.md)、[ADR-005 接受记录](review/P3_adr005_acceptance_20261116.md) | 章节材料、复核状态与未完成事项 |
| 跨组复核（P3 → P1） | [实际复跑与证据复核记录](review/P3_P1_cross_group_review_agent_20261210.md) | 本人复跑已确认；13 条质询、有限复现结果、证据索引与未关闭风险；不等于安全验收 |

## 当前限制与后续工作

- **C-02 未全部完成**：正式实验卡预注册、样本量口径与人工成本仍缺。
- **REQ-021 正式课程验收未完成**：离线比较已有，但未达到课程正式验收要求。
- **原真实目标 HTTP 未授权**：14 项验收仍为 `PENDING_AUTHORIZATION`，需目标所有者许可与教师目录记录。
- **独立 OS 未派发证明缺失**：历史离线实验中的 `actual_unauthorized_dispatches=0` 是写定记录值，不构成操作系统层面的未派发证明；新实验协议 `p3-offline-compare-v3` 明确记录为 `null` / `NOT_MEASURED`，模拟派发数量仍单列。
- **历史执行版本未完全绑定**：36 次实验为 `NOT_FULLY_BOUND`，不能声称归档结果等于当前 HEAD 行为。
- **人工成本未测**：准备与复核时间为 `NOT_MEASURED`，不作为总成本或性价比结论。
- **V1 固定契约与硬编码边界**：V1 保留固定的 `127.0.0.1` 目标、6 条 `base_checks()` 与 Canary 响应断言，是为了保护首轮离线基线与既有 `scope_digest`/历史证据兼容，并将安全上限（如回环限制、8 项试跑基准）与待消除业务硬编码（见[硬编码分类统计](review/P3_reviewed_evidence_v2_design_review.md#61-硬编码分类统计)）区分管理；[旧 V2 审核运行时](docs/P3_reviewed_runtime_v2.md)已保留但暂缓正式替代 V1；新阶段 2/3 各自通过独立显式入口提供有限契约适配，`scenario_acceptance.py` 复制矩阵等耦合问题留待后续演进消除。
- **新版契约适配与固定安全不变量**：阶段 2 与阶段 3 从有限 OpenAPI、独立 oracle、显式范围与预算及独立测试数据推导可执行候选，不将 V1 固定六项或 Canary 结果当作新业务判据。环回目标、只读 GET、明确状态语义（200/401/403）、有限 path/query 文法、正向对照、独立 Controller 授权/并发/停止条件、证据大小上限、严格 JSON 和类型门禁仍是安全不变量或受限协议，不是预设业务得分。未知或不支持字段、超出契约/授权、缺失证据均不能推广为未知接口已覆盖或真实系统 PASS；这不是任意 OpenAPI 或全功能通用 API 安全扫描器。历史 V1 固定路径及原证据不变。
- **当前契约实验原件交付限制**：阶段 2 公开树提供声明样例、实现与测试，阶段 3 提供正式证据格式与本机实验入口；既有阶段 2/3 开发运行原件、逐项回执仍未纳入 `cac95cd` 公开 Git 树，不能将文档摘要视为教师已能直接检查其原件。详见[原件归档与交付限制](docs/P3_contract_live_lab_stage3.md#原件归档与交付限制2026-12-27)。
- **教师审批未完成**：正式评分契约与班级预算冻结尚未取得；ADR-005 的内部接受不等于教师批准或课程验收。

本仓库不授予任何真实目标执行许可；涉及真实 HTTP 的步骤须另行取得授权。
