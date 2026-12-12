from dataclasses import dataclass
from enum import Enum


class Behavior(Enum):
    IDLE = "idle"
    WALK = "walk"
    RUN = "run"
    JUMP = "jump"
    LOOK = "look"


@dataclass(frozen=True)
class Clip:
    frames: int
    fps: int
    loop: bool = True


CLIPS = {
    Behavior.IDLE: Clip(36, 18),
    Behavior.WALK: Clip(16, 24),
    Behavior.RUN: Clip(12, 30),
    Behavior.JUMP: Clip(18, 24, loop=False),
    Behavior.LOOK: Clip(26, 20, loop=False),
}

CELL = 144
PET_SIZE = 124
BUBBLE_SPACE = 42
WINDOW_WIDTH = 156
WINDOW_HEIGHT = BUBBLE_SPACE + PET_SIZE
