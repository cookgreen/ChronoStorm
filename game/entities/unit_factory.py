"""Instantiate supported SHP infantry, sharing decoded sprite surfaces."""
from game.entities.unit import Unit
from parsers.shp_parser import ShpParser


class UnitFactory:
    def __init__(self, registry, assets, palette):
        self.registry = registry
        self.assets = assets
        self.palette = palette
        self.sprites = {}

    def create(self, identifier, x, y):
        spec = self.registry.get(identifier)
        if spec.category != 'infantry' or spec.voxel:
            raise NotImplementedError(f'{identifier}: only SHP infantry supported')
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
