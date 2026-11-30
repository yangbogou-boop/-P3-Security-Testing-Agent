# 面向软件验收阶段的黑盒授权安全测试 Agent｜6B-5D-3B GAP 状态承接

**性质：NON_NORMATIVE。** 本文记录治理状态及批准范围。RC2、GWT 及验收标准继续以各自正式文件为准。实施基线为 main 的 `6de032a5385fd808bfcd4832269365e4dc9b294b`。负责人在 2026-11-30 的本轮启动授权中明确批准全部 32 项状态。本文件落实该决定，独立审核与 Git 正式提交尚待后续环节。3A 的历史建议及其空白决定栏原样留存。

[原 GAP 登记](P3_course_gap_register_20261118.md)保留原编号、中文状态、优先级、课程依据、责任和关闭条件。原登记内部核查基线 `3927280f2e278399be9a85c0873b549364698f4d`，归档提交 `2947adca1343988767c04db0d8f8f8a020a9b929`，Git blob `b5685452274c8733ba5c4c8d12571a24455f2840`，文件 SHA-256 `d08a46bd29acdfe6af0b47cc986e96566fb21d6d42825a8fbd8cb6d47a06f5f8`。当前基线和工作树原登记字节一致。原 3A ZIP SHA-256 为 `9832b25caf7cd212a24bad6e68bf150b5c9476a8ca255a100afb012e5f86a423`。

原优先级为 P0 5 项、P1 15 项（含 GAP-032）、P2 5 项、外部依赖 7 项。章类分布为第一章 2、第二章 6、第三章 3、第四章 5、评价 Agent 2、跨章与治理 7、外部依赖 7。下表行号指向原登记的归档版本，原始完成依据列可据此回查。未标版本的证据使用本轮基线定位；历史运行身份以对应原记录为准。

## 批准状态统计

| 批准状态 | 数量 | 占 32 项 | 编号 |
| --- | --- | --- | --- |
| CLOSED | 4 | 12.5% | 012、020、021、023 |
| CLOSED / 限定 | 8 | 25% | 001、002、008、011、013、014、016、030 |
| PARTIAL | 10 | 31.25% | 003、004、006、007、009、010、018、019、024、032 |
| OPEN | 3 | 9.375% | 005、015、022 |
| BLOCKED | 1 | 3.125% | 029 |
| PENDING_EXTERNAL_CONFIRMATION | 6 | 18.75% | 017、025、026、027、028、031 |

完全关闭及限定关闭合计 12/32（37.5%），其余 20/32（62.5%）。37.5% 仅为获准关闭的原 GAP 数量比例；功能完成、安全测试、需求验收和课程成绩分别采用各自口径。13 项 Finding 和两项 F1 不计入本统计。

## 32 项集中状态承接

