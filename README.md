# Welearn Helper

WeLearn 平台（上海外语教育出版社）课程辅助工具，提供 CLI 与桌面 GUI。本仓库是原作者 Avenshy 停止维护后的修复与重构版本。

> 本文件同时是新会话交接文档：新会话先读本文件与 [AGENTS.md](AGENTS.md)，缺陷状态以 [docs/defects.md](docs/defects.md) 为准，限制与优化排期见 [docs/limitations.md](docs/limitations.md)。每次任务结束必须更新「交接快照」与「近期变更」两节。

## 声明

- 原作者：<https://github.com/Avenshy>
- 原项目已停止更新维护，本仓库修复后恢复其功能
- 版权归原作者，本项目仅做修复与优化

## 交接快照

| 项 | 值 |
|---|---|
| 更新日期 | 2026-12-17 |
| 分支 | `main` |
| 最新提交 | `792c947 fix: 修复 D61 对话框中文按钮并修复 Py3.9 测试导入`（已推送 fork/main） |
| 最新代码提交 | `792c947`（D60 + D61 + Py3.9 测试导入修复）；工作区含候选哈希同步文档待提交 |
| 同步状态 | 已推送至 `fork/main`（`xj-hr/Welearn_helper`，至 `792c947`）；`origin/main` 因账号 `xj-hr` 无写权限（403）未同步 |
| 工作区 | 有未提交改动：最终候选哈希同步文档；最终候选 release exe SHA256 `92ef7c18…34e16adb`、zip `81010659…b72057a5`，根 exe `08fbf9a7…c213a6325d`，均 `NotSigned` |
| 测试 | 331 个通过（1 个真实冒烟默认跳过，WSL Python 3.12.3）；Python 3.9 语法检查 0 错误；新 CI run `49852511093`：`ui` success、`test`（Py3.9）success |
| 阶段 | 阶段 2 W1–W6 完成；D0–D24 与 D25–D37（B1–B4）全部确认修复；UI 审计阶段 1/2A/2B 与阶段 3A 完成；D60/D61 均已确认修复（`792c947`）；3B 待验收通过后执行 |
| 当前阻塞 | 无代码签名证书，产物 `NotSigned`；Windows 验收未通过（阻塞）：干净 Windows（本机无 Sandbox/VM）、真实系统 100%/125% DPI、Narrator 语音、授权账号真实任务与 3–5 名用户测试未完成；本地补充验收 C3/C7/C8/D5/D8/D9/A5/E3 已通过 |
| 下一步 | 提交候选哈希同步文档；在干净 Windows/真实三档 DPI/授权账号完成清单与用户测试；通过后再执行阶段 3B；获取证书后签名发布并打 tag |

## 快速开始

### 环境

| 项 | 事实 |
|---|---|
| 运行时 | Dockerfile 指定 Python 3.9；本机 WSL 为 3.12.3 |
| Windows 解释器 | `python` 为 msys64 3.14.6，无 pip，未验证可运行 |
| 脚本依赖 | `requirement.txt`：`tls_client`、`typing_extensions` |
| GUI 依赖 | PySide6 6.12.0，仅用于 `ui/`；安装见 `requirements-ui.txt`（含 `requirement.txt`） |
| 打包 | 根目录 `WelearnHelper-GUI.exe` 为当前 0.4.0 构建（由 `tools/build_gui_exe.ps1` 重建，含图标与版本资源）；发布包由 `tools/build_gui_release.ps1` 生成到 `release/WelearnHelper-GUI-0.4.0-win64/`（含图标、版本资源、SHA256 与 GPLv3 材料）；`一键启动.bat`；`main.exe` 与 `dist/main.exe` 为 2026-11-26 重建的 CLI 产物；Docker 镜像 `welearn-helper:20261126`/`:latest` |

### 命令（优先 WSL）

