# P3 OpenAPI 契约清点（只读桌面评估）

**状态：`DESK_REVIEW_ONLY / NO_EXECUTION`**。本页描述独立候选能力，不扩大正式 Stage 2/3 的适用范围，也不意味着已通过真实系统验收。

## 用途与边界

独立开源软件提供的正式 OpenAPI 文档可能比现有受限教学契约大得多，且含复杂声明。本工具对一份本地 OpenAPI JSON 原件进行有界、聚合式清点，以便在人工准入前识别明确的格式差距。它与[现有阶段 2 适配器](P3_contract_driven_stage2.md)和[阶段 3 本机教学入口](P3_contract_live_lab_stage3.md)分离：

- 使用 Python 3.9+ 标准库，仅新增独立[清点模块](../src/security_core/contract_inventory.py)和[纯数据读取测试](../tests/test_contract_inventory.py)，不调用执行器、Controller、Planner、Oracle、模型或 HTTP 客户端。
- 不枚举操作的地址、参数值或凭据，不生成测试方案、实际请求、执行令牌、审批、验收原件或检测结果。只分类文档声明，绝不访问原件中的服务器地址。
- 不解析或跟随任何本地、同文档或外部引用；引用出现次数只是对 JSON 树中 `$ref` 键的语法计数，不保证都是有效 OpenAPI 引用。
- 不修改原件、历史运行或原证据。摘要是对本次实际读取字节的哈希，不证明来源签署、身份、数据真实性或软件运行。
- 不是完整的 OpenAPI 合规校验器、可执行契约转换器或第三方准入门禁；仅支持清点 JSON 表达的 OpenAPI 3.0.x / 3.1.x，Swagger 2、YAML、其他版本尚不支持。

## 使用方式

在仓库根目录以 PowerShell 执行。示例使用原仓库已存在的普通教学规范，仅对文件读取并输出聚合 JSON，不会执行教学任务：

```powershell
$env:PYTHONPATH = 'src'
$env:PYTHONDONTWRITEBYTECODE = '1'
python -B -m security_core.contract_inventory 'examples\contract_driven\library\openapi.json'
```

使用时将输入替换为**合法取得的本地原文件**。工具只向标准输出写概要，不写文件、不改原件；如确有需要，可由用户将标准输出保存至单独位置，不覆盖输入。退出码 0 仅表示清点完成；2 表示输入不支持、不可读、非法或超限，输出固定错误代码而非原文、路径及敏感内容。

本入口不接收 URL、UNC、上级跳转、符号链接/重解析路径或非普通文件；Windows 文件卷限定普通本地卷。只读取一个显式文件，不遍历目标、引用或目录。读入时核对打开前后的文件身份、长度和修改时间，遇到可观测变更停止。该机制不能证明所有底层挂载或对手并发修改均已隔离；应在受信任的本地文件系统和受控目录运行。

## 输出解释

| 字段 | 含义 |
|---|---|
| `mode` / `execution` | 固定 `DESK_REVIEW_ONLY` / `NO_EXECUTION`。 |
| `source` | 输入原始字节 SHA-256、字节数、OpenAPI 版本；自声明产品版本仅回显 2–4 个点分纯数字段（每段 1–4 位 ASCII 数字）。含字母、连字符、构建后缀、单一数字段或其他格式的版本均不回显，仍由原件摘要绑定；来源认证保持 `NOT_VERIFIED`。 |
| `inventory.paths` / `operations` | 直接声明的路径和标准方法数量（不含扩展、未解析引用中的隐含操作）、请求体与详细响应等声明计数。 |
| `inventory.parameters` / `responses` | 路径层与操作层的参数声明聚合分类（不合并、不解析参数域）；响应状态类别及引用/内容等声明，不读取或执行实际交互。 |
| `inventory.root_servers` / `security_scheme_types` | 根服务器形式和组件安全方案类型的计数，不回显地址、认证名称或数据。 |
| `inventory.syntactic_ref_occurrences` | 同文档 fragment、其他引用与非字符串引用的计数，全部未解析。 |
| `narrow_profile_comparison` | 对现有受限 OpenAPI 入口部分已知限制的静态比较；只报告观察到的差距。 |
| `full_openapi_validation` / `execution_compatibility` / `authorization` / `security_detection` | 分别保持 `NOT_PERFORMED` / `NOT_EVALUATED` / `NOT_ASSESSED` / `NOT_MEASURED`。 |