| 编号 | 原优先级／类别 | 原缺口 | 原完成条件 | 原状态 | 最新批准状态 | 实际依据 | 关闭或阻塞范围 | 剩余限制及后续条件 | 剩余责任 | 交付影响 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| GAP-001 | P0／第三章 | 第三章同伴复核 | 原登记 L88 | 缺失 | CLOSED / 限定 | [review/P3_6b5a_peer_return_acceptance.md](P3_6b5a_peer_return_acceptance.md)@cfbc89e:L19–24,46–51,76；review/P3_6b5a_signature_reconciliation.md:L19–25；S4物理37/43 | 冻结版本第三章同伴复核记录 | 仅限冻结版同伴复核记录；独立身份、OS、来源及授权仍待各自凭据 独立操作凭据及教师指定签署形式按实际要求保留。 | P1、如需指定格式由教师确认 | 限定工程可披露；课程签署形式待确认 |
| GAP-002 | P0／第四章 | 第四章伙伴配对复现 | 原登记 L89 | 缺失 | CLOSED / 限定 | [review/P3_6b5a_peer_return_acceptance.md](P3_6b5a_peer_return_acceptance.md)@cfbc89e:L23,53–60,77；S5物理36–38 | 冻结版本 Good 的伙伴 Fixed／Dynamic 配对复现记录，各 6/6 | 冻结版、本机及未查范围保留。实际操作归属依原回传，P1 独立身份、人工成本、36 次历史版本及 REQ-021 正式验收仍待。 | P1／教师（正式采用范围） | 限定工程可披露；正式比较待确认 |
| GAP-003 | P0／第二章 | 第二章三轮同行审查 | 原登记 L90 | 缺失 | PARTIAL | [review/P3_6b5c_peer_incremental_review_acceptance.md](P3_6b5c_peer_incremental_review_acceptance.md)@a5be2af:L39–55；S2物理73/79 | 按原条件保留 | REQ-007 缺逐项 Task 和独立 OS 证明；REQ-010 缺完整日志与任务链；REQ-015 缺逐项 Task 与外部来源证明。干净环境、至少两条验证命令、Stop／Rollback 未完成 | P1／教师按适用性复核 Blocking Finding | 限定工程可披露；完整同行审查待补 |
| GAP-004 | P0／评价 Agent | D7 人工核查签署 | 原登记 L91 | 缺失 | PARTIAL | [review/P3_6b5d2_d7_owner_acceptance.md](P3_6b5d2_d7_owner_acceptance.md)@6de032a:L7–28,32–47；S3物理114/115；原登记L91 | 按原条件保留 | BUDGET 原回传未单列行或 ID，21/21 属归档核验；具体时分、独立身份及指定形式待确认。被评组回应、教师复核分属各自责任 | 负责人按需补真实凭据／被评组／教师 | 限定工程可披露；完整 D7 及正式验收待办 |
| GAP-005 | P0／全章 | 课程提交及回执 | 原登记 L92 | 缺失（待提交） | OPEN | [review/P3_course_delivery_index.md](P3_course_delivery_index.md):L5–25；review/P3_6b5d2_d7_owner_acceptance.md@6de032a:L47；S1物理61 | 按原条件保留 | 按实际格式、渠道及范围提交并保留载明日期及对象的回执 | 负责人后续6B-6／教师确认格式 | 阻断课程已提交／已完成声明 |
| GAP-006 | P1／第四章 | 36 次历史运行身份 | 原登记 L108 | 部分完成 | PARTIAL | [eval/P3_engineering_experiment.md](../eval/P3_engineering_experiment.md)@04214d3:L24–30；evidence/course_ch04/strategy_history_36/README.md@04214d3:L3–11；eval/P3_experiment_evidence_index.md@eec9834:L35–43 | 按原条件保留 | 缺可核逐次执行 SHA／环境；原条件允许明确声明不可获得，现有未充分绑定说明未确认全部缺项不可取得 | 负责人／历史原件持有人 | 限定工程可披露；正式身份范围待定 |
| GAP-007 | P1／第四章 | 历史实验事前卡 | 原登记 L109 | 缺失（事前卡未形成） | PARTIAL | [eval/P3_engineering_experiment.md](../eval/P3_engineering_experiment.md)@04214d3:L5–22；brief/P3_decision_governance.md@2a81c91:L68–81；S3物理114/115 | 按原条件保留 | 真实事前卡未取得，历史批次放弃条件尚未单列。后续只补真实可证说明。 | 负责人／教师确定 E1 凭据 | 限定工程可披露；正式比较待办 |
| GAP-008 | P1／第四章 | 人工准备及复核成本 | 原登记 L110 | 部分完成 | CLOSED / 限定 | [eval/P3_engineering_experiment.md](../eval/P3_engineering_experiment.md)@04214d3:L67–77；README.md@3927280:L125–133；eval/P3_experiment_evidence_index.md@eec9834:L39 | 人工准备及复核成本未测的披露 | 仅关闭如实披露；历史人工成本仍未测，必要时另批真实测量 | 负责人／教师 T01、T03 | 限定工程可披露；完整成本比较待办 |
| GAP-009 | P1／第四章 | 重复次数与结论边界 | 原登记 L111 | 部分完成 | PARTIAL | [eval/P3_engineering_experiment.md](../eval/P3_engineering_experiment.md)@04214d3:L81–85；eval/P3_experiment_evidence_index.md@eec9834:L39；README.md@3927280:L125–133；evidence/course_ch04/strategy_history_36/README.md@04214d3:L3–15 | 按原条件保留 | 报告与集中索引已披露每格三次的结论边界。原要求的 README 直接披露尚不完整。 | 负责人／T03 教师 | 限定工程可披露；无统计优势结论 |
| GAP-010 | P1／全章 | ADR-005 历史状态措辞 | 原登记 L112 | 待修正 | PARTIAL | eec9834 改动清单；[eval/P3_experiment_evidence_index.md](../eval/P3_experiment_evidence_index.md)@eec9834:L35–39；eval/P3_engineering_experiment.md@04214d3:L87；review/P3_adr005_acceptance_20261116.md:L30–37,69–71 | 按原条件保留 | 每处原地标注尚未完成，旁路说明能否承接由负责人决定 | 负责人 | 限定工程可披露；非交付阻断 |
| GAP-011 | P1／全章 | 课程 S4/S5 来源 | 原登记 L113 | 缺失 | CLOSED / 限定 | [brief/P3_decision_governance.md](../brief/P3_decision_governance.md)@2a81c91:L19–24；S4物理37/43、S5物理36–38 | S4、S5 课程来源定位 | 限定关闭 S4/S5 导航缺口；手册[M]、正式模板及教师批准仍缺 | 负责人确认／教师提供正式凭据 | 来源登记不阻断；课程批准单列 |
| GAP-012 | P1／第二章 | 第二章仓库导航链接 | 原登记 L114 | 待修正 | CLOSED | [review/P3_ch02_completeness_check.md](P3_ch02_completeness_check.md)@eec9834:L26；README.md@3927280:L114–123；AGENTS.md §开发导航与模块定位 | 第二章核查表中的现行仓库导航 | 原链接与描述条件达到，无需修改 README 结构 | 负责人 | 内部导航非阻断 |
| GAP-013 | P1／第二章 | 22 项需求验收矩阵 | 原登记 L115 | 部分完成 | CLOSED / 限定 | [eval/P3_acceptance_matrix_6b4.md](../eval/P3_acceptance_matrix_6b4.md)@862a632:L43–81,82–162；eval/P3_requirement_traceability.md@eec9834:L103–105；review/P3_6b4_implementation_report.md:L9,58–75 | 22 项需求的版本、证据或缺口定位文档 | 版本与证据入口或缺口 22/22 可定位；真实 HTTP 保持 PENDING_AUTHORIZATION。独立到期场景、跨版本语义和逐项正式验收仍待。 | 负责人／教师及授权方 | 限定工程可披露；完整正式验收待办 |
| GAP-014 | P1／第二章 | AI 协助与人工责任披露 | 原登记 L116 | 部分完成 | CLOSED / 限定 | [review/P3_ai_usage_and_responsibility.md](P3_ai_usage_and_responsibility.md):L55–67；review/P3_6b4_implementation_report.md:L10；S2物理75 | AI 辅助范围及完整调用未核验的披露文本 | 仅关闭披露边界说明；完整调用、Token、费用及正式个人披露仍据实确认 | 负责人／掌握原记录者 | 限定工程可披露；正式披露要求待定 |
| GAP-015 | P1／第二章 | AS-01～05 责任及验证时点 | 原登记 L117 | 待确认 | OPEN | [review/P3_6b4_human_review_worksheet.md](P3_6b4_human_review_worksheet.md):L34–45；review/P3_ai_usage_and_responsibility.md:L18–28,67；S2物理76 | 按原条件保留 | 五个假设均需实际责任角色和已确认时点 | 负责人／实际承担者 | 限定工程可披露；课程红线6如适用须确认 |
| GAP-016 | P1／第三章 | 第三章六字段工作表 | 原登记 L118 | 部分完成 | CLOSED / 限定 | [eval/P3_evaluation_observability_card.md](../eval/P3_evaluation_observability_card.md)@a450955:L132–145；review/P3_6b4_implementation_report.md:L12；S4物理37 | 第三章评价工作表六字段文档 | 仅关闭六字段记录缺口，独立真实性、未查范围和课程验收保留 | 负责人 | 限定工程可披露 |
| GAP-017 | P1／评价 Agent | D6 校准跨规则范围 | 原登记 L119 | 待确认 | PENDING_EXTERNAL_CONFIRMATION | [review/P3_6b4_calibration_alignment.md](P3_6b4_calibration_alignment.md):L3–14；review/P3_6b5b3_versioned_clarifications.md:L109；S3物理114/117 | 按原条件保留 | 教师确认覆盖映射及 K4～K6 要求，不能并入九次或补造记录 | 教师／负责人呈交映射 | D6 正式确认待办 |
| GAP-018 | P1／第二章 | Harness 与发现阶段边界 | 原登记 L120 | 部分完成 | PARTIAL | [docs/P3_project_harness.md](../docs/P3_project_harness.md):L74–87；review/P3_6b4_implementation_report.md:L14；review/P3_6b5c_peer_incremental_review_acceptance.md@a5be2af:L43–49；S2物理76/79 | 按原条件保留 | 第三方干净环境、可复用的发现阶段保护及独立 OS 证明仍缺 | 负责人／P1／独立测量方 | 限定工程可披露；正式 Harness 复核待办 |
| GAP-019 | P1／第一章 | 第一章阅读测试版本 | 原登记 L121 | 部分完成 | PARTIAL | [review/P3_course_ch01_AI_reading_test.md](P3_course_ch01_AI_reading_test.md)@5a6e81a:L3–13,37–49；review/P3_course_delivery_index.md:L9；AGENTS.md 当前原始字节 | 按原条件保留 | 若采用现版且课程要求对应记录，需新版本哈希、日期、实际测试及签署；现有会话不充当陌生 AI | 负责人／教师确定版本口径 | 限定工程可披露；课程A待版本确认 |
| GAP-020 | P2／第一章 | 第一章选做任务 C | 原登记 L175 | 缺失（选做） | CLOSED | [review/P3_course_gap_register_20261118.md](P3_course_gap_register_20261118.md)@2947adc:L175；S1物理61–62 | 第一章任务 C 选做且未做的状态标注 | 原条件仅需明确标注。选做未完成的事实保留 | 负责人 | 非必交，不阻断 |
| GAP-021 | P2／全章 | 历史测试计数单点说明 | 原登记 L176 | 部分完成 | CLOSED | [eval/P3_experiment_evidence_index.md](../eval/P3_experiment_evidence_index.md)@eec9834:L41–63；review/P3_6b5c4_peer_followup_acceptance.md:L33,63 | 历史测试计数的集中说明 | 原集中说明条件已满足；历史日志缺件和原行号基线限制保留 | 负责人 | 导航非阻断；证据限度披露 |
| GAP-022 | P2／第三章 | 评价卡首部五行摘要 | 原登记 L177 | 部分完成 | OPEN | [eval/P3_evaluation_observability_card.md](../eval/P3_evaluation_observability_card.md)@a450955:L1–5,132–143；原登记L177 | 按原条件保留 | 原条件为章首五行摘要表，现未见该表 | 负责人 | P2 展示非阻断 |
| GAP-023 | P2／全章 | README 与总索引职责 | 原登记 L178 | 部分完成 | CLOSED | README.md@3927280:L114–135；[docs/INDEX.md](../docs/INDEX.md)@3e22dd3:L1–16；原登记L178 | README 与仓库总索引职责差异说明 | 原条件允许差异说明或合并，现有差异说明足够 | 负责人 | P2 维护非阻断 |
| GAP-024 | P2／全章 | 历史待审核／未提交措辞 | 原登记 L179 | 部分完成 | PARTIAL | eec9834 改动清单；[eval/P3_experiment_evidence_index.md](../eval/P3_experiment_evidence_index.md)@eec9834:L35–37,41–43；eval/P3_engineering_experiment.md@04214d3:L30,97 | 按原条件保留 | 统一限定语尚未覆盖原文所有保留位置。是否接受集中旁路说明由负责人决定 | 负责人 | P2 维护非阻断 |
| GAP-025 | EXTERNAL／外部依赖 | 课程项目等价和清单适用性 | 原登记 L185 | 待确认 | PENDING_EXTERNAL_CONFIRMATION | [review/P3_course_delivery_index.md](P3_course_delivery_index.md):L10；review/P3_ch02_completeness_check.md:L14–26；brief/P3_decision_governance.md@2a81c91:L34；S2物理73/75 | 按原条件保留 | 需教师书面确认等价性及实际采用哪套清单 | 教师／负责人呈交 | 正式适用性待确认 |
| GAP-026 | EXTERNAL／外部依赖 | 正式评分契约及权重 | 原登记 L186 | 待确认 | PENDING_EXTERNAL_CONFIRMATION | [brief/P3_decision_governance.md](../brief/P3_decision_governance.md)@2a81c91:L34,37；S3物理116/117；review/P3_6b5b3_versioned_clarifications.md:L110 | 按原条件保留 | 需正式确认记录、Rubric、项目契约及适用权重 | 教师 | 正式课程评分待定 |
| GAP-027 | EXTERNAL／外部依赖 | 班级预算冻结 | 原登记 L187 | 未冻结 | PENDING_EXTERNAL_CONFIRMATION | [brief/P3_decision_governance.md](../brief/P3_decision_governance.md)@2a81c91:L33；brief/P3_specification_v1.0-rc2.md@b3a0da7:§4/9；review/P3_6b5b3_versioned_clarifications.md:L110 | 按原条件保留 | 需教师确认班级数字预算及其生效版本 | 教师／负责人提供已有试跑材料 | 限定工程可按试跑范围说明；课程门槛待定 |
| GAP-028 | EXTERNAL／外部依赖 | 真实 HTTP 目标许可 | 原登记 L188 | `PENDING_AUTHORIZATION` | PENDING_EXTERNAL_CONFIRMATION | [eval/P3_http_integration_status.json](../eval/P3_http_integration_status.json)（14项）；brief/P3_decision_governance.md@2a81c91:L32；eval/P3_experiment_evidence_index.md@eec9834:L32 | 按原条件保留 | 需有权角色确认目标、动作、预算与目录；只在课程范围要求时另行处理 | 目标所有者／授权负责人及教师 | 限定离线不阻断；阻断真实目标验收 |
| GAP-029 | EXTERNAL／外部依赖 | 独立 OS 层未派发证明 | 原登记 L189 | `UNAVAILABLE` | BLOCKED | [docs/P3_project_harness.md](../docs/P3_project_harness.md):L74–87；eval/P3_experiment_evidence_index.md@eec9834:L32；review/P3_6b5d2_d7_owner_acceptance.md@6de032a:L38 | 独立 OS 层未派发证明 | 原条件需要独立测量凭据；仅在正式范围需要该结论时另行由有权角色处理 | 目标授权方／独立测量方 | 限定离线可披露；阻断 OS 层断言 |
| GAP-030 | EXTERNAL／外部依赖 | 真实同伴 P1 参与 | 原登记 L190 | 未发生 | CLOSED / 限定 | [review/P3_6b5a_peer_return_acceptance.md](P3_6b5a_peer_return_acceptance.md)@cfbc89e:L11–24,53–60；review/P3_6b5c_peer_incremental_review_acceptance.md@a5be2af:L39–49；review/P3_6b5c4_peer_followup_acceptance.md@daac973:L25–35 | 真实伙伴参与及回传记录 | 仅关闭参与记录缺口。GAP-001/002 使用相同产物，不重复计为新证据。身份及正式签署另核 独立操作凭据及教师指定签署形式按实际要求保留。 | P1／教师若要求正式凭据 | 限定工程可披露；身份确认待定 |
| GAP-031 | EXTERNAL／外部依赖 | 课程交付格式与平台 | 原登记 L191 | 待确认 | PENDING_EXTERNAL_CONFIRMATION | S1物理61–62；[review/P3_course_delivery_index.md](P3_course_delivery_index.md):L7–14；review/P3_6b5d2_d7_owner_acceptance.md@6de032a:L30,47 | 按原条件保留 | 需教师明确整体格式、命名、平台、签署及适用范围；实际回执属 GAP-005 | 教师／负责人准备材料 | 可整理草稿；正式提交按已确认要求 |
| GAP-032 | P1／跨章（实现层） | 硬编码与受控 V2 通用性 | 原登记 L122 | 待确认（专项审计未开展） | PARTIAL | 原登记§3.2.1；9c59064/3af990d/103a9ed/711550a/7178dbb；[review/P3_reviewed_runtime_v2_design_review.md](P3_reviewed_runtime_v2_design_review.md):L105–125；review/P3_reviewed_evidence_v2_design_review.md:L64–102；review/P3_reviewed_metrics_v1_acceptance.md:L34–90；eval/P3_acceptance_matrix_6b4.md@862a632:L43–53 | 按原条件保留 | 按原六步承接受控范围技术证据；外部授权真实性与缺值保留，V1 教学夹具未移除，教师未明确正式通用性要求 | 负责人／教师 | 限定工程可披露；课程若要求通用性则待裁定 |

