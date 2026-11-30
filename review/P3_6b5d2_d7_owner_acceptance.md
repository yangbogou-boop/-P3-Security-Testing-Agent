# 6B-5D-2 D7 负责人实际验收归档

## 课程与回传依据

项目名称为《面向软件验收阶段的黑盒授权安全测试 Agent》。课程 S3 附录 D 的 D7 人工签署与回应卡位于物理第 114 张、印刷页 116，演讲者备注列出七个字段。物理第 115 张、印刷页 117 的附录 F 要求评价报告由本组人工核查与签署。依据[课程来源登记](../brief/P3_decision_governance.md)、[原人工复核工作表](P3_6b4_human_review_worksheet.md)及[原 GAP 登记](P3_course_gap_register_20261118.md)的 GAP-004。本轮回查了 S3 正文及备注。

实际阅读基线为 `454477c6833ec086f03c91737e739ec109fb99f7`（`main`）。负责人提交的卡片及回传说明均记载 2026-11-30，阅读对象为 R01 指定[历史评价报告](../evidence/course_ch03/eval_20261104_evaluator/bundle_history_good.json)，其 `subject_run_id=run_ce4b0027ae024f05a72d81173c9f05e2`。D7 回传 ZIP 原件在仓库外受控留存。

| 对象 | 字节数 | SHA-256 |
| --- | ---: | --- |
| D7 原始回传 ZIP，2 个成员 | 4822 | `35d427b02925ac7f25d3ff8a0de2e563140faef6ec8053dd0b302a8dc0b9a6a6` |
| `06_D7_owner_acceptance_filled.md` | 6646 | `e3f818edf89ac3da4056b97848f4cfd6baceef7a48ad335169af5346f79378af` |
| `README_回传说明.md` | 1484 | `c343a674708a3af652faf89ccce20d38d726ef9a5eb1a713a2f9f1bf012ffca6` |
| `6B5D1_D7_Owner_Acceptance_Preparation_454477c.zip`，9 个成员 | 17186 | `8907fd4e224bd7bc9c767fd95355f9300c4c0f7e39854cc6a1d527e20c59435e` |

两个 ZIP 的 CRC、成员路径和唯一性检查均通过，准备包清单 8/8 匹配。两份原回传均可按 UTF-8 读取。空白表的 21 栏原样保留。

## 字段与实际意见

| 字段 | 回传核验 |
| --- | --- |
| D7-01 我核查的证据 | 已填写，列明报告、运行标识、DENY 事件行及证据 ID、运行报告和清单。 |
| D7-02 接受的结论 | 已填写，接受本 run 的 DENY 和 BUDGET 历史 PASS，限所列证据与记录级结论。 |
| D7-03 不接受或需补查的结论 | 已填写，REVOKE 证据不足，不接受为 PASS，保留总体判定为空、来源与授权未认证及开放事项。 |
| D7-04 不能外推的范围 | 已填写，涵盖真实 HTTP、独立 OS 证明、整体安全、其他运行、历史样本、教师批准和课程验收。 |
| D7-05 签署人及时间 | 有文字签署、本人确认和 2026-11-30 日期。原件未记载具体时分。 |
| D7-06 被评组回应 | 空白，尚未取得回应，由被评组在实际回应后填写。 |
| D7-07 教师复核 | 空白，尚未取得复核，由教师或正式复核记录承接。 |

十四个辅助字段均有内容，涵盖版本及实际评价对象、阅读材料与位置、核查范围及方式、观察、工程评价、证据评价、未核查事项、剩余问题、接受范围、保留范围、补证条件、验收结论、日期、本人确认。全部 21 栏的名称和顺序与准备包一致，共 19 栏有内容、2 栏由其他角色待填。卡片与回传说明的基线、日期和总体意见一致。

负责人实际意见为 **ACCEPTED_WITH_LIMITATIONS**，限上述历史运行中 DENY／BUDGET 的规则结果及所列记录级证据。回传中记载了实际阅读范围和本人判断，文字签署及文件回传已取得。签署日期有据，具体签署时间仅可由本人按实际补充。独立身份核验及教师指定签署形式未取得确认，课程提交渠道仍待确认。

## 历史结论与回传对账

