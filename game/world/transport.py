"""Finite ore transport: harvest at a cell, carry cargo, unload at refinery."""
from game.world.economy import footprint

class Transport:
    def __init__(self,economy):
        self.economy=economy

    def update(self,dt):
        e=self.economy;w=e.world
        for u in w.units:
            if getattr(u,'kind','')!='HARVESTER' or u.health<=0: continue
            h=e.house(u.owner)
            refineries=[b for b in h.buildings if b.build_spec.refinery and b.health>0]
            if not refineries or not h.powered: continue
            if u.movement.path: continue
            pos=u.movement.cell
            cargo=getattr(u,'cargo',0)
            blocked=w.blocked_cells()|w.occupied_by_others(u)
            docks=set()
            for b in refineries:
                cells=footprint((b.grid_x,b.grid_y),b.build_spec.foundation)
                docks.update((x+dx,y+dy) for x,y in cells for dx,dy in ((0,1),(0,-1),(1,0),(-1,0)))
            docks={c for c in docks if w.map.contains(c) and c not in blocked}
            if cargo>=200 or (cargo>0 and not e.ore):
                if pos in docks:
                    h.credits+=cargo;u.cargo=0
                    continue
                goals=docks
            elif pos in e.ore:
                u.harvest_time=getattr(u,'harvest_time',0)+max(0,dt)
                if u.harvest_time>=.5:
                    u.harvest_time-=.5
                    amount=min(50,200-cargo,e.ore[pos])
                    u.cargo=cargo+amount
                    e.ore[pos]-=amount
                    if e.ore[pos]==0: del e.ore[pos]
                continue
            else:
                goals={c for c in e.ore if c not in blocked}
                if not goals and cargo:
                    goals=docks
                    if pos in docks:
                        h.credits+=cargo;u.cargo=0
                        continue
            # Throttle unsuccessful planning; ordinary movement uses World reservations.
            u.transport_retry=max(0,getattr(u,'transport_retry',0)-max(0,dt))
            if u.transport_retry>0: continue
            u.transport_retry=.5
            for goal in sorted(goals,key=lambda c:(abs(c[0]-pos[0])+abs(c[1]-pos[1]),c)):
                if goal!=pos and u.move_to(goal,w.map,blocked):
                    break
            else:
                if cargo and pos in docks:
                    h.credits+=cargo;u.cargo=0
                elif cargo:
                    for dock in sorted(docks,key=lambda c:(abs(c[0]-pos[0])+abs(c[1]-pos[1]),c)):
                        if dock!=pos and u.move_to(dock,w.map,blocked):
                            break
