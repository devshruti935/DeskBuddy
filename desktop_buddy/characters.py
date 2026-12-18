"""Discover companions defined by a configuration and transparent sprite strips."""

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QRect
from PySide6.QtGui import QImageReader, QPixmap

from .behaviors import CLIPS, Behavior
from .placeholder import paint_frame
from .sprites import Sprites, character_strip, valid_character_pack
from .task_store import RETIRED_CHARACTERS


@dataclass(frozen=True)
class Character:
    id: str
    name: str
    description: str
    directory: Path | None = None
    speed: float = 1.0
    speech: dict[Behavior, tuple[str, ...]] = field(default_factory=dict)

    def preview(self) -> QPixmap:
        if self.directory is None:
            return paint_frame(Behavior.IDLE, 0, CLIPS[Behavior.IDLE])
        reader = QImageReader(str(character_strip(self.directory, Behavior.IDLE)))
        cell = reader.size().height()
        reader.setClipRect(QRect(0, 0, cell, cell))
        return QPixmap.fromImage(reader.read())

    def load_sprites(self) -> Sprites:
        if self.directory is None:
            return Sprites(None)
        return Sprites(self.directory, character_pack=True)


DEFAULT_CHARACTER_ID = "miso"
FALLBACK_CHARACTER = Character(DEFAULT_CHARACTER_ID, "Miso", "A curious cat who treats every desk like a new neighborhood.")


def discover_characters(directory: Path) -> dict[str, Character]:
    collection = {}
    for config in sorted(directory.glob("*/config.json")):
        character_id = config.parent.name
        if character_id in RETIRED_CHARACTERS:
            continue
        try:
            data = json.loads(config.read_text(encoding="utf-8"))
            name, description = data["name"].strip(), data["description"].strip()
            speed = float(data.get("movement_speed", 1))
            if not name or not description or not 0.5 <= speed <= 1.5:
                raise ValueError("Invalid name, description, or movement speed")
            speech = {}
            for key, lines in data["speech"].items():
                if key in ("sleep", "sit", "look"):  # Ignore retired speech keys in older packs.
                    continue
                if not isinstance(lines, list) or not lines or not all(isinstance(line, str) and line.strip() for line in lines):
                    raise ValueError(f"Invalid speech lines for {key}")
                speech[Behavior(key)] = tuple(line.strip() for line in lines)
            if Behavior.IDLE not in speech or not valid_character_pack(config.parent):
                raise ValueError("Missing idle speech or required animation strips")
            collection[character_id] = Character(character_id, name, description, config.parent, speed, speech)
        except (OSError, ValueError, TypeError, AttributeError, KeyError):
            logging.warning("Skipping invalid character pack %s", config, exc_info=True)
    return collection
