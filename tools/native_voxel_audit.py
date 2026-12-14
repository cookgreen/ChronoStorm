"""Replay public, synthetic YR observations using ChronoStorm Python code."""
import argparse,json,hashlib
from pathlib import Path
from engine.rendering.ordered_voxel import replay
from engine.rendering.native_camera import DRAW_BITS
from engine.rendering.native_remap import byte_rgb,ramp

REF='c4c5afc072077ea4c589170a1396a03d10c58df1'
BASE='https://raw.githubusercontent.com/YuriPlanet/vera20k/'+REF+'/'
SOURCES={
    'raster':('tools/voxel_oracle/raster_fixtures.json','22565b9f9e70ae433c435a2f1eaf912052b8b8da'),
    'camera':('tools/voxel_oracle/lighting.json','b562319736c7f0630bfb9958340cfa3325765ebf'),
    'hsv':('tools/color_oracle/hsv_to_rgb.json','7d6fddb56344705f02f31d87448d7a65bb676f89'),
    'ramp':('tools/procedural_drawing_oracle/house_color.json','6f0118142e65617530fe236ebd003547f4fcb635'),
}

def git_blob_sha(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode('ascii')+b'\0'+raw).hexdigest()

def load_observations(folder,fetch=False):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    result={}
    for key,(relative,digest) in SOURCES.items():
        path=folder/Path(relative).name
        if fetch and not path.exists():
            from urllib.request import urlopen
            with urlopen(BASE+relative,timeout=45) as response: raw=response.read(2_000_000)
            if git_blob_sha(raw)!=digest: raise ValueError('Observation digest mismatch: '+key)
            path.write_bytes(raw)
        raw=path.read_bytes()
        if git_blob_sha(raw)!=digest: raise ValueError('Observation digest mismatch: '+key)
        result[key]=json.loads(raw)
    return result

def audit(data):
    rows=[]
    for model in data['raster']['models']:
        raw=bytes.fromhex(model['vxl']);vpl=bytes.fromhex(model['vpl'])
        for case in model['cases']:
            result=replay(raw,case['raster_params'],case['paint_order'],bytes.fromhex(case['normal_pages']),vpl,model.get('use_buffer',False))
            rows.append(dict(model=model['name'],step=case['step'],
                indices=result.nonzero()==case['pixels'],
                depth=result.nonzero('depth')==case.get('depth',[]),
                writes=result.counts==case['write_counts']))
    camera_cases=[c for c in data['camera']['cases'] if c['mode']==4]
    camera_matches=sum(tuple(c['draw_matrix_bits'])==DRAW_BITS[c['step']] for c in camera_cases)
    hsv_cases=hsv_matches=0
    for c in data['hsv']['cases']:
        expected=bytes.fromhex(c['rgb_by_hue'])
        for h in range(256):
            hsv_cases+=1
            hsv_matches+=bytes(byte_rgb((h,c['saturation'],c['value'])))==expected[h*3:h*3+3]
    ramp_cases=ramp_matches=0
    for c in data['ramp']['colors']:
        for actual,expected in zip(ramp(tuple(c['hsv'])),c['ramp_rgb']):
            ramp_cases+=1;ramp_matches+=list(actual)==expected
    passed=sum(r['indices'] and r['depth'] and r['writes'] for r in rows)
    return dict(raster_cases=len(rows),raster_matches=passed,camera_cases=len(camera_cases),camera_matches=camera_matches,
                hsv_cases=hsv_cases,hsv_matches=hsv_matches,ramp_cases=ramp_cases,ramp_matches=ramp_matches,
                passed=(len(rows)==passed==48 and camera_matches==len(camera_cases)==32 and hsv_matches==hsv_cases==2304 and ramp_matches==ramp_cases==336),
                scope='YR prepared-parameter replay, measured camera table and color arithmetic; not whole-game parity',cases=rows)

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--observations',required=True)
    p.add_argument('--fetch',action='store_true',help='Download pinned public synthetic observations only')
    p.add_argument('--output',required=True)
    a=p.parse_args(argv)
    report=audit(load_observations(a.observations,a.fetch))
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,indent=2),encoding='utf8')
    print(json.dumps({k:v for k,v in report.items() if k!='cases'},indent=2))
    return 0 if report['passed'] else 1
if __name__=='__main__': raise SystemExit(main())
