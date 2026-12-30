# P3 Gitea 独立被测对象准入准备（P2-B）

日期：2026-12-30。候选基线：`5b621bea0e09053d65b91a10d10f30867e7002f9`（`refactor/independent-validation`）。状态：**公开来源数据核验及准入准备完成；实际授权、隔离环境、独立真值、兼容性实现及实际验证未通过准入门槛。**

本次延续[独立对象可行性评估](P3_independent_target_feasibility_20261230.md)：仅通过标准 HTTPS 读取官方公开静态 API 文档、发行和容器标签元数据，在内存做严格 JSON 读取及聚合统计；只读检查本机资源与现有候选。未下载软件二进制、镜像层、执行目标软件或访问目标业务 API；未发出测试请求、未运行 P3 测试执行路径。没有生成、替换或补写历史运行原件，不改变阶段 3 的权限边界。

## 1. 正式发行、契约及来源绑定

### 1.1 发行与许可

- 候选 **Gitea v29.0.0**，它是独立维护的自托管 Git 服务，而非 P3 自构模拟器。官方 [Release v29.0.0](https://github.com/go-gitea/gitea/releases/tag/v29.0.0) 的发布元数据实际显示 `published_at=2026-12-28T16:25:28Z`、`draft=false`、`prerelease=false`、`immutable=true`；发行版本候选不是直接部署授权。
- 官方 GitHub [标签引用元数据](https://api.github.com/repos/go-gitea/gitea/git/ref/tags/v29.0.0) 及 [annotated tag 对象](https://api.github.com/repos/go-gitea/gitea/git/tags/061e135acec09fcf03e9a4cdc8d2fb1783417bcb) 实际解析：tag SHA `061e135acec09fcf03e9a4cdc8d2fb1783417bcb`，其引用的完整 [commit](https://github.com/go-gitea/gitea/commit/e6ebf1e5bc01b3221743a1cd0615cf37d7dc8f03) 为 `e6ebf1e5bc01b3221743a1cd0615cf37d7dc8f03`，而非仅记录短提交号。未做本地签名验证，不声称完全验证供应链。
- 官方 [对应 commit 的 LICENSE 原件](https://raw.githubusercontent.com/go-gitea/gitea/e6ebf1e5bc01b3221743a1cd0615cf37d7dc8f03/LICENSE) 实际返回 1,097 B，SHA-256 `ed2f10a9d78b8c6c9ef33f1420d0eb266981891caf2f15d630553f02dc60d3ae`。其核心许可条款与 [官方介绍](https://docs.gitea.com/) 的 MIT 声明一致。仅有开源许可，不能推定他人实例的测试授权。
- [官方发行元数据](https://api.github.com/repos/go-gitea/gitea/releases/tags/v29.0.0) 实际返回 HTTP 200，240,988 B，SHA-256 `8cb14db5fadc5c066ff2ff1409dce80e7be055fbf79edd770027bf871c909ea0`。该摘要是本次读取的**元数据字节**，并非发布物的实际下载摘要，动态字段可能变化。

### 1.2 发行物与容器摘要账本

以下源自上述官方发行元数据的摘要字段，未下载或启动这些文件，未核验发布物字节、附属签名或操作系统兼容性。正式实例的实际发行物及容器摘要须由对象保管人复核和记录，不以候选摘要替代。

| 发布物 | 元数据大小（B） | 发布方声明的 SHA-256 |
|---|---:|---|
| gitea-29.0.0-linux-amd64 | 126,255,264 | `b06f598f712f598d0939f25eeb2899a94b301a304f3371ee2b1d842948493503` |
| gitea-29.0.0-windows-amd64.exe | 129,273,856 | `45b3c9d039dc47b81ede1ac5678054d6715fe10db780ecd93e0eb34cffd87f3c` |
| gitea-src-29.0.0.tar.gz | 72,068,437 | `dd12c9ac166cccab15d21149967bec696505477a43b1140fe0af7521d0566834` |

官方发布 commit 的工作流公开记录指向发布者 `gitea/gitea`。Docker Hub 提供的公开标签元数据实际返回 HTTP 200，读取结果如下；其中标签级 digest 与特定平台 manifest digest **不是同一字段**。未登录 registry、未拉取或运行任何镜像，不代表验证实际镜像字节或容器隔离。

| 官方固定标签 / 元数据入口 | 标签级 SHA-256 | Linux amd64 manifest SHA-256 | 平台元数据大小（B） |
|---|---|---|---:|
| [gitea/gitea:29.0.0](https://hub.docker.com/v2/repositories/gitea/gitea/tags/29.0.0) | `33bc0c980fc8e4b4760f14b4c0beeed6c0539127f8c14d7b1a474091b54b2605` | `4e028af34bf46bed2f31246a4f15c9173c47e09deb928c31c654e8586f2f1290` | 75,705,429 |
| [gitea/gitea:29.0.0-rootless](https://hub.docker.com/v2/repositories/gitea/gitea/tags/29.0.0-rootless) | `a9ed3accc5aa651e795321b36a1f615785e32aee89fb33293412b765b14e6e64` | `1ba390f29e052439fc4728a6e2525c16b861cd817337bfcb64243ad46af4b93f` | 71,447,511 |

官方容器[版本固定说明](https://docs.gitea.com/installation/install-with-docker/)与[非 root 容器说明](https://docs.gitea.com/installation/install-with-docker-rootless/)供后续保管人评估。固定标签仍需核对实际摘要，rootless 标签亦不构成测试许可或完整隔离证明。

### 1.3 原始公开契约（本次实际读取）

由 [官方 API 29.0.0 文档](https://docs.gitea.com/api/) 的下载链接获得下列静态文档；只请求文档发布站点，与发行元数据不同，不调用文档内任何业务地址。采用默认标准 TLS 检查、UTF-8 严格解码、JSON 重复键拒绝及非有限常量拒绝，在内存统计原始响应字节。两者 HTTP 200，Content-Type application/json，`info.version=29.0.0`。未将完整契约写入候选仓库。官方链接系主版本路径，可能随发行更新；摘要仅绑定本次读到的字节，不保证未来该 URL 不变。正式验证时必须复取匹配摘要或由独立保管人保全对应许可的原件，不以重序列化内容替代原始字节。

| 静态公开原件 | 文件格式 / 大小 | 本次从原始字节计算的 SHA-256 |
|---|---|---|
| [OpenAPI 3](https://docs.gitea.com/openapi3-29.json) | OpenAPI 3.0.3 / 1,136,225 B | `2edfc4bd281432e072acea95e967761d759d9dfeacd82716f67747683dfe6bfb` |
| [Swagger 2](https://docs.gitea.com/swagger-29.json) | Swagger 2.0 / 1,043,791 B | `2688d8ca3d0ce2be184304f7df6d8fed861f0aad2f941bc1f5cf85c4c9224090` |

## 2. 静态契约兼容性检查

聚合统计只读取 `paths` 下的标准 HTTP method 字段并遍历 JSON 对象的 `$ref` 键。状态列计数按操作的声明计算，非真实请求、并发、响应或检测样本；响应引用未跟随解析，不把 `default` 或复杂类型转换成 200/401/403 的有限语义。

| 聚合指标 | OpenAPI 3 原件 | Swagger 2 原件 |
|---|---:|---:|
| Paths | 387 | 387 |
| HTTP 方法操作（合计） | 614 | 614 |
| GET / 非 GET 操作 | 294 / 320 | 294 / 320 |
| 含非 GET 操作的路径 | 224 | 224 |
| 声明有参数的操作 | 573 | 591 |
| 声明 requestBody 的操作（Swagger 2 无此字段） | 163 | 不适用 |
| 声明 200/401/403 集合以外状态或 default 的操作 | 569 | 569 |
| 有 content/schema/ref 响应结构的操作 | 613 | 613 |
| JSON 中 `$ref` 键出现次数 | 1,666 | 1,622 |
| Security schemes/definitions | 7 | 7 |

OpenAPI 3 的根字段包括 components、info、openapi、paths、security、servers、tags，包含 270 schema 声明、152 response 声明。官方文档服务器是 `https://gitea.com/api/v1` 而不是 P3 本机教学服务，不访问该地址。Swagger 2 的 256 个 definitions 同样不等于 P3 有限字段。除 GET 以外的声明计数为静态格式差距，不提出相应测试或操作方法。

| 当前 P3 的有限入口/约束（源码只读核对） | 与 Gitea 官方原件比较 | 处理结果 |
|---|---|---|
| [OpenAPI 适配器](../src/security_core/http/openapi_contract.py) 支持严格 UTF-8 JSON、有限 OAS 3.0/3.1 版本字段；[V2 约束](../src/security_core/http/reviewed_contract.py) 的 MAX_BYTES=65,536。 | OpenAPI 3 版本字段匹配、严格 JSON 读取可行；Swagger 2.0 版本不支持；OAS3 原件超上限约 17.34 倍，Swagger2 也超上限。根字段与 info 对象还含有限协议之外的字段。 | 原件**不能进入**当前 P3 有限导入协议。没有调用 P3 运行入口；结论来自源码和静态数据比较，不是实测拒绝记录。 |
| 同一适配器仅接受数值 IPv4 回环及固定 HTTP 服务器；MAX_ROWS=64，单路径仅 GET，所接受声明字段受限。 | 387 路径、614 操作；文档根服务器为外部 HTTPS；224 paths 存在非 GET；即使部署本机，也不自动满足可信目标约束。 | 不访问原服务器，不更改地址、规避范围约束；不将仅支持 GET 的部分数量解释为真实兼容数量。 |
| 参数为有限枚举，响应状态限 200/401/403，描述及字段受约束，不解析任意引用。 | 569 操作的响应声明超集合；613 操作含复杂响应；存在 1,666 个引用及 7 认证方案。 | 独立规范不能按原样使用；未对实际运行语义、认证、主体权限或响应格式验证。不能以截断原契约来声称完整兼容。 |
| Stage2 [契约驱动流程](P3_contract_driven_stage2.md) 需要独立 Oracle、fixture/approval 与字节绑定；[编译入口](../src/security_core/http/contract_driven.py) 只支持现有有限模拟。 | Gitea 公开契约没有 P3 真实运行所需独立真值、正式范围与审批，且 Gitea 实际业务不能由 P3 合成 fixture 冒充。 | Stage2 的成功只能作为自身离线工程证据。不给外部软件生成或复用合成许可，不编造新的运行文件。 |
| [Stage3](P3_contract_live_lab_stage3.md) CLI 仅自有同进程回环教学服务；[Web 核验](../web/contract_review.py) 只读取同一已生成正式 v2 十一件原件，公开契约本身不是运行证据。 | 即便候选发行完全可信，当前程序也没有任意第三方目标执行入口。Web 来源与 manifest 的 MAX_BYTES 仍为 65,536 B。 | C 保持 `BLOCKED_NOT_IMPLEMENTED`，独立安全复验 `NOT_REPERFORMED`。如后续任务涉及兼容性或执行能力扩展，另行审批、设计、验证，不在本次变更。 |

## 3. 本机资源与隔离环境状态（只读观察）

| 检查 | 本次实际观察 | 结论 |
|---|---|---|
| CPU、内存 | Windows AMD64、20 逻辑 CPU；物理内存 25,551,560,704 B（约 23.8 GiB）、可用 13,454,716,928 B（约 12.5 GiB），为当时快照。 | 有普通工程资源，但资源充足不等于已具隔离环境。 |
| C/D 盘 | C 可用 98,828,066,816 B（约 92.04 GiB）；D 可用 98,121,637,888 B（约 91.38 GiB）。 | 可用空间快照，不构成部署许可。 |
| Docker | `Get-Command docker` 未找到；已核常见 Docker Desktop 安装目录和二进制不存在，相关服务/运行进程未观察到。 | 未确认可用 Docker 环境；不能排除未加入 PATH 的自定义安装。未启动服务、未操作镜像。 |
| WSL | `wsl.exe` 系统入口可见，但 `wsl.exe --list --verbose` 退出码 1，UTF-16LE 原始输出明确提示“未安装适用于 Linux 的 Windows 子系统”。 | 当前未有已确认的 WSL 运行或发行版。未安装 WSL 或改变系统权限。 |
| 其他隔离环境 | 未获用户指定及独立核验的虚拟机/隔离容器。 | 待环境所有者明确提供；未经隔离确认不启动本机原生发行物作为替代。 |

因此本次普通运行环境准入状态为 **NOT_READY / ISOLATION_NOT_CONFIRMED**。继续阶段前需实际获准的独立隔离环境及保管人确认，且仍有第 2 节的程序支持差距。具备 Docker/WSL 本身也不证明隔离及实际安全复验为通过。

## 4. 独立准入材料模板（空白，不是授权）

仅供本人或合法环境保管人与独立评阅者填写、复核。下面各缺项均为待提供，不存在签署或确认。不得由 Agent 代签，不将此节写成已批准的审批对象，也不向第三方自动发送任何材料。

### A. 对象与环境保管人记录

| 应填字段 | 当前状态 |
|---|---|
| 软件名称、官方发布版本、来源、完整 commit、候选摘要 | Gitea v29.0.0 候选来源见第 1 节；实际取用对象未确认 |
| 实际软件发行物/镜像摘要及独立校验记录；版本/配置/依赖、数据快照标识 | 待提供 |
| 被验收实例的保管人、独立实例标识、隔离责任及环境记录 | 待提供；不使用生产、公网第三方目标或真实用户数据 |
| 本次范围、允许的一般软件验收类型、禁止操作、预算、停止条件、授权期限与撤销途径 | 待由合法控制者确定 |
| 授权确认原件与实际签认日期 | 待本人或保管人确认；无代签 |

### B. 第三方真值与留出集责任记录

| 应填字段 | 当前状态 |
|---|---|
| 独立评阅者身份角色及与 Agent 实现者的职责区分 | 待确认 |
| 目标版本及公开契约原件摘要、预期来源与适用条件 | 候选公开原件摘要见第 1 节；独立业务真值尚无 |
| 验收规则版本、状态语义、预期行为、证据要求及预注册日期 | 待独立方冻结；不套用历史模拟结论 |
| 独立保管的样本集合 ID/摘要、正常/不符合契约/证据不足标签及留出集 | 待独立方提供；不在公开仓库透露未公开验证明细、凭据及真实数据 |
| 评分锁定、见证、原始观测和争议处置责任、独立签认 | 待提供；不能由 P3 编造真值或签署 |

### C. 后续验收记录框架

使用实际批准后的执行版本、对象版本和审定评价版本关联；暂不规定数值或以原件截图替代。实际观测、原始证据摘要、服务端独立见证及证据完整性复核须区分。报告可比较样本总量、覆盖、可判定数量、正确识别、误报、漏检、证据不足/不支持/未执行，具体分母和标签须预先由独立评阅者冻结。全部当前为 `NOT_MEASURED`；不产生总评。

## 5. 阶段门槛与下一步需决定

| 条件 | 本次结果 |
|---|---|
| 独立正式软件候选与官方公开来源 | 已取得公开数据及摘要（不是实际软件安装/验证） |
| 现有契约/运行入口与真实软件支持 | 原件不兼容；通用外部真实 HTTP 运行尚不支持 |
| 设备资源 | 已观察；Docker 与 WSL 隔离未具备/未确认 |
| 合法环境控制者对独立隔离实例与范围的正式授权 | 待确认 |
| 独立评阅者与 Oracle/留出集 | 待确认 |
| P3 对外部独立对象的真实运行与评价 | 未执行、未测量、无安全验收结论 |

用户下一步需要先明确：**是否采用本人合法控制且隔离的独立环境，谁负责独立的目标保管及真实预期/留出样本。** 当前不建议直接在本机启动 Gitea 或将独立公开契约原件交给现有有限入口。原件来源、程序兼容性与确实可用的安全边界必须分别通过核验，才讨论后续实证验证的任务和权限；在此之前保留缺口状态。
