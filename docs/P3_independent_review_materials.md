# 外部独立评阅资料的只读核验与复核

这是独立于已有 [V1 评价 Agent](P3_minimal_evaluator.md) 和 [六项业务情境评价](../src/security_core/scenario_acceptance.py) 的候选补充入口 [independent_review.py](../src/security_core/independent_review.py)。它接受评阅方提供的规则字节、证据保管方提供的索引字节以及显式指定的结构化原始观察记录，**只比较材料中有限的标量事实**。它不替代现有证据核验器，也不提供测试执行功能。

## 1. 能力与独立性边界

| 层次 | 本模块实际处理 |
|---|---|
| 冻结规则与外部基准 | 两个单独提供的预期 SHA-256 分别钉住规则和索引原字节；缺少摘要、读取失败或摘要不符时不给比较结果。不得将模块现场生成的摘要冒充外部事先登记。 |
| 原始观察记录绑定 | 索引逐份绑定字节数、SHA-256、记录编号、生产者声明、评阅编号、规则摘要；规则、索引、观察记录须一致声明同一对象、版本、范围摘要，并检查声明时间顺序。只能读取调用方显式指定的本地文件，不跟随材料中的文件路径或 URL。 |
| 规则复核 | 固定版本的规则只允许同类型布尔、整数、短标识符的精确相等比较；对不同、缺失、不一致分别处理。不执行表达式、脚本、动态规则，不向任何系统获取实际值，不把已有报告的通过结论解释成独立真值。 |
| 真实性和独立性 | 资料的来源类型、评阅者／生产者分离、冻结时间、范围、依据编号都是数据声明；与钉住的摘要匹配并不证明独立方身份、签名、实际授权或时序真实。相同声明身份或绑定冲突直接拒绝。 |
| 正式结果 | 比较结果为 MATCH / MISMATCH / NOT_COMPARABLE；每项独立评价、正式评价仍为 INSUFFICIENT_EVIDENCE。overall_verdict 恒为 null、human_signoff 恒为 pending，不能直接成为现有业务情境或课程评分的 PASS/FAIL。 |

来源类型仅接受 EXTERNAL_DECLARED（外部资料提供方声明）或 SYNTHETIC_CALIBRATION（合成校准）；同一资料包不能混用。真实评阅方应另行提供其原始数据、独立身份和事前冻结证明，且由实际责任人核验；本模块没有独立身份认证服务或可信时间戳验证，不会把这些条件自动标为完成。它不生成 Gitea 规则或实际观测，不依赖第三方执行器或 Web 后端，不新增对目标的网络／命令入口。

## 2. 三类输入

所有文件为严格 UTF-8 JSON（无重复键、非有限数、浮点数、未知字段或嵌套表达式）。各文件限 256 KiB、最多 128 条规则、32 个观察记录；JSON 深度 16、节点 8192。除时间、校验摘要和固定枚举外，各辅助标识使用 1～64 位 ASCII 字母、数字、点、下划线或横线，首位字母或数字；不放个人姓名、密钥、真实凭据、访问地址或私人数据。scope_sha256 是范围文档的外部声明摘要，不证明范围已获授权。以下字段必需，无其他字段：

| 文件 | 字段 |
|---|---|
| 规则 | schema_version = p3-external-review-rubric-v1；review_id、subject（subject_ref、subject_version、scope_sha256）、reviewer_ref、source_kind、frozen_at_utc、rules。每条规则为 rule_id、basis_ref、artifact_id、fact_id、expected。basis_ref 仅引用外部依据编号，模块不读取其正文。 |
| 索引 | schema_version = p3-external-review-index-v1；review_id、同一 subject、rubric_sha256（实际规则字节 SHA-256）、custodian_ref、source_kind、registered_at_utc、artifacts。每一条为 artifact_id、producer_ref、bytes、sha256。记录集合必须与规则所引用的记录完全一致。 |
| 显式提供的观察记录 | schema_version = p3-external-review-observation-v1；review_id、同一 subject、rubric_sha256、artifact_id、producer_ref、source_kind、observed_at_utc、facts（以 fact_id 为键的标量映射）。不得附无关事实；缺少某个事实时，对该规则仅记 NOT_COMPARABLE。每份记录须是当事人提供的原始结构化记录，而不是由开发者从假设答案反填的记录。 |

