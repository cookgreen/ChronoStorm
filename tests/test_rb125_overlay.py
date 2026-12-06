import unittest
from types import SimpleNamespace
import pygame
from game.ui.match_overlay import MatchOverlay
from game.world.match_session import MatchSession

class OverlayTests(unittest.TestCase):
    def setUp(self):
        pygame.init()
        pygame.display.set_mode((800,600))
        self.overlay=MatchOverlay()
        self.session=MatchSession('Soviet',('Allied',))
        self.session.toggle_pause()
        self.size=(800,600)
    def tearDown(self):
        pygame.quit()
    def event(self,typ,pos):
        return self.overlay.event(pygame.event.Event(typ,button=1,pos=pos),self.size,self.session)
    def point(self,action):
        return self.overlay.layout(self.size,self.session)[1][action].center
    def test_release_commits(self):
        pos=self.point('resume')
        self.assertFalse(self.event(pygame.MOUSEBUTTONDOWN,pos))
        self.assertTrue(self.session.paused)
        self.assertTrue(self.event(pygame.MOUSEBUTTONUP,pos))
        self.assertFalse(self.session.paused)
    def test_drag_out_cancels(self):
        self.event(pygame.MOUSEBUTTONDOWN,self.point('surrender'))
        self.assertFalse(self.event(pygame.MOUSEBUTTONUP,self.point('resume')))
        self.assertEqual(self.session.result,'playing')
        self.assertTrue(self.session.paused)
    def test_focus_loss_cancels(self):
        pos=self.point('surrender')
        self.event(pygame.MOUSEBUTTONDOWN,pos)
        self.overlay.event(pygame.event.Event(pygame.WINDOWFOCUSLOST),self.size,self.session)
        self.assertFalse(self.event(pygame.MOUSEBUTTONUP,pos))
        self.assertEqual(self.session.result,'playing')
    def test_eight_house_scoreboard(self):
        session=MatchSession('Soviet',tuple('Allied:'+str(i) for i in range(7)),result='victory')
        panel,buttons=self.overlay.layout(self.size,session)
        self.assertLess(panel.y+119+7*26+20,min(b.y for b in buttons.values()))
        world=SimpleNamespace(units=[],buildings=[])
        economy=SimpleNamespace(houses={})
        self.overlay.draw(pygame.display.get_surface(),session,world,economy)
        self.assertTrue(self.overlay.skin.errors) # labelled fallback assets unavailable in unit test
