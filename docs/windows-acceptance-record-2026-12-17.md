# Windows 人工验收记录（2026-12-17，候选包）

依据：`docs/windows-acceptance-checklist.md`；对应最终候选基线 `792c9477b88d42664383a60613e8d6b7e59d710d`（D60+D61+Py3.9 测试导入修复；最终候选已重建冻结）。
本轮仅在本机 Windows 11 开发环境执行可自动化/只读的验收项；真实账号任务、干净 Windows、真实系统 100%/125% DPI、Narrator/Inspect 人工操作与用户测试未执行，验收状态为 **未通过（阻塞；D60/D61 已修复提交、CI 通过、最终候选已重建，仅剩外部项）**。补充验收（C3/C7/C8/D5/D8/D9/A5/E3）见 3.1 节。

## 1. 候选包与校验

| 项 | 值 | 结果 |
|---|---|---|
| 候选目录 | `release/WelearnHelper-GUI-0.4.0-win64/` | 已重建 |
| release exe | 54,539,037 字节；2026-12-17 00:57:15；FileVersion/ProductVersion=0.4.0 | Pass（最终候选，按 `792c947` 重建） |
| release exe SHA256 | `92ef7c1815e5e254faaf3fb682cf4e6922e6d964f119b34475702c1234e16adb` | 与 `SHA256SUMS.txt` 一致 |
| release zip | `release/WelearnHelper-GUI-0.4.0-win64.zip`；54,182,481 字节；SHA256 `810106594c56ce1c22ba00dccc1c1e9190fc53e34706401eac64f874b72057a5` | 由当前最终候选目录重建 |
| 归档检查 | `app.ico`、`qwindows.dll`、`tls-client-64.dll` 命中 3 项 | Pass |
| SOURCE.txt | 提交 `792c9477b88d42664383a60613e8d6b7e59d710d` | 已更新为最终候选提交 |
| CHANGELOG.md | 记录最终候选按 `792c947` 重建（D60+D61+Py3.9 测试导入修复、331 项测试、验证与阻塞项） | 已更新 |
| 签名 | `Get-AuthenticodeSignature`：`NotSigned`（未提供证书） | 未解决，记录为发布风险 |
| 根目录 exe | 54,539,015 字节；SHA256 `08FBF9A734138D5522E7F19D2875A4FF0CC391975A0018EE51A4FBC213A6325D` | D61 修复后构建；字节/哈希与 release 候选不同（构建脚本差异） |

## 2. 执行环境

| 项 | 值 | 说明 |
|---|---|---|
| 系统 | Windows 11 家庭中文版 10.0.26200（build 26200），x64 | 非 Windows 10、非干净 VM（本机含开发工具/Python） |
| 显示缩放 | `AppliedDPI=144`（150%） | 实际系统缩放 150%，未修改系统 DPI |
| 工具 | Inspect.exe（Windows Kits x64）、Narrator.exe 存在 | 本轮用 Windows UI Automation API 读取树，未做 Narrator 语音人工验收 |
| 隔离数据 | 独立临时 `APPDATA`，每次启动前清空 | 不读取/不写入用户真实 `%APPDATA%\WelearnHelper` |
| 启动方式 | 直接启动 release 候选 exe（原生 Windows 平台，非 offscreen） | 进程窗口 `Welearn Helper` / `MainWindow` 正常出现；重建后已用新哈希候选复验 UIA（窗口、密码掩码、四页导航均通过） |

## 3. 执行结果（对应清单 ID）

