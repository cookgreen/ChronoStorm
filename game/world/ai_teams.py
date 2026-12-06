"""RB09: bounded native AI definition reader and opt-in independent team runtime.
Native opcode semantics and AI trigger predicates are NOT inferred here.
"""
from dataclasses import dataclass
from math import isfinite
from game.world.formation import choose_slot, anchor_blocked, footprint_cells
from game.world.combat import hostile, distance, available_weapons

@dataclass(frozen=True)
class TaskForce:
    id: str
    members: tuple
@dataclass(frozen=True)
class ScriptType:
    id: str
    steps: tuple
@dataclass(frozen=True)
class TeamType:
    id: str
    taskforce: str
    script: str
    priority: int
    recruiter: bool
    autocreate: bool
    avoid_threats: bool
    raw: tuple
@dataclass(frozen=True)
class AITriggerType:
    id: str
    raw: str
    enabled: bool | None

class TeamCatalog:
    def __init__(self, ini):
        self.taskforces={};self.scripts={};self.teams={};self.triggers={};self.errors=[]
        def entries(section):
            return tuple(dict.fromkeys(v.strip().casefold() for v in ini.section(section).values() if v.strip()))
        def flag(value): return value.casefold() in ('yes','true','1')
        def numbered(section, limit, parser):
            rows=[]
            for i in range(limit):
                if str(i) not in section: continue
                rows.append(parser(section[str(i)]))
            return tuple(rows)
        def member(value):
            n,t=value.split(',',1);n=int(n);t=t.strip().casefold()
            if not 1<=n<=256 or not t or ',' in t: raise ValueError('invalid member')
            return n,t
        def step(value):
            a,b=value.split(',',1);return int(a),int(b)
        for id in entries('TaskForces'):
            try:
                rows=numbered(ini.section(id),6,member)
                if not rows or sum(n for n,t in rows)>256: raise ValueError('empty or oversized taskforce')
                self.taskforces[id]=TaskForce(id,rows)
            except ValueError as exc:self.errors.append(f'{id}: {exc}')
        for id in entries('ScriptTypes'):
            try:
                rows=numbered(ini.section(id),50,step)
                if not rows: raise ValueError('empty script')
                self.scripts[id]=ScriptType(id,rows)
            except ValueError as exc:self.errors.append(f'{id}: {exc}')
        for id in entries('TeamTypes'):
            s=ini.section(id)
            try:
                tf=s.get('taskforce','').casefold();sc=s.get('script','').casefold()
                if tf not in self.taskforces or sc not in self.scripts: raise ValueError('unresolved TaskForce/Script')
                self.teams[id]=TeamType(id,tf,sc,int(s.get('priority','0')),
                    flag(s.get('recruiter','no')),flag(s.get('autocreate','no')),
                    flag(s.get('avoidthreats','no')),tuple(s.items()))
            except ValueError as exc:self.errors.append(f'{id}: {exc}')
        enable=ini.section('AITriggerTypesEnable')
        for id,raw in ini.section('AITriggerTypes').items():
            value=enable.get(id)
            self.triggers[id]=AITriggerType(id,raw,None if value is None else flag(value))

@dataclass
class Team:
    definition: TeamType
    members: list
    pc: int=0
    elapsed: float=0
    destinations: dict | None=None
    retry: float=0

