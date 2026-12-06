"""RB10: preserve native scenario records; explicitly opted-in mission runtime.

Native numeric event/action opcodes are not decoded here. The ChronoStorm
sections use named operations and do not execute native records.
"""
from dataclasses import dataclass
from math import isfinite
from game.world.match_session import MatchSession

RAW_SECTIONS = ('Triggers','Events','Actions','Tags','CellTags','VariableNames','Waypoints')
MAX_VARIABLES = 50
MAX_WAYPOINT = 100


def flag(value):
    return str(value).strip().casefold() in ('yes','true','1')


def fields(value):
    return tuple(part.strip() for part in value.split(','))


def integer(value, label, low=None, high=None):
    try:
        result = int(value)
    except (ValueError, TypeError):
        raise ValueError(f'{label}: invalid integer {value!r}') from None
    if (low is not None and result < low) or (high is not None and result > high):
        raise ValueError(f'{label}: out of range {result}')
    return result


def seconds(value):
    try:
        result = float(value)
    except (ValueError,TypeError):
        raise ValueError('Invalid mission time') from None
    if not isfinite(result) or result < 0:
        raise ValueError('Invalid mission time')
    return result


@dataclass(frozen=True)
class Variable:
    name: str
    initial: bool


@dataclass(frozen=True)
class Operation:
    name: str
    args: tuple


@dataclass(frozen=True)
class Trigger:
    id: str
    mode: str
    events: tuple
    actions: tuple


