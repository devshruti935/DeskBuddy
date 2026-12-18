"""Paint fallback animation frames for the cat."""

from math import pi, sin, tau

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


def paint_ear(painter, x, y, angle):
    painter.save()
    painter.translate(x, y)
    painter.rotate(angle)
    ear = QPainterPath(QPointF(-9, 4))
    ear.quadTo(-10, -6, -5, -14)
    ear.quadTo(0, -14, 9, 3)
    ear.closeSubpath()
    painter.setPen(QPen(QColor(OUTLINE), 1.8))
    painter.setBrush(QColor(HONEY))
    painter.drawPath(ear)
    inner = QPainterPath(QPointF(-5, 1))
    inner.quadTo(-5, -5, -3, -9)
    inner.quadTo(0, -7, 4, 1)
    inner.closeSubpath()
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#f1a58a"))
    painter.drawPath(inner)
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
    elif behavior in (Behavior.HAPPY, Behavior.CELEBRATE, Behavior.SURPRISED):
        celebrating = behavior is Behavior.CELEBRATE
        bounce = abs(sin((1.5 if celebrating else 0.5) * tau * progress))
        if celebrating:
            bounce *= sin(pi * progress) ** 0.35
        lift = bounce * (17 if celebrating else 11)
        scale_y = 1 + bounce * 0.05
        lean = 12 * wave
        stride = wave * (9 if celebrating else 3)

    if behavior is Behavior.CELEBRATE:
        for index, (x, y, color) in enumerate(((37, 40, TEAL), (116, 30, GOLD), (120, 65, BLUSH), (27, 72, GOLD))):
            radius = abs(sin(tau * progress + index * 0.8)) * sin(pi * progress) * 9
            sparkle = QPainterPath(QPointF(x, y - radius))
            for dx, dy in ((0.28, -0.28), (1, 0), (0.28, 0.28), (0, 1),
                           (-0.28, 0.28), (-1, 0), (-0.28, -0.28)):
                sparkle.lineTo(x + dx * radius, y + dy * radius)
            sparkle.closeSubpath()
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(color))
            painter.drawPath(sparkle)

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

    paint_ear(painter, 64, 58, -21 - lean + wave * 3)
    paint_ear(painter, 98, 56, 18 - lean + wave * 4)
    gradient = QLinearGradient(70, 49, 91, 95)
    gradient.setColorAt(0, "#ffe28a")
    gradient.setColorAt(1, HONEY)
    painter.setPen(QPen(QColor(OUTLINE), 1.9))
    painter.setBrush(gradient)
    painter.drawEllipse(QRectF(49, 50, 67, 45))
    ellipse(painter, 78, 77, 35, 15, CREAM)
    ellipse(painter, 65, 76, 11, 6, BLUSH)
    ellipse(painter, 106, 75, 7, 5, BLUSH)
    blinking = behavior is Behavior.IDLE and 0.72 < progress < 0.81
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
    if behavior is Behavior.SURPRISED:
        ellipse(painter, 92, 83, 7, 4 + 4 * sin(pi * progress), OUTLINE)
    elif behavior in (Behavior.HAPPY, Behavior.CELEBRATE) and 0.12 < progress < 0.88:
        ellipse(painter, 87, 82, 13, 8, OUTLINE)
        ellipse(painter, 91, 86, 6, 3, BLUSH)
    else:
        painter.drawPath(smile)
    painter.restore()
    painter.end()
    return frame