| 目的 | 命令 |
|---|---|
| 安装 GUI 依赖 | `python3 -m pip install -r requirements-ui.txt` |
| 全量单测 | `wsl.exe -e bash -lc "cd /mnt/f/Welearn_helper && python3 -m unittest discover -s tests -t ."` |
| 3.9 语法检查 | 用 `ast.parse(..., feature_version=(3, 9))` 遍历 `core/` 与 `tests/` |
| UI 编译检查 | `python3 -m compileall -q ui ui_sidecar.py` |
| 启动 CLI | `python main.py` 或双击 `一键启动.bat` |
| 启动 GUI（WSLg） | `DISPLAY=:0 python3 ui/main.py` |
| 启动 GUI（双击） | 运行根目录 `WelearnHelper-GUI.exe`；分发给他人使用 `release/WelearnHelper-GUI-0.4.0-win64/WelearnHelper-GUI.exe`，无需 Python 环境；首次启动需解压单文件包，会略慢 |
| 重建 GUI exe | `powershell -ExecutionPolicy Bypass -File tools/build_gui_exe.ps1`（临时 venv 安装 `requirements-ui.txt` 与 PyInstaller；需支持 PySide6 6.12.0 的 Python） |
| 重建 GUI 发布包 | `powershell -ExecutionPolicy Bypass -File tools/build_gui_release.ps1 -Python <3.12 解释器>`（读取 `APP_VERSION`，嵌入 `assets/app.ico` 与版本资源，产物写入 `release/` 并输出 SHA256） |
| 签名发布包 | `tools/build_gui_release.ps1 -PfxPath <pfx>`（PFX 密码放 `WELEARN_PFX_PASSWORD` 环境变量）或 `-CertThumbprint <SHA1 指纹> [-MachineStore]`；签名后校验 `Valid`，未提供凭据则跳过 |
| 重建 Windows exe | `powershell -ExecutionPolicy Bypass -File tools/build_exe.ps1` |
| 构建 Docker 镜像 | `bash tools/build_docker.sh [tag]`；本机 WSL 未启用 docker 集成，改用 Windows `docker.exe build -t welearn-helper:<日期> .` |
| 无图形验证 | `QT_QPA_PLATFORM=offscreen python3 <测试脚本>` |
| sidecar | `python -u ui_sidecar.py`（stdout 仅输出 JSON Lines） |

### 代码签名（可选）

构建脚本仅在提供签名凭据时执行签名，否则输出 `sign: skipped`。

```powershell
# PFX 文件：密码只从环境变量读取，不写入命令行、日志或仓库
$env:WELEARN_PFX_PASSWORD = "<PFX 密码>"
powershell -ExecutionPolicy Bypass -File tools/build_gui_release.ps1 `
  -PfxPath "D:\certs\welearn.pfx"

# 证书已安装到存储：使用 SHA1 指纹，机器存储加 -MachineStore
powershell -ExecutionPolicy Bypass -File tools/build_gui_release.ps1 `
  -CertThumbprint "<SHA1 指纹>" -MachineStore
```

限制与事实：

- 签名后必须通过 `Get-AuthenticodeSignature` 校验，状态非 `Valid` 时构建失败。
- SmartScreen 是否消除取决于证书类型：EV 证书通常立即获得信任；OV 证书仍需积累声誉；自签名证书不能消除警告。
- 当前仓库与构建机均无代码签名证书，发布产物仍为 `NotSigned`。

## 目录结构

| 路径 | 职责 |
|---|---|
| `main.py` | CLI 菜单入口 |
| `welearn_time.py` / `welearn_accuracy.py` | core 薄壳，保留旧函数名 |
| `core/` | 配置、认证、课程、任务与事件；禁止依赖 Qt、禁止 3.10+ 语法 |
| `legacy/` | 旧脚本实现归档，仅供 `ui_sidecar.py` 回退使用 |
| `ui/main.py` | 桌面界面入口 |
| `ui/app/core/` | `contract.py` 契约、`core_runner.py` 进程内执行器、`sidecar_client.py` 回退、`output_parser.py` 输出解析 |
| `ui/app/pages/` | 配置、监控、日志、设置页 |
| `tests/` | core 与 UI 单元测试（unittest + 录制式假 Session + offscreen Qt） |
| `tools/` | 构建脚本：CLI exe、GUI exe、Docker 镜像 |
| `docs/` | 架构基线与缺陷追踪 |
| `AGENTS.md` | agent 工作规则（修改代码前必读） |

## 架构要点

