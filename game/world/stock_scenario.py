"""Original-art battle setup on actual TMP terrain or a stock map."""
from types import SimpleNamespace
from heapq import nsmallest
from game.world.stock_setup import faction_of
from game.world.economy import footprint
from game.world.formation import occupied_cells
from game.world.combat import hostile, distance, available_weapons

PROFILES={
    'Soviet': dict(country='Russians',yard='NACNST',power='NAPOWR',barracks='NAHAND',
        refinery='NAREFN',factory='NAWEAP',radar='NARADR',infantry='E2',tank='HTNK',harvester='HARV'),
    'Allied': dict(country='Americans',yard='GACNST',power='GAPOWR',barracks='GAPILE',
        refinery='GAREFN',factory='GAWEAP',radar='GAAIRC',infantry='E1',tank='MTNK',harvester='CMIN'),
}


def flat_terrain(atlas, size=32):
    """Construct a test arena from the original theater's clear tile, not a stock map."""
    tile=atlas.cell(0,0)
    if tile is None or tile.land in (7,8,9,15):
        raise ValueError('Theater tile zero is not a supported clear tile')
    tiles={(x,y):SimpleNamespace(index=0,subtile=0,height=0) for x in range(size) for y in range(size)}
    return SimpleNamespace(rows=size,cols=size,tiles=tiles,normalize=lambda x,y:(x,y),terrain_objects={})


def free_origins(world, size, near, radius=None, ore=()):
    blocked=world.blocked_cells()|set(ore)|set().union(*(occupied_cells(u.movement) for u in world.units))
    cells=world.map.tiles if world.map.tiles is not None else ((x,y) for x in range(world.map.cols) for y in range(world.map.rows))
    for cell in sorted(cells,key=lambda c:(abs(c[0]-near[0])+abs(c[1]-near[1]),c)):
        if radius is not None and abs(cell[0]-near[0])+abs(cell[1]-near[1])>radius:
            break
        used=footprint(cell,size)
        if not used&blocked and all(world.map.contains(c) for c in used) and len({world.map.height_at(*c) for c in used})==1:
            yield cell


def seed_side(world, factory, create_unit, specs, owner, near, ore=()):
    p=PROFILES[faction_of(owner)]
    # Start with a real construction yard and power plant; no invented art.
    for key in ('yard','power'):
        identifier=p[key]
        cell=next(free_origins(world,specs[identifier.casefold()].foundation,near,8,ore),None)
        if cell is None: raise ValueError('No starting footprint for '+identifier)
        world.add_building(factory.create(identifier,*cell,owner))
    for key in ('infantry','infantry','tank'):
        identifier=p[key]
        cell=next(free_origins(world,(1,1),near,8,ore),None)
        if cell is None: raise ValueError('No starting cell for '+identifier)
        u=create_unit(identifier,*cell)
        if getattr(u.movement,'footprint',(1,1))!=(1,1):
            cell=next(free_origins(world,u.movement.footprint,near,8,ore),None)
            if cell is None: raise ValueError('No starting vehicle footprint')
            u=create_unit(identifier,*cell)
        u.owner=owner
        world.add_unit(u)


class StockAI:
    """Use stock IDs and House economics; no injected credits."""
    def __init__(self,economy,owner,attack_size=5):
        self.economy=economy
        self.world=economy.world
        self.house=economy.house(owner,PROFILES[faction_of(owner)]['country'])
        self.profile=PROFILES[faction_of(owner)]
        self.attack_size=attack_size
        self.elapsed=0
        self.raiding=False

    def update(self,dt):
        self.elapsed+=dt
        if self.elapsed<1: return
        self.elapsed%=1
        e,w,h,p=self.economy,self.world,self.house,self.profile
        e.sync()
        ids={b.build_spec.id.casefold() for b in h.buildings}
        units=[u for u in w.units if u.owner==h.name and u.health>0]
        ready=h.ready_building()
        if ready and h.buildings:
            near=(h.buildings[0].grid_x,h.buildings[0].grid_y)
            for c in free_origins(w,ready.foundation,near,12,e.ore):
                if e.place(c,h): break
        elif not h.queues['building']:
            keys=('power','barracks','refinery','factory','radar')
            if not h.powered:
                keys=('power',)
            for k in keys:
                if p[k].casefold() not in ids or k=='power' and not h.powered:
                    spec=e.specs.get(p[k].casefold())
                    if spec: h.enqueue(spec)
                    break
        if len(units)<16:
            for k,category in [('infantry','infantry'),('harvester' if e.ore and not any(getattr(u,'kind','')=='HARVESTER' for u in units) else 'tank','vehicle')]:
                spec=e.specs.get(p[k].casefold())
                if spec and not h.queues[category]: h.enqueue(spec)
        fighters=[u for u in units if u.weapons]
        if len(fighters)>=self.attack_size: self.raiding=True
        intel=w.intelligence
        enemies=[v for v in w.units+w.buildings if v.health>0 and hostile(SimpleNamespace(owner=h.name),v,w.allies) and (intel is None or intel.sees(h.name,v))]
        for u in fighters:
            threats=[v for v in enemies if any(distance(v,b)<6 for b in h.buildings)]
            targets=[v for v in (threats or (enemies if self.raiding else [])) if available_weapons(u,v)]
            if targets:
                target=min(targets,key=lambda v:distance(u,v))
                if u.attack_target is not target:
                    u.attack_target=target;u.stop();u.chase_retry=0
            elif self.raiding and not u.movement.path and intel:
                explored=intel.for_owner(h.name).explored
                blocked=w.blocked_cells(u)|w.occupied_by_others(u)
                choices=(c for c in w.map.tiles if c not in explored and c not in blocked)
                x,y=u.grid_x,u.grid_y
                for c in nsmallest(20,choices,key=lambda c:(abs(c[0]-x)+abs(c[1]-y),c)):
                    if u.move_to(c,w.map,blocked): break
