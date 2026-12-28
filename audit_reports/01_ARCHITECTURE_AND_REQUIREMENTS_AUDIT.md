# 01. 需求合理性与架构设计独立审核

> **2026-12-27 版本校准（只读文档核对）**：本页原审核正文及缺陷编号保留，不是现版全部能力的重新审核。该组报告最迟已随 `18ec24c` 入库，最近既有状态同步截止 `b6098b9`；原始实查基线不能仅由入库 SHA 反推。后续正式工程基线 `a189126` 和仅 README 增量的 `cac95cd` 已包含 [有限契约驱动离线阶段 2](../docs/P3_contract_driven_stage2.md)及[自有本机回环 CLI 阶段 3](../docs/P3_contract_live_lab_stage3.md)，Web 仅复核阶段 3 已有原件。旧 V1 六项契约及 Canary 作为历史兼容保留；任意外部目标、完整 OpenAPI 泛化、原真实目标 14 项验收、结构性缺陷关闭均不能由这些新增入口推定。阶段 3 作者开发验证与普通回归不是独立安全复验，整改后独立安全实跑仍 `NOT_REPERFORMED`；截至 2026-12-27，A/B 仍为未合并候选，网页执行 C 尚未接入。2026-12-28 集成代码树纳入阶段 2 离线工作台及 A 只读授权原型、保留 B 静态设计复核；这些不增加真实网页执行能力，C 仍 BLOCKED_NOT_IMPLEMENTED。阅读下文时以其原审查对象定位，勿把“仅固定模拟／无契约驱动／无真实网络执行”的历史结论机械套用于新版有限入口；也不将部分改进夸大成缺陷全闭合。参见[当前仓库说明](../README.md#阶段-3-网页执行缺口与后续门禁2026-12-27)。

## 一、 从原始需求出发：真实业务目标 vs 实际实现

`brief/P3_problem_frame.md` 将项目定义为“**面向软件验收阶段的黑盒授权安全测试 Agent**”，其核心业务问题是：
> 测试与验收人员在不获取被测系统源码的条件下，根据 HTTP JSON API 接口契约和预期权限矩阵，检查未认证访问、对象级访问控制（BOLA）及角色级访问控制（RBAC），并取得可复核证据。

但对照实际代码，**需求承诺的业务价值在架构层面并未落地**：

1. **“黑盒”承诺被违背**：真正意义上的黑盒测试工具应能接收任意目标的 API 契约（如 OpenAPI/JSON Schema）与权限矩阵，构造真实 HTTP 请求并对响应进行断言。但本项目 V1 的 `HttpConfig.parse()`（`src/p3_core/http/contract.py:137-160`）强制限制：
   - 目标必须是 `http://127.0.0.1`
   - HTTP 方法必须是 `GET`
   - 候选检查列表必须严格等于 `base_checks()` 中的那 6 条硬编码用例（`if candidates != base_checks(): raise InvalidInput('BASELINE_CANDIDATES_REQUIRED')`）
   **结论**：该系统不能测试任何一个真实的第三方或外部验收环境，连本项目自己的另一个模拟夹具（`CatalogFixture`）都无法接入 V1 主线。
2. **“Agent”定位名不副实**：
   - 历史原型 `src/planner/agent_planner.py` 仅靠 `if "扫描" in task_description` 关键词匹配输出写死的 JSON，并用公式 `len(task_description) * 2 + 45` 伪造 `input_tokens`。
   - 正式主线 `src/p3_core/planner.py` 只有 6 行，直接返回 `[check.to_dict() for check in candidates]`。
   - Web 端 `web/model_clients.py` 中的真实 LLM 调用（L67-79）既不做攻击面分析也不做测试用例生成，只要求模型从 `statement_catalog` 的固定键名里挑选解释句（`"Select and order relevant explanatory statements... Never add free text or new IDs."`）。
   **结论**：项目当前没有任何真正意义上的 Agent 决策、规划或安全推理能力。
3. **“可复核、范围有限”的合理需求被异化为无限套娃的元工程**：
   为了防止“伪造结论”，项目没有去补足真实 HTTP 能力或契约泛化能力，反而不断叠加：
   - `manifest.json` / `events.jsonl` / `report.json` 内部哈希封条；
   - `evidence_verification.py`（1,535 行）核验 V1 证据；
   - `reviewed_evidence.py`（1,045 行）核验 V2 证据；
   - `evaluator.py`（1,143 行）核验封闭规则；
   - `scenario_acceptance.py`（1,485 行）核验 6 大场景；
   - `execution_binding.py`（643 行）在每次运行中调用 `git` 子进程并遍历 `src/p3_core` 计算 SHA-256；
   - `self_assessment.py`（141 行）验证固定 rubric 的引用摘要。
   在**同一台开发机、同一份无签名本地文件**的威胁模型下，这些复杂校验**只能防误改，不能防伪造**（任何能改写代码或产物的人都能重新生成匹配的 SHA-256），因此投入数千行代码去维护它属于严重的**边际收益极低的过度设计**。

---

## 二、 架构分裂与多代 AI 堆叠问题

通过代码结构与提交记录交叉印证，仓库中明显混合了不同阶段、不同方式的 AI/人工改造，形成了 **4 套并存但割裂的运行模型**：

1. **第一代：历史原型（僵尸代码包袱）**
   - `src/main.py`、`src/planner/agent_planner.py`、`src/controller/gateway.py`
   - 虽然已被标记为 `HISTORICAL_PROTOTYPE = True` 并加了 `--allow-historical-demo` 保护，但仍留在 `src/` 主源码树中，且需要专门的单元测试（`test_ir07_architecture_convergence.py`）去反复验证“它不会被正式代码 import、它不会覆盖 `evidence/traces/`”。**最佳实践**：直接迁移到归档分支或移除，而不是在生产包里用运行时异常守卫僵尸代码。
2. **第二代：早期无 HTTP 离线控制器**
   - `src/p3_core/__main__.py` + `src/p3_core/controller.py`（433 行）
   - 使用与 V1 不同的字段命名（`offline_dispatch_count` 而非 `model_request_count`），保留仅用于历史兼容。
3. **第三代：V1 正式离线主线**
   - `src/p3_core/delivery.py` + `src/p3_core/http/machine.py`（`SimulationRun`）+ `src/p3_core/mock_api/core.py`
   - 仅支持 6 条写死用例与内存传输。
4. **第四代：V2 “已审契约驱动”并行宇宙**
   - `src/p3_core/http/reviewed_contract.py` + `reviewed_runtime.py`（821 行）+ `reviewed_evidence.py`（1,045 行）+ `reviewed_metrics.py`（119 行）+ `catalog_fixture.py`（256 行）
   - 完全不继承、不复用 V1 的状态机与协议层，独立重造了一套票据/账本/契约/证据/指标体系，但**没有替换 V1 主线**，导致项目同时维护两套平行的离线模拟器。

---

## 三、 不合理的隐含假设审核

| 隐含假设 | 体现在代码中的位置 | 真实业务反例 / 风险 |
| :--- | :--- | :--- |
| **“只测 GET 就是只读安全”** | `contract.py:47`, `reviewed_contract.py:65` | 真实 API 中 GET 可能触发副作用（导出/发邮件/扣费），而许多 GraphQL/查询接口使用 POST；只允许 GET 会导致大量真实权限缺陷漏测。 |
| **“同一进程内用 Python 锁和命名约定即可隔离”** | `machine.py`, `reviewed_runtime.py`, `catalog_fixture.py` | 仅靠 `RLock`/`Lock`、`__slots__` 和 `object.__setattr__` 防御调用方篡改，不能构成真实安全边界；在无进程/网络隔离前提下属于过度防御。 |
| **“外部授权与来源真实性靠本地 JSON 字段表达”** | `authorization.py`, `execution_binding.py` | 本地 `ReviewedMaterial`、`approval_verified`、`source_authenticated` 没有任何数字签名/PKI/外部审批系统集成，最终只能全链路硬编码 `False`。 |
| **“测试范围固定为 6 条用例即可评价策略优劣”** | `contract.py:159`, `experiments.py:40,645` | 真实业务中接口数量多、依赖关系复杂、存在速率限制与预算瓶颈；6 条用例 + 8 的预算下策略差异无业务意义。 |
| **“仅用 Canary 字符串精确相等即可判定越权”** | `protocol.py:170-177`, `scenario_acceptance.py:75-124` | 真实系统响应包含动态字段（时间戳、请求 ID、分页、数组顺序变化），精确全量 `dict == expected` 匹配在真实场景下极度脆弱。 |

---

## 四、 “必要 vs 不必要”模块判定

- **必要且值得保留（但需重构）**：
  - 基础契约驱动的请求/响应校验思路（V2 的 `reviewed_contract.py` 设计比 V1 硬编码更接近正确方向）；
  - 预算/撤权/失败即停（Fail-Closed）的控制状态机核心不变量；
  - 凭据脱敏机制（`Redactor`）与基础事件日志结构。
- **不必要或严重过度设计**：
  - 同时维护 V1/V2/历史原型/遗留控制器 4 套实现；
  - 超过 4,000 行的重复校验与自证代码（`evidence_verification.py`、`scenario_acceptance.py`、`evaluator.py`、`reviewed_evidence.py`）；
  - `self_assessment.py`（把课程自评表硬编码进产品源码包 `src/p3_core/`）；
  - 在没有真实 LLM 规划功能时，专门搭建带 SQLite 存储与 FastAPI 的 Web 端（`web/`）去套壳调用一个“模板句选择器”。
