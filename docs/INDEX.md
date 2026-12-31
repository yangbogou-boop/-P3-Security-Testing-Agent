# 面向软件验收的授权安全测试与证据复核 Agent · 项目文档索引

新增独立重构入口：[契约驱动离线验证（阶段 2）](P3_contract_driven_stage2.md)，适用于独立合成契约、范围选择和源字节关联复核；不替代历史 V1 主线。
[自有环回教学 HTTP 实验（阶段 3）](P3_contract_live_lab_stage3.md)：显式实际范围确认、独立 Controller 和真实观察证据；不批准外部目标。

这是唯一的仓库级文档导航入口；[项目总体说明](../README.md)介绍产品，[开发规则](../AGENTS.md)约束开发。下列专项索引只负责各自范围，不替代规范、ADR 正文、原始证据或人工批准。

[Web 平台使用说明](../web/README.md)提供静态证据浏览、本机任务管理、Mock 分析、报告导出，以及契约测试工作台（仅三套合成样例的显式预览、内存运行与八件证据归档，不执行真实 HTTP）、阶段 3 PREVIEW_ONLY 授权交互原型与已有工件只读复核的入口。

整改前提交为 `eba1e1b7fe584331573aa3348c3b3fa9e89cebd1`。当前工程规格仍为 V1.0-RC2，受限交付包括 V1 离线模拟与只读评价、独立阶段 2 契约驱动离线入口、独立阶段 3 自有本机回环教学 CLI 与 Web 已有证据复核。2026-12-28 集成代码树包含已通过 2026-12-27 B 静态设计复核的 A 原型；不生成真实审批或实施执行。阶段 3 独立安全实跑复验 NOT_REPERFORMED；Web 真实执行未接入（C 为 BLOCKED_NOT_IMPLEMENTED）。原真实目标 HTTP 的 14 项验收仍为 `PENDING_AUTHORIZATION`，见[状态清单](../eval/P3_http_integration_status.json)。C-3D 独立未派发证明仍为 `UNAVAILABLE`。旧测试数量按记录的阶段和版本阅读。

- **2026-12-30 答辩整改候选**：[老师意见—证据—缺口矩阵](../review/P3_teacher_feedback_independent_validation_20261230.md)、[教师/独立评阅者复跑指南](P3_teacher_reproduction_guide.md)、[双向对抗组发现矩阵](../review/P3_bidirectional_findings_matrix_20261230.md)、[独立被测对象桌面评估](P3_independent_target_feasibility_20261230.md)、[Gitea 准入准备与兼容性缺口](P3_gitea_admission_readiness_20261230.md)、[当日实际离线与原件复核记录](../review/independent_validation_20261230/validation_record.json)。不改变既有真实测试、独立复验和教师签署的未完成状态。

