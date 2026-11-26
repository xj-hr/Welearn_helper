# 阶段 2：Core API 设计文档

状态：W1–W6 已完成，D0–D12、D17 已确认修复：CLI 与 GUI 均使用 `core`，旧脚本归档到 `legacy/` 供 sidecar 回退；真实登录已恢复，CLI 输出逐行对齐已完成
依据：[ui-architecture.md](ui-architecture.md) §7.7、§9 阶段 2，以及 `welearn_time.py`、`welearn_accuracy.py` 现有实现
约束：运行时含 Dockerfile 的 Python 3.9；core 不得使用 3.10+ 语法，不新增第三方依赖

---

## 1. 目标与非目标

| 项 | 内容 |
|---|---|
| 目标 | 用可测试的 `core/` 取代 `input()`、`exit()`、模块级全局变量；CLI 与 GUI 共用同一套请求与调度逻辑 |
| 非目标 | 不调整平台接口、不改变章节判定规则、不改登录协议、不引入新依赖、不做多账号与任务队列 |
| 硬约束 | 同一输入下，请求的 URL、参数、Header、请求体、先后顺序与原脚本一致；单章节内的 sleep 间隔不变 |
| 可回滚 | W1–W4 期间 `welearn_time.py`、`welearn_accuracy.py` 保持可运行；任一步失败可退回上一提交 |

---

## 2. 目录与依赖方向

```text
core/
  __init__.py
  config.py          # TaskMode / RangeParam / TaskConfig
  errors.py          # 异常体系与错误码
  events.py          # 事件数据类与回调协议
  cancel.py          # CancelToken + PauseGate
  http.py            # Session 工厂、加密函数、HttpClient 封装
  auth.py            # WelearnSession.login()
  course.py          # 课程 / 元信息 / 单元 / 章节
  tasks/
    __init__.py
    duration.py      # 时长任务
    accuracy.py      # 正确率任务
tests/
  test_config.py
  test_auth.py
  test_course.py
  test_duration.py
  test_accuracy.py
  fakes.py           # RecordingHttp / FakeClock / EventCollector
```

依赖规则：

1. `core` 只依赖标准库与 `tls_client`，不依赖 Qt、不依赖 `ui/`。
2. `ui/` 与 CLI 只能单向依赖 `core`。
3. `ui/app/core/contract.py` 在 W1–W3 保持不变；W4 由 UI 适配层把 core 事件映射为现有 `TaskState`/`ChapterRecord`。

---

## 3. 模块接口

### 3.1 `core/config.py`

```python
class TaskMode(str, Enum):
    ACCURACY = "accuracy"
    TIME = "time"

@dataclass(frozen=True)
class RangeParam:
    mode: str = "fixed"          # "fixed" | "random"
    fixed: int = 100
    minimum: int = 70
    maximum: int = 100
    def sample(self, rng: random.Random) -> int: ...

@dataclass
class TaskConfig:
    username: str
    password: str
    mode: TaskMode
    course_id: str
    course_name: str = ""
    unit_index: int = 0          # 0 = 全部单元
    chapter_ids: List[str] = field(default_factory=list)  # 空表示全部章节
    skip_completed: bool = False # 时长任务跳过已完成章节
    accuracy: RangeParam = ...
    duration: RangeParam = ...
    def validate(self) -> List[str]: ...   # 返回错误文案列表，空列表为通过
```

校验规则与 UI 现有实现一致：用户名/密码非空且长度上限 64/128；`accuracy` 0–100；`duration` 1–86400；随机模式下限不大于上限；`unit_index >= 0`。

### 3.2 `core/errors.py`

