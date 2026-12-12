"""Load horizontal PNG strips, falling back to baked original artwork."""

import logging
from pathlib import Path

from PySide6.QtCore import QRect
from PySide6.QtGui import QPixmap

from .behaviors import CELL, CLIPS, Behavior
from .placeholder import paint_frame


class Sprites:
    def __init__(self, directory: Path):
        self._frames = {}
        self.is_custom = True
        for behavior, clip in CLIPS.items():
            path = directory / f"{behavior.value}.png"
            sheet = QPixmap(str(path))
            if sheet.size().toTuple() == (CELL * clip.frames, CELL):
                frames = [sheet.copy(QRect(i * CELL, 0, CELL, CELL)) for i in range(clip.frames)]
            else:
                if path.exists():
                    logging.warning("Invalid sprite strip %s (expected %d × %d)", path, CELL * clip.frames, CELL)
                self.is_custom = False
                frames = [paint_frame(behavior, i, clip) for i in range(clip.frames)]
            self._frames[behavior] = frames

    def frame(self, behavior: Behavior, elapsed: int) -> QPixmap:
        clip = CLIPS[behavior]
        index = elapsed * clip.fps // 1000
        index = index % clip.frames if clip.loop else min(index, clip.frames - 1)
        return self._frames[behavior][index]
