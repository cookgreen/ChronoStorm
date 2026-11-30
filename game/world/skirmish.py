"""Asset-independent skirmish rules and opponent controller."""
from types import SimpleNamespace
from game.world.economy import BuildSpec, footprint
from game.world.combat import hostile, distance, available_weapons


def scenario_specs(extended=False):
    specs = [
        BuildSpec('YARD','building',0,1,(3,3),factory='BuildingType',name='Construction yard'),
        BuildSpec('POWER','building',300,3,(2,2),100,name='Power plant'),
        BuildSpec('BARRACKS','building',400,4,(2,2),-20,'InfantryType',('POWER',),name='Barracks'),
        BuildSpec('REFINERY','building',600,5,(2,2),-30,prerequisites=('POWER',),refinery=True,name='Refinery'),
        BuildSpec('RIFLE','infantry',100,2,prerequisites=('BARRACKS',),name='Infantry'),
    ]
    if extended:
        specs.extend([BuildSpec('FACTORY','building',700,5,(2,2),-30,'UnitType',('POWER',),name='Vehicle factory'),
                      BuildSpec('RADAR','building',400,4,(2,2),-25,prerequisites=('POWER',),name='Radar'),
                      BuildSpec('TANK','vehicle',350,4,prerequisites=('FACTORY',),name='Tank'),
                      BuildSpec('HARVESTER','vehicle',250,3,prerequisites=('FACTORY','REFINERY'),name='Harvester')])
    return {s.id.casefold():s for s in specs}


def match_result(world, player, opponent):
    alive = {e.owner.casefold() for e in world.units+world.buildings if e.health > 0}
    p, e = player.casefold() in alive, opponent.casefold() in alive
    return 'playing' if p and e else 'victory' if p else 'defeat' if e else 'draw'


class SkirmishAI:
    def __init__(self, economy, owner, attack_size=5):
        self.economy = economy
        self.world = economy.world
        self.house = economy.house(owner)
        self.attack_size = attack_size
        self.elapsed = 0.0
        self.raid_started = False

    def update(self, dt):
        self.elapsed += max(0,dt)
        if self.elapsed < 1:
            return
        self.elapsed %= 1
        self.economy.sync()
        h = self.house
        units = [u for u in self.world.units if u.health > 0 and u.owner.casefold()==h.name.casefold()]
        enemies = [e for e in self.world.units+self.world.buildings if e.health>0
                   and hostile(SimpleNamespace(owner=h.name),e,self.world.allies)]
        intel=getattr(self.world,'intelligence',None)
        if intel is not None:
            enemies=[e for e in enemies if intel.sees(h.name,e)]
        ready = h.ready_building()
        if ready:
            own = set().union(*(footprint((b.grid_x,b.grid_y),b.build_spec.foundation) for b in h.buildings))
            # Prefer near-base locations, then coordinates for repeatability.
            candidates = {(x+dx,y+dy) for x,y in own for dx in range(-4,5) for dy in range(-4,5)}
            candidates = sorted(candidates,key=lambda c:(min(abs(c[0]-x)+abs(c[1]-y) for x,y in own),c))
            for cell in candidates:
                if self.economy.place(cell,h):
                    break
        elif not h.queues['building']:
            ids = {b.build_spec.id.casefold() for b in h.buildings}
            for identifier in (('power','barracks','refinery','factory') if 'factory' in self.economy.specs else ('power','barracks','refinery')):
                if identifier not in ids:
                    h.enqueue(self.economy.specs[identifier])
                    break
        extended = 'tank' in self.economy.specs
        has_harvester = any(getattr(u,'kind','RIFLE')=='HARVESTER' for u in units)
        infrastructure = {b.build_spec.id.casefold() for b in h.buildings}
        economy_ready = not extended or ({'power','barracks','refinery','factory'} <= infrastructure and (has_harvester or not self.economy.ore))
        if economy_ready and len(units)+len(h.queues['infantry']) < 12 and not h.queues['infantry']:
            h.enqueue(self.economy.specs['rifle'])
        if extended and {'power','barracks','refinery','factory'} <= infrastructure and not h.queues['vehicle'] and len(units)<12:
            if not any(getattr(u,'kind','RIFLE')=='HARVESTER' for u in units) and self.economy.ore:
                h.enqueue(self.economy.specs['harvester'])
            else:
                h.enqueue(self.economy.specs['tank'])
        if sum(bool(u.weapons) for u in units)>=self.attack_size or not h.buildings:
            self.raid_started = True
        for u in units:
            if not u.weapons:
                continue
            # Guard nearby buildings, then send the raid toward hostile assets.
            threats = [e for e in enemies if any(distance(e,b)<=5 for b in h.buildings)]
            pool = threats or (enemies if self.raid_started else [])
            targets = [e for e in pool if available_weapons(u,e)]
            if not targets:
                if intel is not None and self.raid_started and not u.movement.path:
                    explored=intel.for_owner(h.name).explored
                    choices=[c for c in ((x,y) for x in range(self.world.map.cols) for y in range(self.world.map.rows))
                             if c not in explored and self.world.map.contains(c)]
                    blocked=self.world.blocked_cells(u)|self.world.occupied_by_others(u)
                    for c in sorted(choices,key=lambda c:(abs(c[0]-u.grid_x)+abs(c[1]-u.grid_y),c))[:24]:
                        if u.move_to(c,self.world.map,blocked): break
                continue
            if u.attack_target in targets and u.attack_target.health > 0:
                continue
            u.attack_target = min(targets,key=lambda e:distance(u,e))
            u.stop()
            u.chase_retry = 0.0
