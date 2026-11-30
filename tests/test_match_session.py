import unittest
from types import SimpleNamespace
from game.world.match_session import MatchSession
from game.world.stock_setup import StockSetup
from main import run_stock_session


def entity(owner,health=100):
    return SimpleNamespace(owner=owner,health=health)


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.world = SimpleNamespace(units=[entity('Soviet'),entity('Allied'),entity('Allied:2')],buildings=[])
        self.session = MatchSession('Soviet',('Allied','Allied:2'))

    def test_pause_freezes_clock_and_elimination(self):
        self.session.advance(self.world,1)
        self.session.toggle_pause()
        self.world.units[0].health=0
        self.session.advance(self.world,5)
        self.assertEqual(self.session.elapsed,1)
        self.assertEqual(self.session.result,'playing')
        self.assertTrue(self.session.choose('resume'))
        self.assertEqual(self.session.advance(self.world,1),'defeat')

    def test_victory_requires_all_opponents_eliminated(self):
        self.world.units[1].health=0
        self.assertEqual(self.session.advance(self.world,1),'playing')
        self.world.units[2].health=0
        self.assertEqual(self.session.advance(self.world,1),'victory')
        self.assertFalse(self.session.choose('resume'))
        self.session.advance(self.world,4)
        self.assertEqual(self.session.elapsed,2)
        self.assertTrue(self.session.choose('rematch'))
        self.assertEqual(self.session.exit_action,'rematch')

    def test_surrender_only_from_pause(self):
        self.assertFalse(self.session.choose('surrender'))
        self.session.toggle_pause()
        self.assertTrue(self.session.choose('surrender'))
        self.assertEqual(self.session.result,'defeat')
        self.assertFalse(self.session.active)

    def test_scoreboard_counts_live_entities_only(self):
        self.world.units[1].health=0
        self.world.buildings=[entity('Soviet')]
        economy=SimpleNamespace(houses={'soviet':SimpleNamespace(credits=1200)})
        self.assertEqual(self.session.scoreboard(self.world,economy),
                         (('Soviet',1,1,1200),('Allied',0,0,0),('Allied:2',1,0,0)))


class SessionLoopTests(unittest.TestCase):
    def test_rematch_and_lobby_reuse_or_replace_settings(self):
        initial=StockSetup()
        next_setup=StockSetup('Allied',credits=5000)
        args=SimpleNamespace(map_path='first',edition='ra2',assets='unused',stock_skirmish=True,music=None)
        actions=iter(('rematch','lobby','quit'))
        launches=[];closed=[]
        def factory(**kwargs):
            launches.append(kwargs)
            return SimpleNamespace(run=lambda:next(actions),close=lambda:closed.append(True))
        run_stock_session(args,initial,factory,lambda a,s:SimpleNamespace(reference='second',setup=next_setup))
        self.assertEqual([x['map_path'] for x in launches],['first','first','second'])
        self.assertEqual([x['setup'] for x in launches],[initial,initial,next_setup])
        self.assertEqual(len(closed),3)

    def test_cleanup_on_exception(self):
        args=SimpleNamespace(map_path=None,edition='ra2',assets='unused',stock_skirmish=True,music=None)
        closed=[]
        def run():
            raise RuntimeError('battle failed')
        with self.assertRaises(RuntimeError):
            run_stock_session(args,StockSetup(),lambda **kw:SimpleNamespace(run=run,close=lambda:closed.append(True)))
        self.assertEqual(closed,[True])
