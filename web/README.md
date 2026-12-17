# P3 Agent Demo · 本地证据浏览与辅助分析

本目录为 P3 的**离线证据管理与展示组件**，不属于核心离线执行链路；核心离线模拟与独立评价不依赖本平台或任何 LLM 服务。AI 辅助解释为**可选接口**，Mock 输出仅供接口与功能验证，不作为真实模型效果或业务收益依据。

## 启动

双击 **Start-P3-Demo.cmd**，等待浏览器打开 http://127.0.0.1:8765/。在启动窗口按 Ctrl+C 停止。服务只监听 127.0.0.1。

也可用 PowerShell 从本目录启动。仅在首次缺少虚拟环境时运行第一行，安装步骤从官方 PyPI 获取依赖。

```powershell
python .\start_demo.py --setup
.\.venv\Scripts\python.exe .\start_demo.py
```

可加 --port 指定端口。直接双击 index.html 可离线查看、导入、回放和导出，AI 区域会显示后端未连接。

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

内置证据来自冻结的历史快照。[data_provenance.json](data_provenance.json)记录版本与指纹，文件路径相对于 [P3 仓库根](../README.md)。

## 评价对象与任务

启动本地服务后，从“评价对象”新建软件、网站、API 或教学模拟对象。参考地址只作为纯文本保存。可按名称、版本及类型查询，归档保留任务及材料。

“新建评价任务”可添加功能需求、OpenAPI、验收规范、已有报告、授权材料及独立评价。材料以原始字节副本保存，仅提供下载，不解析或执行其中的指令。常规必需材料为功能需求、验收规范及已有报告或关联运行，API 和接口范围另需 OpenAPI。授权材料的存在不证明授权有效。缺少材料可在任务详情补充。单文件上限 8 MiB，任务合计 24 MiB。

已核对的历史离线运行只可关联本地教学模拟对象。关联比对归档三件套的字节指纹及 Run ID，一条运行固定到首次关联对象和版本。无法证明身份的材料仍可作为用户提供的附件，页面不会把它当作已匹配的运行结果。独立评价只在核对所属运行后进入原规则视图。

SQLite 位于本机用户数据目录 %LOCALAPPDATA%/P3-Agent-Web，与 Windows DPAPI 凭据文件分开。整合版使用独立的本机状态目录，首次启动使用 Mock 默认设置。重启可恢复对象、任务、材料、独立评价来源、分析结果和任务状态历史。归档不删除附件或原始证据。材料齐备仅表示已达到输入要求。当前 AI 分析沿用已关联 P3 运行的脱敏数据契约，不分析任意材料正文。没有关联运行的任务可进行材料整理和人工复核。任务完成仅代表已取得本次证据分析结果。

“任务历史”可查看状态、材料和模型结果，并导出带对象、版本、任务 ID、范围和材料来源的 JSON 或 HTML。当前分析使用单套模型设置，任务结果写入槽位 A。DEMO-6B 双模型配置、同任务双模型运行及并排比较尚未实现。独立规则状态仍由原证据决定。

## 平台构成

- [index.html](index.html)内嵌历史证据与展示逻辑。文件版可从本地选择离线证据、回放及导出。
- [local_app.py](local_app.py)提供本机回环服务，[task_registry.py](task_registry.py)管理 SQLite 任务及材料。
- [analysis_contract.py](analysis_contract.py)约束分析输入与输出，[model_clients.py](model_clients.py)包含 Mock 与单模型适配器，[model_storage.py](model_storage.py)负责本机设置及凭据。参考地址只作登记，服务无目标执行入口。

Mock 仅供接口与功能验证，不作为真实模型效果或业务收益依据。真实模型为可选辅助解释，不属于核心业务链；其连接及结论须以对应运行记录为依据。

## 本地验证

在本目录安装依赖后可执行以下集成测试。测试使用临时 SQLite 和冻结离线快照，真实模型调用由测试拦截。

~~~powershell
$env:PYTHONPATH = '.'
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
~~~

## 任务证据绑定与离线回归

请保留仓库相对布局。服务使用同级 src/p3_core 中的统一核验与独立评价，以及 evidence 中已登记的内置原件。直接打开 HTML 仍能离线浏览。任务分析、恢复与导出需要本机服务。运行内部一致不代表来源认证、批准或验收通过。旧分析缺少绑定或材料变化时保留原库记录并隐藏无依据正文，需重新登记缺少材料版本的任务。

在仓库根目录使用安装了 web/requirements.txt 的 Python，分别运行下列入口。浏览器测试需要 Node、playwright-core 及 Chrome，可通过 P3_PYTHON、PLAYWRIGHT_CORE 和 CHROME_PATH 指定本机位置。生产服务无需 Node。

```powershell
$env:PYTHONPATH = 'web'
python -B -X utf8 -m unittest discover -s web/tests -v
foreach ($group in 'normal','defects','integration') {
    node web/ir07b/exports.cjs $group
}
```

Python 正式发现共 24 项。需要单独定位时可运行 `python -I -B -X utf8 web/ir07b/regression.py defects`，也可选择 baseline、normal 或 integration。这些子集不重复计入正式总数。浏览器三组另计，integration 通过进程内桥接验证恢复和材料失效。
