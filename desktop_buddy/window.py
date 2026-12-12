"""Transparent companion window and sprite / bubble painting."""

from math import sin, tau

from PySide6.QtCore import QEasingCurve, QElapsedTimer, QPoint, Property, QPropertyAnimation, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from .behaviors import BUBBLE_SPACE, PET_SIZE, WINDOW_HEIGHT, WINDOW_WIDTH, Behavior
from .sprites import Sprites


class PetWindow(QWidget):
    interaction_started = Signal()
    dragged = Signal(QPoint)
    drag_finished = Signal()
    clicked = Signal()

    def __init__(self, sprites: Sprites):
        flags = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
                 | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus)
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("Desktop Buddy")
        self.setFixedSize(WINDOW_WIDTH, WINDOW_HEIGHT)
        self.sprites = sprites
        self.behavior = Behavior.IDLE
        self.facing = 1
        self._press_at = None
        self._press_position = QPoint()
        self._dragging = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.frame_clock = QElapsedTimer()
        self.frame_clock.start()
        self.message = ""
        self._bubble_progress = 0.0
        self.bubble = QPropertyAnimation(self, b"bubbleProgress", self)
        self.bubble.setStartValue(0.0)
        self.bubble.setEndValue(1.0)
        self.bubble.setDuration(2900)
        self.bubble.finished.connect(self.clear_bubble)
        self.menu = QMenu(self)
        self.menu.addAction("Exit Desktop Buddy", QApplication.instance().quit)

    def set_behavior(self, behavior: Behavior):
        self.behavior = behavior
        self.frame_clock.restart()
        self.update()

    def say(self, message: str):
        self.bubble.stop()
        self.message = message
        self.bubble.start()

    def clear_bubble(self):
        self.bubble.stop()
        self.message = ""
        self.update()

    @Property(float)
    def bubbleProgress(self):
        return self._bubble_progress

    @bubbleProgress.setter
    def bubbleProgress(self, progress):
        self._bubble_progress = progress
        self.update()

    def contextMenuEvent(self, event):
        self.menu.popup(event.globalPos())

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return super().mousePressEvent(event)
        self._press_at = event.globalPosition().toPoint()
        self._press_position = self.pos()
        self._dragging = False
        self.interaction_started.emit()
        event.accept()

    def mouseMoveEvent(self, event):
        if self._press_at is None:
            return super().mouseMoveEvent(event)
        self._update_drag(event.globalPosition().toPoint())
        event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or self._press_at is None:
            return super().mouseReleaseEvent(event)
        self._update_drag(event.globalPosition().toPoint())
        self._press_at = None
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        if self._dragging:
            self.drag_finished.emit()
        else:
            self.clicked.emit()
        event.accept()

    def _update_drag(self, global_position: QPoint):
        delta = global_position - self._press_at
        if not self._dragging and delta.manhattanLength() < QApplication.startDragDistance():
            return
        self._dragging = True
        self.setCursor(Qt.CursorShape.ClosedHandCursor)
        self.dragged.emit(self._press_position + delta)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
        )
        frame = self.sprites.frame(self.behavior, self.frame_clock.elapsed())
        painter.save()
        if self.facing < 0:
            painter.translate(self.width(), 0)
            painter.scale(-1, 1)
        target = QRectF((self.width() - PET_SIZE) / 2, BUBBLE_SPACE, PET_SIZE, PET_SIZE)
        painter.drawPixmap(target, frame, QRectF(frame.rect()))
        painter.restore()
        if self.message:
            self._paint_bubble(painter)

    def _paint_bubble(self, painter):
        progress = self._bubble_progress
        edge = min(progress / 0.13, (1.0 - progress) / 0.17, 1.0)
        opacity = QEasingCurve(QEasingCurve.Type.OutCubic).valueForProgress(max(0.0, edge))
        painter.setOpacity(opacity)
        painter.translate(0, 5 * (1 - opacity) + sin(progress * tau * 2) * 1.2)
        font = QFont("Segoe UI")
        font.setPixelSize(13)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        width = min(self.width() - 10, max(66, painter.fontMetrics().horizontalAdvance(self.message) + 22))
        rect = QRectF((self.width() - width) / 2, 5, width, 29)
        bubble = QPainterPath()
        bubble.addRoundedRect(rect, 12, 12)
        tip = QPainterPath()
        center = rect.center().x() + self.facing * 9
        tip.moveTo(center - 6, rect.bottom() - 3)
        tip.lineTo(center + 5, rect.bottom() - 3)
        tip.lineTo(center + 1, rect.bottom() + 6)
        tip.closeSubpath()
        painter.setPen(QPen(QColor("#d39851"), 1.3))
        painter.setBrush(QColor("#fff7db"))
        painter.drawPath(bubble.united(tip))
        painter.setPen(QColor("#523631"))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, self.message)
