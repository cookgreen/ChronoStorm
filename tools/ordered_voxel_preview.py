"""Render actual user-owned assets using the measured flat RLE preview path."""
import argparse,os,json,hashlib
from pathlib import Path
from time import perf_counter
from statistics import mean
from tools.native_voxel_audit import load_observations,REF
from engine.rendering.native_camera import draw_matrix,DRAW_BITS
from engine.rendering.native_remap import apply,parse_hsv
from engine.rendering.ordered_geometry import prepare
from engine.rendering.ordered_voxel import Visibility,draw_section
from parsers.voxel import Vxl,Hva
from parsers.voxel_rle import read_sections
from parsers.voxel_pose import limb_matrix,steps,LEPTON_TO_MODEL


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',required=True)
    p.add_argument('--observations',required=True)
    p.add_argument('--fetch',action='store_true')
    p.add_argument('--output',required=True)
    p.add_argument('--edition',choices=('ra2','yr'),default='ra2')
    p.add_argument('--units',nargs='+',default=['MTNK','HTNK','APOC','HTK'])
    p.add_argument('--headings',nargs='+',type=int,default=[0,8,16,24])
    p.add_argument('--color',default='DarkBlue',help='Rules Colors scheme name')
    a=p.parse_args(argv)
    if not 1<=len(a.units)<=8 or not 1<=len(a.headings)<=8 or any(not 0<=h<32 for h in a.headings):
        p.error('Use 1..8 units and 1..8 unique headings in 0..31')
    if len(set(a.headings))!=len(a.headings) or len(set(a.units))!=len(a.units): p.error('Duplicate pose key')
    data=load_observations(a.observations,a.fetch)
    obs={}
    for h in a.headings:
        cases=[c for c in data['camera']['cases'] if c['step']==h]
        if {c['mode'] for c in cases}!={2,4} or any(tuple(c['draw_matrix_bits'])!=DRAW_BITS[h] for c in cases):
            raise ValueError('Camera observation mismatch')
        obs[h]=(draw_matrix(h),{c['mode']:bytes.fromhex(c['pages']) for c in cases})
    os.environ.setdefault('SDL_VIDEODRIVER','dummy')
    os.environ.setdefault('SDL_AUDIODRIVER','dummy')
    import pygame
    from engine.asset_manager import AssetManager
    from engine.resource_layout import mount_install
    from game.entities.type_registry import TypeRegistry
    from parsers.pal_parser import PalParser
    from game.world.terrain import TerrainAtlas
    from engine.font_manager import get_font
    root=Path(a.assets);out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    pygame.init();pygame.display.set_mode((1,1))
    assets=AssetManager()
    try:
        mount_install(assets,str(root),a.edition)
        rules='rulesmd.ini' if a.edition=='yr' else 'rules.ini'
        art='artmd.ini' if a.edition=='yr' else 'art.ini'
        reg=TypeRegistry.load(assets,loose_dir=str(root),rules_name=rules,art_name=art)
        vpl=assets.get_file('voxels.vpl')
        if not vpl or len(vpl)!=8976: raise ValueError('Expected 32-row VPL')
        raw_color=reg.rules.section('Colors').get(a.color.casefold())
        if not raw_color: raise ValueError('Missing Colors scheme '+a.color)
        color=parse_hsv(raw_color)
        models={}
        for unit in a.units:
            spec=reg.get(unit);parts=[]
            if not spec.voxel: raise ValueError(unit+' is not a voxel model')
            key=spec.image.lower().removesuffix('.vxl')
            for suffix in ('','tur','barl'):
                raw=assets.get_file(key+suffix+'.vxl')
                if not raw:
                    if not suffix: raise FileNotFoundError(key+'.vxl')
                    continue
                model=Vxl(raw)
                hraw=assets.get_file(key+suffix+'.hva')
                motion=Hva(hraw) if hraw else None
                if motion: motion.bind_limbs(l.name for l in model.limbs)
                parts.append((suffix,model,motion,read_sections(raw)))
            models[unit]=(spec,parts)
        poses=[];renders={}
        for unit,(spec,parts) in models.items():
            for step,(cam,all_pages) in obs.items():
                target=Visibility();shadow=set();t=perf_counter()
                for suffix,model,motion,sections in parts:
                    for i,(limb,section) in enumerate(zip(model.limbs,sections)):
                        matrix=limb_matrix(limb,motion,0)
                        offset=spec.turret_offset*LEPTON_TO_MODEL if suffix else 0
                        params,project=prepare(limb,matrix,cam,offset)
                        draw_section(target,section,params,all_pages[model.limbs[0].normal_type],
                                     lambda c,page:vpl[784+256*page+c])
                        if not suffix and i==getattr(spec,'shadow_index',0):
                            stride=steps(limb)
                            for x,y in {(x,y) for x,y,z,c,n in limb.voxels}:
                                sx,sy,_=project((limb.minimum[0]+(x+.5)*stride[0],
                                                 limb.minimum[1]+(y+.5)*stride[1],limb.minimum[2]))
                                px,py=int(sx+128+4),int(sy+128+3)
                                for xx in (px,px+1):
                                    if 0<=xx<256 and 0<=py<256: shadow.add((xx,py))
                pix=target.nonzero()
                if not pix: raise ValueError('Empty ordered pose: '+unit)
                xs=[i%256 for i,c in pix];ys=[i//256 for i,c in pix]
                if min(xs)<=0 or min(ys)<=0 or max(xs)>=255 or max(ys)>=255:
                    raise ValueError('Ordered pose touches buffer boundary: '+unit)
                renders[(unit,step)]=(pix,shadow)
                poses.append(dict(unit=unit,step=step,pixels=len(pix),bounds=[min(xs),min(ys),max(xs),max(ys)],
                                  writes=target.counts,ms=(perf_counter()-t)*1000))
        rows=[]
        for theater,short in [('TEMPERATE','tem'),('SNOW','sno'),('URBAN','urb')]:
            raw_pal=assets.get_file('unit'+short+'.pal')
            if not raw_pal: raise FileNotFoundError('unit'+short+'.pal')
            pal=apply(PalParser(raw_pal).colors,color)
            # Scene adapter is provisional, not native LightConvert/A-buffer.
            extra=reg.rules.get_float('AudioVisual','ExtraUnitLight',0.)
            pal=[tuple(max(0,min(255,round(c*(1+extra)))) for c in rgb[:3]) for rgb in pal]
            atlas=TerrainAtlas(assets,theater,strict=True,edition=a.edition,loose_dir=str(root))
            tile,_,_=atlas.images(0,0)
            cell_w,cell_h=140,98
            W,H=cell_w*len(a.headings),cell_h*len(a.units)
            scene=pygame.Surface((W,H))
            scene.fill((0,0,0))
            for y in range(-30,H+30,15):
                for x in range(-60,W+60,60):
                    scene.blit(tile,(x+(30 if y//15%2 else 0),y))
            font=get_font('sans',13);labels=[]
            for r,unit in enumerate(a.units):
                for c,step in enumerate(a.headings):
                    pix,shadow=renders[(unit,step)]
                    anchor=(cell_w//2+c*cell_w,56+r*cell_h)
                    body=pygame.Surface((256,256),pygame.SRCALPHA)
                    composite=pygame.Surface((256,256),pygame.SRCALPHA)
                    for q in shadow: composite.set_at(q,(0,0,0,128))
                    for i,v in pix: body.set_at((i%256,i//256),(*pal[v],255))
                    composite.blit(body,(0,0))
                    bounds=composite.get_bounding_rect(min_alpha=1).move(anchor[0]-128,anchor[1]-128)
                    safe=pygame.Rect(c*cell_w,r*cell_h+18,cell_w,cell_h-18)
                    if not safe.contains(bounds):
                        raise ValueError('Pose exceeds native-size preview cell: '+unit)
                    scene.blit(composite,(anchor[0]-128,anchor[1]-128))
                    labels.append((font.render(f'{unit} / {step}',True,(255,255,255),(22,22,22)),(c*cell_w+5,r*cell_h+3)))
                    rows.append(dict(theater=theater,unit=unit,step=step,body_pixels=len(pix),
                                     mean_luma=mean(.299*pal[v][0]+.587*pal[v][1]+.114*pal[v][2] for i,v in pix)))
                    pygame.image.save(body,str(out/f'{short}_{unit}_{step:02d}_body.png'))
            for label,pos in labels: scene.blit(label,pos)
            pygame.image.save(scene,str(out/f'ordered_{short}_preview.png'))
            pygame.image.save(pygame.transform.scale(scene,(W*2,H*2)),str(out/f'ordered_{short}_2x.png'))
        report=dict(scope='Experimental real RLE preview, flat observed matrices/LUTs; no full native parity',
                    observation_commit=REF,color_hsv=color,vpl_sha256=hashlib.sha256(vpl).hexdigest(),
                    geometry_poses=len(poses),scene_draws=len(rows),poses=poses,scenes=rows)
        (out/'ordered-preview-report.json').write_text(json.dumps(report,indent=2),encoding='utf8')
        print('Ordered preview:',len(poses),'geometry poses;',len(rows),'scene draws.')
        return 0
    finally:
        assets.close();pygame.quit()
if __name__=='__main__': raise SystemExit(main())
