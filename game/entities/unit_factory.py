"""Instantiate supported SHP infantry, sharing decoded sprite surfaces."""
from game.entities.unit import Unit
from game.entities.faction_palette import faction_palette
from parsers.shp_parser import ShpParser
from game.entities.voxel_sprite import sprite_from_voxel
from parsers.voxel import Vxl


class UnitFactory:
    def __init__(self, registry, assets, palette, lighting=None):
        self.registry = registry
        self.assets = assets
        self.palette = palette
        self.sprites = {}
        self.vpl = None
        self._vpl_checked = False
        self.house_colors={}
        self.house_hsv={}
        from engine.rendering.voxel_lighting import VoxelLighting
        self.lighting=lighting or (VoxelLighting.from_rules(registry.rules) if hasattr(registry,'rules') else VoxelLighting())

    @staticmethod
    def _voxel_palette(data, owner=None, theater_palette=None):
        """Retail models use the theater unit palette; embedded is a fallback."""
        model = Vxl(data)
        if not any(limb.voxels for limb in model.limbs):
            raise ValueError('VXL contains no renderable voxels')
        palette = theater_palette if theater_palette is not None else model.palette
        return faction_palette(palette, owner) if owner else palette

    def create(self, identifier, x, y, owner=None):
        spec = self.registry.get(identifier)
        palette=faction_palette(self.palette,owner) if owner else self.palette
        suffix=':'+owner.casefold() if owner else ''
        if spec.category not in ('infantry','vehicle'):
            raise NotImplementedError(f'{identifier}: unsupported mobile category')
        if spec.voxel:
            key = spec.image.lower().removesuffix('.vxl')
            if key+'.vxl'+suffix not in self.sprites:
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
                # HARV may have a separate authored weapon part even when
                # the Rules turret flag is not set. Keep its body model intact.
                armed_harvester=spec.id.casefold()=='harv'
                layered=spec.turret or armed_harvester
                if not self._vpl_checked:
                    from parsers.vpl import Vpl
                    raw=self.assets.get_file('voxels.vpl')
                    if raw: self.vpl=Vpl(raw)
                    else: print('VPL absent: ordered raster uses unshaded palette indices')
                    self._vpl_checked=True
                from engine.rendering.palette_remap import remap_palette,house_rgb
                from game.world.stock_setup import owner_color
                voxel_palette = self._voxel_palette(vxl, None, self.palette)
                if owner:
                    base=self.house_colors.get(owner.casefold())
                    if base is None:
                        base=owner_color(owner)
                        if hasattr(self.registry,'rules'): base=house_rgb(self.registry.rules,owner,base)
                    first,last=(self.vpl.first_remap,self.vpl.last_remap) if self.vpl else (16,31)
                    if self.lighting.native_remap and (first,last)==(16,31):
                        from engine.rendering.native_remap import apply,parse_hsv,from_rgb
                        hsv=self.house_hsv.get(owner.casefold())
                        if hsv is None and owner.casefold() not in self.house_colors and hasattr(self.registry,'rules'):
                            name=self.registry.rules.get_string(owner,'Color','')
                            raw=self.registry.rules.get_string('Colors',name,'') if name else ''
                            if raw: hsv=parse_hsv(raw)
                        if hsv is None and base is not None: hsv=from_rgb(base)
                        voxel_palette=apply(voxel_palette,hsv,first,last)
                    else:
                        voxel_palette=remap_palette(voxel_palette,base,first,last,saturation=self.lighting.remap_saturation)
                self.sprites[key+'.vxl'+suffix] = sprite_from_voxel(vxl,hva,voxel_palette,
                    turret=part('tur') if layered else None,
                    barrel=part('barl') if layered else None,turret_offset=spec.turret_offset,vpl=self.vpl,lighting=self.lighting,shadow_index=getattr(spec,'shadow_index',0))
            u=Unit(self.sprites[key+'.vxl'+suffix],x,y,speed=max(.1,spec.speed/2),unit_type=spec)
            u.owner_art=lambda name:self.create(identifier,x,y,name).shp
            return u
        key = spec.image.lower()
        filename = key if key.endswith('.shp') else key + '.shp'
        if filename+suffix not in self.sprites:
            data = self.assets.get_file(filename)
            if not data:
                raise FileNotFoundError(filename)
            sprite = ShpParser(data, palette)
            if not sprite.frames:
                raise ValueError(f'No frames in {filename}')
            self.sprites[filename+suffix] = sprite
        # Temporary conversion; authentic locomotor timing is a later milestone.
        speed = max(0.1, spec.speed / 2) if spec.speed else 2.0
        u=Unit(self.sprites[filename+suffix], x, y, walk_sequence=spec.walk,
                    ready_sequence=spec.ready, speed=speed, unit_type=spec)
        u.owner_art=lambda name:self.create(identifier,x,y,name).shp
        return u
