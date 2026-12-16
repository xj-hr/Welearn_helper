# 缺陷追踪

更新：2026-12-16
代码基线：`c8083d2`（阶段 2A 已提交；阶段 2B D55–D59 修复在工作区待提交）
关联文档：交接快照见 `README.md`；工作规则见 `AGENTS.md`

## 状态定义

| 状态 | 含义 | 进入条件 |
|---|---|---|
| 待修 | 已确认存在，尚未处理 | 代码依据成立 |
| 处理中 | 正在修改 | 已开始改动 |
| 待确认 | 代码已改，等待验证 | 改动完成 |
| 已确认修复 | 验证通过 | 附命令与输出证据 |
| 未验证 | 分析成立但未实际触发 | 需标注「未验证」 |
| 已关闭 | 确认无需修复 | 必须写明原因 |

维护规则：

1. 修复提交必须回填「确认证据」，含命令、输出摘要与日期。
2. 未实际验证的项不得标为「已确认修复」。
3. 新增缺陷追加新编号，不复用旧编号；状态变更需同步本文件。
4. 级别定义：P1 影响正确性或稳定性；P2 影响可靠性或边界行为；P3 影响可维护性。

## 缺陷清单

| 编号 | 级别 | 缺陷 | 依据（文件:行） | 状态 |
|---|---|---|---|---|
| D0 | P0 | 登录密文时间戳取整错误，服务端返回 `code=-1, msg="请求参数无效"` | `core/http.py:38`（修复前）；`legacy/welearn_time.py:52`；`legacy/welearn_accuracy.py:30` | 已确认修复 |
| D1 | P1 | GUI 关闭时线程与请求竞态：2 秒后强关 session，worker 可能仍在运行 | `ui/app/core/core_runner.py:300-343`、`:62-63`；`ui/app/main_window.py:424-440` | 已确认修复 |
| D2 | P1 | 会话复用仅比对用户名，Cookie 失效后不会自动重登 | `ui/app/core/core_runner.py:116-142`、`:151-200`；`ui_sidecar.py:186-190`、`:241-248` | 已确认修复 |
| D3 | P1 | sidecar 课程与章节请求绕过 `HttpClient` 超时，可无限挂起；看门狗只报错不中断 | `ui_sidecar.py:56-70`、`:236-245`、`:536`、`:668-681` | 已确认修复 |
| D4 | P1 | 正确率成功判定用方式1（`setscoinfo`），与文档要求的方式2（`savescoinfo`）不一致，且丢失分项统计 | `core/tasks/accuracy.py:95-123`、`:209-213`；`docs/core-api-design.md:304`；`legacy/welearn_accuracy.py:215-240` | 已确认修复 |
| D5 | P1 | CLI 输出未对齐：心跳行缺失、单单元结束提示缺失、正确率汇总格式不同 | `legacy/welearn_time.py:347-352`、`:387`、`:393-400`；`core/cli.py:93-108`、`:181-205`、`:299-319`；`docs/core-api-design.md:403` | 已确认修复 |
| D6 | P2 | sidecar 停止正确率任务使用 `os._exit` 强退，跳过清理与后续事件 | `ui_sidecar.py:74-88`、`:107`、`:555-576`、`:589-599`、`:665-673` | 已确认修复 |
| D7 | P2 | 课程序号输入 0 时 `courses[-1]` 选中最后一门课程 | `core/cli.py:126-134`、`:236-244` | 已确认修复 |
| D8 | P2 | 登录重定向未解析相对 `Location`（当前平台返回绝对地址，未触发） | `core/auth.py:168-186` | 已确认修复 |
| D9 | P2 | prelogin 跳转参数按 `split("&")[4]/[6]` 位置硬编码 | `core/auth.py:110-118` | 已确认修复 |
| D10 | P2 | 仅登录有退避重试，课程与章节请求无重试 | `core/http.py:45-89`；`ui/app/core/core_runner.py:116-152`；`core/cli.py:114`、`:222` | 已确认修复 |
| D11 | P3 | 异步流程内调用同步 HTTP，`concurrency=0` 为名义并发且阻塞事件循环 | `core/tasks/duration.py:42-55`、`:82-170` | 已确认修复 |
| D12 | P3 | 取消仅在章节每秒循环与章节间检查，请求阻塞期间不可中断 | `core/cancel.py:63-79`；`core/tasks/duration.py:82-170`；`core/tasks/accuracy.py:73-100` | 已确认修复 |
| D13 | P3 | `_terminal_seen` 跨线程读写无同步（代码分析，未复现） | `ui/app/core/core_runner.py:8-10`、`:79-82`、`:236-239`、`:277`、`:319-322` | 已确认修复 |
| D14 | P3 | 文档漂移：测试数仍写 95（实际 127），`core/cli.py` 注释称入口未切换 | `AGENTS.md:76`；`docs/core-api-design.md:409`；`core/cli.py:1-5` | 已确认修复 |
| D15 | P3 | `requirement.txt` 含无用依赖：`asyncio`/`typing`（标准库）、`bs4`（无引用） | `requirement.txt:1-5` | 已确认修复 |
| D16 | P3 | 测试缺口：`tests/` 无 `ui_sidecar` 协议用例，CLI 输出无黄金文件对比 | `tests/test_ui_sidecar.py`、`tests/test_cli_golden.py`、`tests/golden/` | 已确认修复 |
| D17 | P3 | 正确率章节行格式与旧版不同：`detail` 不含正确率数值，旧版为 `正确率:100%  方式1:成功!!!  方式2:成功!!!` | `core/tasks/accuracy.py:114-123`；`core/cli.py:285-287`；`legacy/welearn_accuracy.py:214-240` | 已确认修复 |
| D18 | P2 | `requirement.txt` 缺 `typing_extensions`；`tls_client 1.0.1` 顶层导入即失败，干净安装与 Docker 镜像不可用 | `requirement.txt`；`tls_client/settings.py:1`；2026-11-26 容器复现 | 已确认修复 |
| D19 | P3 | 无 PySide6 环境导入 `tests.test_ui_main_window` 抛 `NameError: TaskMode`，UI 用例应为跳过而非报错，导致 CI 单测失败 | `tests/test_ui_main_window.py:8-16`；CI run `45812746333` | 已确认修复 |
| D20 | P1 | Windows 深色模式下任务配置页中间内容区整块纯黑，控件文字与卡片悬浮在黑底上 | `ui/app/theme.py` `_apply_palette` 与 `QScrollArea` 规则；`tests/test_ui_theme.py` | 已确认修复 |
| D21 | P1 | GUI 实测 4 项：模式卡片点击不刷新参数与摘要；章节全选无响应且摘要不更新；页头账号始终「未配置」；切换单元后摘要仍显示全部单元章节 | `ui/app/widgets/mode_card.py`；`ui/app/pages/config_page.py`；`ui/app/core/core_runner.py`；`ui/app/main_window.py`；对应 UI 测试 | 已确认修复 |
| D22 | P1 | 账号密码正确但刷新课程失败：日志 `PLATFORM_CHANGED: 预登录跳转参数缺失`，界面停留在「课程加载失败，修改账号后重试」 | `core/auth.py` prelogin 分支；`core/platform.py` `LOGIN_CALLBACK_MARKER`；`tests/test_auth.py` | 已确认修复 |
| D23 | P2 | 章节全部已完成时，默认「跳过已完成章节」使全部条目置灰；点击「全选」无反应，摘要保持「已选 0 / N 章」 | `ui/app/pages/config_page.py` `_set_all_chapters_checked`；`tests/test_ui_config_page.py` | 已确认修复 |
| D24 | P1 | `tls_client 1.0.1` 的 `execute_request` 只接受 `timeout_seconds`，传入 `timeout` 导致新电脑登录与课程刷新全部失败 | `core/http.py` `_detect_timeout_keyword`；`ui_sidecar.py` `_TimeoutSession`；`tests/test_http.py` `TimeoutKeywordTest` | 已确认修复 |
| D25 | P1 | 历史记录多实例/并发写入以旧快照覆盖其他账号或进程的记录（N1） | `core/history.py` `_locked_history`、`_file_lock`（`4394003`） | 已确认修复 |
| D26 | P1 | 配置页用户名变更后仍保留旧账号的课程/单元/章节，迟到的课程响应与预加载错误写回当前界面（N2） | `ui/app/pages/config_page.py` `_invalidate_account_target`；`ui/app/core/core_runner.py` `courses_ready_owned`/`prep_failed_owned`；`ui/app/main_window.py`（`06b138c`） | 已确认修复 |
| D27 | P1 | 任务中重登/认证/平台异常被章节级 `except Exception` 吞掉，记作单章失败后继续提交后续章节（N3） | `core/tasks/accuracy.py`、`core/tasks/duration.py` 章节异常分支重新抛出 `AuthError`/`PlatformChangedError`（`4394003`） | 已确认修复 |
| D28 | P2 | 单元/章节加载失败复用 `prep_failed`，界面清空已加载课程且无法区分失败阶段（N4） | `ui/app/core/core_runner.py` `units_failed`/`chapters_failed`；`ui/app/pages/config_page.py` `set_units_error`/`set_chapters_error`；`ui/app/main_window.py`（`06b138c`） | 已确认修复 |
| D29 | P2 | sidecar 看门狗在暂停期间仍按最后事件时间判定超时，暂停超过 30 秒被误报网络错误并请求停止（N5） | `ui_sidecar.py` `_watchdog_once`（`122c545`） | 已确认修复 |
| D30 | P2 | sidecar 正确率回退暂停在请求边界无状态与日志；暂停中停止需等轮询退出而非立即抛 `_TaskStopped`（N6） | `ui_sidecar.py` `_StoppableSession._check`（`122c545`） | 已确认修复 |
| D31 | P2 | settings/cache/history 接受 `NaN`/`Infinity` 非标准 JSON，整数溢出抛 `OverflowError`，损坏数据可致异常（N7） | `core/settings.py` `_reject_json_constant`；`core/cache.py`、`core/history.py`、`ui/app/pages/config_page.py` 数值转换（`4394003`） | 已确认修复 |
| D32 | P3 | 预登录 `Location` 查询串首参数带路径与 `?` 前缀，未剥离查询串导致 `code_challenge`/`state` 解析失败（N8） | `core/auth.py` prelogin 查询串解析（`4394003`） | 已确认修复 |
| D33 | P2 | 监控页暂停按钮仅时长任务显示，正确率任务运行时无法暂停（N9） | `ui/app/pages/monitor_page.py` `_apply_buttons`（`06b138c`） | 已确认修复 |
| D34 | P2 | 关闭等待超时选择继续等待后关闭状态与计时器未复位，再次关闭无法重新等待或触发超时确认（N10） | `ui/app/main_window.py` `closeEvent`、`_on_close_timeout`（`06b138c`） | 已确认修复 |
| D35 | P3 | 日志超过上限淘汰时仅删除 store 记录，日志页表格行残留导致行与数据错位（N11） | `ui/app/core/store.py` `log_trimmed`；`ui/app/pages/log_page.py` `_on_log_trimmed`（`06b138c`） | 已确认修复 |
| D36 | P2 | 幂等 GET 与登录接口遇到 429/5xx 或无效 JSON 不重试；POST 状态码重试语义未区分（N12） | `core/http.py` `RETRYABLE_STATUS_CODES`、`get_json`；`core/auth.py` 5xx 检查；`core/course.py` 改用 `get_json`（`4394003`） | 已确认修复 |
| D37 | P3 | 请求目标 URL、Referer/headers 与 meta 请求顺序缺少回归断言（N13） | `tests/test_accuracy.py` `test_request_targets_and_meta_sequence`（`4394003`） | 已确认修复 |
| D38 | P1 | 历史记录写入晚于 `finished` 信号，任务结束后界面历史刷新滞后（审计 D01） | `ui/app/core/core_runner.py` `_on_done`；`ui/app/main_window.py` `_on_runner_finished` | 已确认修复 |
| D39 | P1 | `reload_history` 不重新应用跳过过滤，已执行章节仍勾选并可重复提交（审计 D02） | `ui/app/pages/config_page.py` `reload_history`、`_apply_skip_filter` | 已确认修复 |
| D40 | P1 | 配置锁定后密码显示开关未复位，密码保持明文（审计 D03） | `ui/app/pages/config_page.py` `set_editable`、`_toggle_password` | 已确认修复 |
| D41 | P1 | 凭据文案声称仅内存保存且任务后清除，实际用户名落盘、密码仅在程序退出时释放（审计 D04） | `ui/app/main_window.py`；`ui/app/pages/config_page.py`；`ui/app/pages/settings_page.py`；`core/settings.py` | 已确认修复 |
| D42 | P1 | 最小窗口 1040×660 下监控章节表视口仅 20px，无法显示完整一行（审计 D05） | `ui/app/pages/monitor_page.py` `_build`、`_build_scroll_content`、`table.setMinimumHeight` | 已确认修复 |
| D43 | P1 | 单元/章节加载中仍可启动或入队，按全部章节执行或被静默忽略（审计 D06） | `ui/app/pages/config_page.py` `_request_units`、`_request_chapters`、`_collect_errors`、`_chapter_summary_text` | 已确认修复 |
| D44 | P1 | 根目录 `WelearnHelper-GUI.exe` 停留在 2026-11-27 旧构建且缺图标/版本资源（审计 D14） | `tools/build_gui_exe.ps1`；根目录 `WelearnHelper-GUI.exe` | 已确认修复 |
| D45 | P2 | 1040 宽度下配置页出现横向滚动，“日志”按钮被裁切（审计 D07） | `ui/app/pages/config_page.py` 参数面板双行布局、`_build_target_card` | 已确认修复 |
| D46 | P2 | 空课程列表残留“等待课程列表…”与旧章节清单（审计 D08） | `ui/app/pages/config_page.py` `set_courses`、`_refresh_courses` | 已确认修复 |
| D47 | P2 | 预加载旧课程单元响应覆盖当前课程；超时后旧课程响应仍被接受（审计 D09） | `ui/app/pages/config_page.py` `_courses_seq`/`_units_seq`；`ui/app/core/core_runner.py` tagged 信号；`ui/app/main_window.py` 接线 | 已确认修复 |
| D48 | P2 | “未开放”章节默认勾选并可启动，时长任务会执行未开放章节（审计 D10） | `ui/app/pages/config_page.py` `CHAPTER_VISIBLE_ROLE`、`_apply_skip_filter`；`core/tasks/duration.py` `_select_chapters` | 已确认修复 |
| D49 | P2 | 正确率模式“跳过已完成”语义不实，已完成章节显示成功且表格与汇总计数不一致（审计 D11） | `ui/app/core/core_runner.py` `_event_sink`；`ui/app/pages/config_page.py` `_on_mode_changed`、`_apply_skip_filter` | 已确认修复 |
| D50 | P2 | 日志筛选状态下“清空”误删全部日志，确认文案为“当前视图”（审计 D12） | `ui/app/pages/log_page.py` `_clear_logs`；`ui/app/core/store.py` `remove_logs` | 已确认修复 |
| D51 | P2 | 章节表以名称作键，同名章节互相覆盖（审计 D13） | `ui/app/core/contract.py` `ChapterRecord.chapter_id`；`ui/app/core/store.py`；`ui/app/pages/monitor_page.py`；`docs/ui-architecture.md` 第 7 节 | 已确认修复 |
| D52 | P2 | `一键启动.bat` 直接依赖 PATH 中未装依赖的 Windows Python，双击即报错（审计 D15） | `一键启动.bat` 解释器探测与中文指引 | 已确认修复 |
| D53 | P2 | 设置页维护仓库链接指向旧仓库、文案过时，关于页长 URL 被裁切（审计 D16、D17） | `ui/app/pages/settings_page.py`；`main.py` banner | 已确认修复 |
| D54 | P2 | QSS 缺少复选框/单选框/列表/工具按钮禁用态，锁定后外观不可辨（审计 D18） | `ui/app/theme.py` `:disabled` 规则与列表指示器样式 | 已确认修复 |
| D55 | P3 | 全局 8–10px 小字号可读性差，且无界面缩放基线（审计 D19） | `ui/app/theme.py` 全量字号下限 11px；`docs/ui-architecture.md` 6.4 | 已确认修复 |
| D56 | P3 | 监控页状态回退色硬编码 `#1B1F24`，未登记主题（审计 D20） | `ui/app/pages/monitor_page.py` 改用 `COLORS["text_primary"]` | 已确认修复 |
| D57 | P3 | 版本号多套来源、正确率 CLI 无 q 退出、薄壳提示“Press any key to exit”误导（审计 D21） | `core/version.py`；`main.py`、`core/cli.py`、`ui/app/pages/settings_page.py`、`welearn_*.py`、`tools/build_gui_*.ps1` | 已确认修复 |
| D58 | P3 | 时长模式仍显示方式1/方式2；说明列 ResizeToContents 挤压；跨页卡片编号重复（审计 D22） | `ui/app/pages/monitor_page.py`；`ui/app/pages/settings_page.py` 统一编号 01–13 | 已确认修复 |
| D59 | P3 | 设置/配置页打开目录无异常处理，失败无提示或弹全局异常（审计 D23） | `ui/app/core/path_actions.py` `open_directory`；`ui/app/pages/settings_page.py`、`config_page.py` | 已确认修复 |
| D60 | P2 | Windows UIA 将四个侧边导航按钮暴露为 `CheckBoxControl` 而非 Button/Tab 项；屏幕阅读器会播报为复选框（2026-12-17 Windows 人工验收发现） | `ui/app/main_window.py` 导航改为非 checkable + 动态 `active`/`accessibleDescription`；`ui/app/theme.py` `[active="true"]` 样式；`tests/test_ui_main_window.py` 断言；Windows UIA 复验四项均为 `ButtonControl` | 已确认修复（`a571115` 提交，后续候选 UIA 复验通过；331 项测试） |
| D61 | P2 | 中文界面确认/提示对话框使用 Qt 标准按钮，UIA 暴露英文 `Yes`/`No`；重置/停止等确认主按钮未显示动作文案（2026-12-17 补充验收在候选 `a571115` 发现） | 新增 `ui/app/widgets/dialogs.py` 统一 `confirm/warning/info`，自定义中文动作按钮与默认/取消/ESC 行为；`main_window.py`、`config_page.py`、`log_page.py`、`path_actions.py` 改用；相关测试断言 `accept_text`；Windows UIA 复验按钮为 `重置配置`/`取消` | 已确认修复（`792c947` 提交，最终候选 UIA 复验通过；331 项测试） |

