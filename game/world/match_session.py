"""Original-resource skirmish lifecycle, independent of the Pygame UI."""
from dataclasses import dataclass
from game.world.stock_setup import elimination


@dataclass
class MatchSession:
    player: str
    opponents: tuple
    elapsed: float = 0.0
    result: str = 'playing'
    paused: bool = False
    exit_action: str | None = None

    @property
    def active(self):
        return self.result == 'playing' and not self.paused and self.exit_action is None

    def toggle_pause(self):
        if self.result == 'playing' and self.exit_action is None:
            self.paused = not self.paused

    def advance(self, world, dt):
        if self.active:
            self.elapsed += max(0.0, dt)
            self.result = elimination(world, self.player, self.opponents)
        return self.result

    def choices(self):
        if self.exit_action is not None:
            return ()
        if self.result != 'playing':
            return ('rematch', 'lobby', 'quit')
        if self.paused:
            return ('resume', 'surrender', 'lobby', 'quit')
        return ()

    def choose(self, action):
        if action not in self.choices():
            return False
        if action == 'resume':
            self.paused = False
        elif action == 'surrender':
            self.result = 'defeat'
            self.paused = False
        else:
            self.exit_action = action
        return True

    def scoreboard(self, world, economy):
        rows = []
        for owner in (self.player,) + self.opponents:
            key = owner.casefold()
            units = sum(u.owner.casefold() == key and u.health > 0 for u in world.units)
            buildings = sum(b.owner.casefold() == key and b.health > 0 for b in world.buildings)
            house = economy.houses.get(key)
            rows.append((owner, units, buildings, house.credits if house else 0))
        return tuple(rows)
