"""RB14-V.11–14: reference style diagnostics and reproducible theater atlases.
An enlarged or lossy screenshot is a style reference, never native pixel parity.
"""
import argparse,json,os
from pathlib import Path
from hashlib import sha256
from statistics import mean
import pygame

CROPS=((367,60,110,157),(124,315,180,110),(532,314,181,109),(365,426,113,97))

def metrics(rgb):
    if not rgb: raise ValueError('Empty foreground')
    l=sorted(.299*r+.587*g+.114*b for r,g,b in rgb)
    def q(p):
        i=(len(l)-1)*p;lo=int(i);return l[lo]+(l[min(lo+1,len(l)-1)]-l[lo])*(i-lo)
    return dict(mean=mean(l),p10=q(.1),p50=q(.5),p90=q(.9),contrast=q(.9)-q(.1),
        cool_white=mean(.299*r+.587*g+.114*b>=150 and b>=r-8 and max(r,g,b)-min(r,g,b)<=65 for r,g,b in rgb),
        blue=mean(b-r>=25 and b-g>=8 for r,g,b in rgb),dark=mean(v<45 for v in l))

def body_pixels(image,blue_reference=False):
    result=[]
    for y in range(image.get_height()):
        for x in range(image.get_width()):
            r,g,b,a=image.get_at((x,y))
            if a<128: continue
            if blue_reference and not (b>=g-6 and b>=r-8 and (b>=r+4 or max(r,g,b)-min(r,g,b)<30)): continue
            result.append((r,g,b))
    return result

def average(rows):
    if not rows: raise ValueError('No pose samples')
    return {k:mean(r[k] for r in rows) for k in rows[0]}

def style_distance(ref,actual):
    scales={'mean':60,'p10':50,'p90':100,'contrast':100,'cool_white':.3,'blue':.3,'dark':.5}
    return sum(abs(ref[k]-actual[k])/v for k,v in scales.items())

def reference_metrics(path,crops):
    image=pygame.image.load(str(path))
    if not all(image.get_rect().contains(pygame.Rect(c)) for c in crops): raise ValueError('Crop outside reference')
    return average([metrics(body_pixels(image.subsurface(pygame.Rect(c)),True)) for c in crops])

def score_atlas(folder,reference,unit='MTNK'):
    manifest=json.loads((folder/'manifest.json').read_text(encoding='utf8'))
    poses=[p for p in manifest['poses'] if p['unit'].casefold()==unit.casefold()]
    if not poses: raise ValueError('Atlas has no reference unit')
    rows=[metrics(body_pixels(pygame.image.load(str(folder/p['body_file'])))) for p in poses]
    actual=average(rows)
    return dict(style_distance=style_distance(reference,actual),metrics=actual,poses=len(rows))

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',required=True);p.add_argument('--reference',required=True)
    p.add_argument('--crop',type=int,nargs=4,action='append',help='x y width height; repeat per body')
    p.add_argument('--output',required=True);p.add_argument('--edition',choices=('ra2','yr'),default='ra2')
    p.add_argument('--headings',type=int,nargs='+',default=list(range(0,32,4)))
    p.add_argument('--units',nargs='+',default=['MTNK','HTNK','APOC','HTK'])
    a=p.parse_args(argv)
    os.environ.setdefault('SDL_VIDEODRIVER','dummy');os.environ.setdefault('SDL_AUDIODRIVER','dummy')
    from tools.voxel_lab import main as lab
    ref=Path(a.reference);crops=a.crop or CROPS
    reference=reference_metrics(ref,crops)
    out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    report=dict(reference_sha256=sha256(ref.read_bytes()).hexdigest(),crops=crops,reference_metrics=reference,
                method='Approximate blue/neutral mask; unpaired distribution comparison; not native pixel parity',scenes=[],verified_native=False)
    for theater in ('tem','sno','urb'):
        for variant,extra,view in [('old-view-no-extra',0.,(0,-.447214,.894427)),('new-view-extra',None,(0,0,1)),('reference-profile',None,(0,0,1)),('ordered-native-remap',None,(0,0,1))]:
            folder=out/(theater+'_'+variant)
            args=['--assets',a.assets,'--edition',a.edition,'--output',str(folder),'--theater',theater,'--owner','Allied',
                  '--mode','reference' if variant=='reference-profile' else 'retail','--terrain-background','--view-vector',*map(str,view),'--ambient','1','--units',*a.units,'--headings',*map(str,a.headings)]
            if variant=='ordered-native-remap': args+=['--raster','ordered','--native-remap','--native-size']
            if extra is not None: args+=['--extra-light',str(extra)]
            lab(args)
            row=dict(theater=theater,variant=variant,atlas=str(folder/'atlas.png'))
            if theater=='tem': row.update(score_atlas(folder,reference))
            report['scenes'].append(row)
            (out/'visual_report.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    return 0
if __name__=='__main__': raise SystemExit(main())