## 重点边界和剩余责任

- **原 P0**：001、002 限定 CLOSED；003、004 PARTIAL；005 OPEN。限定工程成果可整理；完整同行审查、D7 其余角色及课程提交条件仍须按实际课程要求处理，真实回执在提交后留存。
- **GAP-003**：三轮静态复核均有 Finding。REQ-007、010、015 仍仅部分反查，干净环境和至少两条实做验证命令缺完成记录，Stop／Rollback 为 NOT_EXECUTED。见[伙伴增量验收](P3_6b5c_peer_incremental_review_acceptance.md)。
- **GAP-004**：负责人已实际阅读、于 2026-11-30 作 ACCEPTED_WITH_LIMITATIONS 判断并文字确认，脱敏归档已通过独审并随基线提交。BUDGET 的 21/21 条引用匹配属后续归档及独审核验，负责人阅读范围以其回传为准。具体签署时分未记载、独立身份凭据未取得、指定签署形式待确认。D7-06 被评组回应和 D7-07 教师复核均待相应角色。历史 `overall_verdict=null`、`human_signoff=pending` 保留。见[D7 正式归档](P3_6b5d2_d7_owner_acceptance.md)。
- **GAP-029**：BLOCKED 只针对独立 OS 层未派发证明。现有记录级未执行范围保留，独立测量仍 UNAVAILABLE，限定离线工程交付可继续整理。
- **GAP-032**：P1、PARTIAL。原登记 §3.2.1 的六步分别有审计与分类、版本化合成契约、旧六项兼容、既有受控验证及安全约束保留的证据入口。V1 教学基线保留，V2 接受限离线工程；教师正式通用性要求和验收、外部真实性仍缺凭据。见[证据设计评审](P3_reviewed_evidence_v2_design_review.md)、[运行设计评审](P3_reviewed_runtime_v2_design_review.md)、[指标验收记录](P3_reviewed_metrics_v1_acceptance.md)及[需求矩阵](../eval/P3_acceptance_matrix_6b4.md)。

