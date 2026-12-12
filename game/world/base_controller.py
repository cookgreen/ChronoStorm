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
        self.action_mode = None
        self.rally_factory = None
        self.rally_points = {}
        self.repairs = {}
        self.transport = None
        self.pending_harvesters = {}
        self.harvester_retry = 0.0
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
            if self.stock_options and self.registry is not None:
                from game.world.production import ProductionPolicy
                policy_key = (id(self.registry.rules),house.country or house.name)
                if getattr(house,'_production_policy_key',None) != policy_key:
                    house.production_policy=ProductionPolicy.from_rules(self.registry.rules,policy_key[1])
                    house._production_policy_key=policy_key
            powered = house.powered
            for building in house.buildings:
                building.house_powered = powered
                if hasattr(building,'producing'):
                    category={'buildingtype':'building','infantrytype':'infantry','unittype':'vehicle'}.get(building.build_spec.factory.casefold())
                    q=house.queues.get(category,())
                    building.producing=bool(q and q[0].progress<1 and not q[0].paused and (q[0].stage is None and powered or q[0].stage is not None and q[0].status=='producing'))

    def own_building(self, building, operational=False):
        return (building is not None
                and any(b is building for b in self.world.buildings)
                and building.health > 0
                and building.owner.casefold() == self.player.name.casefold()
                and getattr(building, 'build_spec', None) is not None
                and (not operational or not getattr(building, 'is_constructing', False)))

    def building_at(self, pos):
        ordered = sorted(self.world.buildings, key=self.world.draw_depth, reverse=True)
        # A visible enemy building in front must not be clicked through.
        return next((b for b in ordered if b.health > 0
                     and (self.world.visibility is None or self.world.visibility.sees(b))
                     and b.hit_test(pos, self.world.map)), None)

    def set_action(self, mode):
        self.placing = False
        self.rally_factory = None
        self.action_mode = None if self.action_mode == mode else mode
        self.message = {
            'repair': 'Repair: click own building',
            'sell': 'Sell: click own building',
            'rally': 'Rally: click own factory',
            None: 'Action cancelled',
        }[self.action_mode]

    def cancel_action(self):
        self.action_mode = None
        self.rally_factory = None
        self.placing = False

    def sell(self, building):
        if not self.own_building(building, operational=True):
            return False
        refund = max(0, building.build_spec.cost // 2)
        self.player.credits += refund
        self.repairs.pop(id(building), None)
        self.rally_points.pop(id(building), None)
        building.health = 0
        self.world.buildings[:] = [b for b in self.world.buildings if b is not building]
        for unit in self.world.units:
            if unit.attack_target is building:
                unit.attack_target = None
                unit.stop()
        self.sync()
        self.message = 'Sold: +' + str(refund)
        return True

    def toggle_repair(self, building):
        if not self.own_building(building, operational=True):
            return False
        key = id(building)
        if key in self.repairs:
            del self.repairs[key]
            self.message = 'Repair stopped'
            return True
        if building.health >= building.max_health:
            return False
        self.repairs[key] = (building, 0.0)
        self.message = 'Repair started'
        return True

    def update_repairs(self, dt):
        # Prototype: restore up to 10% max HP per second, at approximately
        # 20% of the original price for a complete repair. No negative credits.
        for key, (b, elapsed) in list(self.repairs.items()):
            if not self.own_building(b, operational=True) or b.health >= b.max_health:
                self.repairs.pop(key, None)
                continue
            elapsed += max(0, dt)
            ticks = int(elapsed + 1e-9)
            self.repairs[key] = (b, max(0, elapsed - ticks))
            if not ticks:
                continue
            price = max(1, b.build_spec.cost)
            maximum = max(1, int(b.max_health))
            hp = min(int(b.max_health - b.health), max(1, maximum // 10) * ticks,
                     self.player.credits * maximum * 5 // price)
            if hp > 0:
                cost = (hp * price + maximum * 5 - 1) // (maximum * 5)
                self.player.credits -= cost
                b.health += hp
            if b.health >= b.max_health:
                self.repairs.pop(key, None)

    def set_rally(self, building, cell):
        if (not self.own_building(building, operational=True)
                or building.build_spec.factory.casefold() not in ('infantrytype', 'unittype')
                or not self.world.map.contains(cell) or cell in self.world.blocked_cells()):
            return False
        self.rally_points[id(building)] = (building, cell)
        self.message = 'Rally point set'
        return True

    def action_at(self, pos):
        mode = self.action_mode
        if mode == 'rally_target':
            if self.set_rally(self.rally_factory, self.world.map.screen_to_grid(*pos)):
                self.cancel_action()
                return True
            self.message = 'Invalid rally point'
            return False
        b = self.building_at(pos)
        if mode == 'rally':
            if (self.own_building(b, operational=True)
                    and b.build_spec.factory.casefold() in ('infantrytype', 'unittype')):
                self.rally_factory = b
                self.action_mode = 'rally_target'
                self.message = 'Rally: click destination'
                return True
        elif mode == 'repair' and self.toggle_repair(b):
            return True
        elif mode == 'sell' and self.sell(b):
            return True
        self.message = 'Invalid building for ' + str(mode)
        return False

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
        available = [s for s in self.specs.values()
                     if s.tech_level >= 0 and s.tech_level <= self.player.tech_level
                     and self.player.country_allows(s)]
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
            if spec.refinery and self.stock_options:
                self.pending_harvesters[id(building)]=(house,building)
            return True
        if house.place(complete):
            if house is self.player:
                self.placing = False
                self.message = 'Building placed'
            self.sync()
            return True
        return False

    def spawn_refinery_harvester(self, house, building):
        """Try a legal footprint adjacent to the completed refinery."""
        from game.world.stock_scenario import PROFILES
        from game.world.stock_setup import faction_of
        profile=PROFILES.get(faction_of(house.name))
        if not profile: return False
        origin=(building.grid_x,building.grid_y)
        try:
            unit=self.create_unit(profile['harvester'],*origin)
            unit.owner=house.name
            cells=footprint(origin,building.build_spec.foundation)
            w,h=unit.movement.footprint
            blocked=self.world.blocked_cells(unit)|self.occupied()
            m=self.world.map
            adjacent={(x+ox,y+oy) for x,y in cells for ox,oy in ((1,0),(-1,0),(0,1),(0,-1))}-cells
            candidates={(x-dx,y-dy) for x,y in adjacent for dx in range(w) for dy in range(h)}
            # Prefer the southern frontage, but accept any unblocked adjoining footprint.
            for cell in sorted(candidates,key=lambda c:(-sum(c),c)):
                used=footprint(cell,(w,h))
                if used&blocked or not all(m.contains(c) for c in used): continue
                if len({m.height_at(*c) for c in used})!=1: continue
                unit=self.create_unit(profile['harvester'],*cell)
                unit.owner=house.name
                self.world.add_unit(unit)
                print(f'Refinery harvester spawned: {house.name} {profile["harvester"]} at {cell}')
                if house is self.player: self.message='Refinery harvester ready'
                return True
        except (KeyError,FileNotFoundError,ValueError,NotImplementedError) as exc:
            if house is self.player: self.message='Refinery harvester art failed: '+str(exc)
            print('Refinery harvester art failed: '+str(exc))
            return False
        if house is self.player: self.message='Refinery exit blocked; retrying'
        return False

    def update_refinery_harvesters(self, dt):
        self.harvester_retry-=max(0,dt)
        if self.harvester_retry>0: return
        self.harvester_retry=.75
        live={id(b) for b in self.world.buildings if b.health>0}
        for key,(house,b) in list(self.pending_harvesters.items()):
            if key not in live:
                del self.pending_harvesters[key]
            elif not getattr(b,'is_constructing',False) and self.spawn_refinery_harvester(house,b):
                del self.pending_harvesters[key]

    def spawn(self, house, spec):
        for b in house.buildings:
            if b.build_spec.factory.casefold() != ('unittype' if spec.category=='vehicle' else 'infantrytype'):
                continue
            origin=(b.grid_x,b.grid_y)
            try:
                probe=self.create_unit(spec.id,*origin)
                size=getattr(probe.movement,'footprint',(1,1))
                blocked=self.world.blocked_cells(probe)|self.occupied()
                cells=footprint(origin,b.build_spec.foundation)
                adjacent={(x+dx,y+dy) for x,y in cells
                          for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))}-cells
                candidates={(x-dx,y-dy) for x,y in adjacent
                            for dx in range(size[0]) for dy in range(size[1])}
                for cell in sorted(candidates,key=lambda c:(-sum(c),c)):
                    used=footprint(cell,size)
                    if used&blocked or not all(self.world.map.contains(c) for c in used):
                        continue
                    if len({self.world.map.height_at(*c) for c in used})!=1:
                        continue
                    unit=self.create_unit(spec.id,*cell)
                    unit.owner=house.name
                    self.world.add_unit(unit)
                    rally=self.rally_points.get(id(b))
                    if rally and rally[0] is b and getattr(unit,'kind','')!='HARVESTER':
                        unit.move_to(rally[1],self.world.map,
                                     self.world.blocked_cells(unit)|self.world.occupied_by_others(unit))
                    if house is self.player: self.message='Produced: '+spec.id
                    return True
            except (KeyError,FileNotFoundError,ValueError,NotImplementedError) as exc:
                if house is self.player: self.message='Spawn failed: '+str(exc)
                return False
        if house is self.player: self.message='Production exit blocked: '+spec.id
        return False

    def update(self, dt):
        self.sync()
        self.update_repairs(dt)
        self.update_refinery_harvesters(dt)
        self.rally_points = {k: (b, c) for k, (b, c) in self.rally_points.items()
                             if self.own_building(b, operational=True)}
        for house in self.houses.values():
            if house.name.casefold() not in ('neutral','special',''):
                for building in house.buildings:
                    amount=getattr(building,'cash_amount',0)
                    if amount and dt>0:
                        building.cash_elapsed=getattr(building,'cash_elapsed',0.)+dt
                        ticks=int(building.cash_elapsed/building.cash_delay)
                        building.cash_elapsed-=ticks*building.cash_delay
                        house.credits+=ticks*amount
            if self.transport is None:
                mine(house,self.ore,dt)
            house.update(dt,lambda spec: self.spawn(house,spec))
        if self.transport is not None:
            self.transport.update(dt)
