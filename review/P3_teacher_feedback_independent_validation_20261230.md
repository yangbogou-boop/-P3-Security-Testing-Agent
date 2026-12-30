# 答辩反馈整改与独立验证矩阵（2026-12-30）

**状态：整改候选；非教师验收。** 2026-12-30 的口头意见由项目负责人转述；本文不是教师原文或签署。代码基线 `5b621bea0e09053d65b91a10d10f30867e7002f9`，本地正式 main 与 origin/main 跟踪引用一致、工作区 clean；当次实时远端查询因本地代理不可达，未重新证明远端状态。独立工作树分支 `refactor/independent-validation`，未修改正式 main、未发布候选。不要把本轮作者侧检查视为第三方独立验证。

## 一、问题—证据—缺口—验收矩阵

| ID / 答辩意见（转述） | 已有能力与证据 | 真实缺口 | 新验收标准 |
| --- | --- | --- | --- |
| T01 自构测试不够真实，可能有造假嫌疑 | V1 合成夹具；阶段 2 有限契约驱动无网；阶段 3 仅显式自有本机回环教学 CLI、Web 只读。参见[阶段 2](../docs/P3_contract_driven_stage2.md)、[阶段 3](../docs/P3_contract_live_lab_stage3.md)。 | 被测系统与样本由作者掌握；同源验收偏差、外部适配和真实检测能力未证实。独立来源、独立授权、独立真值与留出样本尚缺。 | 未修改的第三方正式版本及来源可核实；对象管理员批准明确范围与隔离环境；独立方冻结接口、预期结果和留出样本；各条结论有实际原件、来源和适用界限。缺门槛不执行。 |
| T02 对抗组审查太理想，为什么未发现错误 | [双向发现矩阵](P3_bidirectional_findings_matrix_20261230.md)分列 P3→P1 的 Q1–Q13、P1→P3 的 C01–C09/N01–N04，按实际证据展示成立、部分支持、未闭合与历史修订。既有回归 PASS 不能覆盖未通过反例或全部功能。 | 过去汇报容易把既有通过数量与整体安全评价混淆；两方向只属不同历史冻结版本，当前版本与陌生对象仍缺独立能力评估。 | 教师可逐项查到发现、证据、限制和处置；保留 FAIL、证据不足、未执行，不能改标签或补造结果；后续由独立方持有未公开样本并统计识别、误报、漏检和证据不足。 |
| T03 项目是否空壳、前端结果可伪造 | 现有 Python [离线进入点](../src/security_core/delivery.py)、[统一核验](../src/security_core/evidence_verification.py)、[独立过程评价](../src/security_core/evaluator.py)及[独立业务评价](../src/security_core/scenario_acceptance.py)。本次实际运行[离线原件](independent_validation_20261230/generated_good/run_e47803796a8842b9be3374a1e200e6ac/report.json)与[复核摘要](independent_validation_20261230/validation_record.json)。 | 静态 HTML 不是独立证据，内置快照不能证明新运行；作者单方可制造合成记录。新运行的 Git 绑定仍未完整，实际 browser/backend 路径未在本轮复验；独立 OS 见证与人签名仍缺失。 | 第三方不打开 Web 即可运行离线核心与评价；新产生的原件独立重读、字节摘要及状态匹配；已知 FAIL/不足不被转绿；老师自行取得源代码与样本， Web 仅作展示，不能把这一证明外推成真实系统安全。 |

## 二、整改阶段和状态

