# P3-CORE-R1 缺陷确认与有限整改登记

记录日期：2026-12-09。输入为负责人当日提供的静态源码审查（F01–F08）。本表是**独立核实结论**：逐项读取源码、测试、RC2 规格与 V2 契约后重新分类，不把审查意见直接当作已确认缺陷。

## 1. 版本与基线

| 项 | 值 |
|---|---|
| 冻结交付基线 | `7b28fbc6096c439fac24cd0f7a204afae772d1a6`（`docs(delivery): 完善课程交付索引与第三章评价摘要`） |
| 本轮源码改动所在提交 | `b6d00141b9da159dedd6f94cf151ef7d603af4b7`（负责人提交；消息为 `feat: 初始化 REA v0.2.6 Gitee 远程参考评价桌面版`，其内容即本轮 4 个 V2／预检源码文件，消息与内容不对应，需负责人决定是否另行更名） |
| 本轮测试与文档改动 | 未提交的工作区变更 |
| 历史实验与评价结果 | 未改动，未重跑 |

源码改动提交后 HEAD ≠ 冻结基线，但冻结提交对象仍完整可追溯（`7b28fbc` 为 `b6d0014` 的父提交），历史未被覆盖。

## 2. 逐项分类

| ID | 审查主张 | 结论 | 核实依据 | 处理 |
|---|---|---|---|---|
| F01 | V2 泄漏判定方向反了：真实泄漏判不出，5xx 反而误报 | CONFIRMED | 契约把 DENY 候选绑定到 401/403 规则（`reviewed_contract.py` 的 `candidate()`），`build_snapshot` 又要求夹具返回 `rule.expected_fields`，故该字段是拒绝体。`evaluate_v2` 却用 `fields == rule.expected_fields` 判 `CONFIRMED_DISCLOSURE`，真实泄漏（200 + 受保护字段）落到 `UNEXPECTED_RESPONSE`，5xx + 拒绝体被判 `FAIL` | 已整改：DENY 的 200 改为与 `control_id` 所指 ALLOW 规则的受保护字段比较；5xx 一律 `SERVER_ERROR`；投影改用对照规则字段 |
| F02 | 独立验证器接受 5xx 的“确认泄漏” | CONFIRMED | `reviewed_evidence._assertion_issue` 的 `server_disclosure` 分支显式允许 `CONFIRMED_DISCLOSURE` 使用 500–599 | 已整改：删除该放行。精确边界：此判定位于结论层（`_verified_metric_facts` → `reviewed_metrics`），`verify()` 的六轴本来就不判定结论语义，本次未改变该分层 |
| F03 | 并发撤权与事件发布竞态，合法运行可能生成不可验证证据 | CONFIRMED | `_prepare`/`_accept` 在 gate 内提交、gate 外发事件；`revoke` 的中止事件同样在 gate 外。撤权可先落 `cancelled`/`aborted`，校验器判 `CANCEL_WITHOUT_PREPARED`/`DELIVERY_WITHOUT_ACCEPT`；`_accept` 在 gate 外读 `self._ledger.wire_sha256`，撤权已置 `None` 时抛 `AttributeError`→`RUNTIME_ERROR` | 已整改：序号分配与写盘同一临界区；停止事件等待其依赖的准备/接受事件落盘后再写；`_accept` 在 gate 内捕获 ticket 与摘要 |
| F04 | `finalize` 不冲刷停止队列，counters 与事件不一致 | CONFIRMED | `_stop_locked` 只入队，仅 `_drain_stop_events` 写事件；`poll()` 触发停止后直接 `finalize()` 时队列未冲刷 | 已整改：`finalize()` 封存报告前统一 drain；无法落盘的项由 `unpersisted_event_kinds` 如实披露 |
| F05 | `submit_id` 对未知 `check_id` 无长度/字符限制 | CONFIRMED | 仅校验“非空 str”，原文写入 `reviewed_proposal_registered.candidate`；超长值使单行事件超过校验器 65536 字节上限（`_load`），证据不可验证 | 已整改：按 `identifier()`（1–80，`[A-Za-z0-9_.-]`）校验，不合规即 `INVALID_PROPOSAL` 且不回显原文 |
| F06 | V2 证据 `report_sha256` 绑定依赖调用方传 `BoundedEvidence` | CONFIRMED | 仅 `BoundedEvidence.finish` 补 `report_sha256`；`JsonlEvidence.finish` 只补 `events_sha256`，而校验器强制要求该字段 | 已整改：运行器在 `finalize()` 自行计算并写入 Manifest |
| F07 | preflight 在 owner 授权链无效时仍报“已观察到人工审核” | CONFIRMED | `role=delegate` 缺 `delegation_ref` 只 `add` 问题、未置 `reviewed=False`；`human_review_observed = reviewed and cfg is not None` 因此可为真 | 已整改：`delegate` 缺引用与 `owner` 多余引用均置 `reviewed=False`（`execution_allowed` 原本恒为 False） |
| F08 | reviewed 契约不检查 `candidates` 数量与 `max_checks` 关系 | NOT_CONFIRMED | 现行规格已定义两者独立：`docs/P3_reviewed_evidence_v2.md` §5.1“候选全集和预算分别取自快照。4 项候选配 max_checks=2、4、8 均有效。预算耗尽后的提案拒绝不新增槽位，也不改变候选全集”。未完成集合由 `unperformed_approved_candidates` 显式表达 | 不整改，不改变预算策略 |

## 3. 验证结果

| 项 | 结果 |
|---|---|
| 整改前全量回归 | `Ran 625 tests` → OK |
| 整改后全量回归 | `Ran 635 tests` → OK（新增 10 项） |
| 基线对照（新测试跑在冻结源码上） | 9 项运行/协议/预检测试在 `7b28fbc` 上全部失败；F02 指标测试在基线上为 `'OK' != 'NOT_CHECKABLE'` |
| 环境说明 | 本会话 `workspace-write` 沙箱在初始化阶段即失败（`SetNamedSecurityInfoW` Win32 5），命令经逐次批准的完整访问权限执行；测试为本地离线合成数据，未访问网络或外部目标 |

## 4. 仅登记、未整改（低优先级）

审查报告的低优先级项不在本轮范围：历史原型 `src/main.py`、`src/controller/gateway.py`、`src/planner/agent_planner.py` 的入口语义；`controller.py` 中 `planning_start` 被立即覆盖与 `type(planner) is FixedPlanner` 的子类误判；`identity_verified` 默认 `True` 使 `UNVERIFIED_FIXTURE_IDENTITY` 分支不可达；`audit.verify_run` 使用非严格 JSON；`acceptance.py`／`delivery.py`／`offline_summary.py`／`self_assessment.py` 中硬编码的 14 项与 100 分。这些不构成本轮结论变更，留待后续单独授权。

## 5. 对现有证据的影响

仓库内 `evidence/` 与历史 `Evidence/` 中没有 `reviewed-offline-simulation` 或 `p3-reviewed-evidence-v2` 记录（已检索确认），本轮 V2 改动不改变任何已归档证据的验证结果；V1 `evaluate()` 与旧六轴校验未改动。课程评分、GAP 状态与历史审查记录均未修改。