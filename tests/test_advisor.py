import io
import json
import unittest
from game.world.advisor import summarize, local_advice, request_advice
from game.world.skirmish import SkirmishAI
from game.world.skirmish_state import MatchSettings, snapshot
from test_skirmish_state import make_match


class AdviserTests(unittest.TestCase):
    def setUp(self):
        settings = MatchSettings()
        w,e = make_match(settings)
        self.summary = summarize(snapshot(w,e,SkirmishAI(e,'Computer'),settings))

    def test_local(self):
        self.assertIn('power plant',local_advice(self.summary))
        self.assertEqual(self.summary['sides']['Player']['credits'],2500)
        self.assertNotIn('units',self.summary)

    def test_mock_provider(self):
        class Provider:
            def open(self,request,timeout):
                body = json.loads(request.data)
                assert body['model']=='demo'
                assert 'credits' in body['messages'][1]['content']
                assert timeout==15
                return io.BytesIO(b'{"choices":[{"message":{"content":"Build power."}}]}')
        self.assertEqual(request_advice(self.summary,'https://example.invalid/chat','demo','dummy',Provider()),'Build power.')

    def test_reject_http(self):
        with self.assertRaises(ValueError):
            request_advice(self.summary,'http://example.invalid/chat','demo','dummy')


if __name__=='__main__':
    unittest.main()
