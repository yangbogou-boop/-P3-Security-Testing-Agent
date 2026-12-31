# P3 独立官方契约静态验收（P2-C 补充）

日期：2026-12-30。候选 `refactor/independent-validation` 固定基线 `1a1214eab077eef2ac61d73e0083ba583ba10d88`。

**结论：三份不同独立软件的官方版本固定原生规范完成本地只读清点（3/3 CLI 退出 0，并观察到有限协议的格式差距）。** 此结论只证明现有静态清点模块对这三份原件能够工作，**不是完整 OpenAPI 合规验收、目标软件适配通过、真实 HTTP、安全检测或第三方授权**。P3 内原有受限执行入口、阶段 3 C 及独立实跑复验均未扩大。有关旧 Gitea 发布网站原始字节的验收仍未完成。

## 1. 与此前 Gitea 原件阻塞的区别

[P2-B](P3_gitea_admission_readiness_20261230.md) 记录过官方 API 文档发布网站的 Gitea 29.0.0 OpenAPI 3 文件，前次实际在内存读取大小 1,136,225 B、SHA-256 `2edfc4bd281432e072acea95e967761d759d9dfeacd82716f67747683dfe6bfb`。该文件未保全；模块完成后一次正常复取返回 HTTP 403。此前 [P2-C 原件阻塞记录](P3_gitea_contract_static_acceptance_20261230.md) 仍真实成立，此轮未再次请求该地址、未换线路/站点重新获取相同原件。

进一步调查固定官方源树时，发现 **Gitea 发布 commit 原生生成的 OpenAPI 文件**：`templates/swagger/v1-openapi3.generated.json`。官方 GitHub 元数据预先显示 1,136,250 B，与此前发布网站的文件大小不同。实际保全该独立文件后，发现其 SHA-256 不同且 `info.version` 是源树生成资产中的版本占位文本，而非此前发布网站文件中的 29.0.0。它是独立固定源码资产，不是前一份字节的替代副本或镜像，未对内容进行版本替换、截断、裁剪、转换或重序列化。

因此分开登记：
- 此前发布网站固定快照：`SOURCE_NOT_AVAILABLE / P2-C_NOT_PERFORMED`。
- 本次新取得的 Gitea 官方固定源码生成资产：本地静态清点完成，不能把结果冒充此前固定快照的清点。
- Kubernetes 及 Nextcloud 两份官方原生子系统规范：本地静态清点完成，范围仅是指定子系统/版本。

## 2. 独立官方资产与原始字节身份

三份文件均直接取自各自官方公开仓库固定 commit，不是 P3 合成资料。未调用文件所声明的业务接口、部署软件、下载执行程序、访问真实服务或读取生产数据。只读来源许可不等于对线上实例的测试授权。

