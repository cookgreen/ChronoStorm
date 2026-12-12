"""RA2 front-end skin: locally mounted, inspected original PCX elements.

IDs are archive-specific RA2 CRCs; the original filenames were not recovered.
No image bytes are distributed. Fallback is visibly labelled, never retail art.
"""
import io
import pygame
from engine.font_manager import get_font, match_font, load_optional_font

SIZE=(1120,760)
# role: archive, CRC (hex), source dimensions
ELEMENTS={
    'title':('neutral.mix','BD3494BF',(856,736)),
    'panel':('neutral.mix','613AF2D2',(856,736)),
    'soviet':('neutral.mix','E11679D1',(632,568)),
    'allied':('neutral.mix','9A9046DD',(632,568)),
    'button':('local.mix','802D192A',(114,24)),
    'accept':('local.mix','5934C809',(163,37)),
    'left':('local.mix','20DB09F7',(18,18)),
    'right':('local.mix','173AEE64',(18,18)),
    'up':('local.mix','9402062B',(18,22)),
    'down':('local.mix','85FF1B15',(18,22)),
    'back':('local.mix','A3829BD9',(24,24)),
    'random':('local.mix','C88D8BDB',(24,24)),
    'divider':('local.mix','C721A539',(145,4)),
    'flag_soviet':('local.mix','4E809E1E',(47,23)),
    'flag_allied':('local.mix','698B01AD',(47,23)),
    'ready':('local.mix','6785026F',(15,15)),
    'unready':('local.mix','53DE3D20',(15,15)),
}
TRANSPARENT={'flag_soviet','flag_allied','ready','unready'}
GOLD=(246,212,142); TEXT=(239,234,211); MUTED=(176,179,157); RED=(244,125,99)

def signed_crc(hex_id):
    n=int(hex_id,16)
    return n if n<2**31 else n-2**32

def read_element(assets,role):
    archive,ident,size=ELEMENTS[role]
    for name,mix in reversed(assets.named_mixes):
        if name.casefold()==archive:
            raw=mix.read_id(signed_crc(ident))
            if raw is not None:
                if raw[:1]!=b'\x0a': raise ValueError(f'{role}: expected PCX')
                image=pygame.image.load(io.BytesIO(raw),'image.pcx').convert()
                if image.get_size()!=size: raise ValueError(f'{role}: PCX size changed')
                if role in TRANSPARENT:
                    image.set_colorkey((255,0,255))
                    # Materialize alpha before smoothscale; SDL drops the color key.
                    transparent=pygame.Surface(size,pygame.SRCALPHA)
                    transparent.blit(image,(0,0));image=transparent
                return image
    raise FileNotFoundError(f'{archive}:{ident}')

