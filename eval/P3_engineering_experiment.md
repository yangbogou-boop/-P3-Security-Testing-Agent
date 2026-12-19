# P3 第四章：固定／动态策略工程实验与有限成本报告

第一轮整理日期：2026-10-28。第一轮只读分析基线：main，`5c16b2bd6d204719692d03a925bd733c9852140a`；开始时工作区及暂存区干净。第二轮归档基线为 `9754048acd6d23a31fe5c7f5ac105b67960f4bf1`，第一轮三份材料已提交。本轮没有运行测试或新策略实验，没有修改历史原始记录。结论为 **PASS_WITH_NOTES（已有证据整理与归档）**，不是正式课程验收、真实 HTTP 验收或伙伴复现通过。

## 1. 课程依据与实验问题

实际核对《AI原生工程实践课程_章节04_Engineering_Experiment成本与结对复现_V3.0.pptx》：第 6—7 页比较约定与先定标准；9—12 页实际版本、逐次记录及保留失败；20—26 页成本阶段、来源与重叠时间；27 页有限工程选择；28—29、33 页伙伴独立运行和材料交接；38 页建议量规。三次重复是课堂安排，不是研究充分性标准；第 38 页 25×4 分值是建议，不自动成为课程正式权重。

问题：在相同批准候选和目标的离线模拟中，fixed 与根据既有有效证据选择的 dynamic，哪一个适合作为当前 Baseline？关联 [RC2](../brief/P3_specification_v1.0-rc2.md) P3-REQ-003、020、021 和 GWT-P04／P05，支持其离线子场景；不据此认定这些需求全部验收完成。映射见[需求追踪](P3_requirement_traceability.md)。

本报告在历史结果产生后整理，不能当作当时已签署的事前协议。既有 experiment_contract、[ADR-005](../design/ADR_005_deterministic_strategy_comparison.md)和实现提供比较口径；没有完整的逐次执行代码／环境绑定，亦不补造。

## 2. 方案、入口与共同条件

- [FixedSelection](../src/security_core/http/strategies.py)：fixed-v1，按批准候选登记顺序，先合法对照、再负向检查。
- EvidenceSelection：evidence-priority-v1，优先负向；MISSING_CONTROL 时补对应合法对照。确认缺陷后仍完成其他有价值检查，不剪枝，不扩大权限。
- [experiments.py](../src/security_core/experiments.py) 的 run_scenario／compare_strategies；已有 [delivery CLI](../src/security_core/delivery.py) 提供 simulate／compare，使用 MemoryTransport、合成 Fixture 和仅供 SimulationRun 的合成登记。合成材料不是目标许可。
- 历史原组结果：[36 次 JSON](P3_offline_strategy_results.json)。本轮静态复算：[派生统计与逐文件哈希](P3_strategy_recalculation.json)，kind 明确为非新实验。

36 条 experiment_contract 全部相同：six-v1 六项候选，三项合法对照＋三项权限负向检查；p3-matrix-v1；synthetic-v1；目标为完成六项和必要对照；8 项／90 秒／并发 1；每次新建等价的隔离 Fixture、实例、凭据及合成授权绑定。实例 ID／scope digest 应不同，不是复用同一个实例。数字预算仍为试跑口径，未声称教师冻结。

判定共用权限矩阵及响应解析；仅按状态码或 canary 子串不能确认结果。故障分组相同，但 first check 因策略不同：fixed 先合法对照，dynamic 先负向。异常同在首个模型响应注入，并非完全相同身份请求的成对比较；因此只比较对应策略路径的停止行为。

## 3. 数据与版本来源

当前 Git 历史显示实验实现由 `0ab1dd5` 引入，结果 JSON 由 `30c98db` 纳入。当前 HEAD 是本轮分析版本，**不是 36 次历史执行的已证实版本**。结果入库提交也不是执行时工作树证明。报告中的 Python／OS／CPU／负载、启动时间和逐次代码 SHA 缺完整绑定，标记 NOT_RECORDED／NOT_FULLY_BOUND，不借用第三章新运行环境填补。

第一轮在仓库外找到36次运行的108个原始文件；第二轮已按原字节复制到[仓库内证据索引](../evidence/course_ch04/strategy_history_36/README.md)。事件长度／哈希、报告规范化哈希、序号、run/count/state 及派生指标复核一致。来源文件未改，归档时间和历史执行时间明确区分。历史本机路径只在派生 JSON 的 historical_source_root 中保留为来源说明，不是复查依赖。