- **2026-12-31 候选证据补充**：[真实软件接入准备与证据归档](P3_gitea_local_runtime_evidence_20261231.md)、[三份官方契约静态验收](P3_independent_contract_static_acceptance_20261230.md)、[原 Gitea 发布网站契约阻塞记录](P3_gitea_contract_static_acceptance_20261230.md)。官方软件普通本地运行已观察，不代表 P3 真实安全测试或独立安全复验；原始运行工件尚未交付入仓。[本人授权事实补记](P3_gitea_local_runtime_evidence_20261231.md#本人授权事实补记)仅登记有限时段的本人确认，不改变正式验收状态。

- [真实第三方安全试验尚未开展的原因说明（2026-12-31）](P3_real_test_blocker_20261231.md)：教师复核入口，集中说明已完成工作、尚未开展的原因及后续可独立检查的准入条件；不改变正式验收状态。

- [答辩后双向对抗组证据再评价（2026-12-31）](../review/P3_peer_reassessment_20261231.md)：P3→P1 与 P1→P3 两方向原件回读、摘要核验及限定历史评价；列明已有反证、证据不足及待关闭问题，未重新实跑，不公开受控原件。

## 按任务查找

首次阅读建议：项目总体说明 → 开发规则 → 本页选择任务 → 相关需求与设计 → 实现／验证 → 证据及限制。

| 我要查找 | 追踪入口 | 结果与复核入口 |
|---|---|---|
| 授权控制与未批准候选拒绝 | [任务链 A](../eval/P3_requirement_traceability.md#任务链-a授权拒绝)：需求、设计、Controller／HTTP 模型及具体测试 | [第三章两批原件](../eval/P3_experiment_evidence_index.md#仓库内实验与原件)，保留首次失败和修复后 R01 |
| Fixed／Dynamic 对照与取舍 | [任务链 B](../eval/P3_requirement_traceability.md#任务链-bfixeddynamic)：策略、实验分析、用户决定及重评条件 | [ADR 与设计导航](../design/README.md)、[第四章证据](../eval/P3_experiment_evidence_index.md#仓库内实验与原件) |
| 评价 Agent 的实现、输出和复核 | [任务链 C](../eval/P3_requirement_traceability.md#任务链-c评价-agent)：规则、只读设计、实现与校准 | [历史输出归档](../eval/P3_experiment_evidence_index.md#评价与兼容性输出归档)、[六项业务情境入口](../src/security_core/scenario_acceptance.py)（`python -m security_core.scenario_acceptance --run <dir> --all`） |
| 课程交付及人工审核 | [课程交付索引](../review/P3_course_delivery_index.md)：章节、材料、复核与未完成事项 | 不把文件存在、可访问、有来源和人工批准合并为一个状态 |

2026-11-09 用户决定暂时保留 Fixed 为默认，Dynamic 继续作为对照；2026-11-16 建立[历史消息摘录](../review/P3_fixed_decision_source_excerpt_20261116.md)与[核验记录](../review/P3_fixed_decision_verification_20261116.md)，项目负责人同日接受该归档及其限制，并[正式接受 ADR-005 的有限范围内部工程决定](../review/P3_adr005_acceptance_20261116.md)。损坏原件未恢复；该接受不代表 C-02 完成、REQ-021 正式验收、教师批准或真实 HTTP 授权。

## 规格与授权（Specification）

- [RC2 工程候选基线](../brief/P3_specification_v1.0-rc2.md)定义需求、计数、终态和证据；[授权边界](../brief/P3_authorization_boundary.md)定义执行条件；[工程治理](../brief/P3_decision_governance.md)说明审批及责任。背景见[问题框架](../brief/P3_problem_frame.md)。
- [HTTP 契约草案](../brief/P3_http_contract_draft.md)描述合成接口、权限矩阵和 schema，离线实现见 [HttpConfig](../src/security_core/http/contract.py)。
- [RC1](../brief/P3_specification_v1.0-rc1.md)为历史快照，活动要求采用 RC2。正式课程与实际目标许可按治理材料核验。

## 决策（ADR）与架构（Architecture Design）

按用途与正文状态查找，见[设计专项索引](../design/README.md)；历史 Proposed 段落与正文当前状态的区别在那里说明。

- Accepted：[001 Planner／Controller 分离](../design/ADR_001_controller_split.md)、[002 黑盒 API 范围](../design/ADR_002_black_box_api_scope.md)、[003 本地执行与证据](../design/ADR_003_local_execution_and_evidence.md)、[004 派发与取消](../design/ADR_004_http_dispatch_and_cancellation.md)、[005 固定与证据优先策略](../design/ADR_005_deterministic_strategy_comparison.md)（2026-11-16，**仅限当前离线模拟工程基线的内部工程决定**；见[正式接受记录](../review/P3_adr005_acceptance_20261116.md)）。
- 当前无正文仍为 Proposed 的 ADR。ADR-005 的 2026-10-19 Proposed 原文作为历史状态保留在其正文末段，不覆盖当前状态。负责人取舍记录与 ADR 正式状态分别管理；ADR-005 的接受不代表 C-02 完成、REQ-021 正式验收、教师批准或真实执行授权。
- 实现参考：[HTTP 接入](../design/P3_http_integration_design.md)、[C-3C 生命周期](../design/P3_supervisor_lifecycle.md)、[C-3D 离线可信宿主](../design/P3_c3d_trusted_host_integration.md)。文中候选、待审核和测试数量按撰写时点解释。

## 开发规则（Harness）与运行手册（Runbook）

- [AGENTS.md](../AGENTS.md)是当前开发规则，含安全约束、模块定位及验证命令。[Project Harness 草案](P3_project_harness.md)解释开发 Agent 与产品权限分工，其中“未发现 AGENTS.md”及 278 项测试属于 2026-10-28 快照。
- [离线交付手册](P3_offline_delivery.md)提供正式离线主线（V1 `delivery offline`，默认 Fixed、无 LLM）及研究/校验子命令参数、退出码、证据、重置与恢复，入口为 [delivery.py](../src/security_core/delivery.py)。环境为 Python 3.9+ 与标准库。旧 `python -m security_core` 为历史兼容入口，`src/main.py` 及配套目录已退出正式入口（历史原件只读保留）；[旧 V2 审核运行时说明](P3_reviewed_runtime_v2.md)暂缓正式替代 V1，仅作兼容读取与库级隔离验证；[新阶段 2](P3_contract_driven_stage2.md)与[阶段 3](P3_contract_live_lab_stage3.md)各有独立显式入口。
- [独立评价手册](P3_minimal_evaluator.md)说明 [evaluator.py](../src/security_core/evaluator.py)的 DENY、BUDGET、REVOKE 规则与校准。[参考自评手册](P3_self_assessment.md)说明冻结的 `P3-SELF-ASSESSMENT-001 v0.1` 与人工条件（仅作教学参考，不承担正式发布或独立评价职责）。
- [外部独立评阅资料的只读核验与复核](P3_independent_review_materials.md)：单独钉住规则、索引与观察原件，核对材料身份及有限标量比较；仅合成校准，不认证外部身份、不生成真实执行或正式通过结论。
- [伙伴复现指南](../review/P3_peer_reproduction_guide.md)按版本定位输入与证据。伙伴执行需独立记录。

- [OpenAPI 契约清点（只读桌面评估）](P3_contract_inventory_readonly.md)：独立、有限的本地规范聚合统计和差距提示，不生成授权、请求或执行结论。

## 验收与追踪（Evaluation）

| 验证目标 | 规范与评价 | 实现和测试 | 记录 |
|---|---|---|---|
| 需求与场景覆盖 | [GWT](../eval/P3_GWT_scenarios.md)前半为活动场景，末段为旧扫描原型 | [需求追踪](../eval/P3_requirement_traceability.md)包含实现和测试映射 | [早期离线验证](../eval/P3_offline_core_validation.md)、[C-3D 演示计划](../eval/P3_c3d_offline_demo_plan.md)，258 项属于 C-3C |
| 授权拒绝与留痕 | [第三章评价卡](../eval/P3_evaluation_observability_card.md) | [Controller](../src/security_core/controller.py)、[HTTP 模型](../src/security_core/http/machine.py)、[证据契约测试](../tests/test_host_evidence_contract.py)、[评价器测试](../tests/test_evaluator.py) | 下文两次运行，保留首次失败与修复后结果 |
| Fixed／Dynamic 比较 | [第四章实验分析](../eval/P3_engineering_experiment.md) | [实验入口](../src/security_core/experiments.py)、[策略回归](../tests/test_remaining.py) | [36 次历史汇总](../eval/P3_offline_strategy_results.json)、[归档索引](../evidence/course_ch04/strategy_history_36/README.md) |
| HTTP 验收准备 | [验收计划](../eval/P3_http_acceptance_plan.md)、[许可核验卡](../eval/P3_c3_authorization_checklist.md) | [HTTP 核心回归](../tests/test_http_core.py)、[C-3 预检回归](../tests/test_c3_preflight.py) | [真实状态](../eval/P3_http_integration_status.json)，与离线回归分别记录 |

## 原始证据（Evidence）

[实验与评价证据索引](../eval/P3_experiment_evidence_index.md)登记批次、需求、来源、访问状态和限制。2026-11-16 已将评价Agent历史输出、兼容性结果和C-3C历史日志按字节原样移交仓库内，逐件摘要见各目录`INVENTORY_SHA256.json`；原件仍留私有来源目录，本机绝对路径不作为可移交链接。

- 第三章首次执行的[评价约定](../evidence/course_ch03/eval_20261028_01/evaluation_agreement.md)和[原始文件清单](../evidence/course_ch03/eval_20261028_01/file_inventory.json)。
- 修复后执行的[评价约定](../evidence/course_ch03/eval_20261028_02/evaluation_agreement.md)和[原始文件清单](../evidence/course_ch03/eval_20261028_02/file_inventory.json)。R01 的[事件](../evidence/course_ch03/eval_20261028_02/artifacts/run_ce4b0027ae024f05a72d81173c9f05e2/events.jsonl)、[报告](../evidence/course_ch03/eval_20261028_02/artifacts/run_ce4b0027ae024f05a72d81173c9f05e2/report.json)、[Manifest](../evidence/course_ch03/eval_20261028_02/artifacts/run_ce4b0027ae024f05a72d81173c9f05e2/manifest.json)可逐项关联。
- 第四章[108 个原件清单](../evidence/course_ch04/strategy_history_36/archive_manifest.json)。历史执行版本为 `NOT_FULLY_BOUND`，归档提交仅用于定位原件。
- 第三章评价Agent历史输出（2026-11-04）已归档为[eval_20261104_evaluator](../evidence/course_ch03/eval_20261104_evaluator/README.md)，含九次单规则、bundle、执行记录、校准输入与历史输入副本；逐件摘要见[移交清单](../evidence/course_ch03/eval_20261104_evaluator/INVENTORY_SHA256.json)。九次退出码0不等于九次全部PASS。
- 整改兼容性（2026-11-11）已归档为[eval_20261111_compat](../evidence/course_ch03/eval_20261111_compat/INVENTORY_SHA256.json)；两版复用同一baseline产品输入，不是两次独立复现。
- C-3C历史测试日志（2026-10-22）已归档为[c3c_supervisor_20261022](../evidence/course_ch03/c3c_supervisor_20261022/INVENTORY_SHA256.json)；258项为阶段历史数量，执行版本为`3199b3f + 当时工作区增量`，不是当前HEAD重新执行。
- IR-10 最终版本验收样例（3 组共 12 份原件，实际执行于源码提交 `d1ba5fc179b1f3a18f62d00e7e26bd26aa33d69c`）归档于[IR-10 验收归档清单](../evidence/ir10_final_acceptance/INVENTORY_SHA256.json)（与历史 36 组 `NOT_FULLY_BOUND` 分离；非新大规模对照实验）。
- 独立复审与缺陷台账：[独立复审综合报告](independent_review/independent_review.md)（含第 20 节 IR-10 验收记录）、[统一缺陷登记表](independent_review/findings_register.csv)（30 项：28 工程关闭 / 2 开放：`IR-F-019`、`IR-F-021`；全部 `待负责人复核`）。

## 审查（Review）与历史报告（Historical Report）

- [历史独立架构与 QA 审核总览](../audit_reports/00_EXECUTIVE_AUDIT_SUMMARY.md)、[需求与架构](../audit_reports/01_ARCHITECTURE_AND_REQUIREMENTS_AUDIT.md)、[硬编码与伪独立](../audit_reports/02_LLM_TEST_GAMING_AND_HARDCODING_FINDINGS.md)、[实验与 QA](../audit_reports/03_DATA_EXPERIMENTS_AND_QA_AUDIT.md)、[缺陷登记与路线图](../audit_reports/04_COMPREHENSIVE_DEFECT_REGISTER_AND_ROADMAP.md)：按历史审查基线、2026-12-26 局部整改和后续阶段 2/3 的有限能力分读。不将报告旧正文视为现版全部功能，也不由新增能力推定缺陷全部关闭。
- [阶段 2/3 原件归档与交付限制](P3_contract_live_lab_stage3.md#原件归档与交付限制2026-12-27)：分开已有作者观察、公开仓库可见原件和独立实跑复验；F2 私有日志另见 [Harness](P3_project_harness.md#6b-4-可用性证据与执行边界)。

[课程交付与复核导航](../review/P3_course_delivery_index.md)汇总第一至四章及评价 Agent 材料，沿用既有章节清单，不重复维护其细项。

- 课程材料：[第一章 GWT](../review/P3_course_ch01_GWT.md)、[阅读测试](../review/P3_course_ch01_AI_reading_test.md)、[第二章 Pack 映射](../review/P3_spec_harness_pack_index.md)、[第二章完整性](../review/P3_ch02_completeness_check.md)。阅读测试按记录中的旧 AGENTS 版本与哈希复核。
- [AI 使用与责任](../review/P3_ai_usage_and_responsibility.md)、[开发任务卡](../review/P3_development_task_cards.md)保留各自的来源与时点。Word/PDF 课程交付格式按教师要求另行处理。
- 历史总览：[阶段覆盖](../review/P3_stage_report_coverage.md)、[需求](../review/P3_requirements_summary.md)、[架构](../review/P3_architecture_summary.md)、[离线工程](../review/P3_offline_engineering_summary.md)。旧 README 的阶段综述可用 `git show eba1e1b:README.md` 查看。
- 阶段审核：[HTTP 设计](../review/P3_http_design_review.md)、[无网核心](../review/P3_http_offline_core_review.md)、[模拟 API](../review/P3_mock_api_c1_review.md)、[后续工程](../review/P3_remaining_development_review.md)、[C-3A/B 预检](../review/P3_c3_preflight_review.md)、[C-3C 监督](../review/P3_c3_supervisor_review.md)、[C-3D 实现](../review/P3_c3d_implementation_review.md)。
- 本轮集中整改（2026-12-09）：[R1 缺陷确认与有限整改登记](../review/P3_core_r1_finding_register_20261209.md)逐项给出 F01–F08 的独立核实结论、整改范围、基线与测试结果；冻结基线为 `7b28fbc`，本轮源码改动位于其后的提交 `b6d0014`。

## 维护

新增文档按职责登记，状态以其权威来源更新；总索引只维护任务路由和当前摘要，批次与历史细节留在专项索引及原记录。258 项是 C-3C 阶段历史测试数量，不是当前全部测试总量。

在仓库根目录运行 `python tools/check_doc_links.py` 检查入口，添加 `--all` 检查 Markdown 的本地相对链接。此前 620 个链接通过仅是当时检查器覆盖范围的结果，不证明外部材料可访问、跨平台路径有效、语义追溯正确或证据完整归档。每次修改另记实际检查数量，并按 A／B／C 查找需求、证据与批准状态；固定版本外链和机器本地日志单独核对。
