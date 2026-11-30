"""CPU voxel point rasterizer; cache eight static facings per asset."""
from types import SimpleNamespace
import pygame
from parsers.voxel import Vxl,Hva,project

def sprite_from_voxel(vxl,hva,palette=None):
    model=Vxl(vxl)
    motion=Hva(hva) if hva else None
    palette=palette or model.palette
    frames=[]
    for direction in range(8):
        points=project(model,motion,0,direction)
        surface=pygame.Surface((80,80),pygame.SRCALPHA)
        if points:
            xs=[p[1] for p in points];ys=[p[2] for p in points]
            scale=min(68/max(1,max(xs)-min(xs)),68/max(1,max(ys)-min(ys)))
            ox=(min(xs)+max(xs))/2;oy=(min(ys)+max(ys))/2
            for _,x,y,c in points:
                pygame.draw.rect(surface,palette[c],(int(40+(x-ox)*scale),int(40+(y-oy)*scale),max(1,min(4,int(scale)+1)),max(1,min(4,int(scale)+1))))
        frames.append(surface)
    return SimpleNamespace(frames=frames)
