# Windows 人工验收记录（2026-12-17，候选包）

依据：`docs/windows-acceptance-checklist.md`；对应最终候选基线 `a571115c140174f95ab7d1c91553b4a0f93cdd2d`（D60 修复提交，最终候选已重建冻结）。
本轮仅在本机 Windows 11 开发环境执行可自动化/只读的验收项；真实账号任务、干净 Windows、100%/125% DPI、Narrator/Inspect 人工操作与用户测试未执行，验收状态为 **未通过（阻塞，D60 已修复，剩余外部项未完成）**。

## 1. 候选包与校验

| 项 | 值 | 结果 |
|---|---|---|
| 候选目录 | `release/WelearnHelper-GUI-0.4.0-win64/` | 已重建 |
| release exe | 54,538,874 字节；2026-12-17 00:32:24；FileVersion/ProductVersion=0.4.0 | Pass（最终候选，按 `a571115` 重建） |
| release exe SHA256 | `4be5e9b41800902823249c039eacda588de0fffa0567732ecd64d2f533b7abde` | 与 `SHA256SUMS.txt` 一致 |
| release zip | `release/WelearnHelper-GUI-0.4.0-win64.zip`；54,182,330 字节；SHA256 `81d3a726024542ee9bfc606b6dc1170aabe615b0ff41405a7c895ea7caa965aa` | 由当前最终候选目录重建 |
| 归档检查 | `app.ico`、`qwindows.dll`、`tls-client-64.dll` 命中 3 项 | Pass |
| SOURCE.txt | 提交 `a571115c140174f95ab7d1c91553b4a0f93cdd2d` | 已更新为最终候选提交 |
| CHANGELOG.md | 记录最终候选按 `a571115` 重建（D60 修复、331 项测试、验证与阻塞项） | 已更新 |
| 签名 | `Get-AuthenticodeSignature`：`NotSigned`（未提供证书） | 未解决，记录为发布风险 |
| 根目录 exe | 54,537,680 字节；SHA256 `87BE8BE644DB432539D46B93D7B1681CE299A18F75B5DCF31E2ED8129E7EDDF2` | 同代码 0.4.0；字节/哈希与 release 候选不同（构建脚本差异） |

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

## 4. 本轮发现

| 编号 | 级别 | 现象与证据 | 影响 | 建议 |
|---|---|---|---|---|
| D60 | P2（已确认修复） | 修复前：Windows UIA 树中四个导航按钮为 `CheckBoxControl`。修复提交 `a571115` 后，最终候选复验：四项均为 `ButtonControl`，四页点击切换成功 | 屏幕阅读器角色语义修正为普通按钮；键盘/Ctrl+1..4 不受影响 | 回归测试 `test_nav_buttons_are_not_checkable`；最终候选 UIA 复验通过 |
| 已知项（非新增） | — | 配置页页头“开始任务”在初始表单未完成时仍可点击（`enabled=True`），摘要栏开始按钮为禁用；两处主按钮并存 | 属阶段 3B UA-02 待改造项；点击页头按钮仍会校验并回到配置页首个错误 | 3B 统一主按钮与上下文动作 |
| 环境限制 | — | 当前为开发用 Windows 11 150% 环境，非干净 Windows；无授权测试账号 | B/D 大部分项、C3/C5/C8、100%/125% DPI、干净系统、用户测试无法完成 | 按 `release-acceptance-plan.md` 在干净 Windows 10/11 x64、三档 DPI、真实授权账号与 3–5 名用户环境继续 |

## 5. 门禁判定

- 候选包构建与元数据/归档/哈希：通过；SOURCE/CHANGELOG 已同步当前提交。
- P0/P1：本轮未发现新增 P0/P1（但真实任务、干净系统、Narrator/用户测试未执行，不能判定清零）。
- P2：D60 已修复提交（`a571115`）并完成最终候选 UIA 复验；其他旧候选包已淘汰。
- 结论：**Go/No-Go 未通过（阻塞）**；不执行签名、打 tag 或对外发布。下一步：在干净 Windows、100%/125% DPI、Narrator/Inspect 人工项、授权测试账号与 3–5 名用户环境完成剩余验收；通过后再执行阶段 3B 与签名发布。

## 6. 证据摘要

```text
release_exe=WelearnHelper-GUI.exe size=54538874 version=0.4.0 (最终候选，commit a571115)
sha256=4be5e9b41800902823249c039eacda588de0fffa0567732ecd64d2f533b7abde
sha256sums=4be5e9b41800902823249c039eacda588de0fffa0567732ecd64d2f533b7abde  WelearnHelper-GUI.exe
zip=WelearnHelper-GUI-0.4.0-win64.zip size=54182330
sha256=81d3a726024542ee9bfc606b6dc1170aabe615b0ff41405a7c895ea7caa965aa
root_exe size=54537680 sha256=87BE8BE644DB432539D46B93D7B1681CE299A18F75B5DCF31E2ED8129E7EDDF2
archive_hits=3 (app.ico, qwindows.dll, tls-client-64.dll)
source_commit=a571115c140174f95ab7d1c91553b4a0f93cdd2d
signature=NotSigned
native_window: title="Welearn Helper" class="MainWindow" rect=[396,183,1770,1170] (AppliedDPI=144)
uia_nav_roles=ButtonControl x4 (D60 fixed; previously CheckBoxControl)
uia_password_is_password=True
isolated_files=logs/20261217.log (597 bytes, contains_password=False)
navigation_pages=设置与关于/运行日志/运行监控/任务配置
unit_tests=331 passed, 1 skipped
lingering_after_cleanup=0
```
