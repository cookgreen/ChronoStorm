"""Configurable SHP sequences; invalid ranges fall back to idle."""
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Sequence:
    start: int = 0
    count: int = 1
    stride: int = 1
    fps: float = 10.0

    def valid(self, total):
        return (self.start >= 0 and self.count > 0 and self.stride >= 0
                and self.fps > 0
                and self.start + 7*self.stride + self.count <= total)

    def frame(self, direction, elapsed, total):
        if total <= 0:
            return 0
        direction %= 8
        if not self.valid(total):
            return direction % total
        return self.start + direction*self.stride + int(max(0, elapsed)*self.fps) % self.count



@dataclass(frozen=True)
class AnimationTrack:
    """Art.ini SHP track. Rate is frames per game minute (15 game ticks/sec)."""
    frames: tuple
    start: int = 0
    end: int | None = None
    loop_start: int | None = None
    loop_end: int | None = None
    loop_count: int = 0
    rate: float = 900.0
    offset_x: int = 0
    offset_y: int = 0
    z_adjust: int = 0
    y_sort: int = 0
    powered: bool = True
    powered_light: bool = False
    layer: str = "ground"
    role: str = "active"
    damaged: object = None

    def frame_index(self, elapsed, total=None):
        count = len(self.frames) if total is None else min(len(self.frames), total)
        if count <= 0:
            return None
        start = max(0, min(count - 1, self.start))
        end = count - 1 if self.end is None else max(start, min(count - 1, self.end))
        if not isfinite(self.rate) or self.rate <= 0:
            return start
        steps = max(0, int(max(0.0, elapsed) * self.rate / 60.0)) if isfinite(elapsed) else 0
        if self.loop_start is None or self.loop_end is None:
            return min(end, start + steps)

        loop_start = max(start, min(end, self.loop_start))
        loop_end = max(loop_start, min(end, self.loop_end))
        intro = loop_start - start
        if steps < intro:
            return start + steps
        cycle_length = loop_end - loop_start + 1
        cycle_steps = steps - intro
        if self.loop_count < 0:
            return loop_start + cycle_steps % cycle_length
        total_loop_steps = cycle_length * (self.loop_count + 1)
        if cycle_steps < total_loop_steps:
            return loop_start + cycle_steps % cycle_length
        # After finite loops, play the remaining outro instead of skipping it.
        return min(end, loop_end + 1 + cycle_steps - total_loop_steps)

    def image_at(self, elapsed):
        index = self.frame_index(elapsed)
        return None if index is None else self.frames[index]
