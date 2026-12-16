# Welearn Helper UI 凭据与隐私威胁模型

更新：2026-12-16
适用范围：桌面 GUI（`ui/app`）、本地配置/历史/缓存（`core/settings.py`、`core/history.py`、`core/cache.py`）、文件日志（`core/logging.py`）。

## 1. 敏感数据清单与生命周期

| 数据 | 存放位置 | 生命周期 | 脱敏/保护 | 已知边界 |
|---|---|---|---|---|
| 密码 | `QLineEdit`、`TaskConfig.password`、`CoreRunner._password`、队列配置副本（`TaskStore.queue` deepcopy） | 仅进程内存；输入框在用户手动重置或关闭程序时清除，任务结束后按当前设计保留在掩码输入框以支持连续任务/队列 | 输入框默认 `EchoMode.Password`；进入锁定态强制复位掩码；不写入 settings/history/cache/log；不进入命令行参数 | 队列持有密码副本直到队列执行或被清空；Python 字符串无法可靠擦除；进程崩溃转储不在控制范围 |
| 用户名 | `settings.json`（`usernames`、`last_username`）、`history.json`（账号键）、`QLineEdit`、队列显示 | 本地持久化；最多 10 个历史账号 | 界面账号标签 `mask_username` 脱敏；日志 `mask_text` 替换用户名；历史/配置原文需本机文件访问 | 历史账号下拉显示完整用户名（本机可见）；诊断复制中的路径已做 home 脱敏 |
| 课程/执行记录 | `history.json`（按账号/课程/单元/类型） | 本地持久化；每账号最多 200 条记录，每条最多 5000 章 ID | 不含密码；无遥测上传 | 多实例并发写依靠文件锁与写前合并（`core/history.py`） |
| 课程缓存 | `cache/courses-<sha256前16位>.json` | 7 天过期；按账号哈希分文件 | 不含密码/会话；账号名不直接出现 | 离线缓存禁止启动任务 |
| 文件日志 | `%APPDATA%\WelearnHelper\logs\YYYYMMDD.log`（不可写时回退 LOCALAPPDATA/TEMP） | 按日文件；`MAX_TEXT_LENGTH=500` 截断单条 | 用户名替换为 `u***x`；密码不经过日志接口；异常栈写日志不写弹窗详情全文 | 日志文件按天累积，无自动清理/轮转；异常消息若由第三方库带入敏感文本，仅能依赖调用方不传入 |
| 诊断复制 | 系统剪贴板 | 用户点击“复制诊断信息”时生成 | 路径中 `C:\Users\<名称>` 替换为 `C:\Users\***`，`Path.home()` 替换为父目录 `***`；不包含密码 | 仍可能包含程序路径、数据目录、系统时间、tls_client/PySide6 版本；属于用户主动复制 |
| 崩溃提示 | `sys.excepthook` -> `log_exception` + `QMessageBox` | 仅当未捕获异常发生时 | 日志写 traceback（不含局部变量/密码）；弹窗显示异常类型与日志路径 | 不生成独立崩溃报告/上传；若异常消息包含敏感信息由异常源决定 |
| 队列配置 | 仅进程内存 | 进程退出清空 | 用户名显示脱敏；队列列表不显示密码 | 队列保存完整 `TaskConfig` 副本；停止队列可清空 |

## 2. 主要威胁与缓和

| 威胁 | 场景 | 当前缓和 | 剩余风险/建议 |
|---|---|---|---|
| 凭据泄露到磁盘 | 密码被写入 settings/history/日志 | 密码字段不进入配置文件；日志接口不接收密码；测试断言 settings 不含密码 | 未来若增加“记住密码”需接系统凭据库（DPAPI/Keychain）；当前未提供 |
| 肩窥/截屏泄露 | 用户点击“显示”后启动任务 | 锁定态强制恢复 `EchoMode.Password` 并复位显示按钮（D40/D54） | 任务运行期间输入框仍含掩码字符；共享屏幕前应手动重置 |
| 日志/诊断泄露本机用户名 | 反馈日志或诊断复制包含 `C:\Users\name` | 日志 `mask_text` 替换用户名；诊断复制路径 home 脱敏（S3） | 日志中课程/章节名称本身可能含个人信息，反馈前需人工检查 |
| 多账号串用 | 切换用户名后残留旧密码 | 历史账号选择会清空密码；用户名变更清空课程/单元/章节目标 | 手动逐字修改用户名不清空旧密码输入框；建议切换账号后确认密码 |
| 多实例覆盖 | 双开 GUI 写 settings/cache/history | history 有进程内/跨进程锁与写前合并；settings/cache 原子替换保证 JSON 完整 | settings/cache 为 last-write-wins，未做跨进程互斥；多实例同时编辑可能后者覆盖前者（已记录限制） |
| 明文配置被本机他人读取 | 共享 Windows 账户 | settings.json/history.json 仅含用户名与课程参数，不含密码 | 不再将用户名称为“凭据仅内存”；共享设备建议使用独立系统账户并清理 `%APPDATA%\WelearnHelper` |
| 命令行参数泄露 | 启动进程时传密码 | 所有入口不通过 argv 传密码；CLI 用 `getpass`；GUI 内存输入 | 无 |

## 3. 验证与未覆盖项

- 自动化：`tests/test_ui_settings_page.py`（诊断 home 脱敏、打开目录失败提示）、`tests/test_logging.py`（特殊字符用户名脱敏、500 字符截断）、`tests/test_ui_config_page.py`（锁定密码掩码）、`tests/test_persistence_concurrency.py`（并发 history/settings、旧格式加载）。
- 未验证：Windows DPAPI/系统凭据库集成、真实崩溃转储内容、恶意本地用户读取 `%APPDATA%` 文件权限、多实例同时写 settings/cache 的合并策略（当前仅 last-write-wins）。
