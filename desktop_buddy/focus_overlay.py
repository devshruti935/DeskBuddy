"""A small timer capsule visually attached to the focusing companion."""
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QWidget

from .themes import palette
from .behaviors import BUBBLE_SPACE


class ProgressRing(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(24, 24)
        self.fraction = 1.0
        self.paused = False
        self.track = QColor("#d6c8b6")
        self.accent = QColor("#ab632c")

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(3, 3, 18, 18)
        pen = QPen(self.track, 2.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawEllipse(rect)
        pen.setColor(self.accent)
        painter.setPen(pen)
        painter.drawArc(rect, 90 * 16, -round(self.fraction * 360 * 16))
        if self.paused:
            painter.drawLine(10, 9, 10, 15)
            painter.drawLine(14, 9, 14, 15)


class FocusOverlay(QFrame):
    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus |
                         Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("DeskBuddy focus timer")
        self.setObjectName("focusOverlay")
        self.setFixedSize(128, 36)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 3, 10, 3)
        layout.setSpacing(5)
        self.ring = ProgressRing()
        self.time = QLabel("25:00", objectName="remaining", accessibleName="Remaining focus time",
                           alignment=Qt.AlignmentFlag.AlignCenter)
        # Status is available to accessibility clients without adding another visible label.
        self.status = QLabel("Focus", self)
        self.status.hide()
        self._appearance = None
        layout.addWidget(self.ring)
        layout.addWidget(self.time, 1)

    def relocate(self, anchor):
        screen = QGuiApplication.screenAt(anchor.center()) or QGuiApplication.primaryScreen()
        if screen:
            bounds = screen.availableGeometry()
            x = anchor.center().x() - self.width() // 2
            y = anchor.top() + BUBBLE_SPACE - self.height() - 5
            x = max(bounds.left(), min(x, bounds.right() - self.width() + 1))
            y = max(bounds.top(), min(y, bounds.bottom() - self.height() + 1))
            self.move(x, y)

    def render(self, state, display, appearance, anchor, fraction=1.0):
        if state not in ("running", "paused"):
            self.hide()
            return
        if appearance != self._appearance:
            self._appearance = appearance
            colors = palette(appearance)
            self.setStyleSheet(f"QFrame#focusOverlay {{ background: {colors['card']}; border: 1px solid {colors['border']}; border-radius: 18px; }}"
                               f"QLabel#remaining {{ color: {colors['text']}; background: transparent; font: 700 18px 'Segoe UI'; }}")
            self.ring.track = QColor(colors["track"])
            self.ring.accent = QColor(colors["focus"])
        self.ring.fraction = max(0.0, min(1.0, fraction))
        self.ring.paused = state == "paused"
        self.ring.update()
        self.time.setText(display)
        self.time.setAccessibleDescription("Paused" if state == "paused" else "Focus running")
        self.status.setText("Paused" if state == "paused" else "Focus")
        self.relocate(anchor)
        if not self.isVisible():
            self.show()
