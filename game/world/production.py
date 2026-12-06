"""RB06/07 independent production policy; native timing/rounding not yet verified."""
from dataclasses import dataclass
from math import isfinite, floor

STAGES = 54
FACTORIES = {'building':'buildingtype','infantry':'infantrytype','vehicle':'unittype'}

def number(value, default, lo, hi):
    try:
        n=float(value.strip()[:-1])/100 if isinstance(value,str) and value.strip().endswith('%') else float(value)
        if isfinite(n) and lo <= n <= hi: return n
    except (ValueError, TypeError, OverflowError):
        pass
    return default

def map_credits(value, default):
    """Apply only to map House.Credits, never lobby or runtime cash."""
    try:
        n=int(value)
        if 0 <= n <= 21474836: return n*100
    except (ValueError,TypeError,OverflowError):
        pass
    return default

def native_interval_reference(total_ticks):
    return max(1,min(255,int(total_ticks)//STAGES))

@dataclass(frozen=True)
class ProductionPolicy:
    maximum_waiting: int = 4
    refund: float = 1.0
    low_min: float = .5
    low_max: float = .5
    low_penalty: float = 1.0
    multiple_factory: float = 1.0
    cost_units: float = 1.0
    time_units: float = 1.0
    income: float = 1.0

    @classmethod
    def from_rules(cls,rules,country):
        g=rules.section('General')
        c=rules.section(country)
        def get(k,d,l,h): return number(g.get(k),d,l,h)
        def mult(k): return number(c.get(k),1.0,.01,100)
        low_min=get('minlowpowerproductionspeed',.5,.01,1)
        low_max=get('maxlowpowerproductionspeed',.5,.01,1)
        return cls(int(get('maximumqueuedobjects',4,0,500)),
                   get('refundpercent',1,0,1),min(low_min,low_max),max(low_min,low_max),
                   get('lowpowerpenaltymodifier',1,0,100),
                   get('multiplefactory',1,0,10),mult('costunitsmult'),
                   mult('buildtimeunitsmult'),mult('incomemult'))

    def quote(self,spec):
        # Country Units modifiers are only applied to mobile types here.
        mobile=spec.category in ('infantry','vehicle')
        return (max(0,round(spec.cost*(self.cost_units if mobile else 1))),
                spec.duration*(self.time_units if mobile else 1))

    def speed(self,house,category):
        # Provisional formula, not claimed as Westwood implementation.
        power=1.0
        if not house.powered:
            ratio=house.power_output/max(1,house.power_drain)
            power=max(self.low_min,min(self.low_max,1-(1-ratio)*self.low_penalty))
        count=sum(1 for b in house.buildings if operational(b) and
                  b.build_spec.factory.casefold()==FACTORIES.get(category))
        return power*(1+max(0,count-1)*self.multiple_factory) if count else 0

def operational(b):
    return getattr(b,'health',1)>0 and not getattr(b,'is_constructing',False)

def amount_due(price,stage):
    return price*stage//STAGES

def advance(job,house,dt):
    """Pay cumulatively per stage; retain only earned time when short of cash."""
    if job.paused:
        job.status='paused'; return
    if job.stage==STAGES:
        job.status='ready'; return
    speed=house.production_policy.speed(house,job.spec.category)
    if speed<=0:
        job.status='no factory'; return
    dt=number(dt,0,0,1e9)
    duration=job.production_duration
    target=min(duration,job.elapsed+dt*speed)
    target_stage=min(STAGES,floor(target/duration*STAGES+1e-9))
    for stage in range(job.stage+1,target_stage+1):
        debit=amount_due(job.price,stage)-job.paid
        if debit>house.credits:
            job.elapsed=duration*job.stage/STAGES
            job.status='funds';return
        house.credits-=debit
        job.paid+=debit
        job.stage=stage
    job.elapsed=target
    job.status='ready' if job.stage==STAGES else 'producing'

def refund_amount(job,policy):
    # Compatibility design: fraction of actual paid credits only.
    return floor(job.paid*policy.refund)
