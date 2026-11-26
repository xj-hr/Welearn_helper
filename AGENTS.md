# AGENTS.md

本文件是本仓库的 agent 工作宪法。任何 agent 在修改代码或文档前必须先读完本文件，再读 [docs/ui-architecture.md](docs/ui-architecture.md) 了解设计依据。

## 1. 项目事实（禁止假设）

| 项 | 事实 |
|---|---|
| 现有主体 | `main.py`（CLI 菜单）、`welearn_accuracy.py`、`welearn_time.py`，约 680 行 |
| 运行时 | Dockerfile 指定 Python 3.9；本机 WSL 为 3.12.3；Windows 的 `python` 是 msys64 3.14.6 且无 pip |
| 现有依赖 | `requests`、`bs4`、`tls_client`、`asyncio`，见 `requirement.txt` |
| GUI 依赖 | PySide6 仅用于 `ui/`，安装在 WSL 用户目录，未写入 `requirement.txt` |
| 配置 | 无配置文件，全部运行时 `input()` |
| 日志 | 仅 `print`，无级别、无时间戳、不落盘 |
| 打包 | PyInstaller 产物 `main.exe`、`dist/main.exe` |

不存在以下内容，不得在方案或代码中假定其存在：配置文件、数据库、测试套件、CI、多账号体系、任务队列、脚本级暂停能力。

## 2. 目录职责

| 路径 | 职责 | 改动规则 |
|---|---|---|
| `main.py`、`welearn_*.py` | CLI 入口与自动化逻辑 | 仅允许 `ask` 注入点（13 处）与 `simulate` 的 `should_cancel` 检查点改动；禁止改动请求逻辑与输出文案 |
| `ui_sidecar.py` | GUI 与脚本之间的适配进程 | 可改；stdout 只能输出 JSON Lines |
| `ui/main.py` | 桌面界面入口 | 可改 |
| `ui/app/core/contract.py` | 配置与事件契约，对齐 sidecar 协议 | 字段变更需同步架构文档第 7 节 |
| `ui/app/core/sidecar_client.py` | sidecar 子进程客户端与执行器 | 可改 |
| `ui/app/core/output_parser.py` | 脚本输出行重组与章节解析，禁止依赖 Qt | 可改 |
| `ui/app/core/sim_runner.py` | 模拟事件流，不发网络请求 | 可改，但不得引入网络调用 |
| `ui/app/theme.py` | 设计令牌与 QSS | 新增颜色必须在此登记 |
| `docs/ui-architecture.md` | 架构基线 | 可改，须与代码保持一致 |
| `requirement.txt` | 现有脚本依赖 | 禁止添加 GUI 依赖 |

## 3. 命令

优先使用 WSL。仅当必须操作 Windows 原生 GUI 或 Windows 路径时才使用 PowerShell。

| 目的 | 命令 |
|---|---|
| UI 语法检查 | `wsl.exe -e bash -lc "cd /mnt/f/Welearn_helper && python3 -m compileall -q ui ui_sidecar.py"` |
| 启动骨架（WSLg） | `wsl.exe -e bash -lc "cd /mnt/f/Welearn_helper && DISPLAY=:0 python3 ui/main.py"` |
| 无图形验证 | `QT_QPA_PLATFORM=offscreen python3 <测试脚本>` |
| 确认 PySide6 | `python3 -c "import PySide6; print(PySide6.__version__)"`，实测 6.12.0 |
| 启动 CLI | `python main.py`（当前 Windows 解释器未装脚本依赖，未验证） |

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

- 阶段边界：当前为阶段 1 的 W3（sidecar 适配）。已完成 13 处 `ask` 注入、`ui_sidecar.py`、`SidecarClient`、课程/单元真实查询与执行器切换；仅允许在 `simulate` 内新增取消检查点，禁止改动请求逻辑与输出文案。真实账号验证需由用户本地执行。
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
