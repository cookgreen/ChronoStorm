"""Audit raw forward/reverse RLE and expanded VXL data in user-owned MIX archives."""
import argparse,json,hashlib
from pathlib import Path
from time import perf_counter
from engine.asset_manager import AssetManager
from engine.resource_layout import mount_install
from parsers.voxel_rle import read_sections
from parsers.voxel import Vxl


def voxels(events,depth,reverse=False):
    z=0;out=[]
    for kind,a,b in events:
        if kind=='skip': z+=a
        else:
            out.append((depth-1-z if reverse else z,a,b))
            z+=1
    return tuple(reversed(out)) if reverse else tuple(out)


def audit_model(raw):
    sections=read_sections(raw)
    model=Vxl(raw)
    if len(sections)!=len(model.limbs): raise ValueError('Limb count mismatch')
    row=dict(sha256=hashlib.sha256(raw).hexdigest(),limbs=len(sections),
             occupied_columns=0,empty_columns=0,forward_voxels=0,reverse_voxels=0,
             expanded_voxels=0,reverse_errors=0,expanded_errors=0,examples=[])
    for index,(s,limb) in enumerate(zip(sections,model.limbs)):
        if s.size!=limb.size: raise ValueError('Limb size mismatch')
        w,h,d=s.size
        expanded={}
        for x,y,z,c,n in limb.voxels:
            expanded.setdefault(y*w+x,[]).append((z,c,n))
        row['expanded_voxels']+=len(limb.voxels)
        for col in range(w*h):
            if s.bounds(col) is None:
                row['empty_columns']+=1
                if expanded.get(col): row['expanded_errors']+=1
                continue
            row['occupied_columns']+=1
            forward=voxels(s.events(col),d)
            row['forward_voxels']+=len(forward)
            if forward!=tuple(expanded.get(col,())): row['expanded_errors']+=1
            try:
                reverse=voxels(s.events(col,True),d,True)
                row['reverse_voxels']+=len(reverse)
                if forward!=reverse: raise ValueError('Forward/reverse voxel mismatch')
            except ValueError as e:
                row['reverse_errors']+=1
                if len(row['examples'])<5: row['examples'].append(dict(limb=index,column=col,error=str(e)))
    return row


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',required=True)
    p.add_argument('--edition',choices=('ra2','yr'),default='ra2')
    p.add_argument('--output',required=True)
    a=p.parse_args(argv)
    assets=AssetManager();rows=[];failures=[];start=perf_counter()
    try:
        mount_install(assets,a.assets,a.edition)
        for crc,mix in assets.file_index.items():
            name=f'{crc&0xffffffff:08X}'
            try:
                prefix=mix.read_id(crc,16)
                if not prefix or not prefix.startswith(b'Voxel Animation'): continue
                rows.append(dict(crc=name,**audit_model(mix.read_id(crc))))
            except (ValueError,IndexError,OverflowError) as e:
                failures.append(dict(crc=name,error=str(e)))
        keys=('limbs','occupied_columns','empty_columns','forward_voxels','reverse_voxels','expanded_voxels','reverse_errors','expanded_errors')
        summary={k:sum(r[k] for r in rows) for k in keys}
        passed=bool(rows) and not failures and not summary['reverse_errors'] and not summary['expanded_errors']
        report=dict(scope='Real archive RLE decoding audit; not rendering parity',edition=a.edition,
                    resources=len(assets.file_index),models=len(rows),failures=failures,summary=summary,
                    seconds=perf_counter()-start,passed=passed,rows=rows)
        dest=Path(a.output);dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_text(json.dumps(report,indent=2),encoding='utf8')
        print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
        return 0 if passed else 1
    finally:
        assets.close()
if __name__=='__main__': raise SystemExit(main())
