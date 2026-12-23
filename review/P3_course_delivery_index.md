# P3 课程交付与人工复核索引

更新：2026-11-16。返回[项目总索引](../docs/INDEX.md)。本页按课程材料与复核任务导航，不替代正式规格、工程决策、真实执行记录或教师验收；章节要求及适用性仍按[治理登记](../brief/P3_decision_governance.md)和各原记录核验。

[Web 证据展示入口](../web/README.md)可查看交付证据、独立评价和历史运行回放。内置数据来源见 [冻结快照登记](../web/data_provenance.json)，课程验收状态以本索引的正式记录为准。

[原 GAP 登记](P3_course_gap_register_20261118.md)保留历史关闭条件，[3B 集中承接](P3_6b5d3_gap_reconciliation.md)保留当时完整的 32 项状态。[5D 最新承接](P3_6b6c5d_gap_status_update.md)记录 GAP-015 转为 PARTIAL、GAP-019 保持 PARTIAL 并补入现行版本测试证据，其他 30 项沿用 3B。13 项 Finding 以[残留规范与 Finding 集中决策](P3_6b5c5_residual_specification_decisions.md)及[伙伴补充复核归档](P3_6b5c4_peer_followup_acceptance.md)的对应承接范围为准。

[P1 冻结版回传](P3_6b5a_peer_return_acceptance.md)记录 `103a9ed` 的 Good 场景中 Fixed 和 Dynamic 各一次配对复现，覆盖各 6/6。[P1 增量复核归档](P3_6b5c_peer_incremental_review_acceptance.md#ch02-三轮过程及-must-追溯)记录真实伙伴完成的边界、可验证性及 Harness 可用性三轮静态审查，每轮均有 Finding。后续整改见[集中决策](P3_6b5c5_residual_specification_decisions.md)，P1 的[补充复核](P3_6b5c4_peer_followup_acceptance.md)按实际范围归档。干净环境中至少两条验证命令、完整 MUST 反向追踪及 Stop／Rollback 仍缺相应证据。现有配对记录限于该冻结版 Good 场景，当前交付版本的独立复现、原 36 次历史运行的整批伙伴复现及完整 REQ-021 正式验收仍缺相应凭据。

[P3 对 P1 的跨组复核记录（2026-12-10）](P3_P1_cross_group_review_agent_20261210.md)单列反方向的实际复跑贡献：12 月 23 日负责人确认本人已复跑，原记录含 13 条质询、有限复现结果和原包证据摘要；`RT-01` 仍为 `INSUFFICIENT_EVIDENCE`，对方接收与远端合入未核实。不替代上文 P1 对本项目的独立复核或教师验收。

[D7 负责人实际验收归档](P3_6b5d2_d7_owner_acceptance.md)记录后续 `ACCEPTED_WITH_LIMITATIONS`，限 DENY／BUDGET 及所列证据。历史评价报告原值仍为 `human_signoff=pending`。D7-06 被评组回应及 D7-07 教师复核待相应主体。

## 按章节与任务查找

| 章节／任务 | 交付材料与工程依据 | 证据及复核入口 | 已记录状态／待完成事项 |
|---|---|---|---|
| 第一章：GWT与阅读测试 | [GWT作业](P3_course_ch01_GWT.md)、[正式GWT](../eval/P3_GWT_scenarios.md)、[RC2](../brief/P3_specification_v1.0-rc2.md) | [现行 AGENTS 阅读测试](P3_6b6c5_agents_reading_test.md)、[旧版阅读测试](P3_course_ch01_AI_reading_test.md)、[追踪A](../eval/P3_requirement_traceability.md#任务链-a授权拒绝) | 现行测试日期 2026-11-30，负责人判断 `PASS_WITH_NOTES`，[87 字符课程说明](P3_6b6c5_agents_reading_test.md#课程阅读测试结果说明)已归档。单一附件输入未获完整独立证明，独立签署件未取得，GAP-019 仍为 PARTIAL。旧版结果 `COMPLETED_OWNER_REPORTED_PASS` 仅适用于其绑定版本，课程提交回执待补。 |
| 第二章：Spec＋Harness | [12项Pack映射](P3_spec_harness_pack_index.md)、[10项内容完整性核查](P3_ch02_completeness_check.md)、[任务卡](P3_development_task_cards.md) | [需求追踪](../eval/P3_requirement_traceability.md)、[验收矩阵](../eval/P3_acceptance_matrix_6b4.md)、[设计与ADR](../design/README.md)、[AI责任](P3_ai_usage_and_responsibility.md)、[M04 实际责任承接](P3_6b4_human_review_worksheet.md#m04-实际责任承接) | 两表口径不同。三轮静态审查和后续复核见上文。负责人已接受五项 Assumption 责任及验证事件门槛，各项验证仍待实际证据，AS-04 伙伴本人责任仍待伙伴确认。课程清单适用性与正式契约状态按原记录。 |
| 第三章：Evaluation与Observability／授权控制 | [评价卡](../eval/P3_evaluation_observability_card.md)、[授权边界](../brief/P3_authorization_boundary.md) | [两次运行与R01原件](../eval/P3_experiment_evidence_index.md#仓库内实验与原件)、[追踪A](../eval/P3_requirement_traceability.md#任务链-a授权拒绝) | 首次FAIL与修复后有限PASS均保留；版本含当次工作区差异。不是OS未发送、完整安全验收或人工批准 |
| 第四章：策略对照与个人工程取舍 | [实验分析](../eval/P3_engineering_experiment.md)、[ADR-005](../design/ADR_005_deterministic_strategy_comparison.md)、[追踪B](../eval/P3_requirement_traceability.md#任务链-bfixeddynamic) | [36次归档](../evidence/course_ch04/strategy_history_36/README.md)、[用户消息摘录](P3_fixed_decision_source_excerpt_20261116.md)、[来源核验](P3_fixed_decision_verification_20261116.md)、[正式接受记录](P3_adr005_acceptance_20261116.md)、[伙伴复现指南](P3_peer_reproduction_guide.md) | 2026-11-09暂时保留Fixed，Dynamic继续对照并保留重评条件；2026-11-16负责人接受归档及其限制，并有限范围接受ADR-005（仅离线模拟基线）；C-02未全部完成、REQ-021正式验收未完成，损坏原件未恢复 |
| 评价Agent实际展示与校准 | [评价手册](../docs/P3_minimal_evaluator.md)、[实现](../src/security_core/evaluator.py)、[校准测试](../tests/test_evaluator.py) | [追踪C](../eval/P3_requirement_traceability.md#任务链-c评价-agent)、[仓库内历史输出归档](../eval/P3_experiment_evidence_index.md#评价与兼容性输出归档)、[D7 负责人验收](P3_6b5d2_d7_owner_acceptance.md) | 2026-11-16 已将 11 月 4 日九次单规则、bundle 展示及 11 月 11 日兼容性记录按字节移交仓库内。历史 `human_signoff=pending` 与后续 D7 有限接受分别见原记录，退出码 0 仅为运行状态。 |
| 参考自评与责任披露 | [自评手册](../docs/P3_self_assessment.md)、[AI使用与责任](P3_ai_usage_and_responsibility.md) | 冻结Rubric与证据输入按手册定位；个人项须真实人工依据 | 自评分不是课程成绩；本轮不更新分数、不代签、不冒充P1复现 |
| 独立复审与 IR-10 最终验收 | [独立复审综合报告](../docs/independent_review/independent_review.md)、[统一缺陷登记表](../docs/independent_review/findings_register.csv) | [IR-10 最终验收 3 组原件清单](../evidence/ir10_final_acceptance/INVENTORY_SHA256.json)（绑定提交 `d1ba5fc179b1f3a18f62d00e7e26bd26aa33d69c`） | 30 项缺陷：28 工程关闭 / 2 开放（`IR-F-019` LLM 增益、`IR-F-021` 真实业务必要性）；全部负责人签署仍 `待负责人复核`。 |

## 人工复核与未完成事项

| 类别 | 需要核对或补足的内容 | 当前边界 |
|---|---|---|
| 历史决定与归档复核 | 负责人已于2026-11-16确认接受[Fixed摘录及核验](P3_fixed_decision_verification_20261116.md)及其限制，记录见[正式接受记录](P3_adr005_acceptance_20261116.md) | 有直接历史用户消息，不是损坏原件恢复，不认证独立签名或本人实验经历 |
| 正式批准 | ADR-005已于2026-11-16有限范围接受（内部工程决策）；课程材料审核/回执及需教师确认的契约适用性仍未批准 | 内部接受不等于教师批准、预算冻结或课程验收；其他ADR当前状态以正文为准 |
| 证据缺口 | 36次历史执行版本NOT_FULLY_BOUND、历史人工成本 `NOT_MEASURED`、独立OS未派发证明UNAVAILABLE | 不推算、不重造、不将归档提交当执行版本 |
| 证据已移交，来源仍私有 | [证据索引](../eval/P3_experiment_evidence_index.md)登记的评价展示、兼容性结果和C-3C日志已按字节复制入仓库内 | 原件仍在私有来源目录；版本绑定与人工批准仍未完成，逐件摘要见各目录`INVENTORY_SHA256.json` |
| 伙伴与本人核查 | 按[伙伴指南](P3_peer_reproduction_guide.md)、章节原记录和评价展示的复核要求分别保留真实过程 | AI辅助、本人确认、P1独立活动分别记录；不能从指南/空白表推定已完成 |
| 真实HTTP与总体结论 | [14项状态](../eval/P3_http_integration_status.json)和[授权核验卡](../eval/P3_c3_authorization_checklist.md) | 保持待授权；索引不授予执行权，不宣称整体安全PASS或课程验收完成 |

## 本机仓库外来源与仓库内归档

上述材料的原件仍保存在私有来源目录 `D:\codex\...`（本机绝对路径仅作来源标注，不构造超链接，也不宣称已有公开交付包）。2026-11-16 已按字节复制入仓库：评价展示与校准→[eval_20261104_evaluator](../evidence/course_ch03/eval_20261104_evaluator/README.md)；兼容性输出→[eval_20261111_compat](../evidence/course_ch03/eval_20261111_compat/INVENTORY_SHA256.json)；C-3C日志→[c3c_supervisor_20261022](../evidence/course_ch03/c3c_supervisor_20261022/INVENTORY_SHA256.json)。

该交付目录中的`P3_Ch04_personal_decision_20261109.md`已确认正文损坏，保留原状但不作为完整原文证据；本轮未将其复制入公开仓库。引用当前可读决定应使用本页链接的2026-11-16来源摘录及核验记录。Word/PDF、课程提交快照和回执按教师实际要求另行提供，不以工程Markdown自动替代。

258项仅指C-3C历史阶段，不是当前全部测试总量。此前620个链接检查通过不证明外部交付、跨平台访问、语义正确或人工批准。本页只维护章节路由及明确缺口，不复制各章明细或历史长日志。
