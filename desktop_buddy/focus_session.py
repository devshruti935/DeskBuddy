"""Focus session countdown independent of the dashboard's visibility."""

from math import ceil
from time import monotonic


class FocusSession:
    def __init__(self, minutes=25, clock=monotonic):
        self._clock = clock
        self.set_duration(minutes)

    def set_duration(self, minutes):
        if not isinstance(minutes, int) or not 1 <= minutes <= 180:
            raise ValueError("Choose a duration from 1 to 180 minutes.")
        if getattr(self, "state", "ready") in ("running", "paused"):
            return
        self.duration = minutes * 60
        self.reset()

    @property
    def seconds_left(self):
        remaining = self._deadline - self._clock() if self.state == "running" else self._remaining
        return max(0, ceil(remaining))

    def start(self):
        if self.state == "running":
            return
        if self.state == "complete":
            self.reset()
        self._deadline = self._clock() + self._remaining
        self.state = "running"

    def pause(self):
        if self.state != "running":
            return False
        self._remaining = max(0, self._deadline - self._clock())
        if self._remaining == 0:
            return self.tick()
        self.state = "paused"
        return False

    def reset(self):
        self._remaining = self.duration
        self._deadline = None
        self.state = "ready"

    def tick(self):
        """Return True exactly once when the deadline is reached."""
        if self.state == "running" and self.seconds_left == 0:
            self._remaining = 0
            self._deadline = None
            self.state = "complete"
            return True
        return False

    @property
    def display(self):
        minutes, seconds = divmod(self.seconds_left, 60)
        return f"{minutes:02d}:{seconds:02d}"
