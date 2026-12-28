# P3 课程交付与人工复核索引

## 2026-12-27 当前限定课程交付入口（工程基线 a189126；README 更新 cac95cd）

当前正式工程基线 `a189126232292eb96658381399bdf7de7a3ad438` 已在 GitHub main 发布；[Actions #72](https://github.com/yangbogou-boop/-P3-Security-Testing-Agent/actions/runs/51912956266) 的 core、web、browser 三组 completed/success。该提交普通本地验证为核心 782/782、Web 50/50、93 文档、1,701 条链接零问题及浏览器回归通过。此处仅记录已发布工程版本的真实结果。2026-12-27 正式 main 已更新为 [cac95cd](https://github.com/yangbogou-boop/-P3-Security-Testing-Agent/commit/cac95cdadc7b8ad61e94a8b9fb12919f9ce16528)，相对 a189 仅 README 变更。下列课程补充材料自 2026-12-26 事后整理并于 12-27 复查修订；本轮核查起点有六份补充文件属本地工作树，尚未并入该正式提交。之后 12 月 27 日 19 份 Markdown 集中整改已随 [02893ca](https://github.com/yangbogou-boop/-P3-Security-Testing-Agent/commit/02893ca90439f7dbfc842e0ee490f990b3b4d6ac) 发布（Actions #74 成功，96 份文档、2091 条链接零问题）；2026-12-28 Web 集成代码树保留该次文档整改并补充普通回归说明。GitHub 发布不等于课程提交；Gitee 同步与课程回执待实际证据，不预认已验收；不重跑独立安全实跑、不代签。

| 实际交付／复核 | 现行导航 |
| --- | --- |
| S0–S5 原课件逐章任务核对、第一至第四章提交内容、D1–D8 实际短卡、E1–E3 对应工程活动、六项 P3 情境和历史 32 GAP 承接 | [逐章节课程作业与限定交付](P3_course_assignment_closure_20261226.md)；[证据等级与来源](P3_course_assignment_closure_20261226.md#证据等级与来源)、[S3 六行 Exit Card](P3_course_assignment_closure_20261226.md#s3-六行-exit-card本轮补充索引)、[D6 校准及质量指标](P3_course_assignment_closure_20261226.md#d6-校准及六类质量指标对照) 为本轮补充。课件 S3 为项目设计与结对评价介绍，不是第三章的资料代号。 |
| S1 A/B | [根 AGENTS](../AGENTS.md)、[GWT 作业及实际验证](P3_course_ch01_GWT.md)、[11 月 3 日阅读记录](P3_course_ch01_AI_reading_test.md)、[11 月 30 日阅读记录](P3_6b6c5_agents_reading_test.md)。现版 AGENTS 经过命名迁移，旧阅读记录只绑定历史字节；当前静态四字段核对已补，非新的陌生 AI 测试。选做 C 未完成不阻断。 |
| S2 | [四问 Exit Ticket](P3_course_exit_ticket_20261226.md)、[10 项核查](P3_ch02_completeness_check.md)、[12 项 Pack](P3_spec_harness_pack_index.md)、[22 项矩阵](../eval/P3_acceptance_matrix_6b4.md)、[七张任务卡](P3_development_task_cards.md)、[Harness](../docs/P3_project_harness.md)。P1 的真实三轮静态审查不改称干净环境重跑；课程对抗规范追踪见[当前补充复核说明](P3_post_a189_peer_requirements_closure_20261226.md)。 |
| S4 第三章 | [五行摘要与六字段评价卡](../eval/P3_evaluation_observability_card.md#评价摘要)，五行摘要早已随 `7b28fbc` 补齐（GAP-022 的文档完成条件实见）。[两批原始证据与失败保留](../eval/P3_experiment_evidence_index.md)、[P1 冻结版回传](P3_6b5a_peer_return_acceptance.md)。 |
| S5 第四章 | [实验与成本](../eval/P3_engineering_experiment.md)、[108 原件/36 次运行](../evidence/course_ch04/strategy_history_36/README.md)、[ADR-005 有限接受](P3_adr005_acceptance_20261116.md)、[伙伴 Good 配对](P3_6b5a_peer_return_acceptance.md)。不称历史版本充分绑定、人工成本已测或正式 REQ-021 完成。 |
| 评价 Agent 与个人能力 | [九次校准归档](../evidence/course_ch03/eval_20261104_evaluator/README.md)、[课程 K1–K6 语义映射](P3_6b4_calibration_alignment.md)、[D7 实际人工确认](P3_6b5d2_d7_owner_acceptance.md)、[AI 使用及实际个人责任补充](P3_ai_usage_and_responsibility.md#2026-12-26-交付说明与实际负责人责任)。 |
| P3 对 P1 的对抗组贡献 | [实际跨组复跑与证据复核](P3_P1_cross_group_review_agent_20261210.md) 已随 [5eb3b77](https://github.com/yangbogou-boop/-P3-Security-Testing-Agent/commit/5eb3b77020eed839f4c7ef8f63c7ff69b4e121c2) 正式入库：13 条质询（12 成立、1 部分成立），本人确认复跑；RT-01 证据不足。对方对复核包的实际接收、采纳和合入未独立核实；P1→P3 的 D7-06 当前回应登记见下一行，两方向不混计。P1 视角的 AI 辅助审阅不等于 P1 本人签署。 |
| P1 → P3 同伴回应（D7-06） | [2026-12-26 署名材料、负责人转述及自述 P1 成员文字回应登记](P3_post_a189_peer_requirements_closure_20261226.md)：`RESPONSE_RECEIVED_SELF_ATTESTED_TEXT_ACCEPTANCE`。保留原日期 2026-12-12 的署名材料及 15:58 负责人转述记录；2026-12-26 15:59:51 自述 P1 成员明确回复“我确认并接受”，对应七项建议和限定最终确认范围。身份／授权未独立认证、无补充表本人新签回执、未代签或公开原件；技术 Finding、实跑／许可边界和 D7-07 未获教师回执状态不变。 |
| 新版能力与限制 | [阶段 2 契约驱动离线](../docs/P3_contract_driven_stage2.md)、[阶段 3 自有回环教学实验及独立复验限制](../docs/P3_contract_live_lab_stage3.md#课程交付与独立复验状态2026-12-26)、[固有配置/硬编码版本边界](../README.md#固定配置--硬编码分类与版本边界)。旧 V1 保留，新版有限 schema/GET；整体 null、原件人工签署 pending、外部真实授权未验证。[2026-12-27 README 当前缺口](../README.md#阶段-3-网页执行缺口与后续门禁2026-12-27) 明确：截至该日候选 A PREVIEW_ONLY、B PREVIEW_DESIGN_REVIEW_PASS 尚未合并；2026-12-28 集成树纳入受限 A 原型与阶段 2 内存工作台，B 为静态设计复核。阶段 C BLOCKED_NOT_IMPLEMENTED；阶段 3 实际执行仍仅独立 CLI，网页只预览与复核已有原件，独立安全实跑仍 NOT_REPERFORMED。 |

本轮负责人明确不安排额外教师确认（`NO_SEPARATE_TEACHER_CONFIRMATION`），在课件明文与负责人内部决定范围内整理实际可提交材料，不因仅需内部工程取舍的事项等待额外批准。教师审批、评分、外部目标许可、正式班级预算冻结、实际课程提交回执及其他真实主体签署仍据实标未获/未核实；不假装课程认可。阶段 3 R1 整改后的独立安全实跑明确 `NOT_REPERFORMED`，不能由普通 CI 通过、内存模拟或本机真实回环替代。

32 项历史 GAP 与 13 项 Finding 继续保留原登记及原接受范围。本轮追加文档实见的 GAP-022 五行摘要、当前版本阅读定位、Exit Ticket、能力与责任证据等，并针对外部批准事项说明有限交付边界。具体证据承接见[本轮逐项核对](P3_course_assignment_closure_20261226.md#8-32-项历史-gap-的本轮事实承接)；S2 V1.1 的双层 Harness 等原则见[增强内容等价映射](P3_course_assignment_closure_20261226.md#v11-教学增强内容的等价映射)，不额外假定教师必须收独立模板；历史关闭比例不是课程成绩。本轮不修改原实验、签署、测试、规范或证据，更不保证老师已经能够访问当前 GitHub 或 Gitee 新版。

以下为历史索引；其中旧“现行/当前”描述按各自时间、版本或后续本节解释阅读，不覆盖已经冻结的原记录。

更新：2026-11-16。返回[项目总索引](../docs/INDEX.md)。本页按课程材料与复核任务导航，不替代正式规格、工程决策、真实执行记录或教师验收；章节要求及适用性仍按[治理登记](../brief/P3_decision_governance.md)和各原记录核验。

[Web 证据展示入口](../web/README.md)可查看交付证据、独立评价和历史运行回放。内置数据来源见 [冻结快照登记](../web/data_provenance.json)，课程验收状态以本索引的正式记录为准。

[原 GAP 登记](P3_course_gap_register_20261118.md)保留历史关闭条件，[3B 集中承接](P3_6b5d3_gap_reconciliation.md)保留当时完整的 32 项状态。[5D 最新承接](P3_6b6c5d_gap_status_update.md)记录 GAP-015 转为 PARTIAL、GAP-019 保持 PARTIAL 并补入现行版本测试证据，其他 30 项沿用 3B。13 项 Finding 以[残留规范与 Finding 集中决策](P3_6b5c5_residual_specification_decisions.md)及[伙伴补充复核归档](P3_6b5c4_peer_followup_acceptance.md)的对应承接范围为准。

[P1 冻结版回传](P3_6b5a_peer_return_acceptance.md)记录 `103a9ed` 的 Good 场景中 Fixed 和 Dynamic 各一次配对复现，覆盖各 6/6。[P1 增量复核归档](P3_6b5c_peer_incremental_review_acceptance.md#ch02-三轮过程及-must-追溯)记录真实伙伴完成的边界、可验证性及 Harness 可用性三轮静态审查，每轮均有 Finding。后续整改见[集中决策](P3_6b5c5_residual_specification_decisions.md)，P1 的[补充复核](P3_6b5c4_peer_followup_acceptance.md)按实际范围归档。干净环境中至少两条验证命令、完整 MUST 反向追踪及 Stop／Rollback 仍缺相应证据。现有配对记录限于该冻结版 Good 场景，当前交付版本的独立复现、原 36 次历史运行的整批伙伴复现及完整 REQ-021 正式验收仍缺相应凭据。

[P3 对 P1 的跨组复核记录（2026-12-10）](P3_P1_cross_group_review_agent_20261210.md)单列反方向的实际复跑贡献：12 月 23 日负责人确认本人已复跑，原记录含 13 条质询、有限复现结果和原包证据摘要；`RT-01` 仍为 `INSUFFICIENT_EVIDENCE`，对方接收与远端合入未核实。不替代上文 P1 对本项目的独立复核或教师验收。

[D7 负责人实际验收归档](P3_6b5d2_d7_owner_acceptance.md)记录后续 `ACCEPTED_WITH_LIMITATIONS`，限 DENY／BUDGET 及所列证据。历史评价报告原值仍为 `human_signoff=pending`。该历史表形成时 D7-06、D7-07 尚空；D7-06 最新限定文字接受见本页上方专行及[12 月 26 日补记](P3_post_a189_peer_requirements_closure_20261226.md#91-2026-12-26-155951-p1-自述成员明确文字确认)，不改原签署或原证据。D7-07 仍无教师实际复核。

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