| 异常 | code | 触发场景 | sidecar 退出码 |
|---|---|---|---|
| `ConfigError` | `CONFIG_INVALID` | 配置缺失或非法 | 2 |
| `AuthError` | `LOGIN_FAILED` | 账号或密码错误（原 `code == 1`、`exit(0)`） | 3 |
| `NetworkError` | `NETWORK_ERROR` | 请求异常、超时、JSON 解析失败 | 4 |
| `PlatformChangedError` | `PLATFORM_CHANGED` | 课程列表为空、`scoLeaves` 返回「异常/出错了」、页面结构变化 | 4 |
| `CancelledError` | `CANCELLED` | 取消令牌生效 | 5 |
| `SecurityCheckError` | `SECURITY_CHECK` | 平台要求验证码/安全验证 | 4 |

公共基类 `WelearnError(code, message, retryable)`。core 不再调用 `exit()`；所有退出由入口层决定。

### 3.3 `core/events.py`

```python
@dataclass(frozen=True)
class LogEvent:
    level: str        # info | success | warning | error | debug
    source: str       # 登录 | 课程 | 时长 | 正确率 | 任务
    message: str

@dataclass(frozen=True)
class LifecycleEvent:
    kind: str         # started | running | pausing | paused | cancelling | cancelled | completed | failed

@dataclass(frozen=True)
class ProgressEvent:
    done: int
    total: int        # 0 表示总数未知

@dataclass(frozen=True)
class ChapterEvent:
    name: str
    status: str       # running | success | failed | cancelled | skipped
    duration_ms: Optional[int] = None
    detail: str = ""
    chapter_id: str = ""   # 章节 id，用于按类型记录执行结果
    executed: bool = True  # False 表示平台已完成/未开放等未实际执行的跳过

@dataclass(frozen=True)
class SummaryEvent:
    succeeded: int
    failed: int
    errors: List[str]

EventSink = Callable[[object], None]
```

事件顺序约定：`started → running → (chapter running → chapter result → progress)* → summary → completed`；失败为 `failed`，取消为 `cancelled`。CLI 适配层把事件转成现有 `print` 文案，保证输出不变。

### 3.4 `core/cancel.py`

```python
class CancelToken:
    def cancel(self) -> None: ...
    @property
    def cancelled(self) -> bool: ...
    def raise_if_cancelled(self) -> None: ...   # 抛 CancelledError

class PauseGate:
    def request_pause(self) -> None: ...
    def request_resume(self) -> None: ...
    @property
    def paused(self) -> bool: ...
    def wait_if_paused(self) -> None: ...       # 阻塞，仅由执行线程调用
```

暂停语义保持不变：只在章节边界生效；正确率任务不支持暂停，请求时发出 `LogEvent(warning)` 并忽略。

### 3.5 `core/http.py`

```python
def create_session() -> tls_client.Session: ...
def generate_cipher_text(password: str) -> Tuple[str, int]: ...

LOGIN_TIMEOUT_SECONDS = 15.0
BUSINESS_TIMEOUT_SECONDS = 10.0

class HttpClient:
    def __init__(
        self,
        session,
        timeout: float = LOGIN_TIMEOUT_SECONDS,
        retry_attempts: int = 0,
        retry_delay: float = 0.5,
        reauth=None,          # 会话失效时返回新会话，最多重登 reauth_limit 次
        reauth_limit: int = 1,
    ) -> None: ...
    def get(self, url: str, **kwargs) -> Any: ...
    def post(self, url: str, **kwargs) -> Any: ...
```

职责：

1. 合并两份完全相同的 `generate_cipher_text` 与 `login` 加密流程。
2. 捕获 `requests`/`tls_client` 异常并转换为 `NetworkError`。
3. 保留原始重定向打印行为：以 `LogEvent(debug)` 输出，CLI 适配层决定是否显示。
4. 业务请求支持有界重试：GUI/CLI 任务客户端使用 2 次；登录使用 0 次重试，保留 `LoginPolicy` 的退避语义。

测试注入点：`HttpClient` 接受任意具有 `get/post` 的对象；`tests/fakes.py` 提供 `RecordingHttp`，按顺序记录 `(method, url, params, data, headers)`。

