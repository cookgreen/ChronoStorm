"""Independent house intelligence with terrain-height occlusion and detectors."""
from math import floor
from collections import OrderedDict


def line_cells(a,b):
    x,y=a;tx,ty=b
    dx,dy=abs(tx-x),-abs(ty-y)
    sx,sy=(1 if x<tx else -1),(1 if y<ty else -1)
    error=dx+dy
    while (x,y)!=(tx,ty):
        twice=2*error
        if twice>=dy: error+=dy;x+=sx
        if twice<=dx: error+=dx;y+=sy
        if (x,y)!=(tx,ty): yield x,y


def line_visible(map_system,a,b,source_height=None):
    height=getattr(map_system,'height_at',lambda x,y:0)
    start,end=(height(*a) if source_height is None else source_height)+1,height(*b)+.5
    distance=max(abs(b[0]-a[0]),abs(b[1]-a[1]))
    for c in line_cells(a,b):
        fraction=max(abs(c[0]-a[0]),abs(c[1]-a[1]))/distance
        if height(*c)>start+(end-start)*fraction:
            return False
    return True


class Visibility:
    def __init__(self):
        self.visible=set()
        self.explored=set()
        self.detected=set()
        self.owner=''
        self._signature=None
        self._map=None
        self._source_cache=OrderedDict()
        self.version=0

    def update(self,world,owner,radius=5):
        previous_owner=self.owner
        self.owner=owner.casefold()
        def source(e):
            x,y=floor(e.grid_x+.5),floor(e.grid_y+.5)
            height=getattr(world.map,'height_at',lambda x,y:0)(x,y)
            if hasattr(e,'movement') and hasattr(world.map,'unit_height'):
                # Quantize to terrain levels, rather than invalidating the LOS cache
                # on every subpixel step up a slope.
                height=round(world.map.unit_height(e))
            return (x,y,max(1,min(20,getattr(e,'sight',radius))),bool(getattr(e,'detector',False)),round(height,2))
        sources=tuple(sorted(source(e) for e in world.units+world.buildings
                             if e.health>0 and e.owner.casefold()==self.owner))
        if self._map is not world.map or previous_owner!=self.owner:
            self._map=world.map
            self._source_cache.clear()
            self._signature=None
            self.visible=set()
            self.explored=set()
            self.detected=set()
            self.version+=1
        signature=(self.owner,sources)
        if signature==self._signature: return
        self._signature=signature
        old_visible=self.visible
        old_detected=self.detected
        old_explored_count=len(self.explored)
        cells=set();detected=set()
        for x,y,r,detector,height in sources:
            key=(x,y,r,height)
            if key not in self._source_cache:
                self._source_cache[key]=frozenset(
                    (x+dx,y+dy) for dx in range(-r,r+1) for dy in range(-r,r+1)
                    if dx*dx+dy*dy<=r*r and world.map.contains((x+dx,y+dy))
                    and line_visible(world.map,(x,y),(x+dx,y+dy),height))
                if len(self._source_cache)>256: self._source_cache.popitem(last=False)
            region=self._source_cache[key]
            self._source_cache.move_to_end(key)
            cells.update(region)
            if detector: detected.update(region)
        self.visible=cells
        self.detected=detected
        self.explored.update(cells)
        if cells!=old_visible or detected!=old_detected or len(self.explored)!=old_explored_count:
            self.version+=1

    def sees(self,e):
        if e.owner.casefold()==self.owner: return True
        x,y=floor(e.grid_x+.5),floor(e.grid_y+.5)
        w,h=getattr(getattr(e,'movement',None),'footprint',(getattr(e,'width_tiles',1),getattr(e,'height_tiles',1)))
        cells={(x+dx,y+dy) for dx in range(w) for dy in range(h)}
        return bool(cells & (self.detected if getattr(e,'cloaked',False) else self.visible))


class Intelligence:
    def __init__(self):
        self.houses={}
    def update(self,world):
        for owner in sorted(({e.owner.casefold() for e in world.units+world.buildings}-{'neutral','special',''})|{world.player_owner.casefold()}):
            self.houses.setdefault(owner,Visibility()).update(world,owner)
    def for_owner(self,owner):
        return self.houses.setdefault(owner.casefold(),Visibility())
    def sees(self,owner,entity):
        return self.for_owner(owner).sees(entity)
