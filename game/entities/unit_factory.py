"""Instantiate supported SHP infantry, sharing decoded sprite surfaces."""
from game.entities.unit import Unit
from parsers.shp_parser import ShpParser
from game.entities.voxel_sprite import sprite_from_voxel


class UnitFactory:
    def __init__(self, registry, assets, palette):
        self.registry = registry
        self.assets = assets
        self.palette = palette
        self.sprites = {}

    def create(self, identifier, x, y):
        spec = self.registry.get(identifier)
        if spec.category not in ('infantry','vehicle'):
            raise NotImplementedError(f'{identifier}: unsupported mobile category')
        if spec.voxel:
            key = spec.image.lower().removesuffix('.vxl')
            if key+'.vxl' not in self.sprites:
                vxl = self.assets.get_file(key+'.vxl')
                hva = self.assets.get_file(key+'.hva')
                if not vxl or not hva:
                    raise FileNotFoundError(key+'.vxl/.hva')
                def part(suffix):
                    geometry = self.assets.get_file(key+suffix+'.vxl')
                    if not geometry: return None
                    motion = self.assets.get_file(key+suffix+'.hva')
                    if not motion: raise FileNotFoundError(key+suffix+'.hva')
                    return geometry,motion
                self.sprites[key+'.vxl'] = sprite_from_voxel(vxl,hva,self.palette,
                    turret=part('tur') if spec.turret else None,
                    barrel=part('barl') if spec.turret else None,turret_offset=spec.turret_offset)
            return Unit(self.sprites[key+'.vxl'],x,y,speed=max(.1,spec.speed/2),unit_type=spec)
        key = spec.image.lower()
        filename = key if key.endswith('.shp') else key + '.shp'
        if filename not in self.sprites:
            data = self.assets.get_file(filename)
            if not data:
                raise FileNotFoundError(filename)
            sprite = ShpParser(data, self.palette)
            if not sprite.frames:
                raise ValueError(f'No frames in {filename}')
            self.sprites[filename] = sprite
        # Temporary conversion; authentic locomotor timing is a later milestone.
        speed = max(0.1, spec.speed / 2) if spec.speed else 2.0
        return Unit(self.sprites[filename], x, y, walk_sequence=spec.walk,
                    ready_sequence=spec.ready, speed=speed, unit_type=spec)