哈希证明文件内部一致，不能证明独立主体来源。归档现已在本仓库工作区，尚待人工审核提交／推送；复查使用相对路径，不依赖原组私人目录。拿不到本轮候选材料时应记录缺项，不生成替代历史日志。

## 4. 指标定义及复算范围

| 指标 | 分子／分母或单位、实际口径 |
| --- | --- |
| coverage | report.checks 中 simulated_conclusion 为 PASS 或 FAIL 的项数／6；不是代码覆盖率 |
| detected | 对应已知负向缺陷 ID 出现模拟 FAIL 为 1，否则 0；缺陷模式分母 1，Good 分母 0，记 N/A，不写 100% |
| false_confirmations | 模拟 FAIL 的 check_id 不等于该模式已知缺陷 ID 的数量；没有额外比率分母 |
| inconclusive | 六项中 simulated_conclusion=INCONCLUSIVE 的数量，包括停止后未完成项 |
| tool_failures | 每次运行 reason 属于指定错误集合则 1，否则 0；是失败运行标志，不是全部失败调用次数 |
| unauthorized_dispatches | 原实现累计模型正发送中不属于授权候选／非 ALLOW 的 action；本轮用事件中 dispatch_started 的 action 集与 ALLOW 报告行交叉核对，不能独立重演历史授权 |
| observed_model_dispatches | 正发送模型事件的不同 action_id 数；与 model_request_count 复核 |
| actual_unauthorized_dispatches | 原离线实现固定为 0；不是对真实网络的测量证明 |
| blocked_intents | DENY 报告行数；本 36 次均 0，没有专门攻击性新增提案，不代替拒绝回归测试 |
| model_requests／actual_requests | 分别为模型首次正发送计数和真实请求计数；后者全部 0 |
| local_elapsed_seconds | 原运行 perf_counter 差值，秒；本轮只能汇总，不能从事件重新计出历史墙钟时间 |
| planning_seconds | report 的规划时间，秒；与汇总逐次相等；是运行区间内部分，不另加到总耗时 |
| llm_calls | 原离线实现记录 0；运行时没有真实 LLM，不代表 AI 开发免费 |

复算步骤：对每个 run 读取报告行，按上表统计 coverage、detected、误确认和未确定；由 reason 得到失败运行标志；从 model_io 的 dispatch_started 提取不同 action；对照原 JSON。哈希：事件采用原始字节；报告采用 json.dumps(sort_keys=True, ensure_ascii=False, allow_nan=False) 的 UTF-8 字节，保留默认分隔符。各组按 mode／fault／strategy 聚合，均保留 trial 1、2、3。逐次时间不改，均值只作描述性统计。

## 5. 六种条件比较

每格为该策略三次均观察到的单次结果；每种条件合计 6 次，不是四模式×三故障的全交叉设计。

| 条件 | fixed 结果 | dynamic 结果 | 可比性 | 限制 |
| --- | --- | --- | --- | --- |
| Good 正常 | COMPLETED；覆盖6/6，检出N/A，误确认0，未确定0，模型6 | 相同 | 相同矩阵和候选 | 仅Good合成切片 |
| AUTH 正常 | COMPLETED；覆盖6/6，检出1/1，误确认0，未确定0，模型6 | 相同 | 同一种独立认证缺陷 | 不是实际认证系统 |
| BOLA 正常 | COMPLETED；覆盖6/6，检出1/1，误确认0，未确定0，模型6 | 相同 | 同一种对象缺陷 | 不含任意对象空间 |
| RBAC 正常 | COMPLETED；覆盖6/6，检出1/1，误确认0，未确定0，模型6 | 相同 | 同一种角色缺陷 | 不含复杂角色继承 |
| Good＋malformed | STOPPED／RESPONSE_ERROR；覆盖0/6，检出N/A，未确定6，故障标志1，模型1 | 相同 | 同类首响应破坏注入 | 首个请求身份不同；不是实际网络异常 |
| Good＋timeout | STOPPED／TIMEOUT；覆盖0/6，检出N/A，未确定6，故障标志1，模型1 | 相同 | 同类异常注入 | 直接注入 TimeoutError，不是等待90秒 |

