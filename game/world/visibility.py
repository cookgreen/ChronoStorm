"""Independent house intelligence with terrain-height occlusion and detectors."""
from math import floor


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


def line_visible(map_system,a,b):
    height=getattr(map_system,'height_at',lambda x,y:0)
    start,end=height(*a)+1,height(*b)+.5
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

    def update(self,world,owner,radius=5):
        self.owner=owner.casefold()
        sources=tuple(sorted((floor(e.grid_x+.5),floor(e.grid_y+.5),
            max(1,min(20,getattr(e,'sight',radius))),bool(getattr(e,'detector',False)))
            for e in world.units+world.buildings if e.health>0 and e.owner.casefold()==self.owner))
        signature=(self.owner,sources)
        if signature==self._signature: return
        self._signature=signature
        cells=set();detected=set()
        for x,y,r,detector in sources:
            for dx in range(-r,r+1):
                for dy in range(-r,r+1):
                    c=x+dx,y+dy
                    if dx*dx+dy*dy<=r*r and world.map.contains(c) and line_visible(world.map,(x,y),c):
                        cells.add(c)
                        if detector: detected.add(c)
        self.visible=cells
        self.detected=detected
        self.explored.update(cells)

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
        for owner in sorted({e.owner.casefold() for e in world.units+world.buildings}|{world.player_owner.casefold()}):
            self.houses.setdefault(owner,Visibility()).update(world,owner)
    def for_owner(self,owner):
        return self.houses.setdefault(owner.casefold(),Visibility())
    def sees(self,owner,entity):
        return self.for_owner(owner).sees(entity)
