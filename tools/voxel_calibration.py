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

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='command',required=True)
    probe=sub.add_parser('probe');probe.add_argument('--vpl',required=True);probe.add_argument('--output',required=True)
    fit=sub.add_parser('fit');fit.add_argument('--samples',required=True);fit.add_argument('--output',required=True);fit.add_argument('--count',type=int,default=32)
    a=p.parse_args(argv)
    output=Path(a.output);output.parent.mkdir(parents=True,exist_ok=True)
    if a.command=='probe':
        source=Path(a.vpl)
        if source.resolve()==output.resolve() or output.exists(): raise ValueError('Use a new independent probe file; never overwrite source')
        output.write_bytes(probe_vpl(source.read_bytes()))
    else:
        samples=json.loads(Path(a.samples).read_text(encoding='utf8'))
        rows=rank(samples,a.count)
        output.write_text(json.dumps(dict(best=rows[0],candidates=rows,verified_native=False),indent=2),encoding='utf8')
        print(json.dumps(rows[0],indent=2))
    return 0
if __name__=='__main__': raise SystemExit(main())
