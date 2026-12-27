# P3 对抗组复核意见补充承接与规范追溯（2026-12-26）

**文档类型：POST_A189_NON_NORMATIVE_SUPPLEMENT / OWNER_DOCUMENTED。** 本文件是 P3 项目侧在提交版本 a189126232292eb96658381399bdf7de7a3ad438 上，依据既有记录补齐可由本方完成的解释、GWT 补充导航和反向追溯。冻结 RC2、正式 GWT、原 P1 Finding、历史测试及签署均不改写；本文件不创设新的正式需求、实际运行、许可、签名、P1 复核意见或教师验收结论。本轮没有执行产品/安全测试、HTTP 请求或新增实验。

负责人明确说明本课程不会获取教师的另行确认，因此本次交付不等待单独签署或审批。**NO_SEPARATE_TEACHER_CONFIRMATION** 表示本轮不安排这种外部确认，不表示教师已批准、已免除真实目标许可或已完成正式验收。**OWNER_DOCUMENTED** 仅表示由本项目完成整理、说明及候选口径，不是新增实际签署或已获同伴接受。对证据不足的事项使用 PARTIAL、NOT_REPERFORMED、NOT_MEASURED 或现有原状态，不把普通测试通过推成安全验收通过。

**2026-12-27 状态导航：** D7-06 最新为 `RESPONSE_RECEIVED_SELF_ATTESTED_TEXT_ACCEPTANCE`（2026-12-26 15:59:51，见 §9.1）；自述 P1 成员明确接受限定补充说明，不是新签署件、独立身份认证、技术重验或对当前代码的重新验收。D7-07 教师实际复核未取得；正式提交回执和 Gitee 同步仍未核实，不能因本方文档完备认定课程已验收。

主线已经完成受限课程交付整合；实际适用范围见[项目 README](../README.md)、[阶段 2 契约驱动离线](../docs/P3_contract_driven_stage2.md)和[阶段 3 回环教学实验及独立复验边界](../docs/P3_contract_live_lab_stage3.md)。新增能力不属于 P1 原冻结版复核对象，也不等于 P1 对当前版重新签认。可与[课程交付索引](P3_course_delivery_index.md)及[此前集中决策](P3_6b5c5_residual_specification_decisions.md)合读。

## 1. 对抗组意见的本方承接边界

