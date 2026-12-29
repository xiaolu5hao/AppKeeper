"""顶部渐变“当前前台应用”卡片。"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from ..models import AppInfo
from . import icons
from .common import ElidedLabel, hero_app_pixmap, placeholder_pixmap


class ForegroundCard(QFrame):
    uninstall_requested = Signal(object, str)
    freeze_requested = Signal(object, str)
    refresh_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("ForegroundCard")
        self.setFixedHeight(154)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.app: AppInfo | None = None
        self.foreground_pkg: str = ""
        self._busy = False

        layout = QHBoxLayout(self)
        layout.setContentsMargins(26, 20, 24, 20)
        layout.setSpacing(18)

        self.icon_label = QLabel()
        self.icon_label.setFixedSize(68, 68)
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon_label.setStyleSheet("background: transparent;")
        layout.addWidget(self.icon_label, 0, Qt.AlignmentFlag.AlignVCenter)

        center = QVBoxLayout()
        center.setContentsMargins(0, 0, 0, 0)
        center.setSpacing(2)
        center.addStretch(1)
        self.eyebrow = QLabel("●  当前前台应用")
        self.eyebrow.setStyleSheet("color: rgba(255,255,255,0.86); font-size: 11px; font-weight: 700; background: transparent;")
        center.addWidget(self.eyebrow)

        self.name_label = ElidedLabel("正在获取前台应用…")
        self.name_label.setStyleSheet("color: #FFFFFF; font-size: 21px; font-weight: 700; background: transparent;")
        self.name_label.setFixedHeight(32)
        self.name_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        center.addWidget(self.name_label)

        self.meta_label = ElidedLabel("进入页面后会自动识别正在运行的应用")
        self.meta_label.setStyleSheet("color: rgba(255,255,255,0.80); font-size: 12px; background: transparent;")
        self.meta_label.setFixedHeight(20)
        self.meta_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        center.addWidget(self.meta_label)

        badge_row = QHBoxLayout()
        badge_row.setContentsMargins(0, 3, 0, 0)
        badge_row.setSpacing(8)
        self.type_badge = QLabel()
        self.type_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.type_badge.setFixedHeight(23)
        self.type_badge.setStyleSheet(
            "background: rgba(255,255,255,0.18); color: #FFFFFF; border-radius: 11px; padding: 0 10px; font-size: 11px; font-weight: 600;"
        )
        badge_row.addWidget(self.type_badge)
        self.extra_badge = QLabel()
        self.extra_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.extra_badge.setFixedHeight(23)
        self.extra_badge.setStyleSheet(
            "background: rgba(255,255,255,0.13); color: rgba(255,255,255,0.92); border-radius: 11px; padding: 0 10px; font-size: 11px; font-weight: 500;"
        )
        badge_row.addWidget(self.extra_badge)
        badge_row.addStretch(1)
        center.addLayout(badge_row)
        center.addStretch(1)
        layout.addLayout(center, 1)

        right = QHBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(10)
        self.refresh_btn = QPushButton()
        self.refresh_btn.setObjectName("heroRefresh")
        self.refresh_btn.setIcon(icons.get_icon("refresh", "#FFFFFF", 18))
        self.refresh_btn.setIconSize(QSize(18, 18))
        self.refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_btn.setToolTip("刷新当前前台应用")
        self.refresh_btn.setAccessibleName("刷新当前前台应用")
        self.refresh_btn.clicked.connect(self.refresh_requested.emit)
        right.addWidget(self.refresh_btn)

        self.freeze_btn = QPushButton(" 冻结应用")
        self.freeze_btn.setObjectName("heroFreeze")
        self.freeze_btn.setIcon(icons.get_icon("lock", "#FFFFFF", 16))
        self.freeze_btn.setIconSize(QSize(16, 16))
        self.freeze_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.freeze_btn.setFixedHeight(40)
        self.freeze_btn.setAccessibleName("冻结或解冻当前前台应用")
        self.freeze_btn.clicked.connect(self._on_freeze)
        right.addWidget(self.freeze_btn)

        self.uninstall_btn = QPushButton(" 卸载此应用")
        self.uninstall_btn.setObjectName("heroUninstall")
        self.uninstall_btn.setIcon(icons.get_icon("trash", "#D93E44", 17))
        self.uninstall_btn.setIconSize(QSize(17, 17))
        self.uninstall_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.uninstall_btn.setFixedHeight(40)
        self.uninstall_btn.setAccessibleName("卸载当前前台应用")
        self.uninstall_btn.clicked.connect(self._on_uninstall)
        right.addWidget(self.uninstall_btn)
        layout.addLayout(right)

        self.set_loading(True)

    # ------------------------------------------------------------------ 状态更新
    def _on_uninstall(self) -> None:
        if self.app is not None:
            self.uninstall_requested.emit(self.app, "foreground")

    def _on_freeze(self) -> None:
        if self.app is not None:
            self.freeze_requested.emit(self.app, "foreground")

    def _apply_freeze_action(self, app: AppInfo | None = None) -> None:
        target = app if app is not None else self.app
        if target is None:
            self.freeze_btn.setText(" 冻结应用")
            self.freeze_btn.setIcon(icons.get_icon("lock", "#FFFFFF", 16))
            self.freeze_btn.setEnabled(False)
            self.freeze_btn.setToolTip("未识别到可用应用")
            return
        frozen = target.is_frozen
        self.freeze_btn.setText(" 解冻应用" if frozen else " 冻结应用")
        self.freeze_btn.setIcon(icons.get_icon("unlock" if frozen else "lock", "#FFFFFF", 16))
        if not target.metadata_loaded:
            allowed = False
            tip = "正在读取应用信息，请稍候"
        elif frozen:
            allowed = True
            tip = "解冻后应用恢复正常可用，已保留的数据不会丢失"
        elif target.freeze_blocked:
            allowed = False
            tip = "系统核心组件，禁止冻结以免设备无法正常使用"
        else:
            allowed = True
            tip = "冻结后应用会在桌面隐藏并停止运行，数据保留，可随时解冻"
        self.freeze_btn.setEnabled(allowed and not self._busy)
        self.freeze_btn.setToolTip(tip)

    def _apply_badges(self, text: str = "", extra: str = "") -> None:
        self.type_badge.setVisible(bool(text))
        self.type_badge.setText(text)
        self.extra_badge.setVisible(bool(extra))
        self.extra_badge.setText(extra)

    def set_loading(self, loading: bool = True, text: str = "正在获取前台应用…") -> None:
        self.app = None
        self.foreground_pkg = ""
        self.icon_label.setPixmap(placeholder_pixmap("phone", 68, 18, "#FFFFFF", 40))
        self.name_label.set_full_text(text)
        self.meta_label.set_full_text("正在读取当前正在运行的应用，请稍候…")
        self._apply_badges()
        self._apply_freeze_action(None)
        self.uninstall_btn.setEnabled(False)
        self.refresh_btn.setEnabled(not loading and not self._busy)

    def set_app(self, app: AppInfo | None, foreground_pkg: str = "", error: str = "") -> None:
        self.foreground_pkg = foreground_pkg or ""
        self._busy = False
        self.refresh_btn.setEnabled(True)
        if error:
            self.app = None
            self.icon_label.setPixmap(placeholder_pixmap("alert", 68, 18, "#FFFFFF", 40))
            self.name_label.set_full_text("未获取到前台应用")
            self.meta_label.set_full_text(error)
            self._apply_badges()
            self._apply_freeze_action(None)
            self.uninstall_btn.setEnabled(False)
            return
        if app is None:
            if foreground_pkg:
                self.app = None
                self.icon_label.setPixmap(placeholder_pixmap("phone", 68, 18, "#FFFFFF", 40))
                self.name_label.set_full_text(foreground_pkg)
                self.meta_label.set_full_text("该前台应用不在当前用户的应用列表中（可能已被卸载或隐藏）")
                self._apply_badges("未知类型")
            else:
                self.icon_label.setPixmap(placeholder_pixmap("phone", 68, 18, "#FFFFFF", 40))
                self.name_label.set_full_text("未识别到前台应用")
                self.meta_label.set_full_text("请解锁手机并打开目标应用，然后点击右侧刷新按钮")
                self._apply_badges()
            self.uninstall_btn.setEnabled(False)
            self._apply_freeze_action(None)
            return
        self.app = app
        self.icon_label.setPixmap(hero_app_pixmap(app, 68, 18))
        self.name_label.set_full_text(app.display_name)
        version = f"  ·  v{app.version_name}" if app.version_name else ""
        if app.metadata_loaded:
            self.meta_label.set_full_text(f"{app.package}{version}")
            self._apply_badges(f"● {app.type_label}", "已冻结" if app.is_frozen else "正在前台运行")
        else:
            self.meta_label.set_full_text(f"{app.package}  ·  正在读取应用信息…")
            self._apply_badges("正在读取信息")
        self._apply_freeze_action(app)
        self.uninstall_btn.setEnabled(not self._busy and app.metadata_loaded)

    def set_busy(self, busy: bool) -> None:
        self._busy = busy
        # 刷新和卸载期间由主窗口统一控制，避免重复操作
        self.uninstall_btn.setEnabled((not busy) and self.app is not None and self.app.metadata_loaded)
        self._apply_freeze_action()
        self.refresh_btn.setEnabled(not busy)

    # ------------------------------------------------------------------ 绘制渐变背景
    def paintEvent(self, event: object) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect())
        path = QPainterPath()
        path.addRoundedRect(rect, 18, 18)
        p.setClipPath(path)
        grad = QLinearGradient(0, 0, rect.width(), rect.height())
        grad.setColorAt(0.0, QColor("#4569F5"))
        grad.setColorAt(0.52, QColor("#5B55F0"))
        grad.setColorAt(1.0, QColor("#8450F5"))
        p.fillRect(rect, grad)
        w, h = rect.width(), rect.height()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 15))
        p.drawEllipse(QPointF(w * 0.80, -40), 185, 185)
        p.setBrush(QColor(255, 255, 255, 11))
        p.drawEllipse(QPointF(w * 0.64, h + 60), 125, 125)
        p.setBrush(QColor(255, 255, 255, 8))
        p.drawEllipse(QPointF(w * 0.22, -75), 105, 105)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 26), 1.2))
        p.drawEllipse(QPointF(w * 0.90, h * 0.22), 108, 108)
        p.drawEllipse(QPointF(w * 0.58, h + 110), 96, 96)
        p.end()
