"""Dashboard palette presets and contrast-safe accents."""

import re
from string import Template
from dataclasses import asdict, dataclass

from PySide6.QtGui import QColor


PRESETS = {
    "Cream & Beige": (("#fff8ec", "#fffdf7", "#f7e7ce", "#4a3328", "#ab632c"),
                      ("#261f1c", "#342923", "#453527", "#fff1df", "#edb276")),
    "Lavender": (("#f3eeff", "#fdfaff", "#e8dff8", "#35284e", "#7852b4"),
                 ("#221c32", "#2e2540", "#403151", "#f5edff", "#bf9ef5")),
    "Midnight Dark": (("#eaf0fa", "#f6f9ff", "#dbe6f8", "#1d2e4c", "#315db1"),
                      ("#131a2a", "#1c2638", "#263650", "#e9f0ff", "#8bb1ff")),
    "Sage Green": (("#edf4e9", "#f9fcf6", "#dfeadb", "#263b2c", "#44724d"),
                   ("#1b271f", "#25352a", "#304538", "#eaf5e6", "#a2cb9c")),
    "Sky Blue": (("#eaf5fb", "#f8fcff", "#d9edf8", "#173b51", "#25749f"),
                 ("#142531", "#1c3241", "#294859", "#e8f6ff", "#83d2fa")),
    "Blush Pink": (("#fff0f3", "#fff9fa", "#f8e0e8", "#532d3d", "#a44769"),
                   ("#2b1d27", "#382733", "#4f3343", "#ffedf5", "#f4a3c0")),
}


@dataclass(frozen=True)
class Appearance:
    theme: str = "Cream & Beige"
    dark: bool = False
    accent: str = ""
    full_date: bool = True
    clock: bool = False
    reduced_motion: bool = False

    @classmethod
    def from_settings(cls, values: dict):
        defaults = asdict(cls())
        for key, value in defaults.items():
            if type(values.get(key)) is type(value):
                defaults[key] = values[key]
        if defaults["theme"] not in PRESETS:
            defaults["theme"] = cls().theme
        if not valid_accent(defaults["accent"]):
            defaults["accent"] = ""
        defaults["reduced_motion"] = False  # Removed from the appearance settings in 1.7.
        return cls(**defaults)


def valid_accent(value: str) -> bool:
    return value == "" or re.fullmatch(r"#[0-9a-fA-F]{6}", value) is not None


def mix(first: str, second: str, amount: float) -> str:
    a, b = QColor(first), QColor(second)
    return QColor(*(round(x + (y - x) * amount) for x, y in zip(a.getRgb()[:3], b.getRgb()[:3]))).name()


def contrast(first: str, second: str) -> float:
    def luminance(color):
        channels = QColor(color).getRgbF()[:3]
        return sum(weight * (value / 12.92 if value <= .04045 else ((value + .055) / 1.055) ** 2.4)
                   for weight, value in zip((.2126, .7152, .0722), channels))

    dark, bright = sorted((luminance(first), luminance(second)))
    return (bright + .05) / (dark + .05)


def palette(appearance: Appearance) -> dict[str, str]:
    bg, card, raised, text, accent = PRESETS[appearance.theme][appearance.dark]
    accent = appearance.accent or accent
    track = mix(raised, text, .16)
    focus = accent
    for step in range(1, 11):
        if min(contrast(focus, surface) for surface in (bg, card, raised, track)) >= 3:
            break
        focus = mix(accent, text, step / 10)
    hover = mix(card, focus, .16)
    muted = text
    for step in range(1, 5):
        candidate = mix(text, raised, step / 10)
        if min(contrast(candidate, surface) for surface in (bg, card, raised, hover)) >= 4.5:
            muted = candidate
    on_accent = max(("#ffffff", "#000000"), key=lambda color: contrast(accent, color))
    return dict(bg=bg, card=card, raised=raised, text=text, muted=muted, accent=accent, focus=focus,
                on_accent=on_accent, border=mix(raised, text, .26), hover=hover,
                track=track, portrait=mix(raised, focus, .26),
                error="#ffb4a7" if appearance.dark else "#922e29")


