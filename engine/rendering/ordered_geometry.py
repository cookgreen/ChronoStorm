"""Experimental 256-square prepared geometry adapter.

Use measured flat camera bases with ChronoStorm's existing HVA transform.
This is NOT the original x87 box/section preparation or facing dispatch.
"""
from itertools import product
from parsers.voxel_pose import transform,steps
from engine.rendering.ordered_voxel import BUFFER_FORWARD,BUFFER_REVERSE


def prepare(limb,matrix,camera,offset=0,screen_offset=(0,0,0)):
    def project(point):
        x,y,z=transform(matrix,point)
        a,b,c=transform(camera,(x+offset,y,z))
        return a+screen_offset[0],-b+screen_offset[1],c+screen_offset[2]
    stride=steps(limb)
    base=tuple(a+s/2 for a,s in zip(limb.minimum,stride))
    start=project(base)
    axes=[]
    for k,s in enumerate(stride):
        q=list(base);q[k]+=s
        end=project(q)
        axes.append(tuple(e-a for e,a in zip(end,start)))
    signs=[1 if axis[2]>=0 else -1 for axis in axes]
    origin=tuple(start[k]+sum(axis[k]*(n-1) for axis,n,d in zip(axes,limb.size,signs) if d<0)+128 for k in range(3))
    axes=tuple(tuple(int(v*d*256) for v in axis) for axis,d in zip(axes,signs))
    origin=tuple(int(v*256) for v in origin)
    for q in product(*[(0,n-1) for n in limb.size]):
        point=tuple(origin[k]+sum(axis[k]*p for axis,p in zip(axes,q)) for k in range(3))
        if any(not 256<=v<254*256 for v in point): raise ValueError('Prepared bounds exceed diagnostic buffer')
    w,h,d=limb.size
    params=dict(sizes=limb.size,entry=BUFFER_REVERSE if signs[2]<0 else BUFFER_FORWARD,
                origin_xy=origin[:2],origin_z=origin[2],axis_xy=[axis[:2] for axis in axes],
                axis_z=[axis[2] for axis in axes],
                column_steps=[(w-1 if signs[0]<0 else 0)+(h-1)*w*(signs[1]<0),signs[0],w*signs[1]])
    return params,project
