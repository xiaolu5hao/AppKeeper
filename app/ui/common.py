"""通用界面组件：图标缓存、徽标、空状态、Toast、自适应省略标签。"""
from __future__ import annotations

import time
from typing import Any

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from ..models import AppInfo
from . import icons

_AVATAR_GRADIENTS = [
    ("#6366F1", "#8B5CF6"),
    ("#0EA5E9", "#2563EB"),
    ("#10B981", "#0D9488"),
    ("#F59E0B", "#EA580C"),
    ("#EC4899", "#DB2777"),
    ("#14B8A6", "#0284C7"),
    ("#8B5CF6", "#D946EF"),
    ("#3B82F6", "#6366F1"),
]

_pixmap_cache: dict[Any, QPixmap] = {}


def _avatar_color(seed: str) -> tuple[str, str]:
    total = sum(ord(ch) for ch in seed) if seed else 0
    return _AVATAR_GRADIENTS[total % len(_AVATAR_GRADIENTS)]


def fallback_avatar(text: str, seed: str, size: int = 40, radius: float = 10) -> QPixmap:
    key = ("avatar", text, seed, size, radius)
    if key in _pixmap_cache:
        return _pixmap_cache[key]
    scale = 2
    px = size * scale
    pm = QPixmap(px, px)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    rect = QRectF(0, 0, px, px)
    c1, c2 = _avatar_color(seed or text)
    grad = QLinearGradient(0, 0, px, px)
    grad.setColorAt(0, QColor(c1))
    grad.setColorAt(1, QColor(c2))
    path = QPainterPath()
    path.addRoundedRect(rect, radius * scale, radius * scale)
    p.fillPath(path, QBrush(grad))
    letter = (text.strip()[:1] or "?").upper()
    font = QFont("Microsoft YaHei UI", int(size * 0.42), QFont.Weight.Bold)
    p.setFont(font)
    p.setPen(QColor("#FFFFFF"))
    p.drawText(rect, int(Qt.AlignmentFlag.AlignCenter), letter)
    p.end()
    pm.setDevicePixelRatio(scale)
    if len(_pixmap_cache) > 2500:
        _pixmap_cache.clear()
    _pixmap_cache[key] = pm
    return pm


def _draw_icon_in_canvas(source: QPixmap, size: int, radius: float, bg: str | QColor | None, inset: float = 0.0) -> QPixmap:
    scale = 2
    px = size * scale
    pm = QPixmap(px, px)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    outer = QRectF(0, 0, px, px)
    path = QPainterPath()
    path.addRoundedRect(outer, radius * scale, radius * scale)
    p.setClipPath(path)
    if bg is not None:
        p.fillRect(outer, QBrush(QColor(bg) if isinstance(bg, str) else bg))
    inner = inset * scale
    target = QRectF(inner, inner, px - 2 * inner, px - 2 * inner)
    # 保持宽高比，居中绘制
    sw, sh = source.width(), source.height()
    if sw > 0 and sh > 0:
        factor = min(target.width() / sw, target.height() / sh)
        dw, dh = sw * factor, sh * factor
        dx = target.x() + (target.width() - dw) / 2
        dy = target.y() + (target.height() - dh) / 2
        p.drawPixmap(QRectF(dx, dy, dw, dh), source, QRectF(0, 0, sw, sh))
    p.end()
    pm.setDevicePixelRatio(scale)
    return pm


def app_raw_pixmap(app: AppInfo) -> QPixmap | None:
    if not app.icon_png:
        return None
    key = ("raw", app.package, len(app.icon_png), app.version_code, app.label)
    cached = _pixmap_cache.get(key)
    if cached is not None and not cached.isNull():
        return cached
    pm = QPixmap()
    if not pm.loadFromData(app.icon_png):
        return None
    _pixmap_cache[key] = pm
    return pm


