import unittest
import pygame
from tools.benchmark_skirmish import render_frame

class BenchmarkRenderTests(unittest.TestCase):
    def test_render_clears_previous_frame(self):
        surface = pygame.Surface((10, 10))
        class World:
            pos = (1,1)
            def draw(self, target):
                target.set_at(self.pos, (255,0,0))
        w = World()
        render_frame(surface,w)
        self.assertEqual(surface.get_at((1,1))[:3], (255,0,0))
        w.pos = (5,5)
        render_frame(surface,w)
        self.assertEqual(surface.get_at((1,1))[:3], (23,34,28))
        self.assertEqual(surface.get_at((5,5))[:3], (255,0,0))
