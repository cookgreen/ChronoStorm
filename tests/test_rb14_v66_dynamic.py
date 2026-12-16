"""Exact accelerated preparation and composition regression tests."""
import os
import random
import unittest
from array import array
from struct import iter_unpack
from unittest.mock import patch

import pygame
from engine.rendering.native_ordered import backend
from engine.rendering.ordered_commands import apply_commands
from engine.rendering.ordered_geometry import prepare,PreparedBasis
from engine.rendering.ordered_scene import pose_camera,pitched_matrix,OrderedScene
from engine.rendering.ordered_voxel import Visibility
from game.entities.voxel_sprite import VoxelSprite
from parsers.voxel import Vxl
from test_expanded import fixture

class PreparedGeometryTests(unittest.TestCase):
    def test_exact_legacy_parameters(self):
        raw,_=fixture()
        limb=Vxl(raw).limbs[0]
        rng=random.Random(66)
        for heading in range(32):
            for gradient in ((0,0),(-4,2),(3,-1)):
                camera=pose_camera(heading,gradient)
                for e in (-2,0,2):
                    m=pitched_matrix(limb.matrix,limb,e)
                    basis=PreparedBasis(limb,m,camera)
                    for offset in ((0,0,0),tuple(rng.uniform(-18,18) for _ in range(3)),
                                   (1/256,-1/256,2/256),(300,0,0)):
                        try: original,project=prepare(limb,m,camera,screen_offset=offset)
                        except ValueError:
                            with self.assertRaises(ValueError):basis.parameters(offset)
                        else:
                            self.assertEqual(original,basis.parameters(offset))
                            self.assertEqual(project(limb.minimum),basis.project(limb.minimum,offset))

    def test_unused_articulation_cache_key_and_surface_budget(self):
        raw,hva=fixture()
        s=VoxelSprite(raw,hva,[(i,i,i) for i in range(256)])
        a=s.image(0,0,0)
        self.assertIs(a,s.image(0,0,17,2))
        self.assertLessEqual(s.cache_limit*s.canvas_size[0]*s.canvas_size[1]*4,s.CACHE_BYTES)

@unittest.skipUnless(backend(),'Native ordered module not built')
class CCompositionTests(unittest.TestCase):
    def test_snapshot_and_batch_merge_exact(self):
        rng=random.Random(66)
        native=backend()
        for _ in range(30):
            streams=[array('I',((rng.randrange(1,254)+256*rng.randrange(1,255))|(rng.randrange(256)<<16)|(rng.randrange(256)<<24)
                                for _ in range(1000))) for k in range(3)]
            # Put the first part on a row edge, then erase it with higher depths.
            # Snapshot must retain zero-color depth and the crossing neighbor.
            streams[0].extend([0x80ff|(25<<16)|(200<<24),0x80ff|(210<<24)])
            streams[1].extend([0x80ff|(220<<24),0x8100|(230<<24)])
            # Interior only in the final output: erase all touched edge pixels.
            expected=Visibility()
            for stream in streams:apply_commands(expected,stream,native_allowed=False)
            expected_bytes=None
            try:expected_bytes=native.compact(expected.indices)
            except ValueError:pass
            first=Visibility();apply_commands(first,streams[0],native_allowed=False)
            state=native.snapshot(streams[:1])
            reconstructed=Visibility()
            for addr,c,z in iter_unpack('<HBB',state):
                reconstructed.indices[addr]=c;reconstructed.depth[addr]=z
            self.assertEqual((reconstructed.indices,reconstructed.depth),(first.indices,first.depth))
            if expected_bytes is None:
                with self.assertRaises(ValueError):native.merge(streams[1:],state)
                with self.assertRaises(ValueError):native.merge(streams)
            else:
                self.assertEqual(expected_bytes,native.merge(streams[1:],state))
                self.assertEqual(expected_bytes,native.merge(streams))

    def test_exact_successful_merge_and_buffer_lifetime(self):
        native=backend()
        # Explicit edge erasure, equal depth ties and neighbor row wrap.
        hull=array('I',[0x407f|(4<<16)|(90<<24),0x40ff|(7<<16)|(90<<24),0x4081|(110<<24)])
        turret=array('I',[0x407f|(5<<16)|(90<<24),0x40ff|(120<<24),0x4100|(130<<24),0x4081|(7<<16)|(100<<24)])
        target=Visibility()
        for stream in (hull,turret):apply_commands(target,stream,native_allowed=False)
        self.assertEqual(native.compact(target.indices),native.merge([turret],native.snapshot([hull])))
        self.assertEqual(native.compact(target.indices),native.merge([hull,turret]))
        raw,hva=fixture()
        s=VoxelSprite(raw,hva,[(i,i,255-i) for i in range(256)],turret=(raw,hva))
        a=s.image(0,0,0);old=pygame.image.tobytes(a,'RGBA')
        for heading in range(1,32):s.image(0,heading,(heading+7)%32)
        import gc;gc.collect()
        self.assertEqual(old,pygame.image.tobytes(a,'RGBA'))
        self.assertEqual(s.ordered_fallbacks,0)
        self.assertLessEqual(s.ordered_scene.part_bytes,OrderedScene.MAX_PART_BYTES)
        self.assertLessEqual(s.ordered_scene.geometry_limbs,OrderedScene.MAX_GEOMETRY_LIMBS)

    def test_attachment_basis_reuse_and_mixed_backend(self):
        raw,hva=fixture()
        s=VoxelSprite(raw,hva,[(i,i,i) for i in range(256)],turret=(raw,hva),turret_offset=24)
        ref=VoxelSprite(raw,hva,[(i,i,i) for i in range(256)],turret=(raw,hva),turret_offset=24)
        s.image(0,0,8)
        for h in (1,2,3,4):
            a=s.image(0,h,8)
            with patch.dict(os.environ,{'OPENCRS_ORDERED_NATIVE':'0'}):
                b=ref.image(0,h,8)
            self.assertEqual(pygame.image.tobytes(a,'RGBA'),pygame.image.tobytes(b,'RGBA'))
        self.assertGreater(s.ordered_scene.geometry_hits,0)
        # One scene can use cached body depth snapshots even after native is disabled.
        with patch.dict(os.environ,{'OPENCRS_ORDERED_NATIVE':'0'}):
            a=s.image(0,0,9);b=ref.image(0,0,9)
        self.assertEqual(pygame.image.tobytes(a,'RGBA'),pygame.image.tobytes(b,'RGBA'))
        self.assertEqual(s.ordered_fallbacks,0)

if __name__=='__main__':unittest.main()
