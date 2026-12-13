"""Rules/art definitions, independent of rendering and gameplay."""
from dataclasses import dataclass
from game.entities.animation import Sequence
from game.entities.building_geometry import BuildingArtMetadata
from game.entities.mobile_art import MobileMetadata
from parsers.ini_parser import IniParser


def integer(section, key, default):
    try:
        return int(section.get(key, default))
    except (ValueError, TypeError):
        return default


def csv(value):
    return tuple(part.strip() for part in value.split(',') if part.strip())


def sequence(value, default):
    try:
        start, count, stride = (int(x.strip()) for x in value.split(',')[:3])
        if start < 0 or count <= 0 or stride < 0:
            return default
        return Sequence(start, count, stride)
    except (ValueError, AttributeError):
        return default


@dataclass(frozen=True)
class EntityType:
    id: str
    category: str
    image: str
    name: str
    strength: int
    speed: int
    cost: int
    tech_level: int
    armor: str
    owners: tuple
    prerequisite: tuple
    primary: str
    secondary: str
    voxel: bool
    foundation: tuple
    ready: Sequence
    walk: Sequence | None
    fire: Sequence | None = None
    turn_rate: int = 5
    speed_type: str = 'track'
    sight: int = 5
    cloaked: bool = False
    detector: bool = False
    turret: bool = False
    turret_offset: int = 0
    building_art: BuildingArtMetadata | None = None
    mobile_art: MobileMetadata | None = None
    shadow_index: int = 0


class TypeRegistry:
    groups = {'InfantryTypes': 'infantry', 'VehicleTypes': 'vehicle',
              'BuildingTypes': 'building', 'AircraftTypes': 'aircraft'}

    def __init__(self, rules, art):
        self.rules = rules
        self.art = art
        self.types = {}
        for group, category in self.groups.items():
            for identifier in rules.section(group).values():
                if not identifier or not rules.section(identifier):
                    continue
                r = rules.section(identifier)
                image_key = r.get('image') or identifier
                a = art.section(image_key)
                image = a.get('image') or image_key
                seq = art.section(a.get('sequence', ''))
                building_art = BuildingArtMetadata.from_art(a) if category == 'building' else None
                if building_art is not None:
                    foundation = building_art.foundation.dimensions
                else:
                    try:
                        width, height = map(int, a.get('foundation', '1x1').lower().split('x'))
                        foundation = (max(1, width), max(1, height))
                    except ValueError:
                        foundation = (1, 1)
                entry = EntityType(
                    identifier, category, image, r.get('name', identifier),
                    max(1, integer(r, 'strength', 100)), max(0, integer(r, 'speed', 0)),
                    max(0, integer(r, 'cost', 0)), integer(r, 'techlevel', -1),
                    r.get('armor', 'none'), csv(r.get('owner', '')),
                    csv(r.get('prerequisite', '')), r.get('primary', ''),
                    r.get('secondary', ''), a.get('voxel', 'no').lower() in ('yes', 'true', '1'),
                    foundation, sequence(seq.get('ready'), Sequence()),
                    sequence(seq.get('walk'), None),
                    sequence(seq.get('fireup'), None),
                    max(1,integer(r,'rot',5)),r.get('speedtype','track').casefold(),
                    max(1,min(20,integer(r,'sight',5))),
                    r.get('cloakable','no').casefold()=='yes',
                    r.get('sensors','no').casefold()=='yes',
                    r.get('turret','no').casefold()=='yes',integer(a,'turretoffset',0), building_art,
                    MobileMetadata.from_ini(category,r,a,seq) if category in ('infantry','vehicle') else None,
                    -1 if a.get('noshadow','no').casefold()=='yes' else integer(a,'shadowindex',0))
                self.types[identifier.casefold()] = entry

    def get(self, identifier):
        return self.types[identifier.casefold()]

    def by_category(self, category):
        return tuple(t for t in self.types.values() if t.category == category)

    @classmethod
    def load(cls, assets, loose_dir='assets/ini', rules_name='rules.ini', art_name='art.ini'):
        return cls(IniParser.load(rules_name, assets, loose_dir),
                   IniParser.load(art_name, assets, loose_dir))