`generate_cipher_text` 的时间戳必须为 `int(t0 / 100) * 100 + remainder`，与 `common.js` 中的 `Math.floor(T0 / 100) * 100 + remainder` 对齐；服务端校验 `ts % 100` 等于该余数，否则返回 `code=-1, msg="请求参数无效"`。

### 3.6 `core/auth.py`

**P0 稳定性策略（已实施）**

| 项 | 值 | 说明 |
|---|---|---|
| 请求超时 | 15 秒 | `HttpClient` 默认值，逐请求透传 |
| 网络错误重试 | 最多 3 次 | 退避 2/4 秒（上限 10 秒），±30% 抖动 |
| `code == -1` 无消息 | 退避 1/2/4 秒，上限 5 次 | 兼容原有「系统繁忙」重试语义 |
| `code == -1` 带 `msg` | 立即 `PlatformChangedError` | 例如「请求参数无效」，重试无意义 |
| `extraCheck` 非空 | 立即 `PlatformChangedError` | 需要验证码等人工介入 |
| `code == 1` | 立即 `AuthError` | 账号或密码错误，不重试 |

```python
class WelearnSession:
    def __init__(self, http: HttpClient) -> None: ...
    @property
    def raw(self): ...                        # 底层 tls_client.Session
    def login(self, username: str, password: str) -> None: ...
```

登录流程与现脚本逐请求一致：

| 序 | 请求 | 说明 |
|---|---|---|
| 1 | `GET https://welearn.sflep.com/user/prelogin.aspx?loginret=...` | 从 `Location` 取 `code_challenge`、`state` |
| 2 | `POST https://sso.sflep.com/idsvr/account/login` | `rturl/account/pwd/ts`；`code == -1` 重试，`code == 1` 抛 `AuthError` |
| 3 | `GET https://sso.sflep.com/idsvr{data}` | 循环跟随 301/302/303/307/308 |
| 4 | `code == 0` | 登录成功；其他值打印 `.` 后重试 |

重定向地址用 `urljoin` 解析，支持绝对与相对 `Location`；登录响应 `data` 为绝对 URL 时直接使用。

### 3.7 `core/course.py`

```python
@dataclass(frozen=True)
class Course:
    id: str
    name: str
    percent: int

@dataclass(frozen=True)
class CourseMeta:
    cid: str
    uid: str
    classid: str

@dataclass(frozen=True)
class Unit:
    index: int          # 1 起
    unitname: str
    name: str
    visible: bool

@dataclass(frozen=True)
class Chapter:
    id: str
    location: str
    learntime: str
    isvisible: bool
    iscomplete: str     # 保留原始文本，判定规则不变
    raw: Dict[str, Any]

def list_courses(http: HttpClient) -> List[Course]: ...
def load_meta(http: HttpClient, cid: str) -> CourseMeta: ...
def list_units(http: HttpClient, meta: CourseMeta) -> List[Unit]: ...
def list_chapters(http: HttpClient, meta: CourseMeta, unit_index: int) -> List[Chapter]: ...
```

请求基线（与现有脚本一致）：

1. `GET /ajax/authCourse.aspx?action=gmc`，`Referer: https://welearn.sflep.com/2019/student/index.aspx`。
2. `GET /2019/student/course_info.aspx?cid={cid}`（结果不参与业务，仅为保持原序列）。
3. `GET /student/course_info.aspx?cid={cid}`，正则提取 `"uid"` 与 `"classid"`。
4. `GET /ajax/StudyStat.aspx`，`action=courseunits&cid&uid`。
5. `GET /ajax/StudyStat.aspx`，`action=scoLeaves&cid&uid&unitidx&classid`，`Referer: .../2019/student/course_info.aspx?cid={cid}`。

### 3.8 `core/tasks/duration.py`

