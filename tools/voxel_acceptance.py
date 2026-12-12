"""Render a source-backed VXL atlas and record canvas/pixel/pose metrics."""
import argparse, json, os
from pathlib import Path
from time import perf_counter
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT','1')
import pygame
from engine.font_manager import get_font
from engine.asset_manager import AssetManager
from engine.resource_layout import mount_install
from game.entities.type_registry import TypeRegistry
from game.entities.unit_factory import UnitFactory
from parsers.pal_parser import PalParser


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',required=True)
    p.add_argument('--output',required=True)
    p.add_argument('--units',nargs='+',default=['HTNK','MTNK','APOC','HARV','CMIN','V3'])
    args=p.parse_args()
    dst=Path(args.output);dst.mkdir(parents=True,exist_ok=True)
    pygame.init()
    pygame.display.set_mode((1,1))
    manager=AssetManager()
    try:
        mount_install(manager,args.assets,'ra2')
        reg=TypeRegistry.load(manager,loose_dir=args.assets)
        factory=UnitFactory(reg,manager,PalParser(manager.get_file('unittem.pal')).colors)
        font=get_font('sans',18)
        small=get_font('sans',14)
        headings=tuple(range(0,32,4))
        cell_w,cell_h=148,126
        sheet=pygame.Surface((140+8*cell_w,80+len(args.units)*cell_h))
        sheet.fill((28,36,42))
        def label(text,x,y,f=font,c=(224,231,234)):
            sheet.blit(f.render(text,True,c),(x,y))
        label('ChronoStorm | Original RA2 VXL / HVA — 8 headings',14,12)
        for i,h in enumerate(headings):
            label(str(h),140+i*cell_w+64,52,small)
        report=[]
        for row,id in enumerate(args.units):
            started=perf_counter()
            u=factory.create(id,0,0,'Allied' if id in ('MTNK','CMIN') else 'Soviet')
            s=u.shp
            top=80+row*cell_h
            label(id,12,top+12)
            label(' / '.join(r for r,_,_,_ in s.parts),12,top+38,small)
            metrics=[]
            for i,h in enumerate(headings):
                image=s.image(0,h,h)
                rect=image.get_bounding_rect(min_alpha=128)
                if not rect.width or not rect.height: raise ValueError(id+' empty pose')
                if rect.left==0 or rect.top==0 or rect.right==image.get_width() or rect.bottom==image.get_height():
                    raise ValueError(id+' clipped pose')
                x=140+i*cell_w+cell_w//2;y=top+84
                # Ground diamond and cross show the actual model origin.
                pygame.draw.polygon(sheet,(50,65,66),[(x-60,y),(x,y-30),(x+60,y),(x,y+30)],1)
                pygame.draw.line(sheet,(85,105,105),(x-4,y),(x+4,y))
                pygame.draw.line(sheet,(85,105,105),(x,y-4),(x,y+4))
                doubled=pygame.transform.scale2x(image)
                sheet.blit(doubled,(x-2*s.ground_anchor[0],y-2*s.ground_anchor[1]))
                metrics.append(dict(heading=h,body_bounds=list(rect),body_pixels=pygame.mask.from_surface(image,127).count()))
            # Independent turret angle sweep and barrel elevation exercise.
            variants=[]
            for h in (0,8,16,24):
                for e in (-2,0,2):
                    image=s.image(0,0,h,e)
                    rect=image.get_bounding_rect(min_alpha=128)
                    if not rect.width or min(rect.left,rect.top,image.get_width()-rect.right,image.get_height()-rect.bottom)<=0:
                        raise ValueError(id+' clipped attachment variant')
                    variants.append((h,e))
            report.append(dict(id=id,image=u.unit_type.image,canvas=list(s.canvas_size),anchor=list(s.ground_anchor),
                scale=s.scale,offset_leptons=s.turret_offset,poses=metrics,attachment_variants=variants,
                parts=[dict(role=r,limbs=len(m.limbs),frames=h.frames if h else 1) for r,m,h,_ in s.parts],
                seconds=round(perf_counter()-started,3)))
            factory.sprites.clear()
        pygame.image.save(sheet,str(dst/'direction_atlas.png'))
        (dst/'voxel_report.json').write_text(json.dumps(report,indent=2),encoding='utf8')
        print('Rendered',len(report)*8,'headings and',sum(len(r['attachment_variants']) for r in report),'attachment variants')
    finally:
        manager.close()
        pygame.quit()

if __name__=='__main__': main()
