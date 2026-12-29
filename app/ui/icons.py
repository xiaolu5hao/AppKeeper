"""内联 SVG 图标：无需外部图片资源，支持任意颜色与尺寸。"""
from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

_PATHS: dict[str, str] = {
    "apps": '<rect x="3" y="3" width="7.5" height="7.5" rx="2"/><rect x="13.5" y="3" width="7.5" height="7.5" rx="2"/><rect x="3" y="13.5" width="7.5" height="7.5" rx="2"/><rect x="13.5" y="13.5" width="7.5" height="7.5" rx="2"/>',
    "history": '<path d="M3.5 12a8.5 8.5 0 1 0 2.7-6.2"/><path d="M3.5 4.5v4.2h4.2"/><path d="M12 7.5v5l3.2 2"/>',
    "logs": '<path d="M14 3H6.5A2.5 2.5 0 0 0 4 5.5v13A2.5 2.5 0 0 0 6.5 21h11a2.5 2.5 0 0 0 2.5-2.5V9z"/><path d="M14 3v6h6"/><path d="M8 13h8M8 17h5.5"/>',
    "refresh": '<path d="M20 11.5A8 8 0 0 0 5.7 6.7L4 8.5"/><path d="M4 4v4.5h4.5"/><path d="M4 12.5a8 8 0 0 0 14.3 4.8L20 15.5"/><path d="M20 20v-4.5h-4.5"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M20.5 20.5l-4.4-4.4"/>',
    "trash": '<path d="M4 7h16"/><path d="M9.2 7V4.5h5.6V7"/><path d="M6.2 7l.9 12.2A1.8 1.8 0 0 0 8.9 21h6.2a1.8 1.8 0 0 0 1.8-1.8L17.8 7"/><path d="M10 11v5.5M14 11v5.5"/>',
    "shield": '<path d="M12 3l8 3v6c0 5-3.4 8.3-8 9.5C7.4 20.3 4 17 4 12V6l8-3z"/><path d="M8.8 12l2.2 2.2 4.3-4.5"/>',
    "shield_alert": '<path d="M12 3l8 3v6c0 5-3.4 8.3-8 9.5C7.4 20.3 4 17 4 12V6l8-3z"/><path d="M12 8v5"/><path d="M12 16.3h.01"/>',
    "copy": '<rect x="8.5" y="8.5" width="12" height="12" rx="2.2"/><path d="M15.5 8.5V6.2A2.2 2.2 0 0 0 13.3 4H6.2A2.2 2.2 0 0 0 4 6.2v7.1a2.2 2.2 0 0 0 2.2 2.2h2.3"/>',
    "download": '<path d="M12 3v12"/><path d="M7 10.2l5 5 5-5"/><path d="M4 19.5h16"/>',
    "phone": '<rect x="6.2" y="2.2" width="11.6" height="19.6" rx="3"/><path d="M10.3 18.3h3.4"/>',
    "check": '<path d="M4.5 12.5l5 5L19.5 7"/>',
    "alert": '<path d="M12 3.5L2.8 19.5h18.4L12 3.5z"/><path d="M12 9.5v4.8"/><path d="M12 17.2h.01"/>',
    "close": '<path d="M6 6l12 12M18 6L6 18"/>',
    "chevron_down": '<path d="M6 9l6 6 6-6"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v6"/><path d="M12 7.5h.01"/>',
    "box": '<path d="M3.5 7.5L12 3l8.5 4.5v9L12 21l-8.5-4.5v-9z"/><path d="M3.5 7.5L12 12l8.5-4.5"/><path d="M12 12v9"/>',
    "zap": '<path d="M13 2.5L4.5 13.5h6.2L10.8 21.5 19.5 10.5h-6.2L13 2.5z"/>',
    "lock": '<rect x="4.5" y="10.5" width="15" height="10.5" rx="2.5"/><path d="M8 10.5V7.5a4 4 0 0 1 8 0v3"/><path d="M12 15v2.2"/>',
    "unlock": '<rect x="4.5" y="10.5" width="15" height="10.5" rx="2.5"/><path d="M8 10.5V7.5a4 4 0 0 1 7.5-1.9"/><path d="M12 15v2.2"/>',
    "layers": '<path d="M12 3l9 4.7-9 4.7-9-4.7L12 3z"/><path d="M3 12l9 4.7 9-4.7"/><path d="M3 16.5l9 4.7 9-4.7"/>',
    "folder": '<path d="M3.5 6.5A2 2 0 0 1 5.5 4.5h4l2 2.4h7a2 2 0 0 1 2 2v8.6a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2v-11z"/>',
    "more": '<circle cx="5" cy="12" r="1.4"/><circle cx="12" cy="12" r="1.4"/><circle cx="19" cy="12" r="1.4"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5.3l3.4 2"/>',
    "spark": '<path d="M12 2.5l1.9 5.6 5.6 1.9-5.6 1.9L12 17.5l-1.9-5.6-5.6-1.9 5.6-1.9L12 2.5z"/><path d="M19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8L19 16z"/>',
}

