# 限制清单

更新：2026-12-16
代码基线：`006a58e`（B1–B4 与缺陷登记 D25–D37 已提交）
关联文档：缺陷见 [defects.md](defects.md)；交接快照见 [README.md](../README.md)；工作规则见 [AGENTS.md](../AGENTS.md)

## 目的与边界

- 本文件记录「已确认存在、暂不作为缺陷修复」的项目限制，供后续优化排期。
- 与缺陷的区别：缺陷是「做错了」，记入 [defects.md](defects.md)；限制是「做不到、做不全或代价高」。
- 每条限制必须有代码、命令或实测依据；影响程度未实测的，状态标为「未验证」。

## 状态定义

| 状态 | 含义 | 进入条件 |
|---|---|---|
| 待优化 | 已确认限制，尚未处理 | 依据成立 |
| 优化中 | 正在改进 | 已开始改动 |
| 已解决 | 限制已消除，优化方向已落地 | 附测试、真实回归或命令证据 |
| 已缓解 | 有替代方案或部分改善 | 附命令输出或测试证据 |
| 已接受 | 确认暂不处理 | 写明原因与复审条件 |
| 未验证 | 限制成立但影响未实测 | 标注待测场景 |

## 优先级定义

| 级别 | 含义 |
|---|---|
| 高 | 影响任务成功率、数据正确性或凭据安全 |
| 中 | 影响可用性、效率或用户体验 |
| 低 | 影响可维护性、交付或文档一致性 |

## 维护规则

1. 新增限制追加新编号（`L` 前缀），不复用、不重排。
2. 状态变更必须附命令输出、文件行号或测试证据；未实测不得标「已缓解」。
3. 限制被修复且属于错误行为时，转入 [defects.md](defects.md) 建档，并在本文件标注关联编号。
4. 涉及状态变化时，同步更新本文件与 README「交接快照」。

## 1. 平台与环境

| 编号 | 优先级 | 限制与影响 | 依据 | 优化方向 | 状态 |
|---|---|---|---|---|---|
| L1 | 高 | 平台接口硬编码，无适配层；平台改版或更换域名即整体失效 | `core/platform.py`（新增）；`tests/test_platform.py` 校验 core 内除该文件外无硬编码域名 | 抽出 endpoint 与字段映射层 | 已解决（2026-11-26：域名、URL、动作名与响应字段键集中管理；真实登录与课程查询通过） |
| L2 | 中 | 运行时锁定 Python 3.9，无法使用 3.10+ 语法与较新依赖 | `Dockerfile:1`；`AGENTS.md` 第 2 节 core 语法约束 | 评估升级运行时并同步语法检查与 Docker 镜像 | 已接受（有意约束，复审条件：基础镜像升级） |
| L3 | 中 | 无配置文件、无多账号、无任务队列；每次运行需手工输入 | `core/settings.py`；`core/history.py`（按类型执行记录）；`ui/app/pages/config_page.py` 队列与历史账号；`ui/app/main_window.py` `_start_queue`；`tests/test_settings.py`、`tests/test_history.py`、`tests/test_ui_config_page.py` | 增加本地配置与账号隔离（需先定凭据存储方案） | 已解决（2026-11-26：GUI 支持非敏感配置记忆、历史账号用户名、顺序任务队列；2026-11-27 增加按任务类型的执行记录与勾选恢复；密码不落盘，CLI 保持旧交互） |
| L4 | 中 | GUI 依赖未纳入 `requirement.txt`，新环境装完依赖仍无法启动 GUI | `requirements-ui.txt`（含 `requirement.txt` 与 PySide6 6.12.0） | 拆分 `requirements-ui.txt` 或使用 extras | 已解决（2026-11-26：新增 `requirements-ui.txt`，README 与 AGENTS 同步） |
| L5 | 中 | 启动脚本依赖未验证的 Windows Python；`dist/main.exe` 为 2026-09-25 构建，不含 D0–D17 修复 | `tools/build_exe.ps1`；`dist/main.exe` 重建于 2026-11-26 18:50；`main.exe` 与 `dist/main.exe` 同源 | 重新打包并在 Windows 干净环境验证 | 已解决（2026-11-26：Windows Python 3.9 + PyInstaller 6.22.3 重建 `main.exe`/`dist/main.exe`，13,554,797 字节，SHA256 `47FD88E378BEE3DB5FA045D0CE3F8112804E6749A7738E63F3D41EB90A897872`；产物输入 `0` 自检退出码 0；构建固化为 `tools/build_exe.ps1`；未在另一台干净 Windows 机器复验） |

## 2. 任务语义