DASHBOARD_STYLE = Template("""
            QFrame#panel { background: $bg; border: 1px solid $border; border-radius: 24px; }
            QFrame#dateCard { background: $raised; border: 1px solid $border; border-radius: 16px; }
            QFrame#taskCard { background: $card; border: 1px solid $border; border-radius: 14px; }
            QLabel { color: $text; background: transparent; font-family: 'Segoe UI'; }
            QLabel#brand { font-size: 16px; font-weight: 700; }
            QLabel#day { font-size: 24px; font-weight: 700; }
            QLabel#date, QLabel#taskStatus, QLabel#taskEmpty { color: $muted; font-size: 13px; }
            QLabel#taskHeading { font-size: 15px; font-weight: 700; }
            QLabel#taskSection { font-size: 13px; font-weight: 700; padding: 4px 0 1px; }
            QLabel#taskTitle, QLabel#completedTitle { font-size: 13px; }
            QLabel#completedTitle { color: $muted; text-decoration: line-through; }
            QLabel#taskError { color: $error; font-size: 12px; }
            QLabel#reactionText { color: $muted; font-size: 12px; font-weight: 700;
                                 background: $bg; border-radius: 8px; padding: 2px 7px; }
            QPushButton#dashboardClose { background: $raised; border: 1px solid $raised; border-radius: 15px;
                          color: $text; font: 21px 'Segoe UI'; }
            QPushButton#dashboardClose:hover { background: $hover; border-color: $hover; }
            QPushButton#dashboardClose:focus { border-color: $focus; }
            QPushButton#settingsButton { background: $raised; border: 1px solid $border;
                          border-radius: 12px; color: $text; padding: 4px 9px; font: 600 12px 'Segoe UI'; }
            QPushButton#settingsButton:hover { background: $hover; }
            QPushButton#settingsButton:focus { border-color: $focus; }
            QPushButton#focusButton { color: $on_accent; background: $accent;
                          border: 1px solid $focus; border-radius: 11px;
                          padding: 5px 10px; font: 700 14px 'Segoe UI'; }
            QPushButton#focusButton:hover { color: $text; background: $hover; }
            QPushButton#focusButton:focus { border: 2px solid $text; padding: 4px 9px; }
            QPushButton#reminderDay { color: $text; background: $bg; border: 1px solid $border;
                      border-radius: 7px; padding: 5px 7px; font: 600 12px 'Segoe UI'; }
            QPushButton#reminderDay:hover { background: $hover; }
            QPushButton#reminderDay:focus { border-color: $focus; }
            QLabel#reminderTime { color: $muted; font-size: 11px; font-weight: 600; }
            QDateTimeEdit, QDateEdit { color: $text; background: $card; border: 1px solid $border;
                            border-radius: 8px; padding: 7px; }
            QDateTimeEdit:focus, QDateEdit:focus { border-color: $focus; }
            QDialog#reminderNotice { background: $bg; }
            QListWidget { color: $text; background: $card; border: 1px solid $border;
                          border-radius: 8px; font: 13px 'Segoe UI'; padding: 6px; }
            QLabel#focusCountdown { font-family: 'Segoe UI'; font-size: 40px; font-weight: 700; }
            QSpinBox { color: $text; background: $card; border: 1px solid $border;
                       border-radius: 7px; padding: 5px; }
            QSpinBox:focus { border-color: $focus; }
            QSpinBox:disabled, QPushButton#taskCancel:disabled { color: $muted; background: $raised; }
            QLineEdit, QPlainTextEdit { color: $text; background: $card; border: 1px solid $border;
                        border-radius: 8px; padding: 7px 9px; font: 13px 'Segoe UI'; }
            QLineEdit:focus, QPlainTextEdit:focus { border-color: $focus; }
            QPushButton#taskSave, QPushButton#taskCancel { color: $on_accent; background: $accent;
                        border: 1px solid $focus; border-radius: 8px; padding: 7px 12px;
                        font: 600 13px 'Segoe UI'; }
            QPushButton#taskCancel { color: $text; background: $bg; border-color: $border; }
            QPushButton#taskSave:hover, QPushButton#taskCancel:hover { color: $text; background: $hover; }
            QPushButton#taskSave:focus, QPushButton#taskCancel:focus { border-color: $focus; }
            QPushButton#taskDelete { color: $error; background: $card; border: 1px solid $error;
                        border-radius: 8px; padding: 7px 12px; font: 600 13px 'Segoe UI'; }
            QPushButton#taskDelete:hover { background: $raised; }
            QPushButton#taskDelete:focus { border: 2px solid $error; padding: 6px 11px; }
            QProgressBar { border: 0; border-radius: 3px; background: $track; }
            QProgressBar::chunk { border-radius: 3px; background: $focus; }
            QScrollArea#taskScroll, QWidget#taskList { background: transparent; }
            QPushButton#noteCard { background: $raised; border: 1px solid $border; border-radius: 10px; text-align: left; }
            QPushButton#noteCard:hover { background: $hover; border-color: $focus; }
            QPushButton#noteCard:focus { border: 2px solid $focus; }
            QLabel#noteCardTitle { color: $text; font: 600 14px 'Segoe UI'; }
            QLabel#noteCardPreview { color: $muted; font: 12px 'Segoe UI'; }
            QFrame#taskRow { background: $raised; border: 1px solid $border; border-radius: 8px; }
            QFrame#characterCard { background: $raised; border: 1px solid $border; border-radius: 8px; }
            QFrame#characterCard[current=true] { background: $raised; border: 2px solid $focus; }
            QCheckBox, QRadioButton { color: $text; font: 13px 'Segoe UI'; }
            QCheckBox:disabled { color: $muted; }
            QRadioButton { font-weight: 700; }
            QPushButton#taskSave:disabled { background: $raised; border-color: $border; color: $muted; }
            QToolButton { color: $muted; border: 1px solid transparent; border-radius: 6px;
                          min-width: 24px; min-height: 22px; font: 17px 'Segoe UI'; }
            QToolButton:hover { background: $hover; }
            QToolButton:focus { border-color: $focus; }
            QToolButton::menu-indicator { image: none; }
        
            QLabel#headerStats { color: $text; font-size: 13px; font-weight: 600; }
            QLabel#clock { color: $text; font: 600 15px 'Segoe UI'; }
            QComboBox { color: $text; background: $card; border: 1px solid $border; border-radius: 7px; padding: 5px; }
            QComboBox:focus { border-color: $focus; }
            QComboBox QAbstractItemView, QMenu, QMessageBox { color: $text; background: $card; }
            QComboBox QAbstractItemView::item:selected, QMenu::item:selected { color: $text; background: $hover; }
            QSlider::groove:horizontal { height: 6px; border-radius: 3px;
                background: qlineargradient(x1: 0, y1: 0, x2: 1, y2: 0,
                    stop: 0 #c04040, stop: 0.17 #c0c040, stop: 0.33 #40c040,
                    stop: 0.5 #40c0c0, stop: 0.67 #4040c0, stop: 0.83 #c040c0, stop: 1 #c04040); }
            QSlider::handle:horizontal { width: 12px; background: $card; border: 2px solid $focus;
                                        margin: -4px 0; border-radius: 7px; }
            QToolTip { color: $text; background: $card; border: 1px solid $border; }

""")
