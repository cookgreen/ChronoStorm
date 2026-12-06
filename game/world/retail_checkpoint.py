"""ChronoStorm retail checkpoints (RB12.1), not Westwood save files.

Restore only into a newly constructed EngineCore. Never deserialize executable
objects. Static art, visibility caches and transient shot effects are rebuilt.
"""
from collections import deque
from dataclasses import asdict
from math import isfinite
from pathlib import Path
import json

from game.world.economy import Job, footprint
from game.world.formation import occupied_cells
from game.world.production import STAGES, amount_due
from game.world.skirmish_state import save
from game.world.combat import hostile
from game.world.campaign import CampaignSession

VERSION = 2
SUPPORTED_VERSIONS = (1,2)
LIMIT = 32_000_000
UNIT_NUMBERS = ('cooldown','chase_retry','wait_time','fire_time','animation_time',
                'voxel_time','hull_heading','turret_heading','barrel_elevation',
                'harvest_time','transport_retry','dock_time')
UNIT_STATES = ('searching','to_ore','harvesting','returning','unloading','no_refinery')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def number(value, low=0, high=1e12):
    require(type(value) in (float,int) and isfinite(value) and low <= value <= high,
            'Invalid numeric checkpoint value')
    return value


def integer(value, low=0, high=2**53-1):
    require(type(value) is int and low <= value <= high, 'Invalid integer checkpoint value')
    return value


def boolean(value):
    require(type(value) is bool, 'Invalid boolean checkpoint value')
    return value


def load(path):
    with Path(path).open('rb') as file:
        raw = file.read(LIMIT+1)
    require(len(raw)<=LIMIT,'Checkpoint exceeds size limit')
    data=json.loads(raw)
    require(isinstance(data,dict) and data.get('format')=='chronostorm-retail'
            and type(data.get('version')) is int and data.get('version') in SUPPORTED_VERSIONS,'Unsupported retail checkpoint')
    return data


def encode_job(job):
    return dict(type=job.spec.id, elapsed=job.elapsed, stage=job.stage, price=job.price,
                paid=job.paid, duration=job.production_duration, paused=job.paused,
                status=job.status)


def decode_job(row, spec, policy):
    require(row['type'].casefold()==spec.id.casefold(),'Queue type mismatch')
    stage=row['stage']
    status=row['status']
    require(status in ('waiting','paused','funds','producing','ready','no factory',
                       'prerequisite','exit blocked'),'Invalid job status')
    paused=boolean(row['paused'])
    if stage is None:
        require(policy is None and row['paid']==0 and row['price']==0
                and row['duration']==0 and not paused,'Invalid prepaid job')
        return Job(spec,number(row['elapsed'],0,spec.duration),status=status)
    require(policy is not None,'Missing production policy')
    stage=integer(stage,0,STAGES)
    price=integer(row['price'])
    duration=number(row['duration'],1e-12)
    paid=integer(row['paid'],0,price)
    elapsed=number(row['elapsed'],0,duration)
    require(paid==amount_due(price,stage),'Inconsistent production payment')
    require(stage==min(STAGES,int(elapsed/duration*STAGES+1e-9)),
            'Inconsistent production progress')
    quoted_price,quoted_duration=policy.quote(spec)
    require(price==quoted_price and abs(duration-quoted_duration)<=1e-9,'Production quote changed')
    return Job(spec,elapsed,stage,price,paid,duration,paused,status)


def encode_campaign(session):
    return dict(variables={str(k):v for k,v in session.variables.items()},
                enabled=dict(session.enabled),previous=dict(session.previous),
                fired=sorted(session.fired),log=list(session.log),
                initialized=session._initialized)