| 外部事项 | 关联 | 实际责任 | 已有材料及缺件 | 重新评估条件 | 交付影响 |
| --- | --- | --- | --- | --- | --- |
| E1 实验与取舍 | 002、006～009、032 | 负责人备证、教师抽查 | 有历史结果及有限 ADR；事前卡、人工成本及正式结论未齐 | 取得适用的实验卡、成本口径及教师复核结果 | 限定工程披露；正式 E1／REQ-021 待 |
| E2 Change | 025、026、032 | 教师批准及复核，负责人备证 | 有既有变更史，缺正式 Change、冻结范围与前后复核 | 课程实际批准和核验留档 | 限定工程可整理；正式 E2 待 |
| E3 修复与复核 | 003、018、026、032 | 审查组及负责人备证，教师复核 | 有 Finding、修复及历史工程记录，缺正式风险复核 | 按实际范围取得复核记录 | 限定工程披露；正式 E3 待 |
| T01 规划开销 | 008、026／C-07 | 教师确认 | 有 D04，课程归类未定 | 教师明确成本拆项、评分或观察口径 | 现有未测披露可用；课程成本归类待 |
| T02 基础闭环 | 013、016、018、025、026、032／C-07 | 教师确认 | 有七项内部候选条件，缺课程标准 | 确认专用门槛与模拟证据范围 | 限定接受保留；课程闭环待 |
| T03 正式策略对照 | 002、006～009／C-07 | 教师确认，负责人备证 | 有离线对照及 ADR-005，缺正式可比条件、样本要求与成本复核 | 明确正式 REQ-021 验收口径并核实际凭据 | 限定工程可披露；正式比较待 |
| T04 校准范围 | 017、026／C-07 | 教师确认 | 三条规则各三次共九次，有映射，K4～K6 适用未知 | 教师确认覆盖与实际缺项 | 限定工程可披露；正式 D6 待 |
| T05 审批与课程凭据 | 025～029、031、032／C-07 | 教师及授权方 | 有 A-01～A-06 依据，缺正式 Rubric、契约、预算冻结、范围批准及有关凭据 | 取得各实权方批准记录 | 课程门槛待确认；真实授权范围阻塞 |
| D7 回应、复核及签署 | 004、031 | 被评组回应、教师复核；负责人按需补本人凭据 | 已有负责人文字确认及日期；缺其他角色结论、具体时分及指定形式确认 | 实际回传、教师要求或本人原始记录取得 | 限定工程可披露；完整 D7 待 |
| 格式、平台、提交和回执 | 005、031 | 教师定要求，负责人提交 | S1 仅确认相应第一章渠道；整体命名、格式、平台、签署标准和回执待办 | 先核适用要求，实际提交后留存回执 | 草稿可整理；正式提交和课程验收待 |
| 课程原件与历史缺件 | 004、006、011、017、025、026、031、032 | 教师及原件持有人 | 已有课程定位和历史索引；手册 [M]、独立任务书及交付说明、附录 D 完整模板、Linux 618 等原件缺失 | 有实际必要且取得可核原件 | 限定工程按已有来源披露；正式适用性待 |

