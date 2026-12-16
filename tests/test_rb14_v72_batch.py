"""Independent native jobs, frame-local cache scheduling and painter parity."""
import os
import threading
import unittest
from array import array
from unittest.mock import patch
import pygame

from engine.rendering.native_ordered import backend,PreparedRender,render_jobs
from engine.rendering.ordered_scene import IndexedPose
from engine.rendering.voxel_batch import VoxelBatch
from game.entities.voxel_sprite import VoxelSprite
from game.entities.unit import Unit
from game.world.world import World
from test_expanded import fixture

def sprite():
    v,h=fixture()
    return VoxelSprite(v,h,tuple((i,255-i,i) for i in range(256)),turret=(v,h),barrel=(v,h),turret_offset=16)

@unittest.skipUnless(backend(),'Native ordered module not built')
class NativeJobs(unittest.TestCase):
    def test_mixed_cached_new_invalid_jobs(self):
        native=backend()
        pal=tuple((i,255-i,i) for i in range(256))
        hull=array('I',[0x8080|(43<<16)|(90<<24),0x80ff|(2<<16)|(98<<24)])
        turret=array('I',[0x80ff|(100<<24),0x8100|(101<<24),0x8081|(6<<16)|(100<<24)])
        base=native.snapshot([hull])
        pose=IndexedPose(native.merge([turret],base),b'\x80\x80')
        good=PreparedRender(native,([turret],base,pose.shadow),pal,(16,16),(8,8),True)
        cached=PreparedRender(native,pose,pal,(16,16),(8,8),False)
        bad=PreparedRender(native,([hull],b'',b''),pal,(16,16),(8,8),True)
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=2) as pool:
            a=pool.submit(render_jobs,native,[good,bad]);b=pool.submit(render_jobs,native,[cached])
            r=a.result();c=b.result()
        self.assertEqual(r[1],-1)
        self.assertEqual(good.finish(r[0])[0],pose)
        self.assertEqual(good.rgba,native.rgba(pose,pal,(16,16),(8,8),True,True))
        self.assertEqual(cached.finish(c[0])[0],pose)
        self.assertEqual(cached.rgba,native.rgba(pose,pal,(16,16),(8,8),False,True))

    def test_real_world_draw_exact_culling_and_main_thread_surfaces(self):
        def scene(workers):
            w=World(50,50,None,offset_x=240,offset_y=50)
            w.debug_markers=False;w.voxel_warmup.budget_ms=0
            w.voxel_batch=VoxelBatch(workers)
            w.voxel_batch.MIN_PARALLEL=2;w.voxel_batch.MIN_JOBS=1
            s=sprite();off=sprite()
            for i in range(12):
                u=Unit(s,2+i%4,2+i//4)
                u.hull_heading=i%6;u.turret_heading=(i*3)%32;u.selected=i==2
                if i==3:u.health=50
                w.units.append(u)
            # duplicate requested pose, plus an unrelated offscreen unit
            u=Unit(s,4,4);w.units.append(u)
            u=Unit(off,48,48);w.units.append(u)
            return w,s,off
        serial,_,_=scene(0);parallel,s,off=scene(4)
        a=pygame.Surface((480,320));b=pygame.Surface((480,320))
        owner=threading.get_ident();original=pygame.image.frombuffer
        def checked(*args,**kwargs):
            self.assertEqual(threading.get_ident(),owner)
            return original(*args,**kwargs)
        for phase in range(3):
            for w in (serial,parallel):
                for u in w.units[:-1]:u.hull_heading+=phase;u.turret_heading+=2*phase
            serial.draw(a)
            with patch('pygame.image.frombuffer',side_effect=checked):parallel.draw(b)
            self.assertEqual(pygame.image.tobytes(a,'RGBA'),pygame.image.tobytes(b,'RGBA'))
            self.assertIsNone(off.ordered_scene)
            self.assertEqual(parallel.voxel_batch.stats['culled'],1)
            self.assertEqual(s.ordered_fallbacks,0)
        self.assertGreaterEqual(parallel.voxel_batch.stats['workers'],2)
        self.assertGreaterEqual(parallel.voxel_batch.stats['reused'],1)

    def test_budget_and_native_disabled(self):
        w=World(20,20,None,offset_x=160,offset_y=40)
        s=sprite()
        for i in range(5):
            u=Unit(s,2,2);u.hull_heading=i;w.units.append(u)
        surf=pygame.Surface((320,240))
        batch=VoxelBatch(2);batch.MAX_JOBS=1;batch.MIN_PARALLEL=2
        d=batch.prepare(w.units,surf,w.map)
        self.assertEqual(len(d),1);self.assertEqual(batch.stats['deferred'],4)
        for u in w.units:u.draw(surf,w.map,d.get(id(u)))
        self.assertEqual(s.ordered_fallbacks,0)
        with patch.dict(os.environ,{'OPENCRS_ORDERED_NATIVE':'0'}):
            self.assertEqual(batch.prepare(w.units,surf,w.map),{})

class FallbackScheduler(unittest.TestCase):
    def test_workers_zero_and_unsupported_types(self):
        batch=VoxelBatch(0)
        self.assertEqual(batch.prepare([object()],pygame.Surface((10,10)),object()),{})

if __name__=='__main__':unittest.main()
