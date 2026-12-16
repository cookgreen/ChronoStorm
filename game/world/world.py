import pygame
from collections import deque, Counter
from math import hypot
from time import perf_counter
from game.world.combat import combat_step, hostile, available_weapons, in_range, distance, target_distance
from game.world.map import IsometricMap
from game.world.formation import choose_slot, occupied_cells, segment_clear, anchor_blocked, footprint_segment_clear, footprint_cells

class World:
    def __init__(self, rows, cols, tile_shp, offset_x=0, offset_y=100):
        self.map = IsometricMap(rows, cols, tile_shp, offset_x, offset_y)
        self.units = []
        self.buildings = []
        self.hovered_grid = (-1, -1)
        self.map_markers = []
        self.static_art = []
        self.bridge_art = {}
        self.ore = {}
        self.player_owner = 'Player'
        self.allies = set()
        self.shots = []
        self.casualties = 0
        self.destroyed_buildings = 0
        self.visibility = None
        self.intelligence = None
        self._retry_cursor=0
        self.timings={}
        self._path_budget=2
        self.control_groups={}
        self.debug_markers=True
        from engine.rendering.pose_warmup import PoseWarmup
        self.voxel_warmup=PoseWarmup()
        from engine.rendering.voxel_batch import VoxelBatch
        self.voxel_batch=VoxelBatch()

    def add_unit(self, unit):
        from game.world.stock_setup import owner_color
        if hasattr(unit,'owner_art') and owner_color(unit.owner) is not None:
            unit.shp=unit.owner_art(unit.owner)
        self.units.append(unit)

    def add_building(self, building):
        self.buildings.append(building)

    def building_cells(self):
        return {c for b in self.buildings if b.health>0
                for c in footprint_cells((b.grid_x,b.grid_y),(b.width_tiles,b.height_tiles))}

    def blocked_cells(self, unit=None):
        return (self.map.blocked_for(unit) if unit is not None else self.map.terrain_blocked) | self.building_cells()

    @staticmethod
    def draw_depth(entity):
        return (entity.grid_x + entity.grid_y +
                getattr(entity, 'width_tiles', 1) + getattr(entity, 'height_tiles', 1) - 2)

    def controllable(self, unit):
        return unit.health > 0 and unit.owner.casefold() == self.player_owner.casefold()

    def enemy_at(self, pos):
        ordered = sorted(self.units + self.buildings, key=self.draw_depth, reverse=True)
        return next((u for u in ordered if u.health > 0
                     and u.owner.casefold() != self.player_owner.casefold()
                     and (self.visibility is None or self.visibility.sees(u))
                     and u.hit_test(pos,self.map)), None)

    def attack_selected(self, target):
        accepted = False
        for unit in self.units:
            if (unit.selected and self.controllable(unit)
                    and hostile(unit,target,self.allies) and available_weapons(unit,target)):
                unit.attack_target = target
                unit.capture_target = None
                unit.stop()
                unit.chase_retry = 0.0
                accepted = True
        return accepted

    def capture_selected(self,target):
        if not getattr(target,'capturable',False) or target.health<=0 or getattr(target,'is_constructing',False):
            return False
        if target.owner.casefold()==self.player_owner.casefold(): return False
        if target.owner.casefold() not in ('neutral','special') and not hostile(type('Owner',(),{'owner':self.player_owner})(),target,self.allies): return False
        engineers=[u for u in self.units if u.selected and self.controllable(u) and getattr(u,'engineer',False)]
        for u in sorted(engineers,key=lambda u:distance(u,target)):
            blocked=self.blocked_cells(u)|self.occupied_by_others(u)
            x,y=target.grid_x,target.grid_y
            w,h=target.width_tiles,target.height_tiles
            cells={(a,b) for a in range(x-1,x+w+1) for b in range(y-1,y+h+1)
                   if (a in (x-1,x+w)) != (b in (y-1,y+h))}
            for cell in sorted(cells,key=lambda c:(hypot(c[0]-u.grid_x,c[1]-u.grid_y),c)):
                if self.map.contains(cell) and cell not in blocked and u.move_to(cell,self.map,blocked):
                    u.attack_target=None
                    u.capture_target=target
                    return True
        return False

    def command_at(self, pos):
        target = self.enemy_at(pos)
        if target is not None:
            if self.capture_selected(target): return True
            if self.attack_selected(target): return True
            if target.owner.casefold() not in ('neutral','special',''): return False
        return self.move_selected(pos)

    def firing_cell(self, unit, target, blocked):
        start = unit.movement.cell
        weapons = available_weapons(unit,target)
        if not weapons:
            return None
        visited = {start}
        queue = deque([start])
        while queue:
            x,y = cell = queue.popleft()
            d = target_distance(x,y,target)
            if any(in_range(w,d) for w in weapons):
                return cell
            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                nxt = x+dx,y+dy
                if (nxt not in visited and nxt not in blocked and self.map.contains(nxt)
                        and getattr(self.map,'step_allowed',lambda *a:True)(unit,cell,nxt)):
                    visited.add(nxt)
                    queue.append(nxt)
        return None

    def prepare_attack(self, unit, dt, blocked):
        target = unit.attack_target
        if target is None:
            return
        if target.health <= 0 or not hostile(unit,target,self.allies) or (self.intelligence is not None and not self.intelligence.sees(unit.owner,target)):
            unit.attack_target = None
            unit.stop()
            return
        if any(in_range(w,distance(unit,target)) for w in available_weapons(unit,target)):
            unit.stop()
            return
        unit.chase_retry = max(0,unit.chase_retry-dt)
        m = unit.movement
        if (m.x,m.y) != m.cell or unit.chase_retry > 0:
            return
        # Retain a usable firing route instead of recomputing BFS/A* every half-second.
        if m.path and unit.wait_time < .5 and any(in_range(w,target_distance(*m.path[-1],target)) for w in available_weapons(unit,target)):
            return
        if self._path_budget<=0:
            return
        self._path_budget-=1
        unit.chase_retry = 1.0
        occupied = blocked | self.occupied_by_others(unit)
        cell = self.firing_cell(unit,target,anchor_blocked(occupied,self.map.cols,self.map.rows,unit.movement.footprint))
        if cell is not None:
            unit.move_to(cell,self.map,occupied)
        else:
            unit.stop()

    def select_at(self, pos, additive=False):
        ordered = sorted(self.units, key=lambda u: u.grid_x + u.grid_y, reverse=True)
        selected = next((u for u in ordered if self.controllable(u) and u.hit_test(pos, self.map)), None)
        if not additive:
            for unit in self.units:
                unit.selected = unit is selected
        elif selected is not None:
            selected.selected = not selected.selected
        return selected

    def select_rect(self, rect, additive=False):
        for unit in self.units:
            hit = rect.collidepoint(unit.screen_position(self.map))
            unit.selected = self.controllable(unit) and (hit or (additive and unit.selected))

    def assign_group(self, number):
        self.control_groups[number] = tuple(u for u in self.units if u.selected and self.controllable(u))

    def recall_group(self, number):
        members = self.control_groups.get(number, ())
        live = [u for u in self.units if self.controllable(u) and any(u is m for m in members)]
        self.control_groups[number] = tuple(live)
        if not live:
            return False
        for u in self.units:
            u.selected = any(u is m for m in live)
        return True

    def stop_selected(self):
        for u in self.units:
            if u.selected and self.controllable(u):
                u.attack_target = None
                u.capture_target = None
                u.stop()

    def occupancy_key(self, unit, cell):
        key=getattr(self.map,'occupancy_key',None)
        return key(unit,cell) if key else (*cell,0)

    def occupied_keys(self, unit):
        return {self.occupancy_key(unit,c) for c in occupied_cells(unit.movement)}

    def occupied_by_others(self, unit):
        return {(x,y) for other in self.units if other is not unit and other.health>0
                for x,y,level in self.occupied_keys(other)
                if self.occupancy_key(unit,(x,y))==(x,y,level)}

    def set_bridge_intact(self, cell, intact):
        """Change a validated whole-span state; invalidate deck routes only."""
        if type(intact) is not bool:
            raise ValueError('Bridge state must be boolean')
        if not self.map.set_bridge_intact(cell,intact):
            return False
        if intact:
            return True
        span=self.map.bridges.span_by_cell[cell]
        affected={c for c,key in self.map.bridges.span_by_cell.items() if key==span}
        for u in self.units:
            if u.health<=0 or self.map.bridge_mode(u)!='deck':
                continue
            if occupied_cells(u.movement)&affected:
                # A deck unit occupying a collapsed segment cannot stay suspended.
                self.casualties+=1
                u.health=0
                u.movement.path.clear()
                u.goal=None
            elif any(c in affected for c in u.movement.path):
                u.stop()
                u.goal=None
        return True

    def move_selected(self, pos):
        pick=getattr(self.map,'screen_to_surface',None)
        target,mode=pick(*pos) if pick else (self.map.screen_to_grid(*pos),None)
        return self.move_selected_to(target,mode)

    def move_selected_to(self,target,mode=None):
        if not self.map.contains(target):
            return False
        selected = [u for u in self.units if u.selected and self.controllable(u)]
        selected.sort(key=lambda u: ((u.grid_x-target[0])**2 +
                                     (u.grid_y-target[1])**2))
        accepted = False
        for unit in selected:
            m = unit.movement
            old_mode=getattr(m,'bridge_mode','auto')
            changed=False
            success=False
            if mode is not None:
                if not self.map.can_change_bridge_mode(unit,mode) or self.map.bridge_mode(unit,mode)!=mode:
                    continue
                m.bridge_mode=mode
                changed=True
            try:
                start = m.path[0] if (m.x, m.y) != m.cell and m.path else m.cell
                occupied = self.occupied_by_others(unit)
                blocked = self.blocked_cells(unit) | occupied
                reserved = set(occupied)
                for other in self.units:
                    if other is not unit and other.goal is not None and other.health>0:
                        reserved.update(c for c in footprint_cells(other.goal,other.movement.footprint)
                                        if self.occupancy_key(unit,c)==self.occupancy_key(other,c))
                slot = choose_slot(start, target, self.map.cols, self.map.rows,
                                   anchor_blocked(blocked,self.map.cols,self.map.rows,m.footprint),
                                   anchor_blocked(reserved,self.map.cols,self.map.rows,m.footprint),
                                   can_step=getattr(self.map,'bridge_gate',lambda unit:None)(unit))
                if slot is not None and unit.move_to(slot,self.map,blocked):
                    unit.attack_target = None
                    unit.capture_target = None
                    accepted=success=True
            finally:
                if changed and not success:
                    m.bridge_mode=old_mode
        return accepted

    def update(self, mouse_pos, is_ui_hovered, dt=0.0):
        t0=perf_counter()
        self._path_budget=2
        if self.intelligence is not None:
            self.intelligence.update(self)
        t1=perf_counter()
        self.units[:] = [u for u in self.units if u.health > 0]
        building_cells=self.building_cells()
        reservations=Counter(c for u in self.units for c in self.occupied_keys(u))
        shift=self._retry_cursor%max(1,len(self.units))
        ordered=self.units[shift:]+self.units[:shift]
        self._retry_cursor+=1
        for unit in ordered:
            for c in self.occupied_keys(unit):
                reservations[c]-=1
                if reservations[c]<=0: del reservations[c]
            terrain=self.map.blocked_for(unit)
            if unit.attack_target is not None:
                self.prepare_attack(unit,dt,terrain | building_cells)
            m = unit.movement
            # Retry a blocked route only from a cell center.
            if self._path_budget>0 and unit.attack_target is None and unit.wait_time >= 0.5 and unit.goal is not None and (m.x, m.y) == m.cell:
                self._path_budget-=1
                unit.move_to(unit.goal, self.map, terrain | building_cells | self.occupied_by_others(unit))
                unit.wait_time = 0.0
            def can_enter(start, end):
                if not getattr(self.map,'step_allowed',lambda *a:True)(unit,start,end):
                    return False
                # The footprint check queries reservations only for swept cells.
                class LayerReservations:
                    def __contains__(_,cell):
                        return self.occupancy_key(unit,cell) in reservations
                return footprint_segment_clear(start,end,unit.movement.footprint,self.map.cols,self.map.rows,terrain,building_cells,LayerReservations())
            def revalidate(start,end):
                # Existing reservations are honored; only new static blockers
                # or terrain changes can invalidate an in-flight edge.
                return (self.map.step_allowed(unit,start,end) and
                        footprint_segment_clear(start,end,unit.movement.footprint,self.map.cols,self.map.rows,terrain,building_cells))
            unit.update(dt, self.map, can_enter, revalidate=revalidate)
            target=getattr(unit,'capture_target',None)
            if target is not None:
                if target.health<=0 or target.owner.casefold()==unit.owner.casefold() or target not in self.buildings:
                    unit.capture_target=None
                elif not unit.movement.path and distance(unit,target)<=1.01:
                    transfer=getattr(target,'capture_art',None)
                    if transfer: transfer(unit.owner)
                    target.owner=unit.owner
                    target.cash_elapsed=0.0
                    unit.capture_target=None
                    unit.health=0
            if unit.health>0: reservations.update(self.occupied_keys(unit))
        t2=perf_counter()
        self.shots = [(shot,ttl-dt) for shot,ttl in self.shots if ttl > dt]
        self.shots.extend((shot,.12) for shot in combat_step(self.units,dt,self.allies,self.buildings,self.intelligence.sees if self.intelligence is not None else None))
        dead = [u for u in self.units if u.health <= 0]
        self.casualties += len(dead)
        self.destroyed_buildings += sum(b.health <= 0 for b in self.buildings)
        self.buildings[:] = [b for b in self.buildings if b.health > 0]
        self.units[:] = [u for u in self.units if u.health > 0]
        for building in self.buildings:
            if hasattr(building,'update_art'): building.update_art(dt)
        for unit in self.units:
            if unit.attack_target is not None and unit.attack_target.health <= 0:
                unit.attack_target = None
                unit.stop()
        t3=perf_counter()
        if self.intelligence is not None:
            self.intelligence.update(self)
        elif self.visibility is not None:
            self.visibility.update(self,self.player_owner)
        self.hovered_grid = (-1, -1) if is_ui_hovered else self.map.screen_to_grid(*mouse_pos)
        t4=perf_counter()
        self.timings={'Fog':(t1-t0+t4-t3)*1000,'Move':(t2-t1)*1000,'Combat':(t3-t2)*1000}

    @staticmethod
    def animation_depth(building, track):
        """Apply Art.ini YSort/ZAdjust offsets (256 leptons per map cell)."""
        base = World.draw_depth(building)
        from game.entities.building_geometry import animation_depth_offset
        return base + animation_depth_offset(track)

    def draw(self, surface):
        draw_start=perf_counter()
        self.voxel_warmup.begin()
        self.map.voxel_warmup=self.voxel_warmup
        self.map.draw_terrain(surface, self.visibility)
        for cell, color in self.map_markers:
            if self.visibility is not None and cell not in self.visibility.visible:
                continue
            sx, sy = self.map.grid_to_screen(*cell)
            pygame.draw.circle(surface, color, (int(sx), int(sy)), 5, 2)

        if self.map.contains(self.hovered_grid) and (
                self.visibility is None or self.hovered_grid in self.visibility.visible):
            hx, hy = self.hovered_grid
            sx, sy = getattr(self.map,"deck_screen",lambda c:self.map.grid_to_screen(*c))((hx,hy))
            points = [(sx, sy-self.map.tile_height/2),
                      (sx+self.map.tile_width/2, sy),
                      (sx, sy+self.map.tile_height/2),
                      (sx-self.map.tile_width/2, sy)]
            pygame.draw.polygon(surface, (255, 255, 255), points, 2)

        # All visible map art shares one queue: overlays, bibs, structure bodies,
        # Art.ini ActiveAnim tracks and mobile units.
        queue = []
        serial = 0

        def add(depth, priority, kind, payload):
            nonlocal serial
            queue.append((depth, priority, serial, kind, payload))
            serial += 1

        for cell, frame, is_ore in self.static_art:
            if is_ore and cell not in self.ore:
                continue
            if self.visibility is not None and cell not in self.visibility.visible:
                continue
            is_bridge=(getattr(self,'bridge_art',{}).get(cell) is frame)
            if is_bridge and cell in self.map.bridges.cells:
                if self.map.bridges.intact(cell):
                    # A bridge frame can extend over several adjacent cells.
                    # Order the complete span before its deck occupants.
                    depth=self.map.bridges.span_depth[cell]+(sum(cell)-self.map.bridges.span_depth[cell])*.001
                    add(depth, 1, 'static', (cell, frame))
            else:
                add(sum(cell), 0, 'static', (cell, frame))

        visible_buildings = [b for b in self.buildings
                             if self.visibility is None or self.controllable(b) or self.visibility.sees(b)]
        # Bibs are ground artwork. Paint them before vertical objects so that
        # an adjacent unit cannot be covered by a later building's ground apron.
        for building in sorted(visible_buildings,key=self.draw_depth):
            if building.bib_image is not None and not building.is_constructing:
                building.draw_bib(surface,self.map)
        for building in visible_buildings:
            base = self.draw_depth(building)
            add(base, 2, 'building', building)
            if not building.is_constructing:
                for index, track in enumerate(building.animation_layers):
                    if hasattr(building, 'animation_track'):
                        track = building.animation_track(index)
                    if track is not None:
                        add(self.animation_depth(building, track), 3, 'animation',
                            (building, index))

        for unit in self.units:
            if unit.health<=0 or (self.visibility is not None and not self.controllable(unit) and not self.visibility.sees(unit)):
                continue
            depth=self.draw_depth(unit)
            if hasattr(self.map,'bridges'):
                on_span=(self.map.deck_draw_cells(unit) if self.map.bridge_mode(unit)=='deck'
                         else [c for c in occupied_cells(unit.movement) if self.map.bridges.intact(c)])
                if on_span:
                    if self.map.bridge_mode(unit)=='ground':
                        depth=min(depth,min(map(sum,on_span))-.01)
                    else:
                        depth=max(depth,max(self.map.bridges.span_depth[c] for c in on_span)+.01)
            add(depth, 4, 'unit', unit)

        queue.sort(key=lambda item:(item[0],item[1],item[2]))
        prepared=self.voxel_batch.prepare((payload for _,_,_,kind,payload in queue if kind=='unit'),surface,self.map)
        for _, _, _, kind, payload in queue:
            if kind == 'static':
                cell, frame = payload
                sx, sy = self.map.grid_to_screen(*cell)
                if hasattr(self.map,'tint_art'): frame=self.map.tint_art(frame,*cell)
                surface.blit(frame, frame.get_rect(midbottom=(sx, sy+15)))
            elif kind == 'building':
                building = payload
                building.draw_body(surface, self.map)
                rect = building.image_rect(self.map)
                image = building.current_image()
                if rect is not None and image is not None and (self.debug_markers or building.health < building.max_health or (building.grid_x<=self.hovered_grid[0]<building.grid_x+building.width_tiles and building.grid_y<=self.hovered_grid[1]<building.grid_y+building.height_tiles)):
                    bounds = image.get_bounding_rect(min_alpha=1).move(rect.x, rect.y)
                    ratio = max(0, min(1, building.health/max(1, building.max_health)))
                    bar = pygame.Rect(bounds.centerx-20, bounds.top-6, 40, 4)
                    pygame.draw.rect(surface, (45,45,45), bar)
                    pygame.draw.rect(surface, (75,210,75),
                                     (bar.x, bar.y, int(40*ratio), 4))
            elif kind == 'animation':
                building, index = payload
                building.draw_animation(surface, self.map, index)
            else:
                unit = payload
                if id(unit) in prepared:unit.draw(surface,self.map,prepared[id(unit)])
                else:unit.draw(surface,self.map)
                if not self.debug_markers:
                    continue
                sx, sy = unit.screen_position(self.map)
                if self.controllable(unit):
                    color = (65,180,255)
                elif unit.owner.casefold() in ('neutral','special','') or (
                        (unit.owner.casefold(), self.player_owner.casefold()) in self.allies
                        or (self.player_owner.casefold(), unit.owner.casefold()) in self.allies):
                    color = (180,180,180)
                else:
                    color = (235,75,75)
                pygame.draw.circle(surface, color, (int(sx), int(sy+9)), 3)

        for shot, ttl in self.shots:
            if self.visibility is not None and not all(
                    (round(x), round(y)) in self.visibility.visible
                    for x, y in (shot.start, shot.end)):
                continue
            sx, sy = self.map.grid_to_screen(*shot.start)
            ex, ey = self.map.grid_to_screen(*shot.end)
            pygame.draw.line(surface, (255,220,105), (sx,sy-8), (ex,ey-8), 1)
            pygame.draw.circle(surface, (255,185,65), (int(ex),int(ey-8)), 3, 1)

        # Optional work only, after all mandatory draws; no stale visible poses.
        self.voxel_warmup.run(16.0-(perf_counter()-draw_start)*1000)
