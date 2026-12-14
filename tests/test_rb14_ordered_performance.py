import unittest,struct,random
from engine.rendering.ordered_voxel import Visibility,draw_section,BUFFER_FORWARD,BUFFER_REVERSE
from engine.rendering.ordered_commands import BufferedSection,apply_commands
from engine.rendering.pose_warmup import PoseWarmup
from parsers.voxel_rle import RawSection
from test_rb14_ordered_runtime import OrderedRuntimeTests

class OrderedPerformanceTests(unittest.TestCase):
    def test_compiled_commands_match_literal_including_zero_and_neighbor(self):
        data=bytes([0,3,7,0,0,1,9,2,3])
        s=RawSection(memoryview(struct.pack('<ii',0,len(data)-1)+data),0,4,8,(1,1,3))
        rng=random.Random(49)
        for mode in (BUFFER_FORWARD,BUFFER_REVERSE):
            for _ in range(100):
                p=dict(sizes=(1,1,3),entry=mode,origin_xy=(rng.randrange(65536),rng.randrange(65536)),origin_z=rng.randrange(65536),
                       axis_xy=((0,0),(0,0),(rng.randrange(-600,600),rng.randrange(-600,600))),axis_z=(0,0,rng.randrange(-600,600)),column_steps=(0,1,1))
                a=Visibility();b=Visibility();c=Visibility()
                # Nonempty prior destination verifies composition across parts.
                for t in (a,b,c):
                    t.indices[:]=bytes([5])*65536;t.depth[:]=bytes([20])*65536
                pages=bytes(256);shade=lambda c,p:c
                draw_section(a,s,p,pages,shade)
                commands=BufferedSection(s).commands(p,pages,shade)
                apply_commands(b,commands,track=True);apply_commands(c,commands)
                self.assertEqual((a.indices,a.depth,a.counts),(b.indices,b.depth,b.counts))
                self.assertEqual((a.indices,a.depth),(c.indices,c.depth))
    def test_part_cache_reuses_hull_on_turret_turn(self):
        from test_expanded import fixture
        v,h=fixture();s=OrderedRuntimeTests().make(turret=(v,h))
        s.image(0,0,0);s.image(0,0,8)
        self.assertGreaterEqual(s.ordered_scene.part_hits,1)
        self.assertEqual(s.ordered_fallbacks,0)
        self.assertLessEqual(s.ordered_scene.part_bytes,s.ordered_scene.MAX_PART_BYTES)
    def test_warmup_dedup_and_budget(self):
        s=OrderedRuntimeTests().make();s.image(0,0,0)
        scene=s.ordered_scene;warm=PoseWarmup(budget_ms=100,max_jobs=1)
        pose=(0,4,4,0,(0,0))
        warm.offer(scene,pose);warm.offer(scene,pose)
        self.assertEqual(len(warm.pending),1)
        self.assertEqual(warm.run(0),0)
        warm.offer(scene,pose)
        self.assertEqual(warm.run(),1)
        self.assertIn(scene.pose_key(*pose),scene.cache)
        self.assertEqual(warm.completed,1)

if __name__=='__main__': unittest.main()
