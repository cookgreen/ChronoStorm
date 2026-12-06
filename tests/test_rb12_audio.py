import io
import struct
import unittest
import wave
from parsers.audio_bag import AudioBag, decode_ima

def index(entries):
    return struct.pack('<4sII',b'GABA',2,len(entries))+b''.join(
        struct.pack('<16s5I',*entry) for entry in entries)

class AudioBagTests(unittest.TestCase):
    def test_pcm(self):
        raw=struct.pack('<hhh',-300,0,1200)
        bag=AudioBag(index([(b'Example',0,len(raw),22050,6,0)]),raw)
        with wave.open(io.BytesIO(bag.wav('example'))) as f:
            self.assertEqual(f.getparams()[:4],(1,2,22050,3))
            self.assertEqual(f.readframes(3),raw)
        self.assertIsNone(bag.wav('missing'))

    def test_nibble_order(self):
        # Predictor zero, index zero; nibble 7 then 0.
        self.assertEqual(struct.unpack('<hhh',decode_ima(bytes((0,0,0,0,7)),1,8)),(0,11,13))

    def test_partial_mono_block(self):
        data=struct.pack('<hBB',100,0,0)+bytes(4)+struct.pack('<hBB',200,0,0)+bytes(1)
        self.assertEqual(len(decode_ima(data,1,8)),24)

    def test_stereo_interleaving(self):
        data=struct.pack('<hBBhBB',100,0,0,-100,0,0)+bytes(8)
        self.assertEqual(struct.unpack('<18h',decode_ima(data,2,16)),(100,-100)*9)

    def test_reject_bad_index(self):
        with self.assertRaises(ValueError):
            AudioBag(index([(b'Bad',1,9,22050,6,0)]),b'123')
        with self.assertRaises(ValueError):
            AudioBag(index([(b'A',0,2,22050,6,0),(b'a',0,2,22050,6,0)]),b'12')

    def test_reject_bad_ima(self):
        for data in (b'abc',struct.pack('<hBB',0,89,0)):
            with self.assertRaises(ValueError):
                decode_ima(data,1,8)
        with self.assertRaises(ValueError):
            decode_ima(bytes(9),2,16)

    def test_unknown_codec(self):
        bag=AudioBag(index([(b'A',0,2,22050,99,0)]),b'12')
        with self.assertRaises(ValueError):
            bag.wav('a')

if __name__=='__main__':
    unittest.main()
