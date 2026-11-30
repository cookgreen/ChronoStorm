"""Adapter between the pure economy and the world/asset factories."""
from game.world.economy import House, can_place, footprint, mine
from game.world.formation import occupied_cells


class BaseController:
    def __init__(self, world, specs, factory, create_unit, country='', credits=10000):
        self.world = world
        self.specs = specs
        self.factory = factory
        self.create_unit = create_unit
        self.houses = {}
        self.ore = {}
        self.message = ''
        self.placing = False
        self.transport = None
        self.stock_options = False
        self.registry = None
        self.player = self.house(world.player_owner,country,credits)
        self.sync()

    def house(self, owner, country='', credits=10000):
        key = owner.casefold()
        if key not in self.houses:
            self.houses[key] = House(owner,credits,country)
        return self.houses[key]

    def sync(self):
        for house in self.houses.values():
            house.buildings.clear()
        for b in self.world.buildings:
            if (getattr(b,'build_spec',None) is not None and getattr(b,'health',1)>0
                    and not getattr(b,'is_constructing',False)):
                self.house(b.owner).buildings.append(b)
        for house in self.houses.values():
            powered = house.powered
            for building in house.buildings:
                building.house_powered = powered

    def enqueue(self, identifier):
        spec = self.specs.get(identifier.casefold())
        if spec is None:
            self.message = 'Missing type: '+identifier
            return False
        self.sync()
        reason = self.player.enqueue(spec)
        self.message = reason or 'Queued: '+identifier
        return not reason

    def cancel(self, category):
        if self.player.cancel(category):
            self.message = 'Cancelled; refunded'
            if category == 'building':
                self.placing = False

    @property
    def player_credits(self):
        return self.player.credits

    @property
    def has_power(self):
        return self.player.powered

    @property
    def has_radar_building(self):
        return any(b.build_spec.id.casefold() in ('naradr','gaairc','napsis','radar')
                   for b in self.player.buildings)

    @property
    def has_radar(self):
        return self.has_power and self.has_radar_building

    def options(self):
        if self.stock_options:
            from game.world.stock_scenario import PROFILES
            profile=PROFILES.get(self.player.name)
            if profile:
                return [self.specs.get(profile[k].casefold()) for k in ('power','barracks','refinery','infantry','factory','tank','harvester','radar')]
        country = (self.player.country or self.player.name).casefold()
        available = [s for s in self.specs.values()
                     if s.tech_level >= 0 and s.tech_level <= self.player.tech_level
                     and (not s.owners or country in {o.casefold() for o in s.owners})]
        groups = [
            [s for s in available if s.category == 'building' and s.power > 0],
            [s for s in available if s.category == 'building' and s.factory.casefold() == 'infantrytype'],
            [s for s in available if s.category == 'building' and s.refinery],
            [s for s in available if s.category == 'infantry'],
        ]
        if self.stock_options:
            groups.extend([[s for s in available if s.category=='building' and s.factory.casefold()=='unittype'],
                           [s for s in available if s.category=='vehicle' and s.id.casefold() in ('htnk','mtnk')],
                           [s for s in available if s.category=='vehicle' and s.id.casefold() in ('harv','cmin')],
                           [s for s in available if s.id.casefold() in ('naradr','gaairc','napsis')]])
        preferred = ('napowr','gapowr','nahand','gapile','narefn','garefn','e2','e1','naweap','gaweap','htnk','mtnk','harv','cmin','naradr','gaairc')
        return [min(group,key=lambda s:(not self.player.meets(s),
                   preferred.index(s.id.casefold()) if s.id.casefold() in preferred else 99,
                   s.cost,s.id)) if group else None for group in groups]

    def occupied(self):
        return set().union(*(occupied_cells(u.movement) for u in self.world.units if u.health > 0))

    def valid_placement(self, cell, house=None):
        house = self.player if house is None else house
        spec = house.ready_building()
        if spec is None:
            return False
        own = set().union(*(footprint((b.grid_x,b.grid_y),b.build_spec.foundation)
                           for b in house.buildings))
        m = self.world.map
        return can_place(cell,spec,m.contains,self.world.blocked_cells(),
                         self.occupied(),self.ore,own,m.height_at)

    def place(self, cell, house=None):
        house = self.player if house is None else house
        self.sync()
        if not self.valid_placement(cell,house):
            if house is self.player:
                self.message = 'Invalid placement'
            return False
        def complete(spec):
            try:
                building = self.factory.create(spec.id,*cell,house.name)
            except (KeyError,FileNotFoundError,ValueError,NotImplementedError) as exc:
                self.message='Build art failed: '+str(exc)
                return False
            if hasattr(building,'start_buildup'):
                building.start_buildup()
            self.world.add_building(building)
            return True
        if house.place(complete):
            if house is self.player:
                self.placing = False
                self.message = 'Building placed'
            self.sync()
            return True
        return False

    def spawn(self, house, spec):
        blocked = self.world.blocked_cells() | self.occupied()
        for b in house.buildings:
            if b.build_spec.factory.casefold() != ('unittype' if spec.category=='vehicle' else 'infantrytype'):
                continue
            cells = footprint((b.grid_x,b.grid_y),b.build_spec.foundation)
            adjacent = {(x+dx,y+dy) for x,y in cells
                        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))}-cells
            for cell in sorted(adjacent):
                if cell in blocked or not self.world.map.contains(cell):
                    continue
                try:
                    unit = self.create_unit(spec.id,*cell)
                except (KeyError,FileNotFoundError,ValueError,NotImplementedError) as exc:
                    self.message = 'Spawn failed: '+str(exc)
                    return False
                unit.owner = house.name
                size=getattr(unit.movement,'footprint',(1,1))
                used=footprint(cell,size)
                if used&blocked or not all(self.world.map.contains(c) for c in used):
                    continue
                self.world.add_unit(unit)
                return True
        return False

    def update(self, dt):
        self.sync()
        for house in self.houses.values():
            if self.transport is None:
                mine(house,self.ore,dt)
            house.update(dt,lambda spec: self.spawn(house,spec))
        if self.transport is not None:
            self.transport.update(dt)
