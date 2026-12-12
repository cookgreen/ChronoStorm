import unittest,struct,tempfile
from math import pi
from pathlib import Path
import pygame
from parsers.ini_parser import IniParser
from parsers.vpl import Vpl
from engine.rendering.voxel_lighting import VoxelLighting,transformed_normal
from engine.rendering.map_lighting import MapLighting,Lamp
from engine.rendering.palette_remap import remap_palette,hsv_color,lit_palette
from engine.rendering.lighting_cache import LightingCache
from tools.voxel_compare import compare_pixels,aligned
from tools.voxel_calibration import rank,probe_vpl

class VoxelLightingTests(unittest.TestCase):
    def test_vpl_short_table_clamps(self):
        raw=struct.pack('<4I',16,31,2,0)+bytes(768)+bytes(range(256))*2
        v=Vpl(raw)
        self.assertEqual(v.lookup(100,1),100)
        self.assertEqual(v.index(100,1),100)
        self.assertEqual(Vpl(probe_vpl(raw)).index(100,1),65)
        with self.assertRaises(ValueError): v.index(0,2)
    def test_quantization_and_direction(self):
        light=VoxelLighting('retail',(0,0,1),(0,0,1))
        self.assertEqual(light.section((0,0,1)),31)
        self.assertEqual(light.section((0,0,-1)),0)
        self.assertEqual(VoxelLighting('legacy',(0,0,1)).section((1,0,0)),16)
        self.assertEqual(VoxelLighting.from_rules(IniParser(data='[AudioVisual]\nUseFixedVoxelLighting=yes')).mode,'corrected')
    def test_normal_transform_yaw_pitch(self):
        mat=(1,0,0,0,1,0,0,0,1)
        self.assertAlmostEqual(transformed_normal(mat,(1,0,0),pi/2)[1],1)
        self.assertAlmostEqual(transformed_normal(mat,(1,0,0),0,pi/2)[2],1)
    def test_remap_interval(self):
        pal=[(i,i,i) for i in range(256)]
        result=remap_palette(pal,(255,0,0),20,23)
        self.assertEqual(result[19],pal[19]);self.assertEqual(result[24],pal[24])
        self.assertEqual(result[23],(255,0,0))
        self.assertEqual(hsv_color('0,255,255'),(255,0,0))
        self.assertEqual(lit_palette([(100,100,100)],(512,256,128))[0],(200,100,50))
    def test_map_light_height_and_lamp(self):
        m=MapLighting.from_ini(IniParser(data='[Lighting]\nAmbient=.5\nLevel=.125\nRed=1\nGreen=1\nBlue=1'),[Lamp(0,0,2,.5)])
        self.assertEqual(m.sample(0,0,0),(256,256,256))
        self.assertEqual(m.sample(2,0,2),(192,192,192))
    def test_cache_source_alpha_and_budget(self):
        im=pygame.Surface((2,2),pygame.SRCALPHA);im.fill((100,100,100,128))
        cache=LightingCache(16)
        lit=cache.tint(im,(512,256,128))
        self.assertEqual(tuple(lit.get_at((0,0))),(200,100,50,128))
        self.assertIs(lit,cache.tint(im,(512,256,128)))
        self.assertEqual(tuple(im.get_at((0,0))),(100,100,100,128))
        cache.tint(im,(128,128,128));self.assertLessEqual(cache.bytes,16)
    def test_pixel_comparison_and_alignment(self):
        a={(1,1):(100,100,100)};b={(0,1):(100,100,100)}
        self.assertEqual(compare_pixels(a,b)['iou'],0)
        r=aligned(a,b,1);self.assertEqual(r['iou'],1);self.assertEqual(r['mae_rgb'],0)
        self.assertEqual(r['offset'],[1,0])
    def test_image_fit_ranks_matching_candidate_first(self):
        import json
        from tools.voxel_calibration import rank_images
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); name='tank_body.png'
            for folder,color in (('good',(100,100,100)),('bad',(210,210,210))):
                path=root/folder;path.mkdir()
                im=pygame.Surface((4,4),pygame.SRCALPHA)
                im.set_at((1,1),(*color,255))
                pygame.image.save(im,str(path/name))
                (path/'manifest.json').write_text(json.dumps(dict(poses=[dict(body_file=name)],lighting={})),encoding='utf8')
            rows=rank_images([dict(body_file=name,reference='good/'+name)],['bad','good'],root)
            self.assertEqual(rows[0]['folder'],'good')
            self.assertEqual(rows[0]['union_mae'],0)
    def test_probe_fit(self):
        light=VoxelLighting('retail',(.201,-.907,.362))
        normals=[(1,0,0),(0,1,0),(0,0,1),(-1,0,0),(0,-1,0),(0,0,-1)]
        rows=rank([dict(normal=n,section=light.section(n)) for n in normals])
        self.assertEqual(rows[0]['mae'],0)
if __name__=='__main__': unittest.main()
