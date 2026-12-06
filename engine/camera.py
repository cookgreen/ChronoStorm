"""RTS viewport navigation shared by keyboard, edge-scroll and middle drag."""
from math import isfinite, hypot


class CameraController:
    def __init__(self, edge_margin=32, speed=780.0):
        self.edge_margin = max(1, int(edge_margin))
        self.speed = float(speed)
        self.dragging = False
        self.last_position = None

    def begin_drag(self, position):
        self.dragging = True
        self.last_position = tuple(position)

    def end_drag(self):
        self.dragging = False
        self.last_position = None

    def drag(self, position, map_system, viewport):
        if not self.dragging or self.last_position is None:
            return False
        x, y = position
        dx = x - self.last_position[0]
        dy = y - self.last_position[1]
        self.last_position = (x, y)
        if dx or dy:
            map_system.pan(dx, dy, viewport)
        return bool(dx or dy)

    def scroll_delta(self, mouse, viewport, dt, ui_hovered=False,
                     selection_dragging=False, key_vector=(0, 0), *, screen_size=None,
                     focused=True, pointer_pressed=False):
        """Return screen-space map offset delta; positive moves terrain right/down."""
        left, top, width, height = viewport
        right, bottom = left + width, top + height
        dt = float(dt)
        dt = max(0.0,min(dt,0.1)) if isfinite(dt) else 0.0
        kx,ky=map(float,key_vector)
        if not (isfinite(kx) and isfinite(ky)):
            return 0.0,0.0
        length=max(1.0,hypot(kx,ky))
        dx = kx/length * self.speed * dt
        dy = ky/length * self.speed * dt
        if self.dragging or not focused: return 0.0,0.0
        if kx or ky: return dx,dy
        if selection_dragging or pointer_pressed:
            return dx,dy
        # The physical right screen edge is outside the gameplay viewport
        # because the sidebar occupies it. Permit that edge without scrolling
        # when hovering normal production buttons.
        physical_right = (screen_size is not None and
                          screen_size[0]-self.edge_margin <= mouse[0] < screen_size[0]
                          and top <= mouse[1] < bottom)
        if physical_right:
            return -self.speed*dt,0.0
        if ui_hovered or not (left <= mouse[0] < right and top <= mouse[1] < bottom):
            return dx,dy

        margin = min(self.edge_margin, max(1, width // 3), max(1, height // 3))
        x, y = mouse
        if x < left + margin:
            dx += self.speed * (left + margin - x) / margin * dt
        elif x >= right - margin:
            dx -= self.speed * (x - (right - margin) + 1) / margin * dt
        if y < top + margin:
            dy += self.speed * (top + margin - y) / margin * dt
        elif y >= bottom - margin:
            dy -= self.speed * (y - (bottom - margin) + 1) / margin * dt
        length=hypot(dx,dy)
        cap=self.speed*dt
        if length>cap and length: dx,dy=dx*cap/length,dy*cap/length
        return dx, dy


def screen_to_map_float(map_system, screen_x, screen_y):
    """Use visible ground when available; retain legacy inverse outside map."""
    ground_hit = getattr(map_system,'ground_hit',None)
    if ground_hit is not None:
        hit = ground_hit(screen_x,screen_y)
        if hit is not None:
            return hit.point
    half_w = map_system.tile_width / 2.0
    half_h = map_system.tile_height / 2.0
    ax = (screen_x - map_system.offset_x) / half_w
    ay = (screen_y - map_system.offset_y) / half_h
    x = (ax + ay) / 2.0
    y = (ay - ax) / 2.0
    for _ in range(3):
        height = map_system.height_at(x, y)
        x = (ax + ay + height) / 2.0
        y = (ay - ax + height) / 2.0
    return x, y


def minimap_view_polygon(map_system, viewport, radar_rect):
    """Project the four viewport corners into the top-down minimap."""
    left, top, width, height = viewport
    corners = (
        (left, top), (left + width, top),
        (left + width, top + height), (left, top + height),
    )
    points = []
    for sx, sy in corners:
        x, y = screen_to_map_float(map_system, sx, sy)
        px = radar_rect.x + x * radar_rect.width / max(1, map_system.cols)
        py = radar_rect.y + y * radar_rect.height / max(1, map_system.rows)
        points.append((round(px), round(py)))
    return points
