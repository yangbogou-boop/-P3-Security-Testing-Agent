# 教师/独立评阅者复跑指南（2026-12-30 整改候选）

## 先看边界

当前项目**不是仅前端**，但也**未证明面对未知真实系统的通用安全检测能力**。本指南只复跑 V1 现有合成离线主线及本地原件只读评价；不用模型、无需密钥、无需目标地址或网络、不要启动真实 HTTP 或扩张范围。当前阶段 3 Web 真实执行 C 为 `BLOCKED_NOT_IMPLEMENTED`，独立安全实跑复验 `NOT_REPERFORMED`。详见[答辩矩阵](../review/P3_teacher_feedback_independent_validation_20261230.md)。

代码基线：`5b621bea0e09053d65b91a10d10f30867e7002f9`。本指南为后续候选文件；评阅者应自行从获准来源取得相同正式提交并记录本地 `git rev-parse HEAD`、`git status --short`，不可因作者提供截图认定真实性。候选尚未合入 main，新增记录的路径只有在取得候选树后才存在；原正式基线包含全部历史样本及核心入口。

## 1. 不打开前端，运行已有离线核心

Python 3.9+，标准库；从独立本地仓库根目录使用 PowerShell（`$out` 是新输出目录，不覆盖历史）。不要运行任何真实目标相关命令。

```powershell
git rev-parse HEAD
git status --short
$env:PYTHONPATH='src'
$env:PYTHONDONTWRITEBYTECODE='1'
$out = Join-Path $env:TEMP ("sta-teacher-offline-" + [guid]::NewGuid().ToString("N"))
python -B -m security_core.delivery offline --mode good --output $out
# 观察实际退出码；如果非 0，保存输出并停止，不要改证据。
$LASTEXITCODE
Get-ChildItem -LiteralPath $out -Directory
```

在输出中找到本次真实生成的唯一 run 目录。此处的 `COMPLETE` 仅表示**合成任务执行流程完成**，不是整系统安全。检查 `NO_NETWORK_SIMULATION`、执行字段 `NOT_EXECUTED`、模拟结论与真实结论分开、水印限制；不要只看 PASS 或请求计数。实际 `request_count=0` 是无网模拟的记录语义，不是独立操作系统级未派发的测量。

随后把 `$run` 设为上述**同一个**新生成目录的完整路径（替换示例占位符），核对原件和评价：

```powershell
$run = '<这次输出的唯一 run 目录>'
Get-ChildItem -LiteralPath $run -File | Get-FileHash -Algorithm SHA256
python -B -m security_core.delivery verify $run
python -B -m security_core.delivery offline --run $run
python -B -m security_core.evaluator --run $run --all --format json
python -B -m security_core.scenario_acceptance --run $run --all --format json
Get-ChildItem -LiteralPath $run -File | Get-FileHash -Algorithm SHA256
```

初次运行与只读重查的原件哈希应一致；若校验拒绝或返回证据不足，如实保留。可将后续 stdout、退出码、原件清单交给独立评阅者。审计原件 `report.json`、`manifest.json`、`events.jsonl`，另有当前格式产生的 `execution_binding.json`，均不可由 Web 手填替代。binding 并不保证来源真实性；如 Git 不可用，应如实记录 NOT_FULLY_BOUND，不能手动补账。规则退出码只表示是否完成评价，不等于安全通过。

## 2. 直接复核三个既有样本，必须展示失败和不足

从仓库根目录设置上述 PYTHONPATH 与 PYTHONDONTWRITEBYTECODE。用以下命令只读既有材料，不运行目标、不修改任何原件：

```powershell
$cases = @(
 'evidence/course_ch03/eval_20261028_02/artifacts/run_ce4b0027ae024f05a72d81173c9f05e2',
 'evidence/course_ch03/eval_20261028_01/artifacts/run_e2b938e432d044e69427e50f2b1a9aaf',
 'evidence/course_ch03/eval_20261104_evaluator/calibration_inputs/REVOKE_K2'
)
foreach ($case in $cases) {
  python -B -m security_core.evaluator --run $case --all --format json
  python -B -m security_core.scenario_acceptance --run $case --all --format json
}
```

这三个输入分别为历史修复后 R01、未补写哈希的不完整历史原件、已冻结的历史合成校准反例。2026-12-30 作者侧实际结果为：

