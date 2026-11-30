"""Pure-Python construction, production and finite resource economy."""
from dataclasses import dataclass, field
from collections import deque
from math import isfinite


@dataclass(frozen=True)
class BuildSpec:
    id: str
    category: str
    cost: int
    duration: float
    foundation: tuple = (1, 1)
    power: int = 0
    factory: str = ''
    prerequisites: tuple = ()
    tech_level: int = 1
    owners: tuple = ()
    refinery: bool = False
    name: str = ''


@dataclass
class Job:
    spec: BuildSpec
    elapsed: float = 0.0

    @property
    def progress(self):
        return min(1.0, self.elapsed / self.spec.duration)


@dataclass
class House:
    name: str
    credits: int = 10000
    country: str = ''
    tech_level: int = 10
    buildings: list = field(default_factory=list)
    queues: dict = field(default_factory=lambda: {'building': deque(), 'infantry': deque(), 'vehicle': deque()})
    mining_time: float = 0.0
    prerequisite_groups: dict = field(default_factory=dict)

    @property
    def power_output(self):
        return sum(max(0, b.build_spec.power) for b in self.buildings)

    @property
    def power_drain(self):
        return sum(max(0, -b.build_spec.power) for b in self.buildings)

    @property
    def powered(self):
        return self.power_output >= self.power_drain

    def has_factory(self, category):
        kind = {'building': 'buildingtype', 'infantry': 'infantrytype', 'vehicle': 'unittype'}.get(category)
        return any(b.build_spec.factory.casefold() == kind for b in self.buildings)

    def meets(self, spec):
        ids = {b.build_spec.id.casefold() for b in self.buildings}
        tags = {b.build_spec.factory.casefold() for b in self.buildings}
        aliases = {'barracks': 'infantrytype', 'factory': 'unittype'}
        for req in spec.prerequisites:
            key = req.casefold()
            if key in ids or ids.intersection(self.prerequisite_groups.get(key,())):
                continue
            if key == 'power' and self.power_output > 0:
                continue
            if key in ('refinery','proc') and any(b.build_spec.refinery for b in self.buildings):
                continue
            if aliases.get(key, key) in tags and key:
                continue
            return False
        return True

    def eligibility(self, spec):
        if spec.category not in self.queues:
            return 'Unsupported category'
        if spec.cost < 0 or not isfinite(spec.duration) or spec.duration <= 0:
            return 'Invalid build definition'
        if spec.tech_level < 0 or spec.tech_level > self.tech_level:
            return 'Tech level'
        if spec.owners and (self.country or self.name).casefold() not in {x.casefold() for x in spec.owners}:
            return 'Country restriction'
        if not self.has_factory(spec.category):
            return 'Missing factory'
        if not self.meets(spec):
            return 'Missing prerequisite'
        if len(self.queues[spec.category]) >= 5:
            return 'Queue full'
        if self.credits < spec.cost:
            return 'Insufficient credits'
        return ''

    def enqueue(self, spec):
        reason = self.eligibility(spec)
        if reason:
            return reason
        self.credits -= spec.cost
        self.queues[spec.category].append(Job(spec))
        return ''

    def cancel(self, category):
        queue = self.queues.get(category)
        if not queue:
            return False
        job = queue.pop()
        self.credits += job.spec.cost
        return True

    def update(self, dt, complete):
        for category, queue in self.queues.items():
            if not queue or not self.has_factory(category):
                continue
            job = queue[0]
            if not self.meets(job.spec):
                continue
            job.elapsed = min(job.spec.duration, job.elapsed + max(0, dt)*(1 if self.powered else .5))
            if job.progress >= 1 and category != 'building' and complete(job.spec):
                queue.popleft()

    def ready_building(self):
        q = self.queues['building']
        return q[0].spec if q and q[0].progress >= 1 else None

    def place(self, complete):
        spec = self.ready_building()
        if spec is None or not self.has_factory('building') or not self.meets(spec):
            return False
        if not complete(spec):
            return False
        self.queues['building'].popleft()
        return True


def footprint(cell, foundation):
    x, y = cell
    w, h = foundation
    return {(x+dx, y+dy) for dx in range(w) for dy in range(h)}


def can_place(cell, spec, contains, blocked, occupied, ore, own_cells, height_at):
    cells = footprint(cell, spec.foundation)
    if not cells or not own_cells or any(not contains(c) for c in cells):
        return False
    if any(c in blocked or c in occupied or c in ore for c in cells):
        return False
    if len({height_at(*c) for c in cells}) != 1:
        return False
    return any(abs(x-a)+abs(y-b) <= 3 for x,y in cells for a,b in own_cells)


def mine(house, ore, dt):
    """Prototype: nearby refinery extracts finite ore directly, no harvester."""
    house.mining_time += max(0, dt)
    ticks = int(house.mining_time)
    house.mining_time -= ticks
    if not house.powered:
        return
    for _ in range(ticks):
        for b in house.buildings:
            if not b.build_spec.refinery:
                continue
            choices = [c for c,v in ore.items() if v > 0 and
                       abs(c[0]-b.grid_x)+abs(c[1]-b.grid_y) <= 7]
            if choices:
                cell = min(choices, key=lambda c:(abs(c[0]-b.grid_x)+abs(c[1]-b.grid_y),c))
                amount = min(50, ore[cell])
                ore[cell] -= amount
                house.credits += amount
                if ore[cell] == 0:
                    del ore[cell]
