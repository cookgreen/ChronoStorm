"""Compare unscaled PNG body masks, optionally with integer translation alignment."""
import argparse,json,math
from pathlib import Path
import pygame

def pixels(surface,threshold=128):
    return {(x,y):tuple(surface.get_at((x,y)))[:3] for y in range(surface.get_height()) for x in range(surface.get_width()) if surface.get_at((x,y)).a>=threshold}

def compare_pixels(reference,candidate,offset=(0,0)):
    dx,dy=offset
    actual={(x+dx,y+dy):rgb for (x,y),rgb in candidate.items()}
    common=reference.keys()&actual.keys()
    union=reference.keys()|actual.keys()
    if not union: raise ValueError('Both body masks are empty')
    count=len(common)
    mae=sum(abs(reference[p][i]-actual[p][i]) for p in common for i in range(3))/(3*count) if count else None
    union_mae=sum(abs(reference.get(p,(0,0,0))[i]-actual.get(p,(0,0,0))[i]) for p in union for i in range(3))/(3*len(union))
    # Global luminance SSIM, not windowed SSIM. Include the union as the domain.
    a=[sum(c*w for c,w in zip(reference.get(p,(0,0,0)),(.299,.587,.114))) for p in union]
    b=[sum(c*w for c,w in zip(actual.get(p,(0,0,0)),(.299,.587,.114))) for p in union]
    m=len(a); ma=sum(a)/m; mb=sum(b)/m
    va=sum((x-ma)**2 for x in a)/m; vb=sum((x-mb)**2 for x in b)/m
    cov=sum((x-ma)*(y-mb) for x,y in zip(a,b))/m
    c1=6.5025;c2=58.5225
    ssim=(2*ma*mb+c1)*(2*cov+c2)/((ma*ma+mb*mb+c1)*(va+vb+c2))
    return dict(offset=list(offset),iou=count/len(union),mae_rgb=mae,union_mae=union_mae,global_luminance_ssim=ssim,reference_pixels=len(reference),candidate_pixels=len(candidate),overlap_pixels=count)

def aligned(reference,candidate,radius=0):
    if not 0<=radius<=16: raise ValueError('Alignment radius must be 0..16')
    # Choose mask overlap first, then color error, then smallest translation.
    best=None
    for dy in range(-radius,radius+1):
        for dx in range(-radius,radius+1):
            row=compare_pixels(reference,candidate,(dx,dy))
            key=(-row['iou'],row['union_mae'],abs(dx)+abs(dy),dy,dx)
            if best is None or key<best[0]: best=(key,row)
    return best[1]

def read_body(path,crop=None,mask=None):
    im=pygame.image.load(str(path))
    if crop:
        r=pygame.Rect(crop)
        if not im.get_rect().contains(r): raise ValueError('Crop is outside image')
        im=im.subsurface(r).copy()
    if mask:
        m=pygame.image.load(str(mask))
        if m.get_size()!=im.get_size(): raise ValueError('Mask must match cropped image')
        return {(x,y):tuple(im.get_at((x,y)))[:3] for y in range(im.get_height()) for x in range(im.get_width()) if m.get_at((x,y)).r>=128}
    if not im.get_masks()[3]: raise ValueError('Opaque screenshot needs an explicit foreground mask')
    result=pixels(im)
    if len(result)==im.get_width()*im.get_height(): raise ValueError('Opaque screenshot needs an explicit foreground mask')
    return result

def heatmap(reference,candidate,offset,path):
    dx,dy=offset
    actual={(x+dx,y+dy):c for (x,y),c in candidate.items()}
    union=reference.keys()|actual.keys()
    left=min(x for x,y in union);top=min(y for x,y in union)
    right=max(x for x,y in union);bottom=max(y for x,y in union)
    out=pygame.Surface((right-left+1,bottom-top+1),pygame.SRCALPHA)
    for p in union:
        if p not in reference: rgb=(255,0,255)
        elif p not in actual: rgb=(0,220,255)
        else:
            e=max(abs(a-b) for a,b in zip(reference[p],actual[p]))
            rgb=(e,0,0)
        out.set_at((p[0]-left,p[1]-top),(*rgb,255))
    pygame.image.save(out,str(path))

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('reference');p.add_argument('candidate')
    p.add_argument('--reference-mask');p.add_argument('--candidate-mask')
    p.add_argument('--reference-crop',nargs=4,type=int)
    p.add_argument('--candidate-crop',nargs=4,type=int)
    p.add_argument('--align',type=int,default=0)
    p.add_argument('--output',required=True)
    a=p.parse_args(argv)
    ref=read_body(a.reference,a.reference_crop,a.reference_mask)
    cand=read_body(a.candidate,a.candidate_crop,a.candidate_mask)
    out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    raw=compare_pixels(ref,cand)
    fit=aligned(ref,cand,a.align)
    report=dict(raw=raw,aligned=fit,method='Body masks; no resampling. SSIM is global luminance.')
    heatmap(ref,cand,fit['offset'],out/'difference.png')
    (out/'comparison.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print(json.dumps(report,indent=2))
    return 0
if __name__=='__main__': raise SystemExit(main())
