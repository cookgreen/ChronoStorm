"""Finite ore transport: harvest at a cell, carry cargo, unload at refinery."""
from game.world.economy import footprint

class Transport:
    def __init__(self,economy):
        self.economy=economy
        self.reservations={}
        self.ore_reservations={}

    def update(self,dt):
        e=self.economy;w=e.world
        live={id(u) for u in w.units if u.health>0}
        self.reservations={c:u for c,u in self.reservations.items() if id(u) in live and getattr(u,'cargo',0)>0 and (u.movement.cell==c or u.goal==c)}
        self.ore_reservations={c:u for c,u in self.ore_reservations.items() if id(u) in live and c in e.ore and (u.movement.cell==c or u.goal==c)}
        for u in w.units:
            if getattr(u,'kind','')!='HARVESTER' or u.health<=0: continue
            h=e.house(u.owner)
            refineries=[b for b in h.buildings if b.build_spec.refinery and b.health>0]
            if not refineries: continue
            if u.movement.path:
                if u.wait_time>=2 and (u.movement.x,u.movement.y)==u.movement.cell:
                    u.stop()
                    u.transport_retry=0
                else: continue
            pos=u.movement.cell
            cargo=getattr(u,'cargo',0)
            blocked=w.blocked_cells(u)|w.occupied_by_others(u)
            from game.world.formation import anchor_blocked
            anchors=anchor_blocked(blocked,w.map.cols,w.map.rows,u.movement.footprint)
            docks=set()
            for b in refineries:
                cells=footprint((b.grid_x,b.grid_y),b.build_spec.foundation)
                docks.update((x+dx,y+dy) for x,y in cells for dx,dy in ((0,1),(0,-1),(1,0),(-1,0)))
            docks={c for c in docks if w.map.contains(c) and c not in anchors and self.reservations.get(c,u) is u}
            if cargo>=200 or (cargo>0 and not e.ore):
                if pos in docks:
                    self.reservations[pos]=u
                    u.dock_time=getattr(u,'dock_time',0)+max(0,dt)
                    u.docking=True
                    if u.dock_time>=.5:
                        h.credits+=cargo;u.cargo=0;u.dock_time=0;u.docking=False
                        self.reservations.pop(pos,None)
                    continue
                goals=docks
            elif pos in e.ore and self.ore_reservations.get(pos,u) is u:
                self.ore_reservations[pos]=u
                u.harvest_time=getattr(u,'harvest_time',0)+max(0,dt)
                if u.harvest_time>=.5:
                    u.harvest_time-=.5
                    amount=min(50,200-cargo,e.ore[pos])
                    u.cargo=cargo+amount
                    e.ore[pos]-=amount
                    if e.ore[pos]==0: del e.ore[pos]
                continue
            else:
                goals={c for c in e.ore if c not in anchors and self.ore_reservations.get(c,u) is u}
                if not goals and cargo:
                    goals=docks
                    if pos in docks:
                        self.reservations[pos]=u
                        u.dock_time=getattr(u,'dock_time',0)+max(0,dt)
                        u.docking=True
                        if u.dock_time>=.5:
                            h.credits+=cargo;u.cargo=0;u.dock_time=0;u.docking=False
                            self.reservations.pop(pos,None)
                        continue
            # Throttle unsuccessful planning; ordinary movement uses World reservations.
            u.transport_retry=max(0,getattr(u,'transport_retry',0)-max(0,dt))
            if u.transport_retry>0: continue
            u.transport_retry=.5
            reachable = [c for c in goals if w.map.can_reach_static(u,pos,c)] if hasattr(w.map,'can_reach_static') else list(goals)
            for goal in sorted(reachable,key=lambda c:(abs(c[0]-pos[0])+abs(c[1]-pos[1]),c))[:16]:
                if goal!=pos and u.move_to(goal,w.map,blocked):
                    (self.ore_reservations if goal in e.ore and cargo<200 else self.reservations)[goal]=u
                    break
            else:
                if cargo and pos in docks:
                    self.reservations[pos]=u
                    u.dock_time=getattr(u,'dock_time',0)+max(0,dt)
                    u.docking=True
                    if u.dock_time>=.5:
                        h.credits+=cargo;u.cargo=0;u.dock_time=0;u.docking=False
                        self.reservations.pop(pos,None)
                elif cargo:
                    for dock in sorted(docks,key=lambda c:(abs(c[0]-pos[0])+abs(c[1]-pos[1]),c)):
                        if dock!=pos and u.move_to(dock,w.map,blocked):
                            self.reservations[dock]=u
                            break