_SVG_TEMPLATE = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24" '
    'fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round">{body}</svg>'
)

_LOGO_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" width="48" height="48">'
    '<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
    '<stop offset="0" stop-color="#4F7CFF"/><stop offset="0.55" stop-color="#5B5BF0"/><stop offset="1" stop-color="#8B4DF7"/>'
    '</linearGradient><linearGradient id="shine" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#FFFFFF" stop-opacity="0.28"/><stop offset="0.55" stop-color="#FFFFFF" stop-opacity="0"/>'
    '</linearGradient></defs>'
    '<rect x="1" y="1" width="46" height="46" rx="14" fill="url(#bg)"/>'
    '<rect x="1" y="1" width="46" height="46" rx="14" fill="url(#shine)"/>'
    '<path d="M24 10.5l10.5 4v8.2c0 6.6-4.4 10.8-10.5 12.3-6.1-1.5-10.5-5.7-10.5-12.3v-8.2l10.5-4z" fill="#FFFFFF" fill-opacity="0.12" stroke="#FFFFFF" stroke-width="2.6" stroke-linejoin="round"/>'
    '<path d="M18.8 24.2l3.6 3.6 6.8-7.2" fill="none" stroke="#FFFFFF" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"/>'
    '</svg>'
)


@lru_cache(maxsize=256)
def get_icon(name: str, color: str = "#64748B", size: int = 20, width: float = 1.9) -> QIcon:
    body = _PATHS.get(name, _PATHS["box"])
    svg = _SVG_TEMPLATE.format(color=color, body=body, width=width)
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    scale = 2
    pixmap = QPixmap(size * scale, size * scale)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter, QRectF(0, 0, size * scale, size * scale))
    painter.end()
    pixmap.setDevicePixelRatio(scale)
    return QIcon(pixmap)


@lru_cache(maxsize=32)
def get_pixmap(name: str, color: str = "#64748B", size: int = 20, width: float = 1.9) -> QPixmap:
    icon = get_icon(name, color, size, width)
    return icon.pixmap(size, size)


@lru_cache(maxsize=16)
def get_logo_pixmap(size: int = 44) -> QPixmap:
    renderer = QSvgRenderer(QByteArray(_LOGO_SVG.encode("utf-8")))
    scale = 2
    pixmap = QPixmap(size * scale, size * scale)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter, QRectF(0, 0, size * scale, size * scale))
    painter.end()
    pixmap.setDevicePixelRatio(scale)
    return pixmap


def get_logo_icon() -> QIcon:
    return QIcon(get_logo_pixmap(48))


def rounded_pixmap(pixmap: QPixmap, size: int, radius: float, bg: str | None = "#EEF1FB") -> QPixmap:
    """将图标缩放并裁切为圆角方形（2x 像素，适配高分屏）。"""
    from PySide6.QtGui import QBrush, QColor, QPainterPath

    scale = 2
    canvas = QPixmap(size * scale, size * scale)
    canvas.fill(Qt.GlobalColor.transparent)
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, size * scale, size * scale), radius * scale, radius * scale)
    painter.setClipPath(path)
    if bg:
        painter.fillRect(QRectF(0, 0, size * scale, size * scale), QBrush(QColor(bg)))
    scaled = pixmap.scaled(size * scale, size * scale, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
    x = (size * scale - scaled.width()) / 2
    y = (size * scale - scaled.height()) / 2
    painter.drawPixmap(int(x), int(y), scaled)
    painter.end()
    canvas.setDevicePixelRatio(scale)
    return canvas
