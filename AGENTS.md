# AGENTS.md

本文件是本仓库的 agent 工作宪法。任何 agent 在修改代码或文档前必须先读完本文件，再读 [docs/ui-architecture.md](docs/ui-architecture.md) 了解设计依据。

## 1. 项目事实（禁止假设）

| 项 | 事实 |
|---|---|
| 现有主体 | `main.py`（CLI 菜单）、`welearn_accuracy.py`、`welearn_time.py`，约 680 行 |
| 运行时 | Dockerfile 指定 Python 3.9；本机 WSL 为 3.12.3；Windows 的 `python` 是 msys64 3.14.6 且无 pip |
| 现有依赖 | `requests`、`bs4`、`tls_client`、`typing_extensions`、`asyncio`，见 `requirement.txt` |
| GUI 依赖 | PySide6 仅用于 `ui/`，安装见 `requirements-ui.txt`（含核心依赖）；未写入 `requirement.txt` |
| 配置 | 本地非敏感配置 `%APPDATA%\WelearnHelper\settings.json`；按任务类型的执行记录 `history.json`；密码不落盘 |
| 日志 | 仅 `print`，无级别、无时间戳、不落盘 |
| 打包 | PyInstaller 产物 `main.exe`、`dist/main.exe`，由 `tools/build_exe.ps1` 重建；GUI 快捷启动 `WelearnHelper-GUI.exe` 由 `tools/build_gui_exe.ps1` 重建；Docker 镜像由 `tools/build_docker.sh` 构建 |

不存在以下内容，不得在方案或代码中假定其存在：配置文件、数据库、测试套件、CI、多账号体系、任务队列、脚本级暂停能力。

## 2. 目录职责

| 路径 | 职责 | 改动规则 |
|---|---|---|
| `main.py` | CLI 菜单入口 | 可改 |
| `welearn_*.py` | core 薄壳：保留旧函数名，调用 `core/cli.py` | 仅允许入口适配改动 |
| `legacy/` | 旧脚本实现归档，仅供 `ui_sidecar.py` 回退使用 | 禁止新增功能；改动需同步文档 |
| `ui_sidecar.py` | GUI 与脚本之间的适配进程 | 可改；stdout 只能输出 JSON Lines |
| `core/` | 阶段 2 核心：配置、认证、课程、平台常量（`platform.py`）、执行记录（`history.py`）、任务与事件 | 禁止依赖 Qt；请求参数与顺序必须与原脚本一致；禁止 3.10+ 语法；平台域名与字段键只允许写在 `platform.py` |
| `tests/` | core 与 UI 单元测试（unittest + 录制式假 Session + offscreen Qt） | 禁止发起真实网络请求；无 PySide6 时 UI 用例自动跳过 |
| `ui/main.py` | 桌面界面入口 | 可改 |
| `ui/app/core/contract.py` | 配置与事件契约，对齐 sidecar 协议 | 字段变更需同步架构文档第 7 节 |
| `ui/app/core/sidecar_client.py` | sidecar 子进程客户端（W4 后保留为回退方案，主窗口不再使用） | 可改 |
| `ui/app/core/core_runner.py` | 进程内执行器：QThread 调度 core，信号与主窗口对齐 | 可改；禁止绕过 core 直接发请求 |
| `ui/app/core/output_parser.py` | 脚本输出行重组与章节解析，禁止依赖 Qt | 可改 |
| `ui/app/core/sim_runner.py` | 模拟事件流，不发网络请求 | 可改，但不得引入网络调用 |
| `ui/app/theme.py` | 设计令牌与 QSS | 新增颜色必须在此登记 |
| `assets/` | 应用图标等打包资源 | 新增资源需与构建脚本同步 |
| `release/` | 发布产物（exe、说明、许可证、校验文件） | 构建生成，产物不入库 |
| `README.md` | 新会话交接与状态快照 | 每次任务结束更新「交接快照」与「近期变更」 |
| `docs/ui-architecture.md` | 架构基线 | 可改，须与代码保持一致 |
| `docs/defects.md` | 缺陷追踪与修复确认记录 | 状态变更须附命令与输出证据 |
| `docs/limitations.md` | 限制清单与优化追踪（L 编号） | 新增追加编号不复用；状态变更须附证据 |
| `requirement.txt` | 现有脚本依赖 | 禁止添加 GUI 依赖 |

## 3. 命令

优先使用 WSL。仅当必须操作 Windows 原生 GUI 或 Windows 路径时才使用 PowerShell。

