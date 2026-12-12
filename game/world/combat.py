"""Data-driven infantry weapons and deterministic single-hit combat."""
from dataclasses import dataclass
from math import hypot, isfinite

ARMORS = ('none','flak','plate','light','medium','heavy','wood','steel',
          'concrete','special_1','special_2')
TICKS_PER_SECOND = 15.0  # provisional RA2 game tick conversion


def number(value, default):
    try:
        result = float(value)
        return result if isfinite(result) else default
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class Warhead:
    id: str
    verses: tuple = (1.0,) * len(ARMORS)
    temporal: bool = False

    def multiplier(self, armor):
        try:
            return self.verses[ARMORS.index(armor.casefold())]
        except (ValueError, IndexError):
            return 1.0


@dataclass(frozen=True)
class Projectile:
    id: str
    ground: bool = True
    air: bool = False
    invisible: bool = False


@dataclass(frozen=True)
class Weapon:
    id: str
    damage: float
    range: float
    cooldown: float
    warhead: Warhead
    projectile: Projectile
    minimum_range: float = 0.0


class WeaponRegistry:
    def __init__(self, rules, types):
        self.weapons = {}
        self.warheads = {}
        self.projectiles = {}
        for spec in types:
            for identifier in (spec.primary, spec.secondary):
                if not identifier or identifier.casefold() in self.weapons:
                    continue
                w = rules.section(identifier)
                if not w:
                    continue
                wh_id = w.get('warhead','')
                p_id = w.get('projectile','')
                wh_data = rules.section(wh_id)
                p_data = rules.section(p_id)
                if not wh_data or not p_data:
                    continue
                verses = []
                for value in wh_data.get('verses','').split(','):
                    value = value.strip()
                    verses.append(max(0.0, number(value[:-1],100)/100
                                      if value.endswith('%') else number(value,1)))
                wh = Warhead(wh_id, tuple((verses+[1.0]*11)[:11]),wh_data.get('temporal','no').casefold() in ('yes','true','1'))
                def flag(key, default):
                    return p_data.get(key,default).casefold() in ('yes','true','1')
                projectile = Projectile(p_id, flag('ag','yes'), flag('aa','no'),
                                        flag('invisible','no'))
                weapon = Weapon(identifier, max(0,number(w.get('damage'),0)),
                                max(0,number(w.get('range'),0)),
                                max(1,number(w.get('rof'),30))/TICKS_PER_SECOND,
                                wh, projectile, max(0,number(w.get('minimumrange'),0)))
                self.warheads[wh_id.casefold()] = wh
                self.projectiles[p_id.casefold()] = projectile
                self.weapons[identifier.casefold()] = weapon

    def get(self, identifier):
        return self.weapons.get(identifier.casefold())


def demo_weapon():
    return Weapon('DemoRifle', 12, 4, 0.6, Warhead('Demo'),
                  Projectile('Demo', invisible=True))


def target_distance(x, y, target):
    # A building is a rectangle of occupied cell centers, not just its anchor.
    tx = min(max(x,target.grid_x),target.grid_x+getattr(target,'width_tiles',1)-1)
    ty = min(max(y,target.grid_y),target.grid_y+getattr(target,'height_tiles',1)-1)
    return hypot(x-tx,y-ty)


def distance(a, b):
    return target_distance(a.grid_x,a.grid_y,b)


def hostile(a, b, allies=()):
    first, second = a.owner.casefold(), b.owner.casefold()
    return (a is not b and first != second
            and first not in ('neutral','special','')
            and second not in ('neutral','special','')
            and (first,second) not in allies and (second,first) not in allies)


def damage_for(weapon, armor):
    return max(0, int(weapon.damage*weapon.warhead.multiplier(armor)+0.5))


def available_weapons(unit, target):
    airborne = bool(getattr(target, "is_airborne", False))
    return [w for w in unit.weapons if (w.projectile.air if airborne else w.projectile.ground)
            and w.range >= w.minimum_range and (damage_for(w,target.armor)>0 or (w.warhead.temporal and w.warhead.multiplier(target.armor)>0))]


def in_range(weapon, distance):
    return weapon.minimum_range <= distance <= weapon.range


@dataclass(frozen=True)
class Shot:
    start: tuple
    end: tuple
    damage: int


def combat_step(units, dt, allies=(), buildings=(), can_see=None):
    """One simulation step. Damage resolves together so mutual kills work."""
    if not isfinite(dt) or dt < 0:
        return []
    live = [u for u in units if u.health > 0]
    targets = live + [b for b in buildings if b.health > 0]
    can_see = can_see or (lambda owner,target: True)
    pending = []
    temporal_active=set()
    live_ids = {id(t) for t in targets}
    # Neutral scenery cannot be attacked under the current hostility rules.
    hostile_targets=[v for v in targets if v.owner.casefold() not in ('neutral','special','')]
    for u in live:
        u.cooldown = max(0.0, u.cooldown-max(0,dt))
        target = u.attack_target
        if id(target) not in live_ids or (target is not None and (not hostile(u,target,allies) or not can_see(u.owner,target) or not available_weapons(u,target))):
            u.attack_target = target = None
        if target is not None and not u.movement.path and any(w.warhead.temporal and in_range(w,distance(u,target)) for w in available_weapons(u,target)):
            temporal_active.add(id(target))
        if u.movement.path or u.cooldown > 1e-9 or not u.weapons:
            continue
        if target is None:
            best_distance=float('inf')
            max_range=max(w.range for w in u.weapons)
            for v in hostile_targets:
                if not hostile(u,v,allies): continue
                d=distance(u,v)
                if d>max_range or d>=best_distance: continue
                if any(in_range(w,d) for w in available_weapons(u,v)) and can_see(u.owner,v):
                    target=v;best_distance=d
        if target is None:
            continue
        d = distance(u,target)
        weapon = next((w for w in available_weapons(u,target) if in_range(w,d)),None)
        if weapon is None:
            continue
        if u.cooldown > 1e-9:
            continue
        u.face_target(target)
        if u.fire_sequence:
            u.fire_time = u.fire_sequence.count/u.fire_sequence.fps
        damage = damage_for(weapon,target.armor)
        u.cooldown = weapon.cooldown
        if weapon.warhead.temporal:
            temporal_active.add(id(target))
            u.attack_target=target
            # Approximate erasure charge: repeated temporal hits, not normal explosive damage.
            target.temporal_progress=getattr(target,'temporal_progress',0)+max(1,damage)
            if target.temporal_progress>=target.health:
                pending.append((target,Shot((u.grid_x,u.grid_y),(target.grid_x,target.grid_y),int(target.health))))
            else:
                pending.append((target,Shot((u.grid_x,u.grid_y),(target.grid_x,target.grid_y),0)))
        else:
            pending.append((target,Shot((u.grid_x,u.grid_y),(target.grid_x,target.grid_y),damage)))
    for target in targets:
        if id(target) not in temporal_active and hasattr(target,'temporal_progress'):
            target.temporal_progress=0
    for target,shot in pending:
        target.health = max(0,target.health-shot.damage)
    return [shot for _,shot in pending]