| 编号 | 优先级 | 限制与影响 | 依据 | 优化方向 | 状态 |
|---|---|---|---|---|---|
| L6 | 高 | 时长任务只能按单元选择，且不过滤已完成章节；重跑会对已完成章节再次加时长 | `core/tasks/duration.py` `_select_chapters`；`tests/test_duration.py::test_skip_completed_chapters`、`tests/test_cli.py::test_chapter_selection_and_skip` | 增加章节级选择与「跳过已完成」开关 | 已解决（2026-11-26：GUI/CLI 均支持章节勾选与跳过已完成；真实回归选中 1 章加 1 秒成功） |
| L7 | 高 | 正确率任务按单元批量提交所有未完成章节；不能单章提交，已提交内容不可回滚 | `core/tasks/accuracy.py` `chapter_ids` 过滤；`ui/app/pages/config_page.py` 章节清单；`tests/test_accuracy.py::test_chapter_ids_filter`、`tests/test_ui_config_page.py` | 章节级选择 + 执行前预览清单 | 已解决（2026-11-26：配置页提供章节预览与勾选；真实回归仅选已完成章节，未新增提交） |
| L8 | 中 | 单单元时长任务结束后回到选课循环，无正常退出项；输入 0 会被序号校验拒绝，只能 Ctrl+C | `core/cli.py` 选课处支持 `q/quit/exit`；`tests/test_cli.py::test_q_exits_without_error` | 选课处支持 0 或 q 退出 | 已解决（2026-11-26：输入 q 正常退出并返回 0；0 仍按 D7 拒绝） |
| L9 | 中 | 暂停仅时长任务、仅章节边界生效；正确率任务无暂停 | `core/tasks/accuracy.py` `pause` 与 `_pause_boundary`；`ui/app/core/core_runner.py` 传入暂停门；`ui_sidecar.py` 请求前等待；`tests/test_accuracy.py::test_pause_at_chapter_boundary` | 为正确率任务增加请求边界暂停 | 已解决（2026-11-26：正确率任务在章节/请求边界暂停，GUI 与 sidecar 均生效） |
| L10 | 中 | CLI 按平台排序序号选课，序号随最近访问变化；时长页标记为 `[id:N]` 实为序号，易与真实课程 id 混淆 | `core/cli.py` `_resolve_course`；`tests/test_cli.py::test_course_selected_by_real_id`、黄金输出 | 显示真实课程 id 并支持按 id 选择 | 已解决（2026-11-26：CLI 显示真实 id，输入序号或真实 id 均可选课） |

## 3. 可靠性与性能

| 编号 | 优先级 | 限制与影响 | 依据 | 优化方向 | 状态 |
|---|---|---|---|---|---|
| L11 | 高 | 在途同步请求不可中断，停止延迟上限为一个请求超时（15 秒） | `core/http.py` `BUSINESS_TIMEOUT_SECONDS = 10.0`；登录仍为 15 秒；`tests/test_http.py::test_timeout_constants` | 请求级可取消或缩短超时 | 已缓解（2026-11-26：业务超时缩短至 10 秒，停止延迟上限 10 秒；tls_client 同步请求仍不可真正中断，真实网络极端慢响应未验证） |
| L12 | 中 | 请求经全局锁串行，`concurrency=0` 仅名义并发；批量耗时随章节数线性增长 | `core/tasks/duration.py` `_HTTP_LOCK`；2026-11-26 评估：tls_client 单会话并发安全未验证，多会话需重复登录并重新评估风控 | 评估安全并发度与限速策略 | 已接受（保持串行，优先会话与平台安全；复审条件：确认 tls_client 并发安全或引入多会话方案） |
| L13 | 高 | 会话失效仅在首个业务请求时自动重登一次；任务中途失效不续跑，已提交章节不回滚 | `core/http.py` 登录页检测与有界重登；`ui/app/core/core_runner.py` `_reauth`；`tests/test_http.py::SessionRecoveryTest`、`tests/test_ui_core_runner.py::test_relogin_when_session_expires_mid_task` | 任务内受限重登 + 幂等重试 | 已解决（2026-11-26：任务请求检测到登录页后重建会话并重试一次，最多重登 1 次；真实回归未触发失效场景） |
| L14 | 高 | CLI 密码明文回显 | `core/cli.py` `ask_password = getpass.getpass`；`tests/test_cli.py::test_password_is_read_with_getpass` | 改用 `getpass` | 已解决（2026-11-26：CLI 密码输入不回显，凭据不进入日志） |
| L15 | 中 | 无速率限制与验证码处理；是否触发平台风控未验证 | `core/tasks/accuracy.py` 章节间隔 1 秒；`_ensure_no_security_check`；`tests/test_accuracy.py::test_security_check_stops_task`、`tests/test_duration.py::test_security_check_stops_task` | 增加节流与人工介入开关 | 已缓解（2026-11-26：正确率章节节流 1 秒，检测到验证码立即停止并报错；真实风控阈值未验证） |
| L16 | 低 | 随机模式心跳「预计学习时长」取区间上限，显示值偏大 | `core/cli.py` `_expected_seconds`（随机取区间下界）；`tests/test_cli.py::test_expected_seconds_uses_random_lower_bound` | 按实际采样或区间下界显示 | 已解决（2026-11-26：随机模式按区间下界显示，心跳持续到任务结束） |
| L17 | 中 | GUI 关闭无强制终止超时；线程不结束则窗口保持打开 | `ui/app/main_window.py` `CLOSE_WAIT_MS` 与 `_on_close_timeout`；`tests/test_ui_main_window.py::test_close_timeout_can_force_exit` | 增加强制终止兜底与用户提示 | 已解决（2026-11-26：关闭等待 10 秒后弹窗确认，可选择强制退出） |