## 已修复确认记录

### D0 登录密文时间戳取整错误

| 项 | 内容 |
|---|---|
| 根因 | `t1 = int((t0 / 100) * 100 + remainder)` 等价于 `t0 + remainder`，导致 `t1 % 100` 与校验余数不一致；服务端以 `请求参数无效` 拒绝 |
| 修复 | 改为 `int(t0 / 100) * 100 + remainder`，与 `common.js:10` 的 `Math.floor(T0 / 100) * 100 + remainder` 对齐；`legacy/` 两处同步 |
| 修复位置 | `core/http.py:38`；`legacy/welearn_time.py:52`；`legacy/welearn_accuracy.py:30` |
| 回归用例 | `tests/test_auth.py:118-137`（`CipherTextTest`，覆盖 `t0` 末两位 00/34/99） |
| 对照依据 | 浏览器实登捕获的 `pwd/ts` 满足 `ts % 100 == 余数`；程序旧值为 68 ≠ 34；篡改 `ts` 可复现 `请求参数无效`；修正后实登 `code=0` |

确认证据（2026-11-26，WSL）：

```text
$ python3 -m unittest discover -s tests -t .
Ran 96 tests in 2.452s
OK

$ python3 <py39 语法检查>
PY39_SYNTAX_OK

$ python3 <core.auth 真实登录>
CORE_LOGIN_OK
```

