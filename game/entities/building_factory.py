"""Original-resource building art, buildup and Art.ini animation loading."""
import struct
from dataclasses import replace

from game.entities.animation import AnimationTrack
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
        self.theater = theater.upper()
        self.assets = assets
        self.palette = palette
        self.specs = specs
        self.sprites = {}
        self.animations = {}
        self.buildups = {}
        self.buildup_duration = 1.5
        if registry is not None:
            try:
                minutes = float(registry.rules.section('General').get('builduptime', '.05'))
                if minutes > 0:
                    self.buildup_duration = min(2.0, max(.6, minutes * 60.0))
            except (TypeError, ValueError):
                pass

    def _theater_names(self, image):
        key = image.lower().removesuffix('.shp')
        letter = {
            'TEMPERATE':'t', 'SNOW':'a', 'URBAN':'u',
            'NEWURBAN':'n', 'DESERT':'d', 'LUNAR':'l'
        }.get(self.theater, 't')
        if len(key) > 2 and key[1] == 'a':
            return (key[0] + letter + key[2:], key[0] + 'g' + key[2:], key)
        return (key,)

    def _load_sprite(self, image, palette, owner):
        if not image:
            return None
        key = image.lower().removesuffix('.shp')
        cache_key = (key, owner.casefold())
        if cache_key not in self.sprites:
            names = self._theater_names(key)
            data = next((d for name in names if (d := self.assets.get_file(name + '.shp'))), None)
            if data is None:
                self.sprites[cache_key] = None
            else:
                try:
                    self.sprites[cache_key] = ShpParser(data, palette)
                except (ValueError, IndexError, EOFError, struct.error) as exc:
                    if self.strict:
                        raise ValueError(f'Invalid SHP art {image}: {exc}') from exc
                    self.sprites[cache_key] = None
        return self.sprites[cache_key]

    @staticmethod
    def _integer(section, key, default=0):
        try:
            return int(section.get(key, default))
        except (TypeError, ValueError):
            return default

    @staticmethod
    def _boolean(section, key, default=False):
        value = section.get(key)
        if value is None:
            return default
        return value.casefold() in ('yes', 'true', '1')

    def _load_buildup(self, art, palette, owner):
        name = art.get('buildup', '').strip()
        if not name:
            return ()
        cache_key = (name.casefold(), owner.casefold())
        if cache_key not in self.buildups:
            sprite = self._load_sprite(name, palette, owner)
            if sprite is None or not sprite.frames:
                self.buildups[cache_key] = ()
            elif sprite.has_shadow_frames:
                # The SHP parser has already paired the second-half shadow set.
                self.buildups[cache_key] = tuple(sprite.frames)
            else:
                # The decoder has not identified a shadow half: do not
                # throw away potentially valid construction frames.
                self.buildups[cache_key] = tuple(sprite.frames)
        return self.buildups[cache_key]

    def _load_active_animations(self, art_key, art, palette, owner):
        cache_key = (art_key.casefold(), owner.casefold())
        if cache_key in self.animations:
            return self.animations[cache_key]

        tracks = []
        seen = set()
        # Special/super animations are action-specific, not idle decorations.
        for tag in ('idleanim', 'activeanim', 'activeanimtwo', 'activeanimthree',
                    'activeanimfour', 'productionanim'):
            anim = art.get(tag)
            if not anim or (tag,anim.casefold()) in seen:
                continue
            seen.add((tag,anim.casefold()))

            def load_track(name, role):
                anim_art = self.registry.art.section(name)
                image = (anim_art.get('image') or name).strip()
                sprite = self._load_sprite(image,palette,owner)
                if sprite is None or not sprite.frames:
                    return None
                start = max(0,self._integer(anim_art,'start',0))
                loop_start = self._integer(anim_art,'loopstart') if 'loopstart' in anim_art else None
                # Retail LoopEnd is exclusive; the generic AnimationTrack uses inclusive indices.
                loop_end = self._integer(anim_art,'loopend')-1 if 'loopend' in anim_art else None
                end = self._integer(anim_art,'end',loop_end if loop_end is not None else start)
                rate_ms = self._integer(anim_art,'rate',200)
                rate = 60000/max(1,rate_ms) if rate_ms>0 else 0
                return AnimationTrack(
                    frames=tuple(sprite.frames),start=start,end=end,
                    loop_start=loop_start,loop_end=loop_end,
                    loop_count=self._integer(anim_art,'loopcount',0),rate=rate,
                    offset_x=self._integer(art,tag+'x',0),
                    offset_y=self._integer(art,tag+'y',0),
                    z_adjust=self._integer(art,tag+'zadjust',0),
                    y_sort=self._integer(art,tag+'ysort',0),
                    powered=self._boolean(art,tag+'powered',tag!='idleanim'),
                    powered_light=self._boolean(art,tag+'poweredlight',False),
                    layer=anim_art.get('layer','ground').casefold(),role=role,
                )

            role = 'production' if tag=='productionanim' else 'idle' if tag=='idleanim' else 'active'
            track=load_track(anim,role)
            if track is not None:
                damaged=art.get(tag+'damaged')
                if damaged:
                    track=replace(track,damaged=load_track(damaged,role))
                tracks.append(track)
        self.animations[cache_key] = tuple(tracks)
        return self.animations[cache_key]

    def create(self, identifier, x, y, owner):
        spec = self.specs[identifier.casefold()]
        if spec.category != 'building':
            raise ValueError('Not a building')
        type_info = self.registry.get(identifier) if self.registry else None
        image = type_info.image if type_info else identifier
        art_key = (self.registry.rules.section(identifier).get('image') or identifier) if self.registry else identifier
        art = self.registry.art.section(art_key) if self.registry else {}
        palette = faction_palette(self.palette, owner)

        body = self._load_sprite(image, palette, owner)
        if self.strict and (body is None or not body.frames or not body.frames[0].get_bounding_rect().width):
            raise FileNotFoundError('Building art: ' + ', '.join(self._theater_names(image)))

        buildup_frames = self._load_buildup(art, palette, owner) if self.registry else ()
        # Separate queue build time from the short placement animation.
        buildup_duration = min(self.buildup_duration, max(.45,len(buildup_frames)/18.0))

        tracks = self._load_active_animations(art_key, art, palette, owner) if self.registry else ()
        building = Building(
            body, x, y, *spec.foundation,
            buildup_frames=buildup_frames,
            buildup_duration=buildup_duration,
            animation_layers=tracks,
        )
        bib_name = art.get('bibshape', '').strip()
        if bib_name:
            bib = self._load_sprite(bib_name, palette, owner)
            if bib and bib.frames:
                building.bib_image = bib.frames[0]
            else:
                print(f'Missing building bib: {identifier}: {bib_name}')
        building.bib_offset = (self._integer(art, 'bibx', 0), self._integer(art, 'biby', 0))
        building.simple_damage = self._boolean(art,'simpledamage',True)
        building.build_spec = spec
        building.owner = owner
        if type_info:
            building.max_health = building.health = type_info.strength
            building.armor = type_info.armor
        return building
