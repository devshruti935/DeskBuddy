"""Transparent companion window and sprite / bubble painting."""

from dataclasses import dataclass
from math import sin, tau

from PySide6.QtCore import QEasingCurve, QElapsedTimer, QPoint, QPointF, Property, QPropertyAnimation, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from .behaviors import BUBBLE_SPACE, CLIPS, PET_SIZE, WINDOW_HEIGHT, WINDOW_WIDTH, Behavior
from .sprites import Sprites


HEART_LIFETIME_MS = 1200
PET_STROKE_DISTANCE = 7
HEART_INTERVAL_MS = 170


@dataclass(frozen=True)
class PetHeart:
    x: float
    y: float
    born: int
    drift: float
    size: float
    color: str


class PetWindow(QWidget):
    interaction_started = Signal()
    dragged = Signal(QPoint)
    drag_finished = Signal()
    clicked = Signal()
    double_clicked = Signal()

    def __init__(self, sprites: Sprites):
        flags = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
                 | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus)
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("Desktop Buddy")
        self.setFixedSize(WINDOW_WIDTH, WINDOW_HEIGHT)
        self.sprites = sprites
        self.reduced_motion = False
        self.behavior = Behavior.IDLE
        self.facing = 1
        self._press_at = None
        self._press_position = QPoint()
        self._dragging = False
        self._single_click = QTimer(self, singleShot=True)
        self._single_click.setTimerType(Qt.TimerType.PreciseTimer)
        self._single_click.timeout.connect(self.clicked.emit)
        self.setToolTip("Click to open the dashboard. Double-click to pin or unpin your buddy.")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)
        self._pet_clock = QElapsedTimer()
        self._pet_clock.start()
        self._pet_anchor = None
        self._pet_distance = 0
        self._last_heart_at = -HEART_INTERVAL_MS
        self._hearts: list[PetHeart] = []
        self._hit_frame_key = None
        self._hit_image = None
        self._heart_timer = QTimer(self, interval=33)
        self._heart_timer.timeout.connect(self._advance_hearts)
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
        self._single_click.stop()
        self._clear_pet_hearts()
        self._press_at = event.globalPosition().toPoint()
        self._press_position = self.pos()
        self._dragging = False
        self.interaction_started.emit()
        event.accept()

    def mouseMoveEvent(self, event):
        if self._press_at is None:
            if event.buttons() == Qt.MouseButton.NoButton:
                self._pet_move(event.position(), event.globalPosition().toPoint())
            else:
                self._reset_pet_stroke()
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
            self._single_click.start(QApplication.doubleClickInterval() + 20)
        event.accept()

    def mouseDoubleClickEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return super().mouseDoubleClickEvent(event)
        self._single_click.stop()
        self._press_at = None
        self._dragging = False
        self.double_clicked.emit()
        event.accept()

    def _update_drag(self, global_position: QPoint):
        delta = global_position - self._press_at
        if not self._dragging and delta.manhattanLength() < QApplication.startDragDistance():
            return
        self._dragging = True
        self.setCursor(Qt.CursorShape.ClosedHandCursor)
        self.dragged.emit(self._press_position + delta)

    def _current_frame(self):
        elapsed = CLIPS[self.behavior].duration_ms // 2 if self.reduced_motion else self.frame_clock.elapsed()
        return self.sprites.frame(self.behavior, elapsed)

    def _sprite_rect(self):
        return QRectF((self.width() - PET_SIZE) / 2, BUBBLE_SPACE, PET_SIZE, PET_SIZE)

    def _is_pet_pixel(self, position: QPointF) -> bool:
        target = self._sprite_rect()
        if not target.contains(position):
            return False
        frame = self._current_frame()
        key = frame.cacheKey()
        if self._hit_frame_key != key:
            self._hit_frame_key = key
            self._hit_image = frame.toImage()
        image = self._hit_image
        if image is None or image.isNull():
            return False
        x = (position.x() - target.x()) / target.width()
        y = (position.y() - target.y()) / target.height()
        column = min(image.width() - 1, max(0, int(x * image.width())))
        if self.facing < 0:
            column = image.width() - 1 - column
        row = min(image.height() - 1, max(0, int(y * image.height())))
        return image.pixelColor(column, row).alpha() > 40

    def _now_ms(self):
        return self._pet_clock.elapsed()

    def _reset_pet_stroke(self):
        self._pet_anchor = None
        self._pet_distance = 0

    def _pet_move(self, local: QPointF, global_position: QPoint):
        # Require real cursor movement on opaque artwork, not stationary hover,
        # transparent window padding, speech bubbles, or a moving pet under the cursor.
        if not self._is_pet_pixel(local):
            self._reset_pet_stroke()
            return
        if self._pet_anchor is None:
            self._pet_anchor = global_position
            return
        delta = (global_position - self._pet_anchor).manhattanLength()
        self._pet_anchor = global_position
        if not delta:
            return
        self._pet_distance += delta
        now = self._now_ms()
        if self._pet_distance < PET_STROKE_DISTANCE or now - self._last_heart_at < HEART_INTERVAL_MS:
            return
        self._last_heart_at = now
        self._pet_distance = 0
        y = max(BUBBLE_SPACE + 10, local.y() - 8)
        x = local.x()
        self._hearts.extend((
            PetHeart(max(10, x - 9), y, now, -10, 11, "#f45c87"),
            PetHeart(min(self.width() - 10, x + 10), y + 4, now, 13, 8, "#ff94ad"),
        ))
        self._hearts = self._hearts[-12:]
        self._heart_timer.start()
        self.update()

    def _advance_hearts(self):
        now = self._now_ms()
        self._hearts = [heart for heart in self._hearts if now - heart.born < HEART_LIFETIME_MS]
        if not self._hearts:
            self._heart_timer.stop()
        self.update()

    def _clear_pet_hearts(self):
        self._reset_pet_stroke()
        self._hearts.clear()
        self._heart_timer.stop()
        self.update()

    def leaveEvent(self, event):
        self._reset_pet_stroke()
        super().leaveEvent(event)

    def hideEvent(self, event):
        self._single_click.stop()
        self._press_at = None
        self._clear_pet_hearts()
        super().hideEvent(event)

    def _paint_hearts(self, painter):
        now = self._now_ms()
        for heart in self._hearts:
            progress = (now - heart.born) / HEART_LIFETIME_MS
            if not 0 <= progress < 1:
                continue
            drift = 0 if self.reduced_motion else progress
            x = max(8, min(self.width() - 8, heart.x + heart.drift * drift))
            y = max(12, heart.y - 37 * drift)
            painter.save()
            painter.setOpacity(min(1.0, (1 - progress) / .38))
            painter.translate(x, y)
            painter.scale(heart.size, heart.size)
            shape = QPainterPath(QPointF(0, .49))
            shape.cubicTo(-.12, .32, -.58, .03, -.49, -.24)
            shape.cubicTo(-.44, -.48, -.14, -.55, 0, -.31)
            shape.cubicTo(.14, -.55, .44, -.48, .49, -.24)
            shape.cubicTo(.58, .03, .12, .32, 0, .49)
            shape.closeSubpath()
            painter.setPen(QPen(QColor("#fff3f7"), .09))
            painter.setBrush(QColor(heart.color))
            painter.drawPath(shape)
            painter.restore()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
        )
        frame = self._current_frame()
        painter.save()
        if self.facing < 0:
            painter.translate(self.width(), 0)
            painter.scale(-1, 1)
        painter.drawPixmap(self._sprite_rect(), frame, QRectF(frame.rect()))
        painter.restore()
        self._paint_hearts(painter)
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
