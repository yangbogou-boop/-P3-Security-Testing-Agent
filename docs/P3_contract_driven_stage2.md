# 契约驱动离线验证：阶段 2（独立重构分支）

状态：阶段 2 是**新增、显式选择的离线实验入口**。旧 V1 及课程历史证据仍用于兼容复现；本轮不重写旧六项冻结契约或历史数据，不启用真实网络请求、真实凭据、真实模型、外部扫描或课程最终评价。新入口不依赖固定 V1 接口、Canary 或答题结果。

## 设计依据与适用范围

- [QuickREST（ICST 2020）](https://arxiv.org/abs/1912.09686)：用 OpenAPI 生成测试输入及结果预期。借鉴契约作为检查生成依据，未实现其完整属性测试技术。
- [RESTler（ICSE 2019）](https://www.microsoft.com/en-us/research/publication/restler-stateful-rest-api-fuzzing/)：契约驱动及状态依赖测试。当前仅有限只读 GET，没有实现状态依赖、输入变异搜索或写操作。
- [Differential Regression Testing for REST APIs（ISSTA 2020）](https://conf.researchr.org/details/issta-2020/issta-2020-papers/21/Differential-Regression-Testing-for-REST-APIs)：差分回归思路。当前使用独立预期真值与实际内存处理器响应比较，不宣称复现论文的全部方法。

不训练模型、不下载大型数据集；使用三套自建、分别人工声明预期真值的合成样例。不能将这三套样例表示为普适性的统计证明。

## 四份独立输入

| 输入 | 角色、边界 |
|---|---|
| OpenAPI JSON | 支持明确的 OpenAPI 3.0/3.1 JSON 有限子集。单个 HTTP 数字 IPv4 环回地址 127.0.0.1 和非零端口仅作内存协议标识。GET、唯一 operationId、全段 path 参数、必填 path/query string enum、明确的 200/401/403 响应声明。完整标准的引用、复合 schema、复杂认证、非 JSON、可选参数、多服务器、路径重叠、非 GET 均拒绝。不会访问 OpenAPI URL 或解析外部引用。 |
| Fixture JSON | p3-declarative-fixture-v1：身份与 ACL、资源实际字段、401/403 拒绝体。实际处理器根据收到的精确请求目标和临时合成凭据查找业务资源，不读取独立 oracle 的预期结果。 |
| 独立 oracle JSON | p3-independent-oracle-v1：每项经设计者独立声明的检查 ID、operation、身份、参数、期望 ALLOW/DENY、状态码、完整预期字段、可留存字段、同目标正向 control。无真实外部真值不声称真实漏洞检测。 |
| 本地 synthetic scope JSON | p3-synthetic-scope-v1：三份输入原始字节 SHA-256、参考标识、审核者标签、有效期、预算、并发1、明确批准候选 ID。操作方必须另行选定此 scope 的 SHA-256；JSON 自述和 hash 不是实际授权、数字签名、教师批准或源真实性。 |

每份输入最大 64 KiB，JSON 拒绝重复键及非有限数。编译限 64 项候选，不遍历枚举笛卡尔积；参数值必须属于声明域。未批准 ID 不进入可执行范围，同目标正向 control 必须也在批准集合；不同身份、相同请求组合。编译器把**同一个独立 oracle**生成 V2 兼容 matrix 与 candidates，不再维护两份硬编码矩阵。V2 旧格式的两个字段保留以便兼容。

INDEPENDENT_ORACLE_FIXTURE_MISMATCH 是**预检发现的输入/绑定冲突**，零派发、不能算发现了一项运行缺陷。真正的运行缺陷必须由保持 oracle、夹具声明和契约摘要不变的实际响应比较确认。拒绝预期但返回匹配正向 control 的受保护字段才判 CONFIRMED_DISCLOSURE；拒绝但 control 未通过或错误内容只给保守 INCONCLUSIVE（例如 200 携带拒绝体，不能伪装成功或确认泄漏）。

## 执行链与证据

1. [OpenAPI 有界适配](../src/security_core/http/openapi_contract.py) 验证结构，读入一次局部常规文件的有界字节快照。
2. [独立夹具](../src/security_core/http/declarative_fixture.py) 解析声明式资源和 ACL，产生每实例独立凭据，不存真实凭据。
3. [编译和装配](../src/security_core/http/contract_driven.py) 校验三输入 hash、批准集合、候选身份和完整 oracle，再通过既有 [V2 Reviewed Runtime](P3_reviewed_runtime_v2.md) 的可信宿主、不可变快照、Controller 独立范围/预算/撤权门禁。
4. 已批准候选只由 ID 提交，运行器依次校验、准备、内存交付、观察、评价和封存。先运行正向 control。异常、撤权及终态不伪造通过。
5. 只读 [V2 证据校验](P3_reviewed_evidence_v2.md) 校验原有三件套的完整性与关联。另在新运行目录写出 contract_input_binding.json：四份精确输入字节 SHA-256、run/snapshot/contract/scope/fixture digest、批准候选集合和三件套验证指纹。contract-check 重算源字节、契约、夹具摘要及带实际运行实例 ID 的 scope，核对原件与该额外索引；输入或索引替换不能凭语义近似通过。原有 V1/V2 三件套格式不改变，不为历史运行补造索引。

外部索引与原件仍只能证明一致性：若所有证据、原输入、索引都被重写且重算，不能证明来源真实性、审批真实性或审批发生时点。历史关联复核不因审批到期而不能查看，时间校验按声明起点作结构验证；再次运行仍须当下有效并明确选择原 approval 字节。approval_verified=false、source_authenticated=false、approval_at_execution_verified=false，human_signoff=pending、overall_verdict=null。模拟 PASS/FAIL 与安全测试真实执行结论严格分开；request_count=0、real_network_requests=NOT_MEASURED。

## 复现（仓库根目录 PowerShell）

三套独立样例：

- [仓储 OpenAPI](../examples/contract_driven/warehouse/openapi.json)：两个具体 path 参数和一个 query；4 项，经批准的 ALLOW/DENY。
- [排班 OpenAPI](../examples/contract_driven/schedule/openapi.json)：仅 query 的端点和无参端点；5 个 oracle cell，审批只准 4 个，剩余 cell 不得派发。
- [图书 OpenAPI](../examples/contract_driven/library/openapi.json)：两个不同路径集合、无 query；5 项，响应字段和拒绝字段与其他样例不同。

每个目录的 openapi.json、fixture.json、oracle.json、approval.json 都是教学合成数据，独立声明的 expected rows 并非由处理器输出生成；审批样例仅离线合成范围。示例采用原始字节 hash 保真 checkout。到期或编辑文档后旧审批不能继续运行，需由操作方审阅新输入后另行明确选定范围。

~~~powershell
$env:PYTHONPATH = 'src'
$env:PYTHONDONTWRITEBYTECODE = '1'
$p = 'examples/contract_driven/warehouse'
# 只读预检。审阅具体候选、目标、原始输入 hash、候选范围。
python -m security_core.delivery contract-plan --openapi "$p/openapi.json" --oracle "$p/oracle.json" --fixture "$p/fixture.json" --approval "$p/approval.json"
# 操作方显式选定刚审阅的合成 scope 文件，不构成真实外部执行授权。
$chosen = (Get-FileHash -Algorithm SHA256 "$p/approval.json").Hash
$root = Join-Path $env:TEMP ('sta-contract-'+[guid]::NewGuid().ToString('N'))
$result = python -m security_core.delivery contract-offline --openapi "$p/openapi.json" --oracle "$p/oracle.json" --fixture "$p/fixture.json" --approval "$p/approval.json" --approved-sha256 $chosen --output $root | ConvertFrom-Json
# 复核原件与输入关联，不重新执行，不依赖模型。
python -m security_core.delivery contract-check --run $result.evidence_directory --openapi "$p/openapi.json" --oracle "$p/oracle.json" --fixture "$p/fixture.json" --approval "$p/approval.json"
python -m security_core.delivery verify $result.evidence_directory
~~~

退出码 0 表示解析或执行及证据关联核验完成，不等于各项通过；检查 simulated_result_counts，真实执行结论仍为 INCONCLUSIVE。三件套本身可沿用 Web 的既有 V2 证据导入/只读展示；旧 Web 和 V1 评分不改变，不自动导入教学任务或真实测试。

## 保留常量与后续重构义务

- V1 六项冻结检查、固定 Canary、[场景评价](../src/security_core/scenario_acceptance.py) 和旧原型只作为课程历史/兼容路径保留；旧路径不能冒充新增通用功能。为了历史证据复核及原有回归，本轮不删历史代码。
- 环回 IP、GET、有限枚举/文本、状态语义（200/401/403）、控制组关系、字节上限、计数和并发1均是**安全范围与显式阶段协议**，不是业务接口或预设得分。V2 的闭合响应封装（request_id、fixture_instance_id、contract_version、fields）仍只适合教学内存协议，并非任意 HTTP 服务。
- 真实 HTTP 阶段需要独立实际目标授权、隔离靶场、严格网络派发边界、不同于 NO_NETWORK_SIMULATION 的证据及独立真值；不能将本阶段 synthetic scope 作为真实执行许可，不能把 V2 模拟字段标成实际网络结果。下阶段应重新评审实测 HTTP 语义和完整证据。
- 历史兼容路径中的重复工具和历史原型未物理删除。先隔离当前通用入口，再基于独立回归决定后续清理路径，避免改动既有证据或教学主线。

## 阶段 2 开发回归记录（2026-12-26）

- 三套独立输入合计 13 项批准模拟检查，另有 1 项未批准 oracle cell；均实跑 CLI，三件套与源字节索引只读复核通过。模拟 13 PASS，不等于真实系统验收。
- 不改变独立 oracle 和声明及契约摘要的三种实际处理器变异：错误披露得到 FAIL / CONFIRMED_DISCLOSURE；合法身份过拒得到 FAIL / CONFIRMED_OVERDENIAL，受影响拒绝组缺少正向 control 只能 INCONCLUSIVE；返回 200 的拒绝体得到 INCONCLUSIVE / UNEXPECTED_RESPONSE。
- 19 项新增定向测试（含多种失败闭合子场景与源字节索引篡改/缺失/换源/过期只读复核）；全量离线核心 782/782、Web Python 36/36、91 份文档 1673 条本地链接 0 异常。浏览器 JS 组尚待具备 Node/Playwright 本机依赖的独立复验，不借用既往测试冒称本次全量通过。
- 三份历史定位文件曾在 Windows 新 worktree 受到 autocrlf 的 checkout 转换；确保其 Git blob 不变，通过 .gitattributes 增加字节保真规则，仅恢复本次隔离 checkout 的原始 blob 字节。未编辑或提交历史证据文件，也未改变主线工作目录或全局 Git 设置。
