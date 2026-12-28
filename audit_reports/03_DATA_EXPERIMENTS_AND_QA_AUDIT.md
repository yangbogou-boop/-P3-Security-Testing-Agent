# 03. 实验数据、验证数据与测试体系独立审核

> **2026-12-27 版本校准（只读文档核对）**：本页原审核正文及缺陷编号保留，不是现版全部能力的重新审核。该组报告最迟已随 `18ec24c` 入库，最近既有状态同步截止 `b6098b9`；原始实查基线不能仅由入库 SHA 反推。后续正式工程基线 `a189126` 和仅 README 增量的 `cac95cd` 已包含 [有限契约驱动离线阶段 2](../docs/P3_contract_driven_stage2.md)及[自有本机回环 CLI 阶段 3](../docs/P3_contract_live_lab_stage3.md)，Web 仅复核阶段 3 已有原件。旧 V1 六项契约及 Canary 作为历史兼容保留；任意外部目标、完整 OpenAPI 泛化、原真实目标 14 项验收、结构性缺陷关闭均不能由这些新增入口推定。阶段 3 作者开发验证与普通回归不是独立安全复验，整改后独立安全实跑仍 `NOT_REPERFORMED`；截至 2026-12-27，A/B 仍为未合并候选，网页执行 C 尚未接入。2026-12-28 集成代码树纳入阶段 2 离线工作台及 A 只读授权原型、保留 B 静态设计复核；这些不增加真实网页执行能力，C 仍 BLOCKED_NOT_IMPLEMENTED。阅读下文时以其原审查对象定位，勿把“仅固定模拟／无契约驱动／无真实网络执行”的历史结论机械套用于新版有限入口；也不将部分改进夸大成缺陷全闭合。参见[当前仓库说明](../README.md#阶段-3-网页执行缺口与后续门禁2026-12-27)。

## 一、 实验数据审核（`eval/P3_offline_strategy_results.json`）

对实际实验输出文件 `eval/P3_offline_strategy_results.json`（2,588 行，36 条 run 记录）进行直接数据审查，结论为：**该实验设计在统计与业务意义上基本无效，无法支撑“固定 vs 动态策略”的真实工程决策。**

### 1.1 数据构成核查
- **总记录数**：36 条（3 次重复 × 2 种策略 `fixed`/`dynamic` × 6 个场景）
  - 无故障（`"fault": null`）：24 条（4 种模式 × 2 策略 × 3 重复）
  - 畸形响应故障（`"fault": "malformed"`）：6 条
  - 超时故障（`"fault": "timeout"`）：6 条
- **执行事实**：所有记录中 `request_count = 0`、`llm_calls = 0`、`provenance = "NO_NETWORK_SIMULATION"`、`preparation_and_review_seconds = null`。
- **单次运行耗时**：`local_elapsed_seconds` 约 **0.019–0.021 秒**，`planning_seconds` 约 **0.000058 秒（58 微秒）**。这纯粹是本机 Python 内存对象调用与写文件耗时，与真实网络 RTT、并发、限流或 LLM 延迟毫无关系。

### 1.2 核心实验设计缺陷
1. **预算大于总用例数，消除了策略核心权衡**：
   - `budget.max_checks = 8`，而总候选检查数只有 **6**。
   - 因此无论 `fixed` 还是 `dynamic`，在无故障场景下都**完整执行了全部 6 条用例**（`coverage = 6/6`、`model_request_count = 6`、零剪枝），两策略在覆盖率、检出率、误报数、请求总数上**必然完全相同**。
2. **确定性算法重复跑 3 遍没有统计意义**：
   - 整个 `SimulationRun` 使用内存 `MemoryTransport`、固定顺序与确定性 Mock，没有任何随机性、网络抖动或并发竞态。
   - `repeats = 3` 产生的只是 3 份一模一样的顺序和结果（对 `order` 与 `detected` 来说有效样本量仍是 **1**），无法计算置信区间或显著性检验。
3. **预设结论残留与口径冲突**：
   - `eval/P3_offline_strategy_results.json:2581` 直接包含 `"decision": "KEEP_FIXED_PENDING_REAL_EVIDENCE"`；而新代码 `src/p3_core/experiments.py:517` 又改成 `overall_selection=None`、`empirical_winner` 由统计函数动态计算——说明仓库内**存量实验文件与当前代码协议已经不一致**。
4. **“首异常位置”指标受位置绑定故障注入扭曲**：
   - 在 `experiments.py:180,212` 中，默认 `fault_binding='position'` 且 `fault_position=1`，这会把 `malformed`/`timeout` 永远注入到**任意策略执行的第 1 个用例**上。此时比较 `first_anomaly_position` 纯属循环论证（永远是 1）。
5. **零值混淆**：
   - `experiments.py:269` 在纯内存 harness 下硬编码 `actual_unauthorized_dispatches=0`，与“实际发包并观测到 0 次越权”混用同一整数类型，容易误导统计报告。

---

## 二、 训练数据与验证数据审核

以真实业务与 AI/Agent 评估最佳实践衡量：

1. **训练数据**：**完全不存在**。项目未使用微调模型，也无提示词/策略迭代所依赖的标注语料集或真实 API 轨迹库。
2. **验证数据 / 外部基准严重不足**：
   - 全部“验证数据”仅来自项目自己编写的 2 个微型合成内存夹具：
     - V1：`mock_api/core.py`（3 个端点、4 个身份、6 条检查）
     - V2：`catalog_fixture.py`（2 个场景：`documents`/`directories`，共 16 个 ACL 单元格）
   - **缺乏外部真实样本**：没有基于开源靶场（如 OWASP crAPI、VAmPI、DVWA 等）或真实脱敏 OpenAPI 契约的验证数据，因此**检出率（100%）、误报率（0%）在真实世界毫无外推效力**。
   - **缺乏负样本多样性**：缺少 GraphQL、POST/PUT/DELETE、JWT 过期/算法混淆、嵌套路径参数、批量 ID 枚举、速率限制（429）、间歇性 5xx 等真实 API 常见场景。
3. **验证数据污染风险（同源构建）**：
   - 夹具、协议解析器、契约定义、验收预言机全部由同一套简化假设驱动，属于**“自己出题、自己答题、自己改卷”**，无法暴露未知边界缺陷。

---

## 三、 测试体系与 QA 门禁审核

### 3.1 优点（客观认可）
- 未发现 `assertTrue(True)` 等极端低级作弊断言；
- `tools/verify_offline.py:63-78` 使用了 `sys.addaudithook` 拦截意外的 `socket.*`、`subprocess.Popen`、`os.system` 和非临时目录 SQLite 访问，离线隔离机制本身设计严谨；
- 负例/反例覆盖意识较强（如畸形 JSON、重复键、截断、超长响应、撤权并发竞态等）。

### 3.2 严重 QA 缺陷
1. **测试套件比例失衡**：`tests/` 目录中大量篇幅集中在测试“元验证器”和“版本绑定”（例如 `test_ir09a_business_evaluation.py` 约 1,059 行、`test_reviewed_runtime.py` 约 957 行、`test_reviewed_evidence.py` 约 885 行、`test_ir09d_experiments_and_binding.py` 约 793 行），而真正的安全测试功能（端到端 HTTP 实测、复杂权限矩阵组合、真实目标兼容性）测试覆盖率为 **0**。
2. **脆性的硬编码 CI 门禁**（`tools/verify_offline.py`）：
   - L92：`minimum = 31 if web else 686` — 硬编码最小用例发现数。正常重构合并重复测试反而会导致验证脚本报错失败。
   - L129：`C:/Program Files/Google/Chrome/Application/chrome.exe` — 硬编码 Windows 路径，在 Linux/macOS CI 或 Edge 环境下直接失效。
3. **断言实现细节与文案**：
   - `tests/test_ir07_architecture_convergence.py:96-118` 直接断言函数/模块的 docstring 是否包含特定英文短语（如 `"simplicity and explainability"`、`"deferred V2"`），属于无效且脆弱的测试。
4. **重复维护的兼容测试别名**：
   - `tests/ir07_pending_criteria.py` 仅作为 `CorePendingAcceptanceCriteria` 的导入别名保留在测试目录中，增加发现与理解成本。
5. **“零跳过”但本质跳过真实世界**：
   - `tools/verify_offline.py:102` 严厉禁止 `result.skipped`，但包括 14 个真实 HTTP 验收用例在内的所有网络测试都被放在 `integration_plan()` 里标为 `PENDING_AUTHORIZATION` 字符串常量，压根没写进可执行测试中，因此 CI 全绿掩盖了**核心端到端能力 0% 完成**的事实。
