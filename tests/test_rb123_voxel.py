import unittest
from types import SimpleNamespace
from unittest.mock import patch
import pygame
from parsers.voxel_pose import (limb_matrix, transform, normal_transform, direction,
                                attachment_offset, LEPTON_TO_MODEL)
from game.entities.voxel_sprite import VoxelSprite
from game.entities.unit import Unit
from test_expanded import fixture
from parsers.voxel import Vxl, Hva

I=(1,0,0,0,0,1,0,0,0,0,1,0)

class VoxelPoseTests(unittest.TestCase):
    def test_hva_translation_once(self):
        l=SimpleNamespace(size=(2,4,8),minimum=(0,0,0),maximum=(4,12,32),scale=.5,name='body',matrix=I)
        h=SimpleNamespace(matrix=lambda f,n:(1,0,0,2,0,1,0,2,0,0,1,2))
        self.assertEqual(transform(limb_matrix(l,h),(0,0,0)),(2,3,4))
        self.assertEqual(transform(limb_matrix(l),(0,0,0)),(0,0,0))

    def test_footer_translation_not_rescaled(self):
        l=SimpleNamespace(matrix=(1,0,0,5,0,1,0,6,0,0,1,7))
        self.assertEqual(transform(limb_matrix(l),(1,1,1)),(6,7,8))

    def test_inverse_transpose(self):
        n=normal_transform((2,0,0,0,0,4,0,0,0,0,1,0))
        self.assertEqual(direction(n,(1,1,1)),(.5,.25,1))

    def test_offset_world_scale(self):
        self.assertAlmostEqual(attachment_offset(50,0)[0],50*LEPTON_TO_MODEL)
        self.assertAlmostEqual(attachment_offset(50,8)[1],50*LEPTON_TO_MODEL)
        self.assertLess(attachment_offset(50,0)[0],10)

    def test_hva_missing_limb(self):
        _,h=fixture()
        with self.assertRaisesRegex(ValueError,'Missing HVA limb'):
            Hva(h).matrix(0,'absent')

    def test_stable_canvas_and_ground_anchor(self):
        v,h=fixture()
        a=VoxelSprite(v,h)
        b=VoxelSprite(v,h,turret=(v,h),turret_offset=50)
        self.assertEqual(a.scale,b.scale)
        for frame in (0,1,2):
            for direction in (0,4,8,16,24,31):
                img=b.image(frame,direction,(direction+8)%32)
                r=b.rect_at(img,(150,100))
                self.assertEqual((r.x+b.ground_anchor[0],r.y+b.ground_anchor[1]),(150,100))
                self.assertEqual(img.get_size(),b.canvas_size)

    def test_unit_anchor_and_picking(self):
        v,h=fixture()
        sprite=VoxelSprite(v,h)
        u=Unit(sprite,1,1)
        m=SimpleNamespace(grid_to_screen=lambda x,y:(200,180),tile_height=30)
        r=u.sprite_rect(m)
        self.assertEqual((r.x+sprite.ground_anchor[0],r.y+sprite.ground_anchor[1]),(200,180))
        im=u.sprite_image()
        body=next((x,y) for y in range(im.get_height()) for x in range(im.get_width()) if im.get_at((x,y)).a==255)
        self.assertTrue(u.hit_test((r.x+body[0],r.y+body[1]),m))
        self.assertFalse(u.hit_test((r.x,r.y),m))

    def test_independent_frame_periods(self):
        import struct
        v,h=fixture()
        # 3-frame turret and 2-frame body. Frame 3 must use body frame 1.
        h3=h[:16]+struct.pack('<II',3,1)+h[24:]+h[-48:]
        sprite=VoxelSprite(v,h,turret=(v,h3))
        self.assertIs(sprite.image(3,0,0),sprite.image(9,0,0))
        self.assertIsNot(sprite.image(3,0,0),sprite.image(0,0,0))

if __name__=='__main__': unittest.main()