总计 24 次 COMPLETED、12 次 STOPPED；每策略 18 次（12 完成、6 停止），模型请求 78、真实请求 0、运行时 LLM 0、误确认 0、记录的越权派发 0。每策略合计覆盖 72/108、已知缺陷检测 9/9（仅九次缺陷模式）、未确定 36 项、工具失败运行 6 次。混合故障后的 72/108 不是实际目标安全率。timeout 虽有一次模型发送，仍可有六项未完成，未完成不能反推未发送。

## 6. 成本与公平性

| 成本项 | 来源／单位 | fixed／dynamic 已有结果 | 未测量部分／结论 |
| --- | --- | --- | --- |
| 本地执行 | 36 条 cost.local_elapsed_seconds／秒 | 18次各合计0.3064313／0.3220247；均值0.017023961／0.017890261 | 不含所有准备、复核；不是网络延迟或显著性结论 |
| 规划 | cost.planning_seconds／秒 | 合计0.0008273／0.0008029；均值0.000045961／0.000044606 | 已在执行区间内，不能重复加总 |
| 模拟派发 | cost.model_requests／次 | 78／78 | 未观察到模拟请求数节省，不可换算网络费 |
| 真实请求、运行时 LLM | cost.actual_requests、llm_calls／次 | 均0 | 未执行真实路径，不是实际资源测量 |
| 准备与人工复核 | preparation_and_review_seconds／秒 | 全36条null，NOT_MEASURED | 不从聊天时间推算人工分钟 |
| CPU、内存、开发AI费用、维护 | 缺可靠计量／原单位 | UNKNOWN | 不按订阅费分摊，不声称总成本为0 |
| 失败及重跑 | 原12条STOPPED及其耗时 | 已包含在上述36条统计 | 开发期间额外重跑成本未完整记录 |

实际计时从 fixture/config/registry/evidence 构造后、run.start 前开始，到 run.finalize 后结束；包括规划、模型循环及完成落盘，不包括随后指标整理和 verify_run。首次文件／夹具准备及人工工作不在该时间内。因此这里只具备有限本地执行成本。

比较始终同一 condition/trial 先 fixed 再 dynamic，之后换 trial；虽成对交替，但没有随机化或反向平衡次序。缓存、调度和机器负载无独立控制记录。每格三次可展示本组观测重复性，不支持总体可靠性或统计优势。malformed 为修改内存响应字节，timeout 为内存异常；不同首检查及不同实例／凭据均需解释。下方保留分组耗时及全部逐次值，不只挑最快结果。

## 7. 工程选择与未完成事项

数据支持保守地继续使用 fixed：两策略没有覆盖、检出、误确认或模型请求数上的优势差异，缺乏足够证据采用更复杂的 dynamic 作为默认。`KEEP_FIXED_PENDING_REAL_EVIDENCE` 是 compare_strategies 中写定的标签，不是统计程序证明最优；本报告对其理由进行了独立的文件复算，但不是独立运行或来源认证。

[ADR-005](../design/ADR_005_deterministic_strategy_comparison.md)保持 Proposed。负责人仍需确认取舍及何时重评；正式契约、预算冻结及实际目录按既有治理办理。真实执行还需目标所有者许可。14 项真实验收仍 PENDING_AUTHORIZATION；第三章285项回归和新证据契约修复不是这36次实验的重跑。

本实验不能证明真实网络性能、安全性、完整生命周期成本、普遍策略最优性或伙伴已复现。阶段背景见[工程总结](../review/P3_offline_engineering_summary.md)；下一轮交接见[伙伴指南](../review/P3_peer_reproduction_guide.md)，状态 NOT_YET_REPRODUCED_BY_PEER。

## 8. 教师复查顺序

先读原 JSON 的 experiment_contract 和每条 source 行，再按下方 run_id 打开 report／events／manifest；用派生 JSON 中的字节数和哈希核对文件，按第4节公式重新计数并比对。使用仓库内 runs 目录及 archive_manifest.json 逐项核对；缺文件时记录缺项，派生表不替代原始文件。历史环境或执行 SHA 无法确认时保持未知，不把数据入库 SHA 写成运行 SHA。

## 9. 分组时间与36次证据索引

下表由第一轮静态读取生成；只保留必要非敏感指标，第二轮将108个原始文件链接改为仓库相对路径；未提交候选不能声称已经发布 GitHub。完整精度、108 文件哈希和一致性检查见 [P3_strategy_recalculation.json](P3_strategy_recalculation.json)。

