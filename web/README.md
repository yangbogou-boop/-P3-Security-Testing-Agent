# Security Testing Agent（离线模拟版）· 本地证据浏览与辅助分析

本目录为**面向软件验收的授权安全测试与证据复核 Agent（Security Testing Agent）**的**离线证据管理与展示组件**，不属于核心离线执行链路；核心离线模拟与独立评价不依赖本平台或任何 LLM 服务。AI 辅助解释为**可选接口**，Mock 输出仅供接口与功能验证，不作为真实模型效果或业务收益依据。

## 启动

双击 **Start-Security-Testing-Agent.cmd**（旧入口 `Start-P3-Demo.cmd` 保留转发兼容），等待浏览器打开 http://127.0.0.1:8765/。在启动窗口按 Ctrl+C 停止。服务只监听 127.0.0.1。

也可用 PowerShell 从本目录启动。仅在首次缺少虚拟环境时运行第一行，安装步骤从官方 PyPI 获取依赖。

```powershell
python .\start_demo.py --setup
.\.venv\Scripts\python.exe .\start_demo.py
```

可加 --port 指定端口。直接双击 index.html 可离线查看、导入、回放和导出，AI 区域会显示后端未连接。

## 视觉界面与导航

2026-12-29 的视觉更新基于 `8150aed`，参考 Google AI Studio 前端原型的布局与设计变量；只迁移视觉外壳及导航，不复制原型的合成数据、测试流程或结果。实际应用仍为单文件 [index.html](index.html) 与原有 Python 本机服务，不新增 React、字体下载、模型依赖、数据源或执行路由。原业务脚本、所有既有 DOM 标识、归档及核验语义保留，现有启动方式和功能边界不变。

- 顶栏提供“白底／轻玻璃”、“舒展／紧凑”；左侧品牌栏按钮可折叠、展开导航。白底、舒展及展开为默认；仅在当前页面内保存视觉选择，不读写浏览器持久存储、数据库或凭据。
- 15 个原有章节按七类分组：项目总览（运行总览、工作流程）、测试工作台（契约工作台、阶段 3 授权原型、检查与授权）、证据中心（证据摘要、契约证据复核）、结果对照（历史实验）、历史批次（事件时间轴、任务历史）、独立评价（独立评价、评价对象、新建评价任务）、模型与系统设置（AI 智能分析、模型设置）。阶段 2 两次实际运行对照仍位于原契约工作台内，入口不迁改为模拟页面。
- 可直接双击 `index.html` 静态阅读原有历史数据；文件模式不连接后端，受依赖限制的工作台／模型操作不可用是正常表现。本机服务仍使用原启动方式。窄屏时导航移至上方，支持折叠，原各章节锚点不变。

实际静态浏览截图（Chrome、本地文件、无本机服务或新测试运行）：[白底舒展总览](assets/visual-overview-white.png)、[轻玻璃紧凑总览](assets/visual-overview-glass.png)、[轻玻璃工作台](assets/visual-workbench-glass.png)、[阶段 3 预览与禁用状态](assets/visual-stage3-preview.png)、[折叠侧栏](assets/visual-sidebar-collapsed.png)、[390px 窄屏](assets/visual-workbench-mobile.png)。阶段 3 的网页原型始终为 `PREVIEW_ONLY`，真实执行 C 为 `BLOCKED_NOT_IMPLEMENTED`，R1 整改后独立安全实跑复验为 `NOT_REPERFORMED`。视觉更新与阶段 3 网页原型本身不生成实际授权或测试证据；原阶段 2 内存模拟流程不变。

## 首次模型配置

1. 通过本地服务打开页面。在“模型设置”选择供应商、填写批准的 HTTPS Base URL 和模型名称，再点“保存设置”。也可一并设置超时和输出预算。
2. 在同一页的 API Key 密码框输入凭据，点击“保存凭据”。换 Key 时输入新值并点击“更新凭据”。点击“清除本机凭据”并确认可移除当前供应商的本机凭据。
3. 需要连接真实模型时，选择“真实模型”并保存。连接测试仅发送普通测试消息。真实请求均需预览并逐次确认。

非敏感设置重启后自动恢复。凭据使用 Windows 当前用户 DPAPI 加密，并与供应商和完整 Base URL 绑定。提交时输入框会清空，页面只显示配置状态。凭据经同源回环接口传给后端，页面不使用浏览器持久存储。文件版 HTML 可离线浏览，模型设置和凭据操作须通过本地服务。

### PowerShell 备用方式