| 目的 | 命令 |
|---|---|
| UI 语法检查 | `wsl.exe -e bash -lc "cd /mnt/f/Welearn_helper && python3 -m compileall -q ui ui_sidecar.py"` |
| core 单元测试 | `wsl.exe -e bash -lc "cd /mnt/f/Welearn_helper && python3 -m unittest discover -s tests -t . -v"` |
| UI 单元测试 | 同上命令；`tests/qt_support.py` 自动设置 `QT_QPA_PLATFORM=offscreen`，未安装 PySide6 时跳过 UI 用例 |
| Python 3.9 语法检查 | 用 `ast.parse(..., feature_version=(3, 9))` 遍历 `core/` 与 `tests/` |
| 启动骨架（WSLg） | `wsl.exe -e bash -lc "cd /mnt/f/Welearn_helper && DISPLAY=:0 python3 ui/main.py"` |
| 无图形验证 | `QT_QPA_PLATFORM=offscreen python3 <测试脚本>` |
| 确认 PySide6 | `python3 -c "import PySide6; print(PySide6.__version__)"`，实测 6.12.0 |
| 安装 GUI 依赖 | `python3 -m pip install -r requirements-ui.txt` |
| 真实接口冒烟（只读） | `WELEARN_REAL_SMOKE=1 WELEARN_REAL_USERNAME=... WELEARN_REAL_PASSWORD=... python3 -m unittest tests.test_real_smoke -v` |
| 启动 CLI | `python main.py`（当前 Windows 解释器未装脚本依赖，未验证） |
| 重建 Windows exe | `powershell -ExecutionPolicy Bypass -File tools/build_exe.ps1`（临时 venv 安装 `requirement.txt` 与 PyInstaller，产物自检后覆盖 `main.exe` 与 `dist/main.exe`） |
| 重建 GUI exe | `powershell -ExecutionPolicy Bypass -File tools/build_gui_exe.ps1`（临时 venv 安装 `requirements-ui.txt` 与 PyInstaller，无头启动自检后覆盖根目录 `WelearnHelper-GUI.exe`；需支持 PySide6 6.12.0 的 Python） |
| 重建 GUI 发布包 | `powershell -ExecutionPolicy Bypass -File tools/build_gui_release.ps1 -Python <3.12 解释器>`（读取 `APP_VERSION`，嵌入 `assets/app.ico` 与版本资源，产物写 `release/WelearnHelper-GUI-<版本>-win64/` 并生成 SHA256） |
| 重新生成应用图标 | `python3 tools/make_icon.py`（需 Pillow，仅生成 `assets/app.ico`，不进入运行时依赖） |
| 签名发布包 | `tools/build_gui_release.ps1 -PfxPath <pfx>`（密码放 `WELEARN_PFX_PASSWORD` 环境变量）或 `-CertThumbprint <指纹> [-MachineStore]`；签名后校验 `Valid`，无凭据则跳过 |
| 构建 Docker 镜像 | `bash tools/build_docker.sh [tag]`（需 docker CLI；本机 WSL 未启用集成，改用 Windows `docker.exe build -t welearn-helper:<日期> .`） |

验证脚本写到系统临时目录，不留在仓库内。

## 4. 工作流程（强制顺序）

1. 调查：先读相关文件，确认现状与行号，禁止凭印象修改。
2. 计划：列出改动文件、验收标准、风险；涉及 3 个以上文件、架构变更或依赖安装时，必须先获得用户批准。
3. 执行：只改计划内文件；新建文件前先确认仓库内无同类文件。
4. 验证：语法检查 + 至少一次运行验证；UI 改动必须覆盖启动、页面切换、任务启停。
5. 报告：结论先行；关键结论附命令输出、文件路径或行号；失败时说明已尝试的步骤。

硬规则：

- 不得编造项目中不存在的模块、函数、配置或命令。
- 不得以部分结果冒充完整结果。
- 无法确认的信息必须标注「未验证」。
- 发现计划外问题只做一句话提示，不擅自扩大改动范围。
- 不主动执行 commit、push、删除、批量覆盖；需先列出影响清单并获得确认。

## 5. UI 专项约束

- 阶段边界：阶段 2 已完成（W1–W6），D0–D24 与 D25–D37（B1–B4）全部确认修复。限制状态：L1、L3、L4、L5、L6–L10、L13、L14、L16–L18、L20–L23 已解决；L11、L15、L19 已缓解；L2、L12 已接受；无待优化项。当前推送远端为 `fork`（`xj-hr/Welearn_helper`），`origin` 因账号无写权限未同步。GUI 快捷启动 `WelearnHelper-GUI.exe` 已提供（PySide6 6.12.0 + Python 3.12 打包）。CLI 与 GUI 均使用 `core`；`welearn_*.py` 为薄壳，旧实现归档 `legacy/`；当前 268 个测试通过（1 个真实冒烟默认跳过，WSL Python 3.12.3）。真实登录已恢复，CLI 输出逐行对齐已完成（D5），章节选择、正确率暂停与 GUI 任务队列已落地。
- 技术栈：PySide6 原生控件 + QSS；不引入 qfluentwidgets 等组件库。
- 解耦：`ui/` 不得 import `welearn_time` 或 `welearn_accuracy`；跨层通信只通过 `contract.py` 定义的契约。
- 状态机：按钮显隐与表单可编辑性只由 `TaskState` 推导，禁止页面各自判断。
- 暂停语义：只在章节边界生效，必须保留 `PAUSING` 中间态，不得显示为「已暂停」。
- 契约变更：修改 `contract.py` 必须同步架构文档第 7 节与相关页面。
- 视觉：颜色、字号、间距取自 `ui/app/theme.py`，禁止在页面内硬编码新色值。
- 凭据：密码框必须掩码，密码不得写入日志、配置文件或命令行参数。
- 示例数据：骨架中的课程数据必须标注为示例，不得伪装成真实接口返回。

## 6. 文档同步

- 修改 `ui/` 目录结构后，更新本文件第 2 节。
- 修改验证命令或依赖安装方式后，更新本文件第 3 节。
- 修改任务状态机或页面职责后，同步 `docs/ui-architecture.md` 第 3、4、5 节。