结论：D0 已确认修复，无回退。

### D4 正确率成功口径与分项统计

| 项 | 内容 |
|---|---|
| 成功口径 | 方式1（`setscoinfo`）与方式2（`savescoinfo`）均返回 `"ret":0` 才计章节成功 |
| 分项统计 | `SummaryEvent` 与 UI `Summary` 新增 `way1_succeeded/way1_failed/way2_succeeded/way2_failed`；CLI 输出「总计」分项；sidecar 解析与协议同步 |
| 修复位置 | `core/tasks/accuracy.py:114`、`:208-256`；`core/events.py:60-68`；`core/cli.py:257-262`；`ui/app/core/contract.py:141-149`；`ui/app/core/core_runner.py:92-101`；`ui/app/core/sidecar_client.py:212-220`；`ui/app/core/output_parser.py:71-80`、`:105-123`；`ui_sidecar.py:328-346`、`:516-545`；`ui/app/pages/monitor_page.py:151-169`、`:347-351` |
| 测试 | `tests/test_accuracy.py` 分项断言与「方式2失败判定」；`tests/test_cli.py` 分项输出断言；`tests/test_ui_main_window.py` 监控页分项展示断言 |
| 文档 | `docs/core-api-design.md:304`；`docs/ui-architecture.md:671`；`docs/defects.md` 本记录 |

确认证据（2026-11-26，WSL）：

```text
$ python3 -m unittest discover -s tests -t .
Ran 98 tests in 2.945s
OK

$ python3 <py39 语法检查>
PY39_SYNTAX_OK

$ python3 -m compileall -q ui ui_sidecar.py
UI_COMPILE_OK
```

结论：D4 已确认修复；CLI 心跳行、单单元结束提示等其余输出差异已由 D5 修复。

### D5 CLI 输出对齐

| 项 | 内容 |
|---|---|
| 心跳行 | `core/cli.py` 每秒输出 `\r预计学习时长 : N 已学习时长 : M`；N 取固定值或随机区间下界加 4 个请求间隔（L16 调整，原为随机上限），心跳持续到任务结束 |
| 单单元提示 | `core/cli.py:181-205` 非 0 单元结束后恢复「本单元结束！错误 : N个 / 第N个错误章节 / 回到选课处！！」，并回到选课循环；选 0 时输出最终汇总后退出 |
| 正确率汇总 | `core/cli.py:299-319` 恢复 printline、「全部完成!!」「总计」、方式1/方式2、GPLv3 三行与作者横幅 |
| 其余对齐 | 补回登录后、选课后「获取单元中...」、选单元后、输入正确率后的 printline；时长结束横幅的空行与缩进逐字节对齐 |
| 测试 | `tests/test_cli.py`（心跳、单单元提示、最终输出）、正确率汇总块格式 |

**后续有意变更（L8/L10/L16）**：CLI 课程行增加真实课程 id，选课支持 `q` 退出与按真实 id 输入；随机模式心跳预计值改为区间下界。黄金输出已同步更新，属于限制优化，不视为 D5 回退。

确认证据（2026-11-26，WSL）：

```text
$ python3 -m unittest discover -s tests -t .
Ran 99 tests in 2.729s
OK

$ python3 <py39 语法检查>
PY39_SYNTAX_OK

$ python3 <对比 legacy.output_results 与 core._print_errors>
EXACT_MATCH=True
```

结论：D5 已确认修复。正确率章节行仍未包含正确率数值，属 D17（P3），不阻塞本次对齐。

### D1 GUI 关闭竞态

| 项 | 内容 |
|---|---|
| 根因 | `shutdown()` 固定 `wait(2000)` 后直接关闭 session 并置空；worker 可能仍在使用会话，窗口销毁时 QThread 可能仍在运行 |
| 修复 | `CoreRunner.is_busy()` 覆盖 worker 未收尾阶段；`shutdown()` 在 worker 存在时仅请求停止，session 由 `_on_done` 在收尾后关闭；`MainWindow.closeEvent` 忙时忽略关闭事件，停止任务并在 `finished` 后重试关闭；关闭期间不再误报「任务线程意外结束」 |
| 修复位置 | `ui/app/core/core_runner.py:244`、`:300-343`；`ui/app/main_window.py:79`、`:410-440` |
| 测试 | `tests/test_ui_core_runner.py:154-177`（空闲关闭、忙碌延迟关闭）；`tests/test_ui_main_window.py:100-112`（关闭等待线程） |
| 限制 | 未设置强制终止超时；若线程永不结束，窗口保持打开。当前 HTTP 超时 15 秒、取消每秒检查，正常情况下可自行收尾 |

确认证据（2026-11-26，WSL，offscreen Qt）：

```text
$ python3 -m unittest discover -s tests -t .
Ran 102 tests in 3.041s
OK

$ python3 <py39 语法检查>
PY39_SYNTAX_OK

$ python3 -m compileall -q ui ui_sidecar.py
UI_COMPILE_OK
```

结论：D1 已确认修复，无回退。

### D2 会话失效自动重登

| 项 | 内容 |
|---|---|
| 根因 | 会话复用仅比较用户名；Cookie 失效后首个业务请求返回登录页，抛 `PlatformChangedError`，需重启程序 |
| GUI 修复 | 首个业务请求（courses/units/time/accuracy）遇到 `PlatformChangedError` 时重建 session、重新登录并重试一次（`core_runner.py:129-142`）；仅首请求重试，任务中途失效不自动重登，避免重复提交章节 |
| sidecar 修复 | `_ensure_login(force=True)` 与 `_load_courses_with_relogin`：prepare/start 拉取课程列表失败时重登一次（`ui_sidecar.py:186-190`、`:241-248`、`:285`、`:576`） |
| 测试 | `tests/test_ui_core_runner.py:160-175`（首次课程请求失效 → 重登 → 重试成功） |
| 限制 | 任务运行中途会话失效仍会上报错误，不自动续跑；已提交章节不回滚 |

确认证据（2026-11-26，WSL，offscreen Qt）：

```text
$ python3 -m unittest discover -s tests -t .
Ran 103 tests in 2.863s
OK

$ python3 <py39 语法检查>
PY39_SYNTAX_OK

$ python3 -m compileall -q ui ui_sidecar.py
UI_COMPILE_OK
```

结论：D2 已确认修复。

### D3 sidecar 请求超时与看门狗

| 项 | 内容 |
|---|---|
| 根因 | `_load_courses` 与 legacy 脚本直接调用 `session.get/post`，未传超时；看门狗超时后只发 `error` 事件，不请求停止 |
| 修复 | 新增 `_TimeoutSession`（`ui_sidecar.py:56-70`）为 legacy 会话注入 15 秒默认超时；登录后同时挂到 `welearn_time.session` 与 `welearn_accuracy.session`（`:236-239`）；`_load_courses`（`:245`）与正确率路径（`:536`）统一走该包装；看门狗超时后置 `CONTROL.stop=True` 并提示「已请求停止」（`:668-681`） |
| 测试 | `tests/test_ui_sidecar.py:23-42`（默认超时注入、显式超时保留） |
| 限制 | 正确率 legacy 流程无协作式停止点，看门狗置 stop 后仍依赖单请求 15 秒超时收尾；sidecar 协议级回归未覆盖（D16） |