class ScenarioData:
    """Keep raw INI values even when their native semantics are unknown."""
    def __init__(self, map_data):
        self.raw = {name: dict(map_data.ini.section(name)) for name in RAW_SECTIONS}
        basic = map_data.ini.section('Basic')
        config = map_data.ini.section('ChronoStormScenario')
        self.enabled = flag(config.get('enabled','no'))
        self.name = basic.get('name',getattr(map_data,'name','Untitled'))
        self.next_scenario = basic.get('nextscenario','')
        self.alt_next_scenario = basic.get('altnextscenario','')
        self.carry_over_money = basic.get('carryovermoney','')
        self.ignore_global_ai_triggers = flag(basic.get('ignoreglobalaitriggers','no'))
        self.diagnostics = []
        self.waypoints = {}
        self.cell_tags = {}
        self.variables = {}
        self.triggers = {}
        for key,value in self.raw['Waypoints'].items():
            try:
                n = integer(key,'waypoint',0,MAX_WAYPOINT)
                cell = self._cell(map_data,value,zero_missing=True)
                self.waypoints[n] = cell
            except ValueError as exc:
                self.diagnostics.append(f'Waypoint {key}: {exc}')
        for key,value in self.raw['CellTags'].items():
            try:
                cell = self._cell(map_data,key)
                if not value.strip():
                    raise ValueError('Empty tag')
                self.cell_tags[cell] = value.strip().casefold()
                if value.casefold() not in self.raw['Tags']:
                    self.diagnostics.append(f'CellTag {key}: no native Tag definition {value}')
            except ValueError as exc:
                self.diagnostics.append(f'CellTag {key}: {exc}')
        for key,value in list(self.raw['VariableNames'].items())[:MAX_VARIABLES]:
            try:
                # 0..49 is a defensive ChronoStorm bound, not a proven native check.
                n = integer(key,'variable ID',0,MAX_VARIABLES-1)
                parts = fields(value)
                if not parts[0] or len(parts)>2:
                    raise ValueError('Expected name[,initial]')
                initial = integer(parts[1],'initial state') != 0 if len(parts)==2 else False
                self.variables[n] = Variable(parts[0],initial)
            except ValueError as exc:
                self.diagnostics.append(f'Variable {key}: {exc}')
        if len(self.raw['VariableNames']) > MAX_VARIABLES:
            self.diagnostics.append('VariableNames enumeration exceeds 50 entries')
        for key in self.raw['Triggers']:
            for section in ('Events','Actions'):
                if key not in self.raw[section]:
                    self.diagnostics.append(f'Native trigger {key}: missing {section} record')
        if self.enabled:
            self._load_script(map_data.ini)

    @staticmethod
    def _cell(map_data, encoded, zero_missing=False):
        n = integer(encoded,'cell',0,511511)
        if zero_missing and n==0:
            raise ValueError('Unset waypoint')
        raw = (n%1000,n//1000)
        if max(raw)>511 or raw not in map_data.tiles:
            raise ValueError(f'Cell {raw} outside loaded terrain')
        return map_data.normalize(*raw)

    def _load_script(self, ini):
        declared = ini.section('ChronoStormTriggers')
        conditions = ini.section('ChronoStormEvents')
        effects = ini.section('ChronoStormActions')
        if not declared:
            raise ValueError('RB10 mission enabled without ChronoStormTriggers')
        if len(declared)>256:
            raise ValueError('RB10 supports at most 256 custom triggers')
        if set(declared)!=set(conditions) or set(declared)!=set(effects):
            raise ValueError('Custom trigger/event/action IDs must match exactly')
        for key, mode in declared.items():
            mode = mode.casefold()
            if mode not in ('once','edge','disabled'):
                raise ValueError(f'{key}: invalid trigger mode {mode}')
            events = tuple(self._operation(x,False,declared) for x in conditions[key].split('|'))
            actions = tuple(self._operation(x,True,declared) for x in effects[key].split('|'))
            if len(events)>32 or len(actions)>32:
                raise ValueError(f'{key}: custom record exceeds 32 operations')
            self.triggers[key] = Trigger(key, mode, events, actions)

    def _operation(self, value, action, declared):
        name,*args=fields(value)
        name=name.casefold()
        lengths = ({'set':2,'message':1,'enable':1,'disable':1,'win':0,'lose':0,'bridge':2} if action
                   else {'elapsed':1,'variable':2,'waypoint':2,'celltag':2,'house_empty':1,'always':0,'bridge_intact':2})
        if name not in lengths or len(args)!=lengths[name] or any(not a for a in args):
            raise ValueError(f'Unsupported or malformed RB10 operation: {value!r}')
        if name in ('set','variable'):
            n=integer(args[0],'variable ID',0,49)
            if n not in self.variables:
                raise ValueError(f'Undefined mission variable {n}')
            args=[n,bool(integer(args[1],'boolean',0,1))]
        elif name in ('bridge','bridge_intact'):
            n=integer(args[0],'bridge waypoint',0,MAX_WAYPOINT)
            if n not in self.waypoints:
                raise ValueError(f'Undefined bridge waypoint {n}')
            args=[n,bool(integer(args[1],'bridge intact',0,1))]
        elif name=='elapsed':
            args=[seconds(args[0])]
        elif name=='waypoint':
            n=integer(args[1],'waypoint',0,MAX_WAYPOINT)
            if n not in self.waypoints:
                raise ValueError(f'Undefined waypoint {n}')
            args=[args[0].casefold(),n]
        elif name=='celltag':
            args=[a.casefold() for a in args]
            if args[1] not in self.cell_tags.values():
                raise ValueError(f'Undefined cell tag {args[1]}')
        elif name in ('enable','disable'):
            args=[args[0].casefold()]
            if args[0] not in declared:
                raise ValueError(f'Undefined trigger {args[0]}')
        elif name=='house_empty':
            args=[args[0].casefold()]
        return Operation(name,tuple(args))


class CampaignSession(MatchSession):
    """MatchOverlay-compatible mission session with deterministic trigger ticks."""
    def __init__(self, player, scenario, economy):
        names = {h.name.casefold():h.name for h in economy.houses.values()}
        for actor in economy.world.units + economy.world.buildings:
            names.setdefault(actor.owner.casefold(), actor.owner)
        owners = tuple(name for key,name in names.items()
                       if key not in (player.casefold(),'neutral','special',''))
        super().__init__(player,owners)
        self.scenario = scenario
        self.economy = economy
        self.variables = {n:v.initial for n,v in scenario.variables.items()}
        self.enabled = {k:t.mode!='disabled' for k,t in scenario.triggers.items()}
        self.fired = set()
        self.previous = {k:False for k in scenario.triggers}
        self.log = []
        self._initialized = False
        self._known_houses = set(names)
        for trigger in scenario.triggers.values():
            for operation in trigger.events+trigger.actions:
                if operation.name in ('bridge','bridge_intact'):
                    bridge_cell=scenario.waypoints[operation.args[0]]
                    decks=getattr(getattr(economy.world,'map',None),'bridges',None)
                    if decks is None or bridge_cell not in decks.cells:
                        raise ValueError(f'Waypoint {operation.args[0]} does not identify a validated bridge')
            for event in trigger.events:
                if event.name in ('waypoint','celltag','house_empty') and event.args[0] not in self._known_houses:
                    raise ValueError(f'Unknown mission house {event.args[0]}')

    @staticmethod
    def _units_on(world, owner, cells):
        return any(u.health>0 and u.owner.casefold()==owner and
                   u.movement.cell in cells for u in world.units)

    def _test(self,event,world,variables):
        n,a=event.name,event.args
        if n=='always': return True
        if n=='bridge_intact': return world.map.bridges.intact(self.scenario.waypoints[a[0]])==a[1]
        if n=='elapsed': return self.elapsed+1e-9>=a[0]
        if n=='variable': return variables[a[0]]==a[1]
        if n=='waypoint': return self._units_on(world,a[0],{self.scenario.waypoints[a[1]]})
        if n=='celltag':
            return self._units_on(world,a[0],{c for c,t in self.scenario.cell_tags.items() if t==a[1]})
        if n=='house_empty':
            return not any(e.health>0 and e.owner.casefold()==a[0] for e in world.units+world.buildings)
        raise AssertionError(n)

    def _act(self,action):
        n,a=action.name,action.args
        if n=='set': self.variables[a[0]]=a[1]
        elif n=='message':
            self.economy.message=a[0]
        elif n in ('enable','disable'):
            self.enabled[a[0]]=n=='enable'
            self.previous[a[0]]=False
        elif n=='bridge':
            self.economy.world.set_bridge_intact(self.scenario.waypoints[a[0]],a[1])
        elif n in ('win','lose'):
            self.result='victory' if n=='win' else 'defeat'

    def advance(self,world,dt):
        if not self.active:
            return self.result
        dt=seconds(dt)
        # EngineCore calls advance twice per frame (second call dt=0).
        # Run exactly one trigger tick for a positive simulation step.
        if not dt and self._initialized:
            return self.result
        self._initialized=True
        self.elapsed+=dt
        snapshot=dict(self.variables)
        ready=[]
        for key,trigger in self.scenario.triggers.items():
            if not self.enabled[key] or key in self.fired:
                continue
            condition=all(self._test(ev,world,snapshot) for ev in trigger.events)
            if condition and not self.previous[key]:
                ready.append(key)
            self.previous[key]=condition
        # Stable file order. Events read the pre-action snapshot, so chained
        # effects cannot recursively execute in the same tick.
        for key in ready:
            if not self.enabled[key]:
                continue
            trigger=self.scenario.triggers[key]
            if trigger.mode in ('once','disabled'):
                self.fired.add(key)
                self.enabled[key]=False
            self.log.append((self.elapsed,key))
            # Bounded diagnostic history.
            if len(self.log)>1024:
                del self.log[:-1024]
            for action in trigger.actions:
                self._act(action)
                if self.result!='playing':
                    break
            if self.result!='playing':
                break
        return self.result

    @property
    def next_mission(self):
        return self.scenario.next_scenario if self.result=='victory' else ''

    def choices(self):
        # Reuse the existing overlay; no automatic campaign transition yet.
        return super().choices()


def create_campaign_session(map_data,economy):
    if not map_data.ini.get_bool('ChronoStormScenario','Enabled',False):
        return None
    return CampaignSession(economy.player.name,ScenarioData(map_data),economy)
