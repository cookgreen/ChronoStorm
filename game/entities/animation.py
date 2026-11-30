"""Configurable SHP sequences; invalid ranges fall back to idle."""
from dataclasses import dataclass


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
