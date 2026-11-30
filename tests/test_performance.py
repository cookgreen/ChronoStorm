"""Performance optimizations must preserve simulation and visual results."""
import random
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from game.world.formation import anchor_blocked,segment_clear,footprint_segment_clear
from game.world.visibility import Visibility

class PerformanceTests(unittest.TestCase):
    def test_local_segment_matches_expanded_obstacles(self):
        rng=random.Random(47)
        for _ in range(400):
            cols=rows=12
            a={(rng.randrange(cols),rng.randrange(rows)) for i in range(15)}
            b={(rng.randrange(cols),rng.randrange(rows)) for i in range(5)}
            size=rng.choice(((1,1),(2,2),(2,3)))
            start=(rng.randrange(2,8),rng.randrange(2,8))
            dx,dy=rng.choice(((1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,-1),(1,-1),(-1,1)))
            end=(start[0]+dx,start[1]+dy)
            self.assertEqual(footprint_segment_clear(start,end,size,cols,rows,a,b),
                segment_clear(start,end,anchor_blocked(a|b,cols,rows,size)))
        self.assertFalse(footprint_segment_clear((0,0),(-1,0),(1,1),12,12,set()))
        self.assertFalse(footprint_segment_clear((10,10),(11,10),(2,2),12,12,set()))

    def test_cached_visibility_preserves_height_and_detection(self):
        a=SimpleNamespace(owner='A',grid_x=2,grid_y=2,health=100,sight=3,detector=True)
        b=SimpleNamespace(owner='A',grid_x=7,grid_y=7,health=100,sight=3,detector=False)
        m=SimpleNamespace(contains=lambda c:all(0<=x<12 for x in c),height_at=lambda x,y:4 if x==4 else 0)
        world=SimpleNamespace(units=[a,b],buildings=[],map=m)
        vis=Visibility()
        from game.world.visibility import line_visible
        with patch('game.world.visibility.line_visible',wraps=line_visible) as calls:
            vis.update(world,'A')
            initial=calls.call_count
            b.grid_x=8
            vis.update(world,'A')
            self.assertLess(calls.call_count-initial,initial)
        fresh=Visibility();fresh.update(world,'A')
        self.assertEqual(vis.visible,fresh.visible)
        self.assertEqual(vis.detected,fresh.detected)
        self.assertTrue(fresh.explored<=vis.explored)

try:
    import pygame
except ImportError:
    pygame=None

@unittest.skipIf(pygame is None,'Pygame required')
class RenderCacheTests(unittest.TestCase):
    def test_terrain_cache_invalidates_for_camera_and_fog(self):
        from game.world.map import IsometricMap
        m=IsometricMap(1,1,None,60,60)
        m.tiles={(0,0):SimpleNamespace(index=0,subtile=0,height=0)}
        m.draw_order=[(0,0)]
        base=pygame.Surface((60,30),pygame.SRCALPHA);base.fill((200,180,160,255))
        m.atlas=SimpleNamespace(images=lambda i,j:(base,None,(0,0)))
        out=pygame.Surface((120,120))
        fog=SimpleNamespace(visible={(0,0)},explored={(0,0)})
        with patch.object(m,'_draw_terrain',wraps=m._draw_terrain) as render:
            m.draw_terrain(out,fog);m.draw_terrain(out,fog)
            self.assertEqual(render.call_count,1)
            m.offset_x+=10;m.draw_terrain(out,fog)
            self.assertEqual(render.call_count,2)
            fog.visible.clear();m.draw_terrain(out,fog)
            self.assertEqual(render.call_count,3)

if __name__=='__main__': unittest.main()
