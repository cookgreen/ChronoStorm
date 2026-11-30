"""Exercise the real World, Unit and Pygame renderer without original assets."""
import os
import unittest
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
try:
    import pygame
except ImportError:
    pygame = None

@unittest.skipIf(pygame is None,'Pygame required for integration tests')
class IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((1280,800))

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def setUp(self):
        from game.skirmish_demo import create_match
        from game.world.skirmish import SkirmishAI
        from game.world.skirmish_state import MatchSettings
        self.settings=MatchSettings()
        self.world,self.economy=create_match(self.settings)
        self.ai=SkirmishAI(self.economy,'Computer')

    def tick(self,n,ai=False):
        for _ in range(n):
            self.world.update((0,0),True,.05)
            self.economy.update(.05)
            if ai:
                self.ai.update(.05)

    def test_move_and_render(self):
        unit=self.world.units[0]
        unit.selected=True
        self.assertTrue(self.world.move_selected(self.world.map.grid_to_screen(8,2)))
        self.tick(80)
        self.assertEqual(unit.movement.cell,(8,2))
        surface=pygame.Surface((1280,800))
        self.world.draw(surface)

    def test_build_and_spawn(self):
        self.assertTrue(self.economy.enqueue('POWER'))
        self.tick(70)
        self.assertTrue(self.economy.place((0,2)))
        self.assertTrue(self.economy.enqueue('BARRACKS'))
        self.tick(90)
        self.assertTrue(self.economy.place((2,5)))
        self.assertTrue(self.economy.enqueue('RIFLE'))
        self.tick(50)
        self.assertEqual(sum(u.owner=='Player' for u in self.world.units),4)
        self.assertEqual(self.economy.player.credits,1700)

    def test_checkpoint_real_world(self):
        from game.skirmish_demo import create_match
        from game.world.skirmish import SkirmishAI
        from game.world.skirmish_state import snapshot,restore
        u=self.world.units[0]
        u.selected=True
        self.world.move_selected(self.world.map.grid_to_screen(8,2))
        self.tick(3)
        data=snapshot(self.world,self.economy,self.ai,self.settings)
        w,e,a,s=restore(data,create_match,SkirmishAI)
        self.assertEqual(snapshot(w,e,a,s),data)
        self.world=w
        self.economy=e
        self.ai=a
        self.tick(80)
        self.assertEqual(w.units[0].movement.cell,(8,2))

    def test_destroy_building_and_victory(self):
        from game.world.skirmish import match_result
        self.world.units[:]=[u for u in self.world.units if u.owner=='Player']
        enemy=self.world.buildings[1]
        enemy.health=12
        u=self.world.units[0]
        u.movement.cell=(12,13)
        u.movement.x,u.movement.y=12,13
        u.selected=True
        self.assertTrue(self.world.attack_selected(enemy))
        self.tick(5)
        self.assertNotIn(enemy,self.world.buildings)
        self.assertNotIn((13,13),self.world.blocked_cells())
        self.assertEqual(match_result(self.world,'Player','Computer'),'victory')

    def test_ai_expands_in_real_world(self):
        self.tick(500,ai=True)
        ids={b.build_spec.id for b in self.world.buildings if b.owner=='Computer'}
        self.assertTrue({'POWER','BARRACKS','REFINERY'}<=ids)
        self.assertTrue(self.ai.raid_started)


if __name__=='__main__':
    unittest.main()
