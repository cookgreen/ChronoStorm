"""Check that the real-resource acceptance entry fails closed without game files."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from tools.accept_real_assets import require

class GateTests(unittest.TestCase):
    def test_missing_required_resource(self):
        class Empty:
            def get_file(self,name):
                return None
        with self.assertRaises(FileNotFoundError):
            require(Empty(),'cons.shp')

    def test_no_assets_no_screenshot(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root)
            assets=root/'empty'
            assets.mkdir()
            output=root/'report'
            output.mkdir()
            (output/'stock-probe.png').write_bytes(b'stale')
            result=subprocess.run([sys.executable,'-m','tools.accept_real_assets',
                '--assets',str(assets),'--map',str(root/'missing.mpr'),
                '--output',str(output)],capture_output=True,text=True,timeout=20)
            self.assertEqual(result.returncode,1,result.stderr)
            report=json.loads((output/'report.json').read_text(encoding='utf-8'))
            self.assertEqual(report['status'],'failed')
            self.assertIn('ra2.mix',report['error'].lower())
            self.assertFalse((output/'stock-probe.png').exists())

if __name__=='__main__':
    unittest.main()
