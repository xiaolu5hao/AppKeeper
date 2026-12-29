"""二次确认弹窗与通用消息弹窗（无边框圆角卡片）。"""
from __future__ import annotations

from PySide6.QtCore import QPoint, QSize, Qt
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLayout,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..models import CRITICAL_PACKAGES, FREEZE_PROTECTED_PACKAGES, AppInfo
from . import icons
from .common import ElidedLabel, badge_style, get_app_pixmap, make_badge


class _BaseDialog(QDialog):
    def __init__(self, parent: QWidget | None, width: int = 470) -> None:
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setModal(True)
        self._drag_offset: QPoint | None = None
        self._positioned = False
        self._card_width = width
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 18, 18, 18)
        outer.setSpacing(0)
        outer.setSizeConstraint(QLayout.SizeConstraint.SetFixedSize)
        self.card = QFrame()
        self.card.setObjectName("DialogCard")
        self.card.setStyleSheet("QFrame#DialogCard { background: #FFFFFF; border-radius: 18px; border: none; }")
        self.card.setFixedWidth(width)
        shadow = QGraphicsDropShadowEffect(self.card)
        shadow.setBlurRadius(42)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(15, 23, 42, 72))
        self.card.setGraphicsEffect(shadow)
        outer.addWidget(self.card)
        self.body = QVBoxLayout(self.card)
        self.body.setContentsMargins(26, 22, 26, 22)
        self.body.setSpacing(12)

    def showEvent(self, event: object) -> None:  # noqa: N802
        super().showEvent(event)
        if not self._positioned:
            self._positioned = True
            self.adjustSize()
            parent = self.parentWidget()
            if parent is not None:
                window = parent.window()
                geo = window.frameGeometry()
                self.move(geo.center().x() - self.width() // 2, geo.center().y() - self.height() // 2)

    # 允许拖动无边框弹窗（仅从空白处/标题区拖动）
    def mousePressEvent(self, event: object) -> None:  # noqa: N802
        if getattr(event, "button", lambda: None)() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: object) -> None:  # noqa: N802
        if self._drag_offset is not None and getattr(event, "buttons", lambda: None)() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: object) -> None:  # noqa: N802
        self._drag_offset = None
        super().mouseReleaseEvent(event)


