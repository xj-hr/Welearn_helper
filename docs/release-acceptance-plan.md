# Welearn Helper 发布前验收方案（V2 阶段 3/4）

更新：2026-12-17
适用基线：`792c9477b88d42664383a60613e8d6b7e59d710d`（D60+D61+Py3.9 测试导入修复；最终候选已按此重建冻结）
关联文档：[windows-acceptance-checklist.md](windows-acceptance-checklist.md) · [windows-acceptance-record-2026-12-17.md](windows-acceptance-record-2026-12-17.md) · [user-test-script.md](user-test-script.md) · [user-test-record-template.md](templates/user-test-record-template.md) · [defects.md](defects.md) · [ui-threat-model.md](ui-threat-model.md) · [ui-perf-baseline.md](ui-perf-baseline.md)

## 1. 当前基线（已确认事实）

| 项 | 当前值 | 状态 |
|---|---|---|
| 代码基线 | `792c9477b88d42664383a60613e8d6b7e59d710d`（D60+D61+CI 修复） | 已提交并推送 fork/main；最终候选按此重建 |
| 自动化测试 | 本地 331 项通过，1 项跳过；Python 3.9 语法检查 0 错误；GitHub CI run `49852511093`：ui success、test（Py3.9）success；前一 run `49849257231` 的 Py3.9 测试导入失败已修复 | 本地 + CI 均通过 |
| 根目录 exe | 54,539,015 字节（D61 最终代码构建），SHA256 `08FBF9A734138D5522E7F19D2875A4FF0CC391975A0018EE51A4FBC213A6325D` | 仅开发预检；release 候选为准 |
| release 最终候选 exe | `release/WelearnHelper-GUI-0.4.0-win64/WelearnHelper-GUI.exe`，54,539,037 字节，2026-12-17 00:57:15，SHA256 `92ef7c1815e5e254faaf3fb682cf4e6922e6d964f119b34475702c1234e16adb` | 按 `792c947` 重建（含 D60/D61/CI 修复）；元数据/归档/哈希一致；SOURCE/CHANGELOG 已同步；zip 54,182,481 字节 SHA256 `810106594c56ce1c22ba00dccc1c1e9190fc53e34706401eac64f874b72057a5` |
| 签名 | 无证书，产物 `NotSigned` | 未解决；需证书或书面风险接受 |
| 干净 Windows 复验 | 非干净 Win11；本机 150% + Qt 模拟 100%/125%、UIA/配置恢复/诊断脱敏/双开启动等补充项通过；WindowsSandbox 不存在，干净 Windows 与 Windows 10 未执行 | 未通过/阻塞 |
| Windows 人工验收 | 2026-12-17 记录：D60/D61 已提交并在最终候选 UIA 复验；补充验收 C3/C7/C8/D5/D8/D9/A5/E3 通过；真实任务/干净 Windows/真实三档 DPI/Narrator 语音未执行 | **Go/No-Go 未通过（阻塞）** |
| 目标用户测试 | 尚未开展 | 未执行 |

> 关键前提：最终候选已按 `792c947` 重建并冻结；后续若再改代码，必须重新重建候选包并更新 exe/zip/SHA256 与 SOURCE 提交。正式验收与用户测试只能针对同一冻结候选 exe 完成剩余项。

## 2. 角色与职责

| 角色 | 职责 |
|---|---|
| 发布负责人 | 冻结候选包、核对哈希、组织验收、维护缺陷清单、签发 Go/No-Go |
| Windows 验收执行人 | 按 `windows-acceptance-checklist.md` 在干净 Windows 10/11 x64 环境执行并留存证据 |
| 用户测试主持/记录 | 按 `user-test-script.md` 邀请 3–5 名目标学生，记录任务结果与匿名观察记录 |
| 开发/修复人 | 复现缺陷、修复、补回归测试、给出修复证据并触发复验 |
| 风险接受人 | 对未关闭 P2、未签名发布等例外做书面接受（默认由发布负责人/项目负责人） |

## 3. 验收流程（按顺序）

1. **候选冻结**：从目标提交重建 release 候选包；记录提交号、exe 字节数、SHA256、ZIP 哈希、签名状态；归档自动化测试输出（`compileall` + 317 项 unittest + CI UI job 结果）。
2. **自动化门禁复核**：确认测试通过、构建脚本无解析错误、归档含 `app.ico`/`qwindows.dll`/`tls-client-64.dll`、启动日志含版本与 `frozen=True`。
3. **Windows 人工验收**：在干净 Windows 10/11 x64 按 `windows-acceptance-checklist.md` 执行安装启动、主流程、UIA/Narrator、DPI、故障、双实例、退出清理；每项记录 Pass/Fail/Blocked + 证据路径。
4. **用户测试**：3–5 名目标学生按 `user-test-script.md` 完成任务 T1–T8；匿名记录写入模板；敏感信息不录音/不截屏密码。
5. **缺陷分级与回归**：按第 4 节定级；P0/P1 立即修复并重跑相关自动化 + 人工项；修复后**重新冻结候选包并更新哈希**，不得用旧包继续验收。
6. **Go/No-Go 评审**：按第 5 节门禁逐项勾选；通过后执行签名/打 tag/发布；未通过则记录阻塞项与下次候选计划。