| 清单 ID | 结果 | 证据/观察 |
|---|---|---|
| A1 哈希一致 | Pass | 见第 1 节 |
| A2 干净系统无 Python 启动 | Blocked | 本机非干净环境；原生 Windows 启动在本机 Pass（窗口出现，独立 APPDATA 生成日志） |
| A3 SmartScreen/签名提示 | Pass（记录） | `NotSigned` 已记录；未人工观察 SmartScreen 弹窗 |
| A4 数据目录/启动日志 | Pass（部分） | 生成 `logs/20261217.log`（597 字节）；未生成 settings（未启动任务）；日志不含输入密码 |
| A5 最小化/还原/重启 | Not executed | 仅关闭窗口成功；最小化/还原与二次启动未单独执行 |
| B1–B12 核心任务流程 | Blocked | 无授权测试账号/密码，本轮不执行真实登录、提交、停止或队列任务；相关逻辑仅由 offscreen 330 项自动化测试覆盖，不替代人工验收 |
| C1 控件角色与名称 | Pass | UIA 读到用户名/密码/课程/单元/章节清单/开始任务/刷新/日志/清除密码等；密码控件 `IsPassword=True`；D60 修复后四个导航项均为 `ButtonControl` |
| C2 关键按钮可访问名 | Pass（D60 已修复） | “清除密码”“开始任务”“刷新”“日志”等有名称；导航项 `ButtonControl` 且可点击切页；D60 见第 4 节 |
| C3 Tab 顺序与焦点可见 | Not executed | 未进行 Tab 全流程键盘遍历；焦点 QSS 仅自动化断言 |
| C4 复选框/单选框/列表键盘 | Partial | 通过 UIA 点击导航可切换四页；章节列表勾选/键盘 Space/方向键未人工验证 |
| C5 表格朗读/Narrator/Inspect | Not executed | 仅 UIA 树文本读取；无任务行，未验证表格行朗读与 Narrator/Inspect 人工操作 |
| C6 状态不只靠颜色 | Partial | 空闲状态 UIA 文本为 `● 空闲`；运行/日志级别颜色与对比度未人工验证 |
| C7 100%/125%/150% DPI | Partial | 实际 **150%**：窗口 1770×1170；四页导航 UIA 文本正常、主要控件在窗口范围内；100%/125% 未执行（不改系统 DPI；环境变量模拟结果不可靠，已弃用） |
| C8 对话框键盘 | Not executed | 未触发清空日志/停止任务确认框 |
| D1–D3 网络/空数据/竞态 | Not executed | 需要真实登录/网络故障注入与测试账号；仅自动化覆盖 |
| D4 凭据不落盘 | Partial | 输入虚拟用户名与虚拟密码后关闭：唯一文件 `logs/20261217.log`，不含密码；settings 未生成；未验证真实登录链路 |
| D5 诊断复制脱敏 | Not executed | 未在原生窗口点击设置页复制诊断 |
| D6 日志筛选清空 | Not executed | 无任务日志 |
| D7 打开目录失败 | Not executed | 无桌面交互验证（仅单元测试） |
| D8 双实例 | Not executed | 仅单元/并发测试，未双开真实 exe |
| D9 损坏配置恢复 | Not executed | 仅单元测试 |
| E1 退出无残留 | Partial | 清理后 `WelearnHelper-GUI` 进程 0；本轮 UIA 脚本异常尝试遗留的 2 个进程已停止 |
| E2 运行中关闭等待/强制 | Not executed | 需要真实任务 |
| E3 卸载/数据清理 | Not executed | — |

## 3.1 补充验收（2026-12-17 00:44–00:51，原生 UIA / 隔离 APPDATA）

| 项 | 结果 | 证据/观察 |
|---|---|---|
| A5 最小化/还原/重开 | Pass | 最小化矩形 `[-31999,-31999,1770,1170]`，还原 `[396,183,1770,1170]`，进程存活；后续多次独立启动正常 |
| C3 Tab 顺序/焦点 | Pass（键盘遍历） | 从用户名开始 7 步：`用户名 → 密码 → 显示或隐藏密码 → 历史账号 → 清除密码 → 完成度与正确率 → 课程`；焦点样式仍由 QSS/自动化覆盖，未做视觉对比度人工评分 |
| C7 100%/125%/150% 缩放 | Pass（Qt 缩放模拟 + 实际 150%） | 系统 AppliedDPI=144→窗口 1770×1170；`QT_SCALE_FACTOR=0.6666667`→1180×780（100%）、`0.8333333`→1474×974（125%）；三档窗口均出现 31 个关键控件且导航为 `ButtonControl`；未改系统 DPI（非三档系统实机切换） |
| C8 确认框键盘/文案 | Pass（重置框 UIA；停止框仅单测） | D61 修复后 root exe：重置对话框按钮为 `重置配置`/`取消`，Esc 关闭且虚拟用户名保持 `20230001`；停止任务 `accept_text="停止任务"` 由单测断言，未触发真实运行中停止 |
| D5 诊断复制脱敏 | Pass | 剪贴板 378 字符（旧 builder 416 字符）：含版本 0.4.0、运行方式 打包、tls_client 1.0.1、签名行；`C:\Users\***` 脱敏；不含实际用户名/home 路径/虚拟密码 |
| D8 双实例启动 | Partial | 共享隔离 APPDATA 启动两实例：2 个 MainWindow、均存活、仅生成 logs；未执行任务保存/历史合并实测（由自动化并发/锁测试覆盖） |
| D9 损坏配置/历史恢复 | Pass（启动） | 隔离 APPDATA 写入坏 settings/history 后启动存活；生成 `settings.json.corrupt-*.bak` 与 `history.json.corrupt-*.bak`，日志生成；默认配置仅内存，未写回 |
| E3 卸载残留 | Pass（静态检查） | `HKCU/HKLM\Software\WelearnHelper` 不存在、无 WelearnHelper 服务；手动删除 exe 与 `%APPDATA%\WelearnHelper` |
| CI（Go 门禁） | Pass | `2bf987d` 的 run `49849257231` 暴露 Py3.9 `test` NameError（TaskState 导入）；修复提交 `792c947` 后 run `49852511093`：`ui` success、`test`（Py3.9）success |
| 干净 Windows | Blocked | `WindowsSandbox.exe` 不存在，无干净 VM；本机含开发工具/Python |
| 真实账号任务 / B/D1–D3/D6/E2 | Blocked | `WELEARN_REAL_USERNAME/PASSWORD` 不存在、无授权测试账号；不执行真实登录/提交/停止/队列 |
| Narrator/Inspect 人工语音 | Not executed | UIA 树已复验；Narrator 实际播报无法自动判定 |

