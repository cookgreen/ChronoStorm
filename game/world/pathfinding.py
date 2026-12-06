"""Grid-only A* for ChronoStorm. No pygame dependency."""
from heapq import heappop, heappush
from itertools import count


def find_path(start, goal, cols, rows, blocked=(), *, diagonal=True, can_step=None):
    """Return cells after start through goal, or None if unreachable."""
    if not isinstance(blocked,(set,frozenset)):
        blocked = set(blocked)

    def free(cell):
        x, y = cell
        return 0 <= x < cols and 0 <= y < rows and cell not in blocked

    if not free(start) or not free(goal):
        return None

    def heuristic(cell):
        dx, dy = abs(cell[0] - goal[0]), abs(cell[1] - goal[1])
        return 10 * max(dx, dy) + 4 * min(dx, dy) if diagonal else 10 * (dx + dy)

    moves = [(1, 0), (-1, 0), (0, 1), (0, -1)]
    if diagonal:
        moves += [(1, 1), (1, -1), (-1, 1), (-1, -1)]
    order = count()
    frontier = [(heuristic(start), 0, next(order), start)]
    costs = {start: 0}
    parents = {}
    while frontier:
        _, negative_cost, _, cell = heappop(frontier)
        cost=-negative_cost
        if cost != costs[cell]:
            continue
        if cell == goal:
            path = []
            while cell != start:
                path.append(cell)
                cell = parents[cell]
            return path[::-1]
        x, y = cell
        for dx, dy in moves:
            nxt = (x + dx, y + dy)
            if not free(nxt):
                continue
            if dx and dy and not (free((x + dx, y)) and free((x, y + dy))):
                continue
            if can_step is not None:
                if not can_step(cell,nxt):
                    continue
                if dx and dy:
                    a,b=(x+dx,y),(x,y+dy)
                    if not (can_step(cell,a) and can_step(cell,b) and
                            can_step(a,nxt) and can_step(b,nxt)):
                        continue
            new_cost = cost + (14 if dx and dy else 10)
            if new_cost < costs.get(nxt, float('inf')):
                costs[nxt] = new_cost
                parents[nxt] = cell
                heappush(frontier, (new_cost + heuristic(nxt), -new_cost, next(order), nxt))
    return None


def nearest_reachable(start, cols, rows, blocked, accepts, *, max_nodes=4096, can_step=None):
    """Find a reachable destination in one bounded cardinal search.

    Used by scouting rather than trying A* repeatedly against disconnected
    map regions. None means no destination found within this search budget.
    """
    from collections import deque
    if not (0 <= start[0] < cols and 0 <= start[1] < rows) or start in blocked:
        return None
    seen={start}
    queue=deque([start])
    count=0
    while queue and count<max_nodes:
        cell=queue.popleft()
        count+=1
        if cell!=start and accepts(cell):
            return cell
        x,y=cell
        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
            nxt=x+dx,y+dy
            if 0<=nxt[0]<cols and 0<=nxt[1]<rows and nxt not in blocked and nxt not in seen and (can_step is None or can_step(cell,nxt)):
                seen.add(nxt)
                queue.append(nxt)
    return None


def component_labels(cells, blocked, can_step=None):
    """Static cardinal connectivity; also valid for no-corner-cut diagonals."""
    from collections import deque
    remaining=set(cells)-blocked
    labels={}
    region=0
    while remaining:
        start=remaining.pop()
        region+=1
        labels[start]=region
        queue=deque([start])
        while queue:
            x,y=queue.popleft()
            for nxt in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
                if nxt in remaining and (can_step is None or can_step((x,y),nxt)):
                    remaining.remove(nxt)
                    labels[nxt]=region
                    queue.append(nxt)
    return labels