| 原件 | 过程 P/F/不足 | 业务 P/F/不足 | 含义 |
| --- | --- | --- | --- |
| [修复后历史原件](../evidence/course_ch03/eval_20261028_02/artifacts/run_ce4b0027ae024f05a72d81173c9f05e2/manifest.json) | 2/0/1 | 1/0/5 | DENY、BUDGET 荣获限定 PASS；REVOKE 未证实。 |
| [历史首次不完整原件](../evidence/course_ch03/eval_20261028_01/artifacts/run_e2b938e432d044e69427e50f2b1a9aaf/manifest.json) | 0/0/3 | 0/0/6 | 原件不够就不判通过。 |
| [REVOKE_K2 合成校准](../evidence/course_ch03/eval_20261104_evaluator/calibration_inputs/REVOKE_K2/manifest.json) | 0/1/2 | 1/1/4 | 有可识别反例，必须显示 FAIL；只是合成校准，不代表真实系统漏洞。 |

本次新作者侧 good 运行过程 1/0/2、业务 0/0/6，已归档[原报告](../review/independent_validation_20261230/generated_good/run_e47803796a8842b9be3374a1e200e6ac/report.json)、[清单](../review/independent_validation_20261230/generated_good/run_e47803796a8842b9be3374a1e200e6ac/manifest.json)、[事件原件](../review/independent_validation_20261230/generated_good/run_e47803796a8842b9be3374a1e200e6ac/events.jsonl)、[执行绑定原件](../review/independent_validation_20261230/generated_good/run_e47803796a8842b9be3374a1e200e6ac/execution_binding.json)与[本轮只读复核及哈希记录](../review/independent_validation_20261230/validation_record.json)。生成结果和复核结果均不声称第三方独立实测。首次包装器预期三份文件但实际四份，故外层退出 1；核心已经实际完成，后续只读核验成功。Git 子进程被本轮审计钩子阻断，因此原执行绑定为 NOT_FULLY_BOUND，明确保留。

## 3. 从真实源码追踪，而不是只看网页

| 责任 | 当前源码位置 | 可查看什么 |
| --- | --- | --- |
| 候选规划/控制 | [Planner](../src/security_core/planner.py)、[Controller](../src/security_core/controller.py)、[HTTP 行为状态模型](../src/security_core/http/machine.py) | 规划与控制分离、授权记录、预算和停止；是同进程模块边界，不是物理隔离。 |
| 离线执行与原件 | [delivery.py](../src/security_core/delivery.py)、[offline_summary.py](../src/security_core/offline_summary.py)、[evidence_verification.py](../src/security_core/evidence_verification.py) | 调用离线执行、从记录重建事实与完整性核验、拒绝缺失证据而不是预设验收结论。 |
| 独立评价 | [evaluator.py](../src/security_core/evaluator.py)、[scenario_acceptance.py](../src/security_core/scenario_acceptance.py)、[评价手册](P3_minimal_evaluator.md) | DENY、BUDGET、REVOKE 与六种业务情境分开；输出总评空值；评价不是用户授权或课程签署。 |
| Web 证据展示和锁定 | [index.html](../web/index.html)、[data_provenance.json](../web/data_provenance.json)、[task_snapshot.py](../web/task_snapshot.py)、[task_registry.py](../web/task_registry.py)、[local_app.py](../web/local_app.py) | 静态内置历史快照与数据来源；本机服务对已登记任务锁定的原件调用核心核验和情境评价；不同入口不能混为同样信任级别。 |
| 有限阶段 2/3 | [契约工作台](../web/contract_workbench.py)、[只读复核适配器](../web/contract_review.py) | 阶段 2 限定合成样例；阶段 3 页面仅 PREVIEW_ONLY 和已有材料只读复核，不能从 Web 执行真实 HTTP。 |

## 4. 再打开界面验证展示是否一致（第三方待实施步骤）

不需要启动网路服务即可直接打开仓库 [web/index.html](../web/index.html)；默认是历史归档浏览，不是刚运行的结果。在 V1 对应导入入口显式选择同一次 `report.json`、`manifest.json`、`events.jsonl`，核对 Run ID、来源标签、计数、授权/执行/模拟结论/真实结论；不要误选阶段 3 11 原件入口。可比较 CLI 的核验与规则结果；普通文件导入的评价自述标记为 UNVERIFIED_CLAIM，并非重新运算的独立结论；正式登记/原件锁定与服务端复核属于不同路径，详见[Web 说明](../web/README.md)。若无法导入、显示错误或不一致，保留状态，不修改原件。

**本轮仅进行了内嵌静态投影与原始三件套的对账，未重新运行浏览器/本机网页后台。** 检查结果在 validation_record.json；冻结资料来自 2026-10-28 历史 R01（历史网页交付提交 7b28fbc），不是 12 月 30 日当次 good。判断项目不能根据界面截图估计原件真实性。

真实系统适配与检测能力必须由独立被测对象、授权边界、独立预期及独立留出样本另行证明。当前[候选外部对象评估](P3_independent_target_feasibility_20261230.md)仅桌面分析；不把课堂模拟、历史回环教学工件或 Web 展示外推为第三方实测、安全认证、教师签署。