class ConfirmUninstallDialog(_BaseDialog):
    """卸载前的二次确认弹窗：展示应用信息、类型、影响与将执行的 Root 命令。"""

    def __init__(self, app: AppInfo, parent: QWidget | None = None, source: str = "", root_command: str = "") -> None:
        super().__init__(parent, width=480)
        self.app = app
        self.setWindowTitle("确认卸载应用")
        self.setStyleSheet(self.styleSheet() + "QDialog { background: transparent; }")
        via_permission = f"{root_command} Root 权限" if root_command else "Root 权限"
        via_elevate = f"通过 {root_command} 提权" if root_command else "通过 Root 提权"

        # 标题区
        head = QHBoxLayout()
        head.setSpacing(12)
        icon_badge = QLabel()
        icon_badge.setFixedSize(44, 44)
        icon_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_badge.setPixmap(icons.get_pixmap("trash", "#E5484D", 22))
        icon_badge.setStyleSheet("background: #FFF1F2; border-radius: 13px; border: none;")
        head.addWidget(icon_badge, 0, Qt.AlignmentFlag.AlignTop)
        title_col = QVBoxLayout()
        title_col.setSpacing(3)
        title = QLabel("确认卸载应用？")
        title.setStyleSheet("font-size: 19px; font-weight: 700; color: #141C30; background: transparent;")
        subtitle = QLabel(f"请核对以下信息，确认后将通过 {via_permission}执行卸载")
        subtitle.setStyleSheet("font-size: 12px; color: #7C879D; background: transparent;")
        title_col.addWidget(title)
        title_col.addWidget(subtitle)
        head.addLayout(title_col, 1)
        self.body.addLayout(head)

        # 应用信息卡
        app_box = QFrame()
        app_box.setObjectName("DialogAppBox")
        app_box.setStyleSheet("QFrame#DialogAppBox { background: #F8FAFD; border: 1px solid #EDF0F6; border-radius: 13px; } QLabel { border: none; background: transparent; }")
        box = QHBoxLayout(app_box)
        box.setContentsMargins(14, 12, 14, 12)
        box.setSpacing(12)
        icon_label = QLabel()
        icon_label.setFixedSize(48, 48)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_label.setPixmap(get_app_pixmap(app, 48, 12, "#F3F5FC"))
        icon_label.setStyleSheet("background: transparent; border: none;")
        box.addWidget(icon_label, 0, Qt.AlignmentFlag.AlignVCenter)
        info_col = QVBoxLayout()
        info_col.setSpacing(2)
        name = ElidedLabel(app.display_name)
        name.setStyleSheet("font-size: 15px; font-weight: 700; color: #1B2438; background: transparent; border: none;")
        name.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        pkg = ElidedLabel(app.package)
        pkg.setStyleSheet("font-size: 11.5px; color: #7C879D; background: transparent; border: none;")
        pkg.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        info_col.addWidget(name)
        info_col.addWidget(pkg)
        row = QHBoxLayout()
        row.setSpacing(6)
        row.setContentsMargins(0, 3, 0, 0)
        type_badge = make_badge(app.type_label, "system" if app.is_system else "user")
        row.addWidget(type_badge)
        version_text = f"版本 {app.version_name}" if app.version_name else "版本未知"
        version_label = QLabel(version_text)
        version_label.setStyleSheet("font-size: 11px; color: #7C879D; background: transparent; border: none;")
        row.addWidget(version_label)
        if app.package in CRITICAL_PACKAGES:
            row.addWidget(make_badge("关键系统应用", "danger"))
        row.addStretch(1)
        info_col.addLayout(row)
        box.addLayout(info_col, 1)
        self.body.addWidget(app_box)

        # 影响说明
        self.impact_frame = QFrame()
        impact = QHBoxLayout(self.impact_frame)
        impact.setContentsMargins(12, 10, 12, 10)
        impact.setSpacing(9)
        self.impact_icon = QLabel()
        self.impact_icon.setFixedSize(18, 18)
        self.impact_icon.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.impact_icon.setStyleSheet("background: transparent; border: none;")
        impact.addWidget(self.impact_icon, 0, Qt.AlignmentFlag.AlignTop)
        impact_col = QVBoxLayout()
        impact_col.setSpacing(3)
        self.impact_title = QLabel("")
        self.impact_title.setWordWrap(True)
        self.impact_detail = QLabel("")
        self.impact_detail.setWordWrap(True)
        self.impact_detail.setStyleSheet("font-size: 11.5px; color: #5E6C84; background: transparent; border: none; line-height: 1.5;")
        impact_col.addWidget(self.impact_title)
        impact_col.addWidget(self.impact_detail)
        impact.addLayout(impact_col, 1)
        self.body.addWidget(self.impact_frame)

        # 将执行的命令
        cmd_box = QFrame()
        cmd_box.setObjectName("DialogCmdBox")
        cmd_box.setStyleSheet("QFrame#DialogCmdBox { background: #FFFFFF; border: 1px solid #E7EBF3; border-radius: 11px; } QLabel { border: none; background: transparent; }")
        cmd_layout = QVBoxLayout(cmd_box)
        cmd_layout.setContentsMargins(12, 9, 12, 10)
        cmd_layout.setSpacing(4)
        cmd_caption = QLabel(f"将要执行的 Root 命令 · {via_elevate}")
        cmd_caption.setStyleSheet("font-size: 11px; color: #8A95AA; background: transparent; border: none;")
        self.command_label = QLabel(app.command)
        self.command_label.setWordWrap(True)
        self.command_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.command_label.setStyleSheet("font-family: 'Cascadia Mono', 'Consolas', 'Microsoft YaHei UI', monospace; font-size: 12px; color: #334155; background: transparent; border: none;")
        cmd_layout.addWidget(cmd_caption)
        cmd_layout.addWidget(self.command_label)
        self.body.addWidget(cmd_box)

        # 操作按钮
        footer = QHBoxLayout()
        footer.setContentsMargins(0, 4, 0, 0)
        footer.setSpacing(8)
        hint = QLabel("卸载后无法在应用内撤销")
        hint.setStyleSheet("font-size: 11px; color: #9AA5B8; background: transparent;")
        footer.addWidget(hint)
        footer.addStretch(1)
        self.cancel_btn = QPushButton("取消")
        self.cancel_btn.setObjectName("secondaryButton")
        self.cancel_btn.setMinimumWidth(84)
        self.cancel_btn.setFixedHeight(40)
        self.cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_btn.setAutoDefault(False)
        self.cancel_btn.setDefault(False)
        self.cancel_btn.clicked.connect(self.reject)
        footer.addWidget(self.cancel_btn)
        self.confirm_btn = QPushButton(" 确认卸载" if not app.is_system else " 确认卸载系统应用")
        self.confirm_btn.setObjectName("dangerButtonSystem" if app.is_system else "dangerButton")
        self.confirm_btn.setIcon(icons.get_icon("trash", "#FFFFFF", 15))
        self.confirm_btn.setIconSize(QSize(15, 15))
        self.confirm_btn.setMinimumWidth(142 if app.is_system else 116)
        self.confirm_btn.setFixedHeight(40)
        self.confirm_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.confirm_btn.setAutoDefault(False)
        self.confirm_btn.setDefault(False)
        self.confirm_btn.clicked.connect(self.accept)
        footer.addWidget(self.confirm_btn)
        self.body.addLayout(footer)

        self._apply_impact()

    def _apply_impact(self) -> None:
        app = self.app
        if app.is_system:
            critical = app.package in CRITICAL_PACKAGES
            self.impact_frame.setStyleSheet(
                "QFrame { background: #FFF8EC; border: 1px solid #F6E3C3; border-radius: 11px; } QLabel { border: none; background: transparent; }"
            )
            self.impact_icon.setPixmap(icons.get_pixmap("shield_alert", "#B45309", 18))
            self.impact_title.setText("将从当前用户(0)卸载系统应用，不会删除系统分区中的原文件")
            self.impact_title.setStyleSheet("font-size: 12px; font-weight: 700; color: #9A5B06; background: transparent; border: none;")
            detail = "卸载后该应用仅从当前用户隐藏，原系统 APK 仍保留。恢复命令：cmd package install-existing --user 0 " + app.package
            if critical:
                detail = "⚠ 该应用属于系统关键应用，卸载可能导致设备功能异常或无法正常使用。\n" + detail
                self.impact_title.setText("⚠ 系统关键应用，卸载可能导致设备异常")
            self.impact_detail.setText(detail)
        else:
            self.impact_frame.setStyleSheet(
                "QFrame { background: #FFF6F6; border: 1px solid #F9D9DC; border-radius: 11px; } QLabel { border: none; background: transparent; }"
            )
            self.impact_icon.setPixmap(icons.get_pixmap("alert", "#D93E44", 18))
            self.impact_title.setText("将永久卸载该用户应用")
            self.impact_title.setStyleSheet("font-size: 12px; font-weight: 700; color: #B4232A; background: transparent; border: none;")
            self.impact_detail.setText("该应用及其本机数据会被删除。如需再次使用，必须重新安装 APK；卸载成功后，该应用会出现在“卸载记录”页面。")