def get_app_pixmap(app: AppInfo, size: int = 40, radius: float = 10, bg: str | QColor | None = "#F2F4FB", inset: float = 0.0) -> QPixmap:
    key = ("app", app.package, len(app.icon_png or b""), app.version_code, app.display_name, size, radius, str(bg), inset)
    cached = _pixmap_cache.get(key)
    if cached is not None:
        return cached
    raw = app_raw_pixmap(app)
    if raw is not None:
        pm = _draw_icon_in_canvas(raw, size, radius, bg, inset)
    else:
        pm = fallback_avatar(app.display_name, app.package, int(size - inset * 2), max(1.0, radius - inset))
    if len(_pixmap_cache) > 2500:
        _pixmap_cache.clear()
    _pixmap_cache[key] = pm
    return pm


def make_letter_pixmap(text: str, seed: str, size: int = 40, radius: float = 10) -> QPixmap:
    return fallback_avatar(text, seed, size, radius)


def placeholder_pixmap(icon_name: str = "phone", size: int = 68, radius: float = 18, color: str = "#FFFFFF", alpha: int = 42) -> QPixmap:
    key = ("placeholder", icon_name, size, radius, color, alpha)
    if key in _pixmap_cache:
        return _pixmap_cache[key]
    scale = 2
    px = size * scale
    pm = QPixmap(px, px)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    c = QColor(color)
    c.setAlpha(alpha)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(c))
    p.drawRoundedRect(QRectF(0, 0, px, px), radius * scale, radius * scale)
    # 绘制居中的白色图标
    glyph = icons.get_pixmap(icon_name, color, int(size * 0.46))
    gw = glyph.width() / glyph.devicePixelRatio()
    gh = glyph.height() / glyph.devicePixelRatio()
    p.drawPixmap(QPointF((size - gw) / 2, (size - gh) / 2), glyph)
    p.end()
    pm.setDevicePixelRatio(scale)
    _pixmap_cache[key] = pm
    return pm


def hero_app_pixmap(app: AppInfo, size: int = 68, radius: float = 18) -> QPixmap:
    """前台卡片用：白色半透明圆角方块 + 应用图标。"""
    key = ("hero", app.package, len(app.icon_png or b""), app.version_code, app.display_name, size)
    cached = _pixmap_cache.get(key)
    if cached is not None:
        return cached
    scale = 2
    px = size * scale
    pm = QPixmap(px, px)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255, 242))
    p.drawRoundedRect(QRectF(0, 0, px, px), radius * scale, radius * scale)
    raw = app_raw_pixmap(app)
    inner = 11 * scale
    if raw is not None:
        target = QRectF(inner, inner, px - 2 * inner, px - 2 * inner)
        factor = min(target.width() / raw.width(), target.height() / raw.height())
        dw, dh = raw.width() * factor, raw.height() * factor
        p.drawPixmap(QRectF(target.x() + (target.width() - dw) / 2, target.y() + (target.height() - dh) / 2, dw, dh), raw, QRectF(0, 0, raw.width(), raw.height()))
    else:
        c1, c2 = _avatar_color(app.package)
        grad = QLinearGradient(inner, inner, px - inner, px - inner)
        grad.setColorAt(0, QColor(c1))
        grad.setColorAt(1, QColor(c2))
        path = QPainterPath()
        path.addRoundedRect(QRectF(inner, inner, px - 2 * inner, px - 2 * inner), 11 * scale, 11 * scale)
        p.fillPath(path, QBrush(grad))
        p.setPen(QColor("#FFFFFF"))
        p.setFont(QFont("Microsoft YaHei UI", int(size * 0.30), QFont.Weight.Bold))
        p.drawText(QRectF(0, 0, px, px), int(Qt.AlignmentFlag.AlignCenter), (app.display_name.strip()[:1] or "?").upper())
    p.end()
    pm.setDevicePixelRatio(scale)
    _pixmap_cache[key] = pm
    return pm


