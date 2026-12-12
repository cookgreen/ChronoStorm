"""Screen-space inward shroud feather. Never sample hidden terrain."""
import pygame

def feather_known(layer, scale=12):
    """Multiply visible RGB by a softened coverage mask, leaving alpha intact.
    Down/up sampling clamps at viewport edges; no unseen terrain is drawn.
    This is an independent visual approximation, not Westwood shroud art.
    """
    w,h=layer.get_size()
    if not w or not h: return
    coverage=pygame.mask.from_surface(layer,0).to_surface(
        surface=pygame.Surface((w,h)),setcolor=(255,255,255),unsetcolor=(0,0,0))
    low=pygame.transform.smoothscale(coverage,(max(1,(w+scale-1)//scale),max(1,(h+scale-1)//scale)))
    mask=pygame.transform.smoothscale(low,(w,h))
    # SDL integer resampling can turn uniform white into 253/254.
    mask.fill((5,5,5),special_flags=pygame.BLEND_RGB_ADD)
    layer.blit(mask,(0,0),special_flags=pygame.BLEND_RGB_MULT)
    layer.blit(mask,(0,0),special_flags=pygame.BLEND_RGB_MULT)


def light_sprite(image,value):
    """Same opaque silhouette as a TMP base or cliff extension."""
    if image is None: return None
    return pygame.mask.from_surface(image,0).to_surface(
        surface=pygame.Surface(image.get_size(),pygame.SRCALPHA),
        setcolor=(value,value,value,255),unsetcolor=(0,0,0,0))


def feather_visibility(layer,lighting,scale=8):
    """Soften current/explored brightness in draw order without drawing hidden art."""
    w,h=layer.get_size()
    if not w or not h: return
    low=pygame.transform.smoothscale(lighting,(max(1,(w+scale-1)//scale),max(1,(h+scale-1)//scale)))
    mask=pygame.transform.smoothscale(low,(w,h))
    mask.fill((3,3,3),special_flags=pygame.BLEND_RGB_ADD)
    layer.blit(mask,(0,0),special_flags=pygame.BLEND_RGB_MULT)