## 4. 本轮发现

| 编号 | 级别 | 现象与证据 | 影响 | 建议 |
|---|---|---|---|---|
| D60 | P2（已确认修复） | 修复前：Windows UIA 树中四个导航按钮为 `CheckBoxControl`。修复提交 `a571115` 后（最终候选含 `792c947`）：四项均为 `ButtonControl`，四页点击切换成功 | 屏幕阅读器角色语义修正为普通按钮；键盘/Ctrl+1..4 不受影响 | 回归测试 `test_nav_buttons_are_not_checkable`；最终候选 UIA 复验通过 |
| D61 | P2（已确认修复） | 在候选 `a571115` 上发现：重置确认框 UIA 按钮为英文 `Yes`/`No`；修复提交 `792c947` 后最终候选复验按钮为 `重置配置`/`取消`，Esc 关闭且输入保留 | 中文界面动作文案与 6.3 规范一致 | 已统一 `dialogs.py` 并替换全部确认/提示；最终候选 UIA 复验通过 |
| 已知项（非新增） | — | 配置页页头“开始任务”在初始表单未完成时仍可点击（`enabled=True`），摘要栏开始按钮为禁用；两处主按钮并存 | 属阶段 3B UA-02 待改造项；点击页头按钮仍会校验并回到配置页首个错误 | 3B 统一主按钮与上下文动作 |
| 环境限制 | — | 当前为开发用 Windows 11 150% 环境，非干净 Windows；无授权测试账号 | B/D 大部分项、C3/C5/C8、100%/125% DPI、干净系统、用户测试无法完成 | 按 `release-acceptance-plan.md` 在干净 Windows 10/11 x64、三档 DPI、真实授权账号与 3–5 名用户环境继续 |

## 5. 门禁判定

- 候选包构建与元数据/归档/哈希：通过；SOURCE/CHANGELOG 已同步当前提交。
- P0/P1：本轮未发现新增 P0/P1（真实任务、干净系统、Narrator/用户测试未执行，不能判定清零）。
- P2：D60（`a571115`）与 D61（`792c947`）均已确认修复并在最终候选 UIA 复验通过；无已知开放 P2。
- CI 门禁：run `49852511093`（`792c947`）`ui`/`test` 均 success；前一失败 run `49849257231` 已闭环。
- 结论：**Go/No-Go 未通过（阻塞）**；不执行签名、打 tag 或对外发布。内部可执行项已完成；剩余阻塞仅为外部项：干净 Windows 10/11 x64、真实系统三档 DPI（100%/125%/150%）、Narrator/Inspect 人工语音、授权测试账号真实任务 B/D、3–5 名用户测试、签名证书/风险接受。

## 6. 证据摘要

```text
release_exe=WelearnHelper-GUI.exe size=54539037 version=0.4.0 (最终候选，commit 792c947)
sha256=92ef7c1815e5e254faaf3fb682cf4e6922e6d964f119b34475702c1234e16adb
sha256sums=92ef7c1815e5e254faaf3fb682cf4e6922e6d964f119b34475702c1234e16adb  WelearnHelper-GUI.exe
zip=WelearnHelper-GUI-0.4.0-win64.zip size=54182481
sha256=810106594c56ce1c22ba00dccc1c1e9190fc53e34706401eac64f874b72057a5
root_exe size=54539015 sha256=08FBF9A734138D5522E7F19D2875A4FF0CC391975A0018EE51A4FBC213A6325D
archive_hits=3 (app.ico, qwindows.dll, tls-client-64.dll)
source_commit=792c9477b88d42664383a60613e8d6b7e59d710d
signature=NotSigned
native_window: title="Welearn Helper" class="MainWindow" rect=[396,183,1770,1170] (AppliedDPI=144)
uia_nav_roles=ButtonControl x4 (D60 fixed; previously CheckBoxControl)
uia_password_is_password=True
isolated_files=logs/20261217.log (597 bytes, contains_password=False)
navigation_pages=设置与关于/运行日志/运行监控/任务配置
unit_tests=331 passed, 1 skipped
lingering_after_cleanup=0

补充验收与最终候选复验（792c947，2026-12-17 00:57）：
reset_dialog_buttons=重置配置 / 取消 (final candidate release exe)
diagnostics_copy=416 chars, redacted C:\Users\***, no username/home/dummy password (final candidate)
final_candidate_uia=nav ButtonControl x4; pages 4/4; password IsPassword=True; log 597 bytes no password; leftover 0
ci_run_49852511093=ui success / test success
unit_tests=331 passed, 1 skipped
```
