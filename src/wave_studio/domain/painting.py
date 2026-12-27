"""A local brush transaction; only finish() creates immutable project content."""
import math
import numpy as np
from .assets import MaskAsset


def local_point(mask,point):
    x,y=point[0]-mask.x,point[1]-mask.y
    c,s=math.cos(mask.angle),math.sin(mask.angle)
    return c*x+s*y,-s*x+c*y


class MaskStroke:
    def __init__(self,mask,asset,diameter,erase=False):
        if not math.isfinite(diameter) or diameter<=0:raise ValueError('Brush diameter must be positive.')
        self.mask=mask;self.pixels=asset.to_array().copy();self.radius=diameter/2
        self.erase=erase;self.last=None;self.original=asset

    def add(self,world_point):
        if len(world_point)!=2 or not all(math.isfinite(v) for v in world_point):raise ValueError('Brush coordinates must be finite.')
        end=local_point(self.mask,world_point);start=self.last if self.last is not None else end
        self.last=end
        h,w=self.pixels.shape;m=self.mask;r=self.radius
        x0=max(0,int(math.floor((min(start[0],end[0])-r+m.width/2)/m.width*w)))
        x1=min(w,int(math.ceil((max(start[0],end[0])+r+m.width/2)/m.width*w)))
        y0=max(0,int(math.floor((m.height/2-max(start[1],end[1])-r)/m.height*h)))
        y1=min(h,int(math.ceil((m.height/2-min(start[1],end[1])+r)/m.height*h)))
        if x0>=x1 or y0>=y1:return
        vx,vy=end[0]-start[0],end[1]-start[1];length=vx*vx+vy*vy
        x=(np.arange(x0,x1)+.5)*m.width/w-m.width/2
        for lo in range(y0,y1,64):
            hi=min(y1,lo+64);y=(m.height/2-(np.arange(lo,hi)+.5)*m.height/h)[:,None]
            t=np.clip(((x-start[0])*vx+(y-start[1])*vy)/length,0,1) if length else 0.
            selected=(x-start[0]-t*vx)**2+(y-start[1]-t*vy)**2<=r*r
            self.pixels[lo:hi,x0:x1][selected]=not self.erase

    def finish(self):return MaskAsset.from_array(self.pixels)
