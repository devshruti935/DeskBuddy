"""The companion dashboard and its animated transition from the desktop pet."""

from PySide6.QtCore import (
    QDate,
    QEasingCurve,
    QElapsedTimer,
    QParallelAnimationGroup,
    QPropertyAnimation,
    QRect,
    QRectF,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .behaviors import Behavior
from .sprites import Sprites
from .task_panel import TaskPanel
from .task_store import TaskStore


class BuddyPortrait(QWidget):
    def __init__(self, sprites: Sprites):
        super().__init__()
        self.sprites = sprites
        self.facing = 1
        self.clock = QElapsedTimer()
        self.clock.start()
        self.setFixedSize(98, 100)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#ffe39a"))
        painter.drawEllipse(QRectF(8, 9, 82, 82))
        painter.setBrush(QColor("#ffedb7"))
        painter.drawEllipse(QRectF(15, 16, 68, 68))
        frame = self.sprites.frame(Behavior.IDLE, self.clock.elapsed())
        if self.facing < 0:
            painter.translate(self.width(), 0)
            painter.scale(-1, 1)
        painter.drawPixmap(QRectF(0, -2, 98, 98), frame, QRectF(frame.rect()))


def centered_rect(anchor: QRect, work_area: QRect, width: int, height: int) -> QRect:
    width = min(width, work_area.width())
    height = min(height, work_area.height())
    center = anchor.center()
    x = max(work_area.left(), min(center.x() - width // 2, work_area.right() - width + 1))
    y = max(work_area.top(), min(center.y() - height // 2, work_area.bottom() - height + 1))
    return QRect(x, y, width, height)


class Dashboard(QDialog):
    dismissed = Signal()

    def __init__(self, sprites: Sprites, task_store: TaskStore):
        flags = Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("Desktop Buddy")
        self._closing = False
        self._anchor = QRect()
        self._expanded = QRect()
        self._build_panel(sprites, task_store)

        self.transition = QParallelAnimationGroup(self)
        self._geometry = QPropertyAnimation(self, b"geometry", self.transition)
        self._opacity = QPropertyAnimation(self, b"windowOpacity", self.transition)
        self.transition.addAnimation(self._geometry)
        self.transition.addAnimation(self._opacity)
        self.transition.finished.connect(self._finish_transition)

        self.refresh = QTimer(self, interval=45)
        self.refresh.timeout.connect(self.portrait.update)
        self.date_refresh = QTimer(self, interval=15000)
        self.date_refresh.timeout.connect(self._update_date)

    def _build_panel(self, sprites: Sprites, task_store: TaskStore):
        self.panel = QFrame(self)
        self.panel.setObjectName("panel")
        self.panel.setStyleSheet("""
            QFrame#panel { background: #fffaf0; border: 1px solid #dfc58c; border-radius: 24px; }
            QFrame#dateCard { background: #fff1cc; border: 1px solid #f1d799; border-radius: 16px; }
            QFrame#taskCard { background: #fffdf7; border: 1px solid #eddcb7; border-radius: 14px; }
            QLabel { color: #493329; background: transparent; font-family: 'Segoe UI'; }
            QLabel#brand { font-size: 16px; font-weight: 700; }
            QLabel#day { font-size: 28px; font-weight: 700; }
            QLabel#date, QLabel#taskStatus, QLabel#taskEmpty { color: #765b48; font-size: 13px; }
            QLabel#taskHeading { font-size: 15px; font-weight: 700; }
            QLabel#taskSection { font-size: 13px; font-weight: 700; padding: 4px 0 1px; }
            QLabel#taskTitle, QLabel#completedTitle { font-size: 13px; }
            QLabel#completedTitle { color: #765b48; text-decoration: line-through; }
            QLabel#taskError { color: #9b3a26; font-size: 12px; }
            QPushButton#dashboardClose { background: #f4e6c7; border: 1px solid #f4e6c7; border-radius: 15px;
                          color: #604237; font: 21px 'Segoe UI'; }
            QPushButton#dashboardClose:hover { background: #ffdc8d; border-color: #ffdc8d; }
            QPushButton#dashboardClose:focus { border-color: #a06842; }
            QLineEdit { color: #493329; background: #fffefa; border: 1px solid #e8d6ae;
                        border-radius: 8px; padding: 7px 9px; font: 13px 'Segoe UI'; }
            QLineEdit:focus { border-color: #a06842; }
            QPushButton#taskSave, QPushButton#taskCancel { color: #493329; background: #f9d477;
                        border: 1px solid #edc66a; border-radius: 8px; padding: 7px 12px;
                        font: 600 13px 'Segoe UI'; }
            QPushButton#taskCancel { background: #fffaf0; border-color: #e8d6ae; }
            QPushButton#taskSave:hover, QPushButton#taskCancel:hover { background: #ffe3a0; }
            QPushButton#taskSave:focus, QPushButton#taskCancel:focus { border-color: #a06842; }
            QProgressBar { border: 0; border-radius: 3px; background: #f3e6c7; }
            QProgressBar::chunk { border-radius: 3px; background: #ba7732; }
            QScrollArea#taskScroll, QWidget#taskList { background: transparent; }
            QFrame#taskRow { background: #fff6e0; border: 1px solid #f1e4c7; border-radius: 8px; }
            QToolButton { color: #765b48; border: 1px solid transparent; border-radius: 6px;
                          min-width: 24px; min-height: 22px; font: 17px 'Segoe UI'; }
            QToolButton:hover { background: #f6e7bf; }
            QToolButton:focus { border-color: #a06842; }
            QToolButton::menu-indicator { image: none; }
        """)
        layout = QVBoxLayout(self.panel)
        layout.setContentsMargins(15, 13, 15, 15)
        layout.setSpacing(9)

        header = QHBoxLayout()
        name = "Pikachu" if sprites.is_custom else "Mochi"
        brand = QLabel(f"{name}'s desk")
        brand.setObjectName("brand")
        header.addWidget(brand, 1)
        self.close_button = QPushButton("\u00d7")
        self.close_button.setObjectName("dashboardClose")
        self.close_button.setFixedSize(30, 30)
        self.close_button.setAccessibleName("Close dashboard")
        self.close_button.setToolTip("Close dashboard (Esc)")
        self.close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_button.setAutoDefault(False)
        self.close_button.clicked.connect(self.dismiss)
        header.addWidget(self.close_button)
        layout.addLayout(header)

        date_card = QFrame()
        date_card.setObjectName("dateCard")
        date_row = QHBoxLayout(date_card)
        date_row.setContentsMargins(15, 2, 8, 2)
        date_text = QVBoxLayout()
        date_text.setSpacing(1)
        self.day = QLabel()
        self.day.setObjectName("day")
        self.date = QLabel()
        self.date.setObjectName("date")
        date_text.addStretch()
        date_text.addWidget(self.day)
        date_text.addWidget(self.date)
        date_text.addStretch()
        date_row.addLayout(date_text, 1)
        self.portrait = BuddyPortrait(sprites)
        date_row.addWidget(self.portrait)
        layout.addWidget(date_card)

        self.tasks = TaskPanel(task_store)
        layout.addWidget(self.tasks, 1)

    def _update_date(self):
        today = QDate.currentDate()
        self.day.setText(today.toString("dddd"))
        self.date.setText(today.toString("d MMMM yyyy"))
        self.tasks.update_progress(today.toPython())

    def _place(self, anchor: QRect, work_area: QRect):
        self._anchor = centered_rect(anchor, work_area, 104, 98)
        self._expanded = centered_rect(anchor, work_area, 406, 496)
        self.panel.resize(self._expanded.size())

    def open_at(self, anchor: QRect, work_area: QRect, facing: int):
        self._closing = False
        self._place(anchor, work_area)
        self._update_date()
        self.tasks.reload()
        self.portrait.facing = facing
        self.portrait.clock.restart()
        self.refresh.start()
        self.date_refresh.start()
        self.setGeometry(self._anchor)
        self.setWindowOpacity(0)
        self.show()
        self.activateWindow()
        self.close_button.setFocus()
        self._animate(self._expanded, 1, 240)

    def reposition(self, anchor: QRect, work_area: QRect):
        self._place(anchor, work_area)
        if self._closing:
            self._finish_transition()
        else:
            self.transition.stop()
            self.setGeometry(self._expanded)
            self.setWindowOpacity(1)

    def dismiss(self):
        if not self.isVisible() or self._closing:
            return
        self._closing = True
        self._animate(self._anchor, 0, 180)

    def _animate(self, target: QRect, opacity: float, duration: int):
        self.transition.stop()
        for animation in (self._geometry, self._opacity):
            animation.setDuration(duration)
            animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._geometry.setStartValue(self.geometry())
        self._geometry.setEndValue(target)
        self._opacity.setStartValue(self.windowOpacity())
        self._opacity.setEndValue(opacity)
        self.transition.start()

    def _finish_transition(self):
        if self._closing:
            self.transition.stop()
            self.refresh.stop()
            self.date_refresh.stop()
            self.hide()
            self._closing = False
            self.dismissed.emit()

    def reject(self):
        self.dismiss()

    def closeEvent(self, event):
        event.ignore()
        self.dismiss()