时间限 UTC RFC3339 到秒（YYYY-MM-DDTHH:MM:SSZ），仅作声明顺序检查。布尔与整数严格区别（true 不等于 1），整数绝对值不超 1,000,000,000，字符串为上述有限标识；不接受 null、浮点、对象或数组作为事实。重复规则、同记录重复事实引用或角色声明冲突拒绝，避免重复计入。

现有 P3 原始运行报告、事件链、阶段 2/3 原件继续走原有核验入口。本入口仅支持上述结构化观察格式，不自动解释任意应用日志、OpenAPI、截图、数据库或旧 P3 原件，不提供将未核实摘要转换为原件的适配。应保留这些实际原件供后续独立审核；结构化观察记录不能替代外部原件本身。

## 3. 离线合成校准操作

提供三个**完全虚构的文档事实**：[规则原件](../examples/independent_review_calibration/rubric.json)、[证据索引](../examples/independent_review_calibration/evidence-index.json)、[观察记录](../examples/independent_review_calibration/observation.json)。例子故意有一项相符、一项不符，来源均明确是 SYNTHETIC_CALIBRATION；不是 Gitea 安全测试、真实独立人员提交或真实业务原始结果。

只读 CLI 示例（仓库根 PowerShell，Python 3.9+；摘要为本合成样例冻结的精确字节摘要）：

~~~powershell
$env:PYTHONPATH='src'
$env:PYTHONDONTWRITEBYTECODE='1'
python -B -m security_core.independent_review --rubric examples/independent_review_calibration/rubric.json --rubric-sha256 671e2b6dc1c7a80cfbb39071366363ae3d577e2e8edea82d9f95a0f7a5c9fe26 --index examples/independent_review_calibration/evidence-index.json --index-sha256 0113d1013401addc159d0e0110b67e895a6e895cc46ac9bf39c0a63fea4495a8 --evidence record-1=examples/independent_review_calibration/observation.json
~~~

校准记录的 SHA-256 为 919625188c18e36aa438a80ddc6e5b3729f50f0102906889559f85ba1c24a9cd；三份样例的精确字节由仓库属性保留。多份记录须重复指定 --evidence ID=LOCAL_JSON。真实评阅的两个预期摘要应由评阅／保管方独立交付并核对；不能从未经独立获取的同一输入即时算出摘要然后宣称已证明事前冻结。

程序只向 stdout 写 JSON，不保存、改写或执行任何输入。路径由调用方显式选择本地普通文件，拒绝 URL、UNC、父目录跳转、链接／重解析点、不安全名称等；Windows 上拒绝远程／未知卷。前后检查文件身份与大小及时间信息，逐份比较绝对字节；不提供独立 OS 层隔离、不可变快照锁或恶意并发替换证明，调用方须持有稳定、合法保全的本地原件。

| 返回值 | 含义 |
|---|---|
| 0 / BYTE_BINDING_VERIFIED | 规则、索引和全部声明记录通过字节与结构绑定，所有请求比较可计算；出现 MISMATCH 也可能退出 0。仅表示资料比较已完成。 |
| 2 / REJECTED | 结构、限额、摘要、引用或身份声明冲突等；不输出部分比较或原始值。 |
| 3 / INSUFFICIENT_EVIDENCE | 缺失外部给定摘要、记录或事实等。记录完整但某事实缺失时，仅该项不可比较；已合法绑定的其他标量比较仍可读。 |

结果含规则、外部依据编号、记录编号与摘要、比较状态及确定性的比较 ID。它不回显预期／观察值、完整路径、用户主体信息或角色标识；标识字段本身须预先使用非敏感引用。来源验证、独立身份、时间和授权等限制单独显示。

验证仅限 [新模块合成数据单测](../tests/test_independent_review.py)，原有评价器、Web 入口和正式课程验收状态不改变。该候选不代表独立方已经提供并签认真实材料；[实际目标 14 项验收状态](../eval/P3_http_integration_status.json)仍为 PENDING_AUTHORIZATION，阶段 3 网页真实执行 BLOCKED_NOT_IMPLEMENTED，独立安全复验 NOT_REPERFORMED。