```powershell
.\.venv\Scripts\python.exe .\start_demo.py --set-key deepseek
.\.venv\Scripts\python.exe .\start_demo.py --set-key compatible --base-url https://provider.example/v1
.\.venv\Scripts\python.exe .\start_demo.py --clear-key deepseek
.\.venv\Scripts\python.exe .\start_demo.py --clear-key compatible
```

按实际供应商选择对应命令，兼容服务须填写批准的地址。若另行启用了旧的进程环境配置，网页清除本机凭据后环境变量仍有效。可清除对应环境变量并重启服务。

## 使用和验收

导入同一离线运行的 report.json、manifest.json、events.jsonl，可选关联独立评价 JSON。单文件上限 8 MiB。可切换或移除临时批次，导出原运行和评价的 JSON 或 HTML 摘要。第四章策略对照仍使用内置 36 条归档记录。

AI 支持运行解读、证据不足解释、原评价依据、中文分析报告及有范围的问答。问句在本机归类，后端仅提交脱敏证据和规范任务。结果展示模型、Run ID、状态、耗时、可取得的 Token、引用与结论限制。中文分析报告可单独下载为 HTML。原规则状态和报告导出保持独立。Mock 不提供真实 Token。最近列表仅显示本次服务最近 30 条请求，重启后清空。任务分析和请求摘要随任务保存在本机 SQLite，归档不会删除。两个视图可能包含同一请求，按 request_id 去重，缺失用量不能计为零。