## 4. 验证覆盖

| 编号 | 优先级 | 限制与影响 | 依据 | 优化方向 | 状态 |
|---|---|---|---|---|---|
| L18 | 中 | 174 项测试默认全部为录制式假 Session + offscreen Qt，不触真实网络；真实接口行为变化无法被常规单测发现 | `tests/test_real_smoke.py`（默认跳过，启用后只读登录与课程列表；2026-11-26 实跑通过） | 引入可选的真实接口冒烟测试（凭据隔离） | 已解决（2026-11-26：新增环境变量启用的只读冒烟测试并实跑通过） |
| L19 | 中 | 真实回归未覆盖断网、会话过期、随机区间、停止时序等异常路径 | 新增随机时长、正确率暂停、验证码停止、会话重登与任务中途续登用例；真实断网/会话过期未执行 | 补断网、会话过期、随机区间、停止时序用例 | 已缓解（2026-11-26：离线场景覆盖扩大；真实网络故障注入仍未执行） |
| L20 | 低 | 无 CI，回归依赖手工执行 | `.github/workflows/ci.yml`（`python:3.9` 容器运行单测 + compileall）；fork 首次运行 run `45813138898` 成功 | 增加最小 CI：单测 + 3.9 语法检查 | 已解决（2026-11-26：推送至 fork 后 CI 实跑成功；过程中修复 `actions/setup-python@v5` 失败与无 PySide6 环境导入错误） |

## 5. 交付与运维

| 编号 | 优先级 | 限制与影响 | 依据 | 优化方向 | 状态 |
|---|---|---|---|---|---|
| L21 | 中 | 无日志落盘，仅 `print`/stdout；异常只能靠终端回看 | `core/logging.py`（GUI/CLI 文件日志，用户名脱敏）；`tests/test_logging.py` | 增加可选文件日志（凭据脱敏） | 已解决（2026-11-26：GUI 与 CLI 可写当日日志，密码不入日志，用户名脱敏） |
| L22 | 中 | Docker 镜像与 PyInstaller 产物未随修复重建 | `tools/build_docker.sh`；`Dockerfile`；镜像 `welearn-helper:20261126`、`welearn-helper:latest`（id `9207ebe460d5`） | 固化构建脚本与产物版本校验 | 已解决（2026-11-26：镜像构建成功，容器内 `import core.cli` 通过、`main.py` 菜单可启动；构建中发现 `requirement.txt` 缺 `typing_extensions` 致 `tls_client` 导入失败，已补齐；构建固化为 `tools/build_docker.sh`；WSL 未启用 docker 集成，本次经 Windows `docker.exe` 构建） |
| L23 | 低 | 本地领先 `origin/main` 31 个提交未 push（本次改动提交后继续增加）；README 快照手工维护 | 推送至 `fork`（`https://github.com/xj-hr/Welearn_helper.git`）`main`；`origin` 因账号 `xj-hr` 无写权限返回 403 | 按需 push；评估快照自动生成 | 已解决（2026-11-26：经用户确认改用 fork 远端并推送成功，`fork/main` 与本地一致；`origin/main` 仍未同步，属仓库权限限制，不是本地阻塞） |

## 汇总

| 类别 | 条目数 | 高 | 中 | 低 |
|---|---|---|---|---|
| 平台与环境 | 5 | 1 | 4 | 0 |
| 任务语义 | 5 | 2 | 3 | 0 |
| 可靠性与性能 | 7 | 3 | 3 | 1 |
| 验证覆盖 | 3 | 0 | 2 | 1 |
| 交付与运维 | 3 | 0 | 2 | 1 |
| 合计 | 23 | 6 | 14 | 3 |

## 状态分布

| 状态 | 数量 | 条目 |
|---|---|---|
| 已解决 | 18 | L1、L3、L4、L5、L6、L7、L8、L9、L10、L13、L14、L16、L17、L18、L20、L21、L22、L23 |
| 已缓解 | 3 | L11、L15、L19 |
| 已接受 | 2 | L2、L12 |
| 待优化 | 0 | 无 |
