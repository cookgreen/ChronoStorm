"""RB05 finite ore transport. Rates and docks remain provisional engine policies."""
from math import isfinite
from dataclasses import dataclass
from game.world.economy import footprint
from game.world.formation import anchor_blocked

def dock_anchors(origin, foundation, size):
    """Nonoverlapping cardinal-adjacent footprint anchors (not retail dock mask)."""
    cells=footprint(origin,foundation)
    w,h=size
    adjacent={(x+dx,y+dy) for x,y in cells for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))}-cells
    candidates={(x-dx,y-dy) for x,y in adjacent for dx in range(w) for dy in range(h)}
    return {c for c in candidates if not footprint(c,size)&cells}

@dataclass(frozen=True)
class HarvesterRules:
    load_rate: int | None = None
    dump_rate: float | None = None
    per_refinery: int | None = None
    too_far_distance: int | None = None

    @classmethod
    def from_registry(cls, registry):
        general=registry.rules.section('General') if registry is not None else {}
        def parse(key, cast):
            try:
                value=cast(general[key])
                return value if isfinite(value) and value>=0 else None
            except (KeyError,ValueError,TypeError,OverflowError):
                return None
        return cls(parse('harvesterloadrate',int),parse('harvesterdumprate',float),
                   parse('harvestersperrefinery',int),parse('harvestertoofardistance',int))

class Transport:
    capacity=200
    load_amount=50
    load_interval=.5
    dump_interval=.5
    def __init__(self,economy):
        self.economy=economy
        self.reservations={}
        self.ore_reservations={}
        self.rules=HarvesterRules.from_registry(getattr(economy,"registry",None))

    def _release(self,u):
        for table in (self.reservations,self.ore_reservations):
            for c in list(table):
                if table[c] is u: del table[c]

    def _reserve(self,table,cell,u):
        self._release(u)
        table[cell]=u

    def _available(self,cell,u):
        cells=footprint(cell,u.movement.footprint)
        return all(other is u or not cells & footprint(c,other.movement.footprint)
                   for table in (self.reservations,self.ore_reservations)
                   for c,other in table.items())

    @staticmethod
    def _stationary(u):
        return (u.movement.x,u.movement.y)==u.movement.cell

    def _unload(self,u,h,pos,dt):
        self._reserve(self.reservations,pos,u)
        u.harvest_time=0
        u.harvest_cell=None
        if getattr(u,'dock_cell',pos)!=pos:
            u.dock_time=0
        u.dock_cell=pos
        u.docking=True
        u.harvest_state='unloading'
        u.dock_time=getattr(u,'dock_time',0)+dt
        if u.dock_time>=self.dump_interval:
            h.credits+=u.cargo
            u.cargo=0
            u.dock_time=0
            u.docking=False
            u.dock_cell=None
            u.harvest_state='searching'
            self._release(u)

    def _load(self,u,pos,dt):
        e=self.economy
        self._reserve(self.ore_reservations,pos,u)
        if getattr(u,'harvest_cell',pos)!=pos:
            u.harvest_time=0
        u.harvest_cell=pos
        u.harvest_state='harvesting'
        u.harvest_time=getattr(u,'harvest_time',0)+dt
        while u.harvest_time>=self.load_interval and e.ore.get(pos,0)>0 and u.cargo<self.capacity:
            u.harvest_time-=self.load_interval
            amount=min(self.load_amount,self.capacity-u.cargo,e.ore[pos])
            u.cargo+=amount
            e.ore[pos]-=amount
            if not e.ore[pos]: del e.ore[pos]
        if pos not in e.ore or u.cargo>=self.capacity:
            u.harvest_time=0
            u.harvest_cell=None
            self._release(u)

    def _plan(self,u,pos,goals,blocked,table,state):
        w=self.economy.world
        reachable=[c for c in goals if not hasattr(w.map,'can_reach_static') or w.map.can_reach_static(u,pos,c)]
        for goal in sorted(reachable,key=lambda c:(abs(c[0]-pos[0])+abs(c[1]-pos[1]),c))[:16]:
            if goal!=pos and u.move_to(goal,w.map,blocked):
                self._reserve(table,goal,u)
                u.harvest_state=state
                return True
        return False

    def update(self,dt):
        dt=float(dt)
        if not isfinite(dt) or dt<=0: return
        e=self.economy; w=e.world
        live={id(u) for u in w.units if u.health>0}
        for table,is_ore in ((self.reservations,False),(self.ore_reservations,True)):
            for c,u in list(table.items()):
                if (id(u) not in live or (is_ore and c not in e.ore)
                    or (not is_ore and not getattr(u,'cargo',0))
                    or (u.movement.cell!=c and u.goal!=c)):
                    del table[c]
        for u in w.units:
            if getattr(u,'kind','')!='HARVESTER' or u.health<=0: continue
            h=e.house(u.owner)
            refs=[b for b in h.buildings if b.build_spec.refinery and b.health>0
                  and not getattr(b,'is_constructing',False)]
            if not refs:
                self._release(u)
                u.docking=False; u.dock_time=0; u.dock_cell=None
                u.harvest_time=0; u.harvest_cell=None
                u.harvest_state='no_refinery'
                continue
            if u.movement.path or not self._stationary(u):
                u.docking=False; u.dock_time=0; u.dock_cell=None
                u.harvest_time=0; u.harvest_cell=None
                if u.wait_time>=2 and self._stationary(u):
                    u.stop(); self._release(u); u.transport_retry=0
                else: continue
            pos=u.movement.cell
            cargo=getattr(u,'cargo',0)
            blocked=w.blocked_cells(u)|w.occupied_by_others(u)
            size=u.movement.footprint
            anchors=anchor_blocked(blocked,w.map.cols,w.map.rows,size)
            docks=set().union(*(dock_anchors((b.grid_x,b.grid_y),b.build_spec.foundation,size) for b in refs))
            docks={c for c in docks if c not in anchors
                   and all(w.map.contains(q) for q in footprint(c,size))
                   and self._available(c,u)}
            ores={c for c,v in e.ore.items() if v>0 and c not in anchors
                  and all(w.map.contains(q) for q in footprint(c,size))
                  and self._available(c,u)}
            returning=(cargo>=self.capacity or (cargo>0 and not ores)
                       or (cargo>0 and getattr(u,'harvest_state','') in ('returning','unloading')))
            if returning and pos in docks:
                self._unload(u,h,pos,dt); continue
            u.docking=False; u.dock_time=0; u.dock_cell=None
            if not returning and pos in ores:
                self._load(u,pos,dt); continue
            u.harvest_time=0; u.harvest_cell=None
            u.harvest_state='returning' if returning else 'searching'
            u.transport_retry=max(0,getattr(u,'transport_retry',0)-dt)
            if u.transport_retry>0: continue
            u.transport_retry=.5
            if returning:
                self._plan(u,pos,docks,blocked,self.reservations,'returning')
            elif not self._plan(u,pos,ores,blocked,self.ore_reservations,'to_ore') and cargo:
                if pos in docks: self._unload(u,h,pos,dt)
                else: self._plan(u,pos,docks,blocked,self.reservations,'returning')
