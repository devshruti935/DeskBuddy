"""The companion dashboard and its animated transition from the desktop pet."""

import logging
import sqlite3
import sys
from dataclasses import asdict
from pathlib import Path

from PySide6.QtCore import (
    QDateTime,
    QEasingCurve,
    QElapsedTimer,
    QEvent,
    QPoint,
    QParallelAnimationGroup,
    QPropertyAnimation,
    QRect,
    QRectF,
    QSignalBlocker,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPalette, QPen
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QFrame, QGraphicsOpacityEffect,
    QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QSizePolicy, QSlider, QStackedWidget, QVBoxLayout, QWidget,
)

from . import startup
from .behaviors import CLIPS, Behavior
from .character_picker import CharacterPicker
from .characters import Character
from .focus_panel import FocusPanel
from .notes_panel import NotesPanel
from .sprites import Sprites
from .task_panel import TaskPanel
from .task_store import TaskStore
from .themes import DASHBOARD_STYLE, PRESETS, Appearance, palette, valid_accent


class DragTitle(QLabel):
    """Keep the full name accessible while eliding it inside the compact header."""
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setPen(self.palette().color(QPalette.ColorRole.WindowText))
        painter.setFont(self.font())
        text = self.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, self.width())
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, text)


DEFAULT_DASHBOARD_SIZE = QSize(406, 538)