`KNOWN_STATIC_GAPS` 表明发现了明确差距；`NO_OBSERVED_PROFILE_GAPS` 仅表明本次有限静态比较未观察到列出的差距，**不等于现有契约门禁通过，更不等于有授权或实测合格**。不对完整的路径模板、参数域值语义、标识符、重叠、外部引用、业务预期与独立真值作通过判断。原 [OpenAPI 执行适配器](../src/security_core/http/openapi_contract.py) 与 [V2 声明约束](../src/security_core/http/reviewed_contract.py) 的 64 KiB、64 paths、GET、有限状态和数字本机回环等门禁原样保留；Web 阶段 3 真实执行仍为 `BLOCKED_NOT_IMPLEMENTED`，独立实跑复验仍为 `NOT_REPERFORMED`。本清点工具的比较参数是上述正式代码基线 `5b621be` 的部分限制快照，不替代门禁本身；如有以后经批准的门禁版本变更，应重新审查比较口径。

## 资源与格式限制

清点模块自己采用 4 MiB 原始输入、64 层 JSON 深度、250,000 个节点（含对象成员名）、20,000 个单容器项以及 128 字符数字 token 的有界资源上限。这里的 4 MiB **仅属于清点入口**，不能用于绕过或提升任何现有执行、证据导入或授权限制。严格 UTF-8、重复 JSON 键、非有限数字（包括溢出到无穷大）、孤立 surrogate 及明显无效结构均采用固定错误码退出；深度会在 JSON 解码前检查，树节点与单容器限制在有界解码后检查。未实现完整 OpenAPI schema 验证。

## 本次实际验证（候选）

- 基线 `5b621be`；2026-12-30 在独立候选、Python 3.9.12 实际执行下列 **新模块限定**单测，15/15 通过（含版本号后缀及异常格式不回显专项回归）；没有运行历史执行/security 测试组或真实业务服务。

```powershell
$env:PYTHONPATH = 'src'
$env:PYTHONDONTWRITEBYTECODE = '1'
python -B -m unittest discover -s tests -p test_contract_inventory.py -v
```

- 纯数据单测包含超过 1,000,000 B 的普通合成描述（400 paths / 620 operations），两类声明与差距计数、字节身份变化、重复键、非有限数字、深度/节点/容器/字节/数字限制、非法输入及明确的非执行状态。仅为清点模块能力验证，**不是独立 Gitea 软件运行或安全检测证据**。
- CLI 实际读取已有 [图书规范原件](../examples/contract_driven/library/openapi.json)，退出 0，1,502 B / SHA-256 `e416f141c694b501d7b4d7a44fc156db7dbc99397d72373e4dd0992184df0a91`，2 paths / 2 operations / 6 响应声明，输出 `NO_OBSERVED_PROFILE_GAPS` 与 `NO_EXECUTION`。没有生成、导入或复核运行证据。
- 此前独立准入桌面评估报告记录 [Gitea 官方 OpenAPI 3 静态发布文档](https://docs.gitea.com/openapi3-29.json) 的读取与聚合结果（1,136,225 B / 387 paths / 614 operations）。本模块完成后，以默认标准 TLS 对同一个静态公开文件进行一次复取，服务器返回 HTTP 403，未得到字节，停止且没有绕过；**本模块对该真实文件的端到端清点此次未验证**，不把前次元数据记录或合成样例冒充本次真实原件运行。未访问文档所述业务接口。
- 真正的独立被测软件准入仍需要合法控制的隔离环境、独立契约与 Oracle、留出集及明确的授权；本工具只解决前置材料清点能力，不自动扩大受限测试执行能力。
