"""应用管理页：前台卡片 + 应用列表 + 详情/卸载面板。"""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..models import CRITICAL_PACKAGES, AppInfo, DeviceInfo, ForegroundInfo
from . import icons
from .app_table import AppTableModel, AppTableView
from .common import ElidedLabel, EmptyState, badge_style, get_app_pixmap, make_badge
from .foreground_card import ForegroundCard
from .styles import MUTED

SORT_OPTIONS = [
    ("name", "名称 A → Z"),
    ("package", "包名 A → Z"),
    ("system", "系统应用优先"),
    ("user", "用户应用优先"),
]


class AppsPage(QWidget):
    scan_requested = Signal()
    foreground_refresh_requested = Signal()
    uninstall_requested = Signal(object, str)
    freeze_requested = Signal(object, str)
    root_command_requested = Signal()
    notify = Signal(str, str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("PageWidget")
        self.all_apps: dict[str, AppInfo] = {}
        self.filtered: list[AppInfo] = []
        self.device: DeviceInfo = DeviceInfo()
        self.foreground: ForegroundInfo = ForegroundInfo()
        self.foreground_pkg: str = ""
        self.selected_pkg: str = ""
        self.filter_mode: str = "all"
        self.sort_mode: str = "name"
        self.search_text: str = ""
        self.scanning: bool = False
        self.busy: bool = False
        self.stage_text: str = ""
        self.op_text: str = ""
        self._rebuilding: bool = False
        self.root_command: str = ""
        self._build_ui()

    # ================================================================== 构建界面
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 20, 28, 22)
        root.setSpacing(14)

        # ---------- 页面标题栏
        header = QHBoxLayout()
        header.setSpacing(12)
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title = QLabel("应用管理")
        title.setObjectName("pageTitle")
        self.subtitle_label = QLabel("选择 Root 提权命令 · 管理系统应用与用户应用")
        self.subtitle_label.setObjectName("pageSubtitle")
        title_col.addWidget(title)
        title_col.addWidget(self.subtitle_label)
        header.addLayout(title_col)
        header.addStretch(1)

        self.root_cmd_btn = QPushButton(" 选择 Root 命令")
        self.root_cmd_btn.setObjectName("rootCommandButton")
        self.root_cmd_btn.setIcon(icons.get_icon("zap", "#4338CA", 14))
        self.root_cmd_btn.setIconSize(QSize(14, 14))
        self.root_cmd_btn.setFixedHeight(34)
        self.root_cmd_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.root_cmd_btn.setStyleSheet(
            "QPushButton { background: #FFFFFF; border: 1px solid #E7EBF3; border-radius: 17px; padding: 0 13px; "
            "color: #4338CA; font-size: 12px; font-weight: 600; } "
            "QPushButton:hover { background: #F5F7FF; border-color: #C7D2FE; } "
            "QPushButton:pressed { background: #EEF2FF; } "
            "QPushButton:disabled { color: #B3BDCE; background: #FAFBFD; }"
        )
        self.root_cmd_btn.setToolTip("选择 Root 提权命令（su / suu / 其他）")
        self.root_cmd_btn.clicked.connect(self.root_command_requested.emit)
        header.addWidget(self.root_cmd_btn)

        self.device_pill = QFrame()
        self.device_pill.setStyleSheet("QFrame { background: #FFFFFF; border: 1px solid #E7EBF3; border-radius: 17px; } QLabel { border: none; background: transparent; color: #55627A; font-size: 12px; }")
        pill_layout = QHBoxLayout(self.device_pill)
        pill_layout.setContentsMargins(12, 0, 5, 0)
        pill_layout.setSpacing(6)
        pill_icon = QLabel()
        pill_icon.setPixmap(icons.get_pixmap("phone", "#64748B", 15))
        pill_icon.setStyleSheet("border: none; background: transparent;")
        pill_layout.addWidget(pill_icon)
        self.device_label = QLabel("正在连接设备…")
        self.device_label.setStyleSheet("border: none; background: transparent; color: #55627A; font-size: 12px;")
        pill_layout.addWidget(self.device_label)
        self.refresh_btn = QPushButton(" 刷新")
        self.refresh_btn.setObjectName("secondaryButton")
        self.refresh_btn.setIcon(icons.get_icon("refresh", "#4B586F", 15))
        self.refresh_btn.setIconSize(QSize(15, 15))
        self.refresh_btn.setFixedHeight(30)
        self.refresh_btn.setStyleSheet("QPushButton { border: none; background: transparent; color: #4338CA; font-size: 12px; font-weight: 700; padding: 0 8px; border-radius: 12px; } QPushButton:hover { background: #EEF2FF; } QPushButton:pressed { background: #E0E7FF; } QPushButton:disabled { color: #B3BDCE; }")
        self.refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_btn.setToolTip("重新读取设备、应用列表、图标与前台应用")
        self.refresh_btn.clicked.connect(self.scan_requested.emit)
        pill_layout.addWidget(self.refresh_btn)
        header.addWidget(self.device_pill)
        root.addLayout(header)

        # ---------- 前台应用卡片
        self.foreground_card = ForegroundCard()
        self.foreground_card.uninstall_requested.connect(self.uninstall_requested.emit)
        self.foreground_card.freeze_requested.connect(self.freeze_requested.emit)
        self.foreground_card.refresh_requested.connect(self.foreground_refresh_requested.emit)
        root.addWidget(self.foreground_card)

        # ---------- 列表 + 详情
        content = QHBoxLayout()
        content.setSpacing(16)
        content.setContentsMargins(0, 0, 0, 0)

        list_card = QFrame()
        list_card.setObjectName("Card")
        list_card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        list_layout = QVBoxLayout(list_card)
        list_layout.setContentsMargins(0, 0, 0, 0)
        list_layout.setSpacing(0)

        # 列表标题 + 搜索 + 排序
        top_bar = QHBoxLayout()
        top_bar.setContentsMargins(24, 16, 22, 8)
        top_bar.setSpacing(8)
        list_title = QLabel("应用列表")
        list_title.setObjectName("cardTitle")
        top_bar.addWidget(list_title)
        self.count_label = QLabel("正在读取…")
        self.count_label.setObjectName("mutedLabel")
        top_bar.addWidget(self.count_label)
        top_bar.addStretch(1)

        self.search_edit = QLineEdit()
        self.search_edit.setObjectName("searchBox")
        self.search_edit.setPlaceholderText("搜索名称或包名…")
        self.search_edit.setFixedWidth(208)
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.addAction(icons.get_icon("search", "#94A3B8", 15), QLineEdit.ActionPosition.LeadingPosition)
        self.search_edit.textChanged.connect(self._on_search_changed)
        top_bar.addWidget(self.search_edit)

        self.sort_combo = QComboBox()
        self.sort_combo.setObjectName("sortCombo")
        self.sort_combo.setFixedWidth(120)
        self.sort_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        for key, label in SORT_OPTIONS:
            self.sort_combo.addItem(label, key)
        self.sort_combo.currentIndexChanged.connect(self._on_sort_changed)
        top_bar.addWidget(self.sort_combo)
        list_layout.addLayout(top_bar)

        # 筛选按钮 + 冻结/卸载所选。
        # 宽屏时放在同一行；窗口较窄时冻结/卸载按钮自动换到第二行，避免按钮与筛选计数被压缩截断。
        self.filter_holder = QVBoxLayout()
        self.filter_holder.setContentsMargins(0, 0, 0, 0)
        self.filter_holder.setSpacing(0)
        self.filter_bar = QHBoxLayout()
        self.filter_bar.setContentsMargins(20, 2, 20, 8)
        self.filter_bar.setSpacing(4)
        self.action_bar = QHBoxLayout()
        self.action_bar.setContentsMargins(0, 0, 0, 0)
        self.action_bar.setSpacing(6)
        self.action_bar.addStretch(1)
        self.filter_group = QButtonGroup(self)
        self.filter_group.setExclusive(True)
        self.filter_buttons: dict[str, QPushButton] = {}
        for mode, text in (("all", "全部"), ("user", "用户应用"), ("system", "系统应用"), ("frozen", "已冻结")):
            btn = QPushButton(text)
            btn.setObjectName("filterChip")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setProperty("filterMode", mode)
            btn.clicked.connect(lambda checked=False, m=mode: self.set_filter(m))
            self.filter_group.addButton(btn)
            self.filter_buttons[mode] = btn
            self.filter_bar.addWidget(btn)
        self.filter_buttons["all"].setChecked(True)
        self.filter_bar.addStretch(1)
        self.list_freeze_btn = QPushButton(" 冻结所选")
        self.list_freeze_btn.setObjectName("freezeGhostButton")
        self.list_freeze_btn.setIcon(icons.get_icon("lock", "#1D4ED8", 15))
        self.list_freeze_btn.setIconSize(QSize(15, 15))
        self.list_freeze_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.list_freeze_btn.setEnabled(False)
        self.list_freeze_btn.clicked.connect(self._on_list_freeze)
        self.filter_bar.addWidget(self.list_freeze_btn)
        self.list_uninstall_btn = QPushButton(" 卸载所选应用")
        self.list_uninstall_btn.setObjectName("dangerGhostButton")
        self.list_uninstall_btn.setIcon(icons.get_icon("trash", "#E5484D", 15))
        self.list_uninstall_btn.setIconSize(QSize(15, 15))
        self.list_uninstall_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.list_uninstall_btn.setEnabled(False)
        self.list_uninstall_btn.clicked.connect(self._on_list_uninstall)
        self.filter_bar.addWidget(self.list_uninstall_btn)
        self.filter_holder.addLayout(self.filter_bar)
        self.filter_holder.addLayout(self.action_bar)
        list_layout.addLayout(self.filter_holder)
        self._compact_filter_bar: bool | None = None

        # 忙碌进度条
        self.busy_wrap = QWidget()
        busy_wrap_layout = QVBoxLayout(self.busy_wrap)
        busy_wrap_layout.setContentsMargins(22, 0, 22, 6)
        self.busy_bar = QProgressBar()
        self.busy_bar.setObjectName("busyBar")
        self.busy_bar.setRange(0, 0)
        self.busy_bar.setTextVisible(False)
        busy_wrap_layout.addWidget(self.busy_bar)
        self.busy_wrap.setVisible(False)
        list_layout.addWidget(self.busy_wrap)

        # 表头
        table_header = QFrame()
        table_header.setFixedHeight(32)
        table_header.setStyleSheet("QFrame { background: #FAFBFD; border-top: 1px solid #F1F3F9; border-bottom: 1px solid #F1F3F9; border-left: none; border-right: none; } QLabel { border: none; background: transparent; color: #8D99AE; font-size: 11px; font-weight: 600; }")
        th = QHBoxLayout(table_header)
        th.setContentsMargins(0, 0, 28, 0)
        th.setSpacing(0)
        h0 = QLabel("应用")
        h0.setStyleSheet("padding-left: 78px;")
        th.addWidget(h0, 1)
        h1 = QLabel("类型")
        h1.setFixedWidth(112)
        h1.setStyleSheet("padding-left: 24px;")
        th.addWidget(h1)
        h2 = QLabel("版本")
        h2.setFixedWidth(130)
        h2.setStyleSheet("padding-left: 12px;")
        th.addWidget(h2)
        h3 = QLabel("UID")
        h3.setFixedWidth(86)
        h3.setStyleSheet("padding-left: 12px;")
        th.addWidget(h3)
        list_layout.addWidget(table_header)

        # 表格与空状态
        self.table_stack = QStackedWidget()
        self.model = AppTableModel(self)
        self.table = AppTableView()
        self.table.setModel(self.model)
        self.table.selectionModel().currentRowChanged.connect(self._on_current_row_changed)
        self.table_stack.addWidget(self.table)
        self.empty_state = EmptyState("search", "没有找到匹配的应用", "尝试更换筛选条件或搜索关键字")
        self.table_stack.addWidget(self.empty_state)
        list_layout.addWidget(self.table_stack, 1)

        # 底部状态
        footer = QHBoxLayout()
        footer.setContentsMargins(24, 8, 22, 12)
        footer.setSpacing(8)
        self.footer_hint = ElidedLabel("等待加载应用列表…")
        self.footer_hint.setObjectName("mutedLabel")
        footer.addWidget(self.footer_hint, 1)
        footer_note = QLabel("数据由设备端 PackageManager 读取")
        footer_note.setStyleSheet("font-size: 11px; color: #A5AFC1;")
        footer.addWidget(footer_note)
        list_layout.addLayout(footer)
        content.addWidget(list_card, 1)

        # ---------- 详情面板
        detail_card = QFrame()
        detail_card.setObjectName("Card")
        detail_card.setFixedWidth(330)
        detail_card.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        detail_layout = QVBoxLayout(detail_card)
        detail_layout.setContentsMargins(22, 16, 22, 18)
        detail_layout.setSpacing(8)
        detail_top = QHBoxLayout()
        detail_top.setSpacing(6)
        detail_title = QLabel("应用详情")
        detail_title.setObjectName("cardTitle")
        detail_top.addWidget(detail_title)
        detail_top.addStretch(1)
        self.detail_state_badge = make_badge("未选择", "neutral")
        detail_top.addWidget(self.detail_state_badge)
        detail_layout.addLayout(detail_top)

        self.detail_stack = QStackedWidget()
        self.detail_stack.addWidget(EmptyState("apps", "选择一个应用", "从左侧列表点击应用\n查看图标、名称、版本与卸载方式"))
        detail_widget = QWidget()
        dw = QVBoxLayout(detail_widget)
        dw.setContentsMargins(0, 4, 0, 0)
        dw.setSpacing(9)

        dhead = QHBoxLayout()
        dhead.setSpacing(12)
        self.detail_icon = QLabel()
        self.detail_icon.setFixedSize(62, 62)
        self.detail_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.detail_icon.setStyleSheet("background: transparent;")
        dhead.addWidget(self.detail_icon, 0, Qt.AlignmentFlag.AlignTop)
        dhead_text = QVBoxLayout()
        dhead_text.setSpacing(2)
        self.detail_name = QLabel("应用名称")
        self.detail_name.setWordWrap(True)
        self.detail_name.setStyleSheet("font-size: 17px; font-weight: 700; color: #141C30; background: transparent;")
        self.detail_pkg = QLabel("包名")
        self.detail_pkg.setWordWrap(True)
        self.detail_pkg.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.detail_pkg.setStyleSheet("font-size: 11px; color: #7C879D; background: transparent;")
        dhead_text.addWidget(self.detail_name)
        dhead_text.addWidget(self.detail_pkg)
        dbadges = QHBoxLayout()
        dbadges.setSpacing(6)
        dbadges.setContentsMargins(0, 4, 0, 0)
        self.detail_type_badge = make_badge("读取中…", "neutral")
        dbadges.addWidget(self.detail_type_badge)
        self.detail_fg_badge = make_badge("前台运行中", "primary")
        self.detail_fg_badge.setVisible(False)
        dbadges.addWidget(self.detail_fg_badge)
        self.detail_frozen_badge = make_badge("已冻结", "frozen")
        self.detail_frozen_badge.setVisible(False)
        dbadges.addWidget(self.detail_frozen_badge)
        dbadges.addStretch(1)
        dhead_text.addLayout(dbadges)
        dhead_text.addStretch(1)
        dhead.addLayout(dhead_text, 1)
        dw.addLayout(dhead)

        self.info_box = QFrame()
        self.info_box.setObjectName("InfoBox")
        info_grid = QGridLayout(self.info_box)
        info_grid.setContentsMargins(13, 9, 11, 9)
        info_grid.setHorizontalSpacing(8)
        info_grid.setVerticalSpacing(5)
        self._info_values: dict[str, QLabel] = {}
        rows = [
            ("version", "版本号"),
            ("uid", "UID"),
            ("target_sdk", "目标 SDK"),
            ("install_time", "安装时间"),
            ("apk_size", "APK 大小"),
            ("apk_path", "APK 路径"),
        ]
        for idx, (key, label_text) in enumerate(rows):
            key_label = QLabel(label_text)
            key_label.setStyleSheet("font-size: 11.5px; color: #8A95AA; background: transparent; border: none;")
            key_label.setFixedWidth(58)
            value = ElidedLabel("—")
            value.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            value.setStyleSheet("font-size: 11.5px; color: #334155; background: transparent; border: none;")
            value.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            value.setFixedHeight(19)
            self._info_values[key] = value
            info_grid.addWidget(key_label, idx, 0, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            # 注意：带对齐参数 addWidget 时控件不会填满单元格，ElidedLabel 会退化成 12px 宽而只显示“…”；
            # 因此让标签自身负责左对齐，布局上不加对齐标志。
            info_grid.addWidget(value, idx, 1)
        info_grid.setColumnStretch(1, 1)
        dw.addWidget(self.info_box)

        # 卸载说明框
        self.warning_frame = QFrame()
        warning_layout = QHBoxLayout(self.warning_frame)
        warning_layout.setContentsMargins(11, 9, 11, 9)
        warning_layout.setSpacing(8)
        self.warning_icon = QLabel()
        self.warning_icon.setFixedSize(18, 18)
        self.warning_icon.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.warning_icon.setStyleSheet("background: transparent; border: none;")
        warning_layout.addWidget(self.warning_icon, 0, Qt.AlignmentFlag.AlignTop)
        warning_text_col = QVBoxLayout()
        warning_text_col.setSpacing(2)
        self.warning_title = QLabel("")
        self.warning_title.setWordWrap(True)
        self.warning_title.setStyleSheet("border: none; background: transparent;")
        self.warning_detail = QLabel("")
        self.warning_detail.setWordWrap(True)
        self.warning_detail.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.warning_detail.setStyleSheet("border: none; background: transparent;")
        warning_text_col.addWidget(self.warning_title)
        warning_text_col.addWidget(self.warning_detail)
        warning_layout.addLayout(warning_text_col, 1)
        dw.addWidget(self.warning_frame)
        dw.addStretch(1)

        buttons_row = QHBoxLayout()
        buttons_row.setSpacing(8)
        self.copy_pkg_btn = QPushButton(" 复制包名")
        self.copy_pkg_btn.setObjectName("secondaryButton")
        self.copy_pkg_btn.setIcon(icons.get_icon("copy", "#59677F", 14))
        self.copy_pkg_btn.setIconSize(QSize(14, 14))
        self.copy_pkg_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copy_pkg_btn.setEnabled(False)
        self.copy_pkg_btn.clicked.connect(self._on_copy_package)
        copy_row = QHBoxLayout()
        copy_row.setContentsMargins(0, 0, 0, 0)
        copy_row.addWidget(self.copy_pkg_btn)
        copy_row.addStretch(1)
        dw.addLayout(copy_row)
        self.detail_freeze_btn = QPushButton(" 冻结应用")
        self.detail_freeze_btn.setObjectName("freezeGhostButton")
        self.detail_freeze_btn.setIcon(icons.get_icon("lock", "#1D4ED8", 15))
        self.detail_freeze_btn.setIconSize(QSize(15, 15))
        self.detail_freeze_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.detail_freeze_btn.setEnabled(False)
        self.detail_freeze_btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.detail_freeze_btn.clicked.connect(self._on_detail_freeze)
        buttons_row.addWidget(self.detail_freeze_btn, 1)
        self.detail_uninstall_btn = QPushButton(" 卸载应用")
        self.detail_uninstall_btn.setObjectName("dangerButton")
        self.detail_uninstall_btn.setIcon(icons.get_icon("trash", "#FFFFFF", 15))
        self.detail_uninstall_btn.setIconSize(QSize(15, 15))
        self.detail_uninstall_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.detail_uninstall_btn.setEnabled(False)
        self.detail_uninstall_btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.detail_uninstall_btn.clicked.connect(self._on_detail_uninstall)
        buttons_row.addWidget(self.detail_uninstall_btn, 1)
        dw.addLayout(buttons_row)

        self.detail_stack.addWidget(detail_widget)
        self.detail_stack.setCurrentIndex(0)
        detail_layout.addWidget(self.detail_stack, 1)
        content.addWidget(detail_card)
        root.addLayout(content, 1)

        self._update_filter_counts()
        self._update_footer()
        self._update_filter_bar_mode()

    # ================================================================== 响应式布局
    def resizeEvent(self, event: Any) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._update_filter_bar_mode()

    def _update_filter_bar_mode(self) -> None:
        """窄窗口下将冻结/卸载所选按钮移到独立的第二行，保持文字完整可读。"""
        compact = self.width() < 1160
        if compact == self._compact_filter_bar:
            return
        self._compact_filter_bar = compact
        for btn in (self.list_freeze_btn, self.list_uninstall_btn):
            self.filter_bar.removeWidget(btn)
            self.action_bar.removeWidget(btn)
        if compact:
            self.filter_bar.setContentsMargins(20, 2, 20, 2)
            self.action_bar.setContentsMargins(20, 0, 20, 8)
            self.action_bar.addWidget(self.list_freeze_btn)
            self.action_bar.addWidget(self.list_uninstall_btn)
        else:
            self.filter_bar.setContentsMargins(20, 2, 20, 8)
            self.action_bar.setContentsMargins(0, 0, 0, 0)
            self.filter_bar.addWidget(self.list_freeze_btn)
            self.filter_bar.addWidget(self.list_uninstall_btn)

    # ================================================================== 状态输入
    @staticmethod
    def _short_root_name(command: str, limit: int = 20) -> str:
        """长自定义命令在界面文案中做中间省略，完整内容保留在提示中。"""
        if len(command) <= limit:
            return command
        head = max(4, (limit - 1) // 2)
        tail = max(3, limit - 1 - head)
        return f"{command[:head]}…{command[-tail:]}"

    def set_root_command(self, command: str) -> None:
        """更新标题、Root 命令按钮与空状态所用命令名称；空串表示尚未选择。"""
        self.root_command = (command or "").strip()
        if self.root_command:
            short = self._short_root_name(self.root_command)
            self.root_cmd_btn.setText(f" {short} Root  ·  修改")
            self.root_cmd_btn.setToolTip(
                f"当前 Root 提权命令：{self.root_command}\n点击可修改为 su、suu 或其他可用命令，保存后会重新扫描设备"
            )
            self.subtitle_label.setText(f"通过 {short} 获取 Root 权限 · 管理系统应用与用户应用")
        else:
            self.root_cmd_btn.setText(" 选择 Root 命令")
            self.root_cmd_btn.setToolTip("当前尚未选择 Root 提权命令\n点击选择 su、suu 或其他可用命令")
            self.subtitle_label.setText("选择 Root 提权命令 · 管理系统应用与用户应用")

    def set_device(self, device: DeviceInfo) -> None:
        self.device = device
        self.device_label.setText(f"{device.display_name}  ·  Android {device.android_version or '?'}")
        root_name = device.root_command or self.root_command or "Root"
        self.device_pill.setToolTip(f"序列号：{device.serial}\n{device.root_label} · {device.root_path or (root_name + ' 未找到')}")
        self.device_label.setMaximumWidth(230)
        self.device_label.setToolTip(f"序列号：{device.serial}\n{device.root_label} · {device.root_version or ''}")

    def set_scanning(self, scanning: bool, stage: str = "", first_time: bool = False) -> None:
        self.scanning = scanning
        self.busy_wrap.setVisible(scanning and not self.busy)
        if scanning:
            self.stage_text = stage or "正在扫描设备…"
            if first_time:
                self.foreground_card.set_loading(True, "正在获取前台应用…")
                self.count_label.setText("正在读取…")
                self.detail_state_badge.setText("读取中…")
                self.detail_state_badge.setStyleSheet(badge_style("neutral"))
                self.table_stack.setCurrentIndex(1)
                self.empty_state.set_text(
                    "正在读取应用列表…", f"正在通过 adb 与 {self._short_root_name(self.root_command) if self.root_command else 'Root 权限'} 读取设备上的应用"
                )
            self.status_if_needed()
        else:
            self.stage_text = ""
        self._update_action_buttons()
        self._update_footer()

    def set_stage(self, text: str) -> None:
        self.stage_text = text or ""
        if self.scanning:
            self._update_footer()

    def status_if_needed(self) -> None:
        self._update_footer()

    def set_scan_failed(self, error: str = "") -> None:
        """扫描失败后的界面收尾：空状态、前台卡片与按钮恢复可操作。"""
        self.scanning = False
        self.stage_text = ""
        self.busy_wrap.setVisible(False)
        if not self.all_apps:
            self.foreground_pkg = ""
            self.foreground = ForegroundInfo()
            self.foreground_card.set_loading(False)
            self.foreground_card.set_app(None, error="设备未连接或扫描失败，请检查后点击刷新")
            self.table_stack.setCurrentIndex(1)
            self.empty_state.set_text("扫描失败", "请检查手机连接、USB 调试授权与 Root 状态，或点击顶部按钮切换 Root 命令后重试")
        self._update_filter_counts()
        self._update_footer()
        self._update_action_buttons()

    def set_basic_apps(self, basic: list[AppInfo]) -> None:
        old = self.all_apps
        merged: dict[str, AppInfo] = {}
        for b in basic:
            prev = old.get(b.package)
            if prev is not None and prev.metadata_loaded:
                # 刷新时保留旧元数据避免闪烁，随后会被最新元数据覆盖
                prev.apk_path = b.apk_path or prev.apk_path
                prev.uid = b.uid if b.uid >= 0 else prev.uid
                prev.is_system = b.is_system
                if (not b.enabled) or b.enabled_setting in (2, 3, 4):
                    # 基础列表显式识别为禁用时立即同步；否则保留旧状态，等完整元数据校正
                    prev.enabled = b.enabled
                    prev.enabled_setting = b.enabled_setting
                merged[b.package] = prev
            else:
                merged[b.package] = b
        self.all_apps = merged
        self._rebuild()
        self._refresh_foreground_card()
        self._update_detail()

    def set_foreground(self, info: ForegroundInfo | None) -> None:
        self.foreground = info or ForegroundInfo()
        self.foreground_pkg = self.foreground.package
        self._refresh_foreground_card()
        self._update_detail()
        self._update_action_buttons()

    def set_metadata(self, raw_packages: list[dict[str, Any]]) -> None:
        merged: dict[str, AppInfo] = {}
        for raw in raw_packages:
            pkg = str(raw.get("package") or "")
            if not pkg:
                continue
            base = self.all_apps.get(pkg)
            try:
                app = AppInfo.from_metadata(raw, base)
            except Exception:
                continue
            merged[pkg] = app
        if merged:
            # 对元数据中缺失的包保留基础信息
            for pkg, app in self.all_apps.items():
                merged.setdefault(pkg, app)
            self.all_apps = merged
        self._rebuild()
        self._refresh_foreground_card()
        self._update_detail()
        self._update_action_buttons()

    def set_busy(self, busy: bool, text: str = "") -> None:
        self.busy = busy
        self.op_text = text if busy else ""
        self.busy_wrap.setVisible(self.scanning and not busy)
        self._update_action_buttons()
        self._update_footer()

    def remove_app(self, package: str) -> None:
        self.all_apps.pop(package, None)
        if self.selected_pkg == package:
            self.selected_pkg = ""
        if self.foreground_pkg == package:
            self.foreground = ForegroundInfo()
            self.foreground_pkg = ""
            self.foreground_card.set_loading(True, "正在刷新前台应用…")
        self._rebuild()
        self._update_detail()
        self._update_action_buttons()

    def set_frozen(self, package: str, frozen: bool) -> None:
        """后台冻结/解冻成功后同步本地应用状态，并刷新列表、前台卡片与详情。"""
        app = self.all_apps.get(package)
        if app is None:
            return
        app.enabled = not frozen
        # 与 pm disable-user --user 0 的真实结果保持一致：3 = disabled-user，解冻后恢复默认 0
        app.enabled_setting = 3 if frozen else 0
        self._rebuild()
        self._refresh_foreground_card()
        self._update_detail()
        self._update_action_buttons()

    # ================================================================== 内部刷新
    def _refresh_foreground_card(self) -> None:
        if self.scanning and not self.all_apps:
            return
        pkg = self.foreground_pkg
        if not pkg:
            if self.scanning:
                return
            self.foreground_card.set_app(None, error="未识别到前台应用，请解锁手机并保持目标应用在前台，然后点击刷新。")
            self._update_action_buttons()
            return
        app = self.all_apps.get(pkg)
        if app is not None:
            self.foreground_card.set_app(app, pkg)
            # 元数据未就绪或扫描/卸载期间禁止操作
            self.foreground_card.uninstall_btn.setEnabled(app.metadata_loaded and not self.scanning and not self.busy)
        else:
            self.foreground_card.set_app(None, foreground_pkg=pkg)
            self.foreground_card.uninstall_btn.setEnabled(False)
        self.foreground_card.refresh_btn.setEnabled(not self.scanning and not self.busy)
        self._update_action_buttons()

    def _update_filter_counts(self) -> None:
        apps = list(self.all_apps.values())
        n_all = len(apps)
        n_sys = sum(1 for a in apps if a.is_system)
        n_user = n_all - n_sys
        n_frozen = sum(1 for a in apps if a.is_frozen)
        if n_all:
            self.filter_buttons["all"].setText(f"全部 {n_all}")
            self.filter_buttons["user"].setText(f"用户应用 {n_user}")
            self.filter_buttons["system"].setText(f"系统应用 {n_sys}")
            self.filter_buttons["frozen"].setText(f"已冻结 {n_frozen}")
            self.count_label.setText(f"共 {n_all} 个")
        else:
            self.filter_buttons["all"].setText("全部")
            self.filter_buttons["user"].setText("用户应用")
            self.filter_buttons["system"].setText("系统应用")
            self.filter_buttons["frozen"].setText("已冻结")
            if self.scanning:
                self.count_label.setText("正在读取…")
            else:
                self.count_label.setText("暂无数据")

    def _rebuild(self) -> None:
        apps = list(self.all_apps.values())
        mode = self.sort_mode
        if mode == "package":
            apps.sort(key=lambda a: (a.package.lower(), a.display_name.casefold()))
        elif mode == "system":
            apps.sort(key=lambda a: (0 if a.is_system else 1, a.display_name.casefold(), a.package.lower()))
        elif mode == "user":
            apps.sort(key=lambda a: (0 if not a.is_system else 1, a.display_name.casefold(), a.package.lower()))
        else:
            apps.sort(key=lambda a: (a.display_name.casefold(), a.package.lower()))

        fmode = self.filter_mode
        if fmode == "system":
            apps = [a for a in apps if a.is_system]
        elif fmode == "user":
            apps = [a for a in apps if not a.is_system]
        elif fmode == "frozen":
            apps = [a for a in apps if a.is_frozen]
        q = self.search_text.strip().casefold()
        if q:
            apps = [a for a in apps if q in a.display_name.casefold() or q in a.package.casefold() or q in (a.version_name or "").casefold()]
        self.filtered = apps

        scroll_value = self.table.verticalScrollBar().value()
        self._rebuilding = True
        try:
            self.model.set_apps(apps)
            self.table.clearSelection()
            target_row = -1
            if self.selected_pkg:
                for idx, app in enumerate(apps):
                    if app.package == self.selected_pkg:
                        target_row = idx
                        break
            if target_row >= 0:
                self.table.selectRow(target_row)
            else:
                self.selected_pkg = ""
        finally:
            self._rebuilding = False
        if self.table_stack.currentIndex() == 0:
            self.table.verticalScrollBar().setValue(scroll_value)
        if apps:
            self.table_stack.setCurrentIndex(0)
        else:
            self.table_stack.setCurrentIndex(1)
            if self.all_apps:
                if fmode == "frozen" and not self.search_text.strip():
                    self.empty_state.set_text("当前没有已冻结的应用", "可在“全部”列表中选中应用，然后点击“冻结所选”")
                else:
                    self.empty_state.set_text("没有找到匹配的应用", "尝试更换筛选条件或搜索关键字")
            elif self.scanning:
                self.empty_state.set_text(
                    "正在读取应用列表…", f"正在通过 adb 与 {self._short_root_name(self.root_command) if self.root_command else 'Root 权限'} 读取设备上的应用"
                )
            else:
                self.empty_state.set_text("暂无应用数据", "请确认手机已连接并授权 USB 调试，然后点击右上角刷新")
        self._update_filter_counts()
        self._update_footer()
        self._update_action_buttons()

    def _update_footer(self) -> None:
        apps = list(self.all_apps.values())
        if self.scanning:
            text = self.stage_text or "正在读取设备信息…"
        elif self.busy:
            text = self.op_text or "正在执行操作…"
        elif self.selected_pkg and self.selected_pkg in self.all_apps:
            app = self.all_apps[self.selected_pkg]
            text = f"已选择：{app.display_name}  ·  {app.package}"
        elif apps:
            n_sys = sum(1 for a in apps if a.is_system)
            n_frozen = sum(1 for a in apps if a.is_frozen)
            text = f"共 {len(apps)} 个应用 · 系统应用 {n_sys} 个，用户应用 {len(apps) - n_sys} 个，已冻结 {n_frozen} 个"
        elif self.device.serial:
            text = "暂无应用数据，请点击刷新重试"
        else:
            text = "等待连接设备…"
        self.footer_hint.set_full_text(text)

    def _update_action_buttons(self) -> None:
        can = (not self.scanning) and (not self.busy)
        app = self.all_apps.get(self.selected_pkg) if self.selected_pkg else None
        ready = bool(app is not None and app.metadata_loaded and can)
        self.list_uninstall_btn.setEnabled(ready)
        self.detail_uninstall_btn.setEnabled(ready)
        self._style_freeze_button(self.list_freeze_btn, app, ready, "所选")
        self._style_freeze_button(self.detail_freeze_btn, app, ready, "应用")
        self.copy_pkg_btn.setEnabled(app is not None)
        self.refresh_btn.setEnabled(can)
        self.root_cmd_btn.setEnabled(can)
        self.foreground_card.refresh_btn.setEnabled(can)
        fg = self.foreground_card.app
        self.foreground_card.uninstall_btn.setEnabled(bool(fg is not None and fg.metadata_loaded and can))
        card = self.foreground_card
        card._apply_freeze_action(fg)
        if fg is None or not fg.metadata_loaded or not can or (not fg.is_frozen and fg.freeze_blocked):
            card.freeze_btn.setEnabled(False)

    @staticmethod
    def _style_freeze_button(btn: QPushButton, app: AppInfo | None, ready: bool, suffix: str) -> None:
        """根据选中应用的冻结/保护状态设置列表与详情中的冻结按钮。"""
        if app is None:
            btn.setText(f" 冻结{suffix}")
            btn.setIcon(icons.get_icon("lock", "#1D4ED8", 15))
            btn.setEnabled(False)
            btn.setToolTip("请先选择一个应用")
            return
        if app.is_frozen:
            btn.setText(f" 解冻{suffix}")
            btn.setIcon(icons.get_icon("unlock", "#1D4ED8", 15))
            btn.setEnabled(ready)
            btn.setToolTip("解冻后应用恢复正常可用，已保留的数据不会丢失")
            return
        btn.setText(f" 冻结{suffix}")
        btn.setIcon(icons.get_icon("lock", "#1D4ED8", 15))
        if not app.metadata_loaded:
            btn.setEnabled(False)
            btn.setToolTip("正在读取应用信息，请稍候")
        elif app.freeze_blocked:
            btn.setEnabled(False)
            btn.setToolTip("系统核心组件，禁止冻结以免设备无法正常使用")
        else:
            btn.setEnabled(ready)
            btn.setToolTip("冻结后应用会隐藏并停止运行，数据保留，可随时解冻")

    # ================================================================== 交互事件
    def _on_search_changed(self, text: str) -> None:
        self.search_text = text or ""
        self._rebuild()

    def _on_sort_changed(self, index: int) -> None:
        if 0 <= index < len(SORT_OPTIONS):
            self.sort_mode = SORT_OPTIONS[index][0]
            self._rebuild()

    def set_filter(self, mode: str) -> None:
        if mode not in ("all", "user", "system", "frozen"):
            return
        self.filter_mode = mode
        btn = self.filter_buttons.get(mode)
        if btn is not None and not btn.isChecked():
            btn.setChecked(True)
        self._rebuild()

    def _on_current_row_changed(self, current: Any, previous: Any) -> None:
        if self._rebuilding:
            return
        app = self.model.app_at(current.row()) if current.isValid() else None
        self.selected_pkg = app.package if app is not None else ""
        self._update_detail()
        self._update_footer()
        self._update_action_buttons()

    def _selected_app(self) -> AppInfo | None:
        return self.all_apps.get(self.selected_pkg) if self.selected_pkg else None

    def _on_list_uninstall(self) -> None:
        app = self._selected_app()
        if app is not None and app.metadata_loaded:
            self.uninstall_requested.emit(app, "list")

    def _on_detail_uninstall(self) -> None:
        app = self._selected_app()
        if app is not None and app.metadata_loaded:
            self.uninstall_requested.emit(app, "detail")

    def _on_list_freeze(self) -> None:
        app = self._selected_app()
        if app is not None and app.metadata_loaded:
            self.freeze_requested.emit(app, "list")

    def _on_detail_freeze(self) -> None:
        app = self._selected_app()
        if app is not None and app.metadata_loaded:
            self.freeze_requested.emit(app, "detail")

    def _on_copy_package(self) -> None:
        app = self._selected_app()
        if app is None:
            return
        from PySide6.QtWidgets import QApplication

        QApplication.clipboard().setText(app.package)
        self.notify.emit(f"已复制包名：{app.package}", "success")

    def _update_detail(self) -> None:
        app = self._selected_app()
        if app is None:
            self.detail_stack.setCurrentIndex(0)
            self.detail_state_badge.setText("未选择")
            self.detail_state_badge.setStyleSheet(badge_style("neutral"))
            self.detail_frozen_badge.setVisible(False)
            self._update_action_buttons()
            return
        self.detail_stack.setCurrentIndex(1)
        loaded = app.metadata_loaded
        if loaded:
            if app.is_frozen:
                self.detail_state_badge.setText("已冻结")
                self.detail_state_badge.setStyleSheet(badge_style("frozen"))
            else:
                self.detail_state_badge.setText("已选择")
                self.detail_state_badge.setStyleSheet(badge_style("primary"))
        else:
            self.detail_state_badge.setText("读取中…")
            self.detail_state_badge.setStyleSheet(badge_style("neutral"))
        self.detail_icon.setPixmap(get_app_pixmap(app, 62, 15, "#F3F5FC"))
        self.detail_name.setText(app.display_name)
        self.detail_pkg.setText(app.package)
        if loaded:
            kind = "system" if app.is_system else "user"
            self.detail_type_badge.setText(app.type_label)
            self.detail_type_badge.setStyleSheet(badge_style(kind))
        else:
            self.detail_type_badge.setText("读取中…")
            self.detail_type_badge.setStyleSheet(badge_style("neutral"))
        self.detail_fg_badge.setVisible(bool(self.foreground_pkg and app.package == self.foreground_pkg))
        self.detail_frozen_badge.setText("可随时解冻")
        self.detail_frozen_badge.setVisible(bool(loaded and app.is_frozen))
        values = self._info_values
        if not loaded:
            for key in ("version", "uid", "target_sdk", "install_time", "apk_size", "apk_path"):
                values[key].set_full_text("读取中…")
            values["uid"].set_full_text(str(app.uid) if app.uid >= 0 else "读取中…")
            values["apk_path"].set_full_text(app.apk_path or "读取中…")
        else:
            version = app.version_name or "—"
            if app.version_code:
                version = f"{version} ({app.version_code})"
            values["version"].set_full_text(version)
            values["uid"].set_full_text(str(app.uid) if app.uid >= 0 else "—")
            values["target_sdk"].set_full_text(f"API {app.target_sdk}" if app.target_sdk else "—")
            values["install_time"].set_full_text(app.install_time_label)
            values["apk_size"].set_full_text(app.apk_size_label)
            values["apk_path"].set_full_text(app.apk_path or "—")
            values["apk_size"].setToolTip(f"权限数量：{app.permission_count} 项")

        # 警告 / 卸载说明
        if not loaded:
            self._set_warning("info", "#F8FAFD", "#EDF0F6", "#42506A", "正在读取应用信息…", "名称、图标、版本与安装信息加载中，请稍候。")
        elif app.is_frozen:
            self._set_warning("lock", "#EFF6FF", "#BFDBFE", "#1D4ED8", "应用已冻结 · 数据保留", "已通过 pm disable-user 禁用当前用户(0)下的应用，桌面图标隐藏且不可启动。\n点击“解冻应用”可恢复使用；如需彻底移除仍可卸载。")
        elif app.is_system:
            critical = app.package in CRITICAL_PACKAGES
            title = "系统关键应用，请谨慎卸载" if critical else "系统应用 · 仅卸载当前用户(0)"
            if critical:
                detail = "该应用与系统核心功能相关，卸载可能导致设备异常。\n命令：pm uninstall --user 0 " + app.package
                self._set_warning("alert", "#FFF5F5", "#FADADD", "#B4232A", title, detail)
            else:
                detail = "不会删除系统分区中的原应用；恢复命令：\ncmd package install-existing --user 0 " + app.package
                self._set_warning("shield_alert", "#FFF8EC", "#F6E3C3", "#9A5B06", title, detail)
        else:
            self._set_warning("alert", "#FFF6F6", "#F9D9DC", "#B4232A", "卸载后将删除应用及本机数据", "执行命令：pm uninstall " + app.package + "\n如需再次使用，需要重新安装 APK。")

        # 右侧主按钮样式与文案
        if app.is_system:
            self.detail_uninstall_btn.setObjectName("dangerButtonSystem")
            self.detail_uninstall_btn.setText(" 卸载系统应用")
        else:
            self.detail_uninstall_btn.setObjectName("dangerButton")
            self.detail_uninstall_btn.setText(" 卸载应用")
        self.detail_uninstall_btn.style().unpolish(self.detail_uninstall_btn)
        self.detail_uninstall_btn.style().polish(self.detail_uninstall_btn)
        self._update_action_buttons()

    def _set_warning(self, icon_name: str, bg: str, border: str, title_color: str, title: str, detail: str) -> None:
        self.warning_frame.setStyleSheet(f"QFrame {{ background: {bg}; border: 1px solid {border}; border-radius: 11px; }} QLabel {{ border: none; background: transparent; }}")
        icon_color = title_color
        self.warning_icon.setPixmap(icons.get_pixmap(icon_name, icon_color, 17))
        self.warning_title.setText(title)
        self.warning_title.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {title_color}; border: none; background: transparent;")
        self.warning_detail.setText(detail)
        self.warning_detail.setStyleSheet("font-size: 11px; color: #5E6C84; border: none; background: transparent; line-height: 1.45;")
