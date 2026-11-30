"""Deterministic, reachable and unique squad destinations."""
from game.world.pathfinding import find_path


def choose_slot(start, target, cols, rows, blocked=(), unavailable=()):
    """Choose a reachable cell near target; unavailable only excludes destinations."""
    if not (0 <= target[0] < cols and 0 <= target[1] < rows):
        return None
    blocked, unavailable = set(blocked), set(unavailable)
    tx, ty = target
    cells = [(x, y) for x in range(cols) for y in range(rows)
             if (x, y) not in blocked and (x, y) not in unavailable]
    cells.sort(key=lambda c: (
        max(abs(c[0]-tx), abs(c[1]-ty)),
        (c[0]-tx)**2 + (c[1]-ty)**2,
        abs(c[0]-start[0]) + abs(c[1]-start[1]), c))
    for cell in cells:
        if find_path(start, cell, cols, rows, blocked) is not None:
            return cell
    return None


def occupied_cells(movement):
    """Reserve both endpoints while a unit traverses a segment."""
    cells = {movement.cell}
    if (movement.x, movement.y) != movement.cell and movement.path:
        cells.add(movement.path[0])
    return cells


def segment_clear(start, end, blocked):
    if end in blocked:
        return False
    dx, dy = end[0]-start[0], end[1]-start[1]
    return not (dx and dy and (
        (start[0]+dx, start[1]) in blocked or
        (start[0], start[1]+dy) in blocked))
