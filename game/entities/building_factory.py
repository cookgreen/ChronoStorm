"""Building catalog and shared SHP factory, with a visible diagnostic fallback."""
import struct
from game.entities.building import Building
from game.world.economy import BuildSpec
from parsers.shp_parser import ShpParser

DEMO = (
    BuildSpec('NACNST','building',0,1,(3,3),0,'BuildingType',name='Construction yard'),
    BuildSpec('NAPOWR','building',600,5,(2,2),150,prerequisites=(),name='Power plant'),
    BuildSpec('NAHAND','building',500,5,(2,2),-10,'InfantryType',('POWER',),name='Barracks'),
    BuildSpec('NAREFN','building',2000,8,(3,3),-50,prerequisites=('POWER',),refinery=True,name='Refinery'),
    BuildSpec('E2','infantry',100,2,prerequisites=('BARRACKS',),name='Conscript'),
    BuildSpec('GACNST','building',0,1,(3,3),0,'BuildingType',name='Construction yard'),
    BuildSpec('GAREFN','building',2000,8,(3,3),-50,refinery=True,name='Refinery'),
)


def catalog(registry, demo=False):
    specs = {s.id.casefold():s for s in DEMO} if demo else {}
    if registry is None:
        return specs
    for t in registry.types.values():
        if t.category not in ('building','infantry','vehicle'):
            continue
        r = registry.rules.section(t.id)
        def integer(key, default):
            try:
                return int(r.get(key,default))
            except (TypeError,ValueError):
                return default
        specs[t.id.casefold()] = BuildSpec(
            t.id,t.category,t.cost,max(1,t.cost/120),t.foundation,
            integer('power',0),r.get('factory',''),t.prerequisite,
            t.tech_level,t.owners,
            r.get('refinery','no').casefold() in ('yes','true','1')
            or t.id.casefold() in ('garefn','narefn'),t.name)
    return specs


class BuildingFactory:
    def __init__(self, registry, assets, palette, specs):
        self.registry = registry
        self.assets = assets
        self.palette = palette
        self.specs = specs
        self.sprites = {}

    def create(self, identifier, x, y, owner):
        spec = self.specs[identifier.casefold()]
        if spec.category != 'building':
            raise ValueError('Not a building')
        image = identifier
        if self.registry:
            try:
                image = self.registry.get(identifier).image
            except KeyError:
                pass
        key = image.lower().removesuffix('.shp')
        if key not in self.sprites:
            names = [key]
            if len(key)>2 and key[1]=='a':
                names.insert(0,key[0]+'g'+key[2:])
            data = next((d for n in names if (d:=self.assets.get_file(n+'.shp'))),None)
            try:
                self.sprites[key] = ShpParser(data,self.palette) if data else None
            except (ValueError,IndexError,EOFError,struct.error):
                self.sprites[key] = None
        building = Building(self.sprites[key],x,y,*spec.foundation)
        building.build_spec = spec
        building.owner = owner
        if self.registry:
            try:
                t = self.registry.get(identifier)
                building.max_health = building.health = t.strength
                building.armor = t.armor
            except KeyError:
                pass
        return building