```python
async def run_duration(
    http: HttpClient,
    meta: CourseMeta,
    config: TaskConfig,
    emit: EventSink,
    cancel: CancelToken,
    pause: PauseGate,
    *,
    concurrency: int = 0,        # 0 = 所有章节同时启动（CLI 原行为）；1 = 顺序（GUI 现行为）
    rng: Optional[random.Random] = None,
    sleep=asyncio.sleep,
) -> SummaryEvent: ...
```

单章节请求序列（`simulate` 原样迁移）：

| 序 | 请求 | 说明 |
|---|---|---|
| 1 | `POST /Ajax/SCO.aspx` `action=getscoinfo_v7` | 数据 `uid/cid/scoid`；`Referer: /student/StudyCourse.aspx` |
| 2 | 若响应含「学习数据不正确」 | 重试 `startsco160928` + `getscoinfo_v7`；仍失败则记录错误并跳过 |
| 3 | `POST ... action=keepsco_...` | 携带 `session_time/total_time` |
| 4 | 每秒 `sleep(1)`，每 60 秒重复第 3 步 | 每秒检查取消令牌 |
| 5 | `POST ... action=savescoinfo160928` | `crate/cstatus/status=unknown/progress/trycount=0` |

并发与暂停：

1. `concurrency=0` 时复刻 `watcher()` 的 `asyncio.create_task` 全集并发，满足 CLI 行为一致；HTTP 请求通过 `asyncio.to_thread` 执行并以进程内锁串行，避免阻塞事件循环，不启用真正并行请求。
2. `concurrency=1` 时逐章节执行，GUI 暂停在章节边界立即生效。
3. 并发模式请求暂停：不再启动新章节，等待在途章节结束后发出 `paused`。
4. 取消：等待按 0.2 秒分段检查；在途请求不可中断，最长等待一次业务请求超时（10 秒）；已发出 `savescoinfo` 的章节保持已完成状态，不做回滚。

### 3.9 `core/tasks/accuracy.py`

```python
def run_accuracy(
    http: HttpClient,
    config: TaskConfig,
    emit: EventSink,
    cancel: CancelToken,
    *,
    pause: Optional[PauseGate] = None,
    rng: Optional[random.Random] = None,
    interval: float = 0.0,
    sleep=time.sleep,
) -> SummaryEvent: ...
```

流程：

1. `list_courses` → 按 `course_id` 定位序号；列表为空抛 `PlatformChangedError`。
2. `load_meta` → `list_units` → `list_chapters`（`unit_index == 0` 时遍历全部单元）。
3. 逐章节判定：`isvisible == "false"` 跳过；`"未" in iscomplete` 提交；否则已完成。
4. 章节提交固定三次 `POST`：`startsco160928` → `setscoinfo` → `savescoinfo160928`，请求体模板保持原字符串。
5. 每章开始前及每次提交请求前检查取消令牌；`pause` 在章节/请求边界等待，`interval` 为章节间节流秒数；检测到验证码时抛 `SecurityCheckError` 并停止任务。

统计口径：方式1（`setscoinfo`）与方式2（`savescoinfo`）均返回 `"ret":0` 才计章节成功；`SummaryEvent` 以 `succeeded/failed` 汇总章节结果，并以 `way1_succeeded/way1_failed/way2_succeeded/way2_failed` 保留分项计数；章节事件 `detail` 记录正确率数值与两种方式结果，格式对齐旧版。

### 3.10 `core/settings.py`、`core/history.py` 与 `core/logging.py`

- `core/settings.py`：读写 `%APPDATA%\WelearnHelper\settings.json`（非 Windows 用 `XDG_CONFIG_HOME`），仅保存用户名列表、上次模式/课程/单元与参数；密码字段不落盘。
- `core/history.py`：读写同目录 `history.json`，按 `用户名 -> "课程id:单元:任务类型"` 保存本类型已执行章节、勾选、跳过开关与上次成功/失败数；每账号最多 200 条，不保存密码。
- `core/logging.py`：入口显式调用 `setup_file_logging()` 后写 `logs/YYYYMMDD.log`；`log_line()` 对用户名脱敏，未启用时为空操作。

