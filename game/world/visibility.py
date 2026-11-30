"""Cell-based current visibility and persistent exploration."""
from math import floor

class Visibility:
    def __init__(self):
        self.visible=set()
        self.explored=set()
    def update(self,world,owner,radius=5):
        cells=set()
        for e in world.units+world.buildings:
            if e.health<=0 or e.owner.casefold()!=owner.casefold(): continue
            x,y=floor(e.grid_x+.5),floor(e.grid_y+.5)
            for dx in range(-radius,radius+1):
                for dy in range(-radius,radius+1):
                    c=x+dx,y+dy
                    if dx*dx+dy*dy<=radius*radius and world.map.contains(c):
                        cells.add(c)
        self.visible=cells
        self.explored.update(cells)
    def sees(self,e):
        x,y=floor(e.grid_x+.5),floor(e.grid_y+.5)
        return any((x+dx,y+dy) in self.visible for dx in range(getattr(e,'width_tiles',1)) for dy in range(getattr(e,'height_tiles',1)))