def decode_campaign(session,row):
    variables={str(k):k for k in session.variables}
    keys=set(session.scenario.triggers)
    require(set(row['variables'])==set(variables) and
            set(row['enabled'])==keys and set(row['previous'])==keys,
            'Mission definitions changed')
    fired=set(row['fired'])
    require(fired<=keys and all(session.scenario.triggers[k].mode!='edge'
                                for k in fired),'Invalid fired triggers')
    v={variables[k]:boolean(val) for k,val in row['variables'].items()}
    e={k:boolean(val) for k,val in row['enabled'].items()}
    prev={k:boolean(val) for k,val in row['previous'].items()}
    require(len(row['log'])<=1024,'Mission history exceeds limit')
    log=[]
    for t,k in row['log']:
        require(k in keys,'Unknown historical trigger')
        t=number(t,0,session.elapsed)
        require(not log or t>=log[-1][0],'Unordered mission history')
        log.append((t,k))
    initialized=boolean(row['initialized'])
    session.variables,session.enabled,session.previous=v,e,prev
    session.fired,session.log,session._initialized=fired,log,initialized


def snapshot(engine):
    w,e,s=engine.game_world,engine.game_state,engine.match
    require(s is not None and s.exit_action is None,'No checkpointable match')
    require(not any(a.team_director is not None for a in engine.ai),
            'Custom team AI checkpoint is not supported')
    units=[u for u in w.units if u.health>0]
    buildings=[b for b in w.buildings if b.health>0]
    ids={id(a):i for i,a in enumerate(units+buildings)}
    refs=lambda table: [[list(c),ids[id(u)]] for c,u in table.items() if id(u) in ids]
    return dict(format='chronostorm-retail',version=VERSION,identity=engine.checkpoint_identity,
        bridge_broken=sorted(w.map.bridges.broken),
        match=dict(elapsed=s.elapsed,result=s.result,paused=s.paused),
        campaign=encode_campaign(s) if isinstance(s,CampaignSession) else None,
        houses={k:dict(credits=h.credits,country=h.country,tech=h.tech_level,
                       mining=h.mining_time,queues={c:[encode_job(j) for j in q]
                                                    for c,q in h.queues.items()})
                for k,h in e.houses.items()},
        units=[dict(type=u.unit_type.id,owner=u.owner,health=u.health,cell=u.movement.cell,
                    pos=(u.grid_x,u.grid_y),path=list(u.movement.path),direction=u.movement.direction,
                    bridge_mode=u.movement.bridge_mode,
                    heading=u.movement.heading,goal=u.goal,target=ids.get(id(u.attack_target)),
                    selected=u.selected,facing=u.facing,frame=u.current_frame,prone=u.prone,
                    animation_state=u.animation_state,map_facing=u.map_facing,
                    map_subcell=u.map_subcell,cargo=getattr(u,'cargo',0),
                    harvest_state=getattr(u,'harvest_state','searching'),
                    harvest_cell=getattr(u,'harvest_cell',None),dock_cell=getattr(u,'dock_cell',None),
                    docking=getattr(u,'docking',False),
                    numbers={k:getattr(u,k,0) for k in UNIT_NUMBERS}) for u in units],
        buildings=[dict(type=b.build_spec.id,owner=b.owner,health=b.health,
                        cell=(b.grid_x,b.grid_y),constructing=b.is_constructing,
                        construction=b.construction_elapsed,animation=b.animation_time,
                        times=b.animation_times,frame=b.current_frame,producing=b.producing,
                    powered=b.house_powered,tracks=[
                        'normal' if last is track else 'damaged' if last is not None and last is track.damaged else None
                        for last,track in zip(b._last_tracks,b.animation_layers)]) for b in buildings],
        ore=[[x,y,n] for (x,y),n in sorted(e.ore.items())],
        ai=[dict(owner=a.house.name,elapsed=a.elapsed,raiding=a.raiding,scout=a.scout_cursor)
            for a in engine.ai],
        transport=dict(docks=refs(e.transport.reservations),ore=refs(e.transport.ore_reservations)),
        pending=[ids[id(b)] for _,b in e.pending_harvesters.values() if id(b) in ids],
        repairs=[[ids[id(b)],t] for b,t in e.repairs.values() if id(b) in ids],
        rally=[[ids[id(b)],c] for b,c in e.rally_points.values() if id(b) in ids],
        retry=e.harvester_retry,world_retry=w._retry_cursor,casualties=w.casualties,
        destroyed=w.destroyed_buildings,
        fog={k:dict(explored=sorted(v.explored),visible=sorted(v.visible),detected=sorted(v.detected))
             for k,v in w.intelligence.houses.items()} if w.intelligence else {},
        groups={str(k):[ids[id(u)] for u in members if id(u) in ids]
                for k,members in w.control_groups.items()},
        camera=(w.map.offset_x,w.map.offset_y),message=e.message)


