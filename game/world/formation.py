"""Deterministic, reachable and unique squad destinations."""
from collections import deque
from game.world.pathfinding import find_path


def choose_slot(start, target, cols, rows, blocked=(), unavailable=(), *, can_step=None):
    """Choose a reachable cell near target; unavailable only excludes destinations."""
    if not (0 <= target[0] < cols and 0 <= target[1] < rows):
        return None
    blocked, unavailable = set(blocked), set(unavailable)
    tx, ty = target
    if target not in blocked and target not in unavailable:
        if find_path(start, target, cols, rows, blocked, can_step=can_step) is not None:
            return target
    if not (0 <= start[0] < cols and 0 <= start[1] < rows) or start in blocked:
        return None
    # One connected-component search rather than running A* for every
    # candidate on a large sparse map.
    seen = {start}
    queue = deque([start])
    best = None
    best_key = None
    while queue:
        cell = queue.popleft()
        x,y = cell
        if cell not in unavailable:
            key = (max(abs(x-tx),abs(y-ty)), (x-tx)**2+(y-ty)**2,
                   abs(x-start[0])+abs(y-start[1]),cell)
            if best_key is None or key < best_key:
                best, best_key = cell, key
        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
            nxt = x+dx,y+dy
            if (0 <= nxt[0] < cols and 0 <= nxt[1] < rows
                    and nxt not in seen and nxt not in blocked
                    and (can_step is None or can_step(cell,nxt))):
                seen.add(nxt)
                queue.append(nxt)
    return best


def footprint_cells(cell, size=(1,1)):
    return {(cell[0]+x,cell[1]+y) for x in range(size[0]) for y in range(size[1])}


def anchor_blocked(blocked, cols, rows, size):
    w,h=size
    if size==(1,1): return set(blocked)
    result={(x-dx,y-dy) for x,y in blocked for dx in range(w) for dy in range(h)}
    result.update((x,y) for x in range(cols) for y in range(rows) if x+w>cols or y+h>rows)
    return result


def occupied_cells(movement):
    """Reserve both endpoints while a unit traverses a segment."""
    cells = {movement.cell}
    if (movement.x, movement.y) != movement.cell and movement.path:
        cells.add(movement.path[0])
    size=getattr(movement,'footprint',(1,1))
    return set().union(*(footprint_cells(c,size) for c in cells))


def segment_clear(start, end, blocked):
    if end in blocked:
        return False
    dx, dy = end[0]-start[0], end[1]-start[1]
    return not (dx and dy and (
        (start[0]+dx, start[1]) in blocked or
        (start[0], start[1]+dy) in blocked))


def footprint_segment_clear(start,end,size,cols,rows,*obstacles):
    """Local segment gate: test the swept footprint, not a map-sized expansion."""
    dx,dy=end[0]-start[0],end[1]-start[1]
    anchors=[end]
    if dx and dy: anchors.extend(((start[0]+dx,start[1]),(start[0],start[1]+dy)))
    for anchor in anchors:
        for x,y in footprint_cells(anchor,size):
            if not (0<=x<cols and 0<=y<rows) or any((x,y) in cells for cells in obstacles):
                return False
    return True
