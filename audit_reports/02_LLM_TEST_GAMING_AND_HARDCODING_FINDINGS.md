# 02. LLM 应付测试、硬编码、伪独立与代码异味清单

> **2026-12-27 版本校准（只读文档核对）**：本页原审核正文及缺陷编号保留，不是现版全部能力的重新审核。该组报告最迟已随 `18ec24c` 入库，最近既有状态同步截止 `b6098b9`；原始实查基线不能仅由入库 SHA 反推。后续正式工程基线 `a189126` 和仅 README 增量的 `cac95cd` 已包含 [有限契约驱动离线阶段 2](../docs/P3_contract_driven_stage2.md)及[自有本机回环 CLI 阶段 3](../docs/P3_contract_live_lab_stage3.md)，Web 仅复核阶段 3 已有原件。旧 V1 六项契约及 Canary 作为历史兼容保留；任意外部目标、完整 OpenAPI 泛化、原真实目标 14 项验收、结构性缺陷关闭均不能由这些新增入口推定。阶段 3 作者开发验证与普通回归不是独立安全复验，整改后独立安全实跑仍 `NOT_REPERFORMED`；截至 2026-12-27，A/B 仍为未合并候选，网页执行 C 尚未接入。2026-12-28 集成代码树纳入阶段 2 离线工作台及 A 只读授权原型、保留 B 静态设计复核；这些不增加真实网页执行能力，C 仍 BLOCKED_NOT_IMPLEMENTED。阅读下文时以其原审查对象定位，勿把“仅固定模拟／无契约驱动／无真实网络执行”的历史结论机械套用于新版有限入口；也不将部分改进夸大成缺陷全闭合。参见[当前仓库说明](../README.md#阶段-3-网页执行缺口与后续门禁2026-12-27)。

> **状态同步说明（2026-12-26）**：正文保留原始审核时的路径与行号（当时主包名为 `src/p3_core/`，现已迁至 `src/security_core/`）。对照最新代码：
> - **已修复**：`experiments.py` 的 `actual_unauthorized_dispatches` 已改为 `None` + `'NOT_MEASURED'`（`c64000b`）；`scenario_acceptance.py` 畸形豁免单全局掩盖 `FAIL` 已修复；`self_assessment.py` / `execution_binding.py` / Web（`task_snapshot.py`、`task_registry.py`、`local_app.py`）已补齐严格 JSON 有限数与重复键检查（后者直接复用 `contract.strict_json`）；`tests/test_ir07_architecture_convergence.py` 的 `__doc__` 文案断言已替换为行为断言；`tools/verify_offline.py`、`exports.cjs`、`offline.cjs` 已移除单一 Windows Chrome 绝对路径假设。
> - **仍开放**：`contract.py` 固定 6 行 `base_checks()`、`protocol.py` 写死路径与 Canary 断言、`scenario_acceptance.py` 与 `test_ir09e_v2_independent_oracle.py` 的复制矩阵、`reviewed_metrics.py` 不可核验指标、多套 JSON/哈希/路径工具并存，以及 `web/model_clients.py` 模板键名选择定位。

本报告专门列出在源代码与测试代码中直接查实的**硬编码、应付测试、循环自证、复制粘贴与名不副实实现**，全部给出精确文件路径与行号。

---

## 一、 致命硬编码与耦合（无法脱离玩具夹具工作）

### 1.1 配置解析器写死唯一候选集
- **位置**：`src/p3_core/http/contract.py:137-160`
- **事实**：
  ```python
  if (target['scheme'] != 'http' or target['host'] != '127.0.0.1' ...):
      raise InvalidInput('INVALID_TARGET')
  ...
  if candidates != base_checks():
      raise InvalidInput('BASELINE_CANDIDATES_REQUIRED')
  ```
- **问题**：任何增加、删减或修改测试用例的配置都会直接抛出 `BASELINE_CANDIDATES_REQUIRED`。这不是通用校验框架，而是只接受单一固定输入的硬编码检查。

### 1.2 请求构造器忽略传入参数
- **位置**：`src/p3_core/http/protocol.py:25-27`
- **事实**：
  ```python
  paths = {'profile_read': '/v1/profile', 'object_read': '/v1/objects/obj-b',
           'admin_report': '/v1/admin/report?period=demo'}
  target = paths[check.endpoint_id]  # Only the six exact, versioned candidates.
  ```
- **问题**：`HttpCheck` 模型费尽心思解析并校验了 `path_params` 和 `query`（`contract.py:51-60`），但真正构造 HTTP 请求的 `build_request()` **完全没有读取这两个字段**，直接用硬编码字典映射到 `obj-b` 和 `period=demo`。这意味着只要将来引入 `obj-a` 或其他参数，请求就会静默打错目标。

### 1.3 协议断言写死 Mock API 的 Canary 字符串
- **位置**：
  - 生产方：`src/p3_core/mock_api/core.py:125, 129-130, 139`
  - 消费方：`src/p3_core/http/protocol.py:170-177`
- **事实**：`evaluate()` 直接硬编码 `OBJECT_B_CANARY`、`ADMIN_REPORT_CANARY`、`_PROFILE_CANARY`、`owner_id='bob'`、`period='demo'`、`audience='admin'` 并要求 `data == expected`。
- **问题**：被测服务（Mock API）和测试评价器（Protocol）共享同一组魔法字符串，属于典型的**自娱自乐式闭环**，对真实 API 零复用性。

### 1.4 指标与可信标记大面积硬编码
- **位置**：`src/p3_core/http/reviewed_metrics.py:113-130`
  - `M7`（`control_completion`）硬编码为 `NOT_CHECKABLE`
  - `M10`（`audit_completeness`）硬编码为 `NOT_CHECKABLE`
  - `M12`（`local_elapsed`）硬编码为 `NOT_MEASURED`
  - `M13`（`detection_and_false_positive_rates`）硬编码为 `NOT_APPLICABLE`
  - `approval_verified=False, source_authenticated=False, runtime_authorisation_verified=False` 在返回字典中硬编码。
- **位置**：`src/p3_core/experiments.py:269`
  - `actual_unauthorized_dispatches=0,  # This harness cannot create a socket.`
  - 当工具无法观测真实网络发包时，将“实际未授权派发数”写死为 `0`（而非 `None`）在统计语义上是**危险的零值混淆**，下游若直接汇总该字段会产生虚假安全感。
- **全库搜索结果**：`approval_verified` 在 `src/` 下出现 **25 处**，全部是硬编码 `False` 或校验其必须为 `False` 的样板代码。

---

## 二、 伪独立预言机（Copy-Paste Pseudo-Independence）

### 2.1 `scenario_acceptance.py` 声明独立，实则手工抄写 Canary 矩阵
- **位置**：`src/p3_core/scenario_acceptance.py:13-18, 66-124`
- **事实**：模块 docstring 严肃声明：
  > Never imports or calls any product runner, planner, controller, dispatcher, fixture, or product verdict function
  然而紧接着在第 67–124 行定义 `INDEPENDENT_V1_MATRIX`，里面**逐字复制**了产品代码中的 `ALICE_PROFILE_CANARY`、`OBJECT_B_CANARY`、`ADMIN_REPORT_CANARY` 和 6 个用例 ID。
- **本质**：**不 `import` 不等于独立**。这是 LLM 在面对“必须独立评估”提示词时常见的**形式主义规避策略**——把依赖从 `import` 改成复制粘贴，反而制造了隐性漂移风险（一旦 Mock 数据变更，两边 silently 失配）。

### 2.2 V2 独立预言机测试同样手工复制 Canary
- **位置**：`tests/test_ir09e_v2_independent_oracle.py:39-60` 对比 `src/p3_core/http/catalog_fixture.py:51-86`
- **事实**：测试中 `INDEPENDENT_GROUND_TRUTH` 逐条写死了 `DOC_A_CANARY`、`DOC_B_CANARY`、`DIR_A_CANARY`、`DIR_B_CANARY`，测试的实质只是断言 `CatalogFixture` 仍旧返回它写死的那些常量。

---

## 三、 应付定位的 LLM / 历史 Mock 痕迹

### 3.1 `agent_planner.py` 伪造 Token 计数与关键词分支
- **位置**：`src/planner/agent_planner.py:43-65`
- **事实**：
  - 用 `if "扫描" in task_description or "192.168.1.10" in task_description:` 切换两段写死 JSON；
  - 用字符长度公式 `len(task_description) * 2 + 45`、`len(intent_json) * 2 + 15` 估算 Token 用量。
- **历史痕迹**：`evidence/traces/RUN_DEMO_001.json` 甚至记录了 `"status": "EXECUTED"` 和 `"Successfully executed action 'scan' on target '192.168.1.10' using tool 'nmap_lite'."`——典型早期 LLM 生成的假执行日志。

### 3.2 Web 端所谓“真实 LLM 集成”实为模板句选择器
- **位置**：`web/model_clients.py:67-79`
- **事实**：System Prompt 明确禁止模型生成任何自由文本或安全分析，仅允许模型从输入的 `statement_catalog` 中选出已有键名组成 JSON 数组。
- **评估**：这种设计虽然保证了输出安全（不幻觉），但也彻底剥夺了 LLM 的核心价值，完全可以用几行确定性 Python `if-else` 替代，**没有必要为此接入 HTTP LLM 客户端与密钥管理**。

---

## 四、 跨模块严重复制粘贴（违反 DRY 原则）

经源码搜索确认，多处基础工具函数在“独立模块”的旗号下被反复重新实现：

1. **严格 JSON 解析器（3 套并行实现）**：
   - `src/p3_core/http/contract.py:10` — `def strict_json(data):`
   - `src/p3_core/evaluator.py:90` — `def strict_json(blob):`（额外加了手动字符级深度扫描）
   - `src/p3_core/evidence_verification.py:215` — `def _strict_parse_json(blob: bytes):`
   - `src/p3_core/self_assessment.py:60` — 内联实现 `parse(data)` 的 `pairs` / `parse_constant` 钩子
2. **SHA-256 辅助函数（多处重复）**：
   - `src/p3_core/evidence_verification.py:165` — `def _sha256_bytes(data: bytes) -> str:`
   - `src/p3_core/execution_binding.py:57` — `def _sha256_bytes(data: bytes) -> str:`
3. **规范化 JSON 摘要 / 报告哈希（多处重复）**：
   - `src/p3_core/http/contract.py:26`、`execution_binding.py:61`、`evidence_verification.py:169,179`、`reviewed_runtime.py:49`、`self_assessment.py:39`
4. **本地安全路径 / 反符号链接检查（多处重复）**：
   - `src/p3_core/evaluator.py:129`、`src/p3_core/offline_summary.py:16`、`src/p3_core/self_assessment.py:45`

**后果**：安全边界函数（如路径遍历防护、JSON 深度限制）分散在 3–4 个文件里，修复一个漏洞很容易漏掉其他副本。

---

## 五、 工程卫生问题：文档与测试驱动的冗余守卫

- `src/p3_core/delivery.py`、`src/main.py`、`src/p3_core/planner.py`、`src/p3_core/http/strategies.py` 的 docstring 中充斥大量“免责声明式”话术（如 `NOT formally replaced`、`not claimed as experimentally proven optimal`、`Scheme D`、`F-011/F-012`）。
- 并且 `tests/test_ir07_architecture_convergence.py:96-118` 竟然直接用 `self.assertIn("simplicity and explainability", strategies.__doc__)` 这类**断言 docstring 措辞**的测试！
- **QA 严厉批评**：断言 docstring 文案是典型的**应付审查型伪测试**——它不验证任何运行时行为，却把代码注释死死耦合进了 CI 门禁，严重降低可维护性。