def restore(engine,data):
    """Initialize a fresh engine from a validated same-map checkpoint.

    Caller must discard this new engine on failure; do not apply to a live
    session. Static terrain/art has already been loaded from the same source.
    """
    require(data.get('format')=='chronostorm-retail' and type(data.get('version')) is int and data.get('version') in SUPPORTED_VERSIONS,
            'Unsupported retail checkpoint')
    require(data['identity']==engine.checkpoint_identity,'Map/setup/rules identity mismatch')
    w,e,s=engine.game_world,engine.game_state,engine.match
    require(s is not None,'No match session')
    require(not any(a.team_director is not None for a in engine.ai),'Unsupported custom team AI')
    require(isinstance(s,CampaignSession)==(data['campaign'] is not None),'Mission mode mismatch')
    require(len(data['units'])<=4000 and len(data['buildings'])<=4000,'Too many entities')
    def cell(v):
        require(isinstance(v,(tuple,list)) and len(v)==2 and all(type(n) is int for n in v)
                and w.map.contains(tuple(v)),'Invalid map cell')
        return tuple(v)
    def optional(v): return None if v is None else cell(v)
    def owner(v):
        require(isinstance(v,str) and v.casefold() in e.houses
                or isinstance(v,str) and v.casefold() in ('neutral','special'),'Unknown owner')
        return v
    # Restore span state before validating any unit paths or layer reservations.
    broken_rows=data['bridge_broken'] if data['version']==2 else []
    broken=[cell(c) for c in broken_rows]
    require(len(set(broken))==len(broken) and set(broken)<=set(w.map.bridges.span_by_cell.values()),
            'Invalid broken bridge identifiers')
    for key in list(w.map.bridges.broken):
        w.map.set_bridge_intact(key,True)
    for key in broken:
        w.map.set_bridge_intact(key,False)
    # Rebuild from registry; do not trust serialized asset paths or statistics.
    original_houses=set(e.houses)
    require(set(data['houses'])==original_houses,'House definitions changed')
    w.units.clear(); w.buildings.clear()
    occupied=set()
    for row in data['buildings']:
        spec=e.specs[row['type'].casefold()]
        require(spec.category=='building','Wrong structure type')
        b=e.factory.create(spec.id,*cell(row['cell']),owner(row['owner']))
        cells=footprint((b.grid_x,b.grid_y),b.build_spec.foundation)
        require(all(w.map.contains(c) for c in cells) and not occupied&cells,'Invalid building footprint')
        occupied.update(cells)
        b.health=number(row['health'],1,b.max_health)
        b.is_constructing=boolean(row['constructing'])
        b.construction_elapsed=number(row['construction'])
        require(not b.is_constructing or b.buildup_duration>0 and b.construction_elapsed<b.buildup_duration,
                'Invalid buildup')
        b.animation_time=number(row['animation'])
        require(len(row['times'])==len(b.animation_layers),'Changed animation layers')
        b.animation_times=[number(t) for t in row['times']]
        b.current_frame=integer(row['frame'])
        require(len(row['tracks'])==len(b.animation_layers),'Changed animation track state')
        b._last_tracks=[]
        for mark,track in zip(row['tracks'],b.animation_layers):
            require(mark in (None,'normal','damaged') and (mark!='damaged' or track.damaged is not None),
                    'Invalid animation track reference')
            b._last_tracks.append(track if mark=='normal' else track.damaged if mark=='damaged' else None)
        w.add_building(b)
    unit_occupied=set()
    for row in data['units']:
        start=cell(row['cell'])
        u=e.create_unit(row['type'],*start); u.owner=owner(row['owner'])
        u.health=number(row['health'],1,u.max_health)
        m=u.movement
        mode=row['bridge_mode'] if data['version']==2 else 'auto'
        require(mode in ('auto','ground','deck'),'Invalid bridge mode')
        require(mode=='auto' or w.map.bridge_mode(u,mode)==mode,'Incompatible bridge mode')
        m.bridge_mode=mode
        require(len(row['path'])<=w.map.rows*w.map.cols,'Path exceeds map size')
        m.path=deque(cell(c) for c in row['path'])
        previous=start
        for c in m.path:
            require(max(abs(c[0]-previous[0]),abs(c[1]-previous[1]))==1
                    and w.map.step_allowed(u,previous,c),'Invalid movement edge')
            previous=c
        m.x,m.y=(number(v,0,max(w.map.rows,w.map.cols)) for v in row['pos'])
        if (m.x,m.y)!=start:
            require(bool(m.path),'Missing active segment')
            dx,dy=m.path[0][0]-start[0],m.path[0][1]-start[1]
            f=(m.x-start[0])/dx if dx else (m.y-start[1])/dy
            require(0<f<1 and abs(m.x-start[0]-dx*f)<1e-6
                    and abs(m.y-start[1]-dy*f)<1e-6,'Position outside active segment')
        cells=occupied_cells(m)
        keys=w.occupied_keys(u)
        require(not occupied&cells and not unit_occupied&keys and all(w.map.contains(c) for c in cells),'Overlapping occupancy')
        require(not any(c in w.map.bridges.cells and c in w.map.blocked_for(u) for c in cells|set(m.path)),
                'Blocked bridge cell in movement state')
        unit_occupied.update(keys)
        m.direction=tuple(number(v,-2,2) for v in row['direction'])
        require(len(m.direction)==2,'Invalid direction')
        m.heading=number(row['heading'],0,360)
        u.goal=optional(row['goal'])
        u.selected=boolean(row['selected']) and u.owner==w.player_owner
        u.facing=integer(row['facing'],0,7)
        u.current_frame=integer(row['frame'],0,len(u.shp.frames)-1)
        u.prone=boolean(row['prone'])
        require(row['animation_state'] in ('Ready','Walk','FireUp','Prone','Crawl','FireProne'),
                'Invalid animation state')
        u.animation_state=row['animation_state']
        u.retain_map_orientation(None if row['map_subcell'] is None else integer(row['map_subcell'],-1,255),
                                 None if row['map_facing'] is None else integer(row['map_facing'],0,255))
        u.cargo=integer(row['cargo'],0,e.transport.capacity)
        require(not u.cargo or u.kind=='HARVESTER','Unexpected cargo')
        require(row['harvest_state'] in UNIT_STATES,'Invalid harvesting state')
        u.harvest_state=row['harvest_state']
        u.harvest_cell=optional(row['harvest_cell']);u.dock_cell=optional(row['dock_cell'])
        u.docking=boolean(row['docking'])
        for k in UNIT_NUMBERS: setattr(u,k,number(row['numbers'][k],-2 if k=='barrel_elevation' else 0))
        w.add_unit(u)
    actors=w.units+w.buildings
    def actor(i): return actors[integer(i,0,len(actors)-1)]
    def building(i):
        a=actor(i);require(a in w.buildings,'Expected structure reference');return a
    def unit(i):
        a=actor(i);require(a in w.units,'Expected unit reference');return a
    for u,row in zip(w.units,data['units']):
        if row['target'] is not None:
            a=actor(row['target'])
            require(hostile(u,a,w.allies),'Invalid attack target')
            u.attack_target=a
    e.sync()
    for k,row in data['houses'].items():
        h=e.houses[k]
        require(h.country==row['country'] and h.tech_level==row['tech'],'House configuration changed')
        h.credits=integer(row['credits'])
        h.mining_time=number(row['mining'],0,1)
        require(set(row['queues'])==set(h.queues),'Unknown production category')
        for cat,jobs in row['queues'].items():
            require(len(jobs)<=(h.production_policy.maximum_waiting+1 if h.production_policy else 5),
                    'Queue exceeds limit')
            q=deque()
            for job in jobs:
                spec=e.specs[job['type'].casefold()]
                require(spec.category==cat,'Wrong queue category')
                q.append(decode_job(job,spec,h.production_policy))
            h.queues[cat]=q
    ore={}
    for x,y,n in data['ore']:
        c=cell((x,y));require(c not in ore,'Duplicate ore cell')
        ore[c]=integer(n,1)
    e.ore=w.ore=ore
    require(len(data['ai'])==len(engine.ai),'AI roster changed')
    for a,row in zip(engine.ai,data['ai']):
        require(row['owner']==a.house.name,'AI owner mismatch')
        a.elapsed=number(row['elapsed'],0,1);a.raiding=boolean(row['raiding'])
        a.scout_cursor=integer(row['scout'])
    def reservations(rows):
        result={}
        for c,i in rows:
            c=cell(c);u=unit(i)
            require(u.kind=='HARVESTER' and c not in result,'Invalid transport reservation')
            result[c]=u
        return result
    e.transport.reservations=reservations(data['transport']['docks'])
    e.transport.ore_reservations=reservations(data['transport']['ore'])
    e.pending_harvesters={}
    for i in data['pending']:
        b=building(i);require(b.build_spec.refinery,'Expected refinery')
        e.pending_harvesters[id(b)]=(e.house(b.owner),b)
    e.repairs={id(b):(b,number(t,0,1)) for i,t in data['repairs'] for b in (building(i),)
               if e.own_building(b,operational=True)}
    e.rally_points={id(b):(b,cell(c)) for i,c in data['rally'] for b in (building(i),)
                    if e.own_building(b,operational=True)}
    e.harvester_retry=number(data['retry'],0,1)
    w._retry_cursor=integer(data['world_retry'])
    w.casualties=integer(data['casualties']);w.destroyed_buildings=integer(data['destroyed'])
    if w.intelligence:
        w.intelligence.houses.clear()
        w.intelligence.update(w)
        for k,row in data['fog'].items():
            require(k in original_houses or k==w.player_owner.casefold(),'Unknown fog owner')
            vis=w.intelligence.for_owner(k)
            vis.owner=k;vis._map=w.map;vis._signature=None
            vis.explored={cell(c) for c in row['explored']}
            vis.visible={cell(c) for c in row['visible']}
            vis.detected={cell(c) for c in row['detected']}
            require(vis.detected<=vis.visible<=vis.explored,'Invalid fog state')
            vis.version+=1
        w.visibility=w.intelligence.for_owner(w.player_owner)
    w.control_groups={integer(int(k),0,9):tuple(unit(i) for i in indices)
                      for k,indices in data['groups'].items()}
    w.map.offset_x,w.map.offset_y=(number(v,-1e6,1e6) for v in data['camera'])
    e.message=str(data['message'])[:1000]
    s.elapsed=number(data['match']['elapsed'])
    require(data['match']['result'] in ('playing','victory','defeat','draw'),'Invalid match result')
    s.result=data['match']['result'];s.paused=boolean(data['match']['paused'])
    if isinstance(s,CampaignSession): decode_campaign(s,data['campaign'])
    engine.result=s.result
    e.sync()
    for b,row in zip(w.buildings,data['buildings']):
        b.producing=boolean(row['producing'])
        b.house_powered=boolean(row['powered'])
    e.cancel_action()
    w.shots.clear()
    engine.sidebar_ui.update(0,e)


def save_engine(path,engine):
    data=snapshot(engine)
    # Validate serializability before atomic replacement.
    require(len(json.dumps(data,allow_nan=False,indent=2).encode('utf-8'))<=LIMIT,'Checkpoint exceeds size limit')
    save(path,data)