确认证据（2026-11-26，WSL）：

```text
$ python3 -m unittest discover -s tests -t .
Ran 105 tests in 3.071s
OK

$ python3 <py39 语法检查>
PY39_SYNTAX_OK

$ python3 -m compileall -q ui ui_sidecar.py
UI_COMPILE_OK
```

结论：D3 已确认修复。

### D6 sidecar 正确率停止改为协作式

| 项 | 内容 |
|---|---|
| 根因 | 正确率 legacy 流程无协作检查点，停止分支直接 `os._exit`，跳过 summary、日志与清理 |
| 修复 | 新增 `_StoppableSession`（`ui_sidecar.py:74-88`），每次请求前检查 `CONTROL.stop` 并抛 `_TaskStopped`（`:107`）；`_run_accuracy` 安装该会话（`:555`），捕获后输出分项 summary 与 `cancelled` 状态并返回退出码 5（`:567-576`）；停止请求只发 `stopping`，不再强退（`:665-673`）；停止期间发生的请求异常也按取消处理（`:589-599`）；移除 `os` 依赖 |
| 测试 | `tests/test_ui_sidecar.py:47-79`（停止后请求抛错、停止控制不再强退） |
| 限制 | 停止生效于下一次请求边界；在途请求最长等待一个 15 秒超时（D3） |

确认证据（2026-11-26，WSL）：

```text
$ python3 -m unittest discover -s tests -t .
Ran 107 tests in 3.192s
OK

$ python3 <py39 语法检查>
PY39_SYNTAX_OK

$ python3 -m compileall -q ui ui_sidecar.py
UI_COMPILE_OK
```

结论：D6 已确认修复。

### D17 正确率章节行格式

| 项 | 内容 |
|---|---|
| 根因 | `_submit_chapter` 的 `detail` 只记录两种方式结果，未包含正确率数值，CLI 无法复刻旧版章节行 |
| 修复 | `detail` 改为 `正确率:%3s%%  方式1:x!!!  方式2:y!!!`（`core/tasks/accuracy.py:114-123`）；CLI 原有 `>>>>>>>>>>>>>>` 前缀不变，输出与旧版一致；GUI 章节说明列同步显示该格式 |
| 测试 | `tests/test_accuracy.py` 两个失败分支断言含「正确率:100%」；`tests/test_cli.py` 断言完整章节行 |
| 文档 | `docs/core-api-design.md:304` |

确认证据（2026-11-26，WSL）：

```text
$ python3 -m unittest discover -s tests -t .
Ran 107 tests in 3.094s
OK

$ python3 <py39 语法检查>
PY39_SYNTAX_OK
```

结论：D17 已确认修复。

### D12 取消检查粒度

| 项 | 内容 |
|---|---|
| 根因 | 时长任务仅在每秒循环与章节间检查取消，`asyncio.sleep(2s)` 与同步请求期间无法感知；正确率任务仅在章节间检查 |
| 修复 | 新增 `sleep_cancellable`（`core/cancel.py:63-79`），按 0.2 秒分段等待并检查取消；时长任务的 4 处等待改为分段检查（`core/tasks/duration.py:68-144`）；正确率在每次提交请求前检查取消（`core/tasks/accuracy.py:73-100`） |
| 测试 | `tests/test_duration.py` 的 `SleepCancellableTest`；`tests/test_accuracy.py` 的「提交请求间取消」用例 |
| 限制 | 在途同步请求无法中断，取消延迟上限为一次请求超时（15 秒）；已发出的提交不回滚 |

确认证据（2026-11-26，WSL）：

```text
$ python3 -m unittest discover -s tests -t .
Ran 110 tests in 3.156s
OK

$ python3 <py39 语法检查>
PY39_SYNTAX_OK
```

结论：D12 已确认修复。

### D7 课程序号 0 校验

| 项 | 内容 |
|---|---|
| 根因 | `courses[course_index - 1]` 在输入 0 时取 `courses[-1]`，静默选中最后一门课程 |
| 修复 | 时长与正确率入口均改为显式范围校验 `1 <= index <= len(courses)`，越界输出「课程序号异常」并返回退出码 2（`core/cli.py:126-134`、`:236-244`） |
| 测试 | `tests/test_cli.py` 时长与正确率各新增一个「序号 0 拒绝」用例 |
| 范围 | 仅修 core CLI；`legacy/` 未改，sidecar 代答始终传合法序号 |

确认证据（2026-11-26，WSL）：

```text
$ python3 -m unittest discover -s tests -t .
Ran 112 tests in 3.192s
OK

$ python3 <py39 语法检查>
PY39_SYNTAX_OK
```

结论：D7 已确认修复。

### D8 登录重定向相对地址

| 项 | 内容 |
|---|---|
| 根因 | 重定向循环直接把 `Location` 当作下一个 URL，相对地址缺少 scheme/host；登录响应 `data` 为绝对 URL 时前缀拼接会产生错误地址 |
| 修复 | `data` 以 `http://`/`https://` 开头时直接使用；重定向地址改用 `urljoin` 解析（`core/auth.py:168-186`） |
| 测试 | `tests/test_auth.py` 新增相对 `Location` 与绝对 `data` 两个用例 |
| 限制 | 真实平台当前返回绝对地址，相对场景仅单测覆盖 |

确认证据（2026-11-26，WSL）：

```text
$ python3 -m unittest discover -s tests -t .
Ran 114 tests in 3.116s
OK

$ python3 <py39 语法检查>
PY39_SYNTAX_OK
```

结论：D8 已确认修复。

### D9 prelogin 参数解析

| 项 | 内容 |
|---|---|
| 根因 | prelogin 的 `Location` 通过 `split("&")[4]`、`[6]` 按位置取 `code_challenge`/`state`，参数顺序变化或缺失即失败 |
| 修复 | 改为按键名提取（`core/auth.py:110-118`），保留原始百分号编码；缺少任一参数时抛 `PlatformChangedError("预登录跳转参数缺失")` |
| 说明 | 未使用 `parse_qs` 解码，避免改变 `state` 的双重编码语义 |
| 测试 | `tests/test_auth.py:131-157`（乱序参数成功、缺少参数报错） |

确认证据（2026-11-26，WSL）：

```text
$ python3 -m unittest discover -s tests -t .
Ran 116 tests in 3.083s
OK

$ python3 <py39 语法检查>
PY39_SYNTAX_OK
```

结论：D9 已确认修复。

### D10 业务请求有界重试

| 项 | 内容 |
|---|---|
| 根因 | `HttpClient` 无重试，仅登录通过 `LoginPolicy` 退避；课程与章节请求遇到一次瞬时网络错误即失败 |
| 修复 | `HttpClient` 增加 `retry_attempts`/`retry_delay`（默认 0，`core/http.py:45-89`）；GUI 与 CLI 任务客户端启用 2 次、间隔 0.5 秒（`core_runner.py:116-152`、`core/cli.py:114`、`:222`）；登录改用 0 重试客户端，避免与 `LoginPolicy` 叠加 |
| 测试 | `tests/test_http.py` 4 项：GET/POST 重试成功、默认不重试、重试耗尽后报错 |
| 限制 | 仅重试传输异常，响应体业务错误不重试；POST 依赖平台接口的状态设置语义，重复提交风险低但未在真实任务验证 |

确认证据（2026-11-26，WSL）：

```text
$ python3 -m unittest discover -s tests -t .
Ran 120 tests in 3.215s
OK

$ python3 <py39 语法检查>
PY39_SYNTAX_OK

$ python3 -m compileall -q ui ui_sidecar.py
UI_COMPILE_OK
```

结论：D10 已确认修复。

### D14 文档漂移

| 项 | 内容 |
|---|---|
| 漂移项 | `AGENTS.md` 仍写 63 core + 32 UI；`docs/core-api-design.md` 仍写 95 个测试；`core/cli.py` 注释称入口未切换 |
| 修复 | 更新 `AGENTS.md:76`、`docs/core-api-design.md:3`、`:409`、`core/cli.py:1-5`；测试数更新为 127（90 core/CLI/sidecar + 37 UI） |
| 说明 | 本次同步 D10–D16 后的实际状态 |

### D15 依赖清理

| 项 | 内容 |
|---|---|
| 根因 | `requirement.txt` 含 `asyncio`、`typing`（标准库，PyPI 同名包已弃用）与 `bs4`（全仓库无引用） |
| 修复 | 仅保留 `tls_client`；`requests` 亦无代码引用，一并移除，由 pip 按 `tls_client` 依赖解析 |
| 验证 | `grep` 确认无 `requests`/`bs4` 导入；`typing` 仅作为标准库导入 |
| 限制 | Docker 镜像未重新构建验证 |

