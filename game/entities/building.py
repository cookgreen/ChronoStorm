import pygame

class Building:
    def __init__(self, shp_parser, grid_x, grid_y, width_tiles=2, height_tiles=2):
        self.shp = shp_parser
        self.owner = 'Neutral'
        self.build_spec = None
        self.max_health = 400
        self.health = self.max_health
        self.armor = 'wood'
        self.grid_x = grid_x
        self.grid_y = grid_y
        self.width_tiles = width_tiles
        self.height_tiles = height_tiles
        self.current_frame = 0  # 默认第 0 帧是完好状态的静态建筑
        self.pixel_offset_x = 0
        self.pixel_offset_y = 0
        self.animation_layers=[]
        self.animation_time=0.0

    def update_art(self,dt):
        self.animation_time+=max(0,dt)

    def hit_test(self, pos, map_system):
        cell = map_system.screen_to_grid(*pos)
        if self.grid_x <= cell[0] < self.grid_x+self.width_tiles and self.grid_y <= cell[1] < self.grid_y+self.height_tiles:
            return True
        if self.shp is None or not self.shp.frames:
            return False
        sx,sy = map_system.grid_to_screen(self.grid_x,self.grid_y)
        rect = self.shp.frames[self.current_frame].get_rect(midbottom=(
            sx+self.pixel_offset_x,sy+self.pixel_offset_y+self.height_tiles*map_system.tile_height//2))
        return rect.collidepoint(pos)

    def draw(self, surface, map_system):
        if self.shp is None or not self.shp.frames:
            for x in range(self.grid_x,self.grid_x+self.width_tiles):
                for y in range(self.grid_y,self.grid_y+self.height_tiles):
                    sx,sy = map_system.grid_to_screen(x,y)
                    points = [(sx,sy-15),(sx+30,sy),(sx,sy+15),(sx-30,sy)]
                    pygame.draw.polygon(surface,(95,95,105),points)
                    pygame.draw.polygon(surface,(180,180,195),points,1)
            return
            
        image = self.shp.frames[self.current_frame]
        
        # 获取建筑左上角锚点格子的屏幕坐标
        base_x, base_y = map_system.grid_to_screen(self.grid_x, self.grid_y)
        
        # 【核心修正】：多格建筑的渲染锚点
        # 等距视角下，2x2 建筑的视觉中心，正好在它左上角格子往下偏移一定高度的地方
        # 我们把图像的 midbottom 对齐到建筑占地的最下方
        anchor_x = base_x + self.pixel_offset_x
        anchor_y = base_y + self.pixel_offset_y + (self.height_tiles * map_system.tile_height // 2)
        
        rect = image.get_rect(midbottom=(anchor_x, anchor_y))
        surface.blit(image, rect)
        for frames,rate,dx,dy in self.animation_layers:
            frame=frames[int(self.animation_time*rate)%len(frames)]
            surface.blit(frame,frame.get_rect(midbottom=(anchor_x+dx,anchor_y+dy)))