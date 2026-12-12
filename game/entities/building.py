import pygame
from game.entities.building_geometry import animation_depth_offset, elapsed_delta
from game.entities.sprite_geometry import body_pixel_at


class Building:
    def __init__(self, shp_parser, grid_x, grid_y, width_tiles=2, height_tiles=2,
                 buildup_frames=(), buildup_duration=3.0, animation_layers=()):
        self.shp = shp_parser
        self.owner = "Neutral"
        self.build_spec = None
        self.art_metadata = None
        self.max_health = 400
        self.health = self.max_health
        self.armor = "wood"
        self.grid_x = grid_x
        self.grid_y = grid_y
        self.width_tiles = width_tiles
        self.height_tiles = height_tiles
        self.current_frame = 0
        self.simple_damage = False
        self.producing = False
        self.pixel_offset_x = 0
        self.pixel_offset_y = 0
        self.animation_layers = list(animation_layers)
        self.bib_image = None
        self.bib_offset = (0,0)
        self.animation_time = 0.0
        self.buildup_frames = tuple(buildup_frames)
        self.buildup_duration = max(0.0, float(buildup_duration))
        self.construction_elapsed = 0.0
        self.is_constructing = False
        self.house_powered = True
        self.animation_times = [0.0 for _ in self.animation_layers]
        self._last_tracks = [None for _ in self.animation_layers]

    def start_buildup(self):
        if self.buildup_frames and self.buildup_duration > 0:
            self.is_constructing = True
            self.construction_elapsed = 0.0
            self.animation_time = 0.0
            self.animation_times = [0.0 for _ in self.animation_layers]
            self._last_tracks = [None for _ in self.animation_layers]
            return True
        return False

    def animation_track(self,index):
        track=self.animation_layers[index]
        if track.role=='production' and not self.producing:
            return None
        if track.role=='idle' and self.producing and any(t.role=='production' for t in self.animation_layers):
            return None
        return track.damaged if track.damaged is not None and self.health<self.max_health*.5 else track

    def update_art(self, dt):
        dt = elapsed_delta(dt)
        if self.is_constructing:
            self.construction_elapsed += dt
            if self.construction_elapsed >= self.buildup_duration:
                self.is_constructing = False
                self.animation_time = 0.0
            return
        self.animation_time += dt
        for index, track in enumerate(self.animation_layers):
            track=self.animation_track(index)
            if self._last_tracks[index] is not track:
                self.animation_times[index]=0.0
                self._last_tracks[index]=track
            if track is None:
                self.animation_times[index]=0.0
                continue
            if track.powered_light and not self.house_powered:
                self.animation_times[index] = 0.0
            elif not track.powered or self.house_powered:
                self.animation_times[index] += dt

    def anchor_screen(self, map_system):
        """Bottom-most foundation cell is the common anchor for art and hit tests."""
        base_x, base_y = map_system.grid_to_screen(
            self.grid_x + self.width_tiles - 1,
            self.grid_y + self.height_tiles - 1,
        )
        return (base_x + self.pixel_offset_x, base_y + self.pixel_offset_y)

    def current_image(self):
        if self.is_constructing and self.buildup_frames:
            progress = min(0.999999, self.construction_elapsed / self.buildup_duration)
            index = min(len(self.buildup_frames) - 1, int(progress * len(self.buildup_frames)))
            return self.buildup_frames[index]
        if self.shp is None or not self.shp.frames:
            return None
        index = 1 if self.simple_damage and self.health < self.max_health*.5 and len(self.shp.frames)>1 else self.current_frame
        return self.shp.frames[index % len(self.shp.frames)]

    def image_rect(self, map_system):
        image = self.current_image()
        if image is None:
            return None
        return image.get_rect(midbottom=self.anchor_screen(map_system))

    def hit_test(self, pos, map_system):
        cell = map_system.screen_to_grid(*pos)
        if (self.grid_x <= cell[0] < self.grid_x + self.width_tiles and
                self.grid_y <= cell[1] < self.grid_y + self.height_tiles):
            return True
        rect = self.image_rect(map_system)
        image = self.current_image()
        if rect is None or image is None:
            return False
        # Keep the foundation selectable, but reject transparent gaps and
        # shadow-only pixels outside that footprint.
        return body_pixel_at(image, rect, pos)

    def _draw_layer(self, surface, track, anchor, elapsed, map_system=None):
        if track.powered_light and not self.house_powered:
            return
        image = track.image_at(elapsed)
        if image is None:
            return
        if hasattr(map_system,'tint_art'): image=map_system.tint_art(image,self.grid_x,self.grid_y)
        x = anchor[0] + track.offset_x
        y = anchor[1] + track.offset_y
        surface.blit(image, image.get_rect(midbottom=(x, y)))

    def draw_bib(self, surface, map_system):
        if self.is_constructing or self.bib_image is None:
            return
        anchor = self.anchor_screen(map_system)
        dx, dy = self.bib_offset
        image=map_system.tint_art(self.bib_image,self.grid_x,self.grid_y) if hasattr(map_system,'tint_art') else self.bib_image
        surface.blit(image,
                     image.get_rect(midbottom=(anchor[0]+dx, anchor[1]+dy)))

    def draw_body(self, surface, map_system):
        """Draw the main structure only; active animations are world-sorted."""
        image = self.current_image()
        if image is None:
            for x in range(self.grid_x, self.grid_x + self.width_tiles):
                for y in range(self.grid_y, self.grid_y + self.height_tiles):
                    sx, sy = map_system.grid_to_screen(x, y)
                    points = [(sx, sy-15), (sx+30, sy), (sx, sy+15), (sx-30, sy)]
                    pygame.draw.polygon(surface, (95, 95, 105), points)
                    pygame.draw.polygon(surface, (180, 180, 195), points, 1)
            return
        if hasattr(map_system,'tint_art'): image=map_system.tint_art(image,self.grid_x,self.grid_y)
        surface.blit(image, image.get_rect(midbottom=self.anchor_screen(map_system)))

    def draw_animation(self, surface, map_system, index):
        if self.is_constructing or not 0 <= index < len(self.animation_layers):
            return
        track = self.animation_track(index)
        if track is None: return
        self._draw_layer(surface, track, self.anchor_screen(map_system),
                         self.animation_times[index],map_system)

    def draw(self, surface, map_system):
        """Standalone fallback; World.draw interleaves tracks with all map objects."""
        if self.is_constructing:
            self.draw_body(surface, map_system)
            return
        self.draw_bib(surface, map_system)
        active = [(animation_depth_offset(track), i) for i in range(len(self.animation_layers))
                  if (track := self.animation_track(i)) is not None]
        behind = [i for depth, i in sorted(active) if depth < 0]
        front = [i for depth, i in sorted(active) if depth >= 0]
        for index in behind:
            self.draw_animation(surface, map_system, index)
        self.draw_body(surface, map_system)
        for index in front:
            self.draw_animation(surface, map_system, index)

    def draw_ghost(self, surface, map_system, valid=True):
        if self.shp is None or not self.shp.frames:
            return
        image = self.shp.frames[0].copy()
        tint = (110, 255, 130, 160) if valid else (255, 90, 90, 160)
        image.fill(tint, special_flags=pygame.BLEND_RGBA_MULT)
        surface.blit(image, image.get_rect(midbottom=self.anchor_screen(map_system)))
