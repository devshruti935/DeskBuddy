from dataclasses import dataclass
from enum import Enum


class Behavior(Enum):
    IDLE = "idle"
    WALK = "walk"
    RUN = "run"
    JUMP = "jump"
    SURPRISED = "surprised"
    HAPPY = "happy"
    CELEBRATE = "celebrate"


@dataclass(frozen=True)
class Clip:
    frames: int
    fps: int
    loop: bool = True

    @property
    def duration_ms(self) -> int:
        return self.frames * 1000 // self.fps


CLIPS = {
    Behavior.IDLE: Clip(36, 18),
    Behavior.WALK: Clip(16, 24),
    Behavior.RUN: Clip(12, 30),
    Behavior.JUMP: Clip(18, 24, loop=False),
    Behavior.SURPRISED: Clip(18, 24, loop=False),
    Behavior.HAPPY: Clip(26, 24, loop=False),
    Behavior.CELEBRATE: Clip(48, 24, loop=False),
}

CELL = 144
PET_SIZE = 124
BUBBLE_SPACE = 42
WINDOW_WIDTH = 156
WINDOW_HEIGHT = BUBBLE_SPACE + PET_SIZE
