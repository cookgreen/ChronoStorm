"""RB08: independent coarse region search with a complete A* fallback.

Coarse edges only prove a border opening, not internal connectivity.
The exact grid search validates every proposed corridor.
"""
from collections import deque
from game.world.pathfinding import find_path

def region_route(start, goal, cols, rows, blocked, span=16):
    if span < 2: raise ValueError("region span must be >=2")
    if not all(0 <= x < cols and 0 <= y < rows and (x,y) not in blocked
               for x,y in (start,goal)):
        return None
    src=(start[0]//span,start[1]//span)
    dst=(goal[0]//span,goal[1]//span)
    def connected(a,b):
        ax,ay=a; bx,by=b
        if ax!=bx:
            x=max(ax,bx)*span
            return any((x-1,y) not in blocked and (x,y) not in blocked
                       for y in range(ay*span,min(rows,(ay+1)*span)))
        y=max(ay,by)*span
        return any((x,y-1) not in blocked and (x,y) not in blocked
                   for x in range(ax*span,min(cols,(ax+1)*span)))
    q=deque([src]); parents={src:None}
    while q:
        a=q.popleft()
        if a==dst:
            path=[]
            while a is not None:
                path.append(a); a=parents[a]
            return path[::-1]
        for b in ((a[0]+1,a[1]),(a[0],a[1]+1),(a[0]-1,a[1]),(a[0],a[1]-1)):
            if (b not in parents and 0<=b[0]*span<cols and 0<=b[1]*span<rows
                    and connected(a,b)):
                parents[b]=a;q.append(b)
    return None

def routed_path(start, goal, cols, rows, blocked=(), *, diagonal=True, span=16, stats=None, can_step=None):
    """Returns legal route or None; corridor path need not be globally shortest."""
    blocked=set(blocked)
    def record(key):
        if stats is not None: stats[key]=stats.get(key,0)+1
    if not all(0<=x<cols and 0<=y<rows and (x,y) not in blocked for x,y in (start,goal)):
        return None
    if span<2: raise ValueError("region span must be >=2")
    if max(abs(start[0]-goal[0]),abs(start[1]-goal[1]))<2*span:
        record("direct");return find_path(start,goal,cols,rows,blocked,diagonal=diagonal,can_step=can_step)
    record("regional")
    regions=region_route(start,goal,cols,rows,blocked,span)
    if regions:
        # Expand by one region to permit local detours. Translate a subrectangle
        # to the existing A* API; explicitly block regions outside the corridor.
        corridor={(x+dx,y+dy) for x,y in regions for dx in (-1,0,1) for dy in (-1,0,1)
                  if 0<=(x+dx)*span<cols and 0<=(y+dy)*span<rows}
        left=min(x for x,y in corridor)*span; top=min(y for x,y in corridor)*span
        right=min(cols,(max(x for x,y in corridor)+1)*span)
        bottom=min(rows,(max(y for x,y in corridor)+1)*span)
        # Only use the two-stage search if there is a meaningful reduction.
        if len(corridor)*span*span < cols*rows*.8:
            local={(x-left,y-top) for x,y in blocked if left<=x<right and top<=y<bottom}
            local.update((x-left,y-top) for x in range(left,right) for y in range(top,bottom)
                         if (x//span,y//span) not in corridor)
            route=find_path((start[0]-left,start[1]-top),(goal[0]-left,goal[1]-top),
                            right-left,bottom-top,local,diagonal=diagonal,
                            can_step=(lambda a,b: can_step((a[0]+left,a[1]+top),(b[0]+left,b[1]+top))) if can_step else None)
            if route is not None:
                record("corridor_success")
                return [(x+left,y+top) for x,y in route]
    record("fallback")
    return find_path(start,goal,cols,rows,blocked,diagonal=diagonal,can_step=can_step)