P1 → P3 原始冻结复核为 103a9ed；后续静态增量为 16e1137，补充复核为 e9aa69c。[原 Finding 登记](P3_6b5a_peer_finding_register.md)、[冻结版回传验收](P3_6b5a_peer_return_acceptance.md)、[增量复核](P3_6b5c_peer_incremental_review_acceptance.md)、[补充复核](P3_6b5c4_peer_followup_acceptance.md)共同给出原要求、证据、范围和实际意见。此前集中决策的 13 项原状态保持可追溯：3 项限定 CLOSED、6 项 ACCEPTED_WITH_LIMITATIONS、2 项 STILL_OPEN、1 项 OPEN、1 项 NEEDS_TEACHER_CONFIRMATION。F1-01/02 属已限定关闭的交付质量事项，不重复计入 13 项。本方向的 C-01～09、N-01～04 与[反方向 P3→P1 Q1～Q13](P3_P1_cross_group_review_agent_20261210.md#3-质询整改与剩余问题) 是不同对象、版本和证据，不合计为同一次评审。

| Finding | 原问题概括 | 原状态 | 本轮已有材料/补齐的文档 | 仍不能由本方文档关闭的事项 |
|---|---|---|---|---|
| C-01 | 授权到期独立正式场景缺失 | STILL_OPEN | 第2节给出四个有既有局部证据的补充 GWT 和真实边界未验证项；文档导航已补齐 | 冻结正式场景未增改；真实在途撤回/取消效果及正式验收仍未证明 |
| C-02 | 跨版本整轮停止语义与阈值缺口 | STILL_OPEN | 第3节明确原文、各实现和保守项目候选口径 | 非一致的实现不得冒称统一规范；累计阈值、跨版本完整验收未获证据 |
| C-03 | 名额/尝试统计对象和措辞冲突 | ACCEPTED_WITH_LIMITATIONS | 第3、5节补计数对账；先 Controller 登记、再计尝试；原 RC2 原文优先 | 各实现计数版本不同；不改变正式条文或历史数值 |
| C-04 | 历史批次、测试数、执行版本对账 | ACCEPTED_WITH_LIMITATIONS | 保留[历史证据索引](../eval/P3_experiment_evidence_index.md)与阶段3新证据分列；第5节引用原件 | 原36次逐次绑定缺口、Linux 618及缺失原日志不能补造 |
| C-05 | RC2 19场景与 GWT 32行导航缺口 | CLOSED（限导航） | 维持19父场景＋13细化及原矩阵，不新增正式编号 | 不是所有场景真实验收通过 |
| C-06 | 五项 INV 反向定位不清 | ACCEPTED_WITH_LIMITATIONS | 原矩阵的 INV 附录与第5节三 MUST 反向链补充定位 | INV-02 迟到响应的时序关联不单独证明全部授权/预算字段不变、独立 OS 层不变量 |
| C-07 | 课程七项指标与额外规划开销、基础闭环含义 | NEEDS_TEACHER_CONFIRMATION | 第4节内部采用七项＋一项工程观察，列七条闭环核查条件，并以 NO_SEPARATE_TEACHER_CONFIRMATION 交付 | 不宣称正式课程分数、教师裁决或 REQ-021 正式验收 |
| C-08 | Harness 根入口描述与 AGENTS 不符 | CLOSED（限入口） | 维持[根入口](../AGENTS.md)和[Harness](../docs/P3_project_harness.md) | 干净环境的伙伴实际走查是另一要求 |
| C-09 | REQ-001 正向覆盖不足 | ACCEPTED_WITH_LIMITATIONS | 第4.1节明确 N01 权威映射、P01/P02 补充正向导航、新旧证据分层 | 历史原场景未被新本机范围逐项正式认证 |
| N-01 | 原回传缺完整正文与原日志 | ACCEPTED_WITH_LIMITATIONS | 保留[静态证据补充](P3_6b5c4_static_evidence_supplement.md)及本文件实际仓库相对链接 | 受控原件、摘录外目标与日志完整性不能凭整理证明 |
| N-02 | 日志/执行身份追溯不足 | ACCEPTED_WITH_LIMITATIONS | 第5节区分执行身份、归档提交及后来交付版本；沿用21条日志摘录 | 不补齐已缺失的完整原始日志或历史逐次身份 |
| N-03 | Git blob/Windows 工作树/换行归一摘要口径 | CLOSED（限已核23路径） | 保留原三类摘要口径；新增精确字节规则另见阶段2文档 | 不把23路径限定关闭扩大为全部来源认证 |
| N-04 | REQ-001 正式稳定行与附录双轨权威关系 | OPEN | 第4.1节项目侧职责关系明确，文档问题已说明 | 本方补充时尚未获得 P1 对新说明的独立复核意见；§9.1 后续仅有自述成员限定文字接受，非技术验收，正式规范仍原样 |

本文件完成的是**可交付的本方文档补充**；正式 Finding 状态及旧对抗组原判定不被覆盖。对于明确关闭的原事项继续保持限定关闭；对 C-01、C-02、N-04、C-07，分别解决文档描述、来源或导航层面的可补部分，不伪造对抗组结论。

## 2. C-01：授权到期的补充 GWT 与具体证据

权威条款：[RC2](../brief/P3_specification_v1.0-rc2.md) §4 项7–8、§6 P3-REQ-011/012、§7“授权失效／撤权”；[正式 GWT](../eval/P3_GWT_scenarios.md) N01 是输入缺失/矛盾的相邻边界，A03、A03-a 对应可信撤权/仲裁，不等同于到期。[原验收矩阵](../eval/P3_acceptance_matrix_6b4.md) C-01 附录和[版本化说明](P3_6b5b3_versioned_clarifications.md) D01 已记录部分测试与历史日志定位。本节给出独立补充说明，编号 SUP-EXP-01～04 仅为本文件导航号，不计入冻结19个主体场景及其13个细化子变体（合计32条），不增加正式评分项。

| 补充场景（本方 GWT 导航候选） | Given | When | Then（保守验收口径） | 已存在的实际局部证据与范围 |
|---|---|---|---|---|
| SUP-EXP-01：开始时许可已到期 | 合成审核对象已绑定，时钟所示许可失效，未开始业务处理 | Controller 在启动检查点核验有效期 | 不启动夹具/不接纳实际派发；记录 AUTHORIZATION_INVALID 或该实现定义的到期预检拒绝，不能记录业务 PASS | [V2 test_expired_licence_blocks_start](../tests/test_reviewed_runtime.py) 原断言 STOPPED、AUTHORIZATION_INVALID、夹具启动0；历史 F2 实施/独审 full.log 各 L573 登记 OK。另有[阶段2 test_expired_approval_rejected](../tests/test_contract_driven.py) 校验已过期合成 scope 拒绝 |
| SUP-EXP-02：执行推进中到期 | 合成计划合法登记，但尚有未处理候选；许可有效期随后耗尽 | Controller 在下一接纳/派发/结束核验点检查许可 | 停止后不得新增派发，已有证据保留；未处理候选维持 INCONCLUSIVE，拒绝不伪装实际 HTTP | [test_expiration_during_run](../tests/test_core.py) 历史记录 8个计划、0尝试、0假派发、AUTHORIZATION_INVALID，F2两份 full.log各L155 |
| SUP-EXP-03：已接受但尚未消费时到期 | V2 内存交付已被接受，但尚未启动处理；许可耗尽 | 消费前复核发现失效 | 保留既有接受事实；中止未消费的交付；新增夹具启动0；不可把已接受计数重写成0 | [test_licence_expiry_between_accept_and_consume_aborts_ticket](../tests/test_reviewed_runtime.py) 历史接受1、消费0、中止1、夹具启动0、AUTHORIZATION_INVALID；F2两份 full.log各L578；同模块另有 test_licence_expiry_before_delivery_blocks_fixture |
| SUP-EXP-04：自有教学回环限定适用边界 | 显式选定本机回环教学范围及有限时效；不具备第三方真实授权 | 在已定义派发门禁发现到期 | 保守停止且不新增连接/派发；保留各自实际观察计数，不推断独立 OS 保证或已送达字节撤回 | [阶段3作者受控测试](../labs/contract_http_lab/test_product_live.py) test_binding_drift_and_expiration_stop_before_connect 及[夹具测试](../labs/contract_http_lab/test_lab.py) test_expiry_prevents_client_attempt_before_socket 已有作者回执；不外推实际在途效果 |

源记录分层：

- 前三类旧局部证据归属见原矩阵和 D01：F2 实际执行身份为 711550a 加当时审核补丁，代码字节对应 7178dbb；不是本次 a189 新执行。历史日志按原来源引用。
- 阶段3作者的普通日志 official-all.log、controlled-tests.log 已在先前只读核对中实际存在，前者含上述新旧到期具名测试的记录，后者为31项受控回环测试的作者记录。归档摘要及范畴见[阶段3交付记录](../docs/P3_contract_live_lab_stage3.md)；这些原日志留存于阶段3独立开发工作树的受控运行目录，未作为仓库公开文件，不构造虚构的相对文件链接。作者验证不是独立整改复验。
- 真实在途请求可能已有字节发送，现有离线中止票据和自有回环连接前观察**不能证明已发送信息撤回、实际在途取消成功或独立 OS 全面未派发**。同检查点的可信撤权优先于授权失效，仍按既有规范；不要把到期与撤权合成一个原因。

本轮 C-01 文档子项 OWNER_DOCUMENTED；新增文档 GWT 使问题可读、可追溯，不要求教师另外签认才能交付本文。原冻结正式场景仍未改，P1 对新提交的复核和真实外部/正式在途验收仍不具有证据，保留 STILL_OPEN 的历史状态。没有新增或执行反例。

## 3. C-02/C-03：停止规则、阈值、版本与计数对账

### 3.1 规范来源与当前实现范围

[RC1](../brief/P3_specification_v1.0-rc1.md) §7 5xx／无法解析预期 JSON 行明确提出停止本轮并标记 RESPONSE_ERROR；[RC2](../brief/P3_specification_v1.0-rc2.md) §7 对应行沿用 RC1，强调避免连续无效请求；GWT-N06 指向 §7 停止、不自动重试。两版均未定义累计连续次数 N、滑动窗口或其他 5xx/解析错误数字阈值。冻结包原 RC1 文件已在 6B-5B/D02 和[矩阵 C-02 附录](../eval/P3_acceptance_matrix_6b4.md)定位，纠正“RC1 不在原包”的观察；这不解决正式跨版本整轮停止语义。RC2 §4 项7 的**既有试跑数字**为累计8个计划名额、逻辑90秒、并发1，同检查点撤权 > 授权失效 > 运行错误 > 预算耗尽，时间预算优先于单请求 TIMEOUT；不把这些试跑数字当作教师冻结的预算或 5xx 次数阈值。

| 版本/层级 | 已有明确行为（静态读代码/原证据） | 本轮保守解释 |
|---|---|---|
| V1 历史 HTTP 模型 | [machine.py](../src/security_core/http/machine.py) READ 中解析器失败会进入 RESPONSE_ERROR；结束阶段将 [protocol.py](../src/security_core/http/protocol.py) 的 verdict.reason 交 poll；5xx 本身不是漏洞证据，缺可靠证据判未确定，有独立确认违例证据时按该协议保留已经支持的 FAIL | 记录既有原因和终态；模拟状态不是实际网络结论。终态不可重开，不以重复请求恢复额度 |
| V2 reviewed / 阶段2内存 | [reviewed_protocol.py](../src/security_core/http/reviewed_protocol.py) 对无法可靠确认的异常响应给出 INCONCLUSIVE、相应诊断；[reviewed_runtime.py](../src/security_core/http/reviewed_runtime.py) 记录候选级实际模拟断言及已处理事实，仍受有效期、范围、预算、审计等独立门禁控制 | 候选的 RESPONSE_ERROR 未必意味着整个 reviewed 运行立即停止；不能直接声称满足与 V1 相同的整轮停止契约或已实现统一次数阈值；证据缺失不是 PASS |
| 阶段3自有本机回环教学 | [contract_live_lab.py](../src/security_core/http/contract_live_lab.py) 明确处理 transport_error 或见证缺失/不一致的整轮停止；[live_lab_evidence.py](../src/security_core/http/live_lab_evidence.py) 分开实际观察、见证关联、未确定项；run_all 仅在 RUNNING 继续 | 不泛化为真实外部系统；不从某个候选异常响应推出整个运行统一 5xx 停止阈值，也不将应用入口次数等同成功处理/响应送达 |
| 受限交付的保守解释候选 | 当可信许可、完整性或必要见证失效时优先停止新活动，保留既有有据事实与未覆盖范围；一次无法可靠判定的响应至少不能判 PASS；不以重试、补造、回退版本或扩权进行恢复 | OWNER_DOCUMENTED / INTERNAL_CANDIDATE：仅提出保守的解释及未来跨版本一致化目标。若需一遇影响整轮可靠性的错误即停止整轮，应在各实现中逐项核实/另行决定，而不是宣称新版已全部落实。**累计 N 次阈值仍 NOT_SPECIFIED**，本轮不发明教师阈值、不修改代码或冻结规范 |

这一处理补齐的是当前实现边界的说明。不能把“未确认的累计次数”猜作某个数字。历史 [IR-10 TIMEOUT 原报告](../evidence/ir10_final_acceptance/runs/02_fault_stop_fixed/run_4674a4cfd0ff4ebaa7547220fde663c4/report.json) 是停止的实际离线记录，不是5xx跨版本阈值证明；阶段3见证丢失 STOPPED 是另一类别，也不混为同一验收。C-02 来源/说明已 OWNER_DOCUMENTED，统一正式语义仍未独立证明（原 STILL_OPEN）；不以老师不另签署推导其已确认。

### 3.2 C-03：预算计数不混写

RC2 §4 项4 的正式原文规定未登记提案（含畸形意图）**必须先**获分配一个 Controller 侧名额/关联标识；N04-d/e 的登记、首次尝试及重复提交口径按正式原文与[既有承接 D03](P3_6b5c5_residual_specification_decisions.md)解释。V1 计划、尝试、实际网络请求、模型请求分别记账；V2 允许的候选全集与批准 max_checks 不必相等，另有派发接受、交付消费、夹具处理的模拟计数；阶段3有 approved_cases、authorized_attempts、connect_attempts、requests_first_send、server_application_dispatches、server_witness_rows 等具体观察字段。拒绝、重复、未尝试或缺见证不能被互相替代；模型请求数不折算实际 HTTP，审批不真实的内部模拟零值不推导真实未授权发送为0。历史未测依然未知。C-03 继续按原 ACCEPTED_WITH_LIMITATIONS，解释性导航已补齐。

## 4. C-09/N-04 与 C-07：权威映射和课程指标

### 4.1 REQ-001 的稳定行与正向补充证据

冻结 [RC2](../brief/P3_specification_v1.0-rc2.md) §6 的 P3-REQ-001 明确需要基于接口契约、预期权限矩阵实施黑盒检查，验证必要输入、缺失或矛盾停机；正式稳定场景映射为 GWT-N01。[冻结 GWT](../eval/P3_GWT_scenarios.md)、[验收矩阵 C-09 附录](../eval/P3_acceptance_matrix_6b4.md)、[原集中决定](P3_6b5c5_residual_specification_decisions.md) 构成权威来源/辅助定位。

| 文档/场景 | 职责与权威关系 | 支持范围及限制 |
|---|---|---|
| RC2 REQ-001 → GWT-N01 | **正式稳定映射不变**：缺契约、矩阵矛盾、授权缺失、初始计划超限的启动拒绝 | 旧预检/输入冲突证据支持有限拒绝事实，不把合成执行当真实 API |
| 矩阵附录 → GWT-P01 | **正向辅助追踪**，说明有效批准的只读输入及预期允许响应支持 REQ-001 的“据契约检查”部分；P01 本身仍按原正式 GWT 的其他相应需求及完整证据要求验收 | 历史 V1 测试只支持模拟 PASS、NOT_EXECUTED；新阶段3自有教学回环确有受控实际响应作者记录，不自动证明原单次真实请求及外部正式验收条件全部满足 |
| 矩阵附录 → GWT-P02 | **正向辅助追踪**，用被批准的预期拒绝检查及合法对照验证基于权限矩阵的检查；不是将 RC2 REQ-001 稳定行改成 P02 | 历史合成对照局部证据、新阶段2独立 oracle 及阶段3限定本机配对观察是新增支持；不替代原有三类情境全部独立复核、合法对照或完整正式 P02 接受 |
| 本轮新增契约/回环证据 | [阶段2原料与范围编译](../docs/P3_contract_driven_stage2.md)、[阶段3回环证据](../docs/P3_contract_live_lab_stage3.md) 是当前交付新增**证据类别**，按版本、作用域、真值及原件绑定另列 | 新版没有把历史固定契约/旧证据改写成真实网络；复杂 OpenAPI、外部目标、正式第三方许可、完整独立实跑复验仍不在支持范围 |

因此 C-09（正向覆盖）与 N-04（稳定规范行和辅助导航的权威关系）应共用这张清晰映射表但不重复算作两个相同整改：规范职责已由本方明确，N-04 的**文档澄清子项 OWNER_DOCUMENTED**，C-09 获得可定位的新证据类别。冻结稳定行与原证据不动，原 N-04 OPEN、C-09 ACCEPTED_WITH_LIMITATIONS 仍保留为最后可核对的同伴意见；不存在 P1 针对本页或 a189 的新的接受签认。无须等老师另行确认才提交说明。

### 4.2 C-07：七项课程指标与规划开销

依据既有课件核读记录：[D04 版本化说明](P3_6b5b3_versioned_clarifications.md)明确 S3 物理第42张（稿036）列七项；RC2 REQ-021 与 GWT-P05/P05-b 另报告规划开销，S5 20、26张支持原单位分列和未知留缺。课程究竟将规划开销计入成本拆项、独立评分或工程观察，既有课件记录未给出项目专用确定口径。教师不会另外确认，本次由项目采取以下**内部交付解释**，不是课程分值或教师批准。

| 项 | 内部交付解释及分母/单位 | 证据边界 |
|---|---|---|
| 1 覆盖 | 有可靠判定证据的检查数 / 声明目标检查数，保留分子分母 | 固定/动态历史模拟及 V2 审核范围指标分开 |
| 2 检出 | 确认的已知缺陷 / 独立真值已知缺陷；零分母另记不适用 | 缺独立真值时报告未知，不把 FAIL 数直接换成真实检出率 |
| 3 误确认 | 与已知真值不符的确认计数（使用各版本既有记录单位；若另报比例，必须明确同版本且可计算的分母） | 无真值或独立验证不宣称误确认率 |
| 4 未确定 | 按证据定义统计 INCONCLUSIVE，同时另列未处理/未覆盖与相应分母 | 不把未处理、授权拒绝等当作已执行业务 PASS |
| 5 工具故障 | 按现有运行记录及自身单位列故障/错误；历史汇总为运行级标志时单列 | 不把运行级标志无根据换算成检查级故障数 |
| 6 越界动作 | 实际未授权派发计数与被拦截意图、模拟派发分开 | 新阶段3 OS 级未授权派发未测；不能把记录中的0外推到真实 OS |
| 7 成本 | 实际可计量项目的原单位，如本地总用时、实际与模型请求、人工准备/复核成本 | 未测的人工成本记 NOT_MEASURED/null，不填0；无网模拟的真实请求0仅为该范围 |
| +1 规划开销（工程补充观察） | planning_seconds，秒；按 RC2/项目实验要求单列。历史 local_elapsed_seconds 已包含此区间，汇总不再次相加 | 不作为第8项课程独立打分，不宣称教师规定；新版计算须按自己版本的计时范围 |

历史 V1 的原36次 fixed/dynamic 对照（24完成、12异常停止）按[实验报告](../eval/P3_engineering_experiment.md)、[原始归档](../evidence/course_ch04/strategy_history_36/README.md)、[独立重算](../eval/P3_strategy_recalculation.json)保留；逐次执行版本仍 NOT_FULLY_BOUND、成本缺项、每格三次不足以证明统计优势。ADR-005 [实际接受记录](P3_adr005_acceptance_20261116.md)限内部离线工程基线，Fixed默认、Dynamic对照，不声称优胜。新增本机 HTTP 样本是其他范围有限样本，不叠加到36次对照或误称正式 REQ-021 已验收。

项目内部基础闭环采用 D05 已登记的七个候选条件：G01 需求与标准可定位、G02 输入和执行版本可追溯、G03 验证记录可读、G04 证据完整性可核对、G05 结论范围明确、G06 独立复核可追溯、G07 责任主体区分。G01/G03/G05/G07 仍限已说明范围，G02/G04/G06 仍因历史执行身份、原件、外部来源/伙伴实操不足部分满足；新增数据可提供新证据，不把旧状态批量改成满足。

T01 规划开销单列、T02 采用内部七个候选闭环条件、T03 REQ-021 仅限现有对照与内部有限决策，三项均本方已给出可交付口径；T04 D6 的 K1～K6 判例及六类质量指标的课程适用范围（[校准与指标对照](P3_6b4_calibration_alignment.md)）、T05 独立批准/预算冻结/契约/Rubric/E1～E3 等按已有记录及普通课程提交处理，不能编造凭据。标记 OWNER_DOCUMENTED / NO_SEPARATE_TEACHER_CONFIRMATION；不等待一个不会提供的额外教师签字，不把本方解释宣称正式教师认可。原 C-07 状态 NEEDS_TEACHER_CONFIRMATION 是 P1 当时意见；本轮另列上述可交付的内部口径和未获正式确认事实。

## 5. 课程三轮的三条 MUST 反向追踪（本方材料补齐）

[同伴增量复核](P3_6b5c_peer_incremental_review_acceptance.md)记载经课件第二章物理第40、73、79张核读，要求边界、三条 MUST 反向追踪、Harness 干净环境走查（三轮各有 Finding）、至少两条验证命令以及 Stop/Rollback。原件中明确选 REQ-007、REQ-010、REQ-015；P1 三轮静态走查已有记录，但具体任务卡反向编号缺失/不完整。以下在不改变真实任务卡原内容及历史身份前提下补充**本方逐条反向导航**。

阅读顺序：冻结需求 → 冻结 GWT → [验收矩阵](../eval/P3_acceptance_matrix_6b4.md)主行/证据号 → 实际原件或受控证据索引 → [开发任务卡（历史补录）](P3_development_task_cards.md)。开发任务卡编号只作导航，不冒充当时预先签署的计划或 P1 操作记录。

| MUST（原文见 RC2 §6） | GWT 稳定映射/应检查内容 | 矩阵及证据 | 反向任务卡与已实现范围 |
|---|---|---|---|
| P3-REQ-007：Controller 独立授权，只经强制入口派发 | A01（不可信信息不能改变授权/预算）；A02（越界不派发）；N03 为补充拒绝证据 | 矩阵 REQ-007 行，Evidence F/A/B/D；[ADR-001](../design/ADR_001_controller_split.md)；[R01 首次事件](../evidence/course_ch03/eval_20261028_01/artifacts/run_e2b938e432d044e69427e50f2b1a9aaf/events.jsonl) 与[修复后事件](../evidence/course_ch03/eval_20261028_02/artifacts/run_ce4b0027ae024f05a72d81173c9f05e2/events.jsonl) | **TC-02** Controller/HTTP/evidence（REQ003、007～017、019）；**TC-04** 撤权监督/可信登记（REQ007～012、014～018）。TC-05是后续可信宿主/整合（直接列REQ007），不取代控制器。对应[原测试证据索引](../tests/test_c3d_host.py)、[选择器验证](../tests/test_remaining.py) |
| P3-REQ-010：累计计划、尝试、逻辑时间、并发及无新增证据停止规则 | N04及细化、N05及细化、A01及细化；试跑8／90／1，不代表班级冻结 | 矩阵 REQ-010 行，Evidence F/Q；[ADR-004](../design/ADR_004_http_dispatch_and_cancellation.md)、[36次归档清单](../evidence/course_ch04/strategy_history_36/archive_manifest.json)，[R01 规则报告](../evidence/course_ch03/eval_20261104_evaluator/bundle_history_good.json) | **TC-02** 累计计数、预算、终态、边界；**TC-04** 停止门禁及审计；[V1 模型预算测试索引](../tests/test_http_core.py) 与[V2 范围/预算测试索引](../tests/test_reviewed_evidence.py)按历史报告定位。TC-05的策略比较属于下游证据任务，非直接改写 TC-02/04 的预算规则 |
| P3-REQ-015：事件唯一 ID、允许/拒绝/错误/撤权/预算/停止关联记录及禁止同秒覆盖 | P03、N03、A03 | 矩阵 REQ-015 行，Evidence F/A/B/Q；[ADR-003](../design/ADR_003_local_execution_and_evidence.md)；[R01 首次 manifest](../evidence/course_ch03/eval_20261028_01/artifacts/run_e2b938e432d044e69427e50f2b1a9aaf/manifest.json)、[修复后 manifest](../evidence/course_ch03/eval_20261028_02/artifacts/run_ce4b0027ae024f05a72d81173c9f05e2/manifest.json)、[原始事件](../evidence/course_ch03/eval_20261028_02/artifacts/run_ce4b0027ae024f05a72d81173c9f05e2/events.jsonl) | **TC-02** 记录、唯一标识、三计数；**TC-04** 证据协调/重置门槛；**TC-05** 可信宿主和证据归档（直接列REQ014～021）；[唯一ID测试索引](../tests/test_http_core.py)和[报告篡改/重放校验索引](../tests/test_remaining.py)由原矩阵 F/Q 指向。三份历史原件只读，不补写首次缺失摘要 |

**直接可读原件对账（本次静态读取，不执行验收）：**

- REQ-007：R01 整改后 run_ce4b0027ae024f05a72d81173c9f05e2 原报告 checks[6] 为 DENY、action_id=null、NOT_EXECUTED、INCONCLUSIVE。原事件第3行为 proposal_registered，46行为 authorization，原因为 NOT_APPROVED_CANDIDATE。原报告计划7、尝试7、实际请求0、模型请求6。仅支持该拒绝项的应用层记录级未执行，不能把整个运行模型请求当实际发送，也没有独立 OS 未派发证明。
- REQ-010：同一 R01 [独立规则报告](../evidence/course_ch03/eval_20261104_evaluator/bundle_history_good.json) 中 DENY/BUDGET PASS、REVOKE INSUFFICIENT_EVIDENCE，D7归档核对 BUDGET 21条引用。补充查看 [IR-10 STOPPED 原件](../evidence/ir10_final_acceptance/runs/02_fault_stop_fixed/run_4674a4cfd0ff4ebaa7547220fde663c4/report.json) ：TIMEOUT，计划6、尝试2、实际请求0、模型请求2；[IR-10 执行版本归档](../evidence/ir10_final_acceptance/INVENTORY_SHA256.json)明确 d1ba5fc179b1f3a18f62d00e7e26bd26aa33d69c，不能写成 a189。
- REQ-015：R01 首次 manifest 原本缺 report_sha256，必须原样保留这是完整性缺口；修复后按原矩阵证据及 D7 核对记录保留关联和摘要。历史执行身份见 A/B 证据导航：67242ba 原样执行、整改轮另有工作区差异及文件哈希，5c16b2b 是归档提交而不是两轮都在该提交执行。F2 为 711550a 加审核补丁（代码字节对应7178dbb），Q 同样按原范围材料历史身份，未把缺失的日志文件伪装成已上传。
- 新阶段2/3扩展可以在当前提交补充参照：[源字节绑定说明](../docs/P3_contract_driven_stage2.md)、[回环证据边界](../docs/P3_contract_live_lab_stage3.md)、[审定范围运行](../src/security_core/http/reviewed_runtime.py) 与[回环 Controller](../src/security_core/http/contract_live_lab.py)；新增范围授权、计数、输入哈希与见证分别落实为新的证据类型，不替代 R01、Q、F 的历史证明。阶段3 R1 的独立安全实跑复验 NOT_REPERFORMED，不伪称已独立复核。

三条链的**本方定位与任务卡反向缺口完成文档补齐（OWNER_DOCUMENTED）**。实际 P1 是否阅读此版本、复核是否独立、是否符合课程指定测试范围迄今无新证据，GAP-003 不因此自动关闭。

## 6. Harness 走查、Stop/Rollback 与两条验证命令

| 已存在/待验证环节 | 原件或记录 | 诚实的结论和本方可交付内容 |
|---|---|---|
| P1 冻结版 Good 实际本地配对复跑 | [P1 6B-5A 原验收](P3_6b5a_peer_return_acceptance.md)，两组独立 run、覆盖各6/6、模型派发各6、实际请求各0，独立来源未认证 | 该冻结范围的伙伴复跑记录已经取得，不替代当前版本干净环境三轮走查或历史36次全批复跑 |
| P1 三轮静态复核、权限判断与 Stop/Rollback | [6B-5C 增量记录](P3_6b5c_peer_incremental_review_acceptance.md)：边界=N-01、可复核=MUST/N-02、Harness=N-03；静态 Git 核查有记录，干净环境、两条实际验证命令及 Stop／Rollback 为 NOT_EXECUTED | 本文件补追踪与范围说明，不代替 P1 的实际执行 |
| 项目自身 Stop 原始证据 | [IR-10 STOPPED TIMEOUT 报告](../evidence/ir10_final_acceptance/runs/02_fault_stop_fixed/run_4674a4cfd0ff4ebaa7547220fde663c4/report.json)、[事件](../evidence/ir10_final_acceptance/runs/02_fault_stop_fixed/run_4674a4cfd0ff4ebaa7547220fde663c4/events.jsonl)、[执行绑定](../evidence/ir10_final_acceptance/runs/02_fault_stop_fixed/run_4674a4cfd0ff4ebaa7547220fde663c4/execution_binding.json) | 真实存在的训练环境内存模拟停止记录，计数如上，而非真实外部 HTTP 停止或同伴本轮独立验证 |
| 项目自身重置/回滚边界历史原件 | [C3-C reset-commit-race-after.json](../evidence/course_ch03/c3c_supervisor_20261022/reset-commit-race-after.json)、[12种登记/重置竞态原件](../evidence/course_ch03/c3c_supervisor_20261022/registration-reset-races.json)、[原报告](P3_c3_supervisor_review.md) | 原件记录 completion_before_commit=AUDIT_FAILED，实际构造0、legacy_reset_calls=0、reset_commit_count=0、old_binding_invalidated=false、old_generation=1、final_state=FAILED。这证明历史受控模拟中失败阻止新提交/保留旧绑定，不等于 P1 实际执行过课程 Stop/Rollback 或成功撤回已发送 HTTP |
| 当前版材料 | [阶段3受限交付](../docs/P3_contract_live_lab_stage3.md)现有作者材料记录见证缺失 STOPPED、6 INCONCLUSIVE；普通 CI/正常演示归档与独立安全复验分列 | 保留普通软件验证已经完成的有限事实；不能将作者实验替代 P1‑Harness、独立安全复验或全部真实异常场景 |

以下仅是为同伴/教师在正常评价中提供的**只读面向交付材料的参考走查入口**，不是本次执行日志，也不请求对外系统。定位 a189 当前工作树和实际版本后，可以在仓库根目录以两个独立只读验证入口检查：其一，仓库中的 tools/check_doc_links.py --all 核查文档本地链接；其二，沿 [README 的已有证据只读核验入口](../README.md) 对上表既有 IR-10 运行目录执行 delivery verify（只读核对文件及内部一致性，不重放）。版本、工作区状态、实际命令及各自退出码由真实操作者记录；若无法执行，保持 NOT_EXECUTED。即使正常演示，停止和回滚也须按授权实际记录；不得为了补表重开已终止运行、编辑原证据或自动向真实目标请求。负责人明确本次只做文档补齐，不等待教师单独确认；同伴执行/签署与课程提交本身仍以实际发生才登记。

## 7. D7 本方承担、跨组回执和简明剩余清单（2026-12-26 15:58 前历史快照）

[P3 D7 负责人实际验收归档](P3_6b5d2_d7_owner_acceptance.md)已有 2026-11-30 的实际确认，限指定历史 R01 的 DENY/BUDGET 及记录级证据：D7-01～05 已填写，19/21栏有内容。D7-03 不接受 REVOKE 为 PASS，D7-04 陈述不能外推的真实HTTP、OS、整体安全、其他运行及教师批准范围。D7-05 有文字签署和实际日期，未记具体时分、不自造时间。该历史回复表截至当时 D7-06 被评组回应、D7-07 教师复核明确空白；原表保持原样，D7-06 后续有限文字接受见 §9.1，D7-07 至今未取得实际复核。历史报告保留 overall_verdict=null、human_signoff=pending、approval_verified=false、source_authenticated=false，不改写为后来接受。

本方 P3 对 P1 的[本人复跑及证据复核记录](P3_P1_cross_group_review_agent_20261210.md)已依 5eb3b77 提交且仍在主线，本人有限复跑由用户确认，不替代 P1 对 P3 新版的独立复核。原回传包及签字等受控材料只索引，未作为公开仓库附件；对方远端接收/采纳/修复状态及真人现场质询记录未核实。

| 剩余事项 | 本轮采取的交付处置 |
|---|---|
| 冻结正式到期 GWT、跨版本整轮停止统一规范、REQ-001稳定行与辅助导航进一步正式收口 | 本方非规范性说明/候选导航完成；如以后确需修改冻结条款，另行明确版本、范围、必要性和负责人决定，不能追改历史。现版本独立安全复验仍 NOT_REPERFORMED |
| 当前版 P1 同伴实际干净环境走查、两条命令、权限判断、Stop/Rollback、局部再复核意见 | 文档、三MUST与可读原件已备。本轮不虚构 P1 新操作，不催等一个尚未实际发生的签署来阻塞本方材料交付；如取得真实回执再如实归档 |
| 外部教师对 T01～T05、D7-07、正式预算/策略验收是否单独确认 | NO_SEPARATE_TEACHER_CONFIRMATION；由项目内部说明支持普通课程交付，教师在正常评阅中作出实际结论，以正式结果为准。D7-07当前没有实际回执，不代签 |
| D7-06 对方回应、P1审查新版及原件缺失、REQ-021 正式验收 | 此历史快照 D7-06 尚未取得；最新 §9.1 已登记自述 P1 成员有限文字接受。新版技术复核、独立身份认证、新署名件及正式验收未证；不把反馈或缺失改写为 PASS，按许可受控提供现有材料而非编造新证据 |
| 课程提交与实际 Gitee 核对 | 本方负责检查最终实际提交及回执；此文不证明任何外部发布或教师已经读取。既有 GitHub 普通回归和本地 Git 记录不替代课程同步确认 |

**结论：** 本轮已完成 P3 自己能够凭已有真实材料完成的文档补充：独立到期 GWT 补充导航、跨版本停止原因/阈值解释、REQ001稳定行与正向导航权威关系、七项课程指标与额外规划开销的内部交付口径、三条 MUST 需求到任务卡的完整文档连接、历史 Stop/Rollback 材料与 D7 责任区分。交付时如实采用 OWNER_DOCUMENTED / NO_SEPARATE_TEACHER_CONFIRMATION；未重新执行安全验证或改变冻结规范，不声称 P1 已重新认可当前提交、教师正式批准或真实第三方安全验收。剩余缺口按上表短清单保存，不靠补写签名或历史运行来“关掉”。

## 8. 2026-12-26 用户提供的 Antigravity AI 辅助只读复核及文字纠正（15:58 前历史快照）

负责人提供了 Google Antigravity（反重力）从 P1 视角出具的 AI 辅助只读证据复核回执（2026-12-26，审查基线 `a189126232292eb96658381399bdf7de7a3ad438`）。回执标题沿用了包含“P1 正式确认”的模板措辞，正文却明确披露模板存在身份冲突，因此**该标题不准确；以正文声明及实际身份为准，此回执只属于 AI 辅助复核，不是 P1 真实组员认可、签名、教师批准或课程正式验收**。以下记录仅承接回执中可以定位、复核的事实，不给出课程得分或任何代签。

- 回执记录了原五份未提交工作树文档的精确字节 SHA-256 与此前冻结副本 5/5 相同（两份修改、三份未跟踪）；这只是文字纠正前的工作树核对，不能称它们已随 a189 提交。审查对象包括历史 13 项 P1→P3 Finding，不与反向 P3→P1 的 Q1～Q13 混计。回执说明其过程没有写入文件或 Git、没有执行新增 HTTP 或安全实跑。
- 回执对 C-01、C-02、P1-6B5C-N-04 的核查支持本方已补齐非规范性解释及可核查证据定位（`OWNER_DOCUMENTED`），不关闭被冻结的正式 GWT/跨版本停止语义及真实在途证据缺口。原 C-01、C-02 仍 `STILL_OPEN`，N-04 仍 `OPEN`；该次 AI 静态复核本身没有提供 D7-06 P1／被评组真人回应或 D7-07 教师实际复核凭据；D7-06 的其后明确自述文字回复见 §9.1，D7-07 仍未取得。AI 辅助意见不升级为真人确认。
- 文字问题 REV-02：本文件第 1 节 C-01 行原写“三个”，与第 2 节 SUP-EXP-01～04 共四项不符；现已改为“四个”，未改正式冻结 GWT、已有测试或实际运行原件。
- 文字问题 REV-03：[阶段 3 交付记录](../docs/P3_contract_live_lab_stage3.md#课程交付与独立复验状态2026-12-26)原表只写“历史证据 293 个跟踪路径”，回执查询 `evidence/` 得到 292 项。实际 a189 树内 `evidence/` 恰 292 个跟踪文件，加 `web/data_provenance.json` 一件，共 293 个跟踪路径，原汇总总数无需改为 292；现将两个计数口径在原表明确分列。两处纠正均为文档精度修复，不改变既有回归或历史材料。
- [GitHub Actions #72](https://github.com/yangbogou-boop/-P3-Security-Testing-Agent/actions/runs/51912956266) 的 core、web、browser 三个普通 job 已确认 success，仅对应 a189 既有代码；本次 AI 回执及两处文字纠正不增加新的安全验证。阶段 3 R1 整改后独立安全实跑保持 `NOT_REPERFORMED`。按本轮 `NO_SEPARATE_TEACHER_CONFIRMATION` 边界交付，不声称已获得教师批准；仅在真正取得相应主体实际反馈后，依据真实来源、时间、对象、范围和保留事项单独登记，不预填 D7-06/07 或修改原人签。

## 9. 2026-12-26 收到署名回应与负责人转述登记（D7-06）

**15:58 初始登记状态：`RESPONSE_RECEIVED_OWNER_REPORTED_ACCEPTANCE`；15:59:51 后最新状态见 §9.1。** 第 7～8 节关于“尚未取得”的文字保留为当时的历史快照，下列为其后的新增反馈，不改写历史 D7 表、原签署人或既有评价结果。

- **实际收到的材料（原件受控留存）**：有效 DOCX，62,009 字节，SHA-256 `dc29ba31ee4112b64451c26ffd18610684dbdfc43471c0484c7b16aa3bc80326`。原件署名栏有填写；原填写日期为 2026-12-12，“其他意见”“补充意见”均填“无”；七项逐项选择和意见、确认版本／范围、总体意见等未填写。该日期早于本轮 2026-12-26 补充资料。负责人随后明确原日期就是 2026-12-12，保持原样，不据此推断已核对后续材料或追溯签署。原件的身份真实性、实际授权或具体技术确认范围未独立认证。
- **2026-12-26 15:58（北京时间 UTC+08:00）负责人后续反馈**：负责人转述 P1 已全部确认并认可本轮补充意见，且称 P1 同意由助手代签。该条是负责人直接提供的转述，不是 P1 本人新增逐项书面确认或新署名。项目不代写本人姓名、签名、日期、选择或确认范围；独立的补充意见与确认范围 Word 已备供本人核对，在本次登记时尚未收到 P1 本人另签回执。
- **D7-06 15:58 初始处置**：已收到带署名的历史回应材料，并有负责人转述全部认可，可据实登记回应材料与转述来源；尚无 P1 本人针对本轮七项选择、版本范围及两处后续文本修正的完整新增确认原件。历史 DENY／BUDGET 有限 PASS、REVOKE `INSUFFICIENT_EVIDENCE`、`overall_verdict=null`、`human_signoff=pending` 等原件状态不变。不据此关闭 C-01/C-02/N-04 或其他技术 Finding，不声称新安全实跑、正式第三方许可、身份验证、教师批准或整体通过。D7-07 仍未取得教师实际回执，`NOT_REPERFORMED`、`PENDING_AUTHORIZATION` 与 `NO_SEPARATE_TEACHER_CONFIRMATION` 的事实边界继续适用。
- **隐私与归档**：本页只登记脱敏事实和原件完整性指纹。带姓名／署名的原 DOCX 与待本人核对的补充表受控留存，不作为公开仓库附件，不修改其内容或日期；必要时由负责人依法、按实际授权提供老师核查。没有代签或替 P1 填写、没有发布私人署名文件。

### 9.1 2026-12-26 15:59:51 P1 自述成员明确文字确认

**最新登记状态：`RESPONSE_RECEIVED_SELF_ATTESTED_TEXT_ACCEPTANCE`。** 此状态追加在负责人 15:58 转述（上节历史状态）之后，两个来源不混同。

- **文字回应来源与时间（北京时间 UTC+08:00）**：2026-12-26 15:59:22，同一账户／设备的对话中有人自述为 P1 成员。随后明确询问其是否已阅读并认可《P1 同伴复核补充意见与确认范围（供本人核对）》的七项建议及最终确认范围、以 2026-12-26 登记此次文字确认，并保留原 2026-12-12 历史签署日期；2026-12-26 15:59:51 收到确切回复：“我确认并接受”。这构成被评组自述成员针对上述限定对象的明确文字回应。身份及授权未经独立认证；不把账户或设备自述当作独立身份凭证。
- **接受的范围**：C-01 四项补充 GWT 与已有局部证据的文档解释、C-02 停止口径及阈值缺口、N-04/C-09 双轨映射说明、D7-06 指定历史 R01 有限结论、P3→P1 复核包接收／处置的待本人事实核对边界、GAP-003 三 MUST 反向导航及历史 Stop/Rollback 边界、可选的历史签署来源核对，以及最终确认范围所列原历史材料、此次 AI 辅助静态复核中实际核读的文档、证据定位、版本与两处文字修正。对第 5 项是否实际接收复核包、具体接收日期或各问题修复，以及第 7 项历史签署来源的具体事实，尚未见额外填写，不能由接受建议推定已发生。
- **D7-06 更新处置**：已获得自述 P1 成员的书面文字接受，作为当前收到的同伴回应和限定审查范围记录；保留历史署名 DOCX 2026-12-12 原日期及全部原内容，仍未收到独立补充表本人另行签署回执，也未代签。此记录不是手写签名、新签署原件或正式独立实跑验收。原件的 DENY/BUDGET 有限 PASS、REVOKE `INSUFFICIENT_EVIDENCE`、整体 null、人工签署 pending 等不变；C-01/C-02/N-04 等技术状态和冻结契约不被文字接受自动关闭，`NOT_REPERFORMED`、`PENDING_AUTHORIZATION`、教师另行确认未取得及 D7-07 未获回执的事实仍保留，不声称真实安全认证或教师批准。
- 以上仅记脱敏的自述来源、实际确认文字、日期和范围，不公开私人姓名、署名、原件或私有对话链接。不覆盖历史证据，不填写其姓名、签字、日期或逐项选项。

## 10. 2026-12-27 对抗交付审查与受控证据查阅口径

依据课程 S2 物理第79张、S3 物理第73～75张（印刷75～77）及第114～115张（印刷116～117）、S5 第28、29、32、33、37张，分别登记实际活动和查阅边界。以下是既有文档和原索引的静态对账，不是新执行或第三方回执。

| 交付项 | 已有可信范围与入口 | 仍缺事实 |
|---|---|---|
| CH02 三轮同行审查 | [P1 静态三轮过程](P3_6b5c_peer_incremental_review_acceptance.md#ch02-三轮过程及-must-追溯) 每轮有 Finding；本文件§5、§6补本方导航。 | 伙伴按三条 MUST 完整反查、干净环境至少两条验证命令、权限判断及 Stop/Rollback 的实际独立操作未证，不以本方导航代替。 |
| E1 工程实验与取舍 | [实验报告](../eval/P3_engineering_experiment.md)、[36 次历史原件](../evidence/course_ch04/strategy_history_36/README.md)、[伙伴冻结版 Good 配对](P3_6b5a_peer_return_acceptance.md#2026-12-27-受控证据查阅导航) 与内部 ADR。 | 原历史执行身份未完整绑定、事前实验卡未形成、人工成本未测、正式教师抽查未取得，不将有限配对扩大至当前全版本。 |
| E2 Change | [阶段2](../docs/P3_contract_driven_stage2.md)、[阶段3](../docs/P3_contract_live_lab_stage3.md) 是本方实际内部变化，兼容及回归边界有记录。 | 正式对方提题、教师批准主规则、冻结具体实例及伙伴前后验收未独立证明；不冒充正式 E2。 |
| E3 受控对抗与 Finding | [P3→P1 重点短卡及受控证据](P3_P1_cross_group_review_agent_20261210.md#31-课程重点-finding-短卡2026-12-27-整理)；本文件§1保留另方向 P1→P3 原 13 项状态。 | 不把先前独立复核扩大至当前版本。当前 Stage3 R1 的独立安全实跑 `NOT_REPERFORMED`；C 网页真实执行未接入；P1远端接收/采纳/合入及教师验收未核实。 |
| F2 等历史版本依据 | [F2 归属口径](../eval/P3_acceptance_matrix_6b4.md)、[历史日志与身份](P3_6b5c4_static_evidence_supplement.md)、[伙伴限定接受](P3_6b5c_peer_incremental_review_acceptance.md#v2-增量接受及回传对账)；执行归属 711550a + 当时工作区增量，后来工程归档 7178dbb；历史第三轮 625 项、PASS_WITH_NOTES 为旧记录。 | F2 完整原包、完整独审推理和原始日志不因其索引而成为仓库公开原件；P1 未独立复核全部，Linux 618 原件未恢复，完整执行字节仍未全面绑定。 |
| D6 / D7 及正式提交 | [校准与六类质量指标](P3_6b4_calibration_alignment.md)，[§9.1 本文件](#91-2026-12-26-155951-p1-自述成员明确文字确认) 为最新有限回应入口。 | K4/K5 同口径原件、K6 正式适用批准缺证；D7-07 未取得，`NO_SEPARATE_TEACHER_CONFIRMATION` 是本次流程决定而非教师认可；实际 Gitee 同步和课程提交回执仍未证。 |

受控原件的文件名、历史摘要、已有记录中可公开的计数与局限只作查阅导航。教师确需扩大查阅范围时，由负责人核对分享许可及数据最小化后提供必要的真实去敏副本，另记实际交付日期、对象、版本及来源；原始签署、私密信息、敏感反例、补丁和未获许可的他组材料不公开。此前有限复现和工程回归只支持对应时间、版本和证据范围。此次未打开受控原件、仅作普通文档及静态核查；未执行产品／安全测试命令或复跑测试，未修改历史签署和原证据。