class ConfirmFreezeDialog(_BaseDialog):
    """冻结/解冻前的二次确认弹窗：展示应用信息、影响与将执行的 Root 命令。"""

    def __init__(self, app: AppInfo, frozen: bool, parent: QWidget | None = None, source: str = "", root_command: str = "") -> None:
        super().__init__(parent, width=480)
        self.app = app
        self.frozen = frozen
        self.setWindowTitle("确认冻结应用" if frozen else "确认解冻应用")
        self.setStyleSheet(self.styleSheet() + "QDialog { background: transparent; }")
        action = "冻结" if frozen else "解冻"
        via_permission = f"{root_command} Root 权限" if root_command else "Root 权限"
        via_elevate = f"通过 {root_command} 提权" if root_command else "通过 Root 提权"

        # 标题区
        head = QHBoxLayout()
        head.setSpacing(12)
        icon_badge = QLabel()
        icon_badge.setFixedSize(44, 44)
        icon_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if frozen:
            icon_badge.setPixmap(icons.get_pixmap("lock", "#1D4ED8", 22))
            icon_badge.setStyleSheet("background: #EFF6FF; border-radius: 13px; border: none;")
        else:
            icon_badge.setPixmap(icons.get_pixmap("unlock", "#047857", 22))
            icon_badge.setStyleSheet("background: #ECFDF5; border-radius: 13px; border: none;")
        head.addWidget(icon_badge, 0, Qt.AlignmentFlag.AlignTop)
        title_col = QVBoxLayout()
        title_col.setSpacing(3)
        title = QLabel(f"确认{action}应用？")
        title.setStyleSheet("font-size: 19px; font-weight: 700; color: #141C30; background: transparent;")
        subtitle = QLabel(f"请核对以下信息，确认后将通过 {via_permission}执行{action}")
        subtitle.setStyleSheet("font-size: 12px; color: #7C879D; background: transparent;")
        title_col.addWidget(title)
        title_col.addWidget(subtitle)
        head.addLayout(title_col, 1)
        self.body.addLayout(head)

        # 应用信息卡
        app_box = QFrame()
        app_box.setObjectName("DialogFreezeAppBox")
        app_box.setStyleSheet("QFrame#DialogFreezeAppBox { background: #F8FAFD; border: 1px solid #EDF0F6; border-radius: 13px; } QLabel { border: none; background: transparent; }")
        box = QHBoxLayout(app_box)
        box.setContentsMargins(14, 12, 14, 12)
        box.setSpacing(12)
        icon_label = QLabel()
        icon_label.setFixedSize(48, 48)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_label.setPixmap(get_app_pixmap(app, 48, 12, "#F3F5FC"))
        icon_label.setStyleSheet("background: transparent; border: none;")
        box.addWidget(icon_label, 0, Qt.AlignmentFlag.AlignVCenter)
        info_col = QVBoxLayout()
        info_col.setSpacing(2)
        name = ElidedLabel(app.display_name)
        name.setStyleSheet("font-size: 15px; font-weight: 700; color: #1B2438; background: transparent; border: none;")
        name.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        pkg = ElidedLabel(app.package)
        pkg.setStyleSheet("font-size: 11.5px; color: #7C879D; background: transparent; border: none;")
        pkg.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        info_col.addWidget(name)
        info_col.addWidget(pkg)
        row = QHBoxLayout()
        row.setSpacing(6)
        row.setContentsMargins(0, 3, 0, 0)
        row.addWidget(make_badge(app.type_label, "system" if app.is_system else "user"))
        row.addWidget(make_badge("已冻结" if app.is_frozen else "正常运行", "frozen" if app.is_frozen else "neutral"))
        version_text = f"版本 {app.version_name}" if app.version_name else "版本未知"
        version_label = QLabel(version_text)
        version_label.setStyleSheet("font-size: 11px; color: #7C879D; background: transparent; border: none;")
        row.addWidget(version_label)
        row.addStretch(1)
        info_col.addLayout(row)
        box.addLayout(info_col, 1)
        self.body.addWidget(app_box)

        # 影响说明
        impact_frame = QFrame()
        impact = QHBoxLayout(impact_frame)
        impact.setContentsMargins(12, 10, 12, 10)
        impact.setSpacing(9)
        impact_icon = QLabel()
        impact_icon.setFixedSize(18, 18)
        impact_icon.setAlignment(Qt.AlignmentFlag.AlignTop)
        impact_icon.setStyleSheet("background: transparent; border: none;")
        impact.addWidget(impact_icon, 0, Qt.AlignmentFlag.AlignTop)
        impact_col = QVBoxLayout()
        impact_col.setSpacing(3)
        impact_title = QLabel("")
        impact_title.setWordWrap(True)
        impact_detail = QLabel("")
        impact_detail.setWordWrap(True)
        impact_detail.setStyleSheet("font-size: 11.5px; color: #5E6C84; background: transparent; border: none; line-height: 1.5;")
        impact_col.addWidget(impact_title)
        impact_col.addWidget(impact_detail)
        impact.addLayout(impact_col, 1)
        self.body.addWidget(impact_frame)

        blocked = frozen and app.package in FREEZE_PROTECTED_PACKAGES
        if blocked:
            impact_frame.setStyleSheet(
                "QFrame { background: #FFF6F6; border: 1px solid #F9D9DC; border-radius: 11px; } QLabel { border: none; background: transparent; }"
            )
            impact_icon.setPixmap(icons.get_pixmap("alert", "#D93E44", 18))
            impact_title.setText("系统核心组件，禁止冻结")
            impact_title.setStyleSheet("font-size: 12px; font-weight: 700; color: #B4232A; background: transparent; border: none;")
            impact_detail.setText("冻结该应用可能导致设备无法正常使用或无法操作，已禁止执行此操作。")
        elif frozen and app.package in {"com.google.android.gms", "com.google.android.gsf"}:
            impact_frame.setStyleSheet(
                "QFrame { background: #FFF8EC; border: 1px solid #F6E3C3; border-radius: 11px; } QLabel { border: none; background: transparent; }"
            )
            impact_icon.setPixmap(icons.get_pixmap("shield_alert", "#B45309", 18))
            impact_title.setText("关键系统服务，冻结可能影响依赖它的应用")
            impact_title.setStyleSheet("font-size: 12px; font-weight: 700; color: #9A5B06; background: transparent; border: none;")
            impact_detail.setText("Google 服务框架被冻结后，依赖 GMS 的应用可能出现闪退、无法登录或推送异常。\n冻结后应用会从桌面隐藏并停止运行，数据保留，可在“已冻结”筛选中随时解冻。")
        elif frozen:
            impact_frame.setStyleSheet(
                "QFrame { background: #EFF6FF; border: 1px solid #BFDBFE; border-radius: 11px; } QLabel { border: none; background: transparent; }"
            )
            impact_icon.setPixmap(icons.get_pixmap("lock", "#1D4ED8", 18))
            impact_title.setText("冻结后应用将隐藏并停止运行，数据保留")
            impact_title.setStyleSheet("font-size: 12px; font-weight: 700; color: #1D4ED8; background: transparent; border: none;")
            impact_detail.setText("通过 pm disable-user --user 0 禁用当前用户(0)下的应用：桌面图标隐藏、无法启动与后台运行，但应用数据不会删除。\n可随时在“已冻结”筛选中选中它并点击“解冻应用”恢复。")
        else:
            impact_frame.setStyleSheet(
                "QFrame { background: #ECFDF5; border: 1px solid #A7F3D0; border-radius: 11px; } QLabel { border: none; background: transparent; }"
            )
            impact_icon.setPixmap(icons.get_pixmap("unlock", "#047857", 18))
            impact_title.setText("解冻后应用将恢复可用，已保留的数据不会丢失")
            impact_title.setStyleSheet("font-size: 12px; font-weight: 700; color: #047857; background: transparent; border: none;")
            impact_detail.setText("通过 pm enable --user 0 重新启用当前用户(0)下的应用：桌面图标重新出现，可正常启动与后台运行。\n如不再需要，可在解冻后再卸载。")

        # 将执行的命令
        cmd_box = QFrame()
        cmd_box.setObjectName("DialogFreezeCmdBox")
        cmd_box.setStyleSheet("QFrame#DialogFreezeCmdBox { background: #FFFFFF; border: 1px solid #E7EBF3; border-radius: 11px; } QLabel { border: none; background: transparent; }")
        cmd_layout = QVBoxLayout(cmd_box)
        cmd_layout.setContentsMargins(12, 9, 12, 10)
        cmd_layout.setSpacing(4)
        cmd_caption = QLabel(f"将要执行的 Root 命令 · {via_elevate}")
        cmd_caption.setStyleSheet("font-size: 11px; color: #8A95AA; background: transparent; border: none;")
        self.command_label = QLabel(app.freeze_command(frozen))
        self.command_label.setWordWrap(True)
        self.command_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.command_label.setStyleSheet("font-family: 'Cascadia Mono', 'Consolas', 'Microsoft YaHei UI', monospace; font-size: 12px; color: #334155; background: transparent; border: none;")
        cmd_layout.addWidget(cmd_caption)
        cmd_layout.addWidget(self.command_label)
        self.body.addWidget(cmd_box)

        # 操作按钮
        footer = QHBoxLayout()
        footer.setContentsMargins(0, 4, 0, 0)
        footer.setSpacing(8)
        if frozen:
            hint_text = "冻结不会删除应用数据，可随时解冻" if not blocked else "受保护的系统组件不可冻结"
        else:
            hint_text = "解冻不会删除应用数据"
        hint = QLabel(hint_text)
        hint.setStyleSheet("font-size: 11px; color: #9AA5B8; background: transparent;")
        footer.addWidget(hint)
        footer.addStretch(1)
        self.cancel_btn = QPushButton("取消")
        self.cancel_btn.setObjectName("secondaryButton")
        self.cancel_btn.setMinimumWidth(84)
        self.cancel_btn.setFixedHeight(40)
        self.cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_btn.setAutoDefault(False)
        self.cancel_btn.setDefault(False)
        self.cancel_btn.clicked.connect(self.reject)
        footer.addWidget(self.cancel_btn)
        self.confirm_btn = QPushButton(" 确认解冻" if not frozen else " 确认冻结")
        self.confirm_btn.setObjectName("unfreezeConfirmButton" if not frozen else "freezeConfirmButton")
        self.confirm_btn.setIcon(icons.get_icon("unlock" if not frozen else "lock", "#FFFFFF", 15))
        self.confirm_btn.setIconSize(QSize(15, 15))
        self.confirm_btn.setMinimumWidth(120)
        self.confirm_btn.setFixedHeight(40)
        self.confirm_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.confirm_btn.setAutoDefault(False)
        self.confirm_btn.setDefault(False)
        self.confirm_btn.setEnabled(not blocked)
        self.confirm_btn.clicked.connect(self.accept)
        footer.addWidget(self.confirm_btn)
        self.body.addLayout(footer)


