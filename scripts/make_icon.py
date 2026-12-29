"""生成应用图标（assets/AppKeeper.png 与多尺寸 AppKeeper.ico）。

仅用于维护/重新生成图标，运行应用本身不需要本脚本。
依赖：PySide6（已在 requirements.txt）、Pillow（仅重建图标时安装）。
用法：python scripts/make_icon.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / "assets"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import (  # noqa: E402
    QColor,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)

from PIL import Image  # noqa: E402


def render(size: int = 512) -> QImage:
    image = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    p = QPainter(image)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    s = size / 256.0

    # 渐变圆角方形底
    bg = QLinearGradient(QPointF(20 * s, 15 * s), QPointF(236 * s, 245 * s))
    bg.setColorAt(0.0, QColor("#4F7BFF"))
    bg.setColorAt(0.55, QColor("#5B5CF6"))
    bg.setColorAt(1.0, QColor("#8B5CF6"))
    p.setPen(Qt.NoPen)
    p.setBrush(bg)
    p.drawRoundedRect(QRectF(8 * s, 8 * s, 240 * s, 240 * s), 58 * s, 58 * s)

    # 柔和的高光
    gloss = QLinearGradient(QPointF(0, 8 * s), QPointF(0, 120 * s))
    gloss.setColorAt(0.0, QColor(255, 255, 255, 46))
    gloss.setColorAt(1.0, QColor(255, 255, 255, 0))
    p.setBrush(gloss)
    p.drawRoundedRect(QRectF(8 * s, 8 * s, 240 * s, 240 * s), 58 * s, 58 * s)

    # 盾牌
    shield = QPainterPath()
    shield.moveTo(128 * s, 38 * s)
    shield.cubicTo(150 * s, 54 * s, 176 * s, 61 * s, 199 * s, 63 * s)
    shield.lineTo(199 * s, 122 * s)
    shield.cubicTo(199 * s, 169 * s, 171 * s, 202 * s, 128 * s, 221 * s)
    shield.cubicTo(85 * s, 202 * s, 57 * s, 169 * s, 57 * s, 122 * s)
    shield.lineTo(57 * s, 63 * s)
    shield.cubicTo(80 * s, 61 * s, 106 * s, 54 * s, 128 * s, 38 * s)
    shield.closeSubpath()
    p.setBrush(QColor(255, 255, 255, 247))
    p.drawPath(shield)

    # 盾牌内的对勾
    check = QPainterPath()
    check.moveTo(91 * s, 128 * s)
    check.lineTo(117 * s, 153 * s)
    check.lineTo(166 * s, 101 * s)
    pen = QPen(QColor("#4F52E8"), 20 * s, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawPath(check)
    p.end()
    return image


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    big = render(512)
    png = OUT / "AppKeeper.png"
    if not big.save(str(png), "PNG"):
        print("无法写入 PNG", file=sys.stderr)
        return 1
    with Image.open(png) as img:
        img = img.convert("RGBA")
        ico = OUT / "AppKeeper.ico"
        img.save(ico, format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("已生成:", png, ico)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
