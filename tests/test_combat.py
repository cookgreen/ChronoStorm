import unittest
from types import SimpleNamespace
from game.world.combat import (WeaponRegistry, Warhead, Projectile, Weapon,
    demo_weapon, damage_for, hostile, combat_step)
from parsers.ini_parser import IniParser


class Actor:
    def __init__(self, owner, x=0, y=0, health=100, weapons=None, armor='none'):
        self.owner = owner
        self.grid_x, self.grid_y = x, y
        self.health = health
        self.armor = armor
        self.weapons = [demo_weapon()] if weapons is None else weapons
        self.cooldown = 0.0
        self.attack_target = None
        self.movement = SimpleNamespace(path=[])
        self.fire_sequence = None
        self.fire_time = 0
        self.faced = None

    def face_target(self, target):
        self.faced = target


class CombatTests(unittest.TestCase):
    def test_registry(self):
        rules = IniParser(data="""[Rifle]
Damage=20
Range=4.5
ROF=30
Warhead=Bullet
Projectile=Invisible
[Bullet]
Verses=100%,50%,0%
[Invisible]
AG=yes
AA=no
Invisible=yes
""")
        r = WeaponRegistry(rules,[SimpleNamespace(primary='Rifle',secondary='Missing')])
        w = r.get('rifle')
        self.assertEqual((w.damage,w.range,w.cooldown),(20,4.5,2))
        self.assertTrue(w.projectile.invisible)
        self.assertEqual(damage_for(w,'flak'),10)
        self.assertEqual(damage_for(w,'plate'),0)
        self.assertIsNone(r.get('missing'))

    def test_hostility(self):
        a,b = Actor('A'),Actor('B')
        self.assertTrue(hostile(a,b))
        self.assertFalse(hostile(a,Actor('a')))
        self.assertFalse(hostile(a,Actor('Neutral')))
        self.assertFalse(hostile(a,b,{('b','a')}))

    def test_auto_fire(self):
        a,b = Actor('A'),Actor('B',3,weapons=[])
        shots = combat_step([a,b],.1)
        self.assertEqual(len(shots),1)
        self.assertEqual(b.health,88)
        self.assertIs(a.faced,b)

    def test_cooldown(self):
        a,b = Actor('A'),Actor('B',3,weapons=[])
        combat_step([a,b],0)
        self.assertFalse(combat_step([a,b],.3))
        self.assertEqual(len(combat_step([a,b],.3)),1)

    def test_out_of_range(self):
        a,b = Actor('A'),Actor('B',5,weapons=[])
        a.attack_target = b
        self.assertFalse(combat_step([a,b],.1))
        self.assertEqual(b.health,100)

    def test_minimum_range(self):
        w = Weapon('W',10,4,1,Warhead('H'),Projectile('P'),2)
        a,b = Actor('A',weapons=[w]),Actor('B',1,weapons=[])
        self.assertFalse(combat_step([a,b],.1))

    def test_mutual_kills(self):
        a,b = Actor('A',health=12),Actor('B',1,health=12)
        self.assertEqual(len(combat_step([a,b],.1)),2)
        self.assertEqual((a.health,b.health),(0,0))

    def test_no_fire_while_moving(self):
        a,b = Actor('A'),Actor('B',1,weapons=[])
        a.movement.path = [(1,0)]
        self.assertFalse(combat_step([a,b],.1))

    def test_clear_dead_target(self):
        a,b = Actor('A'),Actor('B',1,health=0)
        a.attack_target = b
        self.assertFalse(combat_step([a,b],.1))
        self.assertIsNone(a.attack_target)

    def test_secondary_when_primary_ineffective(self):
        immune = Weapon('W',30,4,1,Warhead('H',(0,)*11),Projectile('P'))
        a,b = Actor('A',weapons=[immune,demo_weapon()]),Actor('B',1,weapons=[])
        self.assertEqual(combat_step([a,b],.1)[0].damage,12)

    def test_no_allied_fire(self):
        a,b = Actor('A'),Actor('B',1)
        self.assertFalse(combat_step([a,b],.1,{('a','b')}))

    def test_air_only_weapon(self):
        w = Weapon('AA',30,4,1,Warhead('H'),Projectile('P',ground=False,air=True))
        a,b = Actor('A',weapons=[w]),Actor('B',1,weapons=[])
        self.assertFalse(combat_step([a,b],.1))


if __name__ == '__main__':
    unittest.main()
