"""Building catalog and shared SHP factory, with a visible diagnostic fallback."""
import struct
from game.entities.building import Building
from game.entities.faction_palette import faction_palette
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
    def __init__(self, registry, assets, palette, specs, strict=False, theater='TEMPERATE'):
        self.registry = registry
        self.strict = strict
        self.theater = theater
        self.assets = assets
        self.palette = palette
        self.specs = specs
        self.sprites = {}
        self.animations = {}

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
        cache_key=(key,owner.casefold())
        palette=faction_palette(self.palette,owner)
        if cache_key not in self.sprites:
            names = [key]
            if len(key)>2 and key[1]=='a':
                letter = {'TEMPERATE':'t','SNOW':'a','URBAN':'u','NEWURBAN':'n','DESERT':'d','LUNAR':'l'}.get(self.theater,'t')
                names = [key[0]+letter+key[2:], key[0]+'g'+key[2:], key]
            data = next((d for n in names if (d:=self.assets.get_file(n+'.shp'))),None)
            if not data and self.strict:
                raise FileNotFoundError('Building art: '+', '.join(n+'.shp' for n in names))
            try:
                self.sprites[cache_key] = ShpParser(data,palette) if data else None
            except (ValueError,IndexError,EOFError,struct.error) as exc:
                if self.strict: raise ValueError(f'Invalid building art {image}: {exc}') from exc
                self.sprites[cache_key] = None
        if self.strict and (not self.sprites[cache_key] or not self.sprites[cache_key].frames or not self.sprites[cache_key].frames[0].get_bounding_rect().width):
            raise ValueError(f'Empty building art {image}')
        building = Building(self.sprites[cache_key],x,y,*spec.foundation)
        building.build_spec = spec
        building.owner = owner
        if self.registry:
            try:
                t = self.registry.get(identifier)
                building.max_health = building.health = t.strength
                building.armor = t.armor
            except KeyError:
                pass
        if self.registry:
            art=self.registry.art.section(self.registry.rules.get_string(identifier,'Image',identifier))
            if cache_key not in self.animations:
                layers=[]
                for tag in ('activeanim','activeanimtwo','activeanimthree','activeanimfour'):
                    anim=art.get(tag)
                    if not anim: continue
                    a=self.registry.art.section(anim)
                    image=(a.get('image') or anim).lower().removesuffix('.shp')
                    names=[image]
                    if len(image)>2 and image[1]=='a':
                        letter={'TEMPERATE':'t','SNOW':'a','URBAN':'u','NEWURBAN':'n','DESERT':'d','LUNAR':'l'}.get(self.theater,'t')
                        names=[image[0]+letter+image[2:],image[0]+'g'+image[2:],image]
                    raw=next((d for n in names if (d:=self.assets.get_file(n+'.shp'))),None)
                    if not raw: continue
                    try:
                        frames=ShpParser(raw,palette).frames
                        start=max(0,int(a.get('start','0')))
                        end=min(len(frames)-1,int(a.get('end',len(frames)-1)))
                        rate=max(1,int(a.get('rate','15')))
                        dx=int(art.get(tag+'x','0'));dy=int(art.get(tag+'y','0'))
                        if start<=end: layers.append((frames[start:end+1],rate,dx,dy))
                    except (ValueError,IndexError,EOFError,struct.error): continue
                self.animations[cache_key]=layers
            building.animation_layers=self.animations[cache_key]
        return building
