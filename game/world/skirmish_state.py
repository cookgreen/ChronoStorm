"""Versioned JSON checkpoints for the synthetic skirmish only."""
import json
import os
from pathlib import Path
from collections import deque
from dataclasses import dataclass, asdict
from math import isfinite
from tempfile import NamedTemporaryFile
from game.world.economy import Job, footprint


@dataclass(frozen=True)
class MatchSettings:
    credits: int = 2500
    attack_size: int = 5
    ore_per_cell: int = 400
    extended: bool = False

    def __post_init__(self):
        if type(self.extended) is not bool:
            raise ValueError('Invalid extended mode')
        for value, lo, hi in ((self.credits,500,20000),(self.attack_size,2,12),
                              (self.ore_per_cell,0,2000)):
            if type(value) is not int or not lo <= value <= hi:
                raise ValueError('Invalid match setting')


def snapshot(world, economy, ai, settings):
    entities = world.units + world.buildings
    ids = {id(e): i for i,e in enumerate(entities)}
    units = []
    for u in world.units:
        m = u.movement
        units.append(dict(owner=u.owner, kind=getattr(u,'kind','RIFLE'), cargo=getattr(u,'cargo',0),
            harvest_time=getattr(u,'harvest_time',0), transport_retry=getattr(u,'transport_retry',0), health=u.health, cell=m.cell,
            pos=(m.x,m.y), path=list(m.path), direction=m.direction,
            goal=u.goal, target=ids.get(id(u.attack_target)), cooldown=u.cooldown,
            chase_retry=u.chase_retry, wait_time=u.wait_time, facing=u.facing,
            selected=u.selected, dock_time=getattr(u,'dock_time',0),
            heading=getattr(m,'heading',0), hull=getattr(u,'hull_heading',0), turret=getattr(u,'turret_heading',0)))
    buildings = [dict(owner=b.owner, type=b.build_spec.id,
        cell=(b.grid_x,b.grid_y), health=b.health) for b in world.buildings]
    houses = {k:dict(credits=h.credits,mining_time=h.mining_time,
        queues={c:[dict(type=j.spec.id,elapsed=j.elapsed) for j in q]
                for c,q in h.queues.items()}) for k,h in economy.houses.items()}
    return dict(version=1,settings=asdict(settings),units=units,buildings=buildings,
        houses=houses,ore=[[x,y,n] for (x,y),n in sorted(economy.ore.items())],
        raid=ai.raid_started,ai_elapsed=ai.elapsed,casualties=world.casualties,
        destroyed=world.destroyed_buildings,
        explored=sorted(world.visibility.explored) if getattr(world,'visibility',None) else [],
        intelligence={k:sorted(v.explored) for k,v in world.intelligence.houses.items()} if getattr(world,'intelligence',None) else {})


def save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp = None
    try:
        with NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,delete=False) as f:
            tmp = f.name
            json.dump(data,f,allow_nan=False,indent=2)
        os.replace(tmp,path)
    finally:
        if tmp and os.path.exists(tmp):
            os.unlink(tmp)


def load(path):
    with open(path,'rb') as f:
        raw = f.read(2_000_001)
    if len(raw)>2_000_000:
        raise ValueError('Checkpoint too large')
    data = json.loads(raw)
    if not isinstance(data,dict) or data.get('version') != 1:
        raise ValueError('Unsupported checkpoint version')
    return data


