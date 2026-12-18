"""Load horizontal PNG strips, falling back to baked original artwork."""

import logging
from pathlib import Path

from PySide6.QtCore import QRect
from PySide6.QtGui import QImageReader, QPixmap

from .behaviors import CELL, CLIPS, Behavior
from .placeholder import paint_frame


OPTIONAL_CLIPS = {
    Behavior.SURPRISED: Behavior.JUMP,
    Behavior.HAPPY: Behavior.JUMP,
    Behavior.CELEBRATE: Behavior.JUMP,
}

CHARACTER_CLIPS = {
    Behavior.IDLE: "idle",
    Behavior.WALK: "walking",
    Behavior.RUN: "running",
    Behavior.JUMP: "jumping",
    Behavior.HAPPY: "happy",
}

CHARACTER_FALLBACKS = {
    Behavior.SURPRISED: Behavior.JUMP,
    Behavior.CELEBRATE: Behavior.HAPPY,
}


def character_strip(directory: Path, behavior: Behavior) -> Path:
    return directory / CHARACTER_CLIPS.get(behavior, behavior.value) / "strip.png"


def valid_character_pack(directory: Path) -> bool:
    return all(
        valid_strip_size(QImageReader(str(character_strip(directory, behavior))).size().toTuple(), CLIPS[behavior].frames)
        for behavior in CHARACTER_CLIPS
    )


def valid_strip_size(size: tuple[int, int], frames: int) -> bool:
    width, height = size
    return height in (CELL, CELL * 2) and width == height * frames


class Sprites:
    def __init__(self, directory: Path | None, *, character_pack: bool = False):
        self._frames = {}
        if character_pack and directory is not None:
            self.is_custom = False
            self._load_character(directory)
            return
        self.is_custom = True
        for behavior, clip in CLIPS.items():
            path = directory / f"{behavior.value}.png" if directory is not None else None
            sheet = QPixmap(str(path)) if path is not None else QPixmap()
            if sheet.size().toTuple() == (CELL * clip.frames, CELL):
                frames = [sheet.copy(QRect(i * CELL, 0, CELL, CELL)) for i in range(clip.frames)]
            else:
                if path is not None and path.exists():
                    logging.warning("Invalid sprite strip %s (expected %d × %d)", path, CELL * clip.frames, CELL)
                if behavior not in OPTIONAL_CLIPS:
                    self.is_custom = False
                if self.is_custom and behavior in OPTIONAL_CLIPS:
                    source = self._frames[OPTIONAL_CLIPS[behavior]]
                    frames = [source[i * len(source) // clip.frames] for i in range(clip.frames)]
                else:
                    frames = [paint_frame(behavior, i, clip) for i in range(clip.frames)]
            self._frames[behavior] = frames

    def _load_character(self, directory: Path):
        for behavior in (*CHARACTER_CLIPS, *CHARACTER_FALLBACKS):
            clip = CLIPS[behavior]
            path = character_strip(directory, behavior)
            sheet = QPixmap(str(path))
            if valid_strip_size(sheet.size().toTuple(), clip.frames):
                cell = sheet.height()
                frames = [sheet.copy(QRect(index * cell, 0, cell, cell)) for index in range(clip.frames)]
            elif behavior in CHARACTER_FALLBACKS:
                source = self._frames[CHARACTER_FALLBACKS[behavior]]
                frames = [source[index * len(source) // clip.frames] for index in range(clip.frames)]
            else:
                raise ValueError(f"Invalid animation: {path}")
            self._frames[behavior] = frames

    def frame(self, behavior: Behavior, elapsed: int) -> QPixmap:
        clip = CLIPS[behavior]
        index = elapsed * clip.fps // 1000
        index = index % clip.frames if clip.loop else min(index, clip.frames - 1)
        return self._frames[behavior][index]
