# P3 项目独立架构与 QA 审核总览报告

> **2026-12-27 版本校准（只读文档核对）**：本页原审核正文及缺陷编号保留，不是现版全部能力的重新审核。该组报告最迟已随 `18ec24c` 入库，最近既有状态同步截止 `b6098b9`；原始实查基线不能仅由入库 SHA 反推。后续正式工程基线 `a189126` 和仅 README 增量的 `cac95cd` 已包含 [有限契约驱动离线阶段 2](../docs/P3_contract_driven_stage2.md)及[自有本机回环 CLI 阶段 3](../docs/P3_contract_live_lab_stage3.md)，Web 仅复核阶段 3 已有原件。旧 V1 六项契约及 Canary 作为历史兼容保留；任意外部目标、完整 OpenAPI 泛化、原真实目标 14 项验收、结构性缺陷关闭均不能由这些新增入口推定。阶段 3 作者开发验证与普通回归不是独立安全复验，整改后独立安全实跑仍 `NOT_REPERFORMED`；截至 2026-12-27，A/B 仍为未合并候选，网页执行 C 尚未接入。2026-12-28 集成代码树纳入阶段 2 离线工作台及 A 只读授权原型、保留 B 静态设计复核；这些不增加真实网页执行能力，C 仍 BLOCKED_NOT_IMPLEMENTED。阅读下文时以其原审查对象定位，勿把“仅固定模拟／无契约驱动／无真实网络执行”的历史结论机械套用于新版有限入口；也不将部分改进夸大成缺陷全闭合。参见[当前仓库说明](../README.md#阶段-3-网页执行缺口与后续门禁2026-12-27)。

> **状态同步说明（2026-12-26，对照 `c64000b` 及后续收口）**：本组报告保留原始独立审核正文作为历史记录。仓库已在 `18ec24c` 将主包从 `src/p3_core/` 重命名为 `src/security_core/`；在 `c64000b` 中已修复 `actual_unauthorized_dispatches` 零值混淆（改为 `None` + `NOT_MEASURED`）、`reviewed_snapshot.expected_status` 按名称判断、JSON `parse_float` 溢出及 `build_request` 候选集守卫；后续整改又补齐 `self_assessment` / `execution_binding` / Web `strict_json` 有限数与重复键防护、移除 `tests/test_ir07_architecture_convergence.py` 的 `__doc__` 文案断言、补齐 `test_evaluator.py` UTF-8 读取并改进跨平台 Chrome 发现。**V1 六项固定契约/Canary 耦合、无真实外部 HTTP 执行、元审计层代码占比过高、历史原型留存以及多份 `strict_json` 并行维护等结构性问题仍未解决**，阅读时请勿将已修复的局部项与仍开放的架构项混淆。

> **审核立场与方法论**：本组报告以独立架构师与 QA 负责人视角编写，**刻意排除**项目内所有 AI 生成的总结文档、审核声明、自评结论与运行日志声明（如 `docs/`、`review/`、`README.md` 中的完成度宣称），**仅依据实际源代码、测试代码、工具脚本、原始数据文件以及原始问题边界（`brief/P3_problem_frame.md`）** 进行独立技术判断。

---

## 一、 核心结论

从真实业务与软件工程最佳实践出发，本项目当前的实质是：**一个高度膨胀的“离线元审计/哈希封条/自我证明脚手架”，包裹着一个极小且完全写死的内存玩具模拟器。**

1. **核心业务能力严重空心化**：项目自称“面向软件验收阶段的黑盒授权安全测试 Agent”，但实际可执行核心仅覆盖 **3 个写死的 GET 接口、4 个写死身份、6 条写死检查项**（且 `HttpConfig.parse()` 会直接拒绝任何非这 6 条的候选集合），**没有任何通用黑盒 HTTP 测试能力、没有契约驱动的动态请求构造、没有真实网络执行链路，也没有真正的 Agent 规划能力**。
2. **严重的代码规模倒挂（工程重心错位）**：核心规划/调度/传输模块仅数十行，而用于“验证证据一致性、绑定执行版本、复算自评分数、模拟多轴验收”的元代码高达数千行（单个文件普遍在 650–1,535 行之间）。
3. **存在典型的 LLM 应付测试与伪独立现象**：
   - 判定逻辑与 Mock API 的硬编码 Canary 字符串 1:1 绑定，无法用于任何外部系统。
   - 宣称“独立不依赖产品代码”的验收预言机（`scenario_acceptance.py`）和测试 oracle（`test_ir09e_v2_independent_oracle.py`），实际上是把产品代码中的 Canary 字符串和预期结果**手工复制粘贴**了一份。
   - `build_request()` 直接忽略 `path_params` 与 `query` 参数，写死 URL 映射。
   - 多个核心评价指标（`M7`、`M10`、`M12`、`M13`）与可信标记（`approval_verified`、`source_authenticated`、`runtime_authorisation_verified`）在代码中直接硬编码为不可核验或 `False`。
4. **实验与验证数据不具备真实业务说服力**：`eval/P3_offline_strategy_results.json` 中的 36 次“策略对比实验”本质上是在**预算大于总用例数（8 > 6）的纯内存确定性玩具**上重复跑 3 遍（耗时 ~0.02 秒，`request_count=0`，`llm_calls=0`），既无统计显著性，也无法支撑任何关于固定/动态策略优劣的工程决策。
5. **多轮/多 AI 堆叠导致严重架构分裂与冗余**：仓库内同时共存 4 套互不统属的“运行/控制”轨迹（历史原型 `src/main.py`、旧离线控制器 `src/p3_core/controller.py`、V1 `SimulationRun`、V2 `ReviewedOfflineRun`），以及多处复制粘贴的工具函数（`strict_json` / `_strict_parse_json`、`_sha256_bytes` 等）。

---

## 二、 关键代码规模倒挂对照表

| 模块类别 | 代表文件 | 约行数 | 实际职能 |
| :--- | :--- | ---: | :--- |
| **实际规划/调度/传输** | `src/p3_core/planner.py` | 6 | 透传列表（无推理、无规划） |
| | `src/p3_core/dispatch.py` | 27 | 简单离线分派桩 |
| | `src/p3_core/http/strategies.py` | 28 | 顺序遍历 / 先 DENY 后 ALLOW |
| | `src/p3_core/http/transport.py` | 31 | 内存字节数组模拟传输 |
| **硬编码契约与 Mock API** | `src/p3_core/http/contract.py` | 155 | 写死 3 接口 / 4 身份 / 6 用例 |
| | `src/p3_core/http/protocol.py` | 195 | 写死路径与 Canary 断言 |
| | `src/p3_core/mock_api/core.py` | 140 | 写死 4 个目标与 Canary 响应 |
| **膨胀的元审计/自证层** | `src/p3_core/evidence_verification.py` | 1,535 | 校验自身产出的 JSONL/manifest |
| | `src/p3_core/scenario_acceptance.py` | 1,485 | 复制粘贴矩阵后的“独立”场景验收 |
| | `src/p3_core/evaluator.py` | 1,143 | 封闭离线记录规则评审器 |
| | `src/p3_core/http/reviewed_evidence.py` | 1,045 | V2 独立多轴证据校验 |
| | `src/p3_core/http/reviewed_runtime.py` | 821 | V2 离线内存运行时 |
| | `src/p3_core/experiments.py` | 655 | 合成实验与配对统计框架 |
| | `src/p3_core/execution_binding.py` | 643 | Git/文件 SHA-256 绑定记录 |

> **架构师判断**：用于**自证与格式防伪**的代码量，是核心**安全测试业务逻辑**的 **10 倍以上**。对于一个定位为“黑盒授权安全测试 Agent”的项目，这是典型的**过度防御与元工程失控（Meta-Engineering Bloat）**。

---

## 三、 本组审核文档索引

1. [01_ARCHITECTURE_AND_REQUIREMENTS_AUDIT.md](01_ARCHITECTURE_AND_REQUIREMENTS_AUDIT.md) — 从需求与真实业务出发的架构合理性、必要性与多代堆叠审核。
2. [02_LLM_TEST_GAMING_AND_HARDCODING_FINDINGS.md](02_LLM_TEST_GAMING_AND_HARDCODING_FINDINGS.md) — 逐文件逐行号的硬编码、应付测试、伪独立预言机、代码重复与僵尸模块清单。
3. [03_DATA_EXPERIMENTS_AND_QA_AUDIT.md](03_DATA_EXPERIMENTS_AND_QA_AUDIT.md) — 实验数据（36 组结果）、验证数据、训练数据缺口与测试体系独立审核。
4. [04_COMPREHENSIVE_DEFECT_REGISTER_AND_ROADMAP.md](04_COMPREHENSIVE_DEFECT_REGISTER_AND_ROADMAP.md) — 全量缺陷登记表（P0–P3）与真实业务导向的重构/收敛建议路线图。
