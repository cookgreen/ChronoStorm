import os
import struct
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from parsers.voxel import Vxl,Hva,project
from game.world.visibility import Visibility
from engine.resource_layout import archive_paths

def fixture():
    identity=(1.,0.,0.,0.,0.,1.,0.,0.,0.,0.,1.,0.)
    # One column, two solid voxels; inclusive span end.
    body=struct.pack('<ii',0,6)+bytes([0,2,10,0,11,1,2])
    header=b'Voxel Animation\0'+struct.pack('<4I',1,1,1,len(body))+bytes(770)
    limb=b'body'+bytes(12)+struct.pack('<III',0,0,0)
    tail=struct.pack('<IIIf12f6f4B',0,4,8,1.,*identity,0.,0.,0.,1.,1.,2.,1,1,2,4)
    hva=bytes(16)+struct.pack('<II',2,1)+b'body'+bytes(12)+struct.pack('<12f',*identity)+struct.pack('<12f',1,0,0,2,0,1,0,0,0,0,1,0)
    return header+limb+body+tail,hva

class FormatTests(unittest.TestCase):
    def test_voxel_and_hva(self):
        v,h=fixture()
        model,motion=Vxl(v),Hva(h)
        self.assertEqual(len(model.limbs[0].voxels),2)
        self.assertEqual(model.limbs[0].size,(1,1,2))
        a,b=project(model,motion,0),project(model,motion,1)
        self.assertAlmostEqual(b[0][1]-a[0][1],2)
        self.assertNotEqual(project(model,motion,0,2),a)
    def test_truncation(self):
        v,h=fixture()
        for cls,data in ((Vxl,v[:-1]),(Hva,h[:-1])):
            with self.assertRaises(ValueError): cls(data)
    def test_archive_order(self):
        with tempfile.TemporaryDirectory() as d:
            for n in ('RA2.MIX','ra2md.mix','langmd.mix','expand01.mix','expandmd01.mix'):
                (Path(d)/n).touch()
            self.assertEqual([p.name for p in archive_paths(d,'ra2')],['RA2.MIX','expand01.mix'])
            self.assertEqual([p.name for p in archive_paths(d,'yr')],['RA2.MIX','expand01.mix','ra2md.mix','langmd.mix','expandmd01.mix'])
    def test_visibility(self):
        unit=SimpleNamespace(grid_x=1,grid_y=1,health=100,owner='Player')
        w=SimpleNamespace(units=[unit],buildings=[],map=SimpleNamespace(contains=lambda c: all(0<=v<18 for v in c)))
        fog=Visibility()
        fog.update(w,'Player',2)
        self.assertIn((1,1),fog.visible)
        unit.grid_x=8
        fog.update(w,'Player',2)
        self.assertNotIn((1,1),fog.visible)
        self.assertIn((1,1),fog.explored)

os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
try:
    import pygame
except ImportError:
    pygame=None

@unittest.skipIf(pygame is None,'Pygame required')
class ExpandedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init();pygame.display.set_mode((1280,800))
    @classmethod
    def tearDownClass(cls):
        pygame.quit()
    def setUp(self):
        from game.skirmish_demo import create_match
        from game.world.skirmish_state import MatchSettings
        self.settings=MatchSettings(5000,5,400,True)
        self.w,self.e=create_match(self.settings)
        for kind,x,y in [('POWER',0,2),('REFINERY',2,5),('FACTORY',6,2)]:
            self.w.add_building(self.e.factory.create(kind,x,y,'Player'))
        self.e.sync()
    def tick(self,n):
        for _ in range(n):
            self.w.update((0,0),True,.05);self.e.update(.05)
    def test_vehicle_queue(self):
        self.assertTrue(self.e.enqueue('TANK'))
        self.tick(100)
        self.assertTrue(any(u.kind=='TANK' for u in self.w.units))
    def test_harvest_requires_delivery(self):
        u=self.e.create_unit('HARVESTER',2,7);self.w.add_unit(u)
        self.e.ore={(2,7):200}
        old=self.e.player.credits
        self.tick(45)
        self.assertEqual(u.cargo,200)
        self.assertEqual(self.e.player.credits,old)
        self.tick(60)
        self.assertEqual(self.e.player.credits,old+200)
        self.assertEqual(u.cargo,0)
    def test_fog_and_save(self):
        from game.skirmish_demo import create_match
        from game.world.skirmish import SkirmishAI
        from game.world.skirmish_state import snapshot,restore
        ai=SkirmishAI(self.e,'Computer')
        u=self.e.create_unit('HARVESTER',6,6);u.cargo=50;self.w.add_unit(u)
        self.tick(1)
        data=snapshot(self.w,self.e,ai,self.settings)
        w,e,a,s=restore(data,create_match,SkirmishAI)
        self.assertEqual(w.units[-1].cargo,50)
        self.assertEqual(w.visibility.explored,self.w.visibility.explored)
        self.assertFalse(w.visibility.sees(w.buildings[1]))
        w.draw(pygame.Surface((1280,800)))
    def test_render_voxel(self):
        from game.entities.voxel_sprite import sprite_from_voxel
        v,h=fixture()
        sprite=sprite_from_voxel(v,h,[(240,120,80)]*256)
        self.assertEqual(len(sprite.frames),8)
        self.assertGreater(sprite.frames[0].get_bounding_rect().width,0)

if __name__=='__main__': unittest.main()
