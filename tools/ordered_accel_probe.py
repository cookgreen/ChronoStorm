"""Compare the optional compiled C replay loop with Python; not a game backend."""
import argparse,ctypes,json,random
from pathlib import Path
from array import array
from statistics import median
from time import perf_counter
from engine.rendering.ordered_voxel import Visibility
from engine.rendering.ordered_commands import apply_commands

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library',required=True)
    p.add_argument('--output',required=True)
    a=p.parse_args(argv)
    fn=ctypes.CDLL(str(Path(a.library).resolve())).replay_commands
    fn.argtypes=[ctypes.POINTER(ctypes.c_uint8),ctypes.POINTER(ctypes.c_uint8),ctypes.POINTER(ctypes.c_uint32),ctypes.c_size_t];fn.restype=None
    rng=random.Random(49);rows=[]
    for n in (5000,20000,100000):
        words=array('I',(rng.getrandbits(32) for _ in range(n)))
        buf=(ctypes.c_uint32*n).from_buffer(words)
        py=[];native=[]
        for _ in range(20):
            v=Visibility();w=Visibility()
            t=perf_counter();apply_commands(v,words,native_allowed=False);py.append((perf_counter()-t)*1000)
            pix=(ctypes.c_uint8*65536).from_buffer(w.indices);dep=(ctypes.c_uint8*65536).from_buffer(w.depth)
            t=perf_counter();fn(pix,dep,buf,n);native.append((perf_counter()-t)*1000)
            if (v.indices,v.depth)!=(w.indices,w.depth):raise ValueError('Native replay mismatch')
        rows.append(dict(commands=n,python_ms=median(py),native_ms=median(native),matches=20))
    result=dict(scope='Synthetic byte-depth command replay only; excludes projection, shading and surface output',rows=rows)
    Path(a.output).write_text(json.dumps(result,indent=2),encoding='utf8');print(json.dumps(result,indent=2))
    return 0
if __name__=='__main__':raise SystemExit(main())
