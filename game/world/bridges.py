"""Conservative high-bridge deck inference from retail overlay/terrain evidence.

BRIDGE1 frame 0 and BRIDGE2 frame 9, equal elevated road endpoints,
and contiguous lower terrain are verified on the supplied RA2 map.
Unsupported spans are not made passable. This is not a full native
two-layer/repair implementation.
"""
from dataclasses import dataclass

AXES = {'BRIDGE1': ((1,0),0), 'BRIDGE2': ((0,1),9)}

@dataclass(frozen=True)
class BridgeSpan:
    kind: str
    cells: tuple
    entrances: tuple
    height: int

class BridgeDecks:
    def __init__(self, spans=(), unresolved=()):
        self.spans=tuple(spans)
        self.unresolved=frozenset(unresolved)
        self.cells={}
        self.edges=set()
        for span in self.spans:
            route=(span.entrances[0],)+span.cells+(span.entrances[1],)
            for c in span.cells:
                if c in self.cells: raise ValueError('Overlapping bridge decks')
                self.cells[c]=span.height
            for a,b in zip(route,route[1:]):
                self.edges.add((a,b)); self.edges.add((b,a))

    @classmethod
    def infer(cls, overlays, heights, land, blocked=()):
        """overlays maps normalized cells to (logical name, raw frame)."""
        candidates={c:(str(n).upper(),f) for c,(n,f) in overlays.items()
                    if str(n).upper() in AXES}
        remaining=set(candidates)
        unresolved=set()
        spans=[]
        while remaining:
            cell=min(remaining)
            kind,frame=candidates[cell]
            (dx,dy),intact=AXES[kind]
            def at(c,d):
                return c[0]+dx*d,c[1]+dy*d
            first=cell
            while at(first,-1) in candidates and candidates[at(first,-1)][0]==kind:
                first=at(first,-1)
            route=[]; c=first
            while c in candidates and candidates[c][0]==kind:
                route.append(c); c=at(c,1)
            remaining.difference_update(route)
            ends=(at(first,-1),c)
            height=heights.get(ends[0])
            valid=(len(route)>=2 and height is not None and heights.get(ends[1])==height
                   and all(e not in blocked and e not in candidates and land.get(e)==11 for e in ends)
                   and all(c in heights and heights[c]<height and candidates[c][1]==intact
                           and land.get(c) in (13,15) for c in route))
            if valid:
                spans.append(BridgeSpan(kind,tuple(route),ends,height))
            else:
                unresolved.update(route)
        return cls(spans,unresolved)

    def allows(self,a,b):
        """A bridge edge may be used only along its validated axis/entrances."""
        if a in self.cells or b in self.cells:
            return (a,b) in self.edges
        return True

    def height(self,cell,base):
        return self.cells.get(cell,base)