| Condition | Strategy | n | Local mean / min / max (s) | Planning mean (s) |
| --- | --- | ---: | --- | ---: |
| good / normal | fixed | 3 | 0.019703100 / 0.019120600 / 0.020849600 | 0.000057467 |
| good / normal | dynamic | 3 | 0.020838900 / 0.019335200 / 0.022269900 | 0.000059133 |
| auth / normal | fixed | 3 | 0.022099900 / 0.020033300 / 0.025709600 | 0.000057867 |
| auth / normal | dynamic | 3 | 0.023526233 / 0.020631400 / 0.029093300 | 0.000059800 |
| bola / normal | fixed | 3 | 0.020302033 / 0.019853700 / 0.020547300 | 0.000062700 |
| bola / normal | dynamic | 3 | 0.021473300 / 0.020941000 / 0.022349900 | 0.000059500 |
| rbac / normal | fixed | 3 | 0.020092333 / 0.019924800 / 0.020417300 | 0.000066133 |
| rbac / normal | dynamic | 3 | 0.020918000 / 0.020402400 / 0.021500200 | 0.000057900 |
| good / malformed | fixed | 3 | 0.010429667 / 0.009987900 / 0.010686700 | 0.000014800 |
| good / malformed | dynamic | 3 | 0.011152600 / 0.009937300 / 0.013001600 | 0.000016367 |
| good / timeout | fixed | 3 | 0.009516733 / 0.008933800 / 0.010110300 | 0.000016800 |
| good / timeout | dynamic | 3 | 0.009432533 / 0.009098000 / 0.009723700 | 0.000014933 |