真实模型接口要求可返回结构化 JSON 的 Chat Completions。[DeepSeek 接入说明](https://api-docs.deepseek.com/) · [Windows DPAPI](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata)

内置证据来自冻结的历史快照。[data_provenance.json](data_provenance.json)记录版本与指纹，文件路径相对于 [仓库根](../README.md)。

## 评价对象与任务

课堂演示：本地服务启动后，在“新建评价任务”点击 **一键加载教学演示任务**。仅在主动点击时登记内置教学对象和任务（若样本已绑定有效教学对象，则保留并使用该对象），读取仓库的 RC2 功能需求、GWT 候选验收规范、授权边界草案，并使用内置样本的原始三件套及独立规则评价。材料副本可下载。重复点击打开同一有效演示任务，不重复创建；主动归档该任务后可以新建演示任务，历史不被覆盖。对象归档或绑定身份变化时拒绝自动改绑。加载过程使用正常任务的原件复核、指纹和独立评价逻辑，失败回滚。它不是实时安全测试、正式授权或总体通过，不调用模型；手工登记与真实模型的原有操作边界不变。若旧本地服务仍在运行，停止旧服务并从更新后的仓库入口重新启动后，再刷新页面。

启动本地服务后，从“评价对象”新建软件、网站、API 或教学模拟对象。参考地址只作为纯文本保存。可按名称、版本及类型查询，归档保留任务及材料。

“新建评价任务”可添加功能需求、OpenAPI、验收规范、已有报告、授权材料及独立评价。材料以原始字节副本保存，仅提供下载，不解析或执行其中的指令。常规必需材料为功能需求、验收规范及已有报告或关联运行，API 和接口范围另需 OpenAPI。授权材料的存在不证明授权有效。缺少材料可在任务详情补充。单文件上限 8 MiB，任务合计 24 MiB。

已核对的历史离线运行只可关联本地教学模拟对象。关联比对归档三件套的字节指纹及 Run ID，一条运行固定到首次关联对象和版本。无法证明身份的材料仍可作为用户提供的附件，页面不会把它当作已匹配的运行结果。独立评价只在核对所属运行后进入原规则视图。

SQLite 位于本机用户数据目录 %LOCALAPPDATA%/P3-Agent-Web（本轮兼容保留原路径，不迁移实际数据库），与 Windows DPAPI 凭据文件分开。整合版使用独立的本机状态目录，首次启动使用 Mock 默认设置。重启可恢复对象、任务、材料、独立评价来源、分析结果和任务状态历史。归档不删除附件或原始证据。材料齐备仅表示已达到输入要求。当前 AI 分析沿用已关联离线运行的脱敏数据契约，不分析任意材料正文。没有关联运行的任务可进行材料整理和人工复核。任务完成仅代表已取得本次证据分析结果。

“任务历史”可查看状态、材料和模型结果，并导出带对象、版本、任务 ID、范围和材料来源的 JSON 或 HTML。当前分析使用单套模型设置，任务结果写入槽位 A。DEMO-6B 双模型配置、同任务双模型运行及并排比较尚未实现。独立规则状态仍由原证据决定。


## 契约测试工作台（阶段 2 · 新）

启动本机服务后，页面起始区域为契约工作台，也可通过左侧“测试工作台”分组进入“契约测试工作台 · 新”。此入口提供实际可操作的阶段 2 教学流程，不是仅浏览原有历史数据。默认 PaperRadar 风格白底、浅灰层次、深石墨按钮、克制青绿及语义状态色；也可切换轻玻璃及两种密度，使用本机系统字体，不下载外部字体；原任务、历史报告和契约复核的功能与证据语义不变：

1. 在仓储资源、排班与健康状态、图书资料三个冻结样例中选择一套。也可下载该样例完整四源 ZIP，再在“本地四源样例 ZIP”一次选择。工作台只允许已知样例的四件精确字节，拒绝未知契约、任意目标、真实凭据、额外/重复文件及非平面 ZIP 角色。
2. 点击“加载并预览检查方案”。服务端复用 contract-plan 对四源输入进行校验和无网编译，展示 SHA-256、合成批准参考、完整候选数、批准/未批准范围、独立预期及检查/逻辑时间/并发预算。预览不执行测试。
3. 审阅完整审批摘要并勾选本次合成范围，再点击“确认并生成离线证据”。一次性预览身份在服务器端绑定精确快照、摘要和契约；有效期五分钟，每次生成须重新审阅。服务端只调用既有阶段 2 内存执行器，使用临时目录，在同步操作上下文附加禁止 socket、网络调用及启动子进程的审计 guard。该应用级 guard 不是独立 OS 证明。原三件套/输入绑定索引及四源材料经过现有只读契约核验器，绑定不成立不展示通过结论。
4. 观察每个候选的授权范围、模拟响应码和经核验的结论，查看实际生成的事件序列、真实 run ID 与八份工件摘要。排班样例特意保留一个未批准候选（不执行、不判 PASS）；这不是预设 UI 答案。
5. 下载一次运行的八件完整 ZIP。可通过工作台只读导入同一完整 ZIP，无需逐件选择，不再执行测试。最近八次核验成功运行保存在当前服务内存，重启清除，不写入 V1 评价任务/数据库或个人材料。选择两次已核验运行进行并排对照；相同样例可逐候选查看，不同样例不作等价或统计优劣结论。

只支持原 [阶段 2 合成契约](../docs/P3_contract_driven_stage2.md)的三个固定仓库样例，不支持任意未知 API 或用户自定义真实业务资料。所有工作台运行仍是 NO_NETWORK_SIMULATION，真实网络请求 NOT_MEASURED、总体判定 null、签署 pending、来源与批准未认证；无任何 Web 真实 HTTP 执行入口。原 V1 一键教学加载、任务和独立评价照常；已生成的阶段 3 自有回环 HTTP 工件仍走下方独立“契约证据复核”只读入口。阶段 3 R1 独立安全实跑复验仍 NOT_REPERFORMED，不因本功能通过而改变。

## 本机 HTTP 授权工作台（阶段 3 · A 交互原型）

契约工作台内的链接和左侧“测试工作台”分组可进入“阶段 3 · 授权原型”（#stage3-preview）。这是支持两种视觉风格的纯 Web 交互原型，状态始终标注 PREVIEW_ONLY。仅选择图书馆正常成员读取教学正向案例；显示拟议自有本机范围、GET 只读、1 次预算上限，同时明确未创建真实会话、未分配端口和有效期、未生成实际审批摘要。原型没有真实审批值，不能将其复制至 CLI 或作为真实授权。点击“生成范围预览”后需本人勾选核对，再点击“记录本页核对（仅原型）”；结果只为当前页面内存的核对状态，重新生成、清空或刷新即失效，不保存数据库或凭据，不产生审批/证据文件，不测量实际 HTTP 请求、无总评或人工签署。

真实执行按钮禁用且未绑定任何调度逻辑；不新增后端路由，不调用模型，不提供自定义目标/凭据。实际阶段 3 仍与 Web 隔离，继续沿用独立 CLI 的人工审批与执行。原型的证据入口只导航到同页既有只读核验，不以本页核对代替真实审批。2026-12-27 B 独立静态设计审查已通过（PREVIEW_DESIGN_REVIEW_PASS）；2026-12-27 时 A/B 仍为未合并候选；2026-12-28 集成版已将原型代码与这些受限能力纳入同一代码树，发布状态以实际 main 提交为准。C 执行接入尚未实现（BLOCKED_NOT_IMPLEMENTED），仅在获准环境与独立安全验收完成后另行考虑，当前按钮保持禁用；已有独立实跑复验仍 NOT_REPERFORMED。阶段 2 实际离线工作台和原只读接口仍可独立使用。

## 契约证据复核（阶段 2 与阶段 3）

启动本地服务，在“契约证据复核”选择同次运行的 report.json、manifest.json、events.jsonl、contract_input_binding.json 和当次四份精确原件（OpenAPI、独立 Oracle、Fixture、合成审批 JSON），再点击“核对八份原件”。生成运行的命令和边界见 [阶段 2 契约说明](../docs/P3_contract_driven_stage2.md)。不接受浏览器提交的自述结论、运行目录路径或真实 HTTP 类型。

服务端在独立临时目录使用与 contract-check 相同的源绑定核验函数，并对同份三件套采用统一 V2 事件核验器；另核对可留存的响应投影与已绑定 Oracle。核验失败不显示结果、不登记任务。分开展示未批准候选、批准未执行、真实请求未测量、预算和事件计数、模拟 PASS/FAIL/INCONCLUSIVE；结论链不足时显示 NOT_CHECKABLE。模拟结论不是实际网络执行，原件真实性、实际授权和人工签署未核实，总体结论始终为空。仅保留页面临时结果，不写入 SQLite 或 V1 任务、模型和历史证据。真实 HTTP 使用独立显式类型与核验器，不自动解释为模拟 V2。

**阶段 3：本机真实 HTTP 靶场（正式证据 v2）。** 在同一复核入口显式切换为“阶段 3 · 本机真实 HTTP 靶场”。也可从工作台点击“阶段 3 · 只读证据复核”直接切换。CLI 在完整 JSON 后会将本次审批摘要单独显示；必须本人审阅范围并确认，旧摘要不能复用。网页不会执行 CLI 或建立真实 HTTP 会话。选择从 [阶段 3 本机回环实验](../docs/P3_contract_live_lab_stage3.md) 生成的**同一个正式 v2 运行目录**的 11 份文件（旧开发 v1 证据明确拒绝），可一次选齐：openapi.json、oracle.json、scope.json、service_declaration.json、approval.json、events.jsonl、client_observations.json、server_witness.json、host_diagnostics.json、report.json、manifest.json。或者分别选取。服务端仅在临时目录复制并调用与 contract-live-check 相同的 verify_live_run 核验器，从独立源输入、控制器账本、客户端观测、Handler 见证及诊断重新导出报告并核对原件哈希，绝不向归档地址发送请求。与 V2 模拟结果、V1 历史任务分开呈现；展示实际授权尝试、连接、首发、完整送入 socket、响应、关联、Handler 请求、独立记录的实际应用入口次数和保留见证条数，以及逐候选预期、实际观测状态、已审核字段投影、证据摘要和见证状态。完整发送不等于业务处理；主机入口计数独立于见证条数，但不证明成功处理或响应送达。见证缺失时可关联处理数未知，不能从零见证推出零应用入口；未批准项不计作失败；不完整/见证不确定的有效归档结论保持 INCONCLUSIVE，缺失或不匹配原件拒绝展示。OS 独立发送证明未测，真实外部授权与来源真实性未认证，总评 null、人工签署 pending。

阶段 3 既有开发运行的实际原件尚未入公开 Git 树，浏览器只复核用户已合法取得的完整同次原件；没有材料或访问授权时不显示为成功。详见[归档与交付限制](../docs/P3_contract_live_lab_stage3.md#原件归档与交付限制2026-12-27)。

实际回环 Web 专项（需本地 Web Python 环境，单独执行，不纳入禁止网络的离线发现）：

~~~powershell
$env:PYTHONPATH='src'
$env:PYTHONDONTWRITEBYTECODE='1'
python -B -m unittest labs.contract_http_lab.test_product_live_web -v
~~~

它只通过明确选定范围的自有回环夹具生成测试证据，然后对 Web 适配器执行只读复核，不向其他服务或公网发请求。

## 平台构成

- [index.html](index.html)内嵌历史证据与展示逻辑。文件版可从本地选择离线证据、回放及导出。
- [local_app.py](local_app.py)提供本机回环服务，[task_registry.py](task_registry.py)管理 SQLite 任务及材料。
- [analysis_contract.py](analysis_contract.py)约束分析输入与输出，[model_clients.py](model_clients.py)包含 Mock 与单模型适配器，[model_storage.py](model_storage.py)负责本机设置及凭据。参考地址只作登记，服务无目标执行入口。

Mock 仅供接口与功能验证，不作为真实模型效果或业务收益依据。真实模型为可选辅助解释，不属于核心业务链；其连接及结论须以对应运行记录为依据。

## 离线材料与服务端核验

单文件页面可直接浏览。导入评价必须对应当前运行 ID 和离线来源，逐一匹配 report.json、manifest.json、events.jsonl 的文件名、字节数与 SHA-256。拒绝缺件、重复、总评、签核和认证声明。规则包要求 CONSISTENT_READS，三项规则按 DENY、BUDGET、REVOKE 顺序齐备，版本一致，汇总与逐规则相符。替换评价失败后清空该导入批次的旧规则，登记任务的评价不能在浏览页面替换。

依据 [评价契约](../docs/P3_minimal_evaluator.md)，Web 将 p3-evaluation-v1 下显式的 1.x 主次版本作为只读兼容范围（次版本为 0 或不带前导零的一至三位数）。这是浏览器读取策略。跨主版本、缺失或残缺版本均提示原因并拒绝关联。1.x 中未经复算的记录只表示材料自述。普通 JSON 在 reported_rule_evaluation 保留所报状态，evaluation_trust 为 UNVERIFIED_CLAIM，recorded_rule_evaluation 为空。普通 HTML 同步标明限制。未绑定任务的导入规则不提交给分析服务。

任务详情、预览、恢复与任务下载仍要求本机服务根据登记原件重新核验，过程规则（`p3-evaluation-v1` / `p3-evaluation-bundle-v1`）必须与当前核心评价器实际版本、工件、引用、观察和限制一致；六项教师业务验收情境（`p3-scenario-acceptance-v1` / `p3-scenario-acceptance-bundle-v1`，`P3-R01` 至 `P3-R06`）由服务端直接调用核心 `security_core.scenario_acceptance.evaluate_scenarios` 基于锁定原件及可选登记外部业务依据独立生成，与三项过程规则分别管理、分别展示并同步输出到任务 JSON 与 HTML 报告。离线过程规则导入入口不接受六项业务验收契约文件。内部一致性不能证明真实来源、批准或验收；任务 `COMPLETED` 不能推导业务验收全部通过；`overall_verdict` 恒为空、`human_signoff` 恒为 `pending`。旧分析缺少绑定或缺少业务评价快照时保留原库并按兼容策略隐藏无依据正文。请保留仓库中 src、web 与 evidence 的相对布局。

## 本地验证与 CI

从仓库根目录使用 Python 3.10 和仓库外的独立虚拟环境。核心与文档仅需要标准库。安装依赖需要软件源访问，运行验证仅使用离线夹具和回环服务。请保持归档原件的字节与 Git 一致，避免检出时自动转换换行。

```powershell
python -I -B tools/verify_offline.py core
python -I -B tools/verify_offline.py links
python -m pip install -r web/requirements.txt
python -I -B tools/verify_offline.py web
npm install --prefix ../p3-browser-deps --no-save --no-package-lock --ignore-scripts playwright-core@1.65.2
$env:PLAYWRIGHT_CORE = (Resolve-Path ../p3-browser-deps/node_modules/playwright-core).Path
python -I -B tools/verify_offline.py browser
```

浏览器组另需 Node 22 和已安装的 Chrome。优先使用 `CHROME_PATH`，其次自动探测 `PATH` 与 Windows/macOS/Linux 标准安装位置。PLAYWRIGHT_CORE 可覆盖本地模块位置。统一入口将 `STA_PYTHON`（兼容旧 `P3_PYTHON`）设为当前解释器。环境变量统一使用新前缀 `STA_*`，旧 `P3_*` 仅作兼容回退；新旧并存且冲突时保守拒绝，不扩大权限。所有依赖就绪后执行 `python -I -B tools/verify_offline.py all`。缺套件、低于基线、重复、跳过、异常及缺少浏览器均以非零退出。单组成功只代表该组。

- 历史提交 `b6098b9` 当时正式发现为核心 763 项、Web 36 项（`verify_offline.py` 最低基线门禁仍设为 686 / 31 并校验关键测试组前缀）。Web 组强制 IR-07 双模式测试走 Python 路径，无需 Node。直接执行 `python -I -B -X utf8 web/ir07b/regression.py defects` 可定位原反例，baseline、normal、integration 同为子集。
- `node web/ir07b/exports.cjs integration` 使用进程内服务，normal、defects 分别检查正常和缺陷路径。live 复用下载断言，经 [本机驱动](ir07b/live.py) 两次运行正式 start_demo.py，使用临时用户目录、Mock 与随机回环端口。它复验六个场景（均核验三项过程规则与六项业务验收在详情、JSON 与 HTML 报告中的一致性及变更失效），不重复累计原判据，另核对错版评价附件的两种任务下载。独立运行 Node 时可用 `STA_PYTHON`（或旧 `P3_PYTHON`）指向虚拟环境解释器。
- `node web/ir07b/offline.cjs` 直接打开单文件 HTML，检查 20 个场景（原 17 项过程规则场景 + 3 项六情境契约边界拒收场景）及两种真实下载。上述脚本使用临时浏览器上下文，关闭时移除下载。
- `node web/ir07b/workbench.cjs` 使用独立临时状态与实际 localhost 启动入口，验证纯内存工作台的计划、明确确认、两次生成、完整 ZIP 下载和只读导入、复核对照及原页面入口；不执行真实目标测试。
- [阶段 3 A 原型浏览器验证](ir07b/stage3_preview.cjs)（运行 `node web/ir07b/stage3_preview.cjs`，也纳入统一 browser 组）先以静态文件、再以隔离临时本机证据浏览服务验证选择、范围预览、本人核对与撤回、清空/刷新失效、禁用真实执行、11 原件只读入口及窄屏布局。限制请求为普通查看服务的启动 GET，断言原型交互不发请求、不生成真实审批或证据；不启动真实 HTTP 靶场、不调用模型。
- 2026-12-26 正式工程基线 `a189126` 的受限课程交付普通回归实际发现核心 782 项、Web 50 项（Actions #72 三组成功）；后续 `cac95cd` 仅补 README，不把既往运行冒称新版本复验；原有最小发现门禁 686/31 不降低，并将新增契约核心、契约 Web 复核、教学一键加载和契约工作台测试组列为必需发现组。2026-12-27 候选普通 Web 组发现 60 项（旧 50 + 新 10），另独立进行了原型 21 项浏览器交互检查。最低测试数用于发现完整性保护，不是安全得分或独立实跑结论。阶段 3 R1 整改后独立安全实跑仍为 NOT_REPERFORMED，详情见[课程交付限制](../docs/P3_contract_live_lab_stage3.md#课程交付与独立复验状态2026-12-26)。
- 2026-12-28 受限 Web 集成树实际验证：守护 Web 组发现 60/60 项通过；完整 browser 组正常通过，含既有 normal/defects/integration/普通本机查看器、20 个离线单文件场景、阶段 2 两次合成内存运行及 ZIP 导入/对照、阶段 3 原型静态 10 项 + 独立本地查看器 11 项。Chrome 159.0.8154.113；使用新的临时状态与 Mock，不调用真实模型、不启动或执行真实 HTTP 靶场，测试服务退出并释放端口。核心组及真实回环专项本次未运行，不能把既有统计冒称本次结果。该历史版本的实际截图保留：[白色工作台](assets/workbench-white.png)、[阶段 2 离线证据](assets/workbench-evidence.png)、[阶段 3 原型](assets/stage3-preview.png)。
- 2026-12-29 视觉候选普通回归（Chrome 本地文件、无后端）：15/15 个原入口实际导航、七组导航、两种密度和主题、侧栏折叠／展开、900px 下六个主要入口高亮（6/6）、390px 窄屏无新增水平溢出、阶段 3 三项限制状态及执行按钮禁用均通过；页面错误 0、非本地文件请求 0。独立 Chrome 本地文件复验 41/41，通过 320px 至 1440px 七种屏幕宽度、主题、密度、折叠、三项限制状态和既有导航等检查，0 HTTP(S) 请求、0 JavaScript 运行错误。此轮只复核展示层，不重跑核心、Web 业务套件、真实 HTTP、真实模型或独立安全实跑，不将历史 60/60、782 或完整 browser 组冒称本轮结果。全部六张截图均为最终视觉候选实拍，详见[视觉界面与导航](#视觉界面与导航)。
- [GitHub Actions 配置](../.github/workflows/ci_runner.yml) 分开运行核心与链接、Web、浏览器。仅在 GitHub 已启用 Actions、有可用运行器且发生匹配事件时执行。Gitee 镜像或本地仓库可运行同一入口，GitHub 配置不能证明 Gitee 已执行。