class MessageDialog(_BaseDialog):
    """信息 / 错误 / 确认提示。"""

    def __init__(
        self,
        title: str,
        message: str,
        kind: str = "info",
        parent: QWidget | None = None,
        ok_text: str = "知道了",
        cancel_text: str | None = None,
    ) -> None:
        super().__init__(parent, width=420)
        self.setWindowTitle(title)
        self._message = message
        colors = {
            "info": ("info", "#EEF2FF", "#4338CA"),
            "success": ("check", "#ECFDF3", "#15803D"),
            "warning": ("alert", "#FFF7E8", "#B45309"),
            "error": ("alert", "#FFF1F2", "#D93E44"),
        }
        icon_name, bg, fg = colors.get(kind, colors["info"])
        head = QHBoxLayout()
        head.setSpacing(12)
        icon_badge = QLabel()
        icon_badge.setFixedSize(42, 42)
        icon_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_badge.setPixmap(icons.get_pixmap(icon_name, fg, 21))
        icon_badge.setStyleSheet(f"background: {bg}; border-radius: 12px; border: none;")
        head.addWidget(icon_badge, 0, Qt.AlignmentFlag.AlignTop)
        title_label = QLabel(title)
        title_label.setWordWrap(True)
        title_label.setStyleSheet("font-size: 17px; font-weight: 700; color: #141C30; background: transparent;")
        head.addWidget(title_label, 1)
        self.body.addLayout(head)
        msg = QLabel(message)
        msg.setWordWrap(True)
        msg.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        msg.setStyleSheet("font-size: 12.5px; color: #55627A; background: transparent; line-height: 1.55;")
        self.body.addWidget(msg)
        footer = QHBoxLayout()
        footer.setContentsMargins(0, 4, 0, 0)
        footer.addStretch(1)
        if cancel_text is not None:
            cancel = QPushButton(cancel_text)
            cancel.setObjectName("secondaryButton")
            cancel.setMinimumWidth(84)
            cancel.setFixedHeight(38)
            cancel.setCursor(Qt.CursorShape.PointingHandCursor)
            cancel.clicked.connect(self.reject)
            footer.addWidget(cancel)
        ok = QPushButton(ok_text)
        ok.setObjectName("primaryButton" if kind not in ("error", "warning") else "dangerButton")
        ok.setMinimumWidth(96)
        ok.setFixedHeight(38)
        ok.setCursor(Qt.CursorShape.PointingHandCursor)
        ok.clicked.connect(self.accept)
        footer.addWidget(ok)
        self.body.addLayout(footer)