class ResizeHandle(QWidget):
    """Visible bottom-right grip for the frameless dashboard."""
    def __init__(self, parent):
        super().__init__(parent)
        self.setFixedSize(22, 22)
        self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        self.setToolTip("Drag to resize the dashboard")
        self.setAccessibleName("Resize dashboard from bottom-right corner")

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(self.palette().color(QPalette.ColorRole.WindowText), 1.4,
                            Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for length in (11, 7, 3):
            painter.drawLine(15 - length, 15, 15, 15 - length)


class BuddyPortrait(QWidget):
    def __init__(self, sprites: Sprites):
        super().__init__()
        self.sprites = sprites
        self.facing = 1
        self.behavior = Behavior.IDLE
        self.reduced_motion = False
        self.halo = QColor("#ffe39a")
        self.halo_inner = QColor("#ffedb7")
        self.clock = QElapsedTimer()
        self.clock.start()
        self.setFixedSize(98, 100)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self.halo)
        painter.drawEllipse(QRectF(8, 9, 82, 82))
        painter.setBrush(self.halo_inner)
        painter.drawEllipse(QRectF(15, 16, 68, 68))
        elapsed = CLIPS[self.behavior].duration_ms // 2 if self.reduced_motion else self.clock.elapsed()
        frame = self.sprites.frame(self.behavior, elapsed)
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
    character_requested = Signal(str)
    motion_preference_changed = Signal(bool)

    def __init__(self, sprites: Sprites, task_store: TaskStore,
                 characters: dict[str, Character], character: Character | None):
        flags = Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("Desktop Buddy")
        self._closing = False
        self._anchor = QRect()
        self._expanded = QRect()
        self._drag_offset = None
        self._dragged_center = None
        self._preferred_size = QSize(DEFAULT_DASHBOARD_SIZE)
        self._resize_start = None
        self._default_name = character.name if character else ("Pikachu" if sprites.is_custom else "Desktop Buddy")
        self.characters = characters
        self.character_id = character.id if character else None
        self.task_store = task_store
        try:
            self.alert_sound_enabled = task_store.notification_sound()
        except (OSError, sqlite3.Error):
            logging.exception("Could not load notification sound setting")
            self.alert_sound_enabled = False
        try:
            self.saved_appearance = Appearance.from_settings(task_store.appearance())
        except (OSError, sqlite3.Error):
            logging.exception("Could not read dashboard appearance")
            self.saved_appearance = Appearance()
        self._displayed_date = None
        self._build_panel(sprites, task_store)
        self._apply_appearance(self.saved_appearance)
        if character:
            self.show_character(character, sprites)
        else:
            self._refresh_pet_name()

        self.transition = QParallelAnimationGroup(self)
        self._geometry = QPropertyAnimation(self, b"geometry", self.transition)
        self._opacity = QPropertyAnimation(self, b"windowOpacity", self.transition)
        self.transition.addAnimation(self._geometry)
        self.transition.addAnimation(self._opacity)
        self.transition.finished.connect(self._finish_transition)

        self.refresh = QTimer(self, interval=45)
        self.refresh.timeout.connect(self.portrait.update)
        self.date_refresh = QTimer(self, interval=1000)
        self.date_refresh.timeout.connect(self._update_date)
        self.reaction_timer = QTimer(self, singleShot=True)
        self.reaction_timer.timeout.connect(self._end_reaction)
        self.reaction_opacity = QGraphicsOpacityEffect(self.reaction_text, opacity=0.0)
        self.reaction_text.setGraphicsEffect(self.reaction_opacity)
        self.reaction_fade = QPropertyAnimation(self.reaction_opacity, b"opacity", self)
        self.reaction_fade.setDuration(2400)
        self.reaction_fade.setKeyValues([(0, 0.0), (0.12, 1.0), (0.77, 1.0), (1, 0.0)])
        self.reaction_fade.finished.connect(self.reaction_text.clear)

    def _build_panel(self, sprites: Sprites, task_store: TaskStore):
        self.panel = QFrame(self)
        self.panel.setObjectName("panel")
        layout = QVBoxLayout(self.panel)
        layout.setContentsMargins(15, 13, 15, 15)
        layout.setSpacing(9)

        header = QHBoxLayout()
        title = "Pikachu's desk" if sprites.is_custom else "Desktop Buddy"
        self.brand = DragTitle(title, objectName="brand", textFormat=Qt.TextFormat.PlainText)
        self.brand.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.brand.setMinimumWidth(58)
        self.brand.setCursor(Qt.CursorShape.SizeAllCursor)
        self.brand.installEventFilter(self)
        header.addWidget(self.brand, 1)
        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.focus_button = QPushButton("Focus session", objectName="focusButton", autoDefault=False)
        self.focus_button.setMinimumHeight(34)
        self.focus_button.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.focus_button.setFixedHeight(34)
        self.focus_button.setToolTip("Open focus timer")
        self.focus_button.clicked.connect(self._toggle_focus)
        actions.addWidget(self.focus_button, 1)
        self.notes_button = QPushButton("Notes", objectName="focusButton", autoDefault=False)
        self.notes_button.clicked.connect(self._toggle_notes)
        self.notes_button.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.notes_button.setFixedHeight(34)
        actions.addWidget(self.notes_button, 1)
        self.settings_button = QPushButton("Settings", objectName="settingsButton", autoDefault=False)
        self.settings_button.clicked.connect(self._navigate)
        header.addWidget(self.settings_button)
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
        layout.addLayout(actions)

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
        self.clock_label = QLabel(objectName="clock", accessibleName="Local time")
        self.header_stats = QLabel(objectName="headerStats")
        self._update_header_stats(0, 0)
        date_text.addStretch()
        weekday_row = QHBoxLayout()
        weekday_row.addWidget(self.day, 1)
        weekday_row.addWidget(self.clock_label)
        date_text.addLayout(weekday_row)
        date_text.addWidget(self.date)
        date_text.addWidget(self.header_stats)
        self.reaction_text = QLabel(objectName="reactionText")
        self.reaction_text.setFixedHeight(20)
        date_text.addWidget(self.reaction_text, alignment=Qt.AlignmentFlag.AlignLeft)
        date_text.addStretch()
        date_row.addLayout(date_text, 1)
        self.portrait = BuddyPortrait(sprites)
        date_row.addWidget(self.portrait)
        layout.addWidget(date_card)

        self.pages = QStackedWidget()
        self.tasks = TaskPanel(task_store)
        self.tasks.progress_changed.connect(self._update_header_stats)
        self.pages.addWidget(self.tasks)
        self.focus_page = FocusPanel()
        self.focus_page.state_changed.connect(self._update_focus_button)
        self.pages.addWidget(self.focus_page)
        self.notes_page = NotesPanel(task_store)
        self.pages.addWidget(self.notes_page)
        QApplication.instance().aboutToQuit.connect(self.notes_page.save)
        self.settings_page = self._build_settings_page()
        self.pages.addWidget(self.settings_page)
        self.customization_page = self._build_customization_page()
        self.pages.addWidget(self.customization_page)
        self.appearance_page = self._build_appearance_page()
        self.pages.addWidget(self.appearance_page)
        self.collection_page: CharacterPicker | None = None
        layout.addWidget(self.pages, 1)
        self.resize_handle = ResizeHandle(self.panel)
        self.resize_handle.installEventFilter(self)

    def _update_date(self):
        now = QDateTime.currentDateTime()
        today = now.date()
        self.clock_label.setText(now.time().toString("HH:mm"))
        self.day.setText(today.toString("dddd"))
        self.date.setText(today.toString("d MMMM yyyy" if self.appearance.full_date else "dd/MM/yyyy"))
        if today != self._displayed_date:
            self._displayed_date = today
            self.tasks.update_progress(today.toPython())

    def _update_header_stats(self, completed: int, total: int):
        percent = round(100 * completed / total) if total else 0
        self.header_stats.setText(f"{completed} completed today · {percent}%")

    def _apply_appearance(self, appearance: Appearance):
        recolor = not hasattr(self, "appearance") or (
            self.appearance.theme, self.appearance.dark, self.appearance.accent
        ) != (appearance.theme, appearance.dark, appearance.accent)
        self.appearance = appearance
        if recolor:
            colors = palette(appearance)
            self.setStyleSheet(DASHBOARD_STYLE.substitute(colors))
            qt_palette = QPalette(self.palette())
            for role, token in ((QPalette.ColorRole.Window, "bg"), (QPalette.ColorRole.Base, "card"),
                                (QPalette.ColorRole.WindowText, "text"), (QPalette.ColorRole.Text, "text"),
                                (QPalette.ColorRole.Button, "raised"), (QPalette.ColorRole.ButtonText, "text"),
                                (QPalette.ColorRole.Highlight, "accent"), (QPalette.ColorRole.HighlightedText, "on_accent")):
                qt_palette.setColor(role, QColor(colors[token]))
            self.setPalette(qt_palette)
            self.portrait.halo = QColor(colors["portrait"])
            self.portrait.halo_inner = QColor(colors["raised"])
        self.portrait.reduced_motion = appearance.reduced_motion
        self.portrait.update()
        self.clock_label.setVisible(appearance.clock)
        self._update_date()

    def show_character(self, character: Character, sprites: Sprites):
        self.character_id = character.id
        self._default_name = character.name
        self._refresh_pet_name()
        self.portrait.sprites = sprites
        self.portrait.clock.restart()
        self.portrait.update()

    def _refresh_pet_name(self):
        try:
            custom = self.task_store.pet_name(self.character_id)
        except (OSError, sqlite3.Error):
            custom = None
        title = f"{custom or self._default_name}'s desk" if custom or self._default_name != "Desktop Buddy" else self._default_name
        self.brand.setText(title)
        self.brand.setToolTip(title + " - drag here to move the dashboard")

    def _character_name(self, character):
        try:
            return self.task_store.pet_name(character.id) or character.name
        except (OSError, sqlite3.Error):
            return character.name

    def _rename_character(self, character, name):
        self.task_store.set_pet_name(character.id, name)
        if self.character_id == character.id:
            self._refresh_pet_name()

    def _select_character(self, character_id: str) -> bool:
        self.character_requested.emit(character_id)
        return self.character_id == character_id

    def _build_settings_page(self) -> QFrame:
        page = QFrame(objectName="taskCard")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(13, 12, 13, 12)
        layout.setSpacing(10)
        layout.addWidget(QLabel("Settings", objectName="taskHeading"))
        launch = QCheckBox("Start Desktop Buddy when I sign in to Windows", objectName="settingsStartup")
        layout.addWidget(launch)
        alert = QCheckBox("Play reminder and focus chime", objectName="settingsAlertSound")
        alert.setChecked(self.alert_sound_enabled)
        layout.addWidget(alert)
        self.settings_alert_sound = alert
        self.customization_button = QPushButton("Customization", objectName="taskCancel", autoDefault=False)
        self.customization_button.clicked.connect(self._show_customization)
        layout.addWidget(self.customization_button, alignment=Qt.AlignmentFlag.AlignLeft)
        data_row = QHBoxLayout()
        backup = QPushButton("Back up data", objectName="taskCancel", autoDefault=False)
        backup.clicked.connect(self._backup_data)
        restore = QPushButton("Restore data", objectName="taskCancel", autoDefault=False)
        restore.clicked.connect(self._restore_data)
        data_row.addWidget(backup)
        data_row.addWidget(restore)
        layout.addLayout(data_row)
        status = QLabel(objectName="taskError", wordWrap=True)
        layout.addWidget(status)
        layout.addStretch()
        self.settings_startup = launch
        self.settings_status = status

        def set_launch(enabled):
            try:
                startup.set_startup_enabled(enabled)
            except OSError:
                logging.exception("Could not update Windows startup")
                with QSignalBlocker(launch):
                    launch.setChecked(not enabled)
                status.setText("Couldn't change Windows startup. Check that Desktop Buddy is in a permanent folder.")
            else:
                status.clear()

        def set_alert(enabled):
            try:
                self.task_store.set_notification_sound(enabled)
            except (OSError, sqlite3.Error):
                logging.exception("Could not save notification sound setting")
                with QSignalBlocker(alert):
                    alert.setChecked(self.alert_sound_enabled)
                status.setText("Couldn't save the chime setting. Try again.")
            else:
                self.alert_sound_enabled = enabled
                status.clear()

        alert.toggled.connect(set_alert)
        launch.toggled.connect(set_launch)
        return page

    def _backup_data(self):
        if not self.notes_page.save():
            return
        filename, _ = QFileDialog.getSaveFileName(self, "Back up DeskBuddy data", "DeskBuddy-backup.sqlite3",
                                                  "DeskBuddy database (*.sqlite3)")
        if not filename:
            return
        try:
            self.task_store.backup(Path(filename))
        except (OSError, sqlite3.Error, ValueError) as error:
            QMessageBox.warning(self, "Backup failed", str(error))
            return
        QMessageBox.information(self, "Backup saved", "Tasks, notes, reminders, progress and preferences were backed up.")

    def _restore_data(self):
        if not self.notes_page.save():
            return
        filename, _ = QFileDialog.getOpenFileName(self, "Restore DeskBuddy data", "", "DeskBuddy database (*.sqlite3)")
        if not filename:
            return
        choice = QMessageBox.question(self, "Restore backup?",
            "This replaces your current tasks, notes, reminders, progress and preferences. A recovery backup will be saved first. "
            "DeskBuddy will close after restoration; any active focus session will end. Open DeskBuddy again to use the restored data.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Cancel)
        if choice != QMessageBox.StandardButton.Yes:
            return
        try:
            recovery = self.task_store.restore(Path(filename))
        except (OSError, sqlite3.Error, ValueError, TypeError) as error:
            QMessageBox.warning(self, "Restore failed", str(error))
            return
        QMessageBox.information(self, "Restore complete", f"Your recovery copy is at:\n{recovery}\n\nPlease reopen DeskBuddy.")
        QApplication.instance().quit()

    def _show_settings(self):
        if self.pages.currentWidget() is self.appearance_page:
            self._apply_appearance(self.saved_appearance)
        self._show_page(self.settings_page)
        self._discard_collection()
        self.settings_status.clear()
        launch = self.settings_startup
        if sys.platform == "win32":
            try:
                with QSignalBlocker(launch):
                    launch.setChecked(startup.startup_enabled())
                launch.setEnabled(True)
            except OSError:
                logging.exception("Could not read Windows startup")
                launch.setEnabled(False)
                self.settings_status.setText("Couldn't read the Windows startup setting.")
        else:
            launch.setEnabled(False)
            launch.setToolTip("Available on Windows.")

    def _build_customization_page(self) -> QFrame:
        page = QFrame(objectName="taskCard")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(13, 12, 13, 12)
        layout.setSpacing(10)
        layout.addWidget(QLabel("Customization", objectName="taskHeading"))
        self.buddy_selection_button = QPushButton("Buddy Selection", objectName="taskCancel", autoDefault=False)
        self.buddy_selection_button.clicked.connect(self._show_collection)
        layout.addWidget(self.buddy_selection_button)
        self.dashboard_theme_button = QPushButton("Dashboard Theme", objectName="taskCancel", autoDefault=False)
        self.dashboard_theme_button.clicked.connect(self._show_appearance)
        layout.addWidget(self.dashboard_theme_button)
        layout.addStretch()
        return page

    def _show_customization(self):
        if self.pages.currentWidget() is self.appearance_page:
            self._apply_appearance(self.saved_appearance)
        if self._show_page(self.customization_page):
            self._discard_collection()

    def _build_appearance_page(self) -> QFrame:
        page = QFrame(objectName="taskCard")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(13, 12, 13, 12)
        layout.addWidget(QLabel("Dashboard Theme", objectName="taskHeading"))
        form = QFormLayout()
        self.theme_choice = QComboBox()
        self.theme_choice.addItems(PRESETS)
        self.mode_choice = QComboBox()
        self.mode_choice.addItems(("Light", "Dark"))
        self.accent_input = QLineEdit(maxLength=7, placeholderText="Theme default", accessibleName="Custom accent hex colour")
        self.accent_hue = QSlider(Qt.Orientation.Horizontal, minimum=0, maximum=359, accessibleName="Accent hue")
        self.accent_swatch = QLabel(accessibleName="Accent preview")
        self.accent_swatch.setFixedSize(25, 25)
        accent_row = QHBoxLayout()
        accent_row.addWidget(self.accent_swatch)
        accent_row.addWidget(self.accent_hue, 1)
        self.accent_input.setFixedWidth(103)
        accent_row.addWidget(self.accent_input)
        form.addRow(QLabel("Theme"), self.theme_choice)
        form.addRow(QLabel("Mode"), self.mode_choice)
        form.addRow(QLabel("Accent"), accent_row)
        layout.addLayout(form)
        self.full_date_choice = QCheckBox("Show full written date")
        self.clock_choice = QCheckBox("Show digital clock")
        for control in (self.full_date_choice, self.clock_choice):
            layout.addWidget(control)
            control.toggled.connect(self._preview_appearance)
        layout.addStretch()
        self.appearance_status = QLabel(wordWrap=True, objectName="taskStatus")
        layout.addWidget(self.appearance_status)
        self.appearance_apply = QPushButton("Apply", objectName="taskSave", autoDefault=False)
        self.appearance_apply.clicked.connect(self._save_appearance)
        layout.addWidget(self.appearance_apply, alignment=Qt.AlignmentFlag.AlignRight)
        self.theme_choice.currentTextChanged.connect(self._preview_theme)
        self.mode_choice.currentIndexChanged.connect(self._preview_appearance)
        self.accent_input.textChanged.connect(self._preview_appearance)
        self.accent_hue.valueChanged.connect(lambda hue: self.accent_input.setText(QColor.fromHsv(hue, 170, 192).name()))
        return page

    def _show_appearance(self):
        saved = self.saved_appearance
        for widget, setter, value in (
            (self.theme_choice, self.theme_choice.setCurrentText, saved.theme),
            (self.mode_choice, self.mode_choice.setCurrentIndex, int(saved.dark)),
            (self.accent_input, self.accent_input.setText, saved.accent),
            (self.full_date_choice, self.full_date_choice.setChecked, saved.full_date),
            (self.clock_choice, self.clock_choice.setChecked, saved.clock),
        ):
            with QSignalBlocker(widget):
                setter(value)
        self._preview_appearance()
        self._show_page(self.appearance_page)

    def _preview_theme(self, theme: str):
        if theme == "Midnight Dark":
            with QSignalBlocker(self.mode_choice):
                self.mode_choice.setCurrentIndex(1)
        self._preview_appearance()

    def _preview_appearance(self):
        accent = self.accent_input.text().lower()
        valid = valid_accent(accent)
        self.appearance_apply.setEnabled(valid)
        if not valid:
            self.appearance_status.setText("Enter a colour like #7852b4, or clear the field for the theme accent.")
            return
        draft = Appearance(self.theme_choice.currentText(), self.mode_choice.currentIndex() == 1, accent,
                           self.full_date_choice.isChecked(), self.clock_choice.isChecked())
        self._apply_appearance(draft)
        colors = palette(draft)
        color = colors["accent"]
        self.accent_swatch.setStyleSheet(f"background: {color}; border: 1px solid {colors['border']}; border-radius: 5px;")
        with QSignalBlocker(self.accent_hue):
            self.accent_hue.setValue(max(0, QColor(color).hue()))
        self.appearance_status.setText("Live preview · Apply to save")

    def _save_appearance(self):
        if not self.appearance_apply.isEnabled():
            return
        try:
            self.task_store.set_appearance(asdict(self.appearance))
        except (OSError, sqlite3.Error):
            logging.exception("Could not save dashboard appearance")
            self.appearance_status.setText("Couldn't save appearance. Try again.")
            return
        self.saved_appearance = self.appearance
        self.motion_preference_changed.emit(self.appearance.reduced_motion)
        self._show_customization()

    def _show_collection(self):
        self._discard_collection()
        self.collection_page = CharacterPicker(
            self.characters.values(), self.character_id, self._select_character, self.pages,
            name_for=self._character_name, rename=self._rename_character,
        )
        self.collection_page.applied.connect(self._show_customization)
        self.pages.addWidget(self.collection_page)
        self._show_page(self.collection_page)

    def _discard_collection(self):
        if self.collection_page is not None:
            self.pages.removeWidget(self.collection_page)
            self.collection_page.deleteLater()
            self.collection_page = None

    def _show_page(self, page: QWidget):
        if hasattr(self, "notes_page") and not self.notes_page.save():
            return False
        self.tasks.cancel_subpage()
        self.pages.setCurrentWidget(page)
        self.settings_button.setText("Settings" if page is self.tasks else "Back")
        self._update_focus_button(self.focus_page.session.state, self.focus_page.session.display)
        self.settings_button.setFocus()
        return True

    def _update_focus_button(self, state: str, display: str):
        if state == "running":
            text = f"Focus {display}"
        elif state == "paused":
            text = f"{display} paused"
        elif state == "complete":
            text = "Focus done"
        else:
            text = "Focus session"
        self.focus_button.setText(text)

    def _toggle_focus(self):
        if self.pages.currentWidget() is self.focus_page:
            self._show_page(self.tasks)
            return
        if self.pages.currentWidget() is self.appearance_page:
            self._apply_appearance(self.saved_appearance)
        self._show_page(self.focus_page)
        self._discard_collection()

    def _toggle_notes(self):
        if self.pages.currentWidget() is self.notes_page:
            self.notes_page.reload()
            return
        if self.pages.currentWidget() is self.appearance_page:
            self._apply_appearance(self.saved_appearance)
        if self._show_page(self.notes_page):
            self.notes_page.reload()
            self._discard_collection()

    def _navigate(self):
        current = self.pages.currentWidget()
        if current is self.notes_page and self.notes_page.cancel_delete():
            return
        if self.collection_page is not None and current is self.collection_page and self.collection_page.cancel_rename():
            return
        if current is self.appearance_page or current is self.collection_page:
            self._show_customization()
        elif current is self.customization_page:
            self._show_settings()
        elif current in (self.settings_page, self.focus_page, self.notes_page):
            self._show_page(self.tasks)
        else:
            self._show_settings()

    def react(self, behavior: Behavior, text: str):
        self.portrait.behavior = behavior
        self.portrait.clock.restart()
        self.portrait.update()
        self.reaction_timer.start(CLIPS[behavior].duration_ms)
        self.reaction_text.setText(text)
        self.reaction_fade.stop()
        if self.appearance.reduced_motion:
            self.reaction_opacity.setOpacity(1)
        else:
            self.reaction_fade.start()

    def _end_reaction(self):
        if self.appearance.reduced_motion:
            self.reaction_text.clear()
        self.portrait.behavior = Behavior.IDLE
        self.portrait.clock.restart()
        self.portrait.update()

    def _place(self, anchor: QRect, work_area: QRect):
        self._anchor = centered_rect(anchor, work_area, 104, 98)
        if self._dragged_center is not None:
            screen = QGuiApplication.screenAt(self._dragged_center)
            if screen:
                work_area = screen.availableGeometry()
                anchor = QRect(self._dragged_center, self._dragged_center)
        self._expanded = centered_rect(anchor, work_area, self._preferred_size.width(), self._preferred_size.height())
        self._resize_panel()

    def _resize_panel(self):
        self.panel.resize(self._expanded.size())
        self.resize_handle.move(self.panel.width() - 23, self.panel.height() - 23)
        self.resize_handle.raise_()

    def _resize_from_corner(self, cursor):
        start, original = self._resize_start
        screen = QGuiApplication.screenAt(original.center()) or QGuiApplication.primaryScreen()
        if not screen:
            return
        bounds = screen.availableGeometry()
        delta = cursor - start
        # Preserve the original compact layout as the minimum on normal-sized screens.
        width = max(min(DEFAULT_DASHBOARD_SIZE.width(), bounds.width()), min(original.width() + delta.x(), bounds.width()))
        height = max(min(DEFAULT_DASHBOARD_SIZE.height(), bounds.height()), min(original.height() + delta.y(), bounds.height()))
        rect = QRect(original.topLeft(), QSize(width, height))
        self._expanded = centered_rect(rect, bounds, width, height)
        self._preferred_size = self._expanded.size()
        self._resize_panel()
        self.setGeometry(self._expanded)
        self._dragged_center = self._expanded.center()

    def eventFilter(self, watched, event):
        if watched is getattr(self, "resize_handle", None) and not self._closing:
            if event.type() == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
                self.transition.stop()
                self.setGeometry(self._expanded)
                self.setWindowOpacity(1)
                self._resize_start = (event.globalPosition().toPoint(), QRect(self._expanded))
                return True
            if event.type() == QEvent.Type.MouseMove and self._resize_start is not None:
                self._resize_from_corner(event.globalPosition().toPoint())
                return True
            if event.type() == QEvent.Type.MouseButtonRelease and self._resize_start is not None:
                self._resize_from_corner(event.globalPosition().toPoint())
                self._resize_start = None
                return True
        if watched is self.brand and not self._closing:
            if event.type() == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
                self.transition.stop()
                self.setGeometry(self._expanded)
                self.setWindowOpacity(1)
                self._drag_offset = event.globalPosition().toPoint() - self.pos()
                return True
            if event.type() == QEvent.Type.MouseMove and self._drag_offset is not None:
                cursor = event.globalPosition().toPoint()
                screen = QGuiApplication.screenAt(cursor) or QGuiApplication.primaryScreen()
                if screen:
                    desired = cursor - self._drag_offset
                    rect = QRect(desired, self.size())
                    self._expanded = centered_rect(rect, screen.availableGeometry(), self.width(), self.height())
                    self._resize_panel()
                    self.setGeometry(self._expanded)
                    self._dragged_center = self._expanded.center()
                return True
            if event.type() == QEvent.Type.MouseButtonRelease and self._drag_offset is not None:
                self._drag_offset = None
                return True
        return super().eventFilter(watched, event)

    def open_at(self, anchor: QRect, work_area: QRect, facing: int):
        self._closing = False
        self._show_page(self.tasks)
        self._discard_collection()
        self._place(anchor, work_area)
        self._update_date()
        self.tasks.reload()
        self.portrait.facing = facing
        self.react(Behavior.SURPRISED, "Hi there!")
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
        if not self.notes_page.save():
            return
        self.tasks.cancel_subpage()
        self._drag_offset = None
        self._resize_start = None
        self._closing = True
        self._animate(self._anchor, 0, 180)

    def _animate(self, target: QRect, opacity: float, duration: int):
        self.transition.stop()
        if self.saved_appearance.reduced_motion:
            self.setGeometry(target)
            self.setWindowOpacity(opacity)
            self._finish_transition()
            return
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
            self.reaction_timer.stop()
            self.reaction_fade.stop()
            self.reaction_text.clear()
            self.hide()
            self._apply_appearance(self.saved_appearance)
            self._closing = False
            self.dismissed.emit()

    def reject(self):
        if self.pages.currentWidget() is self.tasks:
            if not self.tasks.cancel_subpage():
                self.dismiss()
        else:
            self._navigate()

    def closeEvent(self, event):
        event.ignore()
        self.dismiss()
