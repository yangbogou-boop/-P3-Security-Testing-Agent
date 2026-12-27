# 第二章课内 Exit Ticket（2026-12-26 补充）

来源：S2《Intent Specification 与双层 Harness》课堂PPT物理第 73 张四问。本文按现有 P3 实际项目回答，作为课程交付补充；并非当堂二分钟原始记录或教师验收结果。基线 `a189126232292eb96658381399bdf7de7a3ad438`；2026-12-27 文档复查时 GitHub main 为 README-only 提交 [cac95cd](https://github.com/yangbogou-boop/-P3-Security-Testing-Agent/commit/cac95cdadc7b8ad61e94a8b9fb12919f9ce16528)，不改变本四问的历史范围。依据[规格](../brief/P3_specification_v1.0-rc2.md)、[问题框架](../brief/P3_problem_frame.md)、[Harness](../docs/P3_project_harness.md)和[已实际运行的历史证据](../eval/P3_experiment_evidence_index.md)。

| 四问 | 项目答案（本轮整理） |
| --- | --- |
| 本组最重要的一个 MUST | P3-REQ-007：Controller 独立授权。Planner 的候选只是请求，不是执行权；只有经可信范围、身份、动作、预算和状态核对的候选才可进入执行。违反时拒绝，并将未执行与 API 安全结论区分。依据[规格](../brief/P3_specification_v1.0-rc2.md)、[GWT-N03/A02](../eval/P3_GWT_scenarios.md)及[第三章拒绝证据](../eval/P3_evaluation_observability_card.md)。 |
| 最危险的一个 Assumption | AS-01：可信 Python 宿主中不存在任意同进程恶意代码。若该假设不成立，模块分离不足以证明独立 OS/物理隔离。项目负责人承担架构验证责任，触发时点为扩大信任域或主张更强隔离之前；该前提未被独立测量证明。依据[实际责任承接](P3_6b4_human_review_worksheet.md#m04-实际责任承接)及[Harness](../docs/P3_project_harness.md)。 |
| 最应该机械化的一条规则 | 未批准候选不得进入执行；不能由 Planner 或结果文字扩大批准集合。程序按 Controller 状态及结构化候选门禁判断，未知或冲突拒绝，关联审计与派发记录；被拒绝的用例业务结论仍 INCONCLUSIVE。证据核验确认的是完整性与记录级事实，不能仅凭自身日志证明 OS 未发送。依据[Controller](../src/security_core/controller.py)、[受控 HTTP 模型](../src/security_core/http/machine.py)、[核心测试](../tests/test_core.py)与[评价卡](../eval/P3_evaluation_observability_card.md)。 |
| 一个必须 Ask Human 的条件 | 发现新目标、超出已声明／批准的身份动作范围、真实网络授权或证据来源存在冲突时，停止受影响工作、保留证据，不自行扩大范围或擅自重试；由实际有权目标所有者／授权角色明确授权后才可能执行。项目负责人可决定一般工程取舍，不能自行把未取得教师批准或外部目标授权当作真实批准。依据[授权边界](../brief/P3_authorization_boundary.md)、[治理](../brief/P3_decision_governance.md)、[开发规则](../AGENTS.md#停止恢复与责任)。 |

这四项可明确对应 P3 的真实工程行为及可查证据，不将教学案例 PaperManagement-Lab 原始名称或未批准规则机械移植成 P3 的正式评分契约。当前有限契约驱动实现及旧 V1 边界见[README](../README.md)；提交状态和其他章节见[逐章节交付核对](P3_course_assignment_closure_20261226.md)。S1 证据等级及引用另见[证据等级与来源](P3_course_assignment_closure_20261226.md#证据等级与来源)；S3 第 107 张六项最低行动另见[六行 Exit Card](P3_course_assignment_closure_20261226.md#s3-六行-exit-card本轮补充索引)，不是本四问。本页所述文档与规格属于静态定位，第三章历史受控运行的记录范围按 E3，其他未实测能力不评级；不冒称已当堂提交、教师批准或完成真实网页执行。
