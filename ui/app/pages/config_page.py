"""任务配置页：账号、任务类型、目标、参数与启动。"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..core.contract import RangeParam, TaskConfig, TaskMode, TaskState, mask_username
from ..core.path_actions import open_directory
from ..core.store import TaskStore
from ..theme import set_letter_spacing
from core.cache import CourseCache
from core.logging import default_log_dir, get_log_path
from core.settings import load_settings, save_settings
from core.history import HistoryStore
from ..widgets.card import Card
from ..widgets.mode_card import ModeCard

CHAPTER_ID_ROLE = Qt.UserRole
CHAPTER_DONE_ROLE = Qt.UserRole + 1
CHAPTER_LABEL_ROLE = Qt.UserRole + 2
CHAPTER_VISIBLE_ROLE = Qt.UserRole + 3

REFRESH_TIMEOUT_MS = 120000
ERROR_CODES = {
    "NETWORK_ERROR",
    "AUTH_ERROR",
    "LOGIN_FAILED",
    "PLATFORM_CHANGED",
    "SECURITY_CHECK",
    "CONFIG_INVALID",
    "TIMEOUT",
    "UNEXPECTED",
}


def _to_int(value, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return default


def _friendly_error(code: str, message: str) -> str:
    detail = str(message or "")
    lowered = detail.lower()
    if code == "NETWORK_ERROR":
        if "code=-1" in lowered and "本机时间" in detail:
            return detail
        if "timed out" in lowered or "timeout" in lowered:
            return "连接超时，请检查网络后重试"
        if "ssl" in lowered or "certificate" in lowered:
            return "TLS 证书校验失败，请检查系统时间、代理或安全软件"
        if (
            "getaddrinfo" in lowered
            or "name or service not known" in lowered
            or "dns" in lowered
        ):
            return "域名解析失败，请检查 DNS 与网络"
        return "网络连接失败，请检查网络、代理与 DNS 后重试"
    if code in ("AUTH_ERROR", "LOGIN_FAILED"):
        return "账号或密码错误，请重新输入"
    if code == "SECURITY_CHECK":
        return "平台要求额外验证，请用浏览器登录完成验证后重试"
    if code == "CONFIG_INVALID":
        return "请先填写账号与密码"
    if code == "TIMEOUT":
        return "请求超时，请检查网络后重试"
    if code == "PLATFORM_CHANGED":
        if "额外验证" in detail:
            return "平台要求额外验证，请用浏览器登录完成验证后重试"
        if "预登录" in detail:
            return "登录回调异常，请点击刷新重试；持续失败请更新到最新版本"
        if "课程列表" in detail or "clist" in lowered:
            return "课程数据异常，请稍后重试；持续失败请附日志反馈"
        if "login-page" in lowered or "登录页" in detail:
            return "登录状态已失效，请点击刷新重试"
        return "平台响应异常，请稍后重试"
    return detail or "课程加载失败，请重试"


class ConfigPage(QWidget):
    start_requested = Signal()
    # 凭据由配置页交给主窗口，再由 sidecar 客户端完成登录与查询
    courses_requested = Signal(str, str)
    courses_requested_tagged = Signal(str, str, int)
    units_requested = Signal(str)
    units_requested_tagged = Signal(str, int)
    chapters_requested = Signal(str, int)
    queue_start_requested = Signal()
    log_requested = Signal()
    account_changed = Signal(str)

    def __init__(self, store: TaskStore, parent=None, settings_path=None) -> None:
        super().__init__(parent)
        self.store = store
        self._settings_path = settings_path
        self.settings = load_settings(settings_path)
        history_path = (
            Path(settings_path).with_name("history.json") if settings_path else None
        )
        self.history = HistoryStore(history_path)
        cache_dir = Path(settings_path).parent / "cache" if settings_path else None
        self.cache = CourseCache(cache_dir)
        self._courses_from_cache = False
        self._restoring_type = False
        self._restore_course_id = self.settings.last_course_id
        self._restore_unit_index = self.settings.last_unit_index
        self._editable = True
        self._load_error = ""
        self._unit_load_error = ""
        self._chapter_load_error = ""
        self._courses_username = ""
        self._courses_loading = False
        self._units_loading = False
        self._courses_seq = 0
        self._units_seq = 0
        self._chapters_loaded = False
        self._chapters_target = None
        self._pending_chapters = None
        self._refresh_timer = QTimer(self)
        self._refresh_timer.setSingleShot(True)
        self._refresh_timer.timeout.connect(self._on_refresh_timeout)
        self._scroll = None
        self._build()
        self._wire()
        self._apply_settings()
        self._apply_param_enabled()
        self._refresh_courses()
        self._refresh_queue()

    # ---- 构建 ----

    def _build(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        root.addWidget(scroll, 1)
        self._scroll = scroll

        container = QWidget()
        content = QVBoxLayout(container)
        content.setContentsMargins(32, 20, 22, 24)
        content.setSpacing(14)
        scroll.setWidget(container)

        content.addWidget(self._build_account_card())
        content.addWidget(self._build_mode_card())
        content.addWidget(self._build_target_card())
        content.addWidget(self._build_chapters_card())
        content.addWidget(self._build_param_card())
        content.addWidget(self._build_advanced_card())
        content.addStretch()

        root.addWidget(self._build_summary_panel())

    def _build_account_card(self) -> Card:
        card = Card(
            "账号",
            "用户名与执行记录保存在本地配置目录；密码不写入磁盘与日志，仅在程序运行期间保留在内存中。",
            index="01",
            aside="Credentials",
        )
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(6)

        username_label = QLabel("用户名")
        password_label = QLabel("密码")

        self.username_edit = QLineEdit()
        self.username_edit.setPlaceholderText("学号或邮箱")
        self.username_edit.setClearButtonEnabled(True)
        self.username_edit.setAccessibleName("用户名")

        self.password_edit = QLineEdit()
        self.password_edit.setPlaceholderText("登录密码")
        self.password_edit.setEchoMode(QLineEdit.Password)
        self.password_edit.setAccessibleName("密码")

        self.show_password = QToolButton()
        self.show_password.setText("显示")
        self.show_password.setCheckable(True)
        self.show_password.setAccessibleName("显示或隐藏密码")

        self.account_combo = QComboBox()
        self.account_combo.addItem("选择历史账号", "")
        self.account_combo.setAccessibleName("历史账号")

        password_row = QHBoxLayout()
        password_row.setSpacing(6)
        password_row.addWidget(self.password_edit, 1)
        password_row.addWidget(self.show_password)

        self.username_error = self._error_label()
        self.password_error = self._error_label()

        grid.addWidget(username_label, 0, 0)
        grid.addWidget(password_label, 0, 1)
        grid.addWidget(self.username_edit, 1, 0)
        grid.addLayout(password_row, 1, 1)
        grid.addWidget(self.username_error, 2, 0)
        grid.addWidget(self.password_error, 2, 1)
        grid.addWidget(QLabel("历史账号"), 3, 0)
        grid.addWidget(self.account_combo, 3, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

        clear_row = QHBoxLayout()
        clear_row.setSpacing(8)
        clear_row.addStretch()
        self.clear_password_button = QPushButton("清除密码")
        self.clear_password_button.setAccessibleName("清除密码")
        self.clear_password_button.setToolTip("仅清除当前输入的密码，不改变账号与任务配置")
        clear_row.addWidget(self.clear_password_button)
        card.add_layout(grid)
        card.add_layout(clear_row)
        return card

    def _build_mode_card(self) -> Card:
        card = Card("任务类型", index="02", aside="Mode")
        row = QHBoxLayout()
        row.setSpacing(12)

        self.mode_group = QButtonGroup(self)
        self.accuracy_card = ModeCard(
            TaskMode.ACCURACY, "完成度与正确率", "提交章节完成状态与分数"
        )
        self.time_card = ModeCard(
            TaskMode.TIME, "学习时长", "模拟学习心跳，累积在线时长"
        )
        self.mode_group.addButton(self.accuracy_card.radio)
        self.mode_group.addButton(self.time_card.radio)
        self.accuracy_card.radio.setChecked(True)

        row.addWidget(self.accuracy_card, 1)
        row.addWidget(self.time_card, 1)
        card.add_layout(row)
        return card

    def _build_target_card(self) -> Card:
        card = Card("目标", index="03", aside="Target")
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(6)

        self.course_combo = QComboBox()
        self.course_combo.setAccessibleName("课程")
        self.refresh_button = QPushButton("刷新")
        self.log_button = QPushButton("日志")
        self.log_button.setToolTip("打开日志目录")

        self.unit_combo = QComboBox()
        self.unit_combo.setAccessibleName("单元")
        self.course_error = self._error_label()
        self.unit_error = self._error_label()

        grid.addWidget(QLabel("课程"), 0, 0)
        grid.addWidget(self.course_combo, 0, 1)
        grid.addWidget(self.refresh_button, 0, 2)
        grid.addWidget(self.log_button, 0, 3)
        grid.addWidget(QLabel("单元"), 1, 0)
        grid.addWidget(self.unit_combo, 1, 1, 1, 3)
        grid.addWidget(self.course_error, 2, 1, 1, 3)
        grid.addWidget(self.unit_error, 3, 1, 1, 3)
        grid.setColumnStretch(1, 1)

        card.add_layout(grid)
        return card

    def _build_chapters_card(self) -> Card:
        card = Card(
            "章节",
            "预览并勾选要执行的章节；加载完成后可启动。",
            index="04",
            aside="Chapters",
        )
        self.skip_completed_check = QCheckBox("跳过已完成章节")
        self.skip_completed_check.setChecked(True)
        card.add_widget(self.skip_completed_check)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.chapters_reload_button = QPushButton("重新加载")
        self.chapters_all_button = QPushButton("全选")
        self.chapters_none_button = QPushButton("全不选")
        for button in (
            self.chapters_reload_button,
            self.chapters_all_button,
            self.chapters_none_button,
        ):
            row.addWidget(button)
        row.addStretch()
        card.add_layout(row)

        self.chapter_list = QListWidget()
        self.chapter_list.setMaximumHeight(220)
        self.chapter_list.setSelectionMode(QAbstractItemView.NoSelection)
        self.chapter_list.setAccessibleName("章节清单")
        card.add_widget(self.chapter_list)

        self.chapter_status = QLabel("选择课程与单元后加载章节。")
        self.chapter_status.setObjectName("Muted")
        card.add_widget(self.chapter_status)

        self.chapter_error = self._error_label()
        card.add_widget(self.chapter_error)
        return card

    def _build_param_card(self) -> Card:
        card = Card("参数", index="05", aside="Parameters")
        self.param_stack = QStackedWidget()
        self.param_stack.addWidget(self._build_accuracy_panel())
        self.param_stack.addWidget(self._build_duration_panel())
        card.add_widget(self.param_stack)

        self.param_error = self._error_label()
        card.add_widget(self.param_error)
        return card

    def _build_accuracy_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.accuracy_group = QButtonGroup(self)
        self.accuracy_fixed_radio = QRadioButton("固定")
        self.accuracy_random_radio = QRadioButton("随机")
        self.accuracy_group.addButton(self.accuracy_fixed_radio)
        self.accuracy_group.addButton(self.accuracy_random_radio)
        self.accuracy_fixed_radio.setChecked(True)

        self.accuracy_fixed_spin = self._spin(0, 100, 100, " %")
        self.accuracy_min_spin = self._spin(0, 100, 70, " %")
        self.accuracy_max_spin = self._spin(0, 100, 100, " %")

        fixed_row = QHBoxLayout()
        fixed_row.setSpacing(8)
        fixed_row.addWidget(self.accuracy_fixed_radio)
        fixed_row.addWidget(self.accuracy_fixed_spin)
        fixed_row.addStretch()
        layout.addLayout(fixed_row)

        random_row = QHBoxLayout()
        random_row.setSpacing(8)
        random_row.addWidget(self.accuracy_random_radio)
        random_row.addWidget(self.accuracy_min_spin)
        random_row.addWidget(QLabel("~"))
        random_row.addWidget(self.accuracy_max_spin)
        random_row.addStretch()
        layout.addLayout(random_row)

        hint = QLabel("正确率取值 0–100，随机模式下限不得大于上限。")
        hint.setObjectName("Muted")
        layout.addWidget(hint)
        return panel

    def _build_duration_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.duration_group = QButtonGroup(self)
        self.duration_fixed_radio = QRadioButton("固定")
        self.duration_random_radio = QRadioButton("随机")
        self.duration_group.addButton(self.duration_fixed_radio)
        self.duration_group.addButton(self.duration_random_radio)
        self.duration_fixed_radio.setChecked(True)

        self.duration_fixed_spin = self._spin(1, 86400, 30, " 秒")
        self.duration_min_spin = self._spin(1, 86400, 10, " 秒")
        self.duration_max_spin = self._spin(1, 86400, 30, " 秒")

        fixed_row = QHBoxLayout()
        fixed_row.setSpacing(8)
        fixed_row.addWidget(self.duration_fixed_radio)
        fixed_row.addWidget(self.duration_fixed_spin)
        fixed_row.addStretch()
        layout.addLayout(fixed_row)

        random_row = QHBoxLayout()
        random_row.setSpacing(8)
        random_row.addWidget(self.duration_random_radio)
        random_row.addWidget(self.duration_min_spin)
        random_row.addWidget(QLabel("~"))
        random_row.addWidget(self.duration_max_spin)
        random_row.addStretch()
        layout.addLayout(random_row)

        hint = QLabel("单章节目标时长 1–86400 秒，随机模式下限不得大于上限。")
        hint.setObjectName("Muted")
        layout.addWidget(hint)
        return panel

    def _build_advanced_card(self) -> Card:
        card = Card()
        self.advanced_toggle = QToolButton()
        self.advanced_toggle.setText("高级设置")
        self.advanced_toggle.setCheckable(True)
        self.advanced_toggle.setArrowType(Qt.RightArrow)
        self.advanced_toggle.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        card.add_widget(self.advanced_toggle)

        self.advanced_panel = QWidget()
        panel_layout = QVBoxLayout(self.advanced_panel)
        panel_layout.setContentsMargins(0, 0, 0, 0)
        panel_layout.setSpacing(6)

        self.notify_checkbox = QCheckBox("任务结束后播放提示音")
        self.notify_checkbox.setChecked(True)
        panel_layout.addWidget(self.notify_checkbox)

        note = QLabel("请求间隔与并发由脚本内部固定，界面不提供修改。")
        note.setObjectName("Muted")
        note.setWordWrap(True)
        panel_layout.addWidget(note)

        self.advanced_panel.setVisible(False)
        card.add_widget(self.advanced_panel)
        return card

    def _build_summary_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 20, 16, 24)
        layout.setSpacing(12)

        card = QFrame()
        card.setObjectName("LedgerCard")
        body = QVBoxLayout(card)
        body.setContentsMargins(18, 16, 18, 16)
        body.setSpacing(0)

        title = QLabel("TASK SUMMARY / 任务摘要")
        title.setObjectName("SectionAside")
        set_letter_spacing(title, 1.2)
        body.addWidget(title)
        body.addSpacing(6)

        self.summary_course = self._summary_row(body, "课程")
        self.summary_unit = self._summary_row(body, "单元")
        self.summary_chapters = self._summary_row(body, "章节")
        self.summary_type = self._summary_row(body, "类型")
        self.summary_param = self._summary_row(body, "参数")
        self.summary_last = self._summary_row(body, "上次执行")

        body.addSpacing(8)
        self.next_step_label = QLabel("下一步：填写账号与密码，然后点击“刷新”加载课程。")
        self.next_step_label.setObjectName("NextStep")
        self.next_step_label.setWordWrap(True)
        self.next_step_label.setAccessibleName("下一步提示")
        body.addWidget(self.next_step_label)

        error_actions = QHBoxLayout()
        error_actions.setSpacing(8)
        self.retry_error_button = QPushButton("重试")
        self.retry_error_button.setAccessibleName("重试当前失败步骤")
        self.retry_error_button.setVisible(False)
        self.error_log_button = QPushButton("查看日志")
        self.error_log_button.setAccessibleName("查看运行日志")
        self.error_log_button.setVisible(False)
        error_actions.addStretch()
        error_actions.addWidget(self.retry_error_button)
        error_actions.addWidget(self.error_log_button)
        body.addLayout(error_actions)

        note = QLabel(
            "开始后配置将锁定。暂停在章节边界生效；正确率任务会在下一次请求前暂停。"
            "停止后已提交章节不会回滚。"
        )
        note.setObjectName("Caption")
        note.setWordWrap(True)
        body.addSpacing(10)
        body.addWidget(note)
        layout.addWidget(card)

        queue_title = QLabel("TASK QUEUE / 任务队列")
        queue_title.setObjectName("SectionAside")
        set_letter_spacing(queue_title, 1.2)
        layout.addWidget(queue_title)

        self.queue_list = QListWidget()
        self.queue_list.setMaximumHeight(140)
        layout.addWidget(self.queue_list)

        queue_actions = QHBoxLayout()
        queue_actions.setSpacing(8)
        self.queue_add_button = QPushButton("加入队列")
        self.queue_start_button = QPushButton("开始队列")
        queue_actions.addWidget(self.queue_add_button)
        queue_actions.addWidget(self.queue_start_button)
        layout.addLayout(queue_actions)

        queue_manage = QHBoxLayout()
        queue_manage.setSpacing(8)
        self.queue_remove_button = QPushButton("移除")
        self.queue_clear_button = QPushButton("清空")
        queue_manage.addWidget(self.queue_remove_button)
        queue_manage.addWidget(self.queue_clear_button)
        queue_manage.addStretch()
        layout.addLayout(queue_manage)

        self.running_hint = QLabel("任务运行中，配置已锁定。")
        self.running_hint.setObjectName("Muted")
        self.running_hint.setVisible(False)
        layout.addWidget(self.running_hint)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        buttons.addStretch()
        self.reset_button = QPushButton("重置")
        self.start_button = QPushButton("开始任务")
        self.start_button.setObjectName("Primary")
        self.start_button.setAccessibleName("开始任务")
        buttons.addWidget(self.reset_button)
        buttons.addWidget(self.start_button)
        layout.addLayout(buttons)
        layout.addStretch()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFixedWidth(310)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setWidget(panel)
        return scroll

    def _summary_row(self, layout: QVBoxLayout, key: str) -> QLabel:
        row = QFrame()
        row.setObjectName("SummaryRow")
        line = QHBoxLayout(row)
        line.setContentsMargins(0, 8, 0, 8)
        line.setSpacing(10)

        key_label = QLabel(key)
        key_label.setObjectName("Caption")
        value = QLabel("—")
        value.setWordWrap(True)
        value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        line.addWidget(key_label)
        line.addStretch()
        line.addWidget(value, 1)
        layout.addWidget(row)
        return value

    def _spin(self, minimum: int, maximum: int, value: int, suffix: str) -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(minimum, maximum)
        spin.setValue(value)
        spin.setSuffix(suffix)
        spin.setFixedWidth(112)
        return spin

    def _error_label(self) -> QLabel:
        label = QLabel("")
        label.setObjectName("FieldError")
        label.setVisible(False)
        return label

    # ---- 信号 ----

    def _wire(self) -> None:
        self.username_edit.textChanged.connect(self._refresh_validation)
        self.username_edit.textChanged.connect(self._on_account_edited)
        self.username_edit.editingFinished.connect(self._on_account_committed)
        self.password_edit.textChanged.connect(self._refresh_validation)
        self.show_password.toggled.connect(self._toggle_password)
        self.account_combo.currentIndexChanged.connect(self._on_account_selected)
        self.queue_add_button.clicked.connect(self._enqueue_current)
        self.queue_start_button.clicked.connect(self.queue_start_requested.emit)
        self.queue_remove_button.clicked.connect(self._remove_selected_queue)
        self.queue_clear_button.clicked.connect(self._clear_queue_confirmed)
        self.clear_password_button.clicked.connect(self._clear_password)
        self.retry_error_button.clicked.connect(self._retry_current_error)
        self.error_log_button.clicked.connect(
            lambda _checked=False: self.log_requested.emit()
        )
        self.store.queue_changed.connect(self._refresh_queue)

        self.accuracy_card.clicked.connect(self._on_mode_changed)
        self.time_card.clicked.connect(self._on_mode_changed)
        self.accuracy_fixed_radio.toggled.connect(self._apply_param_enabled)
        self.duration_fixed_radio.toggled.connect(self._apply_param_enabled)

        for spin in (
            self.accuracy_fixed_spin,
            self.accuracy_min_spin,
            self.accuracy_max_spin,
            self.duration_fixed_spin,
            self.duration_min_spin,
            self.duration_max_spin,
        ):
            spin.valueChanged.connect(self._refresh_validation)
            spin.valueChanged.connect(self._update_summary)

        self.course_combo.currentIndexChanged.connect(self._on_course_changed)
        self.unit_combo.currentIndexChanged.connect(self._on_unit_changed)
        self.skip_completed_check.toggled.connect(self._on_skip_completed_changed)
        self.chapters_reload_button.clicked.connect(self._request_chapters)
        self.chapters_all_button.clicked.connect(
            lambda: self._set_all_chapters_checked(True)
        )
        self.chapters_none_button.clicked.connect(
            lambda: self._set_all_chapters_checked(False)
        )
        self.chapter_list.itemChanged.connect(self._on_chapter_item_changed)
        for radio in (
            self.accuracy_fixed_radio,
            self.accuracy_random_radio,
            self.duration_fixed_radio,
            self.duration_random_radio,
        ):
            radio.toggled.connect(self._update_summary)
        self.refresh_button.clicked.connect(self._refresh_courses)
        self.log_button.clicked.connect(self._open_log_dir)
        self.advanced_toggle.toggled.connect(self._toggle_advanced)
        self.start_button.clicked.connect(self.start_requested.emit)
        self.reset_button.clicked.connect(self._on_reset_clicked)

    # ---- 行为 ----

    def _toggle_password(self, visible: bool) -> None:
        self.password_edit.setEchoMode(QLineEdit.Normal if visible else QLineEdit.Password)
        self.show_password.setText("隐藏" if visible else "显示")

    def _clear_password(self) -> None:
        self.password_edit.clear()
        self.show_password.setChecked(False)
        self.password_edit.setFocus()

    def _clear_queue_confirmed(self) -> None:
        if not self.store.queue:
            return
        answer = QMessageBox.question(
            self,
            "清空队列",
            "将移除队列中的 %d 个任务（不影响当前正在运行的任务）。确定清空？"
            % len(self.store.queue),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer == QMessageBox.Yes:
            self.store.clear_queue()

    def _on_reset_clicked(self) -> None:
        answer = QMessageBox.question(
            self,
            "重置配置",
            "将清空账号、密码、任务类型与参数并重新加载课程；本地执行记录与日志不会删除。确定重置？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer == QMessageBox.Yes:
            self.reset()

    def _retry_current_error(self) -> None:
        if self._load_error:
            self._refresh_courses()
        elif self._unit_load_error:
            self._request_units()
        elif self._chapter_load_error:
            self._request_chapters()

    def _toggle_advanced(self, checked: bool) -> None:
        self.advanced_panel.setVisible(checked)
        self.advanced_toggle.setArrowType(Qt.DownArrow if checked else Qt.RightArrow)

    def _on_account_edited(self, text: str) -> None:
        name = (text or "").strip()
        self.account_changed.emit(name)
        if self._courses_loading or (
            self.course_combo.currentData() is not None
            and name != self._courses_username
        ):
            self._invalidate_account_target()
            return
        self._update_summary()

    def _invalidate_account_target(self) -> None:
        message = "账号已变更，请重新刷新课程"
        self._courses_loading = False
        self._units_loading = False
        self._courses_seq += 1
        self._units_seq += 1
        self._courses_username = ""
        self._courses_from_cache = False
        self._load_error = message
        self._unit_load_error = ""
        self._chapter_load_error = ""
        self._refresh_timer.stop()
        self.refresh_button.setEnabled(self._editable)
        self.refresh_button.setText("刷新")
        self.course_combo.blockSignals(True)
        self.course_combo.clear()
        self.course_combo.addItem(message, None)
        self.course_combo.blockSignals(False)
        self.unit_combo.blockSignals(True)
        self.unit_combo.clear()
        self.unit_combo.addItem("全部单元", 0)
        self.unit_combo.blockSignals(False)
        self._reset_chapters(message)
        self._refresh_validation()
        self._update_summary()

    # ---- 本地配置与队列 ----

    def _apply_settings(self) -> None:
        if self.settings.last_username:
            self.username_edit.setText(self.settings.last_username)
        if self.settings.last_mode == "time":
            self.time_card.radio.setChecked(True)
        else:
            self.accuracy_card.radio.setChecked(True)
        self._apply_range(
            self.accuracy_fixed_radio,
            self.accuracy_random_radio,
            self.accuracy_fixed_spin,
            self.accuracy_min_spin,
            self.accuracy_max_spin,
            self.settings.accuracy,
        )
        self._apply_range(
            self.duration_fixed_radio,
            self.duration_random_radio,
            self.duration_fixed_spin,
            self.duration_min_spin,
            self.duration_max_spin,
            self.settings.duration,
        )
        self._refresh_account_history()
        self._on_mode_changed()

    def _apply_range(
        self, fixed_radio, random_radio, fixed_spin, min_spin, max_spin, param
    ) -> None:
        fixed_spin.setValue(int(param.fixed))
        min_spin.setValue(int(param.minimum))
        max_spin.setValue(int(param.maximum))
        if param.mode == "random":
            random_radio.setChecked(True)
        else:
            fixed_radio.setChecked(True)

    def _refresh_account_history(self) -> None:
        current = self.username_edit.text().strip()
        self.account_combo.blockSignals(True)
        self.account_combo.clear()
        self.account_combo.addItem("选择历史账号", "")
        for name in self.settings.usernames:
            self.account_combo.addItem(name, name)
        index = self.account_combo.findData(current)
        if index >= 0:
            self.account_combo.setCurrentIndex(index)
        self.account_combo.blockSignals(False)

    def _on_account_selected(self, *_) -> None:
        name = self.account_combo.currentData()
        if not name:
            return
        self.username_edit.setText(str(name))
        self.password_edit.clear()
        self._on_account_committed()

    def remember_config(self, config: TaskConfig) -> None:
        self.settings.remember_username(config.username)
        self.settings.last_mode = config.mode.value
        self.settings.last_course_id = config.course_id
        self.settings.last_unit_index = config.unit_index
        self.settings.accuracy = config.accuracy
        self.settings.duration = config.duration
        try:
            save_settings(self.settings, self._settings_path)
        except OSError:
            self.store.add_log("warning", "配置", "本地配置保存失败")
        self._refresh_account_history()

    def _enqueue_current(self) -> None:
        config = self.build_config(show_errors=True)
        if config is None:
            return
        self.store.enqueue(config)
        self.settings.remember_username(config.username)
        try:
            save_settings(self.settings, self._settings_path)
        except OSError:
            self.store.add_log("warning", "配置", "本地配置保存失败")
        self._refresh_account_history()
        self.store.add_log(
            "info",
            "队列",
            "已加入：%s · %s · %s"
            % (config.course_name or config.course_id, config.unit_label, config.mode.label),
        )

    def _remove_selected_queue(self) -> None:
        row = self.queue_list.currentRow()
        if row >= 0:
            self.store.remove_queue(row)

    def _refresh_queue(self) -> None:
        if not hasattr(self, "queue_list"):
            return
        self.queue_list.blockSignals(True)
        self.queue_list.clear()
        for index, config in enumerate(self.store.queue):
            text = "%d. %s · %s · %s" % (
                index + 1,
                config.course_name or config.course_id,
                config.unit_label,
                config.mode.label,
            )
            if config.username:
                text += " · %s" % mask_username(config.username)
            record = self.history.get(
                config.username,
                config.course_id,
                config.unit_index,
                config.mode.value,
            )
            if record is not None and record.has_result():
                text += " · 上次 成功%d/失败%d" % (record.succeeded, record.failed)
            self.queue_list.addItem(text)
        self.queue_list.blockSignals(False)

        has_items = bool(self.store.queue)
        self.queue_start_button.setEnabled(has_items and self._editable)
        self.queue_remove_button.setEnabled(has_items and self._editable)
        self.queue_clear_button.setEnabled(has_items and self._editable)

    def _on_mode_changed(self, *_) -> None:
        mode = self._current_mode()
        self.param_stack.setCurrentIndex(0 if mode is TaskMode.ACCURACY else 1)
        self.skip_completed_check.setVisible(mode is TaskMode.TIME)
        if self._chapters_current():
            self._refresh_chapter_labels()
            self._restore_type_state()
        self._refresh_validation()
        self._update_summary()

    def _update_summary(self, *_) -> None:
        if not hasattr(self, "summary_course"):
            return
        course = "—"
        if self.course_combo.currentData() is not None:
            course = self.course_combo.currentText().split("　")[0].strip() or "—"
        unit = self.unit_combo.currentText().strip() or "—"
        mode = self._current_mode()
        self.summary_course.setText(course)
        self.summary_unit.setText(unit)
        self.summary_chapters.setText(self._chapter_summary_text())
        self.summary_type.setText(mode.label)
        self.summary_param.setText(self._param_text(mode))
        self.summary_last.setText(self._last_result_text())
        self._update_next_step()

    def _next_step_text(self) -> str:
        if not self._editable:
            return "任务进行中，配置已锁定；请在“运行监控”查看进度，或在顶部暂停/停止。"
        if not self.username_edit.text().strip() or not self.password_edit.text():
            return "下一步：填写账号与密码，然后点击“刷新”加载课程。"
        if self._courses_loading:
            return "下一步：等待课程加载完成…"
        if self._load_error:
            return "下一步：查看课程错误，修正后点击“重试”或“刷新”。"
        if self.course_combo.currentData() is None:
            return "下一步：点击“刷新”加载账号下的课程。"
        if self._units_loading:
            return "下一步：等待单元列表加载完成…"
        if self._unit_load_error:
            return "下一步：查看单元错误，修正后点击“重试”。"
        if self._chapters_loading():
            return "下一步：等待章节列表加载完成…"
        if self._chapter_load_error:
            return "下一步：查看章节错误，修正后点击“重试”。"
        if self._chapters_loaded and self.chapter_list.count() == 0:
            return "下一步：切换单元或点击“重新加载”章节。"
        if not self.chapter_list.count():
            return "下一步：选择单元并加载章节。"
        if self._chapters_loaded and not self._selected_chapter_ids():
            return "下一步：至少勾选一个可执行章节。"
        if self._collect_errors():
            return "下一步：修正标红的表单项后再开始任务。"
        return "准备就绪：核对摘要后点击“开始任务”。"

    def _update_next_step(self) -> None:
        if not hasattr(self, "next_step_label"):
            return
        self.next_step_label.setText(self._next_step_text())
        if hasattr(self, "running_hint"):
            self.running_hint.setText(self._running_hint_text())
        course_error = bool(self._load_error)
        unit_error = bool(self._unit_load_error)
        chapter_error = bool(self._chapter_load_error)
        has_action = self._editable and (course_error or unit_error or chapter_error)
        self.retry_error_button.setVisible(has_action)
        self.error_log_button.setVisible(has_action)
        if has_action:
            if course_error:
                self.retry_error_button.setText("重新刷新课程")
            elif unit_error:
                self.retry_error_button.setText("重新加载单元")
            else:
                self.retry_error_button.setText("重新加载章节")

    def _running_hint_text(self) -> str:
        state = getattr(self.store, "state", TaskState.IDLE)
        if state is TaskState.STARTING:
            return "正在启动任务，配置已锁定；如长时间无响应可点击顶部“停止”。"
        if state is TaskState.PAUSING:
            return "暂停中：当前章节结束后暂停，配置已锁定。"
        if state is TaskState.PAUSED:
            return "已暂停：可在“运行监控”继续或停止；已提交章节不会回滚。"
        if state is TaskState.STOPPING:
            return "停止中：正在等待当前请求结束；已提交章节不会回滚。"
        return "任务运行中，配置已锁定；可在“运行监控”查看进度或暂停/停止。"

    def _param_text(self, mode: TaskMode) -> str:
        if mode is TaskMode.ACCURACY:
            if self.accuracy_fixed_radio.isChecked():
                return "%d%% · 固定" % self.accuracy_fixed_spin.value()
            return "%d–%d%% · 随机" % (
                self.accuracy_min_spin.value(),
                self.accuracy_max_spin.value(),
            )
        if self.duration_fixed_radio.isChecked():
            return "%d 秒 · 固定" % self.duration_fixed_spin.value()
        return "%d–%d 秒 · 随机" % (
            self.duration_min_spin.value(),
            self.duration_max_spin.value(),
        )

    def _on_course_changed(self, *_) -> None:
        self._request_units()
        self._refresh_validation()

    def _on_unit_changed(self, *_) -> None:
        self._request_chapters()
        self._refresh_validation()

    # ---- 章节清单 ----

    def _current_chapters_target(self):
        course_id = self.course_combo.currentData()
        if course_id is None:
            return None
        return (str(course_id), int(self.unit_combo.currentData() or 0))

    def _request_chapters(self) -> None:
        self._chapter_load_error = ""
        self.chapter_list.blockSignals(True)
        self.chapter_list.clear()
        self.chapter_list.blockSignals(False)
        self._chapters_loaded = False
        self._chapters_target = None
        self._sync_chapter_buttons()

        target = self._current_chapters_target()
        if target is None:
            self._pending_chapters = None
            self.chapter_status.setText("选择课程与单元后加载章节。")
            self._refresh_validation()
            self._update_summary()
            return

        self._pending_chapters = target
        self.chapter_status.setText("章节加载中…")
        self.chapters_requested.emit(target[0], target[1])
        self._refresh_validation()
        self._update_summary()

    def set_chapters(self, payload: object) -> None:
        if not isinstance(payload, dict):
            return
        self._chapter_load_error = ""
        target = (
            str(payload.get("course_id") or ""),
            _to_int(payload.get("unit_index"), 0),
        )
        if target != self._current_chapters_target():
            # 返回结果已过期，按当前选择重新加载
            self._request_chapters()
            return

        items = payload.get("items") or []
        if not isinstance(items, list):
            items = []
        self.chapter_list.blockSignals(True)
        try:
            self.chapter_list.clear()
            for item in items:
                if not isinstance(item, dict):
                    continue
                chapter = QListWidgetItem()
                chapter.setFlags(chapter.flags() | Qt.ItemIsUserCheckable)
                chapter.setData(CHAPTER_ID_ROLE, str(item.get("id") or ""))
                chapter.setData(CHAPTER_DONE_ROLE, bool(item.get("completed")))
                chapter.setData(CHAPTER_VISIBLE_ROLE, bool(item.get("visible", True)))
                label = str(item.get("name") or item.get("id") or "")
                unit_name = str(item.get("unit_name") or "")
                if unit_name:
                    label = "%s · %s" % (unit_name, label)
                if item.get("completed"):
                    label += "　已完成"
                if not item.get("visible", True):
                    label += "　未开放"
                chapter.setData(CHAPTER_LABEL_ROLE, label)
                chapter.setText(label)
                chapter.setCheckState(Qt.Checked)
                self.chapter_list.addItem(chapter)
        finally:
            self.chapter_list.blockSignals(False)

        self._chapters_loaded = True
        self._chapters_target = target
        self._pending_chapters = None
        self._apply_skip_filter()
        self._refresh_chapter_labels()
        self._restore_type_state()
        self._update_chapter_status()
        self._sync_chapter_buttons()
        self._refresh_validation()
        self._update_summary()

    @staticmethod
    def _set_item_enabled(item: QListWidgetItem, enabled: bool) -> None:
        flags = item.flags()
        if enabled:
            flags |= Qt.ItemIsEnabled
        else:
            flags &= ~Qt.ItemIsEnabled
        item.setFlags(flags)

    @staticmethod
    def _item_enabled(item: QListWidgetItem) -> bool:
        return bool(item.flags() & Qt.ItemIsEnabled)

    def _apply_skip_filter(self) -> None:
        mode = self._current_mode()
        skip = True if mode is TaskMode.ACCURACY else self.skip_completed_check.isChecked()
        record = self._current_record()
        executed = set(record.executed_ids) if record else set()
        self.chapter_list.blockSignals(True)
        for index in range(self.chapter_list.count()):
            item = self.chapter_list.item(index)
            completed = bool(item.data(CHAPTER_DONE_ROLE))
            visible = bool(item.data(CHAPTER_VISIBLE_ROLE))
            chapter_id = str(item.data(CHAPTER_ID_ROLE))
            skipped = completed or chapter_id in executed or not visible
            self._set_item_enabled(item, visible and not (skip and skipped))
            if not visible:
                item.setCheckState(Qt.Unchecked)
            elif skip and skipped:
                item.setCheckState(Qt.Unchecked)
            elif completed and not skip:
                item.setCheckState(Qt.Checked)
        self.chapter_list.blockSignals(False)

    def _on_skip_completed_changed(self, *_) -> None:
        self._apply_skip_filter()
        self._update_chapter_status()
        self._refresh_validation()
        self._update_summary()
        self._persist_selection()

    def _set_all_chapters_checked(self, checked: bool) -> None:
        if not self._chapters_current():
            return
        if checked and self.chapter_list.count():
            enabled = [
                index
                for index in range(self.chapter_list.count())
                if self._item_enabled(self.chapter_list.item(index))
            ]
            if not enabled:
                # 全部章节都因「跳过已完成」被禁用：取消过滤后再全选
                self.skip_completed_check.setChecked(False)
        self.chapter_list.blockSignals(True)
        for index in range(self.chapter_list.count()):
            item = self.chapter_list.item(index)
            if self._item_enabled(item):
                item.setCheckState(Qt.Checked if checked else Qt.Unchecked)
        self.chapter_list.blockSignals(False)
        self._update_chapter_status()
        self._refresh_validation()
        self._update_summary()
        self._persist_selection()

    def _on_chapter_item_changed(self, *_) -> None:
        self._update_chapter_status()
        self._refresh_validation()
        self._update_summary()
        self._persist_selection()

    def _selected_chapter_ids(self) -> list[str]:
        if not self._chapters_current():
            return []
        selected = []
        for index in range(self.chapter_list.count()):
            item = self.chapter_list.item(index)
            if self._item_enabled(item) and item.checkState() == Qt.Checked:
                selected.append(str(item.data(CHAPTER_ID_ROLE)))
        return selected

    def _update_chapter_status(self) -> None:
        total = self.chapter_list.count()
        if not total:
            if self._chapters_loaded:
                self.chapter_status.setText("该单元没有章节")
            return
        done = sum(
            1
            for index in range(total)
            if bool(self.chapter_list.item(index).data(CHAPTER_DONE_ROLE))
        )
        hidden = sum(
            1
            for index in range(total)
            if not bool(self.chapter_list.item(index).data(CHAPTER_VISIBLE_ROLE))
        )
        suffix = "，未开放 %d 章" % hidden if hidden else ""
        self.chapter_status.setText(
            "共 %d 章，已选 %d 章（已完成 %d 章%s）"
            % (total, len(self._selected_chapter_ids()), done, suffix)
        )

    def _chapter_summary_text(self) -> str:
        if self._units_loading:
            return "单元加载中…"
        if self._chapters_loading():
            return "章节加载中…"
        if not self._chapters_current():
            return "全部章节"
        total = self.chapter_list.count()
        if not total:
            return "无章节"
        return "已选 %d / %d 章" % (len(self._selected_chapter_ids()), total)

    def _chapters_loading(self) -> bool:
        return self._pending_chapters is not None and not self._chapters_loaded

    def _chapters_current(self) -> bool:
        return self._chapters_loaded and self._chapters_target == self._current_chapters_target()

    def _sync_chapter_buttons(self) -> None:
        enabled = (
            self._editable
            and self._chapters_current()
            and self.chapter_list.count() > 0
        )
        self.chapters_all_button.setEnabled(enabled)
        self.chapters_none_button.setEnabled(enabled)

    # ---- 按类型的执行记录 ----

    def _history_key(self):
        course_id = self.course_combo.currentData()
        username = self.username_edit.text().strip()
        if course_id is None or not username:
            return None
        return (
            username,
            str(course_id),
            int(self.unit_combo.currentData() or 0),
            self._current_mode().value,
        )

    def _current_record(self):
        key = self._history_key()
        if key is None:
            return None
        return self.history.get(*key)

    def _executed_ids(self) -> set:
        record = self._current_record()
        return set(record.executed_ids) if record else set()

    def _refresh_chapter_labels(self) -> None:
        executed = self._executed_ids()
        self.chapter_list.blockSignals(True)
        for index in range(self.chapter_list.count()):
            item = self.chapter_list.item(index)
            base = str(item.data(CHAPTER_LABEL_ROLE) or "")
            chapter_id = str(item.data(CHAPTER_ID_ROLE))
            suffix = "　本类型已执行" if chapter_id in executed else ""
            item.setText(base + suffix)
        self.chapter_list.blockSignals(False)

    def _restore_type_state(self) -> None:
        """切换任务类型/单元/账号后恢复该类型的勾选与跳过开关。"""
        if not self._chapters_current():
            return
        record = self._current_record()
        self._restoring_type = True
        try:
            has_selection = bool(record is not None and record.selection_saved)
            self.skip_completed_check.blockSignals(True)
            self.skip_completed_check.setChecked(
                bool(record.skip_completed) if has_selection else True
            )
            self.skip_completed_check.blockSignals(False)
            self._apply_skip_filter()

            selected = set(record.selected_ids) if has_selection else None
            self.chapter_list.blockSignals(True)
            for index in range(self.chapter_list.count()):
                item = self.chapter_list.item(index)
                if not self._item_enabled(item):
                    continue
                chapter_id = str(item.data(CHAPTER_ID_ROLE))
                checked = True if selected is None else chapter_id in selected
                item.setCheckState(Qt.Checked if checked else Qt.Unchecked)
            self.chapter_list.blockSignals(False)
        finally:
            self._restoring_type = False
        self._update_chapter_status()
        self._refresh_validation()
        self._update_summary()

    def _persist_selection(self) -> None:
        if self._restoring_type or not self._chapters_current():
            return
        key = self._history_key()
        if key is None:
            return
        self.history.remember_selection(
            *key, self._selected_chapter_ids(), self.skip_completed_check.isChecked()
        )

    def _last_result_text(self) -> str:
        record = self._current_record()
        if record is None or not record.has_result():
            return "—"
        when = record.updated_at.replace("T", " ")[:16]
        return "成功 %d · 失败 %d · %s" % (record.succeeded, record.failed, when)

    def reload_history(self) -> None:
        """任务结束后重新读取执行记录并刷新展示。"""
        self.history.reload()
        if self._chapters_current():
            self._refresh_chapter_labels()
            self._restore_type_state()
        self._update_summary()
        self._refresh_queue()

    def _on_account_committed(self) -> None:
        if self._chapters_current():
            self._refresh_chapter_labels()
            self._apply_skip_filter()
            self._restore_type_state()
        self._update_summary()

    def _current_mode(self) -> TaskMode:
        return TaskMode.ACCURACY if self.accuracy_card.radio.isChecked() else TaskMode.TIME

    def _request_units(self) -> None:
        self._unit_load_error = ""
        self._chapter_load_error = ""
        self._units_loading = False
        self._units_seq += 1
        course_id = self.course_combo.currentData()
        self.unit_combo.blockSignals(True)
        self.unit_combo.clear()
        if course_id is None:
            self.unit_combo.addItem("全部单元", 0)
            self.unit_combo.blockSignals(False)
            self._reset_chapters("选择课程与单元后加载章节。")
            self._update_summary()
            return
        self._units_loading = True
        self.unit_combo.addItem("单元加载中…", 0)
        self.unit_combo.blockSignals(False)
        self._reset_chapters("等待单元列表…")
        self._update_summary()
        request_id = self._units_seq
        self.units_requested.emit(str(course_id))
        self.units_requested_tagged.emit(str(course_id), request_id)

    def _reset_chapters(self, message: str) -> None:
        self.chapter_list.blockSignals(True)
        self.chapter_list.clear()
        self.chapter_list.blockSignals(False)
        self._chapters_loaded = False
        self._chapters_target = None
        self._pending_chapters = None
        self._chapter_load_error = ""
        self.chapter_status.setText(message)
        self._sync_chapter_buttons()
        self._refresh_validation()
        self._update_summary()

    def _finish_refresh(self) -> None:
        self._courses_loading = False
        self._refresh_timer.stop()
        self.refresh_button.setEnabled(self._editable)
        self.refresh_button.setText("刷新")
        self._refresh_validation()
        self._update_summary()

    def _on_refresh_timeout(self) -> None:
        if not self._editable:
            return
        self._units_loading = False
        self._courses_seq += 1
        self._units_seq += 1
        self._load_error = _friendly_error("TIMEOUT", "")
        self.course_combo.blockSignals(True)
        self.course_combo.clear()
        self.course_combo.addItem("课程加载超时，可重试", None)
        self.course_combo.blockSignals(False)
        self._reset_chapters("等待课程信息…")
        self._finish_refresh()
        self.store.add_log(
            "warning",
            "课程",
            "刷新超时（%d 秒），已恢复操作" % (REFRESH_TIMEOUT_MS // 1000),
        )

    def _open_log_dir(self) -> None:
        path = get_log_path()
        directory = path.parent if path else default_log_dir()
        open_directory(directory, self)

    def _refresh_courses(self) -> None:
        self._load_error = ""
        self._unit_load_error = ""
        self._chapter_load_error = ""
        self._courses_from_cache = False
        self._courses_username = ""
        self._courses_loading = False
        self._units_loading = False
        self._courses_seq += 1
        self._units_seq += 1
        username = self.username_edit.text().strip()
        password = self.password_edit.text()

        self.course_combo.blockSignals(True)
        self.course_combo.clear()
        if not username or not password:
            self._refresh_timer.stop()
            self.course_combo.addItem("填写账号后刷新课程", None)
            self.course_combo.blockSignals(False)
            self._request_units()
            self._refresh_validation()
            return

        self.course_combo.addItem("正在登录并加载课程…", None)
        self.course_combo.blockSignals(False)
        self.refresh_button.setEnabled(False)
        self.refresh_button.setText("刷新中…")
        self.unit_combo.blockSignals(True)
        self.unit_combo.clear()
        self.unit_combo.addItem("等待课程列表…", 0)
        self.unit_combo.blockSignals(False)
        self._reset_chapters("等待课程列表…")
        self._courses_loading = True
        self._refresh_timer.start(REFRESH_TIMEOUT_MS)
        request_id = self._courses_seq
        self.courses_requested.emit(username, password)
        self.courses_requested_tagged.emit(username, password, request_id)

    # ---- sidecar 回填 ----

    def set_prep_stage(self, text: str) -> None:
        if not self._refresh_timer.isActive() or self.course_combo.count() == 0:
            return
        self.course_combo.setItemText(0, text)

    def set_courses(self, items: list, owner=None, request_id=None) -> None:
        if request_id is not None and request_id != self._courses_seq:
            return
        current_username = self.username_edit.text().strip()
        if owner is not None and owner != current_username:
            return
        effective_username = owner if owner is not None else current_username
        self._load_error = ""
        self._unit_load_error = ""
        self._chapter_load_error = ""
        self._courses_username = ""
        self._courses_from_cache = False
        self._units_loading = False
        self.course_combo.blockSignals(True)
        valid = [item for item in items if isinstance(item, dict)]
        try:
            self.course_combo.clear()
            if not valid:
                self.course_combo.addItem("账号下没有课程", None)
                self._load_error = "账号下没有课程"
            else:
                for item in valid:
                    name = str(item.get("name") or "")
                    percent = _to_int(item.get("percent"), 0)
                    self.course_combo.addItem(
                        f"{name}　完成度 {percent}%", str(item.get("id") or "")
                    )
                if self._restore_course_id:
                    target = self._restore_course_id
                    self._restore_course_id = ""
                    index = self.course_combo.findData(target)
                    if index >= 0:
                        self.course_combo.setCurrentIndex(index)
                self._courses_username = effective_username
        finally:
            self.course_combo.blockSignals(False)
            self._finish_refresh()
        if not valid:
            self._units_seq += 1
            self.unit_combo.blockSignals(True)
            self.unit_combo.clear()
            self.unit_combo.addItem("全部单元", 0)
            self.unit_combo.blockSignals(False)
            self._reset_chapters("等待课程信息…")
            self._update_summary()
            return
        self._courses_from_cache = False
        if effective_username:
            self.cache.save(effective_username, valid)
        self.store.add_log("info", "课程", f"已加载 {len(valid)} 门课程")
        self._request_units()

    def set_units(self, items: list, course_id=None, request_id=None) -> None:
        if request_id is not None and request_id != self._units_seq:
            return
        if course_id is not None and str(course_id) != str(self.course_combo.currentData()):
            return
        self._units_loading = False
        self._unit_load_error = ""
        self._chapter_load_error = ""
        self.unit_combo.blockSignals(True)
        valid = [item for item in items if isinstance(item, dict)]
        try:
            self.unit_combo.clear()
            self.unit_combo.addItem("全部单元", 0)
            for item in valid:
                unitname = str(item.get("unitname") or "")
                name = str(item.get("name") or "")
                label = f"{unitname}　{name}".strip()
                self.unit_combo.addItem(label, _to_int(item.get("index"), 0))
            if self._restore_unit_index:
                target = self._restore_unit_index
                self._restore_unit_index = 0
                index = self.unit_combo.findData(target)
                if index >= 0:
                    self.unit_combo.setCurrentIndex(index)
        finally:
            self.unit_combo.blockSignals(False)
            self._refresh_validation()
            self._update_summary()
        self._request_chapters()

    def set_prep_error(self, code: str, message: str = "", request_id=None) -> None:
        if request_id is not None and request_id != self._courses_seq:
            return
        if message == "" and code not in ERROR_CODES:
            message = code
            code = ""
        self._load_error = _friendly_error(code, message)
        self._unit_load_error = ""
        self._chapter_load_error = ""
        self._units_loading = False
        self._courses_username = ""
        self._refresh_timer.stop()
        self.course_combo.blockSignals(True)
        self.course_combo.clear()
        self.course_combo.addItem("课程加载失败，见下方提示", None)
        self.course_combo.blockSignals(False)
        self.unit_combo.blockSignals(True)
        self.unit_combo.clear()
        self.unit_combo.addItem("全部单元", 0)
        self.unit_combo.blockSignals(False)
        self._courses_from_cache = False
        if code in ("NETWORK_ERROR", "TIMEOUT"):
            cached = self.cache.load(self.username_edit.text().strip())
            if cached is not None:
                self._apply_cached_courses(*cached)
                self._courses_username = self.username_edit.text().strip()
        self._reset_chapters("等待课程信息…")
        self._finish_refresh()
        self.store.add_log("error", "课程", message or self._load_error)

    def set_units_error(
        self, code: str, message: str = "", course_id=None, request_id=None
    ) -> None:
        if request_id is not None and request_id != self._units_seq:
            return
        if course_id is not None and str(course_id) != str(self.course_combo.currentData()):
            return
        if message == "" and code not in ERROR_CODES:
            message = code
            code = ""
        self._units_loading = False
        self._unit_load_error = _friendly_error(code, message)
        self._chapter_load_error = ""
        self.unit_combo.blockSignals(True)
        self.unit_combo.clear()
        self.unit_combo.addItem("单元加载失败，见下方提示", None)
        self.unit_combo.blockSignals(False)
        self._reset_chapters("等待单元信息…")
        self._refresh_validation()
        self._update_summary()

    def set_chapters_error(self, code: str, message: str = "") -> None:
        if message == "" and code not in ERROR_CODES:
            message = code
            code = ""
        friendly = _friendly_error(code, message)
        self._chapter_load_error = friendly
        self._reset_chapters("章节加载失败，见下方提示")
        self._chapter_load_error = friendly
        self._refresh_validation()
        self._update_summary()

    def _apply_cached_courses(self, courses, saved_at: str) -> None:
        self.course_combo.blockSignals(True)
        self.course_combo.clear()
        for item in courses:
            name = str(item.get("name") or "")
            percent = _to_int(item.get("percent"), 0)
            self.course_combo.addItem(
                "%s　完成度 %d%%（离线缓存）" % (name, percent),
                str(item.get("id") or ""),
            )
        self.course_combo.blockSignals(False)
        self._courses_from_cache = True
        when = str(saved_at).replace("T", " ")[:16]
        self._load_error = (
            "网络未恢复，显示离线缓存（%s），刷新成功后才能启动任务" % when
        )

    def _collect_errors(self) -> dict[str, str]:
        errors: dict[str, str] = {}

        username = self.username_edit.text().strip()
        if not username:
            errors["username"] = "请输入用户名"
        elif len(username) > 64:
            errors["username"] = "用户名不超过 64 个字符"

        password = self.password_edit.text()
        if not password:
            errors["password"] = "请输入密码"
        elif len(password) > 128:
            errors["password"] = "密码不超过 128 个字符"

        if self.course_combo.currentData() is None:
            errors["course"] = "请填写账号并刷新课程"
        elif self._courses_from_cache:
            errors["course"] = "离线缓存不可启动任务，请先刷新课程"

        if self._unit_load_error:
            errors["unit"] = self._unit_load_error
        elif self._units_loading:
            errors["unit"] = "单元加载中，请稍候"
        if self._chapter_load_error:
            errors["chapters"] = self._chapter_load_error
        elif self._chapters_loading():
            errors["chapters"] = "章节加载中，请稍候"
        elif self._chapters_loaded:
            if self.chapter_list.count() == 0:
                errors["chapters"] = "该单元没有章节"
            elif not self._selected_chapter_ids():
                errors["chapters"] = "请至少选择一个章节"

        mode = self._current_mode()
        if mode is TaskMode.ACCURACY and not self.accuracy_fixed_radio.isChecked():
            if self.accuracy_min_spin.value() > self.accuracy_max_spin.value():
                errors["param"] = "正确率下限不能大于上限"
        if mode is TaskMode.TIME and not self.duration_fixed_radio.isChecked():
            if self.duration_min_spin.value() > self.duration_max_spin.value():
                errors["param"] = "时长下限不能大于上限"

        return errors

    def _refresh_validation(self, *_) -> None:
        errors = self._collect_errors()
        self._show_error(self.username_error, errors.get("username"))
        self._show_error(self.password_error, errors.get("password"))
        self._show_error(
            self.course_error, self._load_error or errors.get("course")
        )
        self._show_error(self.unit_error, errors.get("unit"))
        self._show_error(self.chapter_error, errors.get("chapters"))
        self._show_error(self.param_error, errors.get("param"))
        self._mark_error(self.username_edit, "username" in errors)
        self._mark_error(self.password_edit, "password" in errors)
        self.start_button.setEnabled(self._editable and not errors)
        reason = ""
        if not self._editable:
            reason = "任务进行中，配置已锁定"
        elif errors:
            reason = next(iter(errors.values()))
        self.start_button.setToolTip(reason)
        self.start_button.setAccessibleDescription(reason)
        self._update_next_step()

    def _apply_param_enabled(self, *_) -> None:
        accuracy_fixed = self.accuracy_fixed_radio.isChecked()
        self.accuracy_fixed_spin.setEnabled(self._editable and accuracy_fixed)
        self.accuracy_min_spin.setEnabled(self._editable and not accuracy_fixed)
        self.accuracy_max_spin.setEnabled(self._editable and not accuracy_fixed)

        duration_fixed = self.duration_fixed_radio.isChecked()
        self.duration_fixed_spin.setEnabled(self._editable and duration_fixed)
        self.duration_min_spin.setEnabled(self._editable and not duration_fixed)
        self.duration_max_spin.setEnabled(self._editable and not duration_fixed)
        self._update_summary()

    def _show_error(self, label: QLabel, message: str | None) -> None:
        label.setText(message or "")
        label.setVisible(bool(message))

    def _mark_error(self, widget: QLineEdit, has_error: bool) -> None:
        widget.setProperty("error", has_error)
        widget.style().unpolish(widget)
        widget.style().polish(widget)

    # ---- 对外接口 ----

    def build_config(self, show_errors: bool = False):
        """校验并返回 TaskConfig；存在错误时返回 None。"""
        self._refresh_validation()
        errors = self._collect_errors()
        if errors:
            if show_errors:
                targets = (
                    ("username", self.username_edit),
                    ("password", self.password_edit),
                    ("course", self.course_combo),
                    ("unit", self.unit_combo),
                    ("chapters", self.chapter_list),
                    ("param", self.param_stack),
                )
                for key, widget in targets:
                    if key not in errors:
                        continue
                    if self._scroll is not None:
                        self._scroll.ensureWidgetVisible(widget, 24, 24)
                    if widget.focusPolicy() != Qt.NoFocus:
                        widget.setFocus()
                    break
            return None

        course_text = self.course_combo.currentText()
        course_name = course_text.split("　")[0]
        mode = self._current_mode()

        return TaskConfig(
            username=self.username_edit.text().strip(),
            password=self.password_edit.text(),
            mode=mode,
            course_id=str(self.course_combo.currentData()),
            course_name=course_name,
            unit_index=int(self.unit_combo.currentData() or 0),
            chapter_ids=self._selected_chapter_ids(),
            skip_completed=self.skip_completed_check.isChecked(),
            accuracy=RangeParam(
                mode="fixed" if self.accuracy_fixed_radio.isChecked() else "random",
                fixed=self.accuracy_fixed_spin.value(),
                minimum=self.accuracy_min_spin.value(),
                maximum=self.accuracy_max_spin.value(),
            ),
            duration=RangeParam(
                mode="fixed" if self.duration_fixed_radio.isChecked() else "random",
                fixed=self.duration_fixed_spin.value(),
                minimum=self.duration_min_spin.value(),
                maximum=self.duration_max_spin.value(),
            ),
        )

    @property
    def notify_on_finish(self) -> bool:
        return self.notify_checkbox.isChecked()

    def set_editable(self, editable: bool) -> None:
        self._editable = editable
        if not editable:
            if self.show_password.isChecked():
                self.show_password.setChecked(False)
            self.password_edit.setEchoMode(QLineEdit.Password)
        widgets = (
            self.username_edit,
            self.password_edit,
            self.show_password,
            self.account_combo,
            self.accuracy_card,
            self.time_card,
            self.course_combo,
            self.refresh_button,
            self.unit_combo,
            self.skip_completed_check,
            self.chapters_reload_button,
            self.chapters_all_button,
            self.chapters_none_button,
            self.chapter_list,
            self.accuracy_fixed_radio,
            self.accuracy_random_radio,
            self.duration_fixed_radio,
            self.duration_random_radio,
            self.advanced_toggle,
            self.notify_checkbox,
            self.clear_password_button,
            self.reset_button,
            self.queue_add_button,
            self.queue_list,
        )
        for widget in widgets:
            widget.setEnabled(editable)
        self.running_hint.setVisible(not editable)
        self.running_hint.setText(self._running_hint_text())
        self._apply_param_enabled()
        self._sync_chapter_buttons()
        self._refresh_validation()
        self._refresh_queue()

    def reset(self) -> None:
        self._restore_course_id = ""
        self._restore_unit_index = 0
        self.username_edit.clear()
        self.password_edit.clear()
        self.show_password.setChecked(False)
        self.account_combo.setCurrentIndex(0)
        self.accuracy_card.radio.setChecked(True)
        self.accuracy_fixed_radio.setChecked(True)
        self.accuracy_fixed_spin.setValue(100)
        self.accuracy_min_spin.setValue(70)
        self.accuracy_max_spin.setValue(100)
        self.duration_fixed_radio.setChecked(True)
        self.duration_fixed_spin.setValue(30)
        self.duration_min_spin.setValue(10)
        self.duration_max_spin.setValue(30)
        self.skip_completed_check.setChecked(True)
        self._reset_chapters("选择课程与单元后加载章节。")
        self._on_mode_changed()
        self._refresh_courses()
        self._apply_param_enabled()