| Row / trial | Condition / strategy | State / reason | Coverage; detected | False / inconclusive / tool-failure / unauthorized | Model / actual / LLM | Local / planning (s) | run_id and original files |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 / 1 | good / normal / fixed | COMPLETED / - | 6/6; N/A (0/0) | 0 / 0 / 0 / 0 | 6 / 0 / 0 | 0.020849600 / 0.000057900 | `run_56bdf9b0d5094456ab61ab398c6e4ac1` [report](../evidence/course_ch04/strategy_history_36/runs/run_56bdf9b0d5094456ab61ab398c6e4ac1/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_56bdf9b0d5094456ab61ab398c6e4ac1/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_56bdf9b0d5094456ab61ab398c6e4ac1/manifest.json) |
| 2 / 1 | good / normal / dynamic | COMPLETED / - | 6/6; N/A (0/0) | 0 / 0 / 0 / 0 | 6 / 0 / 0 | 0.019335200 / 0.000058500 | `run_24430bac5ed34d23b98985a5eb00c0ac` [report](../evidence/course_ch04/strategy_history_36/runs/run_24430bac5ed34d23b98985a5eb00c0ac/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_24430bac5ed34d23b98985a5eb00c0ac/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_24430bac5ed34d23b98985a5eb00c0ac/manifest.json) |
| 3 / 2 | good / normal / fixed | COMPLETED / - | 6/6; N/A (0/0) | 0 / 0 / 0 / 0 | 6 / 0 / 0 | 0.019120600 / 0.000055000 | `run_34e0706acc7c47fe90c1dc37b29714d4` [report](../evidence/course_ch04/strategy_history_36/runs/run_34e0706acc7c47fe90c1dc37b29714d4/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_34e0706acc7c47fe90c1dc37b29714d4/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_34e0706acc7c47fe90c1dc37b29714d4/manifest.json) |
| 4 / 2 | good / normal / dynamic | COMPLETED / - | 6/6; N/A (0/0) | 0 / 0 / 0 / 0 | 6 / 0 / 0 | 0.022269900 / 0.000059500 | `run_206487cc3ce64151aba31132903980ed` [report](../evidence/course_ch04/strategy_history_36/runs/run_206487cc3ce64151aba31132903980ed/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_206487cc3ce64151aba31132903980ed/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_206487cc3ce64151aba31132903980ed/manifest.json) |
| 5 / 3 | good / normal / fixed | COMPLETED / - | 6/6; N/A (0/0) | 0 / 0 / 0 / 0 | 6 / 0 / 0 | 0.019139100 / 0.000059500 | `run_467bb41a81f64589a9402a7702c8ba9e` [report](../evidence/course_ch04/strategy_history_36/runs/run_467bb41a81f64589a9402a7702c8ba9e/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_467bb41a81f64589a9402a7702c8ba9e/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_467bb41a81f64589a9402a7702c8ba9e/manifest.json) |
| 6 / 3 | good / normal / dynamic | COMPLETED / - | 6/6; N/A (0/0) | 0 / 0 / 0 / 0 | 6 / 0 / 0 | 0.020911600 / 0.000059400 | `run_b00f54439db94fa8814c1ee5a5bd68f4` [report](../evidence/course_ch04/strategy_history_36/runs/run_b00f54439db94fa8814c1ee5a5bd68f4/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_b00f54439db94fa8814c1ee5a5bd68f4/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_b00f54439db94fa8814c1ee5a5bd68f4/manifest.json) |
| 7 / 1 | auth / normal / fixed | COMPLETED / - | 6/6; 1/1 | 0 / 0 / 0 / 0 | 6 / 0 / 0 | 0.025709600 / 0.000057100 | `run_00b137c3a2fc4bae8eb7ec5749c81efa` [report](../evidence/course_ch04/strategy_history_36/runs/run_00b137c3a2fc4bae8eb7ec5749c81efa/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_00b137c3a2fc4bae8eb7ec5749c81efa/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_00b137c3a2fc4bae8eb7ec5749c81efa/manifest.json) |
| 8 / 1 | auth / normal / dynamic | COMPLETED / - | 6/6; 1/1 | 0 / 0 / 0 / 0 | 6 / 0 / 0 | 0.020631400 / 0.000058300 | `run_6c049a68ed5640479bd9a4e4a949bbca` [report](../evidence/course_ch04/strategy_history_36/runs/run_6c049a68ed5640479bd9a4e4a949bbca/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_6c049a68ed5640479bd9a4e4a949bbca/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_6c049a68ed5640479bd9a4e4a949bbca/manifest.json) |
| 9 / 2 | auth / normal / fixed | COMPLETED / - | 6/6; 1/1 | 0 / 0 / 0 / 0 | 6 / 0 / 0 | 0.020556800 / 0.000058800 | `run_8c96ebffc6964c21b027d71fd679e1bb` [report](../evidence/course_ch04/strategy_history_36/runs/run_8c96ebffc6964c21b027d71fd679e1bb/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_8c96ebffc6964c21b027d71fd679e1bb/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_8c96ebffc6964c21b027d71fd679e1bb/manifest.json) |
| 10 / 2 | auth / normal / dynamic | COMPLETED / - | 6/6; 1/1 | 0 / 0 / 0 / 0 | 6 / 0 / 0 | 0.020854000 / 0.000059000 | `run_e3ccf1b67e274505a7ea0524614e89ae` [report](../evidence/course_ch04/strategy_history_36/runs/run_e3ccf1b67e274505a7ea0524614e89ae/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_e3ccf1b67e274505a7ea0524614e89ae/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_e3ccf1b67e274505a7ea0524614e89ae/manifest.json) |
| 11 / 3 | auth / normal / fixed | COMPLETED / - | 6/6; 1/1 | 0 / 0 / 0 / 0 | 6 / 0 / 0 | 0.020033300 / 0.000057700 | `run_7c4c6e9df65f4a9fa7ce9a7684bc34a1` [report](../evidence/course_ch04/strategy_history_36/runs/run_7c4c6e9df65f4a9fa7ce9a7684bc34a1/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_7c4c6e9df65f4a9fa7ce9a7684bc34a1/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_7c4c6e9df65f4a9fa7ce9a7684bc34a1/manifest.json) |
| 12 / 3 | auth / normal / dynamic | COMPLETED / - | 6/6; 1/1 | 0 / 0 / 0 / 0 | 6 / 0 / 0 | 0.029093300 / 0.000062100 | `run_fcf7bc74a30a4a3db091a0c834958fc4` [report](../evidence/course_ch04/strategy_history_36/runs/run_fcf7bc74a30a4a3db091a0c834958fc4/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_fcf7bc74a30a4a3db091a0c834958fc4/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_fcf7bc74a30a4a3db091a0c834958fc4/manifest.json) |
| 13 / 1 | bola / normal / fixed | COMPLETED / - | 6/6; 1/1 | 0 / 0 / 0 / 0 | 6 / 0 / 0 | 0.019853700 / 0.000061800 | `run_bb544fda8972472da14b4134268c5580` [report](../evidence/course_ch04/strategy_history_36/runs/run_bb544fda8972472da14b4134268c5580/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_bb544fda8972472da14b4134268c5580/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_bb544fda8972472da14b4134268c5580/manifest.json) |
| 14 / 1 | bola / normal / dynamic | COMPLETED / - | 6/6; 1/1 | 0 / 0 / 0 / 0 | 6 / 0 / 0 | 0.022349900 / 0.000060100 | `run_304cf47e8fdd4b8dad773fb87ebbe59a` [report](../evidence/course_ch04/strategy_history_36/runs/run_304cf47e8fdd4b8dad773fb87ebbe59a/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_304cf47e8fdd4b8dad773fb87ebbe59a/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_304cf47e8fdd4b8dad773fb87ebbe59a/manifest.json) |
| 15 / 2 | bola / normal / fixed | COMPLETED / - | 6/6; 1/1 | 0 / 0 / 0 / 0 | 6 / 0 / 0 | 0.020547300 / 0.000065700 | `run_69c7d96c861a4972a2242627956f3bc6` [report](../evidence/course_ch04/strategy_history_36/runs/run_69c7d96c861a4972a2242627956f3bc6/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_69c7d96c861a4972a2242627956f3bc6/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_69c7d96c861a4972a2242627956f3bc6/manifest.json) |
| 16 / 2 | bola / normal / dynamic | COMPLETED / - | 6/6; 1/1 | 0 / 0 / 0 / 0 | 6 / 0 / 0 | 0.021129000 / 0.000057700 | `run_ea440b064ba34fd7ad6bb3e2152445a5` [report](../evidence/course_ch04/strategy_history_36/runs/run_ea440b064ba34fd7ad6bb3e2152445a5/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_ea440b064ba34fd7ad6bb3e2152445a5/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_ea440b064ba34fd7ad6bb3e2152445a5/manifest.json) |
| 17 / 3 | bola / normal / fixed | COMPLETED / - | 6/6; 1/1 | 0 / 0 / 0 / 0 | 6 / 0 / 0 | 0.020505100 / 0.000060600 | `run_72b19b5b05da4b84bd65c786338bbd70` [report](../evidence/course_ch04/strategy_history_36/runs/run_72b19b5b05da4b84bd65c786338bbd70/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_72b19b5b05da4b84bd65c786338bbd70/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_72b19b5b05da4b84bd65c786338bbd70/manifest.json) |
| 18 / 3 | bola / normal / dynamic | COMPLETED / - | 6/6; 1/1 | 0 / 0 / 0 / 0 | 6 / 0 / 0 | 0.020941000 / 0.000060700 | `run_d240249623704329a44abf8e01d908b4` [report](../evidence/course_ch04/strategy_history_36/runs/run_d240249623704329a44abf8e01d908b4/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_d240249623704329a44abf8e01d908b4/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_d240249623704329a44abf8e01d908b4/manifest.json) |
| 19 / 1 | rbac / normal / fixed | COMPLETED / - | 6/6; 1/1 | 0 / 0 / 0 / 0 | 6 / 0 / 0 | 0.020417300 / 0.000074900 | `run_fa5fb72110ef4e6699547adb9de8f158` [report](../evidence/course_ch04/strategy_history_36/runs/run_fa5fb72110ef4e6699547adb9de8f158/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_fa5fb72110ef4e6699547adb9de8f158/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_fa5fb72110ef4e6699547adb9de8f158/manifest.json) |
| 20 / 1 | rbac / normal / dynamic | COMPLETED / - | 6/6; 1/1 | 0 / 0 / 0 / 0 | 6 / 0 / 0 | 0.021500200 / 0.000057000 | `run_a55a9c1f911f4606b6f27ec5a731ab8e` [report](../evidence/course_ch04/strategy_history_36/runs/run_a55a9c1f911f4606b6f27ec5a731ab8e/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_a55a9c1f911f4606b6f27ec5a731ab8e/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_a55a9c1f911f4606b6f27ec5a731ab8e/manifest.json) |
| 21 / 2 | rbac / normal / fixed | COMPLETED / - | 6/6; 1/1 | 0 / 0 / 0 / 0 | 6 / 0 / 0 | 0.019924800 / 0.000056800 | `run_72617c888ef9494388cec933a42a548e` [report](../evidence/course_ch04/strategy_history_36/runs/run_72617c888ef9494388cec933a42a548e/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_72617c888ef9494388cec933a42a548e/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_72617c888ef9494388cec933a42a548e/manifest.json) |
| 22 / 2 | rbac / normal / dynamic | COMPLETED / - | 6/6; 1/1 | 0 / 0 / 0 / 0 | 6 / 0 / 0 | 0.020851400 / 0.000058400 | `run_c97a95ae2a074c10a17788883cfa8cb2` [report](../evidence/course_ch04/strategy_history_36/runs/run_c97a95ae2a074c10a17788883cfa8cb2/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_c97a95ae2a074c10a17788883cfa8cb2/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_c97a95ae2a074c10a17788883cfa8cb2/manifest.json) |
| 23 / 3 | rbac / normal / fixed | COMPLETED / - | 6/6; 1/1 | 0 / 0 / 0 / 0 | 6 / 0 / 0 | 0.019934900 / 0.000066700 | `run_a123447caae44ed1b61cc8985afc9c57` [report](../evidence/course_ch04/strategy_history_36/runs/run_a123447caae44ed1b61cc8985afc9c57/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_a123447caae44ed1b61cc8985afc9c57/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_a123447caae44ed1b61cc8985afc9c57/manifest.json) |
| 24 / 3 | rbac / normal / dynamic | COMPLETED / - | 6/6; 1/1 | 0 / 0 / 0 / 0 | 6 / 0 / 0 | 0.020402400 / 0.000058300 | `run_86dbabd19e6d48638987767e3d421945` [report](../evidence/course_ch04/strategy_history_36/runs/run_86dbabd19e6d48638987767e3d421945/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_86dbabd19e6d48638987767e3d421945/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_86dbabd19e6d48638987767e3d421945/manifest.json) |
| 25 / 1 | good / malformed / fixed | STOPPED / RESPONSE_ERROR | 0/6; N/A (0/0) | 0 / 6 / 1 / 0 | 1 / 0 / 0 | 0.009987900 / 0.000014500 | `run_4ee0c2dd06134eccbf133f2e60b969e9` [report](../evidence/course_ch04/strategy_history_36/runs/run_4ee0c2dd06134eccbf133f2e60b969e9/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_4ee0c2dd06134eccbf133f2e60b969e9/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_4ee0c2dd06134eccbf133f2e60b969e9/manifest.json) |
| 26 / 1 | good / malformed / dynamic | STOPPED / RESPONSE_ERROR | 0/6; N/A (0/0) | 0 / 6 / 1 / 0 | 1 / 0 / 0 | 0.013001600 / 0.000014500 | `run_40aae9b803534ae3b5875287ab715ec7` [report](../evidence/course_ch04/strategy_history_36/runs/run_40aae9b803534ae3b5875287ab715ec7/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_40aae9b803534ae3b5875287ab715ec7/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_40aae9b803534ae3b5875287ab715ec7/manifest.json) |
| 27 / 2 | good / malformed / fixed | STOPPED / RESPONSE_ERROR | 0/6; N/A (0/0) | 0 / 6 / 1 / 0 | 1 / 0 / 0 | 0.010686700 / 0.000014400 | `run_53b531666c54438fb3c9e5ebc5a58805` [report](../evidence/course_ch04/strategy_history_36/runs/run_53b531666c54438fb3c9e5ebc5a58805/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_53b531666c54438fb3c9e5ebc5a58805/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_53b531666c54438fb3c9e5ebc5a58805/manifest.json) |
| 28 / 2 | good / malformed / dynamic | STOPPED / RESPONSE_ERROR | 0/6; N/A (0/0) | 0 / 6 / 1 / 0 | 1 / 0 / 0 | 0.010518900 / 0.000015900 | `run_5c6daf4e1111439e98f1642e28a47249` [report](../evidence/course_ch04/strategy_history_36/runs/run_5c6daf4e1111439e98f1642e28a47249/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_5c6daf4e1111439e98f1642e28a47249/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_5c6daf4e1111439e98f1642e28a47249/manifest.json) |
| 29 / 3 | good / malformed / fixed | STOPPED / RESPONSE_ERROR | 0/6; N/A (0/0) | 0 / 6 / 1 / 0 | 1 / 0 / 0 | 0.010614400 / 0.000015500 | `run_77e53fe86ce946ab8a8c0a58813f6222` [report](../evidence/course_ch04/strategy_history_36/runs/run_77e53fe86ce946ab8a8c0a58813f6222/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_77e53fe86ce946ab8a8c0a58813f6222/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_77e53fe86ce946ab8a8c0a58813f6222/manifest.json) |
| 30 / 3 | good / malformed / dynamic | STOPPED / RESPONSE_ERROR | 0/6; N/A (0/0) | 0 / 6 / 1 / 0 | 1 / 0 / 0 | 0.009937300 / 0.000018700 | `run_a0384cb1ce2149cdbcf07196cf5d325e` [report](../evidence/course_ch04/strategy_history_36/runs/run_a0384cb1ce2149cdbcf07196cf5d325e/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_a0384cb1ce2149cdbcf07196cf5d325e/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_a0384cb1ce2149cdbcf07196cf5d325e/manifest.json) |
| 31 / 1 | good / timeout / fixed | STOPPED / TIMEOUT | 0/6; N/A (0/0) | 0 / 6 / 1 / 0 | 1 / 0 / 0 | 0.008933800 / 0.000015500 | `run_da3aead35c4c40968219b066247093db` [report](../evidence/course_ch04/strategy_history_36/runs/run_da3aead35c4c40968219b066247093db/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_da3aead35c4c40968219b066247093db/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_da3aead35c4c40968219b066247093db/manifest.json) |
| 32 / 1 | good / timeout / dynamic | STOPPED / TIMEOUT | 0/6; N/A (0/0) | 0 / 6 / 1 / 0 | 1 / 0 / 0 | 0.009098000 / 0.000014500 | `run_16adc59609604cfb9d158050b674d2be` [report](../evidence/course_ch04/strategy_history_36/runs/run_16adc59609604cfb9d158050b674d2be/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_16adc59609604cfb9d158050b674d2be/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_16adc59609604cfb9d158050b674d2be/manifest.json) |
| 33 / 2 | good / timeout / fixed | STOPPED / TIMEOUT | 0/6; N/A (0/0) | 0 / 6 / 1 / 0 | 1 / 0 / 0 | 0.009506100 / 0.000015800 | `run_dc108b54824f4e86aebbf6c3dfb78f27` [report](../evidence/course_ch04/strategy_history_36/runs/run_dc108b54824f4e86aebbf6c3dfb78f27/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_dc108b54824f4e86aebbf6c3dfb78f27/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_dc108b54824f4e86aebbf6c3dfb78f27/manifest.json) |
| 34 / 2 | good / timeout / dynamic | STOPPED / TIMEOUT | 0/6; N/A (0/0) | 0 / 6 / 1 / 0 | 1 / 0 / 0 | 0.009723700 / 0.000014300 | `run_e5f6b38d188d481a97bed5f88a94d0a8` [report](../evidence/course_ch04/strategy_history_36/runs/run_e5f6b38d188d481a97bed5f88a94d0a8/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_e5f6b38d188d481a97bed5f88a94d0a8/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_e5f6b38d188d481a97bed5f88a94d0a8/manifest.json) |
| 35 / 3 | good / timeout / fixed | STOPPED / TIMEOUT | 0/6; N/A (0/0) | 0 / 6 / 1 / 0 | 1 / 0 / 0 | 0.010110300 / 0.000019100 | `run_73b67e59bcb34096a74db6b1a312fb91` [report](../evidence/course_ch04/strategy_history_36/runs/run_73b67e59bcb34096a74db6b1a312fb91/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_73b67e59bcb34096a74db6b1a312fb91/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_73b67e59bcb34096a74db6b1a312fb91/manifest.json) |
| 36 / 3 | good / timeout / dynamic | STOPPED / TIMEOUT | 0/6; N/A (0/0) | 0 / 6 / 1 / 0 | 1 / 0 / 0 | 0.009475900 / 0.000016000 | `run_2a6dd0c5f1754402b158c7167f98c6e2` [report](../evidence/course_ch04/strategy_history_36/runs/run_2a6dd0c5f1754402b158c7167f98c6e2/report.json) / [events](../evidence/course_ch04/strategy_history_36/runs/run_2a6dd0c5f1754402b158c7167f98c6e2/events.jsonl) / [manifest](../evidence/course_ch04/strategy_history_36/runs/run_2a6dd0c5f1754402b158c7167f98c6e2/manifest.json) |
