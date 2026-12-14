import pygame
from engine.font_manager import get_font
import os
import sys
from time import perf_counter
from config.config_loader import game_config
from game.world.world import World
from game.world.base_controller import BaseController
from game.world.economy import footprint
from game.entities.building_factory import BuildingFactory, catalog
from game.world.combat import WeaponRegistry, demo_weapon
from game.world.terrain import TerrainAtlas
from parsers.map_parser import MapData
from game.entities.mobile_art import placement_orientation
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
from engine.resource_layout import mount_install
from game.world.stock_scenario import PROFILES, flat_terrain, seed_side, StockAI
from game.world.stock_art import StockArt, map_art_palettes
from game.world.terrain import THEATERS
from game.world.visibility import Intelligence
from game.world.transport import Transport
from game.world.stock_setup import StockSetup, valid_starts, assign_starts, faction_of, elimination, DIFFICULTIES, owner_color
from pathlib import Path
from engine.stock_audio import StockAudio
from engine.camera import CameraController
from engine.radar import RadarRenderer
from game.world.match_session import MatchSession
from game.ui.match_overlay import MatchOverlay

class EngineCore:
    def __init__(self, map_path=None, edition='ra2', asset_dir='assets/mix',
                 stock_skirmish=False, credits=10000, attack_size=5, music=None, setup=None):
        self.load_stage='initialize'
        try:
            self._initialize(map_path,edition,asset_dir,stock_skirmish,credits,attack_size,music,setup)
        except Exception as exc:
            exc.add_note('ChronoStorm load stage: '+self.load_stage)
            try:
                if hasattr(self,'assets'): self.assets.close()
            except Exception as cleanup:
                exc.add_note('Asset cleanup failed: '+str(cleanup))
            finally:
                pygame.quit()
            raise

    def _initialize(self,map_path,edition,asset_dir,stock_skirmish,credits,attack_size,music,setup):
        if setup is None:
            setup=StockSetup(credits=credits,difficulty=next((k for k,v in DIFFICULTIES.items() if v==attack_size),'normal'))
        credits=setup.credits
        attack_size=DIFFICULTIES[setup.difficulty]
        pygame.init()
        win_cfg=game_config.settings["window"]
        self.screen=pygame.display.set_mode((win_cfg["width"],win_cfg["height"]),pygame.FULLSCREEN)
        pygame.display.set_caption("ChronoStorm | Original assets")
        self.clock=pygame.time.Clock()
        self.fps=win_cfg["fps"]
        self.running=True
        self.perf_text='FPS: warming up'
        self.show_diagnostics=False
        self.perf_samples=0
        self.perf_update=0.0
        self.perf_draw=0.0
        self.perf_detail={}
        self.detail_text=''
        self.perf_start=perf_counter()
        self.drag_start=None
        self.drag_additive=False
        self.right_drag_start=None
        self.right_dragging=False
        self.camera=CameraController()
        self.radar_renderer=RadarRenderer()
        self.font=get_font("arial",18)
        self.assets=AssetManager()
        self.edition=edition
        self.asset_dir=asset_dir
        self.load_stage='mount archives'
        mount_install(self.assets,asset_dir,edition)
        self.audio=StockAudio(self.assets,asset_dir,edition)
        if music and not self.audio.music(music): print('Music unavailable: '+music)
        self.load_stage='rules and art'
        self.type_registry=TypeRegistry.load(self.assets,loose_dir=asset_dir,
            rules_name='rulesmd.ini' if edition=='yr' else 'rules.ini',
            art_name='artmd.ini' if edition=='yr' else 'art.ini')
        self.weapon_registry=WeaponRegistry(self.type_registry.rules,self.type_registry.types.values())
        print(f'Loaded {len(self.type_registry.types)} rules/art types ({edition})')
        self.build_specs=catalog(self.type_registry)
        self.is_demo=map_path is None
        self.stock_skirmish=stock_skirmish or self.is_demo
        self.load_stage='map parse'
        self.map_data=None
        if map_path:
            source=Path(map_path)
            raw=self.assets.read_map_reference(map_path) if map_path.startswith('mix:') else (source.read_bytes() if source.is_file() else self.assets.get_file(map_path))
            if not raw: raise FileNotFoundError(map_path)
            self.map_data=MapData(raw)
        from hashlib import sha256
        from dataclasses import asdict
        import json
        self.checkpoint_identity = dict(
            edition=edition, setup=asdict(setup), stock_skirmish=self.stock_skirmish,
            map_sha256=sha256(raw if self.map_data else b'ChronoStorm flat arena v1').hexdigest(),
            rules_art_sha256=sha256(json.dumps([self.type_registry.rules.sections,
                self.type_registry.art.sections],ensure_ascii=False,
                separators=(',',':')).encode('utf-8')).hexdigest())
        self.stock_save_path = 'saves/stock.json'
        self.load_stage='terrain and palettes'
        theater=self.map_data.theater if self.map_data else 'TEMPERATE'
        ext=THEATERS[theater][1]
        def palette(name):
            raw=self.assets.get_file(name)
            if not raw or len(raw)<768: raise FileNotFoundError('Required palette: '+name)
            return PalParser(raw).colors
        self.sidebar_pal=palette('sidebar.pal')
        self.unit_pal=palette('unit'+ext+'.pal')
        self.unit_factory=UnitFactory(self.type_registry,self.assets,self.unit_pal)
        self.building_factory=BuildingFactory(self.type_registry,self.assets,self.unit_pal,self.build_specs,strict=True,theater=theater)
        atlas=TerrainAtlas(self.assets,theater,strict=True,edition=edition,loose_dir=asset_dir)
        data=self.map_data or flat_terrain(atlas)
        world=World(data.rows,data.cols,None)
        world.map.attach_terrain(data,atlas)
        from engine.rendering.map_lighting import MapLighting
        world.map.environment=MapLighting.from_map(self.map_data,self.type_registry.rules)
        if self.map_data is not None:
            from engine.rendering.palette_remap import hsv_color
            for placement in self.map_data.placements:
                name=self.map_data.ini.get_string(placement.owner,'Color')
                raw_color=self.map_data.ini.get_string('Colors',name,self.type_registry.rules.get_string('Colors',name,'')) if name else ''
                if raw_color:
                    self.unit_factory.house_colors[placement.owner.casefold()]=hsv_color(raw_color)
                    if self.unit_factory.lighting.native_remap:
                        from engine.rendering.native_remap import parse_hsv
                        self.unit_factory.house_hsv[placement.owner.casefold()]=parse_hsv(raw_color)
        world.map.soft_shroud=True
        world.debug_markers=False
        self.game_world=world
        terrain_pal,ore_pal=map_art_palettes(self.assets,ext,atlas.palette)
        self.load_stage='map overlays and terrain objects'
        stock_art=StockArt(self.assets,self.type_registry,self.unit_pal,ext,terrain_palette=terrain_pal,ore_palette=ore_pal)
        ore={}
        if self.map_data:
            ore,missing=stock_art.attach(world,data)
            if missing:
                raise ValueError('Unsupported map art (no placeholders): '+'; '.join(missing[:12]))
        self.load_stage='starting positions and units'
        if self.stock_skirmish:
            if self.map_data:
                starts=valid_starts(data)
                self.load_placements(data,neutral_only=True)
            else:
                starts={0:(4,4),1:(23,23)}
                overlay_types=self.type_registry.rules.section('OverlayTypes')
                ore_id=next((v for v in overlay_types.values() if v.casefold()=='tib01'),None)
                if not ore_id: raise ValueError('Missing TIB01 ore overlay definition')
                frames=stock_art.sprite(ore_id)
                frame=frames[min(5,len(frames)-1)]
                for x,y in [(4,12),(5,12),(6,12),(7,12),(8,12),(22,19),(23,19),(24,19),(25,19),(26,19)]:
                    ore[x,y]=500
                    world.static_art.append(((x,y),frame,True))
            max_players=data.ini.get_int('Basic','MaxPlayer',8) if self.map_data else 2
            roster=assign_starts(starts,setup,max_players)
            world.player_owner=setup.faction
            for owner,start in roster:
                seed_side(world,self.building_factory,self.create_produced_unit,self.build_specs,owner,start,ore)
            country=PROFILES[setup.faction]['country']
            start=roster[0][1]
        else:
            self.load_placements(data)
            owners=[e.owner for e in world.units+world.buildings if e.owner.casefold() not in ('neutral','special','')]
            requested=data.ini.get_string('Basic','Player')
            world.player_owner=requested or next(iter(owners),'Player')
            for owner in owners:
                for ally in data.ini.get_string(owner,'Allies').split(','):
                    if ally.strip(): world.allies.add((owner.casefold(),ally.strip().casefold()))
            country=data.ini.get_string(world.player_owner,'Country',world.player_owner)
            start=next((data.normalize(*c) for _,c in sorted(data.waypoints.items()) if c in data.tiles),world.map.draw_order[len(world.map.draw_order)//2])
        self.load_stage='economy and scenario'
        self.game_state=BaseController(world,self.build_specs,self.building_factory,self.create_produced_unit,country,credits)
        self.game_state.stock_options=True
        self.game_state.registry=self.type_registry
        # Map House.Credits is serialized in hundreds. Lobby credits are not.
        if self.map_data is not None and not self.stock_skirmish:
            from game.world.production import map_credits
            data=self.map_data
            for house in self.game_state.houses.values():
                house.credits=map_credits(data.ini.get_string(house.name,'Credits'),house.credits)
                house.tech_level=data.ini.get_int(house.name,'TechLevel',house.tech_level)
                house.country=data.ini.get_string(house.name,'Country',house.country)
        self.game_state.sync()
        general=self.type_registry.rules.section('General')
        groups={k.removeprefix('prerequisite'):tuple(v.strip().casefold() for v in value.split(',') if v.strip()) for k,value in general.items() if k.startswith('prerequisite')}
        for house in self.game_state.houses.values(): house.prerequisite_groups=groups
        print(f'Map: {data.name if self.map_data else "Clear test arena"}; ore cells: {len(ore)}; ore credits: {sum(ore.values())}; static art: {len(world.static_art)}')
        if not ore: print('Warning: no mineable ore recognized on this map; check overlay types and selected map mode.')
        self.game_state.ore=ore
        world.ore=ore
        self.game_state.transport=Transport(self.game_state)
        self.ai=[]
        self.opponents=[]
        self.result='playing'
        self.match=None
        self.match_overlay=None
        self.exit_action='quit'
        if self.stock_skirmish:
            self.opponents=[owner for owner,_ in roster[1:]]
            for owner in self.opponents:
                h=self.game_state.house(owner)
                h.country=PROFILES[faction_of(owner)]['country'];h.credits=credits
                h.prerequisite_groups=groups
                self.ai.append(StockAI(self.game_state,owner,attack_size))
            world.intelligence=Intelligence()
            world.intelligence.update(world)
            world.visibility=world.intelligence.for_owner(world.player_owner)
            self.match=MatchSession(world.player_owner,tuple(self.opponents))
            self.match_overlay=MatchOverlay(self.assets)
        if not self.stock_skirmish and self.map_data is not None:
            from game.world.campaign import create_campaign_session
            campaign = create_campaign_session(self.map_data,self.game_state)
            if campaign is not None:
                self.match = campaign
                self.match_overlay = MatchOverlay(self.assets)
        world.map.center_on(start,(max(1,self.screen.get_width()-168),self.screen.get_height()))
        if self.stock_skirmish and self.game_state.player.power_output<=0:
            raise ValueError('Starting power plant provides zero power: check actual Rules.ini Power field')
        for b in world.buildings:
            print(f'Building {b.owner} {b.build_spec.id}: Power={b.build_spec.power}, Factory={b.build_spec.factory}')
        print(f'Power: {self.game_state.player.power_output}/{self.game_state.player.power_drain}; TMP cells: {len(world.map.tiles)}')
        self.load_stage='interface'
        self.sidebar_ui=UIManager(self.assets,self.sidebar_pal)
        self.sidebar_ui.load_from_xml("data/sidebar_sov.xml")
        self.debug_ui=UIManager(self.assets,self.sidebar_pal)
        self.radar_rect=self.sidebar_ui.root_widgets[0].find_widget('Radar').absolute_rect if self.sidebar_ui.root_widgets else None
        self.load_stage='ready'

    def load_placements(self,data,neutral_only=False):
        world=self.game_world
        for p in sorted(data.placements,key=lambda p:p.kind!='Structures'):
            if neutral_only and p.owner.casefold() not in ('neutral','special'): continue
            if (p.x,p.y) not in data.tiles: raise ValueError('Placement outside map: '+p.identifier)
            x,y=data.normalize(p.x,p.y)
            if p.kind=='Structures':
                owner='Neutral' if neutral_only and p.owner.casefold() in ('neutral','special') else p.owner
                b=self.building_factory.create(p.identifier,x,y,owner)
                if not all(world.map.contains(c) for c in footprint((x,y),b.build_spec.foundation)):
                    raise ValueError('Invalid structure footprint: '+p.identifier)
                b.health=max(0,min(b.max_health,b.max_health*p.health//256))
                if b.health: world.add_building(b)
            elif p.kind in ('Infantry','Units'):
                u=self.create_produced_unit(p.identifier,x,y)
                u.owner=p.owner
                if hasattr(u,'owner_art') and p.owner.casefold() in self.unit_factory.house_colors:
                    u.shp=u.owner_art(p.owner)
                u.retain_map_orientation(*placement_orientation(p.kind,p.fields))
                u.health=max(0,min(u.max_health,u.max_health*p.health//256))
                if u.health: world.add_unit(u)
            else: raise NotImplementedError('Unsupported map placement: '+p.kind+' '+p.identifier)

    def create_produced_unit(self, identifier, x, y):
        unit=self.unit_factory.create(identifier,x,y)
        metadata=getattr(unit.unit_type,'mobile_art',None)
        unit.kind='HARVESTER' if identifier.casefold() in ('harv','cmin') or (metadata and metadata.harvester) else identifier.upper()
        unit.cargo=0
        unit.engineer=self.type_registry.rules.get_bool(identifier,'Engineer',False)
        if unit.kind!='HARVESTER' or identifier.casefold()=='harv':
            for name in (unit.unit_type.primary,unit.unit_type.secondary):
                weapon=self.weapon_registry.get(name)
                if weapon and weapon not in unit.weapons: unit.weapons.append(weapon)
        return unit

    def get_file_bytes(self, mix_data, filename):
        for k, v in mix_data.items():
            if k.lower() == filename.lower():
                return v
        raise FileNotFoundError(f"在 MIX 包中找不到文件: {filename}")

    def viewport_rect(self):
        sidebar = self.sidebar_ui.root_widgets[0].absolute_rect if self.sidebar_ui.root_widgets else None
        right = sidebar.left if sidebar is not None else self.screen.get_width()-168
        return pygame.Rect(0,0,max(1,right),self.screen.get_height())

    def center_camera(self):
        world=self.game_world
        selected=[u for u in world.units if u.selected and world.controllable(u)]
        if selected:
            cell=(round(sum(u.grid_x for u in selected)/len(selected)),
                  round(sum(u.grid_y for u in selected)/len(selected)))
        else:
            yard=next((b for b in world.buildings if b.owner.casefold()==world.player_owner.casefold()
                       and b.build_spec and b.build_spec.factory.casefold()=='buildingtype'),None)
            if yard is not None:
                cell=(yard.grid_x,yard.grid_y)
            else:
                own=next((u for u in world.units if world.controllable(u)),None)
                if own is None: return
                cell=(round(own.grid_x),round(own.grid_y))
        self.game_world.map.center_on(cell,self.viewport_rect().size)

    def handle_events(self):
        """Dispatch UI events before world commands, using event coordinates."""
        viewport=self.viewport_rect()
        for event in pygame.event.get():
            pos = getattr(event, "pos", pygame.mouse.get_pos())
            if event.type == pygame.QUIT:
                self.running = False
                self.exit_action = 'quit'
                break
            if event.type == pygame.WINDOWFOCUSLOST:
                self.drag_start = None
                self.right_drag_start = None
                self.right_dragging = False
                self.camera.end_drag()
                self.sidebar_ui.cancel_pointer()
                self.debug_ui.cancel_pointer()
                if self.match_overlay is not None: self.match_overlay.cancel_pointer()
                continue
            if event.type == pygame.KEYDOWN and event.key == pygame.K_F5 and self.match is not None:
                from game.world.retail_checkpoint import save_engine
                try:
                    save_engine(self.stock_save_path,self)
                    self.game_state.message = 'Checkpoint saved: '+str(self.stock_save_path)
                    print(self.game_state.message)
                except (OSError,ValueError,KeyError,TypeError) as exc:
                    self.game_state.message = 'Checkpoint failed: '+str(exc)
                    print(self.game_state.message)
                continue
            if self.match is not None:
                if self.match.choices():
                    self.match_overlay.event(event, self.screen.get_size(), self.match)
                    self.result = self.match.result
                    if self.match.exit_action is not None:
                        self.exit_action = self.match.exit_action
                        self.running = False
                        break
                    continue
                if event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_p):
                    self.match.toggle_pause()
                    self.match_overlay.cancel_pointer()
                    self.drag_start = None
                    self.right_drag_start = None
                    self.right_dragging = False
                    self.camera.end_drag()
                    self.sidebar_ui.cancel_pointer()
                    self.debug_ui.cancel_pointer()
                    self.game_state.cancel_action()
                    continue
            if event.type==pygame.MOUSEBUTTONDOWN and event.button==3 and viewport.collidepoint(pos):
                # RA2-style right-button drag pans; a short click still issues/cancels.
                self.right_drag_start=pos
                self.right_dragging=False
                continue
            if event.type==pygame.MOUSEMOTION and self.right_drag_start is not None:
                dx=pos[0]-self.right_drag_start[0]
                dy=pos[1]-self.right_drag_start[1]
                if not self.right_dragging and dx*dx+dy*dy>=16:
                    self.camera.begin_drag(self.right_drag_start)
                    self.right_dragging=True
                    self.drag_start=None
                if self.right_dragging:
                    self.camera.drag(pos,self.game_world.map,viewport.size)
                    continue
            if event.type==pygame.MOUSEBUTTONUP and event.button==3 and self.right_drag_start is not None:
                if self.right_dragging:
                    self.camera.end_drag()
                elif viewport.collidepoint(pos) and not self.debug_ui.contains_point(pos):
                    if self.game_state.placing or self.game_state.action_mode:
                        self.game_state.cancel_action()
                    else:
                        target=self.game_world.enemy_at(pos)
                        if self.game_world.command_at(pos):
                            from engine.stock_audio import command_voice_event
                            self.audio.play(command_voice_event(self.game_world,self.type_registry.rules,target))
                self.right_drag_start=None
                self.right_dragging=False
                continue
            if event.type==pygame.MOUSEBUTTONDOWN and event.button==2 and viewport.collidepoint(pos):
                self.camera.begin_drag(pos)
                self.drag_start=None
                continue
            if event.type==pygame.MOUSEMOTION and self.camera.dragging:
                self.camera.drag(pos,self.game_world.map,viewport.size)
                continue
            if event.type==pygame.MOUSEBUTTONUP and event.button==2:
                self.camera.end_drag()
                continue
            if event.type==pygame.KEYDOWN and pygame.K_0<=event.key<=pygame.K_9:
                number=event.key-pygame.K_0
                if event.mod & pygame.KMOD_CTRL:
                    self.game_world.assign_group(number)
                else:
                    self.game_world.recall_group(number)
                continue
            if event.type==pygame.KEYDOWN and event.key==pygame.K_s and self.result=='playing':
                self.game_world.stop_selected()
                continue
            if event.type==pygame.KEYDOWN and event.key==pygame.K_g and self.result=='playing':
                self.game_state.set_action('rally')
                self.drag_start=None
                continue
            if event.type==pygame.KEYDOWN and event.key==pygame.K_F3:
                self.show_diagnostics=not self.show_diagnostics
                self.game_world.debug_markers=self.show_diagnostics
                continue
            if event.type==pygame.KEYDOWN and event.key==pygame.K_HOME:
                self.center_camera()
                continue
            if self.radar_rect and self.game_state.has_radar and event.type==pygame.MOUSEBUTTONDOWN and event.button==1 and self.radar_rect.collidepoint(pos):
                r=self.radar_rect;m=self.game_world.map
                c=((pos[0]-r.x)*m.cols//r.width,(pos[1]-r.y)*m.rows//r.height)
                if m.contains(c): m.center_on(c,viewport.size)
                continue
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
                if event.button == 1 and self.game_state.action_mode:
                    if self.result == 'playing':
                        self.game_state.action_at(pos)
                    self.drag_start = None
                elif event.button == 1 and self.game_state.placing:
                    self.game_state.place(self.game_world.map.screen_to_grid(*pos))
                elif event.button == 1:
                    self.drag_start = pos
                    self.drag_additive = bool(pygame.key.get_mods() & pygame.KMOD_SHIFT)

            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                if self.drag_start is not None and not blocked:
                    rect = self.selection_rect(pos)
                    if max(rect.width, rect.height) >= 5:
                        self.game_world.select_rect(rect, self.drag_additive)
                        u=next((u for u in self.game_world.units if u.selected and u.unit_type
                                and self.game_world.controllable(u)),None)
                        if u: self.audio.play(self.type_registry.rules.get_string(u.unit_type.id,'VoiceSelect'))
                    else:
                        world=self.game_world
                        target=world.enemy_at(pos)
                        # Retail left-click on an enemy or capturable structure
                        # issues an order when units are selected, rather than clearing selection.
                        if target is not None and (world.capture_selected(target) or world.attack_selected(target)):
                            from engine.stock_audio import command_voice_event
                            self.audio.play(command_voice_event(world,self.type_registry.rules,target))
                        else:
                            u=world.select_at(pos, self.drag_additive)
                            if u and u.unit_type: self.audio.play(self.type_registry.rules.get_string(u.unit_type.id,'VoiceSelect'))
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
        if self.match is not None and not self.match.active:
            return
        keys=pygame.key.get_pressed()
        key_vector=(int(keys[pygame.K_LEFT])-int(keys[pygame.K_RIGHT]),
                    int(keys[pygame.K_UP])-int(keys[pygame.K_DOWN]))
        viewport=self.viewport_rect()
        dx,dy=self.camera.scroll_delta(mouse_pos,viewport,dt,is_ui_hovered,
                                       self.drag_start is not None,key_vector,
                                       screen_size=self.screen.get_size(),
                                       focused=pygame.mouse.get_focused(),
                                       pointer_pressed=any(pygame.mouse.get_pressed()))
        if dx or dy:
            self.game_world.map.pan(dx,dy,viewport.size)
        if self.result=='playing':
            self.game_world.update(mouse_pos,is_ui_hovered,min(dt,.1))
            for key,value in self.game_world.timings.items():
                self.perf_detail[key]=self.perf_detail.get(key,0)+value
            t=perf_counter()
            self.game_state.update(min(dt,.1))
            self.perf_detail['Eco']=self.perf_detail.get('Eco',0)+(perf_counter()-t)*1000
            t=perf_counter()
            if self.match is not None:
                # Resolve elimination before any AI receives another turn.
                self.result = self.match.advance(self.game_world,min(dt,.1))
                if self.match.active:
                    for ai in self.ai:
                        if any(e.health>0 and e.owner.casefold()==ai.house.name.casefold()
                               for e in self.game_world.units+self.game_world.buildings):
                            ai.update(min(dt,.1))
                    self.result = self.match.advance(self.game_world,0.0)
            self.perf_detail['AI']=self.perf_detail.get('AI',0)+(perf_counter()-t)*1000
        self.sidebar_ui.update(dt, self.game_state)
        self.debug_ui.update(dt, self.game_state)

    def draw(self, mouse_pos):
        """画面渲染"""
        self.screen.fill((0, 0, 0))

        # Render the map only into the playable viewport, not behind sidebar art.
        self.game_world.draw(self.screen.subsurface(self.viewport_rect()))
        if self.game_state.action_mode == 'rally_target':
            for b, cell in self.game_state.rally_points.values():
                sx, sy = self.game_world.map.grid_to_screen(*cell)
                pygame.draw.circle(self.screen, (80,230,110), (int(sx),int(sy)), 7, 2)
        spec = self.game_state.player.ready_building()
        if self.game_state.placing and spec is not None and self.viewport_rect().collidepoint(mouse_pos):
            cell = self.game_world.map.screen_to_grid(*mouse_pos)
            if self.game_world.map.contains(cell):
                valid=self.game_state.valid_placement(cell)
                color=(70,230,100) if valid else (240,65,65)
                for x,y in footprint(cell,spec.foundation):
                    sx,sy=self.game_world.map.grid_to_screen(x,y)
                    pygame.draw.polygon(self.screen,color,[(sx,sy-15),(sx+30,sy),(sx,sy+15),(sx-30,sy)],1)
        if self.drag_start is not None:
            pygame.draw.rect(self.screen, (80, 255, 80), self.selection_rect(mouse_pos), 1)

        if self.show_diagnostics:
            # 渲染调试信息
            info_text = f"Selected: {sum(u.selected for u in self.game_world.units)} | Units: {len(self.game_world.units)} | Losses: {self.game_world.casualties}"
            text_surf = self.font.render(info_text, True, (255, 255, 255))
            self.screen.blit(text_surf, (10, 10))
            state = self.game_state
            power = self.font.render(f'Power: {state.player.power_output}/{state.player.power_drain} | Ore: {sum(state.ore.values())} | {state.message}', True, (220,220,220))
            self.screen.blit(power,(10,32))
            self.screen.blit(self.font.render(self.perf_text,True,(170,220,170)),(10,54))
            self.screen.blit(self.font.render(self.detail_text,True,(170,220,170)),(10,76))
        
            camera_hint=self.font.render('Camera: edge scroll | Right-drag / Middle-drag | Home: base | G: rally | Right-click: order/cancel',True,(175,190,180))
            self.screen.blit(camera_hint,(10,self.screen.get_height()-24))
        if not self.show_diagnostics and self.game_state.message and self.result=='playing':
            # Retain mission/command feedback when diagnostic HUD is hidden.
            text=self.font.render(str(self.game_state.message),True,(220,220,220))
            viewport=self.viewport_rect()
            old_clip=self.screen.get_clip()
            self.screen.set_clip(old_clip.clip(viewport))
            rect=text.get_rect(bottomleft=(10,viewport.bottom-8))
            pygame.draw.rect(self.screen,(0,0,0),rect.inflate(8,4))
            self.screen.blit(text,rect)
            self.screen.set_clip(old_clip)
        self.sidebar_ui.draw(self.screen)
        self.debug_ui.draw(self.screen)
        if self.radar_rect and self.game_state.has_radar:
            self.radar_renderer.draw(self.screen, self.radar_rect, self.game_world,
                                     self.viewport_rect())

        if self.match is not None and self.match.choices():
            self.match_overlay.draw(self.screen,self.match,self.game_world,self.game_state)
        pygame.display.flip()

    def run(self):
        """启动游戏主循环"""
        while self.running:
            dt = self.clock.tick(self.fps) / 1000.0 
            
            mouse_pos, is_ui_hovered = self.handle_events()
            if not self.running:
                break
            start=perf_counter()
            self.update(dt, mouse_pos, is_ui_hovered)
            middle=perf_counter()
            self.draw(mouse_pos)
            end=perf_counter()
            self.perf_samples+=1
            self.perf_update+=middle-start
            self.perf_draw+=end-middle
            elapsed=end-self.perf_start
            if elapsed>=1:
                n=self.perf_samples
                self.perf_text=f'FPS: {n/elapsed:.1f} | Update: {1000*self.perf_update/n:.1f} ms | Draw: {1000*self.perf_draw/n:.1f} ms'
                self.detail_text=' | '.join(f'{k}: {self.perf_detail.get(k,0)/n:.1f} ms' for k in ('Move','Fog','Combat','Eco','AI'))
                self.perf_detail.clear()
                self.perf_samples=0
                self.perf_update=self.perf_draw=0.0
                self.perf_start=end
            
        return self.exit_action

    def close(self):
        try:
            self.assets.close()
        finally:
            pygame.quit()