1. 依赖方向：`ui/` 与 CLI 单向依赖 `core/`；`core` 不依赖 Qt；`legacy/` 仅供 sidecar 回退。
2. 登录链路：`GET prelogin` 取 `code_challenge`/`state` → `POST https://sso.sflep.com/idsvr/account/login`（`rturl/account/pwd/ts`）→ 跟随 301/302/303/307/308 → `code == 0` 成功。
3. 登录密文：`pwd = base64("<ts>*<密码hex>")`，`ts = floor(t0/100)*100 + 校验余数`，服务端校验 `ts % 100` 等于余数；取整写错会返回 `请求参数无效`（D0，勿回退）。
4. 任务事件：`LifecycleEvent`、`ProgressEvent`、`ChapterEvent`、`SummaryEvent`、`LogEvent`；UI 状态只由 `TaskState` 推导。
5. 正确率口径：方式1（`setscoinfo`）与方式2（`savescoinfo`）均返回 `"ret":0` 才计章节成功；`SummaryEvent` 含 `way1_*`/`way2_*` 分项（D4）。
6. 暂停语义：仅时长任务、仅在章节边界生效，保留 `PAUSING` 中间态。
7. 平台适配：域名、接口、动作名与响应字段键集中在 `core/platform.py`，平台改版优先改该文件（L1）。
8. 超时与续登：登录 15 秒、业务请求 10 秒；检测到登录页后重建会话并重试一次（L11、L13）。
9. 章节选择：`TaskConfig.chapter_ids` 为空表示全部；`skip_completed` 控制时长任务跳过已完成章节；GUI 配置页提供预览清单，CLI 提供章节序号选择（L6、L7）。
10. 本地配置：`core/settings.py` 仅保存用户名、上次选择与参数，密码不落盘；GUI 支持历史账号与顺序任务队列，CLI 保持旧交互（L3）。按任务类型的执行记录写入 `core/history.py` 的 `history.json`（账号/课程/单元/类型隔离），用于章节标记、跳过判定、勾选恢复与上次结果显示。
11. 日志：`core/logging.py` 在 GUI/CLI 入口启用当日文件日志，用户名脱敏，密码不进入日志（L21）。
12. 暂停：时长任务在章节边界暂停；正确率任务在下一次请求前暂停（L9）。

## 缺陷与追踪

- 追踪入口：[docs/defects.md](docs/defects.md)，状态枚举为待修 / 处理中 / 待确认 / 已确认修复 / 未验证 / 已关闭。
- 已确认修复：D0（登录密文取整）、D1（GUI 关闭竞态）、D2（会话失效重登）、D3（sidecar 请求超时）、D4（正确率口径与分项统计）、D5（CLI 输出对齐）、D6（sidecar 协作式停止）、D7（课程序号 0 校验）、D8（登录重定向相对地址）、D9（prelogin 参数解析）、D10（业务请求有界重试）、D11（请求移出事件循环）、D12（取消检查粒度）、D13（终态标记线程安全）、D14（文档漂移）、D15（依赖清理）、D16（测试缺口）、D17（正确率章节行）、D18（缺 typing_extensions）、D19（无 Qt 环境测试导入）、D20（深色模式滚动区黑底）、D21（配置页交互状态不刷新）、D22（登录回调超时后 prelogin 参数缺失）、D23（已完成章节导致全选无响应）、D24（tls_client 1.0.1 超时参数不兼容）、D25（历史记录并发覆盖）、D26（账号切换残留）、D27（重登异常被章节吞掉）、D28（分阶段错误信号）、D29（看门狗暂停误报）、D30（正确率暂停状态）、D31（NaN/Infinity 与整数溢出）、D32（预登录首参数解析）、D33（监控页暂停按钮）、D34（关闭超时重试）、D35（日志淘汰行同步）、D36（GET 与登录 5xx 重试）、D37（请求序列回归）。
- 主要待修：无；剩余工作为故障机真实验证、代码签名与打 tag。
- README 只保留摘要，缺陷的级别、依据行号与验证证据一律以 `docs/defects.md` 为准。

## 限制与追踪

- 入口：[docs/limitations.md](docs/limitations.md)，记录 23 条限制（L1–L23）；当前已解决 18、已缓解 3、已接受 2、待优化 0。
- 状态枚举：待优化 / 优化中 / 已缓解 / 已接受 / 未验证；状态变更须附命令或输出证据。
- 与缺陷的分工：错误行为记入 `docs/defects.md`，能力边界与代价问题记入限制清单。

## 近期变更