| 样本 | 独立来源、版本与范围 | 许可与来源边界 |
|---|---|---|
| Gitea | [官方 v29.0.0 release](https://github.com/go-gitea/gitea/releases/tag/v29.0.0)，commit `e6ebf1e5bc01b3221743a1cd0615cf37d7dc8f03`，[源树 v1-openapi3.generated.json](https://github.com/go-gitea/gitea/blob/e6ebf1e5bc01b3221743a1cd0615cf37d7dc8f03/templates/swagger/v1-openapi3.generated.json)。Gitea 官方 API 生成规范资产，未填入源树版本占位。 | [MIT 许可原件](https://github.com/go-gitea/gitea/blob/e6ebf1e5bc01b3221743a1cd0615cf37d7dc8f03/LICENSE)；固定源码元数据与文件匹配，不代替签名验证或软件运行证据。 |
| Kubernetes | [官方 v1.34.0 release](https://github.com/kubernetes/kubernetes/releases/tag/v1.34.0)，commit `f28b4c9efbca5c5c0af716d9f2d5702667ee8a45`，[原生 apps/v1 OpenAPI 文件](https://github.com/kubernetes/kubernetes/blob/f28b4c9efbca5c5c0af716d9f2d5702667ee8a45/api/openapi-spec/v3/apis__apps__v1_openapi.json)。[官方文档](https://kubernetes.io/docs/concepts/overview/kubernetes-api/) 说明按 group/version 发布 OpenAPI 3，此处为 apps/v1 单组规范，不代表整个 Kubernetes API。 | [Apache-2.0 许可](https://github.com/kubernetes/kubernetes/blob/v1.34.0/LICENSE)；该固定版本仅作资料清点，无部署或当前版本安全建议。 |
| Nextcloud Server | [官方 v35.0.4 release](https://github.com/nextcloud-releases/server/releases/tag/v35.0.4)，commit `35fbfa08a0a68ab6eb940aaec12356160acebf82`，[Files 子系统官方 OpenAPI](https://github.com/nextcloud/server/blob/35fbfa08a0a68ab6eb940aaec12356160acebf82/apps/files/openapi.json)。此处仅 Files 子系统原生规范，不代表整个 Nextcloud Server。 | [官方 COPYING](https://github.com/nextcloud/server/blob/v35.0.4/COPYING)；另一个代理完成实际官方文件取得与静态模块运行，本报告作者独立回读原件及实际输出，验证其摘要与结果一致，未重新访问该资源。 |

Gitea 与 Kubernetes 官方 GitHub contents API 元数据返回 HTTP 200（固定 commit），随后一次从其返回的官方 raw 原件链接读取（HTTP 200）。读入大小严格与元数据一致，通过 `SHA1(b"blob "+size+b"\0"+raw)` 核对对应的官方 Git blob，原始字节存本地专用目录，未改变内容。Git blob 及 SHA-256 用于对象绑定，不证明运行或授权，不代表已核验发布物/签名的完整供应链。Nextcloud 原始文件及输出由另一代理保存，本报告另行证据回读核验。

| 样本 | 原始字节数 | 原始字节 SHA-256 | 官方 Git blob（实际核对情况） |
|---|---:|---|---|
| Gitea 源树原件 | 1,136,250 | `22e4e4c6e3471d6ffecc22ec46f3be0aa296437c465321c73794883ef6408a65` | `9ae4fd5633eda87a5e944702e044bf206d9fe902` 与官方元数据匹配 |
| Kubernetes apps/v1 | 890,002 | `147ad5dbbda4995e97bddca19381e6cac57c3597a06d8a0b02e4c4a6936ea325` | `4224213dd3981ccd01f12a14999e663a166642be` 与官方元数据匹配 |
| Nextcloud Files | 131,735 | `561e038e7dd9ae0d0bdbc18a72a4b581bd9208a102217fa067c7c91b1fd8886f` | 本报告独立核对 SHA-256 与另一代理记录一致；未另行复取 Git blob 元数据 |

文件自身 `info.version` 与软件的正式发行版本是不同字段：Gitea 源树声明 `0.0.0+GITEA-API-APP-VERSION`（模块依其数值版本规则不回显），Kubernetes 声明 `unversioned`（同样不回显），Nextcloud Files 声明 `0.0.1`（回显子系统声明版本）。软件版本采用上述固定官方发行和 commit 溯源；不能把版本占位转换为虚假的文件内版本。三份原件的 OpenAPI 版本分别为 3.0.3、3.0.0、3.0.3。

## 3. 本次实际本地清点结果

按 [只读契约清点说明](P3_contract_inventory_readonly.md)，仅对原生本地文件调用 1a1214e 的 `security_core.contract_inventory` 模块，使用原候选程序、未修改业务代码。两份本轮直接执行的 Gitea 和 Kubernetes 样本以 Python 3.9.12 执行，均退出 0、stderr 0 字节；原件前后字节逐一相同且文件大小、mtime 相同。Nextcloud 由另一代理在相同候选执行，CLI 退出 0；本报告作者独立回读其原件、输出的 SHA-256，并复核结构统计与状态字段，不把该回读写成自己重新运行。

### 3.1 真实原件的聚合结果

| 静态计数 | Gitea 源树原件 | Kubernetes apps/v1 | Nextcloud Files |
|---|---:|---:|---:|
| paths（直接声明） | 387 | 38 | 15 |
| operations（直接声明） | 614 | 77 | 16 |
| GET / 非 GET | 294 / 320 | 38 / 39 | 6 / 10 |
| 参数声明合计 | 1,730 | 520 | 27 |
| 响应声明合计 | 1,202 | 193 | 52 |
| 组件 schema 声明 | 270 | 161 | 9 |
| 未解析的语法引用出现次数 | 1,666 | 869 | 53 |
| 安全方案声明 | 7 | 1 | 2 |
| 已观察到的有限协议差距类型 | 13 | 11 | 12 |
| 清点分类 | KNOWN_STATIC_GAPS | KNOWN_STATIC_GAPS | KNOWN_STATIC_GAPS |

Gitea 新独立源树资产的 paths、operations、GET/非 GET、引用出现次数、状态超集合的操作 569 项、具有详细响应的操作 613 项，与前次 P2-B 发布网站快照的有限聚合结果**在该统计口径下相同**。这只说明所比较的若干聚合计数一致，两个来源的原始字节大小、SHA、版本字段不同，不证明原件一致或业务语义相同。在没有前次文档原件的情况下，不能声称全量差分或旧快照验收通过。

三个样本都是原生软件规范，均超出当前受限执行入口 65,536 B 的来源限制；Gitea 源树原件还超出其 64 paths 上限。全部存在非 GET、有限协议之外的字段与响应声明、引用及安全声明。新静态入口的 4 MiB 上限仅供有界桌面清点，不能改变旧有执行入口限制。模块没有解析引用、回显地址/参数值或转换为执行契约。

### 3.2 实际原始输出及保全

本地独立保全目录不属于候选 Git 工作树，原件、实际 stdout 均不复制入公开仓库。下面的文件名和摘要用于后续实际核验，不指代模拟生成结果。

| 样本 | 保全目录/原件名 | 实际聚合输出文件 | 输出长度与 SHA-256 |
|---|---|---|---|
| Gitea | `P3-Independent-Validation-P2C-sources-20261230/gitea-v29.0.0-source-v1-openapi3.generated.json` | 同目录 `gitea-v29.0.0-source-v1-openapi3.generated.json.inventory.stdout.json` | 3,846 B；`ff54fa567a9a14b1a13bad56001e9cf60083f3ec72b5c454558ae5ed1ca8e69c` |
| Kubernetes | 同目录 `kubernetes-v1.34.0-apis__apps__v1_openapi.json` | 同目录 `kubernetes-v1.34.0-apis__apps__v1_openapi.json.inventory.stdout.json` | 3,731 B；`def8d9a891e5a3d6b2447a4c85aaa765d26c0394a1738c0b1cf2a11730b9f7dd` |
| Nextcloud | `P3-Independent-Samples-Nextcloud-20261230/nextcloud-server-v35.0.4-files-openapi.json` | 同目录 `nextcloud-server-v35.0.4-files-inventory.json` | 3,766 B；`5633d91bfb56b63bf91353c060162f24929702a06f6bc42563da80262cfe5274`，已独立回读匹配 |

本报告提供实际运行摘要和已公开的版本固定源路径；依赖许可分发源文件时需履行适用许可与通知义务。后续独立评阅者可按相同固定官方来源、正文所述字节身份及仓库候选版本自行核验。原件保全及哈希不能代替独立签署或认证。

## 4. 状态与边界

三份实际模块输出均为：`DESK_REVIEW_ONLY / NO_EXECUTION / KNOWN_STATIC_GAPS / NOT_EVALUATED`；`full_openapi_validation=NOT_PERFORMED`，`authorization=NOT_ASSESSED`，`security_detection=NOT_MEASURED`，来源仍 `NOT_VERIFIED`（模块不作来源认证）。这说明已完成独立真实**公开规范原件**的静态清点，而非检测出漏洞。差距种类是契约结构与有限入口已有约束不符，不是安全问题、误报/漏检计数或目标运行行为。

阶段 3 C 保持 `BLOCKED_NOT_IMPLEMENTED`，独立实跑复验 `NOT_REPERFORMED`，真实运行对象授权与第三方独立 Oracle/留出集仍未完成。当前无法直接进入真实软件执行验证；应先由合法环境保管人后续明确隔离范围与成本、独立评阅者明确真值材料，并另行评估正式能力和验收边界。P2-B 准入状态及 Gitea 发布网站原始固定字节未恢复状态不改变。