def restore(data, create_match, create_ai):
    """Build a fresh match before replacing the active one; reject malformed state."""
    if data.get('version') != 1:
        raise ValueError('Unsupported checkpoint version')
    settings = MatchSettings(**data['settings'])
    world,economy = create_match(settings)
    ai = create_ai(economy,'Computer',settings.attack_size)
    world.units.clear()
    world.buildings.clear()
    owners = {'Player','Computer'}

    def num(v,lo,hi):
        if type(v) not in (int,float) or not isfinite(v) or not lo<=v<=hi:
            raise ValueError('Invalid numeric checkpoint field')
        return v

    def integer(v,lo,hi):
        if type(v) is not int:
            raise ValueError('Expected integer')
        return num(v,lo,hi)

    def cell(v):
        if len(v)!=2 or any(type(x) is not int for x in v) or not world.map.contains(tuple(v)):
            raise ValueError('Invalid cell')
        return tuple(v)

    def owner(v):
        if v not in owners:
            raise ValueError('Invalid owner')
        return v

    if len(data['units'])>500 or len(data['buildings'])>324:
        raise ValueError('Too many entities')
    occupied = set()
    for row in data['buildings']:
        spec = economy.specs[row['type'].casefold()]
        if spec.category != 'building':
            raise ValueError('Not a building type')
        b = economy.factory.create(spec.id,*cell(row['cell']),owner(row['owner']))
        cells = footprint((b.grid_x,b.grid_y),b.build_spec.foundation)
        if cells & occupied or not all(world.map.contains(c) for c in cells):
            raise ValueError('Invalid building footprint')
        occupied.update(cells)
        b.health = integer(row['health'],1,b.max_health)
        world.add_building(b)
    for row in data['units']:
        start = cell(row['cell'])
        kind = row.get('kind','RIFLE')
        if kind not in ('RIFLE','TANK','HARVESTER') or (kind!='RIFLE' and not settings.extended):
            raise ValueError('Invalid mobile type')
        u = economy.create_unit(kind,*start)
        u.cargo = integer(row.get('cargo',0),0,200)
        if kind != 'HARVESTER' and u.cargo:
            raise ValueError('Unexpected cargo')
        u.harvest_time = num(row.get('harvest_time',0),0,.5)
        u.transport_retry = num(row.get('transport_retry',0),0,1)
        u.owner = owner(row['owner'])
        u.health = integer(row['health'],1,u.max_health)
        m = u.movement
        if len(row['path'])>324:
            raise ValueError('Path too long')
        m.path = deque(cell(c) for c in row['path'])
        last = start
        for c in m.path:
            if max(abs(c[0]-last[0]),abs(c[1]-last[1])) != 1:
                raise ValueError('Nonadjacent path')
            last = c
        x,y = row['pos']
        m.x,m.y = num(x,0,17),num(y,0,17)
        from game.world.formation import footprint_cells
        size=getattr(m,'footprint',(1,1))
        reserved = footprint_cells(start,size)
        if (m.x,m.y)!=start:
            if not m.path:
                raise ValueError('Missing active segment')
            tx,ty = m.path[0]
            dx,dy = tx-start[0],ty-start[1]
            fraction = (m.x-start[0])/dx if dx else (m.y-start[1])/dy
            if not 0<fraction<1 or abs(m.x-start[0]-dx*fraction)>1e-6 or abs(m.y-start[1]-dy*fraction)>1e-6:
                raise ValueError('Position outside active segment')
            reserved.update(footprint_cells((tx,ty),size))
        if any(not world.map.contains(c) for c in reserved) or reserved & occupied:
            raise ValueError('Overlapping occupancy')
        occupied.update(reserved)
        dx,dy = row['direction']
        m.direction = (num(dx,-1,1),num(dy,-1,1))
        u.goal = None if row['goal'] is None else cell(row['goal'])
        u.cooldown = num(row['cooldown'],0,100)
        u.chase_retry = num(row['chase_retry'],0,100)
        u.wait_time = num(row['wait_time'],0,1e9)
        u.facing = integer(row['facing'],0,7)
        u.dock_time = num(row.get('dock_time',0),0,.5)
        u.docking = u.dock_time>0
        m.heading = num(row.get('heading',0),0,360)
        u.hull_heading = num(row.get('hull',0),0,32)
        u.turret_heading = num(row.get('turret',0),0,32)
        u.selected = row['selected'] is True and u.owner=='Player'
        world.add_unit(u)
    entities = world.units+world.buildings
    for u,row in zip(world.units,data['units']):
        if row['target'] is not None:
            target = entities[integer(row['target'],0,len(entities)-1)]
            if target.owner==u.owner:
                raise ValueError('Friendly target')
            u.attack_target = target
    economy.sync()
    if set(data['houses']) != {'player','computer'}:
        raise ValueError('Invalid houses')
    for key,row in data['houses'].items():
        h = economy.houses[key]
        h.credits = integer(row['credits'],0,1_000_000)
        h.mining_time = num(row['mining_time'],0,1)
        if set(row['queues']) not in (set(h.queues),set(h.queues)-{'vehicle'}):
            raise ValueError('Invalid queues')
        for cat,jobs in row['queues'].items():
            if len(jobs)>5:
                raise ValueError('Queue too long')
            h.queues[cat].clear()
            for rowjob in jobs:
                spec = economy.specs[rowjob['type'].casefold()]
                if spec.category!=cat:
                    raise ValueError('Wrong queue category')
                h.queues[cat].append(Job(spec,num(rowjob['elapsed'],0,spec.duration)))
    economy.ore = {}
    for x,y,n in data['ore']:
        c = cell((x,y))
        if c in economy.ore:
            raise ValueError('Duplicate ore')
        economy.ore[c] = integer(n,1,2000)
    ai.raid_started = data['raid'] is True
    ai.elapsed = num(data['ai_elapsed'],0,1)
    world.casualties = integer(data['casualties'],0,1_000_000)
    world.destroyed_buildings = integer(data['destroyed'],0,1_000_000)
    if getattr(world,'intelligence',None):
        for key,vis in world.intelligence.houses.items():
            vis.explored={cell(c) for c in data.get('intelligence',{}).get(key,[])}
            vis._signature=None
        world.intelligence.update(world)
    if getattr(world,'visibility',None):
        world.visibility.explored = {cell(c) for c in data.get('explored',[])}
        world.visibility.update(world,world.player_owner)
    return world,economy,ai,settings
