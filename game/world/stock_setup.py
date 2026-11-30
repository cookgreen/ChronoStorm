"""Validated skirmish setup shared by CLI, menu and engine."""
from dataclasses import dataclass

FACTIONS=('Soviet','Allied')
DIFFICULTIES={'easy':8,'normal':5,'hard':3}
COLORS=((230,42,35),(40,112,240),(221,181,46),(54,180,83),
        (170,81,209),(35,195,195),(235,132,45),(220,220,220))

def faction_of(owner):
    return owner.split(':',1)[0]

def owner_color(owner):
    faction=faction_of(owner)
    if faction not in FACTIONS: return None
    if ':' in owner:
        try: index=int(owner.split(':',1)[1])
        except ValueError: return None
        return COLORS[index] if 2<=index<len(COLORS) else None
    return COLORS[FACTIONS.index(faction)]

@dataclass(frozen=True)
class StockSetup:
    faction: str='Soviet'
    spawn: int|None=None
    opponents: int=1
    credits: int=10000
    difficulty: str='normal'

    def __post_init__(self):
        if self.faction not in FACTIONS: raise ValueError('Invalid faction')
        if self.spawn is not None and (type(self.spawn) is not int or not 0<=self.spawn<8):
            raise ValueError('Spawn must be a waypoint ID 0..7')
        if type(self.opponents) is not int or not 1<=self.opponents<=7:
            raise ValueError('Opponents must be 1..7')
        if type(self.credits) is not int or not 500<=self.credits<=20000:
            raise ValueError('Credits must be 500..20000')
        if self.difficulty not in DIFFICULTIES: raise ValueError('Invalid difficulty')

def valid_starts(data):
    result={};used=set()
    for i,c in sorted(data.waypoints.items()):
        if 0<=i<8 and c in data.tiles and c not in used:
            result[i]=data.normalize(*c)
            used.add(c)
    return result

def assign_starts(starts,setup,max_players=8):
    if setup.opponents+1>min(len(starts),max_players):
        raise ValueError('Not enough map starting positions')
    player=min(starts) if setup.spawn is None else setup.spawn
    if player not in starts: raise ValueError('Selected waypoint is not available')
    chosen=[player]
    while len(chosen)<=setup.opponents:
        # Maximize distance from the nearest already allocated start.
        chosen.append(max((i for i in starts if i not in chosen),
            key=lambda i:(min(abs(starts[i][0]-starts[j][0])+abs(starts[i][1]-starts[j][1]) for j in chosen),-i)))
    enemy='Allied' if setup.faction=='Soviet' else 'Soviet'
    owners=[setup.faction,enemy]+[f'{enemy}:{i}' for i in range(2,setup.opponents+1)]
    return [(owner,starts[i]) for owner,i in zip(owners,chosen)]

def elimination(world,player,opponents):
    alive={e.owner.casefold() for e in world.units+world.buildings if e.health>0}
    p=player.casefold() in alive
    e=any(o.casefold() in alive for o in opponents)
    return 'playing' if p and e else 'victory' if p else 'defeat' if e else 'draw'
