"""Frame-rate independent movement along a grid path."""
from collections import deque
from math import hypot, atan2, degrees, isfinite
from game.world.region_path import routed_path as find_path


class GridMovement:
    def __init__(self, x, y, speed=2.0):
        if not isfinite(speed) or speed <= 0:
            raise ValueError("speed must be positive")
        self.x, self.y = float(x), float(y)
        self.cell = (x, y)
        self.speed = speed
        self.path = deque()
        self.direction = (0, 0)
        self.footprint = (1,1)
        self.turn_rate = 0.0
        self.heading = 0.0
        self.blocked = False
        self.bridge_mode = "auto"  # legacy deck-capable route; explicit ground is opt-in

    def order(self, goal, cols, rows, blocked=(), *, can_step=None):
        # If between cells, finish the current segment before turning.
        moving_between = (self.x, self.y) != self.cell
        if moving_between and not self.path:
            return False
        start = self.path[0] if moving_between else self.cell
        route = find_path(start, goal, cols, rows, blocked, can_step=can_step)
        if route is None:
            return False
        self.path = deque(([start] if moving_between else []) + route)
        return True

    def update(self, dt, can_enter=None, *, revalidate=None):
        self.blocked = False
        if not isfinite(dt): return
        budget = max(0.0, dt) * self.speed
        while self.path and budget > 0:
            tx, ty = self.path[0]
            gate=can_enter if (self.x,self.y)==self.cell else revalidate
            if gate is not None and not gate(self.cell, (tx, ty)):
                # A newly occupied destination can invalidate even an in-flight edge.
                # Retreat along the reserved edge rather than crossing the obstruction.
                remaining=hypot(self.x-self.cell[0],self.y-self.cell[1])
                if remaining:
                    fraction=min(1.,budget/remaining)
                    self.x+=(self.cell[0]-self.x)*fraction
                    self.y+=(self.cell[1]-self.y)*fraction
                    if fraction==1.: self.x,self.y=map(float,self.cell)
                self.blocked = True
                break
            dx, dy = tx - self.x, ty - self.y
            if self.turn_rate and (self.x,self.y)==self.cell:
                wanted=degrees(atan2(dy,dx))%360
                delta=(wanted-self.heading+180)%360-180
                allowance=budget/self.speed*self.turn_rate
                if abs(delta)>allowance:
                    self.heading=(self.heading+max(-allowance,min(allowance,delta)))%360
                    break
                self.heading=wanted
                budget=max(0,budget-abs(delta)/self.turn_rate*self.speed)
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
