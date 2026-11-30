"""Frame-rate independent movement along a grid path."""
from collections import deque
from math import hypot
from game.world.pathfinding import find_path


class GridMovement:
    def __init__(self, x, y, speed=2.0):
        if speed <= 0:
            raise ValueError("speed must be positive")
        self.x, self.y = float(x), float(y)
        self.cell = (x, y)
        self.speed = speed
        self.path = deque()
        self.direction = (0, 0)

    def order(self, goal, cols, rows, blocked=()):
        # If between cells, finish the current segment before turning.
        moving_between = (self.x, self.y) != self.cell
        start = self.path[0] if moving_between else self.cell
        route = find_path(start, goal, cols, rows, blocked)
        if route is None:
            return False
        self.path = deque(([start] if moving_between else []) + route)
        return True

    def update(self, dt, can_enter=None):
        budget = max(0.0, dt) * self.speed
        while self.path and budget > 0:
            tx, ty = self.path[0]
            if ((self.x, self.y) == self.cell and can_enter is not None
                    and not can_enter(self.cell, (tx, ty))):
                break
            dx, dy = tx - self.x, ty - self.y
            distance = hypot(dx, dy)
            if distance:
                self.direction = (dx, dy)
            if distance <= budget + 1e-9:
                self.x, self.y = float(tx), float(ty)
                self.cell = self.path.popleft()
                budget = max(0.0, budget - distance)
            else:
                self.x += dx * budget / distance
                self.y += dy * budget / distance
                break
