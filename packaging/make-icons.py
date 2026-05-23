#!/usr/bin/env python3
"""Render the Find Your Stuff icon at the freedesktop sizes.

Reproducible: no binary art committed by hand — run this to (re)generate
branding/icons/icon-<size>.png. A folder (your stuff) under a magnifying
glass (finding it), on the family's teal.

    python3 packaging/make-icons.py
"""

from __future__ import annotations

import math
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QGuiApplication,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)

SIZES = (16, 22, 32, 48, 64, 128, 256, 512)
OUT_DIR = Path(__file__).resolve().parent.parent / "branding" / "icons"


def _draw(p: QPainter, s: float) -> None:
    p.setRenderHint(QPainter.Antialiasing, True)

    # Background: rounded square, teal gradient.
    grad = QLinearGradient(0, 0, 0, s)
    grad.setColorAt(0.0, QColor("#3aafa9"))
    grad.setColorAt(1.0, QColor("#2b6777"))
    bg = QPainterPath()
    bg.addRoundedRect(QRectF(0, 0, s, s), 0.18 * s, 0.18 * s)
    p.fillPath(bg, QBrush(grad))

    # Folder: a tab plus a body, in cream.
    fw, fh = 0.58 * s, 0.40 * s
    fx, fy = (s - fw) / 2, 0.30 * s
    folder = QPainterPath()
    folder.addRoundedRect(QRectF(fx, fy - 0.06 * s, 0.24 * s, 0.12 * s), 0.03 * s, 0.03 * s)
    folder.addRoundedRect(QRectF(fx, fy, fw, fh), 0.05 * s, 0.05 * s)
    p.fillPath(folder, QColor("#fdfdf7"))

    # Magnifying glass: coral ring + handle, bottom-right, over the folder.
    cx, cy, rad = 0.64 * s, 0.60 * s, 0.135 * s
    pen = QPen(QColor("#f2a154"))
    pen.setWidthF(0.06 * s)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawEllipse(QPointF(cx, cy), rad, rad)
    off = rad / math.sqrt(2)
    p.drawLine(
        QPointF(cx + off, cy + off),
        QPointF(cx + off + 0.12 * s, cy + off + 0.12 * s),
    )


def main() -> int:
    QGuiApplication([])  # QPainter on QImage needs a (headless) app instance
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for size in SIZES:
        img = QImage(size, size, QImage.Format_ARGB32)
        img.fill(Qt.transparent)
        painter = QPainter(img)
        _draw(painter, float(size))
        painter.end()
        dest = OUT_DIR / f"icon-{size}.png"
        img.save(str(dest), "PNG")
        print(f"wrote {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
