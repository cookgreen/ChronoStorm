"""Pause and debrief overlay for original-resource skirmishes."""
import pygame
from game.world.stock_setup import owner_color


LABELS = {
    'resume': 'Resume  [Esc / P]',
    'surrender': 'Surrender  [S]',
    'rematch': 'Rematch  [R]',
    'lobby': 'Map lobby  [L]',
    'quit': 'Exit game  [Q]',
}
KEYS = {
    pygame.K_ESCAPE: 'resume', pygame.K_p: 'resume',
    pygame.K_s: 'surrender', pygame.K_r: 'rematch',
    pygame.K_l: 'lobby', pygame.K_q: 'quit',
}


class MatchOverlay:
    def __init__(self):
        self.title = pygame.font.SysFont('arial', 28, bold=True)
        self.font = pygame.font.SysFont('arial', 18)
        self.small = pygame.font.SysFont('arial', 15)

    def layout(self, size, session):
        width, height = size
        choices = session.choices()
        rows = len(session.opponents) + 1 if session.result != 'playing' else 0
        panel_w = min(620, width - 20)
        panel_h = min(height - 20, 158 + rows * 25)
        panel = pygame.Rect(0, 0, panel_w, panel_h)
        panel.center = (width // 2, height // 2)
        count = len(choices)
        buttons = {}
        for i, action in enumerate(choices):
            left = panel.left + 12 + i * (panel.width - 24) // count
            right = panel.left + 12 + (i + 1) * (panel.width - 24) // count
            buttons[action] = pygame.Rect(left, panel.bottom - 48, right-left-5, 36)
        return panel, buttons

    def event(self, event, size, session):
        if event.type == pygame.KEYDOWN:
            action = KEYS.get(event.key)
            if action:
                return session.choose(action)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            _, buttons = self.layout(size, session)
            for action, rect in buttons.items():
                if rect.collidepoint(event.pos):
                    return session.choose(action)
        return False

    @staticmethod
    def text(surface, font, value, position, color=(230, 237, 240)):
        surface.blit(font.render(value, True, color), position)

    def draw(self, surface, session, world, economy):
        panel, buttons = self.layout(surface.get_size(), session)
        shade = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 155))
        surface.blit(shade, (0, 0))
        pygame.draw.rect(surface, (27, 38, 45), panel, border_radius=7)
        pygame.draw.rect(surface, (102, 135, 140), panel, 1, border_radius=7)
        title = 'PAUSED' if session.paused else session.result.upper()
        self.text(surface, self.title, title, (panel.x+16, panel.y+12))
        seconds = int(session.elapsed)
        self.text(surface, self.font, f'Battle time  {seconds//60:02}:{seconds%60:02}',
                  (panel.x+16, panel.y+49))
        if session.result != 'playing':
            self.text(surface, self.small, 'HOUSE                 UNITS       BUILDINGS       CREDITS',
                      (panel.x+16, panel.y+77), (155, 190, 195))
            for i, (owner, units, buildings, credits) in enumerate(session.scoreboard(world,economy)):
                y = panel.y+98+i*25
                self.text(surface,self.small,owner,(panel.x+16,y),owner_color(owner) or (215,215,215))
                for x,value in ((.36,units),(.56,buildings),(.79,credits)):
                    self.text(surface,self.small,str(value),(panel.x+int(panel.w*x),y))
        for action, rect in buttons.items():
            pygame.draw.rect(surface, (62, 100, 107) if action=='resume' or action=='rematch' else (47, 63, 71),
                             rect, border_radius=4)
            label = self.small.render(LABELS[action], True, (235,240,240))
            if label.get_width()>rect.width-4:
                label=pygame.transform.smoothscale(label,(max(1,rect.width-4),label.get_height()))
            surface.blit(label, label.get_rect(center=rect.center))