def nine_slice(image,size,border=5):
    """Preserve the original border pixels when stretching a button or panel."""
    w,h=size; sw,sh=image.get_size()
    b=min(border,sw//3,sh//3,w//3,h//3)
    if not b: return pygame.transform.scale(image,size)
    result=pygame.Surface(size)
    srcx=(0,b,sw-b,sw); srcy=(0,b,sh-b,sh)
    dstx=(0,b,w-b,w); dsty=(0,b,h-b,h)
    for y in range(3):
        for x in range(3):
            s=pygame.Rect(srcx[x],srcy[y],srcx[x+1]-srcx[x],srcy[y+1]-srcy[y])
            d=pygame.Rect(dstx[x],dsty[y],dstx[x+1]-dstx[x],dsty[y+1]-dsty[y])
            result.blit(pygame.transform.scale(image.subsurface(s),d.size),d)
    return result

def fit(image,rect):
    factor=min(rect.w/image.get_width(),rect.h/image.get_height())
    size=tuple(max(1,int(v*factor)) for v in image.get_size())
    return pygame.transform.smoothscale(image,size)

class RetailSkin:
    def __init__(self,assets=None):
        self.images={}; self.errors={}; self.cache={}
        self.fonts={n:get_font('Arial,DejaVu Sans',n,bold=n>=22)
                    for n in (14,16,18,20,22,26,32,40)}
        self.cjk_path=next((p for name in ('microsoftyahei','notosanscjksc','notosanscjktc','simhei','simsun','AR PL SungtiL GB')
                            if (p:=match_font(name))),None)
        self.cjk_fonts={}
        for role in ELEMENTS:
            try:
                if assets is None: raise FileNotFoundError('No original UI archives mounted')
                self.images[role]=read_element(assets,role)
            except (ValueError,OSError,pygame.error) as exc:
                self.errors[role]=str(exc)

    def font(self,size,value=''):
        if self.cjk_path and any('\u2e80'<=ch<='\uffef' for ch in str(value)):
            if size not in self.cjk_fonts:
                self.cjk_fonts[size]=load_optional_font(self.cjk_path,size,bold=size>=22)
            return self.cjk_fonts[size] or self.fonts[size]
        return self.fonts[size]

    @property
    def provenance(self):
        return {k:f'{ELEMENTS[k][0]}:{ELEMENTS[k][1]}' for k in self.images}

    def texture(self,screen,role,rect,sliced=False):
        rect=pygame.Rect(rect)
        if rect.w<1 or rect.h<1:return
        key=(role,rect.size,sliced)
        if key not in self.cache:
            image=self.images.get(role)
            if image is None:
                image=pygame.Surface(rect.size);image.fill((39,39,31) if role=='panel' else (83,30,25))
                pygame.draw.rect(image,(127,105,72),image.get_rect(),2)
            else:
                image=nine_slice(image,rect.size) if sliced else pygame.transform.smoothscale(image,rect.size)
            if len(self.cache)>=100:self.cache.clear()
            self.cache[key]=image
        screen.blit(self.cache[key],rect)

    def image(self,screen,role,rect):
        rect=pygame.Rect(rect);image=self.images.get(role)
        if image is None:return
        key=('fit',role,rect.size)
        if key not in self.cache:self.cache[key]=fit(image,rect)
        im=self.cache[key];screen.blit(im,im.get_rect(center=rect.center))

    def text(self,screen,value,pos,size=18,color=TEXT,limit=None,center=False):
        value=str(value);font=self.font(size,value)
        if limit is not None and font.size(value)[0]>limit:
            while value and font.size(value+'...')[0]>limit:value=value[:-1]
            value+='...'
        surf=font.render(value,True,color)
        rect=surf.get_rect(center=pos) if center else surf.get_rect(topleft=pos)
        screen.blit(surf,rect)

    def button(self,screen,rect,label,hover=False,enabled=True,accept=False,pressed=False,icon=None):
        rect=pygame.Rect(rect)
        self.texture(screen,'accept' if accept else 'button',rect,True)
        if hover and enabled:pygame.draw.rect(screen,GOLD,rect,2)
        if pressed or not enabled:
            shade=pygame.Surface(rect.size,pygame.SRCALPHA);shade.fill((0,0,0,75 if pressed else 160));screen.blit(shade,rect)
        if icon:self.image(screen,icon,(rect.x+9,rect.centery-12,24,24))
        center=(rect.centerx+(13 if icon else 0),rect.centery)
        self.text(screen,label,center,18,TEXT if enabled else MUTED,rect.w-(46 if icon else 18),True)

    def heading(self,screen,title,subtitle):
        self.texture(screen,'panel',screen.get_rect(),True)
        self.text(screen,'CHRONOSTORM',(24,16),26,GOLD)
        self.text(screen,title,(24,48),32)
        font=self.fonts[16]
        self.text(screen,subtitle,(max(420,1096-font.size(subtitle)[0]),27),16,MUTED,670)
        self.texture(screen,'divider',(24,94,1072,4))
        if self.errors:self.text(screen,f'UI resources missing: {len(self.errors)} (fallback active)',(24,740),14,RED,1050)

    def well(self,screen,rect):
        rect=pygame.Rect(rect)
        pygame.draw.rect(screen,(12,14,10),rect)
        pygame.draw.rect(screen,(91,88,66),rect,2)
        pygame.draw.rect(screen,(25,26,19),rect.inflate(-4,-4),1)

class View:
    """Logical 1120x760 canvas, letterboxed and mouse-mapped in resized windows."""
    def __init__(self,title):
        pygame.init()
        self.screen=pygame.display.set_mode(SIZE,pygame.RESIZABLE)
        pygame.display.set_caption(title)
        self.canvas=pygame.Surface(SIZE).convert()
        self.clock=pygame.time.Clock()

    def area(self):
        w,h=self.screen.get_size()
        scale=min(w/SIZE[0],h/SIZE[1])
        rect=pygame.Rect(0,0,max(1,int(SIZE[0]*scale)),max(1,int(SIZE[1]*scale)))
        rect.center=(w//2,h//2)
        return rect

    def point(self,pos):
        area=self.area()
        if not area.collidepoint(pos):return (-1,-1)
        return (int((pos[0]-area.x)*SIZE[0]/area.w),int((pos[1]-area.y)*SIZE[1]/area.h))

    def present(self):
        area=self.area();self.screen.fill((0,0,0))
        self.screen.blit(self.canvas if area.size==SIZE else pygame.transform.smoothscale(self.canvas,area.size),area)
        pygame.display.flip()

    def events(self):
        for event in pygame.event.get():
            if event.type==pygame.VIDEORESIZE:
                self.screen=pygame.display.set_mode((max(320,event.w),max(240,event.h)),pygame.RESIZABLE)
                continue
            if hasattr(event,'pos'):
                event=pygame.event.Event(event.type,dict(event.dict,pos=self.point(event.pos)))
            yield event