---

## 4. 事件与 UI 状态映射（W4）

| core 事件 | UI `TaskState` | 说明 |
|---|---|---|
| `LifecycleEvent("started")` | `STARTING` | 入口层发出 |
| `LifecycleEvent("running")` | `RUNNING` | 首个章节启动前 |
| `LifecycleEvent("pausing")` | `PAUSING` | 仅时长任务 |
| `LifecycleEvent("paused")` | `PAUSED` | 章节边界 |
| `LifecycleEvent("cancelling")` | `STOPPING` | 收到停止 |
| `LifecycleEvent("cancelled")` | `CANCELLED` | |
| `LifecycleEvent("completed")` | `COMPLETED` | |
| `LifecycleEvent("failed")` | `FAILED` | 携带错误码 |
| `ProgressEvent` | 进度条 | `total == 0` 显示不确定进度 |
| `ChapterEvent` | `ChapterRecord` | 状态字符串直接复用 |
| `LogEvent` | 日志页 | `level/source/message` 直接复用 |
| `SummaryEvent` | 完成页 | 字段直接复用 |

W4 新增 `ui/app/core/core_runner.py`：`QThread` 内 `asyncio.run(run_*)`，信号与 `SidecarClient` 同名同签名，主窗口只替换实例；停止通过 `CancelToken`，暂停通过 `PauseGate`。

---

## 5. CLI 适配（W5）

| 入口 | 行为 |
|---|---|
| `main.py` | 保留菜单；选项 1/2 调用 `welearn_accuracy.py` / `welearn_time.py` |
| `welearn_time.py` | 退化为薄壳：`input` 收集参数 → 构造 `TaskConfig` → `run_duration(concurrency=0)` → 事件转 `print` |
| `welearn_accuracy.py` | 同上，映射到 `run_accuracy`，保留原有汇总文案 |
| 兼容性 | 旧函数名 `welearn_time_run`、`welearn_accuracy_run` 保留至少一个版本，便于回滚 |

**实施状态（W5）**：`core/cli.py` 提供 `run_time_cli`、`run_accuracy_cli`；`welearn_time.py` / `welearn_accuracy.py` 已改为薄壳并接入 `main.py`；原实现归档到 `legacy/`，供 `ui_sidecar.py` 回退使用。真实登录恢复后仍需逐行比对 CLI 输出。

CLI 的事件转 `print` 需逐条对齐现有文案（含 `printline()` 的 51 个 `-`、`[即将完成]`、`[!!跳过!!]`、方式1/方式2 行），差异清单在 W5 单独评审。

---

## 6. 测试设计（unittest）

| 文件 | 覆盖 |
|---|---|
| `test_config.py` | 用户名/密码空值与长度、正确率 0/100/越界、时长 1/86400/越界、随机下限大于上限、`unit_index` 负数 |
| `test_auth.py` | `code == -1` 重试、`code == 1` → `AuthError`、`code == 0` 成功、重定向 301/302/303/307/308、网络异常 → `NetworkError` |
| `test_course.py` | 正常课程/单元/章节、空 `clist` → `PlatformChangedError`、`uid`/`classid` 正则失败 → `PlatformChangedError` |
| `test_duration.py` | 完整单章节请求序列、`学习数据不正确` 重试成功/二次失败、60 秒保活次数、取消在 1 秒内生效、并发/顺序两种调度 |
| `test_accuracy.py` | 未完成/已完成/未开放三类分支、方式1失败方式2成功、随机正确率边界 95/100、`unit_index=0` 遍历全部单元、取消在章节间生效 |
| `fakes.py` | `RecordingHttp`（按序断言）、`FakeClock`（跳过真实 sleep）、`EventCollector` |