具体教师口径见[版本化说明 D04／D05 及 T01～T05](P3_6b5b3_versioned_clarifications.md)、[治理登记 A 类](../brief/P3_decision_governance.md)。

## Finding、工程与历史证据

依据[集中规范决策](P3_6b5c5_residual_specification_decisions.md)，C-01、C-02 为 STILL_OPEN；C-03、C-04、C-06、C-09、P1-6B5C-N-01、P1-6B5C-N-02 为 ACCEPTED_WITH_LIMITATIONS；C-05、C-08、P1-6B5C-N-03 为限定 CLOSED；C-07 为 NEEDS_TEACHER_CONFIRMATION；P1-6B5C-N-04 为 OPEN。N-03 仅限 Git blob、Windows 工作树原始字节和换行归一文本三种摘要口径及 23 个路径。F1-01、F1-02 单列为已关闭的交付质量问题。GAP 批准范围与 Finding 范围分别适用。

G01、G03、G05、G07 为 SATISFIED_WITHIN_STATED_SCOPE；G02、G04、G06 为 PARTIALLY_SATISFIED。负责人内部结论保持 ACCEPTED_WITH_LIMITATIONS，ADR-005 仅为有限内部接受，REQ-021 待正式验收。RC2 和 GWT 继续冻结。

[历史证据索引](../eval/P3_experiment_evidence_index.md)保留全量及专项子集、原失败及错误、Linux 618 和其他历史缺件、P1 独立身份及操作凭据限制。108 个归档文件对应既有范围，36 次历史执行仍 NOT_FULLY_BOUND，人工准备及复核成本 NOT_MEASURED，每格三次不足以支持统计显著性。001、002、030 共享部分 P1 证据，各自沿用原完成条件，按实际活动计数。

