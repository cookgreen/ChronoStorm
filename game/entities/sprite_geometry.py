"""Shared pixel picking for SHP and voxel art. Shadow-only pixels are not targets."""
def body_pixel_at(image, rect, pos):
    if not rect.collidepoint(pos):
        return False
    pixel=image.get_at((int(pos[0]-rect.x),int(pos[1]-rect.y)))
    key=image.get_colorkey()
    # Current engine SHP and VXL shadows are translucent black (112 or 100).
    if key is not None and pixel[:3] == key[:3]:
        return False
    return pixel.a >= 128 and (image.get_alpha() is None or image.get_alpha() >= 128)
