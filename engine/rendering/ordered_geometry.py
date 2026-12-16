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

class PreparedBasis:
    """Offset-independent floating projection, retaining exact V.60 rounding.

    The attachment offset is added to each projected point *before* subtracting
    axes. Translating already-quantized coordinates would not be equivalent.
    """
    __slots__=('size','matrix','camera','points')
    def __init__(self,limb,matrix,camera):
        self.size=limb.size;self.matrix=matrix;self.camera=camera
        stride=steps(limb)
        base=tuple(a+s/2 for a,s in zip(limb.minimum,stride))
        points=[self.project(base)]
        for k,s in enumerate(stride):
            q=list(base);q[k]+=s
            points.append(self.project(q))
        self.points=tuple(points)

    def project(self,point,screen_offset=(0,0,0)):
        x,y,z=transform(self.matrix,point)
        a,b,c=transform(self.camera,(x+0,y,z))
        return a+screen_offset[0],-b+screen_offset[1],c+screen_offset[2]

    def parameters(self,offset=(0,0,0)):
        ox,oy,oz=offset
        p=self.points
        # Preserve the legacy addition/subtraction order at integer thresholds.
        x,y,z=p[0][0]+ox,p[0][1]+oy,p[0][2]+oz
        axes=tuple((a+ox-x,b+oy-y,c+oz-z) for a,b,c in p[1:])
        signs=tuple(1 if axis[2]>=0 else -1 for axis in axes)
        sizes=self.size
        origin=tuple(int((start+sum(axis[k]*(n-1) for axis,n,d in zip(axes,sizes,signs) if d<0)+128)*256)
                     for k,start in enumerate((x,y,z)))
        q=tuple(tuple(int(v*d*256) for v in axis) for axis,d in zip(axes,signs))
        # Integer affine extrema are exactly the extrema of all eight corners.
        for k,o in enumerate(origin):
            a,b,c=(q[i][k]*(sizes[i]-1) for i in range(3))
            if o+min(0,a)+min(0,b)+min(0,c)<256 or o+max(0,a)+max(0,b)+max(0,c)>=254*256:
                raise ValueError('Prepared bounds exceed diagnostic buffer')
        w,h,d=sizes
        return dict(sizes=sizes,entry=BUFFER_REVERSE if signs[2]<0 else BUFFER_FORWARD,
                    origin_xy=origin[:2],origin_z=origin[2],axis_xy=[axis[:2] for axis in q],
                    axis_z=[axis[2] for axis in q],
                    column_steps=[(w-1 if signs[0]<0 else 0)+(h-1)*w*(signs[1]<0),signs[0],w*signs[1]])
