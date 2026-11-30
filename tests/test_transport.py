import unittest
from collections import deque
from types import SimpleNamespace

from game.world.economy import BuildSpec, House
from game.world.transport import Transport


class FakeMap:
    cols = 20
    rows = 20

    def contains(self, cell):
        return 0 <= cell[0] < self.cols and 0 <= cell[1] < self.rows

    def can_reach_static(self, unit, start, goal):
        return True


class FakeUnit:
    def __init__(self, cell=(0, 0), cargo=0):
        self.kind = 'HARVESTER'
        self.health = 100
        self.owner = 'Player'
        self.cargo = cargo
        self.harvest_time = 0.0
        self.dock_time = 0.0
        self.docking = False
        self.transport_retry = 0.0
        self.wait_time = 0.0
        self.goal = None
        self.movement = SimpleNamespace(
            cell=cell, x=float(cell[0]), y=float(cell[1]),
            path=deque(), footprint=(1, 1)
        )
        self.requested = []

    def move_to(self, goal, map_system, blocked):
        self.requested.append(goal)
        self.goal = goal
        return True

    def stop(self):
        self.movement.path.clear()
        self.goal = None


class FakeWorld:
    def __init__(self, unit):
        self.units = [unit]
        self.map = FakeMap()

    def blocked_cells(self, unit=None):
        return set()

    def occupied_by_others(self, unit):
        return set()


class FakeEconomy:
    def __init__(self, unit, ore=None):
        self.world = FakeWorld(unit)
        self.ore = dict(ore or {})
        self.house_state = House('Player', credits=0)
        refinery = SimpleNamespace(
            build_spec=BuildSpec('REF', 'building', 500, 1, (2, 2), refinery=True),
            grid_x=5, grid_y=5, health=100
        )
        self.house_state.buildings.append(refinery)

    def house(self, owner):
        return self.house_state


class TransportTests(unittest.TestCase):
    def test_unreserved_refinery_dock_is_a_valid_destination(self):
        unit = FakeUnit(cargo=200)
        economy = FakeEconomy(unit)
        transport = Transport(economy)
        transport.update(.1)
        self.assertTrue(unit.requested)
        dock = unit.requested[0]
        self.assertIs(transport.reservations[dock], unit)

    def test_harvester_unloads_at_its_reserved_dock(self):
        unit = FakeUnit(cell=(6, 5), cargo=100)
        economy = FakeEconomy(unit)
        transport = Transport(economy)
        transport.reservations[(6, 5)] = unit
        transport.update(.5)
        self.assertEqual(unit.cargo, 0)
        self.assertEqual(economy.house_state.credits, 100)
        self.assertFalse(unit.docking)

    def test_harvester_mines_when_standing_on_ore(self):
        unit = FakeUnit(cell=(2, 2))
        economy = FakeEconomy(unit, {(2, 2): 75})
        transport = Transport(economy)
        transport.ore_reservations[(2, 2)] = unit
        transport.update(.5)
        self.assertEqual(unit.cargo, 50)
        self.assertEqual(economy.ore[(2, 2)], 25)


if __name__ == '__main__':
    unittest.main()