class TeamDirector:
    """Explicit ChronoStorm mode. No automatic evaluation of native triggers."""
    def __init__(self, catalog, team_ids, opcodes, waypoints):
        self.catalog=catalog
        self.opcodes=dict(opcodes);self.waypoints=dict(waypoints)
        self.definitions=[];self.active={}
        for id in dict.fromkeys(t.casefold() for t in team_ids):
            definition=catalog.teams.get(id)
            if definition is None: raise ValueError(f'unknown team {id}')
            for opcode,arg in catalog.scripts[definition.script].steps:
                action=self.opcodes.get(opcode)
                if action not in ('wait','move','guard','attack') or (action=='move' and arg not in self.waypoints) or (action!='move' and not 0<=arg<=3600):
                    raise ValueError(f'{id}: unsupported explicit script {opcode},{arg}')
            self.definitions.append(definition)
        self.definitions.sort(key=lambda t:(-t.priority,t.id))
        self.finished=set();self.failed={}
    @classmethod
    def from_ini(cls, ini, definitions=None):
        section=ini.section('ChronoStormAI')
        ids=[x.strip() for x in section.get('teams','').split(',') if x.strip()]
        if not ids:return None
        opcodes={int(k):v.casefold() for k,v in ini.section('ChronoStormScriptActions').items()}
        waypoints={int(k):tuple(map(int,v.split(','))) for k,v in ini.section('ChronoStormWaypoints').items()}
        if any(len(c)!=2 or min(c)<0 for c in waypoints.values()): raise ValueError('invalid normalized waypoint')
        return cls(TeamCatalog(definitions if definitions is not None else ini),ids,opcodes,waypoints)
    @staticmethod
    def type_id(u):
        return str(getattr(getattr(u,'unit_type',None),'id',getattr(u,'kind',''))).casefold()
    def update(self,dt,world,house):
        if not isfinite(dt) or dt<0: return set()
        eligible=[u for u in world.units if u.health>0 and u.owner.casefold()==house.name.casefold()
                  and getattr(u,'kind','')!='HARVESTER']
        live={id(u) for u in eligible}
        for key,team in list(self.active.items()):
            team.members[:]=[u for u in team.members if id(u) in live]
            if team.destinations is not None:
                team.destinations={k:v for k,v in team.destinations.items() if k in live}
            if not team.members:
                del self.active[key];self.finished.add(key)
        assigned={id(u) for t in self.active.values() for u in t.members}
        for definition in self.definitions:
            if definition.id in self.active or definition.id in self.finished or definition.id in self.failed:continue
            picked=[]
            for count,typ in self.catalog.taskforces[definition.taskforce].members:
                pool=[u for u in eligible if id(u) not in assigned and all(u is not v for v in picked)
                      and self.type_id(u)==typ]
                if len(pool)<count:break
                picked.extend(pool[:count])
            else:
                self.active[definition.id]=Team(definition,picked)
                assigned.update(id(u) for u in picked)
        for key,team in list(self.active.items()):
            steps=self.catalog.scripts[team.definition.script].steps
            opcode,arg=steps[team.pc];action=self.opcodes[opcode]
            team.elapsed+=dt
            done=False
            if action=='move':
                goal=self.waypoints[arg]
                if not world.map.contains(goal):
                    self.failed[key]="invalid waypoint";del self.active[key];continue
                else:
                    if team.destinations is None:team.destinations={}
                    team.retry=max(0,team.retry-dt)
                    if team.retry<=0:
                        team.retry=1
                        reserved=set().union(*(footprint_cells(t.destinations[id(v)],getattr(v.movement,"footprint",(1,1)))
                                                for t in self.active.values() if t.destinations is not None
                                                for v in t.members if id(v) in t.destinations))
                        for u in team.members:
                            if id(u) in team.destinations and (u.movement.path or u.movement.cell==team.destinations[id(u)]):continue
                            old=team.destinations.pop(id(u),None)
                            if old is not None: reserved.difference_update(footprint_cells(old,getattr(u.movement,"footprint",(1,1))))
                            m=u.movement
                            if m.path:continue
                            size=getattr(m,'footprint',(1,1))
                            blocked=world.blocked_cells(u)|world.occupied_by_others(u)
                            slot=choose_slot(m.cell,goal,world.map.cols,world.map.rows,
                                anchor_blocked(blocked,world.map.cols,world.map.rows,size),
                                anchor_blocked(reserved,world.map.cols,world.map.rows,size),
                                can_step=getattr(world.map,"bridge_gate",lambda unit:None)(u))
                            if slot is not None and (slot==m.cell or u.move_to(slot,world.map,blocked)):
                                u.attack_target=None
                                team.destinations[id(u)]=slot;reserved.update(footprint_cells(slot,size))
                    done=all(id(u) in team.destinations and u.movement.cell==team.destinations[id(u)]
                             and not u.movement.path for u in team.members)
                    # Finite failure handling; not an original engine timeout.
                    if not done and team.elapsed>=60:
                        self.failed[key]="move timeout";del self.active[key];continue
            elif action=='attack':
                intel=getattr(world,'intelligence',None)
                for u in team.members:
                    targets=[v for v in world.units+world.buildings if v.health>0 and hostile(u,v,world.allies)
                             and (intel is None or intel.sees(u.owner,v)) and available_weapons(u,v)]
                    if targets and not any(u.attack_target is v for v in targets):
                        u.attack_target=min(targets,key=lambda v:distance(u,v));u.stop();u.chase_retry=0
                done=team.elapsed>=arg
            else:
                if team.elapsed==dt:
                    for u in team.members:
                        u.attack_target=None;u.stop()
                done=team.elapsed>=arg
            if done:
                team.pc+=1;team.elapsed=0;team.destinations=None;team.retry=0
                if team.pc>=len(steps):
                    self.finished.add(key);del self.active[key]
        return {id(u) for t in self.active.values() for u in t.members}