### D16 测试缺口

| 项 | 内容 |
|---|---|
| sidecar 协议 | `tests/test_ui_sidecar.py` 新增 `ProtocolTest` 5 项：JSON 行结构、配置校验、范围归一化、缺凭据、未登录拉单元 |
| CLI 黄金输出 | 新增 `tests/test_cli_golden.py` 与 `tests/golden/cli_time_output.txt`、`cli_accuracy_output.txt`，覆盖时长与正确率全流程输出 |
| 归一化 | 心跳行按 `<HEARTBEAT>` 归一化，避免 `time.monotonic()` 抖动导致偶发失败 |
| 限制 | 未覆盖真实 `stdin` 读取循环与子进程协议往返 |

确认证据（2026-11-26，WSL）：

```text
$ python3 -m unittest discover -s tests -t .
Ran 127 tests in 3.069s
OK

$ python3 <py39 语法检查>
PY39_SYNTAX_OK

$ python3 -m compileall -q ui ui_sidecar.py
UI_COMPILE_OK
```

结论：D14、D15、D16 已确认修复。

### D11 同步请求阻塞事件循环

| 项 | 内容 |
|---|---|
| 根因 | `simulate_chapter` 在 `async` 流程内直接调用同步 `http.post`，单请求最长 15 秒阻塞事件循环；`concurrency=0` 仅任务层并发 |
| 修复 | 新增 `_post`（`core/tasks/duration.py:42-55`）：通过 `asyncio.to_thread` 在独立线程执行请求，并用进程内 `_HTTP_LOCK` 保持串行；请求顺序与会话安全不变，事件循环不再被阻塞 |
| 效果 | 心跳上报、取消检查与暂停轮询可在请求期间继续响应 |
| 测试 | `tests/test_duration.py` 新增「请求在非事件循环线程执行」用例 |
| 限制 | 请求仍为串行，名义并发语义保留；在途请求不可中断（D12） |

### D13 终态标记线程安全

| 项 | 内容 |
|---|---|
| 根因 | `_terminal_seen` 布尔值在 worker 线程写入、主线程启动前重置，缺少同步语义 |
| 修复 | 改为 `threading.Event`：worker 置位，`start_task` 启动前清除，判定用 `is_set()`（`ui/app/core/core_runner.py:8-10`、`:79-82`、`:236-239`、`:277`、`:319-322`） |
| 测试 | 现有完成、失败、关闭用例覆盖；未新增并发压测 |
| 说明 | D13 原为代码分析未复现，本次为防御性修复 |

确认证据（2026-11-26，WSL）：

```text
$ python3 -m unittest discover -s tests -t .
Ran 128 tests in 3.313s
OK

$ python3 <py39 语法检查>
PY39_SYNTAX_OK

$ python3 -m compileall -q ui ui_sidecar.py
UI_COMPILE_OK
```

结论：D11、D13 已确认修复。

### D18 依赖清单缺 typing_extensions

| 项 | 内容 |
|---|---|
| 根因 | `tls_client 1.0.1` 的 `settings.py` 顶层 `from typing_extensions import Literal, TypeAlias`，但其 wheel 元数据未声明该依赖；`requirement.txt` 仅列 `tls_client`，干净环境与 Docker 镜像导入 `core.http` 即失败 |
| 修复 | `requirement.txt` 追加 `typing_extensions`，与 PyInstaller 打包共用同一依赖清单 |
| 复现 | 修复前容器内 `python -c "import core.cli"` → `ModuleNotFoundError: No module named 'typing_extensions'`（`/usr/local/lib/python3.9/site-packages/tls_client/settings.py:1`） |
| 验证 | 重建镜像后容器内 `import core.cli, core.platform` 输出 `core-ok`；`main.py` 菜单正常输出 |
| 限制 | 仅验证 Python 3.9 + `tls_client 1.0.1` 组合 |

确认证据（2026-11-26）：

```text
$ docker run --rm welearn-helper:latest python -c "import core.cli, core.platform; print('core-ok')"
core-ok
```

结论：D18 已确认修复。

### D19 无 PySide6 环境 UI 用例导入失败

| 项 | 内容 |
|---|---|
| 根因 | `tests/test_ui_main_window.py` 的 `make_config(mode=TaskMode.TIME)` 在模块级求值默认参数，而 `TaskMode` 导入位于 `if HAS_QT:` 块内；未安装 PySide6 时 `TaskMode` 未定义，`unittest` 收集阶段直接报错 |
| 修复 | 将 `app.core.contract` 的类型导入移出 `HAS_QT` 条件（该模块不依赖 Qt），仅 Qt 与 `MainWindow` 导入保留在条件块内 |
| 验证 | `python:3.9` 容器内 `Ran 174 tests ... OK (skipped=50)`；WSL 内 `Ran 174 tests ... OK (skipped=1)` |
| CI | 修复后 run `45813138898` 结论 `success` |

结论：D19 已确认修复。

### D20 Windows 深色模式滚动区黑底

| 项 | 内容 |
|---|---|
| 根因 | `QScrollArea` 视口按调色板 `Base` 自绘背景；Windows 深色模式下 `Base` 为黑色，而 QSS 只把 `QScrollArea` 自身背景设为透明，视口未绘制浅色底 |
| 修复 | `ui/app/theme.py` 新增 `_apply_palette`，固定 `Window/Base/AlternateBase/Button/Text/ButtonText/Highlight/...` 为浅色；QSS 为 `QStackedWidget`、`QScrollArea` 及其视口容器显式设置 `@surface@` |
| 回归 | `tests/test_ui_theme.py` 新增 2 项：深色调色板下视口 `Base/Window` 仍为 `#F8F3E7`；样式表包含滚动区浅色规则 |
| 验证 | 模拟深色调色板 offscreen 渲染主窗口，像素采样内容区 `#f8f3e7`、侧栏 `#fbf8ef`；重新打包 exe 后窗口截图内容区为 `#F8F3E7`，原黑色区域消失 |
| 限制 | Windows 原生窗口截图的局部像素受 PrintWindow 与窗口超出屏幕影响，未作为判定依据 |

确认证据（2026-11-27，WSL）：

```text
$ QT_QPA_PLATFORM=offscreen python3 <深色调色板渲染脚本>
600,400 -> #f8f3e7
600,700 -> #f8f3e7
10,700 -> #fbf8ef
10,770 -> #fbf8ef

$ python3 -m unittest discover -s tests -t .
Ran 176 tests in 7.373s
OK (skipped=1)
```

结论：D20 已确认修复。

### D21 GUI 配置页交互状态不刷新

| 项 | 内容 |
|---|---|
| 现象 1 | 点击任务类型卡片主体后，参数面板与任务摘要仍停留在旧模式 |
| 根因 1 | `ModeCard.mousePressEvent` 仅 `setChecked`；`QButtonGroup.buttonClicked` 只响应用户直接点击单选按钮，卡片 `clicked` 又未接线；同时 `mousePressEvent` 与 `toggled` 重复发信号 |
| 修复 1 | `ModeCard` 只在选中状态变化时发 `clicked`；配置页连接两张卡片的 `clicked` 到 `_on_mode_changed`，移除重复的 `buttonClicked` 连接 |
| 现象 2 | 章节「全选/全不选」有时无响应，摘要不更新 |
| 根因 2 | `CoreRunner.request_chapters` 在 worker 忙碌时直接丢弃请求；切换单元后清单为空但按钮仍可点 |
| 修复 2 | `CoreRunner` 新增 `_pending_query`：忙碌时保留最后一次查询，在 `_on_done` 续跑，`shutdown` 清空；配置页在章节加载完成前禁用全选/全不选 |
| 现象 3 | 页头账号始终显示「账号 未配置」 |
| 根因 3 | 账号徽章只监听 `store.config_changed`，而配置页编辑用户名不会更新 store 配置 |
| 修复 3 | 配置页新增 `account_changed` 信号，用户名变化即发出；主窗口连接并初始化徽章 |
| 现象 4 | 选择某个单元并全选后，摘要显示全部单元的章节统计 |
| 根因 4 | 章节摘要与 `_selected_chapter_ids` 只读列表，不校验列表是否属于当前课程/单元；迟到的全单元结果可能覆盖当前选择 |
| 修复 4 | 记录 `_chapters_target`，新增 `_chapters_current` 校验；全选、摘要与 `build_config` 均只采用当前目标的清单 |
| 测试 | 新增 6 项用例：模式卡片切换、章节按钮加载态、陈旧全单元结果、账号信号、页头徽章跟随输入、忙碌查询续跑 |
| 验证 | `Ran 182 tests ... OK (skipped=1)`；离屏模拟四个场景输出符合预期 |
| 限制 | 未在真实账号下逐项点击验证；真实任务会写入平台数据，需另行授权 |

确认证据（2026-11-27，WSL offscreen）：

