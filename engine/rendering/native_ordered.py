"""Optional trusted, colocated native backend. Python remains reference/fallback."""
import ctypes as C
import os
import sys
from array import array
from functools import lru_cache
from pathlib import Path

U32=C.c_uint32
U8=C.c_uint8
I64=C.c_int64
P=C.c_void_p
N=C.c_size_t

def _buffer(obj):
    return (U8*len(obj)).from_buffer(obj)

def _words(obj):
    if obj.itemsize!=4: raise ValueError('Native ordered requires 32-bit words')
    return (U32*len(obj)).from_buffer(obj)

@lru_cache(maxsize=256)
def _packed_palette(palette,bgra):
    return bytes(c for color in palette for c in (color[2::-1] if bgra else color[:3]))

class Backend:
    def __init__(self,path):
        self.lib=C.CDLL(str(path))
        self.path=str(path)
        signatures={
            'ordered_abi':([],C.c_int),
            'ordered_decode':([P,N,N,N,N,U32,U32,C.c_int,P,P,N],C.c_int),
            'ordered_project':([P,N,P,P,P,P,U32,P,N],C.c_int),
            'ordered_replay':([P,P,P,N],None),
            'ordered_compact':([P,P],C.c_int),
            'ordered_snapshot':([P,P,N,P,N],C.c_int),
            'ordered_merge':([P,N,P,P,N,P,N],C.c_int),
            'ordered_render_jobs':([P,N],None),
            'ordered_rgba':([P,N,P,N,P,P,C.c_int32,C.c_int32,C.c_int32,C.c_int32],C.c_int),
        }
        for name,(args,result) in signatures.items():
            fn=getattr(self.lib,name);fn.argtypes=args;fn.restype=result
        if self.lib.ordered_abi()!=4: raise ValueError('Native ordered ABI mismatch')

    def decode(self,section,reverse):
        w,h,d=section.size;cols=w*h
        if not all(1<=n<=255 for n in (w,h,d)) or min(section.starts,section.ends,section.data)<0:
            raise ValueError('Invalid native RLE dimensions')
        # Shared column spans can repeat, so use the bounded full capacity.
        offsets=array('I',[0])*(cols+1)
        out=bytearray(cols*d*3);raw=section.body.tobytes()
        if self.lib.ordered_decode(raw,len(raw),section.starts,section.ends,section.data,
                cols,d,int(reverse),_words(offsets),_buffer(out),len(out)):
            raise ValueError('Invalid native RLE column')
        return bytes(out[:offsets[-1]]),offsets

    def commands(self,decoded,p,pages,table):
        vox,offsets=decoded
        dims=tuple(p['sizes']); ox,oy=p['origin_xy']; xy=p['axis_xy']; zs=p['axis_z']
        args=(*dims,ox,oy,p['origin_z'],*(v for i in range(3) for v in (*xy[i],zs[i])),*p['column_steps'])
        if len(args)!=18 or not all(-(1<<40)<=v<(1<<40) for v in args):
            raise ValueError('Invalid native projection parameters')
        if len(offsets)!=dims[0]*dims[1]+1 or len(pages)!=256 or not 256<=len(table)<=8192 or len(table)%256:
            raise ValueError('Invalid native projection tables')
        out=array('I',[0])*(len(vox)//3)
        if self.lib.ordered_project(vox,len(vox),_words(offsets),(I64*18)(*args),pages,table,
                                    len(table)//256,_words(out),len(out)):
            raise ValueError('Invalid native projection or shading')
        return out

    def replay(self,target,commands):
        if len(target.indices)!=65536 or len(target.depth)!=65536: raise ValueError('Invalid native visibility buffers')
        self.lib.ordered_replay(_buffer(target.indices),_buffer(target.depth),_words(commands),len(commands))

    def compact(self,indices):
        if len(indices)!=65536: raise ValueError('Invalid native visibility buffer')
        out=bytearray(3*65536)
        n=self.lib.ordered_compact(_buffer(indices),_buffer(out))
        if n<0: raise ValueError('Ordered body touches buffer edge')
        return bytes(out[:n])

    def _stream_args(self,streams):
        if any(not isinstance(s,array) or s.typecode!='I' or s.itemsize!=4 for s in streams):
            raise ValueError('Invalid native command stream')
        info=[s.buffer_info() for s in streams]
        # Immutable cached arrays own the pointed-to storage throughout the call.
        ptrs=(P*len(info))(*(addr for addr,_ in info))
        counts=(N*len(info))(*(count for _,count in info))
        return ptrs,counts,sum(counts)

    def snapshot(self,streams):
        ptrs,counts,total=self._stream_args(streams)
        out=bytearray(4*max(1,min(65536,2*total)))
        n=self.lib.ordered_snapshot(ptrs,counts,len(streams),_buffer(out),len(out))
        if n<0:raise ValueError('Invalid native hull state')
        return bytes(out[:n])

    def merge(self,streams,base=b''):
        ptrs,counts,total=self._stream_args(streams)
        out=bytearray(3*max(1,min(65536,2*total+len(base)//4)))
        n=self.lib.ordered_merge(base,len(base),ptrs,counts,len(streams),_buffer(out),len(out))
        if n<0: raise ValueError('Ordered body touches buffer edge')
        return bytes(out[:n])

    def rgba(self,pose,palette,size,anchor,shadow_enabled,bgra=False):
        w,h=size;ox,oy=anchor
        if not (0<w<=8192 and 0<h<=8192) or not all(-(1<<31)<=v<(1<<31) for v in anchor):
            raise ValueError('Invalid native sprite canvas')
        if len(palette)!=256: raise ValueError('Invalid native palette')
        rgb=_packed_palette(tuple(tuple(c) for c in palette) if not isinstance(palette,tuple) else palette,bgra)
        if len(rgb)!=768: raise ValueError('Invalid native palette')
        out=bytearray(w*h*4);shadow=pose.shadow if shadow_enabled else b''
        if self.lib.ordered_rgba(pose.body,len(pose.body),shadow,len(shadow),rgb,_buffer(out),w,h,ox,oy):
            raise ValueError('Ordered pose exceeds sprite canvas')
        return out

@lru_cache(maxsize=1)
def _load():
    name='ordered_native.dll' if sys.platform=='win32' else 'libordered_native.dylib' if sys.platform=='darwin' else 'libordered_native.so'
    root=Path(sys.executable).resolve().parent if getattr(sys,'frozen',False) else Path(__file__).resolve().parent
    path=root/name
    try: return Backend(path),None
    except (OSError,ValueError,AttributeError) as exc: return None,str(exc)

def backend():
    if os.environ.get('OPENCRS_ORDERED_NATIVE','1')=='0': return None
    return _load()[0]

def status():
    if os.environ.get('OPENCRS_ORDERED_NATIVE','1')=='0': return dict(enabled=False,reason='disabled')
    native,error=_load()
    return dict(enabled=native is not None,reason=error)

class RenderJob(C.Structure):
    _fields_=[('base',C.c_char_p),('baselen',N),('streams',P),('counts',P),('count',N),
              ('body',P),('capacity',N),('shadow',C.c_char_p),('slen',N),('palette',C.c_char_p),('rgba',P),
              ('w',C.c_int32),('h',C.c_int32),('ox',C.c_int32),('oy',C.c_int32),
              ('merge',C.c_int32),('result',C.c_int32)]

class PreparedRender:
    """Owns every buffer throughout the batch, even after LRU eviction."""
    __slots__=('plan','body','shadow','rgba','owners','descriptor')
    def __init__(self,native,plan,palette,size,anchor,shadow_enabled):
        from engine.rendering.ordered_scene import IndexedPose
        self.plan=plan
        if isinstance(plan,IndexedPose):
            body=plan.body;ptrs=counts=None;count=0;base=b'';merge=0;shadow=plan.shadow
            body_ptr=C.cast(body,P).value
        else:
            streams,base,shadow=plan
            ptrs,counts,total=native._stream_args(streams)
            count=len(streams);merge=1
            body=bytearray(3*max(1,min(65536,2*total+len(base)//4)))
            body_ptr=C.addressof(C.c_char.from_buffer(body))
        self.body=body;self.shadow=shadow
        self.rgba=bytearray(size[0]*size[1]*4)
        rgb=_packed_palette(palette,True)
        if len(rgb)!=768:raise ValueError('Invalid native palette')
        shadow_out=shadow if shadow_enabled else b''
        self.owners=(ptrs,counts)
        self.descriptor=RenderJob(base,len(base),C.addressof(ptrs) if ptrs is not None else None,
             C.addressof(counts) if counts is not None else None,count,body_ptr,len(body),
             shadow_out,len(shadow_out),rgb,C.addressof(C.c_char.from_buffer(self.rgba)),*size,*anchor,merge,-1)

    def finish(self,n):
        from engine.rendering.ordered_scene import IndexedPose
        if n<=0:raise ValueError('Ordered batched render failed')
        return (self.plan if isinstance(self.plan,IndexedPose) else IndexedPose(bytes(self.body[:n]),self.shadow),self.rgba)

def render_jobs(native,jobs):
    """One foreign call per chunk, releasing GIL through ctypes.CDLL."""
    arr=(RenderJob*len(jobs))(*(j.descriptor for j in jobs))
    native.lib.ordered_render_jobs(arr,len(arr))
    return tuple(j.result for j in arr)
