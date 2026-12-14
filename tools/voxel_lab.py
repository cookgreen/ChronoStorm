"""RB14-V: render controlled voxel poses from user-owned RA2/YR assets."""
import argparse,json,os
from pathlib import Path
from hashlib import sha256
from dataclasses import asdict
from time import perf_counter
from engine.rendering.voxel_lighting import VoxelLighting,LEGACY_VECTOR,RETAIL_CANDIDATE
from engine.rendering.map_lighting import MapLighting
from engine.rendering.palette_remap import hsv_color

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',required=True);p.add_argument('--output',required=True)
    p.add_argument('--edition',choices=('ra2','yr'),default='ra2')
    p.add_argument('--theater',choices=('tem','sno','urb','ubn','des','lun'),default='tem')
    p.add_argument('--units',nargs='+',default=['HTNK','MTNK','APOC'])
    p.add_argument('--headings',nargs='+',type=int,default=list(range(0,32,4)))
    p.add_argument('--turret',type=int);p.add_argument('--frame',type=int,default=0)
    p.add_argument('--elevation',type=int,choices=range(-2,3),default=0)
    p.add_argument('--owner',default='Soviet');p.add_argument('--hsv')
    p.add_argument('--mode',choices=('legacy','retail','corrected','custom','reference'),default='retail')
    p.add_argument('--light',nargs=3,type=float);p.add_argument('--specular',type=float,default=3.)
    p.add_argument('--ambient',type=float,default=1.);p.add_argument('--tint',nargs=3,type=float,default=(1.,1.,1.))
    p.add_argument('--extra-light',type=float,help='Override category ambient addition; default Rules.ini')
    p.add_argument('--view-vector',nargs=3,type=float)
    p.add_argument('--raster',choices=('ordered','solid','fixed'),default='ordered')
    p.add_argument('--native-remap',action=argparse.BooleanOptionalAction,default=True,help='Measured YR house color ramp; explicit HSV recommended')
    p.add_argument('--native-size',action='store_true',help='Preview models at original pixel size')
    p.add_argument('--native565',action='store_true',help='Observed YR palette arithmetic with provisional scene adapter')
    p.add_argument('--rgb565',action='store_true',help='Experimental 16-bit display quantization')
    p.add_argument('--terrain-background',action='store_true',help='Use real flat TMP terrain in the preview atlas')
    p.add_argument('--no-shadow',action='store_true');p.add_argument('--view',action='store_true',help='Open local atlas viewer')
    a=p.parse_args(argv)
    if not a.view: os.environ.setdefault('SDL_VIDEODRIVER','dummy')
    os.environ.setdefault('SDL_AUDIODRIVER','dummy')
    import pygame
    from engine.asset_manager import AssetManager
    from engine.resource_layout import mount_install
    from game.entities.type_registry import TypeRegistry
    from game.entities.unit_factory import UnitFactory
    from parsers.pal_parser import PalParser
    from engine.font_manager import get_font
    if any(not 0<=h<32 for h in a.headings): p.error('headings are 0..31')
    if a.turret is not None and not 0<=a.turret<32: p.error('turret is 0..31')
    if len(a.units)*len(a.headings)>256: p.error('Maximum 256 poses per run')
    out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    pygame.init();pygame.display.set_mode((1,1))
    assets=AssetManager()
    try:
        mount_install(assets,a.assets,a.edition)
        rules='rulesmd.ini' if a.edition=='yr' else 'rules.ini'
        art='artmd.ini' if a.edition=='yr' else 'art.ini'
        reg=TypeRegistry.load(assets,loose_dir=a.assets,rules_name=rules,art_name=art)
        raw=assets.get_file('unit'+a.theater+'.pal')
        if not raw: raise FileNotFoundError('Theater unit palette')
        light=VoxelLighting(a.mode,tuple(a.light or (LEGACY_VECTOR if a.mode=='legacy' else RETAIL_CANDIDATE)),tuple(a.view_vector or ((0.,-.447214,.894427) if a.mode=='legacy' else (0.,0.,1.))),specular=a.specular,rgb565=a.rgb565,raster=a.raster,native565=a.native565,native_remap=a.native_remap)
        factory=UnitFactory(reg,assets,PalParser(raw).colors,light)
        if a.hsv:
            factory.house_colors[a.owner.casefold()]=hsv_color(a.hsv)
            if a.native_remap:
                from engine.rendering.native_remap import parse_hsv
                factory.house_hsv[a.owner.casefold()]=parse_hsv(a.hsv)
        extra=tuple(a.extra_light if a.extra_light is not None else reg.rules.get_float('AudioVisual',k,0.) for k in ('ExtraUnitLight','ExtraInfantryLight','ExtraAircraftLight'))
        environment=MapLighting(ambient=a.ambient,tint=tuple(a.tint),unit_lights=extra)
        rows=[];cell=176
        sheet=pygame.Surface((len(a.headings)*cell, len(a.units)*cell))
        sheet.fill((28,33,39));font=get_font('sans',15)
        background_tile=None
        if a.terrain_background:
            from game.world.terrain import TerrainAtlas
            theater={'tem':'TEMPERATE','sno':'SNOW','urb':'URBAN','ubn':'NEWURBAN','des':'DESERT','lun':'LUNAR'}[a.theater]
            terrain=TerrainAtlas(assets,theater,strict=True,edition=a.edition,loose_dir=a.assets)
            tile,_,_=terrain.images(0,0)
            background_tile=terrain.names[0]
            # Use original pixel size; tile the preview only, never the body outputs.
            w,h=sheet.get_size()
            for y in range(-30,h+30,15):
                for x in range(-60,w+60,60):
                    sheet.blit(tile,(x+(30 if (y//15)%2 else 0),y))
        for j,identifier in enumerate(a.units):
            factors=environment.sample(0,0,category=reg.get(identifier).category)
            if not reg.get(identifier).voxel: raise ValueError(identifier+' is not VXL')
            if reg.get(identifier).category=='aircraft':
                # Lab-only preview: no implication that aircraft gameplay exists.
                spec=reg.get(identifier)
                from game.entities.voxel_sprite import sprite_from_voxel
                from parsers.vpl import Vpl
                from engine.rendering.palette_remap import remap_palette
                from game.world.stock_setup import owner_color
                key=spec.image.lower().removesuffix('.vxl')
                vxl=assets.get_file(key+'.vxl');hva=assets.get_file(key+'.hva')
                if not vxl or not hva: raise FileNotFoundError(key)
                vplraw=assets.get_file('voxels.vpl');vpl=Vpl(vplraw) if vplraw else None
                lo,hi=(vpl.first_remap,vpl.last_remap) if vpl else (16,31)
                pal=remap_palette(factory.palette,factory.house_colors.get(a.owner.casefold(),owner_color(a.owner)),lo,hi,saturation=light.remap_saturation)
                if a.native_remap and (lo,hi)==(16,31):
                    from engine.rendering.native_remap import apply,from_rgb
                    base=factory.house_colors.get(a.owner.casefold(),owner_color(a.owner))
                    pal=apply(factory.palette,factory.house_hsv.get(a.owner.casefold()) or (from_rgb(base) if base is not None else None),lo,hi)
                s=sprite_from_voxel(vxl,hva,pal,vpl=vpl,lighting=light,shadow_index=spec.shadow_index)
            else: s=factory.create(identifier,0,0,a.owner).shp
            for i,h in enumerate(a.headings):
                turret=h if a.turret is None else a.turret
                t=perf_counter()
                image=s.image(a.frame,h,turret,a.elevation,factors=factors,shadow_enabled=not a.no_shadow)
                elapsed=perf_counter()-t
                body=s.image(a.frame,h,turret,a.elevation,factors=factors,shadow_enabled=False)
                rect=body.get_bounding_rect(min_alpha=128)
                if not rect.width: raise ValueError('Empty pose: '+identifier)
                stem=f'{identifier}_h{h:02d}_t{turret:02d}_f{a.frame}_e{a.elevation}'
                pygame.image.save(image,str(out/(stem+'.png')))
                pygame.image.save(body,str(out/(stem+'_body.png')))
                preview=image.copy()
                if a.native_size:
                    # Crop transparent margins only; preserve the original pixel size.
                    preview=preview.subsurface(preview.get_bounding_rect(min_alpha=1)).copy()
                    if max(preview.get_size())>cell-22: raise ValueError('Native-size pose exceeds atlas cell')
                else: preview=pygame.transform.scale(preview,(image.get_width()*2,image.get_height()*2))
                if not a.native_size and max(preview.get_size())>cell-22:
                    ratio=(cell-22)/max(preview.get_size())
                    preview=pygame.transform.scale(preview,(max(1,int(preview.get_width()*ratio)),max(1,int(preview.get_height()*ratio))))
                sheet.blit(preview,preview.get_rect(center=(i*cell+cell//2,j*cell+cell//2)))
                sheet.blit(font.render(f'{identifier} / {h}',True,(230,233,237)),(i*cell+8,j*cell+4))
                rows.append(dict(unit=identifier,hull=h,turret=turret,frame=a.frame,elevation=a.elevation,
                                 body_file=stem+'_body.png',anchor=list(s.ground_anchor),bounds=list(rect),
                                 seconds=elapsed,body_pixels=pygame.mask.from_surface(body,127).count(),
                                 shadow_only_pixels=pygame.mask.from_surface(image,0).count()-pygame.mask.from_surface(body,0).count(),
                                 full_bounds=list(image.get_bounding_rect(min_alpha=1)),
                                 vpl_used=s.vpl is not None,factors=list(factors),cache_entries=len(s.cache),
                                 ordered_fallbacks=s.ordered_fallbacks,ordered_last_error=s.ordered_last_error,
                                 indexed_hits=s.ordered_scene.hits if s.ordered_scene else 0,
                                 indexed_misses=s.ordered_scene.misses if s.ordered_scene else 0))
            factory.sprites.clear()
        pygame.image.save(sheet,str(out/'atlas.png'))
        vplraw=assets.get_file('voxels.vpl')
        manifest=dict(edition=a.edition,theater=a.theater,owner=a.owner,hsv=a.hsv,lighting=asdict(light),ambient=a.ambient,tint=a.tint,unit_lights=extra,
                      palette_sha256=sha256(raw).hexdigest(),vpl_sha256=sha256(vplraw).hexdigest() if vplraw else None,
                      verified_native=False,background_tile=background_tile,native_size=a.native_size,poses=rows)
        (out/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
        if a.view:
            screen=pygame.display.set_mode((min(sheet.get_width(),1200),min(sheet.get_height(),800)),pygame.RESIZABLE)
            pygame.display.set_caption('ChronoStorm Voxel Laboratory | arrows scroll, ESC exits')
            x=y=0;clock=pygame.time.Clock();running=True
            while running:
                for e in pygame.event.get():
                    if e.type==pygame.QUIT or e.type==pygame.KEYDOWN and e.key==pygame.K_ESCAPE: running=False
                    elif e.type==pygame.KEYDOWN:
                        x+=80*((e.key==pygame.K_RIGHT)-(e.key==pygame.K_LEFT))
                        y+=80*((e.key==pygame.K_DOWN)-(e.key==pygame.K_UP))
                x=max(0,min(x,max(0,sheet.get_width()-screen.get_width())))
                y=max(0,min(y,max(0,sheet.get_height()-screen.get_height())))
                screen.fill((20,20,20));screen.blit(sheet,(-x,-y));pygame.display.flip();clock.tick(30)
        print('Rendered',len(rows),'poses to',out)
    finally:
        assets.close();pygame.quit()
    return 0
if __name__=='__main__': raise SystemExit(main())
