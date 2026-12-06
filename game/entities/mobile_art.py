"""RE06/07-derived metadata; render conventions are independent engine policies."""
from dataclasses import dataclass
from math import isfinite, floor
from game.entities.animation import Sequence

SEQUENCE_NAMES = tuple("""Ready Guard Prone Walk FireUp Down Crawl Up FireProne
Idle1 Idle2 Die1 Die2 Die3 Die4 Die5 Tread Swim WetIdle1 WetIdle2 WetDie1
WetDie2 WetAttack Hover Fly Tumble FireFly Deploy Deployed DeployedFire
DeployedIdle Undeploy Cheer Paradrop AirDeathStart AirDeathFalling
AirDeathFinish Panic""".split())
DIRECTION_NAMES = ('N','NE','E','SE','S','SW','W','NW')

def facing16_to_map(value):
    return (((int(value) & 65535) + 128) >> 8) & 255

def map_to_facing16(value):
    if not isinstance(value,int) or not 0 <= value <= 255:
        raise ValueError('Map facing must be 0..255')
    return value << 8

def placement_orientation(kind, fields):
    # Current format: owner,type,health,x,y,subcell,facing for Infantry;
    # Units also consume a placement argument before facing (RE07 reader).
    subcell = facing = None
    try:
        if kind == 'Infantry' and len(fields)>5:
            subcell=int(fields[5])
        idx=6
        if len(fields)>idx:
            v=int(fields[idx])
            map_to_facing16(v)
            facing=v
    except (ValueError,TypeError):
        pass
    return subcell, facing

@dataclass(frozen=True)
class SequenceRecord:
    name: str
    sequence: Sequence
    direction: str | None = None

def sequence_records(section):
    result=[]
    for name in SEQUENCE_NAMES:
        raw=section.get(name.casefold())
        if not raw: continue
        parts=raw.split(',')
        try:
            if len(parts) not in (3,4): raise ValueError()
            start,count,stride=map(int,parts[:3])
            if min(start,stride)<0 or count<=0: raise ValueError()
            direction=parts[3].strip().upper() if len(parts)==4 else None
            if direction and direction not in DIRECTION_NAMES: raise ValueError()
            result.append(SequenceRecord(name,Sequence(start,count,stride),direction))
        except (ValueError,TypeError):
            continue
    return tuple(result)

def resolve_sequence(records,name,total):
    return next((r.sequence for r in records if r.name.casefold()==name.casefold()
                 and r.sequence.valid(total)),None)

def infantry_state(moving, firing, prone=False):
    if moving: return 'Crawl' if prone else 'Walk'
    if firing: return 'FireProne' if prone else 'FireUp'
    return 'Prone' if prone else 'Ready'

def finite_dt(dt):
    dt=float(dt)
    return max(0.,dt) if isfinite(dt) else 0.

def _int(section,key,default=None):
    try: return int(section[key])
    except (KeyError,ValueError,TypeError): return default

@dataclass(frozen=True)
class VehicleArt:
    facings: int | None = None
    standing_frames: int | None = None
    start_stand_frame: int = 0
    walk_frames: int | None = None
    start_walk_frame: int | None = None

    @classmethod
    def from_art(cls, art):
        return cls(_int(art,'facings'),_int(art,'standingframes'),
                   _int(art,'startstandframe',0),_int(art,'walkframes'),
                   _int(art,'startwalkframe'))

    def frame(self,facing,elapsed,moving,total,fps=10):
        # Provisional direction-major layout; use only complete, bounded
        # definitions. Do not guess missing walking/standing frame counts.
        n=self.facings
        count=self.walk_frames if moving else self.standing_frames
        start=self.start_walk_frame if moving else self.start_stand_frame
        if not n or not 1<=n<=64 or not count or count<=0 or start is None or start<0:
            return None
        if start+n*count>total: return None
        direction=floor((facing%8)*n/8+.5)%n
        return start+direction*count+int(finite_dt(elapsed)*fps)%count

@dataclass(frozen=True)
class MobileMetadata:
    sequences: tuple = ()
    vehicle_art: VehicleArt | None = None
    locomotor: str = ''
    harvester: bool = False
    unloading_harvester: str = ''

    @classmethod
    def from_ini(cls, category, rules, art, seq):
        return cls(sequence_records(seq) if category=='infantry' else (),
                   VehicleArt.from_art(art) if category=='vehicle' else None,
                   rules.get('locomotor',''),
                   rules.get('harvester','no').casefold() in ('yes','true','1'),
                   rules.get('unloadingharvester',''))