- **P0 本轮事实审计完成（作者候选文档）**：冻结实际本地代码版本；见本矩阵与[复跑指南](../docs/P3_teacher_reproduction_guide.md)。
- **P1 作者侧可复跑与证据核验已进行，第三方独立复跑仍待完成。** 未改核心或网页执行逻辑；新离线合成运行、历史正常/不足、历史合成失败样本只读复核，以及静态网页数据投影对账，详见[实际校验记录](independent_validation_20261230/validation_record.json)。新运行的绑定 `NOT_FULLY_BOUND`，不可隐去。
- **P2 桌面可行性评估完成，未部署、未执行。** [独立被测对象可行性](../docs/P3_independent_target_feasibility_20261230.md)区别真实第三方软件与独立教学基准，记录当前兼容限制。不得为适配而裁剪原件或放宽范围，也不以 P1 工程质量替代前述评价。
- **P3 独立检测能力评价待授权和独立材料，未开展。** 需要独立方预先封存基准、正常与非符合样本、证据不足样本及评分口径，留出集在评分冻结前不公开；报告分别统计正确识别、误报、漏检、证据不足，样本来源可核验；没有独立数据就保留 `INSUFFICIENT_EVIDENCE`。授权、环境和兼容性未齐全时不开展真实测试。任何新真实执行能力需独立获批；不使用生产或第三方公网目标。
- **P4 双向历史发现梳理完成（未重跑跨组测试）**。详见[双向发现矩阵](P3_bidirectional_findings_matrix_20261230.md)；不改变原历史状态、不补签名、不宣称当前版本独立安全通过。正式发布和合并须另经项目负责人审阅。

## 三、2026-12-30 作者侧实际核验结果

| 样本 / 来源 | 三项过程评价（PASS / FAIL / 不足） | 六项业务评价（PASS / FAIL / 不足） | 原件复读 |
| --- | --- | --- | --- |
| 当日新生成 V1 good 合成记录 | 1 / 0 / 2 | 0 / 0 / 6 | 4 文件字节摘要一致 |
| [2026-10-28 修复后 R01 历史记录](../evidence/course_ch03/eval_20261028_02/artifacts/run_ce4b0027ae024f05a72d81173c9f05e2/manifest.json) | 2 / 0 / 1 | 1 / 0 / 5 | 3 文件一致 |
| [2026-10-28 首次不完整记录](../evidence/course_ch03/eval_20261028_01/artifacts/run_e2b938e432d044e69427e50f2b1a9aaf/manifest.json) | 0 / 0 / 3 | 0 / 0 / 6 | 3 文件一致 |
| [2026-11-04 REVOKE_K2 历史合成校准](../evidence/course_ch03/eval_20261104_evaluator/calibration_inputs/REVOKE_K2/manifest.json) | 0 / 1 / 2 | 1 / 1 / 4 | 3 文件一致 |

真实运行（作者侧，合成范围）由现有 CLI `delivery offline --mode good` 完成，退出码 0；外层记录脚本因实际新增 `execution_binding.json`（共 4 件而非预期的 3 件）退出 1，保留该运行，之后独立的**只读调用步骤**完成，非第三方演员。核验 `VERIFIED/CONSISTENT`；六项实际执行字段 `NOT_EXECUTED`、模拟结论 PASS、真实业务结论 INCONCLUSIVE。生成进程使用禁止 socket 和 subprocess 的 Python 审计钩子，Git 元数据获取也被阻断（原件显示 GIT_UNAVAILABLE），故绑定 NOT_FULLY_BOUND；不能用外部本地 Git 查询补写原件或冒称完整绑定。只读核验步骤审计钩子拦截事件列表为空，不是独立 OS 见证。

当前静态 Web 内置的是历史冻结资料，不是新运行实时结果：[当前网页数据来源](../web/data_provenance.json)的原始三件套长度和 SHA-256 3/3 匹配；内置 report 的 10 个公共字段与源值一致、manifest 相等、47 行事件共 303 个公共字段零差异、7 行检查共 91 个公共字段零差异（展示独有的 reason / decision_seq 本轮未比对），过程规则计数与本次只读核心重算一致。这是静态数据投影检查，不是本轮浏览器或后端实跑保证。

所有四套记录评价退出码 0 仅表示评价流程完成。overall_verdict=null、human_signoff=pending，来源与实际批准未认证。REVOKE_K2 是历史**人为合成的校准反例**，不是新发现第三方漏洞。真实外部目标、真实 LLM、独立安全实跑复验、Stage 3 C Web 真实执行均未开展或未实现，维持既有 NOT_REPERFORMED / BLOCKED_NOT_IMPLEMENTED / PENDING_AUTHORIZATION。交付此记录的目的仅是可审计的工程事实，而非补足外部检测能力。
