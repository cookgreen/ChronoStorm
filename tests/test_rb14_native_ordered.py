import os, random, struct, unittest
from array import array
from unittest.mock import patch
import pygame
from engine.rendering.native_ordered import backend
from engine.rendering.ordered_commands import BufferedSection,apply_commands
from engine.rendering.ordered_voxel import Visibility,draw_section,BUFFER_FORWARD,BUFFER_REVERSE
from parsers.voxel_rle import RawSection
from parsers.vpl import Vpl
from game.entities.voxel_sprite import VoxelSprite
from test_expanded import fixture

@unittest.skipUnless(backend(), 'Native ordered module not built')
class NativeOrderedTests(unittest.TestCase):
    def test_decode_project_replay(self):
        rng=random.Random(60)
        # Three different columns (including an empty span), multiple runs,
        # zero color, random normals, and explicit zero-count run.
        runs=[bytes([0,1,0,253,1,1,0,0,0,2,17,12,31,2,2]),
              bytes([1,3,4,2,5,1,0,255,3]),None,
              bytes([0,4,7,0,9,255,22,10,31,4,4])]
        starts=[];ends=[];data=bytearray()
        for run in runs:
            starts.append(-1 if run is None else len(data))
            if run is not None:data.extend(run)
            ends.append(-1 if run is None else len(data)-1)
        section=RawSection(memoryview(struct.pack('<8i',*starts,*ends)+data),0,16,32,(2,2,4))
        table=bytes(rng.randrange(256) for _ in range(32*256))
        shade=lambda c,p:table[p*256+c]
        pages=bytes(rng.randrange(32) for _ in range(256))
        compiler=BufferedSection(section)
        for mode in (BUFFER_FORWARD,BUFFER_REVERSE):
            decoded=backend().decode(section,mode==BUFFER_REVERSE)
            vox,offsets=decoded
            self.assertEqual(tuple(vox[a:b] for a,b in zip(offsets,offsets[1:])),compiler.decoded(mode==BUFFER_REVERSE))
            for _ in range(50):
                xstep=rng.choice([-1,1]);ystep=rng.choice([-2,2])
                p=dict(sizes=(2,2,4),entry=mode,
                    origin_xy=(rng.randrange(65536),rng.randrange(65536)),origin_z=rng.randrange(65536),
                    axis_xy=tuple((rng.randrange(-900,900),rng.randrange(-900,900)) for _ in range(3)),
                    axis_z=tuple(rng.randrange(-900,900) for _ in range(3)),
                    column_steps=(int(xstep<0)+2*int(ystep<0),xstep,ystep))
                with patch.dict(os.environ,{'OPENCRS_ORDERED_NATIVE':'0'}):
                    py=compiler.commands(p,pages,shade,table)
                actual=compiler.commands(p,pages,shade,table)
                self.assertEqual(py,actual)
                a=Visibility();b=Visibility()
                for target in (a,b):
                    target.indices[:]=bytes([97])*65536;target.depth[:]=bytes([20])*65536
                draw_section(a,section,p,pages,shade)
                apply_commands(b,actual)
                self.assertEqual(a.indices,b.indices);self.assertEqual(a.depth,b.depth)

    def test_malformed_column_and_boundary(self):
        bad=RawSection(memoryview(struct.pack('<ii',0,1)+bytes([0,4])),0,4,8,(1,1,4))
        with self.assertRaises(ValueError):backend().decode(bad,False)
        with self.assertRaises(ValueError):backend().decode(bad,True)
        # Neighbor overwrite, strict ties, zero colors, boundary address 65535.
        commands=array('I',[65534|(49<<16)|(190<<24),65533|(8<<16)|(100<<24),65533|(3<<16)|(100<<24),
                            65535|(8<<16)|(200<<24),65535|(0<<16)|(250<<24)])
        a=Visibility();b=Visibility()
        with patch.dict(os.environ,{'OPENCRS_ORDERED_NATIVE':'0'}):apply_commands(a,commands)
        apply_commands(b,commands)
        self.assertEqual((a.indices,a.depth),(b.indices,b.depth))
        with self.assertRaises(ValueError):backend().compact(b.indices)

    def test_full_rgba_shadow_relight_slope_articulation(self):
        raw,hva=fixture()
        palette=[(i,(i*13)%256,(i*7)%256) for i in range(256)]
        table=bytes((i+j*3)%256 for j in range(32) for i in range(256))
        vpl=Vpl(struct.pack('<4I',16,31,32,0)+bytes(768)+table)
        def sprite():
            return VoxelSprite(raw,hva,palette,turret=(raw,hva),barrel=(raw,hva),turret_offset=24,vpl=vpl)
        ref=sprite();native=sprite()
        for frame in (0,1):
            for heading in range(32):
                for gradient in ((0,0),(2,-1)):
                    for shadow in (False,True):
                        kw=dict(gradient=gradient,shadow_enabled=shadow,factors=(220,190,256))
                        args=(frame,heading,(heading+9)%32,(heading%5)-2)
                        with patch.dict(os.environ,{'OPENCRS_ORDERED_NATIVE':'0'}):
                            a=ref.image(*args,**kw)
                        b=native.image(*args,**kw)
                        self.assertEqual(pygame.image.tobytes(a,'RGBA'),pygame.image.tobytes(b,'RGBA'))
                        self.assertEqual(a.get_bounding_rect(),b.get_bounding_rect())
        self.assertEqual((ref.ordered_fallbacks,native.ordered_fallbacks),(0,0))

if __name__=='__main__':unittest.main()
