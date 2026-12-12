"""Rank candidate coordinate conventions/quantizers from observed VPL probe levels."""
import argparse,json,struct
from itertools import permutations,product
from pathlib import Path
from engine.rendering.voxel_lighting import VoxelLighting,PHOBOS_VECTOR
from parsers.vpl import Vpl

def probe_vpl(data):
    vpl=Vpl(data)
    count=len(vpl.sections)
    # Reserve indices 64..95. Every normal shade produces a distinct output
    # index; a reference test MOD must use a palette where these colors differ.
    return data[:784]+b''.join(bytes([64+i])*256 for i in range(count))

def rank(samples,count=32):
    if not samples: raise ValueError('At least one observed probe level is required')
    for s in samples:
        if not 0<=s['section']<count: raise ValueError('Observed level out of range')
        if len(s['normal'])!=3: raise ValueError('Expected transformed normal XYZ')
    rows=[]
    for axes in permutations(range(3)):
        for signs in product((-1,1),repeat=3):
            vec=tuple(PHOBOS_VECTOR[i]*sign for i,sign in zip(axes,signs))
            for mode in ('legacy','retail'):
                for spec in ((3.,) if mode=='legacy' else (1.5,2.,3.,4.,6.)):
                    profile=VoxelLighting(mode,vec,specular=spec)
                    errors=[abs(profile.section(s['normal'],count)-s['section']) for s in samples]
                    rows.append(dict(mode=mode,light=list(vec),specular=spec,mae=sum(errors)/len(errors),exact=sum(e==0 for e in errors),samples=len(samples)))
    return sorted(rows,key=lambda r:(r['mae'],-r['exact'],r['mode'],r['light'],r['specular']))

def rank_images(cases,candidates,base):
    """Compare each candidate atlas against the exact same reference poses."""
    from tools.voxel_compare import read_body,aligned
    if not cases or not candidates: raise ValueError('Reference cases and candidate atlas folders are required')
    rows=[]
    for candidate in candidates:
        folder=base/Path(candidate)
        manifest=json.loads((folder/'manifest.json').read_text(encoding='utf8'))
        poses={p['body_file'] for p in manifest['poses']}
        comparisons=[]
        for case in cases:
            filename=case['body_file']
            if filename not in poses or Path(filename).name!=filename: raise ValueError('Missing manifest pose: '+filename)
            reference=read_body(base/Path(case['reference']),case.get('crop'),base/Path(case['mask']) if case.get('mask') else None)
            rendered=read_body(folder/filename)
            result=aligned(reference,rendered,case.get('align',0))
            comparisons.append(dict(body_file=filename,**result))
        n=len(comparisons)
        rows.append(dict(folder=str(candidate),lighting=manifest['lighting'],iou=sum(x['iou'] for x in comparisons)/n,
                         union_mae=sum(x['union_mae'] for x in comparisons)/n,comparisons=comparisons))
    return sorted(rows,key=lambda r:(r['union_mae']+255*(1-r['iou']),r['union_mae'],str(r['folder'])))


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='command',required=True)
    probe=sub.add_parser('probe');probe.add_argument('--vpl',required=True);probe.add_argument('--output',required=True)
    fit=sub.add_parser('fit');fit.add_argument('--samples',required=True);fit.add_argument('--output',required=True);fit.add_argument('--count',type=int,default=32)
    images=sub.add_parser('fit-images');images.add_argument('--cases',required=True);images.add_argument('--candidates',nargs='+',required=True);images.add_argument('--output',required=True)
    a=p.parse_args(argv)
    output=Path(a.output);output.parent.mkdir(parents=True,exist_ok=True)
    if a.command=='probe':
        source=Path(a.vpl)
        if source.resolve()==output.resolve() or output.exists(): raise ValueError('Use a new independent probe file; never overwrite source')
        output.write_bytes(probe_vpl(source.read_bytes()))
    elif a.command=='fit-images':
        cases_path=Path(a.cases)
        cases=json.loads(cases_path.read_text(encoding='utf8'))
        rows=rank_images(cases,a.candidates,cases_path.resolve().parent)
        output.write_text(json.dumps(dict(best=rows[0],candidates=rows,verified_native=False),indent=2),encoding='utf8')
        print(json.dumps({k:v for k,v in rows[0].items() if k!='comparisons'},indent=2))
    else:
        samples=json.loads(Path(a.samples).read_text(encoding='utf8'))
        rows=rank(samples,a.count)
        output.write_text(json.dumps(dict(best=rows[0],candidates=rows,verified_native=False),indent=2),encoding='utf8')
        print(json.dumps(rows[0],indent=2))
    return 0
if __name__=='__main__': raise SystemExit(main())
