# 04. 全面缺陷登记表与真实业务重构路线图

> **2026-12-27 版本校准（只读文档核对）**：本页原审核正文及缺陷编号保留，不是现版全部能力的重新审核。该组报告最迟已随 `18ec24c` 入库，最近既有状态同步截止 `b6098b9`；原始实查基线不能仅由入库 SHA 反推。后续正式工程基线 `a189126` 和仅 README 增量的 `cac95cd` 已包含 [有限契约驱动离线阶段 2](../docs/P3_contract_driven_stage2.md)及[自有本机回环 CLI 阶段 3](../docs/P3_contract_live_lab_stage3.md)，Web 仅复核阶段 3 已有原件。旧 V1 六项契约及 Canary 作为历史兼容保留；任意外部目标、完整 OpenAPI 泛化、原真实目标 14 项验收、结构性缺陷关闭均不能由这些新增入口推定。阶段 3 作者开发验证与普通回归不是独立安全复验，整改后独立安全实跑仍 `NOT_REPERFORMED`；截至 2026-12-27，A/B 仍为未合并候选，网页执行 C 尚未接入。2026-12-28 集成代码树纳入阶段 2 离线工作台及 A 只读授权原型、保留 B 静态设计复核；这些不增加真实网页执行能力，C 仍 BLOCKED_NOT_IMPLEMENTED。阅读下文时以其原审查对象定位，勿把“仅固定模拟／无契约驱动／无真实网络执行”的历史结论机械套用于新版有限入口；也不将部分改进夸大成缺陷全闭合。参见[当前仓库说明](../README.md#阶段-3-网页执行缺口与后续门禁2026-12-27)。

> **状态同步说明（2026-12-26）**：下表保留原始审核编号与旧路径（`src/p3_core/` 已重命名为 `src/security_core/`）。其中：
> - **DEF-09（部分修复）**：`experiments.py` 中 `actual_unauthorized_dispatches` 已改为 `None` + `'NOT_MEASURED'`（`c64000b`）；`reviewed_metrics.py` 的 `M7/M10/M12/M13` 仍保持诚实的不可核验/未测标记。
> - **DEF-12（部分修复）**：`execution_binding.py` 与 Web 层已复用 `contract.strict_json`，`self_assessment.py` 已补 `parse_float` 有限数校验；核心多套严格 JSON / SHA-256 / 路径工具仍待进一步合并。
> - **DEF-14（已修复）**：`tests/test_ir07_architecture_convergence.py` 的 `__doc__` 文案断言已替换为行为契约断言。
> - **DEF-15（部分修复）**：`tools/verify_offline.py`、`web/ir07b/exports.cjs`、`web/ir07b/offline.cjs` 已改成跨平台 Chrome 发现；`verify_offline.py` 的最小测试数基线（`686`/`31`）暂保留以防误删测试，后续若做瘦身重构需同步调整。
> - **其余结构性问题（DEF-01～DEF-08、DEF-10～DEF-11、DEF-13、DEF-16～DEF-18）仍保持开放。**

## 一、 全量缺陷登记表（从需求到交付）

| 编号 | 严重度 | 类别 | 缺陷与分析不周描述 | 直接证据（代码/数据） | 真实业务影响 |
| :--- | :---: | :--- | :--- | :--- | :--- |
| **DEF-01** | **P0** | 需求/核心能力 | 无真实黑盒 HTTP 测试执行能力，主线仅跑内存 `MemoryTransport` | `src/p3_core/delivery.py:94`, `src/p3_core/http/machine.py:45-48` | 无法满足“软件验收阶段黑盒安全测试”的根本业务需求 |
| **DEF-02** | **P0** | 架构/硬编码 | 配置解析器写死 `127.0.0.1`、`GET` 及唯一的 6 条 `base_checks()` | `src/p3_core/http/contract.py:47,137-160` | 拒绝一切真实 API 契约，扩展性为零 |
| **DEF-03** | **P0** | 代码缺陷 | `build_request()` 完全忽略 `check.path_params` 与 `check.query` | `src/p3_core/http/protocol.py:25-27` | 参数化请求静默打错写死路径 |
| **DEF-04** | **P0** | 伪独立/耦合 | 断言层与“独立验收器”均硬编码/复制 Mock API 的 Canary 字符串 | `protocol.py:170-177`, `scenario_acceptance.py:66-124`, `mock_api/core.py:125-139` | 无法检测任意非 Canary 响应，伪独立导致虚假置信度 |
| **DEF-05** | **P0** | 实验/数据 | 36 组策略对比实验在 `max_checks=8 > 6`、无网络、确定性环境下完成，且存量结果与代码协议不一致 | `eval/P3_offline_strategy_results.json` (L2581), `src/p3_core/experiments.py:40,517` | 实验数据无统计与决策价值，无法支撑策略选型 |
| **DEF-06** | **P1** | 架构分裂 | 仓库并行维护 4 套运行/控制体系（历史原型、旧控制器、V1、V2） | `src/main.py`, `src/p3_core/controller.py`, `http/machine.py`, `http/reviewed_runtime.py` | 维护成本倍增，职责与主线边界混乱 |
| **DEF-07** | **P1** | 过度设计 | 元审计/自证/绑定代码约数千行，超过核心业务代码 10 倍以上 | `evidence_verification.py` (1535行), `scenario_acceptance.py` (1485行), `evaluator.py` (1143行), `reviewed_evidence.py` (1045行) | 严重稀释开发资源，制造“工程很厚重但核心为空”的假象 |
| **DEF-08** | **P1** | 名不副实 | 无真正 Agent 规划能力；`planner.py` 为 6 行透传，Web 端 LLM 仅为模板句选择器 | `src/p3_core/planner.py:1-6`, `web/model_clients.py:67-79` | 与“Agent”定位不符，真实 LLM 成本/价值未验证 |
| **DEF-09** | **P1** | 指标失真 | `actual_unauthorized_dispatches=0` 在无 socket 观测能力时硬编码为 0；`M7/M10/M12/M13` 恒不可核验 | `src/p3_core/experiments.py:269`, `src/p3_core/http/reviewed_metrics.py:113-130` | 混淆“未观测”与“观测为零”，易引发误判 |
| **DEF-10** | **P1** | 验证数据 | 零真实/外部基准靶场数据，零训练数据，仅依赖同源编写的微型夹具 | `mock_api/core.py`, `http/catalog_fixture.py` | 检出率与误报率无任何外部泛化证据 |
| **DEF-11** | **P1** | 需求分析不周 | 仅支持 `GET` 推断只读，未覆盖 POST 查询、GraphQL、动态字段、JWT/Cookie 会话等真实 API 特征 | `contract.py:47`, `reviewed_contract.py:65` | 真实业务 API 覆盖率极低 |
| **DEF-12** | **P2** | 代码重复 | `strict_json`/`_strict_parse_json`、`_sha256_bytes`、路径防穿越检查在 3–4 个文件重复实现 | `contract.py:10`, `evaluator.py:90,129`, `evidence_verification.py:165,215`, `self_assessment.py:45,60` | 违反 DRY，修复安全漏洞易遗漏副本 |
| **DEF-13** | **P2** | 威胁模型失焦 | 同机无签名 JSON 文件却投入大量代码实现哈希封条、只读 `__slots__` 守卫、`approval_verified=False` 全链路样板 | `src/p3_core/http/authorization.py`, `execution_binding.py` | 无法抵御真正伪造，增加无谓复杂度 |
| **DEF-14** | **P2** | QA/测试异味 | 单元测试直接断言模块/函数的 docstring 措辞 | `tests/test_ir07_architecture_convergence.py:96-118` | 注释变更即导致 CI 失败，不测行为测文案 |
| **DEF-15** | **P2** | CI 脆性 | 硬编码最小测试数 `686`/`31` 和 Windows Chrome 绝对路径 | `tools/verify_offline.py:92,129` | 重构减冗会触发误报，跨平台不可直接运行 |
| **DEF-16** | **P2** | 历史包袱 | 已废弃的 `src/main.py`、`agent_planner.py`、`gateway.py` 及含假 `"EXECUTED"` 的日志仍留在主分支 | `src/main.py`, `src/planner/agent_planner.py`, `evidence/traces/RUN_DEMO_001.json` | 持续误导新开发者与外部审查者 |
| **DEF-17** | **P3** | 关注点混杂 | 课程自评打分脚本 `self_assessment.py` 放在生产核心包 `src/p3_core/` 下 | `src/p3_core/self_assessment.py` | 混淆业务运行库与课程教学工具 |
| **DEF-18** | **P3** | 治理/审批 | 14 个真实 HTTP 验收项全部硬编码为 `PENDING_AUTHORIZATION` 字符串，无真实可执行集成测试 | `src/p3_core/delivery.py:26-34` | 核心风险长期悬空，以“文档待批”掩盖工程未交付 |

---

## 二、 以真实业务为导向的重构与收敛路线图

如果目标是把这个项目从“课程自证脚手架”改造成**真正有业务价值的黑盒授权安全测试工具**，建议按以下优先级大刀阔斧做减法与重构：

### 第一阶段：激进瘦身与单一主线收敛（砍掉 60% 无效复杂度）
1. **删除/归档僵尸代码**：将 `src/main.py`、`src/planner/agent_planner.py`、`src/controller/gateway.py`、`src/p3_core/controller.py`、`src/p3_core/__main__.py`、`tests/ir07_pending_criteria.py` 移出主代码树（Git 历史已足够追溯），同步删除专门守卫它们的测试。
2. **合并 V1/V2 为唯一契约驱动架构**：直接保留 V2 的契约解析思路（`reviewed_contract.py`），淘汰写死 6 条用例的 V1 `contract.py` / `protocol.py` / `mock_api/core.py`。
3. **抽取单一公共安全工具库**：将 `strict_json`、`sha256_bytes`、路径安全校验、脱敏 `Redactor` 收敛为一个 `<150` 行的 `src/p3_core/utils.py`，消除 3–4 处重复实现。
4. **合并元校验层**：将 `evidence_verification.py`、`reviewed_evidence.py`、`evaluator.py`、`scenario_acceptance.py` 合并简化为**一个 300 行以内的轻量报告校验器**，去掉“自己校验自己哈希”的冗余逻辑。将 `self_assessment.py` 移到 `tools/` 或独立仓库。

### 第二阶段：补齐真正的黑盒安全测试核心能力
1. **真正的契约驱动 HTTP 引擎**：支持导入标准 **OpenAPI 3.x** 或简化 JSON 契约，支持 `path_params` / `query` / `headers` 动态渲染，支持 `GET` 以及显式标记为只读的 `POST` 查询接口。
2. **泛化断言规则（去 Canary 化）**：用通用的状态码、JSON Schema 字段存在性、响应差异比对（Differential Check：高权 vs 低权 vs 匿名响应体相似度与敏感字段泄露检测）替代硬编码 Canary 精确匹配。
3. **受控真实网络执行（Loopback / Docker 隔离靶场）**：在本地隔离 Docker 靶场（如 OWASP crAPI / VAmPI 或内置真实 FastAPI 靶场）上跑通全部 14 个 HTTP 场景（超时、截断、重定向、429 限流、撤权中断、并发控制）。

### 第三阶段：重做有统计意义的实验与评估体系
1. **重新设计预算受限实验**：在 **20–50 个端点、包含依赖链与多角色** 的靶场契约上，将预算设为总用例数的 **30%–60%**，真正拉开 `fixed`、启发式风险优先、以及可选 LLM 规划策略之间的覆盖率/检出率/成本差距。
2. **区分“未观测”与“零”**：所有未实际测量的指标（如未走网络时的 `actual_unauthorized_dispatches`）统一返回 `null`，绝不硬编码为 `0`。
3. **清理脆性 CI 门禁**：移除 `minimum = 686`、Windows Chrome 硬编码路径以及所有断言 docstring 文案的测试，改为面向行为与契约的跨平台测试套件。