```text
MODE 学习时长 | 30 秒 · 固定 | stack 1
MODE2 完成度与正确率 | 100% · 固定 | stack 0
CHAPTERS Unit 01　U1 | 已选 2 / 2 章 | all_enabled True
ALLUNITS 全部单元 | 已选 2 / 2 章
SWITCH Unit 02　U2 | 全部章节 | count 0 | all_enabled False
UNIT2 Unit 02　U2 | 已选 1 / 1 章
CHIP 账号 2***2

$ python3 -m unittest discover -s tests -t .
Ran 182 tests in 9.324s
OK (skipped=1)
```

结论：D21 已确认修复。

### D22 登录回调超时后 prelogin 参数缺失

| 项 | 内容 |
|---|---|
| 现象 | 账号密码正确，GUI 刷新后课程显示「课程加载失败，修改账号后重试」；日志为 `PLATFORM_CHANGED: 预登录跳转参数缺失` |
| 根因 | 登录 POST 成功后，跟随跳转链中的 `http://welearn.sflep.com/user/loginredirect.aspx` 临时超时；此时 welearn 已建立登录会话，重试时 `prelogin` 直接跳回该回调地址，不再携带 `code_challenge/state`，代码将其误判为平台结构变化；`PlatformChangedError` 不参与重试，界面停留在失败态 |
| 修复 | `platform.py` 新增 `LOGIN_CALLBACK_MARKER = "loginredirect.aspx"`；`auth.py` 识别该回调时记录「登录成功（会话已存在）」并返回；若会话实际无效，现有 `HttpClient.reauth` 与 `_with_relogin` 会用新会话重建并重试 |
| 测试 | 新增 2 项：prelogin 直接返回回调视为已登录；回调超时后重试只 POST 一次并成功 |
| 验证 | `Ran 184 tests ... OK (skipped=1)`；本地 prelogin 探测仍返回带参数跳转，业务链路未变 |
| 限制 | 未使用真实账号复验（需凭据）；若平台改用其他回调地址，需同步更新 `LOGIN_CALLBACK_MARKER` |

确认证据（2026-11-27，用户日志与本地测试）：

```text
2026-11-27 01:22:01 WARNING 登录 网络异常，2.0 秒后重试（1/3）：
GET http://welearn.sflep.com/user/loginredirect.aspx 失败：context deadline exceeded
2026-11-27 01:22:03 ERROR 任务 PLATFORM_CHANGED: 预登录跳转参数缺失

$ python3 -m unittest tests.test_auth
Ran 14 tests ... OK

$ python3 -m unittest discover -s tests -t .
Ran 184 tests in 7.987s
OK (skipped=1)
```

结论：D22 已确认修复。

### D23 已完成章节导致全选无响应

| 项 | 内容 |
|---|---|
| 现象 | 所选单元章节全部标记「已完成」且「跳过已完成章节」默认勾选时，章节全部置灰；点击「全选」无任何变化，右侧任务摘要仍为「已选 0 / N 章」 |
| 根因 | 跳过过滤会禁用已完成章节，全选只作用于可用项；当全部章节都不可用时，全选成为空操作且没有反馈 |
| 修复 | `_set_all_chapters_checked(True)` 检测到列表非空但无可用项时，先取消「跳过已完成章节」再执行全选；勾选框、章节状态与任务摘要同步刷新 |
| 行为说明 | 全选会自动关闭跳过过滤；如需仍然跳过已完成章节，可重新勾选该选项 |
| 测试 | 新增用例：全部章节已完成时点击全选，跳过选项关闭，摘要变为「已选 2 / 2 章」，`build_config` 的 `chapter_ids` 包含全部章节 |
| 验证 | `Ran 185 tests ... OK (skipped=1)`；`compileall` 通过 |
| 限制 | 未在真实账号下复验该点击路径 |

确认证据（2026-11-27，WSL）：

```text
$ python3 -m unittest tests.test_ui_config_page
Ran 19 tests ... OK

$ python3 -m unittest discover -s tests -t .
Ran 185 tests in 8.078s
```

结论：D23 已确认修复。

### D24 tls_client 1.0.1 超时参数不兼容导致登录请求全部失败

| 项 | 内容 |
|---|---|
| 现象 | 新电脑运行最新版 GUI，启动正常，但刷新课程持续失败；日志为 `NETWORK_ERROR: GET ... 失败：Session.execute_request() got an unexpected keyword argument 'timeout'` |
| 根因 | `core/http.py` 的 `HttpClient` 对所有请求传入 `timeout`；`tls_client 1.0.1` 的 `execute_request` 只接受 `timeout_seconds`，2.0.0 两者都接受。`requirement.txt` 锁定 1.0.1 后该差异暴露，开发机 WSL 使用 2.0.0 未触发 |
| 修复 | `core/http.py` 新增 `_detect_timeout_keyword`，按 `execute_request` 签名选择 `timeout_seconds` 或 `timeout`；`reauth` 替换会话后重新检测；`ui_sidecar._TimeoutSession` 同步改为注入 `timeout_seconds` |
| 测试 | 新增 `TimeoutKeywordTest` 2 项；更新 sidecar 超时用例 2 项；`Ran 218 tests ... OK (skipped=1)` |
| 验证 | Windows 构建 venv（tls_client 1.0.1）真实请求 `PRELOGIN_URL` 返回 `302` 与 SSO 授权地址；新 exe 构建自检通过 |
| 限制 | 未使用真实账号在打包后的 exe 中复验登录与课程刷新 |

确认证据（2026-11-27，用户日志与本地实测）：

```text
2026-11-27 13:54:57 ERROR 任务 NETWORK_ERROR: GET https://welearn.sflep.com/user/prelogin.aspx?
loginret=http://welearn.sflep.com/user/loginredirect.aspx 失败：
Session.execute_request() got an unexpected keyword argument 'timeout'

$ python check_prelogin.py
tls_client: 1.0.1
status: 302
location: https://sso.sflep.com/idsvr/connect/authorize?...

$ python3 -m unittest discover -s tests -t .
Ran 218 tests in 9.356s
OK (skipped=1)
```

结论：D24 已确认修复，待故障机用真实账号复验。

### B1–B4 批次修复（N1–N13 → D25–D37）

| 项 | 内容 |
|---|---|
| 提交 | `4394003`（B1–B2：D25、D27、D31、D32、D36、D37）；`06b138c`（B3：D26、D28、D33、D34、D35）；`122c545`（B4：D29、D30） |
| 修复概要 | 历史写入前重载并合并、进程内与跨进程文件锁；账号变更清空目标并按账号归属响应；重登与平台异常不再降级为章节失败；单元/章节错误分阶段上报并保留已加载课程；sidecar 暂停期间跳过看门狗超时并刷新时间；正确率回退暂停在请求边界发状态与日志；拒绝 NaN/Infinity 并处理整数溢出；预登录查询串剥离路径；监控暂停按钮按任务状态显示；关闭超时拒绝后可重新计时；日志淘汰同步删表格行；幂等 GET 与登录 5xx/429 及 JSON 解析受控重试，POST 不重试状态码；补请求目标序列断言 |
| 新增用例 | 测试数 233 → 268（+35）：`test_stale_instance_merges_before_write`、`test_concurrent_stores_keep_all_accounts`、`test_prelogin_first_param_challenge_and_state`、`test_get_retries_transient_status_then_succeeds`、`test_post_does_not_retry_http_status`、`test_invalid_json_retries_then_succeeds`、`test_username_change_invalidates_loaded_courses`、`test_units_failure_emits_units_signal`、`test_monitor_pause_visible_for_both_modes`、`test_close_retry_after_declined_timeout`、`test_log_limit_keeps_table_in_sync`、`WatchdogTest` 3 项、`test_pause_emits_state_and_resume_continues`、`test_stop_while_paused_raises_without_request` 等 |
| 限制 | 尚未用真实账号与真实 GUI 逐项复验；跨进程锁的 Windows `msvcrt` 分支未在 Windows 实跑（未验证） |

确认证据（2026-12-16，WSL Python 3.12.3）：

```text
$ python3 -m unittest discover -s tests -t .
Ran 268 tests in 13.042s
OK (skipped=1)
```

结论：D25–D37 已确认修复。

### UI 审计阶段 1 P1 修复（审计 D01–D06、D14 → D38–D44）

| 项 | 内容 |
|---|---|
| 提交 | 工作区未提交（基线 `a07c25d`） |
| 修复概要 | 历史记录保存移到 `finished` 信号之前；`reload_history` 重新应用跳过过滤与选中态；锁定配置强制恢复密码掩码；凭据文案改为“用户名与执行记录本地保存、密码不写入磁盘/日志”；监控内容放入滚动区并给章节表设最小高度 180；单元/章节加载中阻止启动与入队并显示加载摘要；根目录 GUI 构建脚本补齐图标、版本资源、assets 与归档校验，重建 0.4.0 exe |
| 新增用例 | 测试数 268 → 275（+7）：`test_history_saved_before_finished_signal`、`test_reload_history_reapplies_skip_filter`、`test_lock_masks_password_when_visible`、`test_units_loading_blocks_start`、`test_chapters_loading_blocks_start_and_enqueue`、`test_monitor_table_usable_at_min_window`、`test_credential_copy_does_not_overpromise` |
| 限制 | 真实登录、心跳与正确率提交未执行；新根目录 exe 仅通过构建自检与元数据/归档校验，尚未在干净 Windows 复验；用户确认的干净 Windows 真实任务验证针对修复前的 release 包 exe |

