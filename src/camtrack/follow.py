"""Decide how to move the camera to keep a target centred.

The camera moves in fixed steps, so this returns at most one direction per call.
A dead zone stops jitter; a settle delay makes the camera follow where the target
went rather than twitch at every frame; a cooldown paces the steps.
"""
from dataclasses import dataclass, field


@dataclass
class Follower:
    dead_zone: float = 0.18     # half-width of the centred box, in frame fractions
    settle: float = 0.8         # seconds the target must stay out before moving
    cooldown: float = 0.4       # seconds between steps
    _out_since: float | None = field(default=None, repr=False)
    _last_move: float = field(default=0.0, repr=False)

    def update(self, cx: float, cy: float, now: float) -> str | None:
        """cx, cy are the target centre in 0..1. Returns a direction or None."""
        dx, dy = cx - 0.5, cy - 0.5
        if abs(dx) <= self.dead_zone and abs(dy) <= self.dead_zone:
            self._out_since = None
            return None
        if self._out_since is None:
            self._out_since = now
        if now - self._out_since < self.settle or now - self._last_move < self.cooldown:
            return None
        self._last_move = now
        if abs(dx) >= abs(dy):
            return "right" if dx > 0 else "left"
        return "down" if dy > 0 else "up"

    def reset(self) -> None:
        self._out_since = None