## 4. 缺陷分级（发布口径）

| 级别 | 定义 | 示例 | 发布处置 |
|---|---|---|---|
| P0 阻断 | 无法启动、崩溃、数据损坏、密码/凭据泄露、错误提交/无法停止导致真实损失、核心流程完全不可用 | exe 启动即崩溃；密码出现在日志/配置/诊断复制；停止按钮失效导致任务无法中止；配置文件被清空 | 必须修复并复验；0 个开放才可 Go |
| P1 严重 | 核心任务无法完成或结果错误，但存在有限绕过；关键信息误导 | 无法刷新课程；错误率统计错误；锁定后密码明文；已执行章节仍可重复选择；任务结束后历史不更新 | 必须修复并复验；0 个开放才可 Go |
| P2 一般 | 次要功能异常、需要额外操作、局部布局/可读性问题、文档误导 | 设置页链接过期；单页需额外滚动；错误提示不够具体；非核心按钮禁用态不明显 | 修复，或由风险接受人书面接受并注明期限；发布记录列明 |
| P3 轻微 | 外观/文案/低频体验问题，不影响完成核心任务 | 文案风格不统一、边缘对齐、低频提示语 | 可进入后续迭代；记录到 `docs/defects.md` |

缺陷编号沿用 `docs/defects.md`（D 编号追加，不复用）；每条必须含：现象、复现步骤、影响、级别、环境/exe 哈希、证据、责任人与状态。

## 5. Go/No-Go 发布门禁

| 门禁项 | Go 条件 | 当前状态 |
|---|---|---|
| 自动化 | `compileall` 通过、全量 unittest 通过（当前 331 项，1 跳过）、CI UI job 通过 | 本地通过；CI run `49852511093`：ui success、test success |
| 候选包一致性 | 验收对象与待发布 exe 为同一 SHA256；版本号取自 `core/version.py` | Pass：候选按 `792c947` 重建，exe/zip/SHA256/归档/版本资源一致 |
| 缺陷 | P0=0、P1=0；P2=0 或全部有书面风险接受 | D60/D61 均已确认修复并提交（`a571115`/`792c947`）；无已知开放 P0/P1/P2 |
| Windows 人工验收 | UIA/Narrator、DPI 100%/125%/150%、干净 Windows 10/11 x64 清单全部 Pass 或有书面接受；无 P0/P1 | **未通过（阻塞）**：本机 UIA + 150% + Qt 100/125% + 部分 D 项通过；干净 Windows、真实三档 DPI、Narrator 语音、真实任务未执行 |
| 用户测试 | 3–5 名目标学生完成核心任务 T2/T3/T4/T7，至少 80% 参与者无帮助完成；关键事故=0；无 P0/P1 新发现 | **未执行** |
| 签名 | 公共发布需有效签名（`Valid`）；无证书时必须书面风险接受并在发布说明标注 `NotSigned` | **未解决（无证书）** |
| 隐私/凭据 | 日志、配置、诊断复制、用户测试材料不含真实密码；记录已匿名化 | D4 虚拟输入日志无密码、D5 诊断复制脱敏通过；真实任务与用户测试材料待验 |
| 文档与回滚 | README/CHANGELOG/缺陷清单/验收记录归档；保留上一版 release 包与 ZIP 哈希用于回滚 | 验收文档与最终候选归档已补齐；回滚包哈希待发布评审记录 |

## 6. 证据归档清单

- 候选包：exe、ZIP、SHA256 文件、版本资源输出、`pyi-archive-viewer` 归档命中项、offscreen 启动日志摘要。
- 自动化：`python3 -m compileall -q ui ui_sidecar.py core` 与 `python3 -m unittest discover -s tests -t .` 输出；CI UI job 日志链接。
- Windows 清单：逐项截图/录屏（避开密码与个人信息）、Inspect.exe/辅助功能树导出、各 DPI 截图、事件日志/进程残留检查记录；清单签字表。
- 用户测试：匿名参与者记录模板、任务计时/成功率汇总、关键事件与引述、问卷统计（不保存真实姓名/学号/密码）。
- 缺陷：新增 D 编号、修复提交、回归证据、风险接受单。
- 决策：Go/No-Go 评审记录（日期、参与人、结论、例外项与到期日、发布版本/tag）。

## 7. 当前阻塞与下一步

1. 最终候选已按 `792c947` 重建并冻结，CI 已通过；剩余仅外部项：在干净 Windows、真实三档 DPI、授权测试账号与 3–5 名用户环境完成清单与用户测试，最后处理签名。
2. 在干净 Windows 10/11 x64 上执行 `windows-acceptance-checklist.md` 未完成项（真实任务 B/D、真实 100%/125% DPI、Narrator/Inspect 人工项、退出/故障）。
3. 招募 3–5 名目标学生执行 `user-test-script.md` 并归档模板。
4. 处理验收发现的 P0/P1/P2，必要时重新冻结候选包并复验。
5. 解决签名证书或完成风险接受后，按发布流程打 tag 并同步 `fork/main`。