| 日期 | 内容 |
|---|---|
| 2026-12-17 | 提交 D61 与 Py3.9 测试导入修复（`792c947`）并推送 `fork/main`；CI run `49852511093`：`ui`/`test` 均 success。按 `792c947` 重建最终候选：release exe 54,539,037 字节（2026-12-17 00:57:15）SHA256 `92ef7c1815e5e254faaf3fb682cf4e6922e6d964f119b34475702c1234e16adb`，zip 54,182,481 字节 SHA256 `810106594c56ce1c22ba00dccc1c1e9190fc53e34706401eac64f874b72057a5`，SOURCE/CHANGELOG 同步 `792c947`，签名 `NotSigned`。最终候选原生 UIA 复验：四导航 `ButtonControl`、四页切换、密码掩码、隔离日志 597 字节无密码、重置框按钮 `重置配置`/`取消`（Esc 保留输入）、诊断复制 416 字符脱敏（无用户名/home/虚拟密码）、残留 0；D61 确认修复。外部阻塞未变（Go/No-Go 未通过） |
| 2026-12-17 | 提交 D60 修复（`a571115`）并重建候选：release exe 54,538,874 字节 SHA256 `4be5e9b41800902823249c039eacda588de0fffa0567732ecd64d2f533b7abde`，zip 54,182,330 字节 SHA256 `81d3a726024542ee9bfc606b6dc1170aabe615b0ff41405a7c895ea7caa965aa`，SOURCE/CHANGELOG 同步 `a571115`；最终候选 UIA 复验通过（四个导航项 `ButtonControl`、四页点击、密码掩码、隔离日志无密码、残留 0）；该候选后续在补充验收中发现 D61 |
| 2026-12-17 | 已推送 `fork/main` 至 `2bf987d`；CI run `49849257231` ui 通过、Py3.9 test 因 `tests/test_ui_state_matrix.py` 无 PySide6 时 `TaskState` NameError 失败（后由 `792c947` 修复）。补充原生 UIA 验收：A5 最小化/还原、C3 Tab 顺序、C7 Qt 100%/125% 缩放（1180×780/1474×974）+ 系统 150%、C8 对话框、D5 诊断复制脱敏、D8 双开启动、D9 损坏配置恢复、E3 无注册表/服务残留均通过或部分通过；新发现 **D61（P2）**：候选确认框按钮为英文 `Yes`/`No` |
| 2026-12-17 | 修复 D60（P2）并验证：导航按钮改为非 checkable `QPushButton`，用动态属性 `active` 驱动 QSS 与 `accessibleDescription`，移除 `QButtonGroup`；新增导航非复选/激活属性断言（331 项通过）。Windows 原生 UIA 复验（150%）：四个导航项均为 `ButtonControl`、四页点击切换成功、密码 `IsPassword=True`、隔离日志 597 字节无密码、残留 0。工作区验证候选重建：release exe 54,538,378 字节 SHA256 `e20e514f…ead04040`，zip 54,181,781 字节 SHA256 `c59a740d…7cf65fe4`，根 exe 54,537,680 字节 SHA256 `87BE8BE6…E7EDDF2`，SOURCE 标注 `9358e58 + 未提交 D60`，签名 `NotSigned`；提交后重建最终候选并同步哈希（已由上行最终候选取代） |
| 2026-12-17 | 先提交验收文档（`4d8fd83`），再按 `4d8fd83` 重建 release 候选包：exe 54,537,906 字节（2026-12-17 00:15:59）SHA256 `1fd07913c5a8e0e98b451e274f80402814ded7dd30480cdfbb6ebec20599b40d`，zip 54,181,098 字节 SHA256 `8d2bb909258c913e3ec4dc74c632f9c609efa0d7b25381ba6f9b6de5903fedda`，`SOURCE.txt`/`CHANGELOG.md` 同步为 `4d8fd83`，签名 `NotSigned`；新候选 UIA 复验通过（窗口 1770×1170/150%、密码掩码、四页导航、隔离数据无密码日志）。Windows 人工验收记录 `docs/windows-acceptance-record-2026-12-17.md`：本机 Win11 26200/AppliedDPI=144（150%）部分通过；新增 **D60（P2）**：导航按钮 UIA 角色为 CheckBoxControl；真实账号任务、干净 Windows、100%/125% DPI、Narrator/Inspect、双实例故障与用户测试未执行，**Go/No-Go 未通过（阻塞）** |
| 2026-12-16 | 阶段 3A 体验改造（UA-01/03/04/05/06/07）：配置页摘要增加动态“下一步”引导与禁用原因 tooltip、校验失败自动滚动聚焦首个错误（UA-01）；停止任务、清空队列、重置配置增加确认框（UA-03）；配置页运行提示随状态变化，监控页增加状态横幅与终态成功/失败/跳过计数及下一步提示（UA-04）；配置与监控错误提供“重试/查看日志”入口（UA-05）；页头操作按页面显示（日志/设置页隐藏开始并显示“返回配置”），新增 Ctrl+1..4 切页与 Ctrl+Return 开始快捷键（UA-06）；新增“清除密码”按钮与重置确认（UA-07）；摘要栏改为可滚动避免引导文字被挤压。新增 13 项用例（330 项通过）；根目录 exe 重建为 54,538,559 字节，SHA256 `CB0C84F4…D546248`，FileVersion/ProductVersion=0.4.0，归档/启动 smoke 通过；3B 待验收后执行 |
| 2026-12-16 | 发布前验收方案包：新增 `docs/release-acceptance-plan.md`（P0–P3 缺陷分级、Go/No-Go 门禁、证据归档）、`docs/windows-acceptance-checklist.md`（UIA/Inspect/Narrator、DPI 100%/125%/150%、干净 Windows 10/11 x64 复验步骤）、`docs/user-test-script.md` 与 `docs/templates/user-test-record-template.md`（3–5 名目标学生 T1–T8 任务脚本与匿名记录表）；明确当前 release 包 exe 早于阶段 1/2A/2B 需先重建候选包；外部人工测试未执行 |
| 2026-12-16 | UI 审计阶段 2B P3 修复与系统补盲（审计 D19–D23 → D55–D59）：全局 QSS 字号下限提升至 11px（D55）；监控页回退色改用主题令牌（D56）；版本号单一来源 `core/version.py`，CLI 正确率支持 q 退出、薄壳提示改为返回主菜单、构建脚本读取统一版本（D57）；监控页时长模式隐藏方式字段、说明列改固定初宽+tooltip、跨页卡片统一编号 01–13（D58）；目录打开统一 `open_directory` 并处理 mkdir/openUrl 失败（D59）。新增状态矩阵、键盘焦点/无障碍名、脱敏、并发/迁移、故障注入、性能基线测试 27 项（317 项通过）；新增 `docs/ui-threat-model.md`、`docs/ui-perf-baseline.md`；CI 新增 Python 3.12 UI job；根目录 `WelearnHelper-GUI.exe` 重建为 54,530,525 字节，SHA256 `47E8AE86…1057326`，FileVersion/ProductVersion=0.4.0，归档/启动 smoke 通过 |
| 2026-12-16 | 重建根目录 `WelearnHelper-GUI.exe` 纳入阶段 2A 修复（54,529,164 字节，SHA256 `455D18D9…9F9AFC87F`，FileVersion/ProductVersion=0.4.0，归档含 `app.ico`/`qwindows.dll`/`tls-client-64.dll`）；独立 offscreen 启动 8 秒自检通过：进程存活、日志生成、启动日志含 `version=0.4.0`、`frozen=True`、`tls_client` 版本标记；`release` 包 exe 未改动 |
| 2026-12-16 | UI 审计阶段 2A P2 修复（审计 D07–D13、D15–D18 → D45–D54）：配置页参数控件改双行消除 1040 宽度横向滚动（D45）；空课程列表清空单元/章节（D46）；课程/单元预加载增加 generation 标签与课程归属校验，超时丢弃旧响应（D47）；未开放章节禁用且不选中，时长任务跳过未开放章节（D48）；正确率已完成章节映射为“已跳过/已完成”并隐藏跳过开关（D49）；日志清空仅删除当前筛选视图（D50）；章节按 `chapter_id` 唯一键控（D51）；`一键启动.bat` 增加解释器探测与中文提示（D52）；设置页链接/文案修正与长 URL 换行（D53）；补全禁用态 QSS（D54）。新增 15 项用例（290 项通过） |
| 2026-12-16 | UI 审计阶段 1 P1 修复（审计 D01–D06、D14）：历史记录保存先于 `finished` 信号（D38）；`reload_history` 重应用跳过过滤（D39）；锁定配置强制密码掩码（D40）；凭据文案改为“用户名本地保存、密码不写入磁盘/日志”（D41）；监控页改为可滚动且章节表最小高度 180（D42）；单元/章节加载中阻止启动与入队（D43）；根目录 `WelearnHelper-GUI.exe` 重建为 0.4.0（54,525,905 字节，SHA256 `8934C2C2…3BCDBA`，含图标/版本资源，D44）。新增 7 项用例（275 项通过）；用户确认 release 包 exe 在干净 Windows 真实任务流程通过（未附命令输出） |
| 2026-12-16 | 新增 UI 审计 V2 方案 `docs/ui-audit-v2-plan.md` 与需求清单；审计确认 23 项缺陷（P1 7、P2 11、P3 5）与 12 项设计欠考虑项 |
| 2026-12-16 | 重新打包 GUI 发布包：基于 `4ce372d` 重建 `release/WelearnHelper-GUI-0.4.0-win64/WelearnHelper-GUI.exe`（54,526,190 字节，SHA256 `6845C2B1…AC8335F`），无头自检通过，签名 `NotSigned`；更新 CHANGELOG 并重打 ZIP（54,169,160 字节，SHA256 `207684BC…6B7E487B60`）；同步 `docs/limitations.md` 日期与基线（`4ce372d`） |
| 2026-12-16 | 文档同步：B1–B4（N1–N13）登记为 `docs/defects.md` 的 D25–D37，README 交接快照回填 `4394003`/`06b138c`/`122c545` 与测试基线 268，推送 `fork/main` |
| 2026-12-16 | 稳定性修复 B1–B4（N1–N13）：历史记录写前合并与文件/进程锁（N1）；账号变更清空目标并按账号归属响应（N2）；重登与平台异常不再被章节捕获吞掉（N3）；分阶段错误信号保留已加载课程（N4）；sidecar 暂停看门狗误报与正确率暂停状态（N5/N6）；NaN/Infinity 与整数溢出防御（N7）；预登录首参数解析（N8）；监控暂停按钮、关闭重试、日志行同步（N9–N11）；GET 幂等重试与登录 5xx 处理（N12）；请求序列回归（N13）。新增 35 项用例（268 项通过） |
| 2026-12-16 | 第二轮定向补断言：http 增签名探测回退、timeout_seconds 旧 `timeout` 清理与目标 URL；history 固定 `record_key` 与磁盘 schema、加载字段规范化；cache 空白用户名与无效字段；settings 备份名格式、嵌套目录与 schema；auth 时钟偏差边界/Date 容错/抖动上限。新增 14 项用例（233 项通过）；重跑 mutmut 五模块杀死数 958→1069（+111），存活 409→298 |
| 2026-12-16 | 补变异测试暴露的断言盲区：时长任务新增请求 URL 与 Referer 头断言；正确率与 `RangeParam` 随机模式改用区间外 `fixed` 并断言样本非固定。新增 1 项用例（219 项通过）；重跑 mutmut 三个模块，杀死数分别提升 config 69→71、accuracy 368→370、duration 302→313 |
| 2026-12-15 | 提交 R1–R14 稳定性加固与 D24（`18d45d3`，28 文件）；README 交接快照回填最新提交并推送 `fork/main` |
| 2026-11-27 | D24：修复 tls_client 1.0.1 超时参数不兼容（`execute_request` 只接受 `timeout_seconds`）导致新电脑登录与课程刷新全部失败；请求层自动探测超时关键字，sidecar 同步修正。新增 2 项用例（218 项通过）；重新打包 release exe（54,537,810 字节，SHA256 `4C8B8735…6CBE8A`） |
| 2026-11-27 | 第三批稳定性加固（R5/R10/R13）：损坏配置与历史自动备份；课程缓存离线降级（按账号哈希、7 天有效、禁止启动任务）；网络错误细分超时/TLS/DNS 文案。新增 9 项用例（216 项通过）；重新打包 release exe（54,537,640 字节，SHA256 `608A8FBE…640C26`） |
| 2026-11-27 | 第二批稳定性加固（R7–R14）：刷新阶段提示；登录时间偏差检测；课程接口响应诊断；设置页诊断卡片；构建日志自检；启动 tls_client DLL 检查。新增 4 项用例（207 项通过）；重新打包 release exe（54,531,985 字节，SHA256 `4CE9BE68…84F1C6`） |
| 2026-11-27 | 新电脑刷新稳定性加固（R1–R6）：启动日志与全局异常兜底；日志与数据目录不可写时自动回退；课程/单元/章节异常字段防御；错误分类提示与日志目录按钮；120 秒刷新超时看门狗。新增 8 项用例（203 项通过）；重新打包 release exe（54,526,203 字节，SHA256 `6004CB69…7F64F2`） |
| 2026-11-27 | 接入可选代码签名：`tools/build_gui_release.ps1` 支持 `-PfxPath`（密码仅从 `WELEARN_PFX_PASSWORD` 读取）与 `-CertThumbprint`，签名后校验 `Valid`，无凭据时输出 `sign: skipped`；当前无证书，产物仍为 `NotSigned`；README/AGENTS 补充签名命令与 SmartScreen 限制 |
| 2026-11-27 | 新增 GUI 发布封装：设计并嵌入「手账 + 朱印对勾」图标（`assets/app.ico`，16–256 共 7 尺寸），补充 Windows 版本资源 0.4.0 与发布构建脚本 `tools/build_gui_release.ps1`，产物 `release/WelearnHelper-GUI-0.4.0-win64/`（54,519,818 字节，SHA256 `C1902B78…4E07A`）；锁定 `tls_client==1.0.1` 避免构建漂移；生成使用说明、CHANGELOG、GPLv3 与源码说明并打包 ZIP |
| 2026-11-27 | 新增按任务类型的执行记录（`core/history.py` → `history.json`，按账号/课程/单元/类型隔离）：章节显示「本类型已执行」，跳过判定与勾选按类型独立，切换类型恢复上次选择，摘要新增「上次执行」，队列项显示对应类型上次结果；`ChapterEvent` 增加 `chapter_id/executed`，正确率任务中平台已完成章节不计入执行记录。195 项测试通过；重新打包 `WelearnHelper-GUI.exe`（56,764,624 字节，SHA256 `3DD57C6A…C7B157`） |
| 2026-11-27 | 修复全部章节已完成时「全选」无响应（D23）：「跳过已完成章节」会将条目全部置灰，现全选检测到无可用项时自动关闭该过滤并完成全选，摘要同步更新。新增 1 项用例（185 项通过）；重新打包 `WelearnHelper-GUI.exe`（56,753,282 字节，SHA256 `1A727A4A…97D812`） |
| 2026-11-27 | 修复登录回调超时导致的「预登录跳转参数缺失」（D22）：登录 POST 后跟随 `loginredirect.aspx` 超时，重试时 prelogin 直接跳回回调；现识别为已登录并继续，失效时由 reauth/relogin 重建会话。新增 2 项登录用例（184 项通过）；重新打包 `WelearnHelper-GUI.exe`（56,753,447 字节，SHA256 `788BF231…36ECC1`） |
| 2026-11-27 | 修复 GUI 配置页 4 项实测问题（D21）：任务类型卡片点击不刷新参数/摘要；章节全选无响应；页头账号不更新；切换单元后摘要仍统计全部单元。新增忙碌查询续跑、章节目标校验与账号信号，补 6 项 UI 用例（182 项通过）；重新打包 `WelearnHelper-GUI.exe`（56,753,851 字节，SHA256 `B1EDB071…BECD3B`） |
| 2026-11-27 | 修复 GUI 深色模式黑底（D20）：`QScrollArea` 视口按系统调色板 `Base` 自绘，深色模式下呈纯黑；`theme.py` 固定浅色调色板并显式设置滚动区背景，新增 2 项主题回归测试（176 项通过）；重新打包 `WelearnHelper-GUI.exe`（56,752,749 字节，SHA256 `6EAC1F22…45DAD9`） |
| 2026-11-27 | 新增 GUI 快捷启动：`tools/build_gui_exe.ps1` 用 Python 3.12 + PySide6 6.12.0 + PyInstaller 构建单文件 `WelearnHelper-GUI.exe`（56,971,373 字节，SHA256 `6EAEA2BE…C3174C`），无头与真实窗口启动均验证通过；GUI 打包需 3.10+（PySide6 6.12.0 无 3.9 wheel） |
| 2026-11-26 | L23 推送完成：`origin` 因账号 `xj-hr` 无写权限返回 403，经确认改用 `fork` 远端并推送成功；CI 首次运行暴露 `setup-python@v5` 失败与无 PySide6 环境 `TaskMode` 导入错误（D19），改用 `python:3.9` 容器并修复测试，run `45813138898` 成功；L20 同步标记已解决 |
| 2026-11-26 | 打包限制收尾：L5 用 Windows Python 3.9 + PyInstaller 6.22.3 重建 `main.exe`/`dist/main.exe`（自检退出码 0）；L22 重建 Docker 镜像 `welearn-helper:20261126`/`:latest` 并验证容器内可启动，补齐 `requirement.txt` 缺失的 `typing_extensions`；新增 `tools/build_exe.ps1`、`tools/build_docker.sh` |
| 2026-11-26 | 剩余限制优化：L3 本地配置、历史账号与 GUI 顺序任务队列；L4 `requirements-ui.txt`；L8 输入 q 退出；L9 正确率暂停；L10 真实课程 id；L15 验证码停止与正确率节流；L16 心跳下界；L17 关闭 10 秒兜底；L18 只读真实冒烟测试（实跑通过）；L19 场景用例；L20 CI 工作流；L21 文件日志与脱敏；L5/L22/L23 记录环境或 push 阻塞。174 项测试通过 |
| 2026-11-26 | 高优先级限制优化：L1 新增 `core/platform.py` 集中平台常量；L6/L7 增加章节级选择、执行前清单与跳过已完成（GUI + CLI）；L11 业务请求超时缩短至 10 秒；L13 任务中途会话失效自动重登一次；L14 CLI 密码改用 `getpass`；149 项测试与真实最小写入回归通过 |
| 2026-11-26 | 新增限制清单 [docs/limitations.md](docs/limitations.md)（L1–L23），AGENTS.md 第 2 节与 README 登记追踪入口；README 交接快照同步提交、工作区与测试基线 |
| 2026-11-26 | 真实任务回归通过：时长任务命中课程 296 Unit 1（34 章已完成，各 +1 秒，0 错误，心跳 9 次）；正确率任务课程 295 Unit 3（34 章未完成 → 100%，方式1/方式2 各 34 成功，复核 pending=0） |
| 2026-11-26 | D0：修正登录密文时间戳取整，恢复真实登录；D4：正确率改为双方式判定并恢复分项统计；D5：CLI 心跳行、单单元提示与正确率汇总对齐；D1：GUI 关闭等待线程收尾后再释放会话；D2：首次业务请求遇到会话失效时自动重登并重试；D3：sidecar 与 legacy 请求注入 15 秒超时，看门狗超时请求停止；D6：正确率停止改为请求边界协作式，移除 `os._exit`；D17：正确率章节行补回正确率数值；D12：等待按 0.2 秒分段检查取消，提交请求前增加检查点；D7：课程序号 0 改为显式拒绝；D8：登录重定向支持相对地址与绝对回调；D9：prelogin 参数改为按键名解析；D10：业务请求启用有界重试，登录保持原退避；D14：同步测试数与入口注释；D15：依赖精简为 `tls_client`；D16：新增 sidecar 协议用例与 CLI 黄金输出；D11：时长请求移出事件循环并保持串行；D13：终态标记改为 `threading.Event`；本 README 重写为交接文档 |
| 2026-11-25 | 阶段 2 W4–W6：进程内 CoreRunner、CLI 薄壳、验收记录 |
| 2025-06-03 | 更新登录逻辑，修复无法登录的问题 |
| 2024-12-18 | 增加 `main.py` 聚合，`dist/` 提供可执行文件 |

## 交接注意事项

1. 密码不得写入日志、配置文件或命令行参数；验证脚本放系统临时目录。
2. 真实任务会写入课程数据，执行前需获得明确授权。
3. 不主动执行 commit、push、删除、批量覆盖；改动前先列影响清单。
4. 修改 `ui/app/core/contract.py` 必须同步 [docs/ui-architecture.md](docs/ui-architecture.md) 第 7 节与相关页面。
5. 发现计划外问题只提示，不擅自扩大改动范围；无法确认的信息标注「未验证」。

## 维护约定

- 每次任务结束更新本文件「交接快照」与「近期变更」；数据以当次命令输出为准。
- 缺陷状态、修复证据只在 [docs/defects.md](docs/defects.md) 更新，本文件不重复明细。
- 目录职责或验证命令变化时，同步更新本文件与 `AGENTS.md`。