确认证据（2026-12-16，WSL Python 3.12.3 + Windows PowerShell）：

```text
$ python3 -m compileall -q ui ui_sidecar.py
(exit 0)

$ python3 -m unittest discover -s tests -t .
Ran 275 tests in 15.100s
OK (skipped=1)

offscreen 1040x660 监控页：
monitor 1040x660: table minH 180 viewport 720 158 scroll 2
monitor scrollarea [(535, 191)]
echo before lock EchoMode.Normal
echo locked EchoMode.Password show checked False

PowerShell 根目录 exe：
root_exe size=54525905 FileVersion='0.4.0' ProductVersion='0.4.0' sha256=8934C2C2EDAA7540839A6C54F78B8278BE127083770F8196B506AD31BC3BCDBA
release_exe size=54526190 FileVersion='0.4.0' sha256=6845C2B15C890201DB74E099D6B6286118040441BEE513EACFBD18E31AC8335F（未改动）
```

结论：D38–D44 已确认修复；D44 的新根目录 exe 干净 Windows 复验待 V2 后续阶段执行。

### UI 审计阶段 2A P2 修复（审计 D07–D13、D15–D18 → D45–D54）

| 项 | 内容 |
|---|---|
| 提交 | 工作区未提交（基线 `4bf622a`） |
| 修复概要 | 参数面板改双行布局消除 1040 宽度横向滚动；空课程列表清空单元/章节；课程/单元预加载加入 generation 标签与课程归属校验，超时后丢弃旧响应；未开放章节禁用且不选中，时长任务跳过未开放章节；正确率已完成章节映射为 skipped/已完成、隐藏跳过开关；日志清空仅删当前筛选结果；章节行按 `chapter_id` 键控；`一键启动.bat` 增加解释器探测与中文提示；设置页链接/文案修正、长 URL 改短名称+tooltip+换行；补齐禁用态 QSS 与列表指示器样式 |
| 新增用例 | 测试数 275 → 290（+15）：`test_config_page_no_horizontal_scroll_at_min_window`、`test_empty_course_list_clears_units_and_chapters`、`test_stale_units_ignored_by_course_and_generation`、`test_timeout_discards_late_courses_response`、`test_hidden_chapters_disabled_and_not_selected`、`test_accuracy_mode_hides_skip_and_always_filters_completed`、`test_refresh_clears_chapters_while_loading`、`test_accuracy_completed_chapter_maps_to_skipped`、`test_tagged_prep_responses_carry_request_id_and_course`、`test_same_name_chapters_with_different_ids_stay_separate`、`test_clear_filtered_logs_preserves_hidden`、`test_skips_invisible_chapters`、`test_maintainer_link_and_copy_updated`、`test_about_links_wrap_and_show_short_names`、`test_disabled_states_styled` |
| 限制 | 真实登录、心跳与正确率提交未执行；D52 仅验证本机无依赖时的提示路径，未在安装好依赖的 Windows 环境复验批处理启动 `main.py`；设置页长链接的富文本渲染未在 Windows 真机复核 |

确认证据（2026-12-16，WSL Python 3.12.3 + Windows PowerShell/cmd）：

```text
$ python3 -m compileall -q ui ui_sidecar.py
(exit 0)

$ python3 -m unittest discover -s tests -t .
Ran 290 tests in 24.653s
OK (skipped=1)

offscreen 1040x660 配置页：
config 1040: viewport 484 hmax 0 log_right 462 container 484
同名章节：same-name store count 2 table rows 2

$ cmd /c "cd /d F:\Welearn_helper && (echo 0)|一键启动.bat"
未找到已安装依赖的 Python（缺少 tls_client）。
请先执行：python -m pip install -r requirement.txt
然后重新双击本脚本，或使用已配置依赖的 Python 3 运行 main.py。
请按任意键继续. . .
```

根目录 exe 重建复验（2026-12-16）：

```text
root_exe size=54529164 mtime=2026-12-16 22:32:29 FileVersion='0.4.0' ProductVersion='0.4.0'
sha256=455D18D901FE601217EDF8EA5EEECE69FB8B303C01B4DAFCB5E28590F9AFC87F
release_exe size=54526190 sha256=6845C2B15C890201DB74E099D6B6286118040441BEE513EACFBD18E31AC8335F（未改动）
archive_entries=3
smoke=OK alive=True log_file=True version_marker=True frozen_marker=True tls_marker=True
```

结论：D45–D54 已确认修复；根目录 exe 已包含阶段 2A 修复并通过元数据/归档/offscreen 启动复验，`release` 包 exe 未重建。

### UI 审计阶段 2B P3 修复与系统补盲（审计 D19–D23 → D55–D59 + S1–S7）

| 项 | 内容 |
|---|---|
| 提交 | 工作区未提交（基线 `c8083d2`） |
| 修复概要 | 字号下限 11px；监控页主题色；版本单一来源与 CLI q 退出/薄壳文案；监控页方式字段隐藏、说明列固定初宽+tooltip、卡片编号统一 01–13；统一目录打开异常处理；新增焦点可见 QSS 与关键控件 accessibleName；诊断复制 home 路径脱敏；CI 增加 Python 3.12 UI job |
| 系统补盲 | S1 状态矩阵 10 状态 × 按钮/编辑性/守卫测试；S2 焦点/无障碍名测试（真实 UIA/Narrator 待真机）；S3 `docs/ui-threat-model.md` + 脱敏/并发迁移测试；S4 `docs/ui-perf-baseline.md` + 性能阈值测试；S5 双实例/旧格式/损坏备份测试；S6 认证/平台/超时/未知错误 UI 提示与恢复测试；S7 文案/版本/颜色扫描与 CI UI job |
| 新增用例 | 测试数 290 → 317（+27），覆盖状态矩阵、性能、脱敏、打开目录失败、CLI q、版本/文案扫描、焦点/字号/唯一编号、故障文案等 |
| 限制 | 真实登录/心跳/提交未执行；Windows Inspect.exe/Narrator、100%/125%/150% DPI 与目标用户测试未执行；性能为 WSL offscreen 单次测量；settings/cache 多实例仍为 last-write-wins |

确认证据（2026-12-16，WSL Python 3.12.3 + Windows PowerShell）：

```text
$ python3 -m compileall -q ui ui_sidecar.py core
(exit 0)

$ python3 -m unittest discover -s tests -t .
Ran 317 tests in 5.755s
OK (skipped=1)

offscreen 验证：
qss font sizes: min=11 max=27
config 1040: hmax=0 log_right=462 viewport=484
monitor 1040: viewport_h=158 way_hidden=True
section indices: ['01','02','03','04','05','06','07','08','09','10','11','12','13']

根目录 exe 重建复验：
root_exe size=54530525 FileVersion='0.4.0' ProductVersion='0.4.0'
sha256=47E8AE864DB7026E19D532EC813EFECDD5A92E2A7A04E7D1C0B0C87221057326
archive_entries=3
smoke=OK alive=True log=True version=True frozen=True
```

结论：D55–D59 已确认修复；S1–S7 自动化检查通过；外部 UIA/DPI/用户测试待真机执行。

### 阶段 3A 体验改造（UA-01、UA-03、UA-04、UA-05、UA-06、UA-07）

| 项 | 内容 |
|---|---|
| 提交 | 工作区未提交（基线 `b9e3fb7` + 验收方案包文档 + 阶段 3A 改动） |
| UA-01 首次引导 | 配置页摘要栏可垂直滚动并显示动态“下一步”引导；开始按钮禁用时 tooltip/accessibleDescription 显示原因；`build_config(show_errors=True)` 自动滚动并聚焦首个错误字段（用户名/密码/课程/单元/章节/参数） |
| UA-03 危险确认 | 停止任务确认（含“已提交章节不回滚”，队列运行时说明队列清空）、清空队列确认、重置配置确认；取消不改变状态 |
| UA-04 状态反馈 | 配置页 `running_hint` 按 STARTING/RUNNING/PAUSING/PAUSED/STOPPING 显示不同提示；监控页新增状态横幅，终态显示成功/失败/跳过计数与下一步建议 |
| UA-05 错误恢复 | 配置页课程/单元/章节错误显示“重新刷新课程/重新加载单元/重新加载章节”与“查看日志”；监控页错误摘要显示“返回配置重试/查看运行日志”，分别切回配置页/日志页 |
| UA-06 导航上下文 | 页头开始按钮仅在任务配置/运行监控页显示；日志/设置页可启动态显示“返回配置”；新增 `Ctrl+1..4` 切页、`Ctrl+Return` 开始快捷键 |
| UA-07 凭据体验 | 账号卡新增“清除密码”按钮（仅清空密码并复位掩码/显示态）；重置配置需确认并说明不删除本地执行记录与日志 |
| 新增用例 | 测试数 317 → 330（+13）：下一步引导与禁用原因、两处错误滚动聚焦、清空队列确认、重置确认、清除密码、运行提示随状态、错误重试/日志入口、停止/队列停止确认、页头页面上下文、快捷键、监控状态横幅与错误入口 |
| 限制 | 确认框与快捷键仅 offscreen 自动化验证；真实 Windows 键盘/确认框交互与 UIA 读取待真机验收；阶段 3B 未开始 |