断言方式：每个用例先声明期望请求序列（method + URL + 关键参数），再执行并逐项比对；请求体 `setscoinfo` 的 JSON 字符串做全等比较。

---

## 7. 实施顺序与验收

| 阶段 | 交付 | 验收 |
|---|---|---|
| W1 | `config/errors/events/cancel/http/auth/course` + 两个测试文件 | `python3 -m unittest discover -s tests` 通过；现有脚本零改动 |
| W2 | `tasks/duration.py` | 请求序列断言通过；真实账号小范围时长任务与原 sidecar 版结果一致 |
| W3 | `tasks/accuracy.py` | 同上，另验证方式1/方式2 统计 |
| W4 | `core_runner.py` + 主窗口切换 | 重跑阶段 1 的 WSLg 验收：刷新、启动、暂停、继续、停止、日志、监控全部通过 |
| W5 | CLI 薄壳 + 文档/AGENTS 同步 | `printf '0\n' | python3 main.py` 正常；CLI 输出与旧版逐行比对 |

每阶段独立提交，提交信息前缀 `refactor(core):`；W1–W4 不删除旧代码。

---

## 8. 风险与对策

| 风险 | 对策 |
|---|---|
| 请求顺序/间隔变化触发平台风控 | 逐阶段做请求序列断言；真实任务只做小范围验证；保留旧入口回滚 |
| 并发语义差异（CLI 并发 vs GUI 顺序） | core 以 `concurrency` 参数显式区分，测试覆盖两种模式 |
| Qt 线程内 asyncio 与取消 | `QThread` 内独立事件循环；取消通过 `CancelToken` + `call_soon_threadsafe` |
| 密码泄露 | 仅存内存；事件与日志不含密码；CLI 输入不回显需另行评估（当前为明文 `input`） |
| Python 3.9 兼容 | 禁用 `X | None`、`match`、内置泛型出现在运行时位置；CI/本地用 3.9 解释器编译检查 |
| 章节完成度判定变化 | `iscomplete` 原样保留字符串，规则判断集中在单个函数并加测试 |

---

## 9. 已确认决策
| 问题 | 决策 |
|---|---|
| 并发策略 | CLI 使用 `concurrency=0`（全量并发，复刻原行为）；GUI 使用 `concurrency=1`（顺序，便于章节边界暂停） |
| 旧脚本去留 | 保留 `welearn_time.py`、`welearn_accuracy.py` 作为薄壳至少一个版本，验收通过后再决定是否删除 |
| `contract.py` | W1–W4 不迁移，保留在 `ui/app/core/contract.py`；core 事件独立，W4 由 UI 适配层映射 |
| 真实任务验证 | W2/W3 的真实账号验证由用户在本地执行，仓库内只跑录制式单测与 offscreen 集成 |

---

## 10. W6 收尾验收记录

| 项 | 结果 |
|---|---|
| 全量测试 | 128 个通过（91 core/CLI/sidecar + 37 UI） |
| WSLg 验收 | 通过：MainWindow + CoreRunner + 假会话，四页截图与任务完成态正常 |
| 真实登录 | 已解除阻塞：根因为 `generate_cipher_text` 取整括号错误（`ts` 与校验余数不一致），修复后实测登录返回 `code=0`；core 与 `legacy/` 同步修正 |
| 真实任务回归 | 通过：时长任务课程 296 Unit 1（34 章已完成，各 +1 秒，0 错误，心跳 9 次）；正确率任务课程 295 Unit 3（34 章未完成 → 100%，方式1/方式2 各 34 成功，复核 pending=0）；时长单单元模式回选课处后输入 0 按 D7 拒绝 |
| CLI 离线对比 | 已对齐：心跳行、单单元结束提示、正确率汇总、结束横幅空行与缩进；残余差异为正确率章节行不含正确率数值（D17） |
| sidecar 回退 | 空配置探针返回 `CONFIG_INVALID`、退出码 2 |
