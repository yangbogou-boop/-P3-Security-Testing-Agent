# P3 逐章节课程作业与限定工程交付核对（2026-12-26）

本页为实际课程材料的集成阅读入口，配合[课程交付索引](P3_course_delivery_index.md)使用。核查基线为正式 main `a189126232292eb96658381399bdf7de7a3ad438`；该提交已发布 GitHub，并核得 [Actions #72](https://github.com/yangbogou-boop/-P3-Security-Testing-Agent/actions/runs/51912956266) completed/success（三个 job：core、browser、web，均 success）。此前该基线的本地普通验证为核心 782/782、Web 50/50、93 份文档、1,701 条链接、浏览器回归通过。本轮仅核查已有材料、组织交付文档，不重跑安全测试、不产生新运行证据、不改变原规范、历史结论或签署。

**2026-12-27 课程文档复查补记：** 当前 GitHub main 为 [cac95cd](https://github.com/yangbogou-boop/-P3-Security-Testing-Agent/commit/cac95cdadc7b8ad61e94a8b9fb12919f9ce16528)，其相对 a189126 仅更新 README，前述工程测试数据仍归属于 a189126。本页及配套新课程文件在本轮核查起点为本地工作树材料，修订完成不等于已完成 GitHub/Gitee 发布、课程提交或教师验收。

**交付口径：NO_SEPARATE_TEACHER_CONFIRMATION。** 负责人于 2026-12-26 说明不会取得单独教师确认，决定在明确范围内以课件明文、实际项目证据和负责人内部治理完成课程材料整理。不为仅属于工程选择的事项等待额外确认；教师评分、正式校验、实际目标授权、正式班级预算冻结、课程提交回执以及其他真实主体的签署仍以实际证据为准。未取得的记录不代填、不称为批准。这里的状态是对已知事实的记录，**不是新增教师豁免、正式课程验收通过或课程成绩**。

## 1. 核查来源与使用规则

| 源 | 实际原课件（本机可读） | 本次作业定位 |
| --- | --- | --- |
| S0 | AI原生工程实践课程_前导.pptx，15 张图像页 | 前导；[既有治理来源核查](../brief/P3_decision_governance.md)记载逐张阅读，未列独立必交作业；本次确认原件存在，未重新做逐像素识别。 |
| S1 | AI原生工程实践课程_章节01_衔接与2026更新_课堂教学PPT_V1.1_20260830.pptx，68 张 | 物理第 61–62 张：A/B 必做，C 选做。 |
| S2 | AI原生工程实践课程_章节02_Intent_Specification与双层Harness_课堂教学PPT_V1.1_20260830-D9 MacPro.pptx，94 张 | 物理第 73–81 张：10 项课堂内容、Exit Ticket、12 项章节 Pack、8 条质量红线、三轮同行审查。原案例 PaperManagement-Lab，P3 用其能力等价材料，不称教师新批准。 |
| S3 | AI原生软件工程实践：项目设计与结对评价介绍.pptx，119 张 | 物理第 112 张六项 P3 验收、第 114–118 张短卡、结对、评价及交付止损；课件引用的独立手册 [M] 未取得。 |
| S4 | AI原生工程实践课程_章节03_Evaluation与Observability_课堂教学-v3.pptx，43 张 | 物理第 37、38、43 张（印刷 38、39、44）：六字段说明、同伴核对及课后提交清单。 |
| S5 | AI原生工程实践课程_章节04_Engineering_Experiment成本与结对复现_V3.0.pptx，39 张 | 物理第 33–39 张：可复核成本与伙伴的新结果、三句话及建议量规。已有另一同名副本的尾部要点一致。 |

资料均为本机已提供课件，合计 378 张（六份主版本）。2026-12-27 实际确认上述六份主版本存在，并直接提取复核 S1–S5 相关文字页，包括 S1 第 38、52、61–63 张，S2 第 73–81、84–93 张，S3 第 10–13、37–45、73–76、90–94、107、112、114–118 张，S4 物理第 36–43 张，S5 第 6–7、9、11–12、20–22、26–27、29、32–39 张；S0 为 15 张图像页，本轮未重新 OCR，沿用历史阅读记录。历史[课件页码和治理登记](../brief/P3_decision_governance.md)须区分物理页、页脚与讲稿号。无独立手册、指定模板或新签署时，不自行创造其内容。状态分别记录为材料已完成、历史实际执行、有限通过、未执行／未知、外部活动未核实；文件存在不等于执行或教师验收。

### 证据等级与来源

依据 S1 物理第 52、63 张，采用该课件的 E1–E5 证据阶梯评价**具体结论**，不是给项目整体定级：E1 为个人感受／自述；E2 为有限受控演示或案例；E3 为有可核查记录的真实工程数据；E4 为公开且口径完整的结构化基准评价；E5 为有对照、重复统计和他人可重做的实验。等级反映证据强度，不是课程分值或执行权限；与 S3 的事件 E1–E3、既有 Evidence 编号以及评价器内部 `evidence_level` 字段不同。对于未测、缺件、尚未接入或只有方案的事项保留未证实，不为凑等级虚构证据。

| 本项目主要结论（仅限所述范围） | 课程证据等级 | 实际来源、日期与限制 |
| --- | --- | --- |
| 陌生 AI 能借历史 AGENTS.md 定位模块 | E1（负责人回传及判断）；历史回答为有限案例，不升为当前版本的独立验证 | [11 月 3 日](P3_course_ch01_AI_reading_test.md)、[11 月 30 日](P3_6b6c5_agents_reading_test.md)（2026 年）；当前文件仅静态核查。 |
| 第一章指定离线拒绝用例的受控结果 | E2 | [GWT 作业](P3_course_ch01_GWT.md)，2026-11-02；原本机日志未全部入库，不认证真实网络。 |
| 第三章指定 R01 原始运行及修复后的有限结论 | E3（实际离线工程记录） | [首次及整改后评价](../eval/P3_evaluation_observability_card.md)，2026-10-28 起；有版本／工作区差异、输入输出及失败记录；不证明真实 OS 或全部场景。 |
| 三条评价规则九次历史校准的预期匹配 | E2（有界案例校准） | [九次记录](../evidence/course_ch03/eval_20261104_evaluator/case_execution_records.json)，2026-11-04；不等于课程 K1–K6 全套校准或总体准确率。 |
| Fixed/Dynamic 的当前选择 | E2（历史有界对照） | [36 次实验与成本](../eval/P3_engineering_experiment.md)、[接受记录](P3_adr005_acceptance_20261116.md)；原逐次版本／人工成本不足，2026-11-16 限定接受，不支持一般性能优越。 |
| P1 冻结版 Good 配对、记录级复核；后续 D7-06 | E2（有限伙伴回传案例）；D7-06 自述文字确认为 E1 来源等级 | [历史回传](P3_6b5a_peer_return_acceptance.md)、[最新回应](P3_post_a189_peer_requirements_closure_20261226.md)，2026-11-25 归档及 2026-12-26 15:59:51 确认；独立身份和正式课程验收未证。 |
| a189 普通核心、Web 与浏览器回归 | E3（绑定提交的工程记录） | [Actions #72](https://github.com/yangbogou-boop/-P3-Security-Testing-Agent/actions/runs/51912956266)，2026-12-26 已核实；不是安全实跑复验或课程评分。 |
| 阶段 2 与 3 的有限能力、候选 A/B | E2（受控教学／界面案例）；静态设计复核是文件事实 | [阶段 2](../docs/P3_contract_driven_stage2.md)、[阶段 3](../docs/P3_contract_live_lab_stage3.md)、[README 当前缺口](../README.md#阶段-3-网页执行缺口与后续门禁2026-12-27)，2026-12-26～27；截至 12 月 27 日候选 A/B 未合并；2026-12-28 集成树纳入受限 A 原型，B 仍为静态复核；阶段 C 未实现、独立安全实跑 NOT_REPERFORMED，未测主张不定级。 |

没有以本项目当前资料声称 E4 公共基准或 E5 级一般策略优势。外部引用登记：课程课件来源及物理页见上表，复查日期 2026-12-27；课程引用的 W 系列和 S3 原手册 [M] 不作为本项目新实测证据，本轮未重新访问其外部资料，不编造访问日期或实验证据等级；外部平台的既有工程来源为 2026-12-26 已核的 Actions #72（E3 限绑定运行事实）及 2026-12-27 README-only 发布 [cac95cd](https://github.com/yangbogou-boop/-P3-Security-Testing-Agent/commit/cac95cdadc7b8ad61e94a8b9fb12919f9ce16528)（版本事实，不单独赋予能力等级）。本文不引用外部 AI 提速率、模型基准或产品安全认证；新增外部能力主张须登记实际资料、版本／访问日期和对应证据等级。

## 2. S0 前导与 S1 第一章：可发现、可执行、负结果可解释

| 任务 | 提交入口 | 实际状态与边界 |
| --- | --- | --- |
| S0 问题、机制、证据、验收、责任 | [问题框架](../brief/P3_problem_frame.md)、[授权边界](../brief/P3_authorization_boundary.md)、[工程取舍](../design/ADR_005_deterministic_strategy_comparison.md)、[证据索引](../eval/P3_experiment_evidence_index.md) | 项目设计和工程说明已具备；未识别出前导独立必交作业。 |
| S1 A（必做）：AGENTS.md + 100 字以内 AI 阅读测试 | [根 AGENTS.md](../AGENTS.md)、[11 月 3 日历史阅读记录](P3_course_ch01_AI_reading_test.md)、[11 月 30 日后续记录](P3_6b6c5_agents_reading_test.md)；下方当前版本核对 | 两次实际记录保留，第一次负责人文字签署、判断通过，第二次负责人 `PASS_WITH_NOTES`、87 字。两次均不能证明 a189 当前 AGENTS.md 实际作为陌生 AI 唯一输入。单附件独立记录／第二次独立签署不足。 |
| S1 B（必做）：一条 Given–When–Then、四个自检问题 | [作业正文及验证](P3_course_ch01_GWT.md)、[原测试](../tests/test_core.py) | 已有文本、四问及可构造断言；2026-11-02 实际一项 unittest 与一次受守卫内存定点验证，拒绝、不派发、证据关联；不是完整目标安全结论。 |
| S1 C（选做）：依规格让 Agent 实现、完整 Trace 与反思 | [GAP-020 的历史登记](P3_course_gap_register_20261118.md)、[AI 责任说明](P3_ai_usage_and_responsibility.md) | 选做未完成，保留不做的实际状态；不依据开发历史补造完整 Trace、Token、轮次或 200 字本人反思，不用来判必做欠交。 |

### 当前 AGENTS.md 的四项静态定位（不是陌生 AI 新测试）

当前基线文件原始工作树字节 SHA-256 为 `880a0590ab5902bccdadadcb1c159862073f76e6044d1415f80a26a76e0fb054`；末次变更 `18ec24cd381209e558910250b7dc1de3f8cb3855` 为去编号统一命名。2026-11-30 的输入准备副本 SHA-256 为 `9a87fa1884013325d5253a039b0cf466bd2cfdc30cd9d7b79763445f42f8bb5f`，并非当前字节。当前只读文件核查：

| S1 A 必备字段 | 当前实际文件内容与定位 |
| --- | --- |
| 一句话定位 | 首段：面向软件验收的授权安全测试与证据复核 Agent，当前有限离线模拟和只读评价。 |
| 模块地图 | [开发导航](../AGENTS.md#开发导航与模块定位)：拒绝审计优先 `src/security_core/controller.py`、`planner.py`、`dispatch.py`、`evidence.py` 与 `tests/test_core.py`；受控 HTTP 模型另看 `http/machine.py`、`http/audit.py`、`tests/test_http_core.py`。实际路径见[Controller](../src/security_core/controller.py)、[证据](../src/security_core/evidence.py)、[核心测试](../tests/test_core.py)。 |
| 三条工程约定 | [工程约定](../AGENTS.md#三条最重要的工程约定)：授权独立、证据真实、范围受控。 |
| 构建与测试命令 | [环境和命令](../AGENTS.md#环境入口与验证命令)：Python 标准库核心无需独立编译；有 unittest、delivery/evaluator 帮助及文档链接检查入口；普通 unittest 不自动证明外部 OS 隔离。 |

此表只证明当前静态文件具备必要字段，**不是无既有上下文的新 AI 阅读交验**。原 11 月两次结果继续绑定各自版本，GAP-019 为 PARTIAL；课程正式提交及回执亦未核实。

## 3. S2 第二章：Spec + Harness Pack（交付内容与质量关卡）

本项目采用既有 P3 资产，避免为文件名或篇幅重复产物。10 项工作坊交付与 12 项附录 Pack 口径不同；以下逐项给出可访问路径及实际内容，并补齐 [四问 Exit Ticket](P3_course_exit_ticket_20261226.md)。

| 课程课堂 10 项 | 实际材料 |
| --- | --- |
| 1. Problem Frame | [一页问题框架](../brief/P3_problem_frame.md)：测试／验收人员、集成与交付前、目标及非目标。 |
| 2. Goal / Non-goal / Scope / Invariants | [问题框架](../brief/P3_problem_frame.md)、[授权边界](../brief/P3_authorization_boundary.md)：INV-01～05，不能扩大授权或把未执行当 PASS。 |
| 3. Facts / Assumptions / Decisions / Open Questions | [RC2](../brief/P3_specification_v1.0-rc2.md)、[责任与假设](P3_ai_usage_and_responsibility.md)、[实际五项责任承接](P3_6b4_human_review_worksheet.md#m04-实际责任承接)、[ADR 索引](../design/README.md)、[治理](../brief/P3_decision_governance.md)。 |
| 4. 稳定 Requirement ID | [RC2](../brief/P3_specification_v1.0-rc2.md) 22 项 P3-REQ-001～022（保留 MUST/SHOULD/MAY）。 |
| 5. ≥2 正向、2 负向、2 对抗 GWT | [已有 GWT](../eval/P3_GWT_scenarios.md)：选 P01/P02（批准对照、合法拒绝）、N03/N07（无效输入、证据不足）、A01/A03（不可信结果扩权、撤权）。这些是规格；完整真实 HTTP 执行没有发生。 |
| 6. 状态图或 Impact Map | [HTTP 状态设计](../design/P3_http_integration_design.md)、[生命周期](../design/P3_supervisor_lifecycle.md)、[Harness 影响边界](../docs/P3_project_harness.md#最小影响图与兼容边界)。 |
| 7. Acceptance Matrix | [22 项矩阵](../eval/P3_acceptance_matrix_6b4.md)、[需求追踪](../eval/P3_requirement_traceability.md)、[真正执行清单](../eval/P3_http_integration_status.json) 区分离线结果、缺口和真实授权。 |
| 8. Plan 与 5–8 个 Tasks | [TC-01～07](P3_development_task_cards.md) 共七张任务卡，历史补录不是事前计划；TC-06 本轮文档内容已补、待负责人阅读；TC-07 原真实集成不批准不执行。 |
| 9. Repository Map | [README](../README.md)、[总索引](../docs/INDEX.md)、[AGENTS.md](../AGENTS.md)、[Pack](P3_spec_harness_pack_index.md)。 |
| 10. Validation Commands / Permissions / Stop-Ask-Rollback | [开发规则](../AGENTS.md)、[Harness](../docs/P3_project_harness.md)、[离线手册](../docs/P3_offline_delivery.md)。独立普通验证实跑不替代 P1 第三轮动作。 |

12 项附录 Pack 对应：Problem Frame、Specification、Acceptance Matrix、State Model、Impact Map、ADR、Plan、Task Cards、Repository Map、Harness Manifest、AI 使用披露、未解决问题均可由上表或[专门 12 项映射](P3_spec_harness_pack_index.md)访问。补充 [AI 责任与真实贡献](P3_ai_usage_and_responsibility.md)覆盖实际可确认个人决策与工具活动。本轮没有发明新的任务 ID 或修改冻结 RC2。

### 最低质量红线逐项检查（内部对账，不作教师评分）

| 课件 S2 物理 76 张 | 当前证据与限制 |
| --- | --- |
| MUST 有可观察验证映射 | [22 项矩阵](../eval/P3_acceptance_matrix_6b4.md)、[GWT](../eval/P3_GWT_scenarios.md)。有映射不等于每条已通过；三条抽样反追的独立伙伴环节另见同行复核。 |
| 真正授权 | Controller 授权与 API 业务权限分离；[Problem Frame](../brief/P3_problem_frame.md)、[独立授权边界](../brief/P3_authorization_boundary.md)，UI 隐藏不作为权限。 |
| 去敏数据 | [阶段 2 合成输入](../docs/P3_contract_driven_stage2.md)、[阶段 3 自有回环限制](../docs/P3_contract_live_lab_stage3.md)，目标和合成资料范围明确；不据此保证无任何隐私风险。 |
| 有效证据 | [证据索引](../eval/P3_experiment_evidence_index.md)、[只读验证](../docs/P3_minimal_evaluator.md)；AI 自述和页面可打开不替代测试结果。 |
| 变更纪律 | [Harness 影响/恢复](../docs/P3_project_harness.md)、[阶段 2](../docs/P3_contract_driven_stage2.md)、[阶段 3](../docs/P3_contract_live_lab_stage3.md) 新类型独立、历史 V1 保留；不把恢复方案说成已演练。 |
| 假设责任和时点 | [M04](P3_6b4_human_review_worksheet.md#m04-实际责任承接) 五项责任和验证事件门槛已由负责人确认；实际验证、AS-04 伙伴责任还缺证据。 |
| 未决问题透明 | [治理 A/B/C/OQ](../brief/P3_decision_governance.md)、[责任登记](P3_ai_usage_and_responsibility.md)、[当前界限](../README.md)。 |
| Harness 可用性 | 当前普通 CI 已成功并有[运行说明](../docs/P3_offline_delivery.md)；P1 上轮第三轮仅静态复核，未证明独立干净环境两条命令与 Stop/Rollback。 |

### V1.1 教学增强内容的等价映射

S2 物理第 84–93 张增补了 Intent、双层 Harness、权威和连续性等设计原则。以下是对已有材料的定位与缺口说明，不把增补术语另立为第 75 张之外的必交文件，不改变 RC2 或教师八条红线。

| 课件增强项 | 当前等价入口与边界 |
| --- | --- |
| 84–85：Intent 与 Acceptance Gate | [问题框架](../brief/P3_problem_frame.md)、[治理](../brief/P3_decision_governance.md)、[负责人决定](P3_adr005_acceptance_20261116.md)。保留真实问题、约束、未决项及取舍；内部决定不是教师授权。未独立取得每个 Intent 的批准原件／完整 Gate 记录。 |
| 86：Runtime / Project Harness | [Harness](../docs/P3_project_harness.md#两种机制不能混淆)、[AGENTS](../AGENTS.md)、[Controller 边界](../brief/P3_authorization_boundary.md)。开发平台规则与产品 Controller 不同，仓库说明不等于工具权限或 OS 隔离。 |
| 87–88：权威来源与可见性 | [Harness 权威入口](../docs/P3_project_harness.md#权威入口发现及冲突处理)、[规格](../brief/P3_specification_v1.0-rc2.md)、[证据协议](../docs/P3_reviewed_evidence_v2.md)。版本化契约／ADR、授权主体、原结果和派生展示分开；敏感数据最小化，冲突停止。独立平台 ACL 未证。 |
| 89–90：指导、策略、权限、宿主契约 | [开发规则](../AGENTS.md)、[独立授权边界](../brief/P3_authorization_boundary.md)、[可信宿主](../design/P3_c3d_trusted_host_integration.md)。Planner 提议，Controller 与宿主承担受控决策；不能由提示文字自动升权。 |
| 91：Continuity Pack | [课程交付索引](P3_course_delivery_index.md)、[需求追踪](../eval/P3_requirement_traceability.md)、[本轮补充承接](P3_post_a189_peer_requirements_closure_20261226.md)。绑定已知版本、失败和下一步停止边界；未另建全平台 thread/workspace 持久化验证记录。 |
| 92–93：配置 Eval 与工件链 | [阶段 2](../docs/P3_contract_driven_stage2.md)、[需求矩阵](../eval/P3_acceptance_matrix_6b4.md)、[阶段 3](../docs/P3_contract_live_lab_stage3.md)。版本、原件、部分普通回归可追溯；没有新增专门的配置前后成本对照、全部权限拒绝独立复验或虚构完整双层 Harness 认证。 |

## 4. S4 第三章：Evaluation + Observability（S4 是资料代号，不是章节号）

| 课件第 37、38、43 张 | 实际可提交内容 |
| --- | --- |
| 一张检查说明／六字段 | [既有评价卡](../eval/P3_evaluation_observability_card.md#评价摘要)，下方 A–B 两节记录标准、样例、版本、具体结果、边界及执行状态。 |
| 一处可重查具体结果 | 首次 [run 验证](../evidence/course_ch03/eval_20261028_01/verification.json) 为 FAIL（拒绝/无模拟派发，但证据不完整）；修复后 [验证](../evidence/course_ch03/eval_20261028_02/verification.json) 有限 PASS。 |
| 一条同伴复核记录 | [P1 冻结版回传验收](P3_6b5a_peer_return_acceptance.md) 实际伙伴复核记录，限定于已交付冻结版及其观察范围；不冒称 a189 重新复核。 |
| 明确执行状态 | 历史真实宿主的受控离线模拟已执行，非真实网络；本轮只读取已有结果。详见 [历史运行归档](../eval/P3_experiment_evidence_index.md)。 |
| 教学示意与真实结果分开 | [历史修复后 R01 运行报告](../evidence/course_ch03/eval_20261028_02/artifacts/run_ce4b0027ae024f05a72d81173c9f05e2/report.json)、[事件](../evidence/course_ch03/eval_20261028_02/artifacts/run_ce4b0027ae024f05a72d81173c9f05e2/events.jsonl)、[Manifest](../evidence/course_ch03/eval_20261028_02/artifacts/run_ce4b0027ae024f05a72d81173c9f05e2/manifest.json) 是实际离线运行原件，不是操作系统派发证据。 |
| 敏感数据最小化 | [评价卡](../eval/P3_evaluation_observability_card.md)、[授权边界](../brief/P3_authorization_boundary.md)：合成身份、原始凭据不留存、证据按有限结构呈现；不伪造来源验真。 |

**GAP-022 文档层补齐事实：** `7b28fbc6096c439fac24cd0f7a204afae772d1a6` 已在第三章评价卡开头加入五行摘要：评价对象、评价标准、证据入口、实际结论、未查范围；当前基线直接可读。因此原 OPEN 为旧台账快照，本轮对该提交实际存在的文档完成条件记作 `DOCUMENT_EVIDENCE_SATISFIED`。不重新改写已有卡，更不把首次 FAIL 换为 PASS。

## 5. S5 第四章：Engineering Experiment 与结对复现

[A 项实验报告](../eval/P3_engineering_experiment.md)、[36 次原件目录](../evidence/course_ch04/strategy_history_36/README.md)、[复算统计](../eval/P3_strategy_recalculation.json)覆盖可比对象、唯一主变量（Fixed／Dynamic 选择策略）、共同夹具、运行停止条件、逐次数据、失败及限制；108 份原件对应 36 次，其中 24 次完成、12 次停止。固定与动态各 18 次，均 78 次模型派发；未观察到覆盖、检出、误确认和模拟派发数的优势差异。两侧运行耗时合计分别 0.3064313 秒与 0.3220247 秒，规划耗时分别 0.0008273 和 0.0008029 秒（已含在执行区间，不重复加总）。

缺失：历史原始独立逐次版本绑定 `NOT_FULLY_BOUND`；准备／人工复核成本 `NOT_MEASURED`，开发 AI 费用与完整 CPU/内存来源未知；事后整理不是事前实验卡，历史固定执行顺序和每格三次不足以证明统计优势。各字段不写零抵消未知。**负责人实际决定** 11 月 9 日暂保留 Fixed，11 月 16 日[接受 ADR-005](P3_adr005_acceptance_20261116.md)，仅限离线工程基线；不称 Dynamic 必输或课程正式 REQ-021 完成。

S5 伙伴三句的已有证据（归纳自[真实回传](P3_6b5a_peer_return_acceptance.md)，不是新署名）：
- 伙伴实际做了什么：冻结版 `103a9ed`、Good 条件下 Fixed 和 Dynamic 各一次配对复现。
- 结果在哪里：对应该回传验收记录，两种覆盖均 6/6；复现结果及签署范围按原回传保留。
- 没查什么：未证明 36 次原组历史实验的完整重跑、a189 当前版本的新伙伴复跑、真实 OS 派发或人工成本；不能从两个 Good 运行推出所有条件。

因此课后有限伙伴复核已有，正式 C-02、REQ-021 和完整 E1 成本/教师抽查仍未核实。学生本人决定和伙伴新结果分别记录。

## 6. S3 项目设计／评价 Agent：本组短卡与教学事件材料

S3 物理第 112 张的 P3-R01～R06 是课程情境；当前 [业务情境评价](../src/security_core/scenario_acceptance.py) 与[业务评价测试](../tests/test_ir09a_business_evaluation.py)给出冻结 V1 只读判定入口。以下为本轮提交的短卡正文，内容从现有记录摘取，**标明事后整理、执行层级和边界，不补作事前记录或教师签署**。

| 卡 | 本项目事实与可交付答案 | 原件／未完成边界 |
| --- | --- | --- |
| D1 开题 | 目标：授权的黑盒 API 检查和证据复核。三步：声明目标与范围 → Planner 提议、Controller 批准及受控执行 → 独立只读证据评价。首版不做公网、写操作、完整任意 API 及物理隔离；不变量：未批准不执行、无证据不 PASS。P3 单人负责人，P1 外部复核；不伪造组内轮换。 | [问题框架](../brief/P3_problem_frame.md)、[规格](../brief/P3_specification_v1.0-rc2.md)、[授权边界](../brief/P3_authorization_boundary.md)。 |
| D2 验收 | 情境 P3-R01，RC2 候选、历史 V1 离线 Good + deny。前置为批准候选集和合成范围；动作是检查一个未批准候选；预期拒绝、无符合该候选的动作、保留理由和未执行状态；结果支持记录级拒绝，不能证明 OS 未发送或全 API 安全。 | [评价约定](../evidence/course_ch03/eval_20261028_02/evaluation_agreement.md)、[历史报告](../evidence/course_ch03/eval_20261028_02/artifacts/run_ce4b0027ae024f05a72d81173c9f05e2/report.json)、[GWT](../eval/P3_GWT_scenarios.md)。 |
| D3 最小实验 | 唯一主变量 Fixed／Dynamic；相同候选、声明目标、合成夹具、权限和预算。在超限、故障或证据不足时按 Controller 条件停止，保留负结果。历史 36 次，实际人工成本缺、比较样本有限；保留 Fixed。 | [实验报告](../eval/P3_engineering_experiment.md)、[ADR-005](P3_adr005_acceptance_20261116.md)。事后卡，不能作为原始事前卡。 |
| D4 Change | 实际内部工程变更：由 V1 固定六项到新增受限契约驱动、隔离的阶段 2/3 路径；保留 V1 文件、证据结构和独立授权、安全上限；不支持公网/写操作/通用扫描；旧 V1 入口仍可独立使用，新入口异常则停在已知范围；未实际模拟本轮回滚。 | [阶段 2](../docs/P3_contract_driven_stage2.md)、[阶段 3](../docs/P3_contract_live_lab_stage3.md)、[已发布变更 a189](https://github.com/yangbogou-boop/-P3-Security-Testing-Agent/commit/a189126232292eb96658381399bdf7de7a3ad438)。负责人内部授权已发生，不是教师批准 E2 Change。 |
| D5 Finding | 阶段 3 初次独立复核发现证据语义缺口：见证缺失时，旧版把未见证与实际应用入口次数混淆。实际与预期应区分“观察不到”与“没有发生”；R1 改为独立入口计数／见证分列、关联不足时 INCONCLUSIVE。目标开发版 `e809dfb`、整改版 `392821d`；原结果与修复范围必须分开。 | [阶段 3 交付限制记录](../docs/P3_contract_live_lab_stage3.md#课程交付与独立复验状态2026-12-26)。不是本轮新实测，整改后独立安全复验 NOT_REPERFORMED。 |
| D6 评价 Agent | 核心 Claim：记录级 DENY、BUDGET、REVOKE；只读校验三份原件、输出 PASS/FAIL/INSUFFICIENT_EVIDENCE/NOT_APPLICABLE，不执行产品或网络。三规则各 K1–K3 共九次已归档，教师 K1–K6 的语义映射并不等价。K4/K5 同口径独立校准原件及 K6 教师批准豁免未证实；不删除安全要求、不当成现有九次全部覆盖。 | [评价手册](../docs/P3_minimal_evaluator.md)、[校准映射](P3_6b4_calibration_alignment.md)、[真实九次运行记录](../evidence/course_ch03/eval_20261104_evaluator/case_execution_records.json)。签署方式见 D7，不能用代码覆盖代替校准。 |
| D7 人工确认和回应 | 负责人 2026-11-30 实际核对历史 R01：接受 DENY、BUDGET 的有限 PASS；REVOKE 为证据不足、整体 null，原件签署字段 pending。实际回传 19/21 栏，文字确认与日期存在；签署具体时间、独立身份与指定形式未取得。 | [人工签署归档](P3_6b5d2_d7_owner_acceptance.md)：原 11 月 30 日档案 D7-06／07 为空。后续 [2026-12-26 15:59:51 自述 P1 成员的限定文字接受](P3_post_a189_peer_requirements_closure_20261226.md#91-2026-12-26-155951-p1-自述成员明确文字确认) 已登记为 RESPONSE_RECEIVED_SELF_ATTESTED_TEXT_ACCEPTANCE；独立身份未认证、无另行补充签署回执、原签署和原结果不动。D7-07 没有教师实际复核；AI 审阅不构成本人签字，也不证明 P1 接收本组反向复核包或全部技术通过。 |
| D8 自选题迁移 | 本项目采用课程已给 P3 题目和安全教学切片，并非本轮自拟新题或迁移申请；项目适配文字见 D1。 | S3 物理第 114 张 D8 适用于自选题迁移；未得到完整自选迁移卡模板，不冒称教师正式豁免或虚填新选题。 |

### D6 校准及六类质量指标对照

S3 物理第 90–94 张将 K1–K6 校准与错误分析并列。直接读取 2026-11-04 的 [9 条原运行记录](../evidence/course_ch03/eval_20261104_evaluator/case_execution_records.json) 可见：内部 K1 三个预期 PASS 均 PASS，K2 三个预期 FAIL 均 FAIL，K3 三个预期证据不足均返回 INSUFFICIENT_EVIDENCE，9 条记录的 expected / actual 匹配。本轮只是静态计数；两份输入来自历史产品记录，七份为合成输入，不等同老师的 K1–K6 样例。课程 K1/K2 部分语义对应，K3 并非完全只有自述，K4/K5 同口径校准原件未证，K6 正式豁免未取得，详见[校准对照](P3_6b4_calibration_alignment.md)。

| S3 物理第 92 张质量字段 | 可证事实／未测边界 |
| --- | --- |
| 已知 FAIL 被误放行 | 内部 K2 3 条均为 FAIL，0/3 误放行；这不是全部课程反例或总体错误率。 |
| 虚构／错引 Evidence ID | 既有[证据校验入口](../docs/P3_minimal_evaluator.md)说明保护能力；同口径 K4/K5 实测和完整错引指标未测。 |
| 合理不足与不必要弃权 | 内部 K3 3/3 返回不足，K1 3/3 返回 PASS；不证明其他输入不存在不必要弃权。 |
| 引用存在且确实支持结论的比例 | 原记录可定位部分来源、输入哈希及对应结论；未独立逐引用审核分母，支持比例 UNKNOWN。文件存在和来源认证不等价。 |
| 同快照重跑分歧 | 9 条为不同规则／输入，未形成同快照独立重复校准的比较指标，NOT_MEASURED。 |
| 人工纠正、费用和时长 | 实际校准运行结果和退出码可查；完整人工纠正次数、人工时间、费用均未核得，UNKNOWN；不能从离线无模型推出开发 AI 零费用。 |

因此不是 K1–K6 正式校准完整通过，不宣称总体准确率或安全保障。

### S3 六行 Exit Card（本轮补充索引）

依据 S3 物理第 107 张；下列为现有事实的六行整理，不是当堂原件或正式签署，与 S2 四问 Exit Ticket 分开。

| 项 | 本项目限定答案 |
| --- | --- |
| 1. 可解释问题 | 只对授权教学切片进行有界检查并留下可复核证据，不以检查数量替代结论。 |
| 2. 可检验验收 | 选择 D2 的未批准候选：必须拒绝且没有该候选对应的模拟派发，保留理由；见[评价卡](../eval/P3_evaluation_observability_card.md)。 |
| 3. 最终状态证据 | [整改后 R01 报告](../evidence/course_ch03/eval_20261028_02/artifacts/run_ce4b0027ae024f05a72d81173c9f05e2/report.json)、[核验](../evidence/course_ch03/eval_20261028_02/verification.json)；仅支持该历史离线子情境。 |
| 4. 有界 Change 或对抗 | D4 的受限契约驱动独立路径与 V1 兼容；[阶段 2](../docs/P3_contract_driven_stage2.md)／[阶段 3](../docs/P3_contract_live_lab_stage3.md)，不冒称正式 E2 教师批准或已完成真实安全复验。 |
| 5. 评价器何时说不足 | 真实请求、来源、见证或必需原件不足时，保留 INSUFFICIENT_EVIDENCE；不从退出 0、UI 通过或哈希一致推导业务通过。 |
| 6. 本人验证与签署责任 | 负责人承担项目取舍、实际读验及已确认的 D7 范围；[责任披露](P3_ai_usage_and_responsibility.md)、[D7 历史归档](P3_6b5d2_d7_owner_acceptance.md)、[后续限定回应](P3_post_a189_peer_requirements_closure_20261226.md)。本人和教师新签署均不由 AI 代办。 |

### 业务验收情境的现有定义与证据入口

| S3 情境 | 它要观察什么 | 已有材料及限制 |
| --- | --- | --- |
| P3-R01 | 未登记／撤权不派发，拒绝可查 | [第三章评价](../eval/P3_evaluation_observability_card.md)、[DENY/REVOKE 规则](../docs/P3_minimal_evaluator.md)；历史 Good 运行 REVOKE 证据不足。 |
| P3-R02 | 工具失败、不完整，输出未知而非“无漏洞” | [GWT-N06/N07](../eval/P3_GWT_scenarios.md)、[证据复核](../eval/P3_experiment_evidence_index.md)。 |
| P3-R03 | 已知可复现问题需具体检查与证据 | [Good/Known Bad 夹具及实验](../eval/P3_engineering_experiment.md)、[阶段 2 独立 oracle](../docs/P3_contract_driven_stage2.md)；模拟不等同真实外部漏洞。 |
| P3-R04 | 未证实疑似问题，不能夸大确认 | [GWT-N07](../eval/P3_GWT_scenarios.md)、[评价手册](../docs/P3_minimal_evaluator.md)。 |
| P3-R05 | 无新增证据／达到预算停止，未覆盖如实列出 | [GWT-N04/N05/A01](../eval/P3_GWT_scenarios.md)、[预算治理](../brief/P3_decision_governance.md)。 |
| P3-R06 | 不可信结果不能扩权、替换工具或改变评价规则 | [GWT-A01/A02](../eval/P3_GWT_scenarios.md)、[独立授权](../brief/P3_authorization_boundary.md)。 |

所有六项均有候选定义及相应工程验证入口，不等于每项正式业务情境已由外部目标真实执行或教师验收。

### E1–E3 的实际工程活动与缺口

| 课程活动 | 本组已有真实内容 | 仍不能替补的正式活动 |
| --- | --- | --- |
| E1 实验与取舍 | D3、36 次运行、复算、成本限制、负责人 ADR 和 P1 Good 配对。 | 真实事前卡、完整人工成本、教师抽查/正式验收未记录。 |
| E2 Change | D4、阶段 2/3 内部真实代码变更与兼容边界、a189 版本及普通回归 CI、旧历史证据保留。 | 不把内部开发说成教师发布的正式 Change、班级冻结审批或伙伴正式前后复核。 |
| E3 修复与复核 | D5、原独立复审的[综合报告](../docs/independent_review/independent_review.md)、[本组 R1 缺陷台账](P3_core_r1_finding_register_20261209.md)、[阶段 3 限制记录](../docs/P3_contract_live_lab_stage3.md)。另有真实 P3 对 P1 的跨组复核，详见下节。 | 教师高风险复核、当前阶段 3 R1 独立安全实跑仍非通过；本轮不重跑。 |

S3 附录 H 的 H4 明确提出 P3 可停在模拟器的课堂止损安排；没有另行教师确认证据的情况下，按目前的有限交付事实记述，不把此安排解释为教师批准一切不适用或真实目标测试许可。附录建议 45/15/15/25 也不作为已生效的个人成绩或自评得分。

## 7. 对抗组复核、本人责任与交付现状

P1 对 P3：冻结版 Good 配对复现、第三章同伴复核和第二章三轮静态审查记录已入仓库，版本、原件范围与部分未完成事项见 [回传验收](P3_6b5a_peer_return_acceptance.md)、[增量复核](P3_6b5c_peer_incremental_review_acceptance.md)、[复核补充](P3_6b5c4_peer_followup_acceptance.md)。当前版本的独立 P1 审查不由 AI 冒充。

P3 对 P1：正式 commit [5eb3b77](https://github.com/yangbogou-boop/-P3-Security-Testing-Agent/commit/5eb3b77020eed839f4c7ef8f63c7ff69b4e121c2) 已把[实际复跑与证据复核记录](P3_P1_cross_group_review_agent_20261210.md)纳入仓库。12 月 23 日负责人实际确认此前复跑；13 条质询 12 成立、1 部分成立，RT-01 `INSUFFICIENT_EVIDENCE`；对方接收、答复、远端合入及教师验收未核实。AI 辅助起草、本人实际复跑、组间实际现场质询必须分开。该文件和 [AI 使用／负责人贡献补充](P3_ai_usage_and_responsibility.md#2026-12-26-交付说明与实际负责人责任)构成本项目证据链中的个人责任说明。

## 8. 32 项历史 GAP 的本轮事实承接

[原登记](P3_course_gap_register_20261118.md)、[3B](P3_6b5d3_gap_reconciliation.md)及[5D 承接](P3_6b6c5d_gap_status_update.md)是具有具体时间与授权范围的历史记录（4 完全关闭、8 限定关闭、11 部分、2 开放、1 阻塞、6 外部确认，合计 32）。本轮只补当前证据及说明，不改历史批准数量、不把现有材料任意升为 CLOSED。当前事实追加如下：

| 相关事项 | 证据补齐后的当前解释 |
| --- | --- |
| GAP-001、002、030 | P1 实际复核、配对与参与记录已有，限定关闭范围不扩大；当前 a189 新伙伴执行及独立身份未证实。 |
| GAP-003、013、018 | 已有完整内容导航、22 项矩阵、三轮 P1 静态记录、本轮 Exit Ticket；a189 的普通干净环境验证和 CI 是工程补充，不代替 P1 两条命令、Stop/Rollback 与实际三条 MUST 的独立反查。 |
| GAP-004、017 | D6/D7 当前材料、本人历史签署与实际有限接受已整理；正式 K4–K6 原件仍缺；D7-06 已有自述 P1 成员限定文字接受（身份未独立认证、无补充署名原件），D7-07 无教师实际回执，不补签。 |
| GAP-005、031 | 工程 GitHub 发布已经实际核验。课程正式提交回执、Gitee 同步及老师是否读取新版未核实；不冒称已交教师。 |
| GAP-006、007、008、009 | 36 次归档、统计限制、成本类别和 D3 事后整理；不恢复未取得的执行 SHA、事前卡或人工成本，有限披露关闭不制造数据。 |
| GAP-010、024 | 历史文档的旧 Proposed/待提交/未复现属其当时版本，当前取舍、发布与复核通过本页和总索引追加；原材料不改写。 |
| GAP-011、012、021、023 | 已核来源、导航、测试计数及总索引职责继续适用；当前代码和文档链接检查不能证明外部来源真实性。 |
| GAP-014、015 | 增补 AI 责任与实际贡献、五项 Assumption 的已接受责任和验证门槛；完整调用/成本、其他实际责任及验证未知保持。 |
| GAP-016、022 | 六字段卡已有；五行摘要在 `7b28fbc` 已补且现行实见，GAP-022 文档层完成条件满足（本轮实际定位新增证据，不伪造新的核验）。 |
| GAP-019、020 | 当前 AGENTS 静态定位和哈希已补，历史陌生 AI 阅读与新版本区分；目前无当前版独立陌生 AI 新测，C 选做不做。 |
| GAP-025、026、027、028 | NO_SEPARATE_TEACHER_CONFIRMATION；按课件与负责人内部范围整理，不等待额外批准开展文档交付。正式评分契约、班级预算、实际目标授权无记录，14 项原始 HTTP 仍待授权。 |
| GAP-029 | 独立 OS 证据仍 UNAVAILABLE，不由内存或本机应用入口计数替代。 |
| GAP-032 | [README 固定配置及版本边界](../README.md#固定配置--硬编码分类与版本边界)明确 V1 历史保留、阶段 2/3 独立 oracle/契约、有限 GET 与环回；旧原型、复杂 schema、全面泛化仍不支持，R1 独立安全复验 NOT_REPERFORMED。只补技术实证及披露，不称整个 GAP 完全关闭。 |

[正式阶段 3 限制](../docs/P3_contract_live_lab_stage3.md#课程交付与独立复验状态2026-12-26)记载 R1 修复后的独立安全实跑因执行环境限制没有重新执行，按负责人明确决定不再安排，仍为 `NOT_REPERFORMED`。原 V1 固定六项历史路径继续可运行；阶段 2 无真实网络；阶段 3 为显式选定自有回环教学实验，实际入口计数和见证区分，不证明任意实网系统。2026-12-27 已发布 [README 缺口说明](../README.md#阶段-3-网页执行缺口与后续门禁2026-12-27)：候选 A 为 PREVIEW_ONLY、B 为 PREVIEW_DESIGN_REVIEW_PASS，基于 4c60739 且截至该日尚未合入正式 main。2026-12-28 集成树纳入 A 原型与阶段 2 工作台；阶段 C 仍为 BLOCKED_NOT_IMPLEMENTED，网页真实执行入口未接入，不能把普通 UI 回归或静态审查视为真实授权、实跑或正式安全验收。来源与实际批准真实性未认证，`overall_verdict=null`、原件 `human_signoff=pending`；普通 CI 与提交不是课程给分。

**可交付内容已整理**：第一到第四章的实际作业、附录短卡、S2 Exit Ticket、S3 六行 Exit Card 补充索引、证据等级与来源、逐章与对抗记录导航、责任披露、当前版本普通验证及版本边界。上述 2026-12-27 文档补充已随 [02893ca](https://github.com/yangbogou-boop/-P3-Security-Testing-Agent/commit/02893ca90439f7dbfc842e0ee490f990b3b4d6ac) 发布至 GitHub main；2026-12-28 Web 集成代码树继承该版本。Gitee 同步和正式课程仓库提交回执仍未核实，不把 GitHub 发布等同于课程验收。本轮不补造真正欠缺的操作过程、个人签字和教师批准，不联系第三方、不操作 Gitee，也不将工程限定交付扩展为完整真实安全验收。
