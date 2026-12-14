"""Literal 256x256 index-buffer replay from prepared 8.8 raster parameters.

The replay does not derive native geometry. Parameters may be supplied by an
original-engine observation or by an explicitly experimental scene adapter.
"""
from engine.rendering.fixed_voxel import packed_xy,packed_advance,cursor_address
from parsers.voxel_rle import read_sections

FORWARD=0x7df9c0
REVERSE=0x7dfae0
BUFFER_FORWARD=0x757980
BUFFER_REVERSE=0x757bf0

class Visibility:
    def __init__(self):
        self.indices=bytearray(65536)
        self.depth=bytearray(65536)
        self.counts={'all':0,'zero':0,'zero_erases_nonzero':0}

    def store(self,address,color,depth=None):
        if depth is not None and depth<=self.depth[address]: return
        stop=min(65536,address+(2 if depth is not None else 1))
        for pos in range(address,stop):
            self.counts['all']+=1
            if color==0:
                self.counts['zero']+=1
                if self.indices[pos]: self.counts['zero_erases_nonzero']+=1
            self.indices[pos]=color
            if depth is not None: self.depth[pos]=depth

    def nonzero(self,plane='indices'):
        return [[i,v] for i,v in enumerate(getattr(self,plane)) if v]


def draw_section(target,section,p,pages,shade):
    nx,ny,nz=p['sizes']
    if tuple(p['sizes'])!=section.size: raise ValueError('Raster/section size mismatch')
    mode=p['entry']
    if mode not in (FORWARD,REVERSE,BUFFER_FORWARD,BUFFER_REVERSE): raise ValueError('Unknown raster mode')
    reverse=mode in (REVERSE,BUFFER_REVERSE)
    buffered=mode in (BUFFER_FORWARD,BUFFER_REVERSE)
    xy=p['axis_xy'];zsteps=p.get('axis_z',(0,0,0))
    stride=[packed_xy(*a) for a in xy]
    ox,oy=p['origin_xy']
    base,xstep,ystep=p['column_steps']
    for y in range(ny):
        for x in range(nx):
            column=base+x*xstep+y*ystep
            if buffered:
                cx=(ox+x*xy[0][0]+y*xy[1][0])&65535
                cy=(oy+x*xy[0][1]+y*xy[1][1])&65535
                cz=(p['origin_z']+x*zsteps[0]+y*zsteps[1])&65535
            else:
                cursor=(packed_xy(ox,oy)+x*stride[0]+y*stride[1])&0xffffffff
            for kind,a,b in section.events(column,reverse):
                amount=a if kind=='skip' else 1
                if kind=='voxel':
                    color=shade(a,pages[b])
                    if buffered: target.store(cursor_address(cx,cy),color,cz>>8)
                    else: target.store(cursor_address(cursor&65535,cursor>>16),color)
                if buffered:
                    cx=(cx+amount*xy[2][0])&65535
                    cy=(cy+amount*xy[2][1])&65535
                    cz=(cz+amount*zsteps[2])&65535
                elif kind=='skip':
                    cursor=packed_advance(cursor,amount*xy[2][0],amount*xy[2][1])
                else:
                    cursor=(cursor+stride[2])&0xffffffff


def replay(raw,params,order,pages,vpl,buffered=False):
    sections=read_sections(raw)
    if sorted(order)!=list(range(len(sections))) or len(params)!=len(order): raise ValueError('Invalid section order')
    if len(pages)!=256 or len(vpl)<784+32*256: raise ValueError('Invalid shading data')
    result=Visibility()
    order=order[::-1] if buffered else order
    for index,p in zip(order,params):
        draw_section(result,sections[index],p,pages,lambda color,page:vpl[784+256*page+color])
    return result