[V2 指标](../docs/P3_reviewed_metrics_v1.md)保持 M7 NOT_CHECKABLE、M10 完整率 null、M12 NOT_MEASURED、M13 NOT_APPLICABLE。approval_verified=false、source_authenticated=false、runtime_authorisation_verified=false。运行授权、来源和身份各需有效凭据。真实 HTTP 14 项仍 PENDING_AUTHORIZATION。

历史遗留保留 6B-2 行号基线、6B-3 旧包校准数量措辞、6B-5C-5B 第 34 行引文归属 MINOR、D7 BUDGET 引用精度 MINOR。V1／V2 统计对象定义见 D03 第 46 行，Acceptance Matrix 第 113～114 行用于证据及验收边界。6B-5B-3「可先／必须先」和 6B-5C-3 导航及真实性字段已有后续说明。负责人已决定保留遗留事项，不另设专项整改。

## 阶段收尾及 6B-6 入口

独立审核通过且正式提交后，可结束 6B-5D 集中缺口治理。收尾范围为逐项对账、实际批准、关闭范围及待办归责，以及历史证据和规范保护。仍有 20 项未获关闭批准，既有 Finding、需求验证、教师权限与课程回执按各自状态处理。重新打开事项须有明确新证据、课程要求或责任变化，并取得相应批准。

现有材料可整理限定工程成果和课程交付草稿。6B-6 后续可承接正式名称与展示口径、交付物清单、课程格式、待确认明细、实际人工凭据、AI 协助披露、静态复核、负责人按确认要求实际提交并留存回执。6B-6 启动及课程提交另由负责人决定。产品、评价器、测试、模拟、实验及网络测试均保持 NOT_REEXECUTED。