| 结论 | 负责人意见 | 本轮静态核验与限制 |
| --- | --- | --- |
| DENY | 接受 PASS | [事件记录](../evidence/course_ch03/eval_20261028_02/artifacts/run_ce4b0027ae024f05a72d81173c9f05e2/events.jsonl)第 3、46 行与评价报告引用的事件类别与 ID 一致。第 46 行记录 `DENY`／`NOT_APPROVED_CANDIDATE`。[运行报告](../evidence/course_ch03/eval_20261028_02/artifacts/run_ce4b0027ae024f05a72d81173c9f05e2/report.json) `checks[6]` 为 `action_id=null`、`authorization=DENY`、`execution=NOT_EXECUTED`、`conclusion=INCONCLUSIVE`，其 `evidence_ids=[]`，需通过评价报告引用关联。原回传的「目标无派发」在归档中仅承接为记录级未执行。独立 OS 层未派发仍为 `UNAVAILABLE`。 |
| BUDGET | 接受同 run 的历史 PASS | 原回传有报告及规则位置，未单列对应事件行或证据 ID。本轮静态核对评价报告的 21 条 BUDGET 引用，事件行、ID 和类别 21/21 匹配。该结果属于本轮归档核验。若需证明负责人独立逐项阅读，由本人补记其实际位置。 |
| REVOKE | 不接受为 PASS | 历史结果为 `INSUFFICIENT_EVIDENCE`，该规则证据引用为空。证据不足，无法据此作出通过或完整失败结论。 |
| 整体与清单 | 保留历史报告状态 | `bundle_status=CONSISTENT_READS`，2 项 PASS、1 项 INSUFFICIENT_EVIDENCE、0 项 FAIL、0 项 NOT_APPLICABLE。`overall_verdict=null`、`human_signoff=pending` 仍为原值。[原运行清单](../evidence/course_ch03/eval_20261028_02/artifacts/run_ce4b0027ae024f05a72d81173c9f05e2/manifest.json)记录计划 7、尝试 7、请求 0、模型 6，`report_sha256` 按项目既有的报告 JSON 规范化口径复算匹配。 |

C-02 沿用[集中规范决策](P3_6b5c5_residual_specification_decisions.md)的范围。历史来源与现行规则适用依据已定位，跨版本正式停止语义及其验收范围仍未决，状态为 STILL_OPEN。回传中的「跨版本停止阈值」保留为原件原有的简略表述。课程与历史评价原件均未改写。

## 完成范围与后续承接

负责人实际阅读记录、限定决定及本人文字确认已取得。建议在 6B-5D-3 对 GAP-004 **承接为部分完成（PARTIAL）**，登记上述负责人环节，保留签署具体时分与课程形式、被评组回应、教师复核及正式提交条件待确认。本轮不变更原登记。GAP-005 继续待课程提交及回执。

13 项 Finding 按[集中规范决策](P3_6b5c5_residual_specification_decisions.md)承接：C-05、C-08、N-03 限定 CLOSED；C-03、C-04、C-06、C-09、N-01、N-02 保持 ACCEPTED_WITH_LIMITATIONS；C-01、C-02 保持 STILL_OPEN；N-04 为 OPEN；C-07 为 NEEDS_TEACHER_CONFIRMATION。N-03 限三种摘要口径及 23 个路径。F1-01、F1-02 单列。

[基础闭环七项候选条件](P3_6b5b3_versioned_clarifications.md)中 G01、G03、G05、G07 为 SATISFIED_WITHIN_STATED_SCOPE，G02、G04、G06 为 PARTIALLY_SATISFIED。[ADR-005](P3_adr005_acceptance_20261116.md)仅限内部接受，REQ-021 正式验收待办，GAP-032 为 PARTIAL。[历史证据索引](../eval/P3_experiment_evidence_index.md)保留 36 次历史实验 NOT_FULLY_BOUND、人工准备及复核成本未测、每格三次不足以支持统计显著性。干净环境与 Stop／Rollback 为 NOT_EXECUTED。

[V2 指标](../docs/P3_reviewed_metrics_v1.md)继续为 M7 NOT_CHECKABLE、M10 完整率 null、M12 NOT_MEASURED、M13 NOT_APPLICABLE，`approval_verified=false`、`source_authenticated=false`、`runtime_authorisation_verified=false`。真实授权、外部来源和运行身份仍需各自证据。E1～E3 待正式验收，T01～T05 待教师确认。产品、测试、模拟、实验及网络测试均为 NOT_REEXECUTED。
