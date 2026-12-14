"""Map ambient/height and static lamp lighting; provisional retail calibration."""
from dataclasses import dataclass
from math import hypot,isfinite
from functools import lru_cache

def number(v,default):
    try:
        x=float(v)
        return x if isfinite(x) else default
    except (TypeError,ValueError): return default

@dataclass(frozen=True)
class Lamp:
    x: float
    y: float
    radius: float
    intensity: float
    tint: tuple=(1.,1.,1.)

@dataclass(frozen=True)
class MapLighting:
    ambient: float=1.
    level: float=0.
    ground: float=0.
    tint: tuple=(1.,1.,1.)
    lamps: tuple=()
    unit_lights: tuple=(0.,0.,0.)
    @classmethod
    def from_ini(cls,ini,lamps=()):
        if ini is None: return cls(lamps=tuple(lamps))
        s=ini.section('Lighting')
        return cls(number(s.get('ambient'),1.),number(s.get('level'),0.),number(s.get('ground'),0.),
                   tuple(number(s.get(k),1.) for k in ('red','green','blue')),tuple(lamps))
    @classmethod
    def from_map(cls,data,rules):
        if data is None:
            settings=rules.section('AudioVisual')
            extras=tuple(number(settings.get(k),0.) for k in ('extraunitlight','extrainfantrylight','extraaircraftlight'))
            return cls(unit_lights=extras)
        lamps=[]
        for p in data.placements:
            if p.kind!='Structures' or (p.x,p.y) not in data.tiles: continue
            s=rules.section(p.identifier)
            local=data.ini.section(p.identifier)
            s={**s,**local}
            radius=number(s.get('lightvisibility'),0.)/256.
            intensity=number(s.get('lightintensity'),0.)
            if radius>0 and intensity:
                x,y=data.normalize(p.x,p.y)
                lamps.append(Lamp(x,y,radius,intensity,tuple(number(s.get('light'+k+'tint'),1.) for k in ('red','green','blue'))))
        m=cls.from_ini(data.ini,lamps)
        settings={**rules.section('AudioVisual'),**data.ini.section('AudioVisual')}
        extras=tuple(number(settings.get(k),0.) for k in ('extraunitlight','extrainfantrylight','extraaircraftlight'))
        return cls(m.ambient,m.level,m.ground,m.tint,m.lamps,extras)
    @lru_cache(maxsize=32768)
    def components(self,x,y,height=0,category=None):
        index={'vehicle':0,'infantry':1,'aircraft':2}.get(category)
        extra=self.unit_lights[index] if index is not None else 0.
        ambient=self.ambient-self.ground+self.level*height+extra
        rgb=[ambient*c for c in self.tint]
        for lamp in self.lamps:
            distance=hypot(x-lamp.x,y-lamp.y)
            if distance<lamp.radius:
                weight=lamp.intensity*(1-distance/lamp.radius)
                for i,c in enumerate(lamp.tint): rgb[i]+=weight*c
        # Separate scalar and RGB profile for optional LightConvert; local lamps
        # remain an additive scene approximation, not measured native gathering.
        scalar=max(0.,min(2.,ambient+sum(max(0.,c-ambient*t) for c,t in zip(rgb,self.tint))/3))
        profile=tuple(max(0,min(2000,round(c/max(scalar,1e-9)*1000))) for c in rgb)
        return tuple(max(0,min(512,round(c*32)*8)) for c in rgb), (round(scalar*32)*1000//32,profile)
    @lru_cache(maxsize=32768)
    def sample(self,x,y,height=0,category=None):
        return self.components(x,y,height,category)[0]
