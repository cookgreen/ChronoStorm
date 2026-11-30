import pygame
import os
import sys
import ra2mix
from config.config_loader import game_config
from game.world.world import World
from game.world.base_controller import BaseController
from game.world.economy import footprint
from game.entities.building_factory import BuildingFactory, catalog
from game.world.combat import WeaponRegistry, demo_weapon
from game.world.terrain import TerrainAtlas
from parsers.map_parser import MapData
from game.entities.unit import Unit
from game.entities.animation import Sequence
from game.entities.type_registry import TypeRegistry
from game.entities.unit_factory import UnitFactory
from game.entities.building import Building
from game.world.map import IsometricMap
from game.ui.ui_manager import UIManager
from parsers.pal_parser import PalParser
from parsers.shp_parser import ShpParser
from parsers.mix_parser import MixParser
from engine.asset_manager import AssetManager

class EngineCore:
    def __init__(self, map_path=None):
        pygame.init()
        win_cfg = game_config.settings["window"]
        self.screen = pygame.display.set_mode((win_cfg["width"], win_cfg["height"]), pygame.FULLSCREEN | pygame.SRCALPHA)
        pygame.display.set_caption("ChronoStorm Engine")
        self.clock = pygame.time.Clock()
        self.fps = win_cfg["fps"]
        self.running = True
        self.drag_start = None
        self.drag_additive = False
        
        self.font = pygame.font.SysFont("arial", 18)
        

        print("Loading Assets...")
        
        self.assets = AssetManager()
        
        ra2_mix_filepath = "assets/mix/ra2.mix" 
        lang_mix_filepath = "assets/mix/lang.mix" 
        ra2md_mix_filepath = "assets/mix/ra2md.mix" 
        langmd_mix_filepath = "assets/mix/langmd.mix" 
        
        # 1. 挂载根目录的主干包
        self.assets.mount_from_filepath(ra2_mix_filepath, "ra2.mix")
        
        sub_mixes = ["cache.mix", "conquer.mix", "generic.mix", "isogen.mix", 
                     "isosnow.mix", "isosnow.mix", "isotemp.mix", "isourb.mix",
                     "load.mix", "local.mix", "netural.mix", "sidec01.mix", "sidec02.mix",
                     "sidenc01.mix", "sidenc02.mix", "sno.mix", "snow.mix", "tem.mix",
                     "temperat.mix", "urb.mix", "urban.mix"]
        for mix_name in sub_mixes:
            mix_bytes = self.assets.get_file(mix_name)
            if mix_bytes:
                self.assets.mount_from_bytes(mix_bytes, mix_name)
        
        sidebar_pal_bytes = self.assets.get_file("sidebar.pal")
        unittem_pal_bytes = self.assets.get_file("unittem.pal")
        isotem_pal_bytes = self.assets.get_file("unittem.pal")
        cons_shp_bytes = self.assets.get_file("cons.shp")
        ngpowr_shp_bytes = self.assets.get_file("ngpowr.shp")
        ngcnst_shp_bytes = self.assets.get_file("ngcnst.shp")
        ggcnst_shp_bytes = self.assets.get_file("ggcnst.shp")
        ggrefn_shp_bytes = self.assets.get_file("ggrefn.shp")

        self.sidebar_pal = PalParser(sidebar_pal_bytes)
        self.unit_pal = PalParser(unittem_pal_bytes)
        self.conscript_shp = ShpParser(cons_shp_bytes, self.unit_pal.colors)
        self.type_registry = None
        self.unit_factory = None
        self.weapon_registry = None
        try:
            self.type_registry = TypeRegistry.load(self.assets)
            self.unit_factory = UnitFactory(self.type_registry, self.assets, self.unit_pal.colors)
            self.weapon_registry = WeaponRegistry(self.type_registry.rules, self.type_registry.types.values())
            print(f'Loaded {len(self.type_registry.types)} entity types')
        except FileNotFoundError as exc:
            print(f'INI missing ({exc}); using legacy conscript demo')

        self.build_specs = catalog(self.type_registry, demo=map_path is None)
        self.building_factory = BuildingFactory(self.type_registry,self.assets,self.unit_pal.colors,self.build_specs)
        self.is_demo = map_path is None
        self.isotem_pal = PalParser(isotem_pal_bytes)
        self.tesla_rector_shp = ShpParser(ngpowr_shp_bytes, self.isotem_pal.colors)
        self.construction_yard_shp = ShpParser(ngcnst_shp_bytes, self.isotem_pal.colors)
        self.allied_construction_yard_shp = ShpParser(ggcnst_shp_bytes, self.isotem_pal.colors)
        self.allied_refinary_shp = ShpParser(ggrefn_shp_bytes, self.isotem_pal.colors)
        
        self.game_world = World(
            rows=15, 
            cols=15, 
            tile_shp=None, 
            offset_x=400,
            offset_y=150
        )
    
        self.conscript = self.create_demo_infantry('E2', 5, 5)
        self.reactor = Building(self.tesla_rector_shp, grid_x=7, grid_y=7, width_tiles=2, height_tiles=2)
        self.construction_yard = Building(self.construction_yard_shp, grid_x=6, grid_y=12, width_tiles=3, height_tiles=3)
        self.allied_construction_yard = Building(self.allied_construction_yard_shp, grid_x=9, grid_y=3, width_tiles=3, height_tiles=3)
        self.allied_refinary = Building(self.allied_refinary_shp, grid_x=12, grid_y=12, width_tiles=3, height_tiles=3)
        
        self.game_world.player_owner = 'Soviet'
        self.conscript.owner = 'Soviet'
        self.game_world.add_unit(self.conscript)
        for identifier, owner, x, y in [('E2', 'Soviet', 4, 5), ('E2', 'Soviet', 5, 4),
                                         ('E1', 'Allied', 10, 7), ('E1', 'Allied', 11, 7),
                                         ('E1', 'Allied', 10, 8)]:
            unit = self.create_demo_infantry(identifier, x, y)
            unit.owner = owner
            self.game_world.add_unit(unit)
        self.game_world.add_building(self.reactor)
        self.game_world.add_building(self.construction_yard)
        self.game_world.add_building(self.allied_construction_yard)
        self.game_world.add_building(self.allied_refinary)

        for building, identifier, owner in [(self.reactor,'NAPOWR','Soviet'),
                (self.construction_yard,'NACNST','Soviet'),
                (self.allied_construction_yard,'GACNST','Allied'),
                (self.allied_refinary,'GAREFN','Allied')]:
            building.build_spec = self.build_specs.get(identifier.casefold())
            building.owner = owner
            if building.build_spec:
                building.width_tiles,building.height_tiles = building.build_spec.foundation
        if map_path is not None:
            self.load_map(map_path)
        country = 'Russians' if self.is_demo else self.map_data.ini.get_string(self.game_world.player_owner,'Country',self.game_world.player_owner)
        self.game_state = BaseController(self.game_world,self.build_specs,self.building_factory,self.create_produced_unit,country)
        if self.is_demo:
            self.game_state.ore = {(x,y):500 for x,y in [(2,10),(2,11),(3,11),(3,12),(4,12),(4,13)]}

        self.sidebar_ui = UIManager(self.assets, self.sidebar_pal.colors)
        self.sidebar_ui.load_from_xml("data/sidebar_sov.xml")

        self.debug_ui = UIManager(self.assets, self.sidebar_pal.colors)
        # Retire the previous fake-power debug buttons.

    
    def load_map(self, path):
        data = MapData.from_file(path)
        self.map_data = data
        atlas = TerrainAtlas(self.assets, data.theater)
        world = World(data.rows, data.cols, None)
        world.map.attach_terrain(data, atlas)
        for raw_cell in data.terrain_objects:
            if raw_cell in data.tiles:
                world.map_markers.append((data.normalize(*raw_cell), (160,180,80)))
        for placement in data.placements:
            if placement.kind == 'Infantry' or (placement.x, placement.y) not in data.tiles:
                continue
            cell = data.normalize(placement.x, placement.y)
            if placement.kind == 'Structures':
                try:
                    building = self.building_factory.create(placement.identifier,*cell,placement.owner)
                    if all(world.map.contains(c) for c in footprint(cell,building.build_spec.foundation)):
                        building.health = max(0,min(building.max_health,building.max_health*placement.health//256))
                        if building.health > 0:
                            world.add_building(building)
                        continue
                except (KeyError,ValueError,FileNotFoundError) as exc:
                    print(f'Map building {placement.identifier}: {exc}')
                width, height = 1, 1
                if self.type_registry:
                    try:
                        width, height = self.type_registry.get(placement.identifier).foundation
                    except KeyError:
                        pass
                world.map.terrain_blocked.update((cell[0]+dx,cell[1]+dy)
                                                  for dx in range(width) for dy in range(height))
            world.map_markers.append((cell, (220,160,70)))
        for placement in data.placements:
            if placement.kind != 'Infantry' or (placement.x,placement.y) not in data.tiles:
                continue
            x,y = data.normalize(placement.x,placement.y)
            if self.unit_factory and (x,y) not in world.map.terrain_blocked and not any(
                    u.movement.cell == (x,y) for u in world.units):
                try:
                    unit = self.unit_factory.create(placement.identifier,x,y)
                    unit.owner = placement.owner
                    self.bind_weapons(unit)
                    unit.health = max(0,min(unit.max_health,unit.max_health*placement.health//256))
                    world.add_unit(unit)
                    continue
                except (KeyError, FileNotFoundError, NotImplementedError, ValueError) as exc:
                    print(f'Map infantry {placement.identifier}: {exc}')
            world.map_markers.append(((x,y),(220,160,70)))
        for cell, value in data.overlays.items():
            if value != 255:
                world.map_markers.append((data.normalize(*cell),(140,160,200)))
        owners = [u.owner for u in world.units+world.buildings if u.owner.casefold() not in ('neutral','special','')]
        requested = data.ini.get_string('Basic','Player')
        world.player_owner = requested or next(iter(owners),'Player')
        for owner in owners:
            for ally in data.ini.get_string(owner,'Allies').split(','):
                if ally.strip():
                    world.allies.add((owner.casefold(),ally.strip().casefold()))
        self.game_world = world
        start = next((data.normalize(*cell) for _,cell in sorted(data.waypoints.items())
                      if cell in data.tiles), world.map.draw_order[len(world.map.draw_order)//2])
        world.map.center_on(start,(max(1,self.screen.get_width()-168),self.screen.get_height()))
        print(f'Loaded {data.name}: {len(data.tiles)} cells, {len(world.units)} infantry; markers are placeholders')

    def create_produced_unit(self, identifier, x, y):
        if self.unit_factory is not None and identifier.casefold() in self.type_registry.types:
            return self.bind_weapons(self.unit_factory.create(identifier,x,y),demo=self.is_demo)
        if self.is_demo and identifier.casefold() == 'e2':
            return self.bind_weapons(Unit(self.conscript_shp,x,y,walk_sequence=Sequence(8,6,6,10)),demo=True)
        raise KeyError(identifier)

    def bind_weapons(self, unit, demo=False):
        if unit.unit_type is not None and self.weapon_registry is not None:
            for name in (unit.unit_type.primary, unit.unit_type.secondary):
                weapon = self.weapon_registry.get(name)
                if weapon is not None and weapon not in unit.weapons:
                    unit.weapons.append(weapon)
        if demo and not unit.weapons:
            unit.weapons.append(demo_weapon())
        return unit

    def create_demo_infantry(self, identifier, x, y):
        if self.unit_factory is not None:
            for candidate in dict.fromkeys((identifier, 'E2')):
                try:
                    return self.bind_weapons(self.unit_factory.create(candidate, x, y),demo=True)
                except (KeyError, FileNotFoundError, NotImplementedError, ValueError) as exc:
                    print(f'Cannot create {candidate}: {exc}')
        return self.bind_weapons(Unit(self.conscript_shp, x, y, walk_sequence=Sequence(8, 6, 6, 10)),demo=True)

    def get_file_bytes(self, mix_data, filename):
        for k, v in mix_data.items():
            if k.lower() == filename.lower():
                return v
        raise FileNotFoundError(f"在 MIX 包中找不到文件: {filename}")

    def handle_events(self):
        """Dispatch UI events before world commands, using event coordinates."""
        for event in pygame.event.get():
            pos = getattr(event, "pos", pygame.mouse.get_pos())
            sidebar_handled = self.sidebar_ui.handle_event(event, pos)
            debug_handled = self.debug_ui.handle_event(event, pos)
            blocked = (sidebar_handled or debug_handled
                       or self.sidebar_ui.contains_point(pos)
                       or self.debug_ui.contains_point(pos))
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                self.running = False
            elif event.type == pygame.MOUSEBUTTONDOWN and not blocked:
                if event.button == 1 and self.game_state.placing:
                    self.game_state.place(self.game_world.map.screen_to_grid(*pos))
                elif event.button == 1:
                    self.drag_start = pos
                    self.drag_additive = bool(pygame.key.get_mods() & pygame.KMOD_SHIFT)
                elif event.button == 3:
                    if self.game_state.placing:
                        self.game_state.placing = False
                    else:
                        self.game_world.command_at(pos)
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                if self.drag_start is not None and not blocked:
                    rect = self.selection_rect(pos)
                    if max(rect.width, rect.height) >= 5:
                        self.game_world.select_rect(rect, self.drag_additive)
                    else:
                        self.game_world.select_at(pos, self.drag_additive)
                self.drag_start = None
            elif event.type == pygame.WINDOWFOCUSLOST:
                self.drag_start = None

        mouse_pos = pygame.mouse.get_pos()
        hovered = (self.sidebar_ui.contains_point(mouse_pos)
                   or self.debug_ui.contains_point(mouse_pos))
        return mouse_pos, hovered

    def selection_rect(self, pos):
        x, y = self.drag_start
        return pygame.Rect(min(x, pos[0]), min(y, pos[1]),
                           max(1, abs(x-pos[0])), max(1, abs(y-pos[1])))

    def update(self, dt, mouse_pos, is_ui_hovered):
        if self.drag_start is None:
            keys = pygame.key.get_pressed()
            dx = (int(keys[pygame.K_LEFT])-int(keys[pygame.K_RIGHT]))*500*dt
            dy = (int(keys[pygame.K_UP])-int(keys[pygame.K_DOWN]))*500*dt
            if dx or dy:
                self.game_world.map.pan(dx,dy,(max(1,self.screen.get_width()-168),self.screen.get_height()))
        self.game_world.update(mouse_pos, is_ui_hovered, dt)
        self.game_state.update(dt)
        self.sidebar_ui.update(dt, self.game_state)
        self.debug_ui.update(dt, self.game_state)

    def draw(self, mouse_pos):
        """画面渲染"""
        self.screen.fill((20, 20, 20))

        # 渲染底层地图
        self.game_world.draw(self.screen)
        for cell in self.game_state.ore:
            sx,sy = self.game_world.map.grid_to_screen(*cell)
            pygame.draw.circle(self.screen,(215,185,65),(int(sx),int(sy)),5,2)
        spec = self.game_state.player.ready_building()
        if self.game_state.placing and spec is not None:
            cell = self.game_world.map.screen_to_grid(*mouse_pos)
            if self.game_world.map.contains(cell):
                color = (70,230,100) if self.game_state.valid_placement(cell) else (240,65,65)
                for x,y in footprint(cell,spec.foundation):
                    sx,sy = self.game_world.map.grid_to_screen(x,y)
                    pygame.draw.polygon(self.screen,color,[(sx,sy-15),(sx+30,sy),(sx,sy+15),(sx-30,sy)],2)
        if self.drag_start is not None:
            pygame.draw.rect(self.screen, (80, 255, 80), self.selection_rect(mouse_pos), 1)

        # 渲染调试信息
        info_text = f"Selected: {sum(u.selected for u in self.game_world.units)} | Units: {len(self.game_world.units)} | Losses: {self.game_world.casualties}"
        text_surf = self.font.render(info_text, True, (255, 255, 255))
        self.screen.blit(text_surf, (10, 10))
        state = self.game_state
        power = self.font.render(f'Power: {state.player.power_output}/{state.player.power_drain} | Ore: {sum(state.ore.values())} | {state.message}', True, (220,220,220))
        self.screen.blit(power,(10,32))
        
        self.sidebar_ui.draw(self.screen)
        self.debug_ui.draw(self.screen)

        pygame.display.flip()

    def run(self):
        """启动游戏主循环"""
        while self.running:
            dt = self.clock.tick(self.fps) / 1000.0 
            
            mouse_pos, is_ui_hovered = self.handle_events()
            self.update(dt, mouse_pos, is_ui_hovered)
            self.draw(mouse_pos)
            
        pygame.quit()
        sys.exit()