确认证据（2026-12-16，WSL Python 3.12.3 + Windows PowerShell）：

```text
$ python3 -m compileall -q ui ui_sidecar.py core
(exit 0)

$ python3 -m unittest discover -s tests -t .
Ran 330 tests in 6.338s
OK (skipped=1)

offscreen 1040x660：
config1040 hmax=0 log_right=462 viewport=484
nextstep geom 246 44 sizeHint 251 44 hfw 44
card 284 369
next_step: 下一步：填写账号与密码，然后点击“刷新”加载课程。

根目录 exe 重建复验：
root_exe size=54538559 FileVersion='0.4.0' ProductVersion='0.4.0'
sha256=CB0C84F46106FFC6EE6A2FA26DBEE8AF1C1E607C5336C2C5E00FE1D87D546248
archive_entries=3
smoke=OK alive=True log=True version=True frozen=True
```

结论：阶段 3A（UA-01/03/04/05/06/07）已落地并完成自动化/offscreen/根 exe 复验；阶段 3B 等待外部验收通过后执行。

### Windows 人工验收（2026-12-17 候选包）

- 候选包先提交验收文档 `4d8fd83` 后重建：release exe 54,537,906 字节，SHA256 `1fd07913…20599b40d`（完整值见记录），zip 54,181,098 字节 SHA256 `8d2bb909…5903fedda`，SOURCE 提交 `4d8fd83c34ef8e37436e47b38002be7e010a45f0`，签名 `NotSigned`；新候选 UIA 复验通过（同前结果）。
- 本机 Windows 11 26200、AppliedDPI=144（150%）原生启动与 UIA 初始页/四页导航通过（密码 `IsPassword=True`；隔离 APPDATA 下日志无输入密码）；详细逐项结果见 `docs/windows-acceptance-record-2026-12-17.md`。
- 新增 D60（P2，开放）：导航按钮在 UIA 中为 `CheckBoxControl`；待修复或书面接受。
- 阻塞：无授权测试账号，B/D 核心真实任务未执行；非干净 Windows、100%/125% DPI、Narrator/Inspect 人工操作、双实例/故障注入与 3–5 名用户测试未执行；Go/No-Go **未通过**。

### D60 修复复验（2026-12-17）

- D60 修复：四个导航按钮改为非 checkable `QPushButton`，`QSS` 使用 `QPushButton#NavButton[active="true"]`，`_switch_page` 设置 `active` 与 `accessibleDescription`（当前页面/切换页面）；移除 `QButtonGroup`。
- 自动化：`python3 -m unittest discover -s tests -t .` → 331 项通过，1 项跳过。
- Windows 原生 UIA（150%，AppliedDPI=144）：导航项类型均为 `ButtonControl`（原 `CheckBoxControl`），四页点击切换成功；密码 `IsPassword=True`；隔离日志 597 字节无密码；残留进程 0。
- D60 候选包（按 `a571115c140174f95ab7d1c91553b4a0f93cdd2d` 重建）：release exe 54,538,874 字节 SHA256 `4be5e9b41800902823249c039eacda588de0fffa0567732ecd64d2f533b7abde`；zip 54,182,330 字节 SHA256 `81d3a726024542ee9bfc606b6dc1170aabe615b0ff41405a7c895ea7caa965aa`；根 exe 54,537,680 字节 SHA256 `87BE8BE644DB432539D46B93D7B1681CE299A18F75B5DCF31E2ED8129E7EDDF2`；`SOURCE.txt` 同步为 `a571115...`；签名 `NotSigned`。UIA 复验：四条导航 `ButtonControl`、四页点击成功、密码 `IsPassword=True`、隔离日志 597 字节无密码、残留 0。

### D61 修复与补充验收（2026-12-17 00:44–00:57）

- 补充验收发现 D61（P2）：候选 `a571115` 的重置确认框 UIA 按钮为英文 `Yes`/`No`；修复前 `title=Welearn Helper`，按钮 `Yes`/`No`。
- 修复：新增 `ui/app/widgets/dialogs.py`（`confirm/warning/info`），所有确认/提示改为自定义中文动作按钮；替换 `main_window.py` 停止/强制退出、`config_page.py` 清空队列/重置配置、`log_page.py` 清空/导出提示、`path_actions.py` 目录警告。更新测试 patch 目标并断言 `accept_text`（停止任务/清空队列/重置配置/清空日志）。
- 自动化：`python3 -m compileall -q ui ui_sidecar.py core` + `unittest` → 331 项通过，1 项跳过；Python 3.9 语法检查 `ast.parse(feature_version=(3,9))` → 0 错误。
- 最终候选（按 `792c9477b88d42664383a60613e8d6b7e59d710d` 重建，含 D61 + Py3.9 测试导入修复）：release exe 54,539,037 字节（2026-12-17 00:57:15）SHA256 `92ef7c1815e5e254faaf3fb682cf4e6922e6d964f119b34475702c1234e16adb`；zip 54,182,481 字节 SHA256 `810106594c56ce1c22ba00dccc1c1e9190fc53e34706401eac64f874b72057a5`；`SOURCE.txt`/`CHANGELOG.md` 同步为 `792c947...`；根 exe 54,539,015 字节 SHA256 `08FBF9A7...`；签名 `NotSigned`；最终候选 UIA 复验含重置框按钮 `重置配置`/`取消`、导航 4 个 `ButtonControl`、诊断复制 416 字符脱敏、日志无密码、残留 0。
- CI：推送 `792c947` 后 GitHub Actions run `49852511093`：`ui` success、`test`（Python 3.9）success（前一 run `49849257231` 的 `tests/test_ui_state_matrix.py` TaskState NameError 已修复）。
- 当前结论：D60/D61 均已确认修复；CI 通过；仍未 Go 的仅为外部项（干净 Windows、真实系统三档 DPI、Narrator 语音、授权账号真实任务 B/D、3–5 名用户测试、签名）。
- 补充验收结果（root/release 原生 UIA，隔离 APPDATA）：
  - A5：最小化矩形 `[-31999,-31999,1770,1170]` → 还原 `[396,183,1770,1170]`，进程存活。
  - C3 Tab 顺序：`用户名 → 密码 → 显示或隐藏密码 → 历史账号 → 清除密码 → 完成度与正确率 → 课程`。
  - C7 缩放：系统 150% 窗口 1770×1170；`QT_SCALE_FACTOR=0.6666667` → 1180×780，`0.8333333` → 1474×974（Qt 缩放模拟，非改系统 DPI）。
  - D5 诊断复制：378–416 字符，含 `0.4.0`、`运行方式: 打包`、`tls_client: 1.0.1`、签名行；`C:\Users\***` 脱敏；不含真实用户名、home 路径或虚拟密码。
  - D8 双开：共享隔离 APPDATA 启动两个实例，2 个 MainWindow、均存活、只生成日志；未执行任务保存冲突（需真实任务）。
  - D9 损坏数据：坏 `settings.json`/`history.json` 启动存活，两份 `.corrupt-*.bak` 均生成，日志生成（settings 默认在内存中，未写回）。
  - E3 残留：`HKCU/HKLM\Software\WelearnHelper` 不存在，无服务，无卸载器；手动删除 exe 与 `%APPDATA%\WelearnHelper`。
  - A2/Clean：`WindowsSandbox.exe` 不存在，无干净 VM；干净 Windows 复验未执行。
  - C5/C8 运行中与 Narrator：真实账号环境变量 `WELEARN_REAL_USERNAME/PASSWORD` 不存在，未执行真实登录/任务/B1–B12/D1–D3/D6/E2；Narrator 语音未验收。
- CI：推送 `2bf987d` 后 GitHub Actions run `49849257231`：`ui` job success；`test` job（Python 3.9）failure，原因是 `tests/test_ui_state_matrix.py` 在无 PySide6 时 `TaskState` 未导入（NameError）。已修复为在 `if HAS_QT` 外导入 `app.core.contract`，随后 `792c947` 推送后 run `49852511093` 两个 job 均 success。
- 当前结论：D61 已修复提交并重建最终候选；CI 通过；Go/No-Go 仍未通过（仅剩外部阻塞：干净 Windows、真实系统三档 DPI、Narrator 语音、授权账号真实任务、用户测试、签名）。