def badge_style(kind: str) -> str:
    palette = {
        "user": ("#EEF2FF", "#4338CA"),
        "system": ("#FFF4E6", "#B45309"),
        "success": ("#ECFDF3", "#15803D"),
        "danger": ("#FFF1F2", "#D93E44"),
        "warning": ("#FFF7E8", "#B45309"),
        "neutral": ("#F1F4F9", "#64748B"),
        "primary": ("#EEF2FF", "#4338CA"),
        "frozen": ("#E0F2FE", "#0369A1"),
    }
    bg, fg = palette.get(kind, palette["neutral"])
    return f"background: {bg}; color: {fg}; border-radius: 11px; padding: 3px 10px; font-size: 11px; font-weight: 700;"


def make_badge(text: str, kind: str = "neutral", parent: QWidget | None = None) -> QLabel:
    label = QLabel(text, parent)
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setStyleSheet(badge_style(kind))
    label.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    return label


class ElidedLabel(QLabel):
    """按可用宽度自动省略的 QLabel（保留完整文本到 tooltip）。"""

    def __init__(self, text: str = "", mode: Qt.TextElideMode = Qt.TextElideMode.ElideRight, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._full_text = ""
        self._mode = mode
        self.set_full_text(text)

    def set_full_text(self, text: str) -> None:
        self._full_text = text or ""
        self._apply()

    def full_text(self) -> str:
        return self._full_text

    def resizeEvent(self, event: Any) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._apply()

    def changeEvent(self, event: Any) -> None:  # noqa: N802
        super().changeEvent(event)
        if event.type().name == "FontChange":
            self._apply()

    def _apply(self) -> None:
        width = max(10, self.width())
        elided = self.fontMetrics().elidedText(self._full_text, self._mode, width)
        super().setText(elided)
        self.setToolTip(self._full_text if elided != self._full_text else "")


class EmptyState(QWidget):
    def __init__(self, icon_name: str = "box", title: str = "暂无内容", subtitle: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(8)
        layout.addStretch(1)
        badge = QLabel()
        badge.setFixedSize(58, 58)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setStyleSheet("background: #F2F4FB; border-radius: 29px;")
        badge.setPixmap(icons.get_pixmap(icon_name, "#A0AEC4", 26))
        layout.addWidget(badge, 0, Qt.AlignmentFlag.AlignHCenter)
        self.title_label = QLabel(title)
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title_label.setStyleSheet("font-size: 14px; font-weight: 600; color: #475569;")
        layout.addWidget(self.title_label)
        self.subtitle_label = QLabel(subtitle)
        self.subtitle_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.subtitle_label.setWordWrap(True)
        self.subtitle_label.setStyleSheet("font-size: 12px; color: #94A3B8; line-height: 1.5;")
        layout.addWidget(self.subtitle_label)
        layout.addStretch(1)

    def set_text(self, title: str, subtitle: str = "") -> None:
        self.title_label.setText(title)
        self.subtitle_label.setText(subtitle)


class Toast(QFrame):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("Toast")
        self.setStyleSheet("QFrame#Toast { background: #1F2937; border-radius: 12px; } QLabel { color: #FFFFFF; font-size: 13px; background: transparent; }")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 10, 20, 10)
        layout.setSpacing(8)
        self.icon_label = QLabel()
        self.icon_label.setFixedSize(18, 18)
        layout.addWidget(self.icon_label)
        self.text_label = QLabel("")
        layout.addWidget(self.text_label)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)
        self.hide()

    def show_message(self, text: str, kind: str = "success", duration_ms: int = 2400) -> None:
        icon_name = {"success": "check", "error": "alert", "info": "info", "warning": "alert"}.get(kind, "info")
        color = {"success": "#6EE7B7", "error": "#FCA5A5", "info": "#A5B4FC", "warning": "#FCD34D"}.get(kind, "#A5B4FC")
        self.icon_label.setPixmap(icons.get_pixmap(icon_name, color, 18))
        self.text_label.setText(text)
        self.adjustSize()
        self.reposition()
        self.raise_()
        self.show()
        self._timer.start(duration_ms)

    def reposition(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        x = max(16, (parent.width() - self.width()) // 2)
        y = max(16, parent.height() - self.height() - 32)
        self.move(x, y)
