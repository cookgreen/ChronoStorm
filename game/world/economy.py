"""Pure-Python construction, production and finite resource economy."""
from dataclasses import dataclass, field
from collections import deque
from math import isfinite
from game.world.production import ProductionPolicy, STAGES, advance, refund_amount, operational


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
    required_houses: tuple = ()
    forbidden_houses: tuple = ()


@dataclass
class Job:
    spec: BuildSpec
    elapsed: float = 0.0
    stage: int | None = None
    price: int = 0
    paid: int = 0
    production_duration: float = 0.0
    paused: bool = False
    status: str = 'waiting'

    @property
    def progress(self):
        return self.stage/STAGES if self.stage is not None else min(1.0, self.elapsed / self.spec.duration)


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
    production_policy: ProductionPolicy | None = None

    @property
    def power_output(self):
        return sum(max(0, b.build_spec.power) for b in self.buildings if operational(b))

    @property
    def power_drain(self):
        return sum(max(0, -b.build_spec.power) for b in self.buildings if operational(b))

    @property
    def powered(self):
        return self.power_output >= self.power_drain

    def has_factory(self, category):
        kind = {'building': 'buildingtype', 'infantry': 'infantrytype', 'vehicle': 'unittype'}.get(category)
        return any(b.build_spec.factory.casefold() == kind for b in self.buildings if operational(b))

    def meets(self, spec):
        ids = {b.build_spec.id.casefold() for b in self.buildings if operational(b)}
        tags = {b.build_spec.factory.casefold() for b in self.buildings if operational(b)}
        aliases = {'barracks': 'infantrytype', 'factory': 'unittype'}
        for req in spec.prerequisites:
            key = req.casefold()
            if key in ids or ids.intersection(self.prerequisite_groups.get(key,())):
                continue
            if key == 'power' and self.power_output > 0:
                continue
            if key in ('refinery','proc') and any(b.build_spec.refinery for b in self.buildings if operational(b)):
                continue
            if aliases.get(key, key) in tags and key:
                continue
            return False
        return True

    def country_allows(self, spec):
        country = (self.country or self.name).casefold()
        return ((not spec.owners or country in {x.casefold() for x in spec.owners})
                and (not spec.required_houses or country in {x.casefold() for x in spec.required_houses})
                and country not in {x.casefold() for x in spec.forbidden_houses})

    def eligibility(self, spec):
        if spec.category not in self.queues:
            return 'Unsupported category'
        if spec.cost < 0 or not isfinite(spec.duration) or spec.duration <= 0:
            return 'Invalid build definition'
        if spec.tech_level < 0 or spec.tech_level > self.tech_level:
            return 'Tech level'
        if not self.country_allows(spec):
            return 'Country restriction'
        if not self.has_factory(spec.category):
            return 'Missing factory'
        if not self.meets(spec):
            return 'Missing prerequisite'
        policy = self.production_policy
        if len(self.queues[spec.category]) >= (policy.maximum_waiting+1 if policy else 5):
            return 'Queue full'
        if policy is None and self.credits < spec.cost:
            return 'Insufficient credits'
        return ''

    def enqueue(self, spec):
        reason = self.eligibility(spec)
        if reason:
            return reason
        if self.production_policy is not None:
            price, duration = self.production_policy.quote(spec)
            if not isfinite(duration) or duration <= 0:
                return 'Invalid build duration'
            self.queues[spec.category].append(Job(spec, stage=0, price=price,
                                                   production_duration=duration))
        else:
            self.credits -= spec.cost
            self.queues[spec.category].append(Job(spec))
        return ''

    def cancel(self, category):
        queue = self.queues.get(category)
        if not queue:
            return False
        job = queue.pop()
        self.credits += (refund_amount(job,self.production_policy)
                         if job.stage is not None else job.spec.cost)
        return True

    def toggle_pause(self, category):
        q = self.queues.get(category)
        if not q or q[0].stage is None or q[0].stage == STAGES:
            return False
        q[0].paused = not q[0].paused
        q[0].status = 'paused' if q[0].paused else 'waiting'
        return True

    def update(self, dt, complete):
        if not isfinite(dt) or dt < 0:
            return
        for category, queue in self.queues.items():
            if not queue:
                continue
            job = queue[0]
            if not self.has_factory(category):
                job.status = 'no factory'
                continue
            if not self.meets(job.spec):
                job.status = 'prerequisite'
                continue
            if job.stage is not None:
                advance(job, self, dt)
            else:
                job.elapsed = min(job.spec.duration, job.elapsed + max(0, dt)*(1 if self.powered else .5))
            if job.progress >= 1 and category != 'building':
                if complete(job.spec):
                    queue.popleft()
                else:
                    job.status = 'exit blocked'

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
    if not isfinite(dt) or dt <= 0:
        return
    house.mining_time += dt
    ticks = int(house.mining_time)
    house.mining_time -= ticks
    refineries = [b for b in house.buildings if operational(b) and b.build_spec.refinery]
    if not house.powered or not ore or not refineries:
        return
    for _ in range(ticks):
        worked = False
        for b in refineries:
            choices = [c for c,v in ore.items() if v > 0 and
                       abs(c[0]-b.grid_x)+abs(c[1]-b.grid_y) <= 7]
            if choices:
                cell = min(choices, key=lambda c:(abs(c[0]-b.grid_x)+abs(c[1]-b.grid_y),c))
                amount = min(50, ore[cell])
                ore[cell] -= amount
                house.credits += amount
                worked = True
                if ore[cell] == 0:
                    del ore[cell]
        if not worked or not ore:
            break
