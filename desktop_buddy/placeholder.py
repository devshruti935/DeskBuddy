"""Paint baked animation frames for an original, honey-colored rabbit."""

from math import sin, tau

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap

from .behaviors import CELL, Behavior, Clip


OUTLINE = "#503630"
HONEY = "#ffcb63"
GOLD = "#e9953e"
CREAM = "#fff3cc"
BLUSH = "#eea16e"
TEAL = "#369c97"


def ellipse(painter, x, y, width, height, color, line=None):
    painter.setPen(QPen(QColor(line), 1.8) if line else Qt.PenStyle.NoPen)
    painter.setBrush(QColor(color))
    painter.drawEllipse(QRectF(x, y, width, height))


def paint_ear(painter, x, y, angle, tall):
    painter.save()
    painter.translate(x, y)
    painter.rotate(angle)
    ellipse(painter, -8, -tall + 4, 16, tall, HONEY, OUTLINE)
    ellipse(painter, -4.3, -tall + 10, 8.6, tall - 15, "#f1a58a")
    painter.restore()


def paint_frame(behavior: Behavior, index: int, clip: Clip) -> QPixmap:
    frame = QPixmap(CELL * 2, CELL * 2)
    frame.fill(Qt.GlobalColor.transparent)
    painter = QPainter(frame)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(2, 2)

    progress = index / (clip.frames if clip.loop else clip.frames - 1)
    wave = sin(tau * progress)
    stride = 0
    lift = 0
    lean = 0
    scale_y = 1 + wave * 0.025
    head_shift = 0
    if behavior in (Behavior.WALK, Behavior.RUN):
        running = behavior is Behavior.RUN
        stride = wave * (14 if running else 8)
        lift = abs(wave) * (5 if running else 2.5)
        lean = 14 if running else 6
        scale_y = 1 + abs(wave) * 0.02
    elif behavior is Behavior.JUMP:
        airborne = sin(tau * progress / 2)
        stride = airborne * 8
        lift = airborne * 4
        lean = 15 * sin(tau * progress)
        scale_y = 1 + airborne * 0.12 - 0.17 * max(0, (progress - 0.80) / 0.20)
    elif behavior is Behavior.LOOK:
        head_shift = sin(tau * progress / 2) * 4
        lean = -wave * 7

    painter.translate(0, -lift)
    tail = QPainterPath(QPointF(55, 113))
    tail.cubicTo(42, 117, 23, 110, 23, 99 + wave * 4)
    tail.cubicTo(23, 90 + wave * 4, 34, 89 + wave * 4, 37, 95 + wave * 4)
    tail.cubicTo(41, 104, 28, 107, 26, 99 + wave * 4)
    for color, width in ((OUTLINE, 11), (GOLD, 8)):
        painter.setPen(QPen(QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(tail)

    ellipse(painter, 79 - stride, 119 - max(0, stride * 0.32), 25, 13, GOLD, OUTLINE)
    painter.save()
    painter.translate(75, 123)
    painter.scale(1, scale_y)
    painter.translate(-75, -123)
    ellipse(painter, 48, 86, 56, 40, HONEY, OUTLINE)
    ellipse(painter, 72, 99, 26, 25, CREAM)
    ellipse(painter, 52 + stride, 120 - max(0, -stride * 0.32), 27, 13, HONEY, OUTLINE)
    ellipse(painter, 92 - stride * 0.25, 99 + wave, 17, 10, GOLD, OUTLINE)

    # Scarf knot and short pennant follow the same gait as the ears.
    pennant = QPainterPath(QPointF(60, 91))
    pennant.quadTo(49, 95 + wave * 3, 39, 92 - wave * 4)
    pennant.lineTo(44, 103 - wave * 4)
    pennant.quadTo(55, 109, 64, 98)
    pennant.closeSubpath()
    painter.setPen(QPen(QColor(OUTLINE), 1.8))
    painter.setBrush(QColor(TEAL))
    painter.drawPath(pennant)
    ellipse(painter, 53, 84, 53, 17, TEAL, OUTLINE)
    ellipse(painter, 61, 92, 15, 13, "#70c8b9", OUTLINE)

    painter.translate(head_shift, 0)
    paint_ear(painter, 73, 57, -39 - lean + wave * 6, 35)
    paint_ear(painter, 91, 55, 14 - lean + wave * 8, 39)
    gradient = QLinearGradient(70, 49, 91, 95)
    gradient.setColorAt(0, "#ffe28a")
    gradient.setColorAt(1, HONEY)
    painter.setPen(QPen(QColor(OUTLINE), 1.9))
    painter.setBrush(gradient)
    painter.drawEllipse(QRectF(49, 50, 67, 45))
    ellipse(painter, 78, 77, 35, 15, CREAM)
    ellipse(painter, 65, 76, 11, 6, BLUSH)
    ellipse(painter, 106, 75, 7, 5, BLUSH)
    blinking = behavior in (Behavior.IDLE, Behavior.LOOK) and 0.72 < progress < 0.81
    for x, y, width in ((74, 64, 7), (100, 63, 6)):
        if blinking:
            ellipse(painter, x, y + 5, width, 2, OUTLINE)
        else:
            ellipse(painter, x, y, width, 11, OUTLINE)
            ellipse(painter, x + 1.4, y + 1.1, 2.5, 3, "#fff9ed")
    ellipse(painter, 93, 77, 5, 3.3, OUTLINE)
    smile = QPainterPath(QPointF(89, 83))
    smile.quadTo(93, 89, 101, 82)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor(OUTLINE), 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawPath(smile)
    painter.restore()
    painter.end()
    return frame
