import unittest
from types import SimpleNamespace
from unittest.mock import patch
import pygame
from game.entities.building_factory import BuildingFactory,catalog
from game.entities.type_registry import TypeRegistry
from parsers.ini_parser import IniParser


class BuildingArtLookupTests(unittest.TestCase):
    def setUp(self):
        rules=IniParser(data='[BuildingTypes]\n0=CASIN01W\n1=YARD\n[CASIN01W]\nStrength=5\nInsignificant=yes\nSelectable=no\n[YARD]\nStrength=1000')
        art=IniParser(data='[CASIN01W]\nNewTheater=yes\nFoundation=1x1\n[YARD]\nTheater=yes')
        self.registry=TypeRegistry(rules,art)
        self.files={}
        self.assets=SimpleNamespace(get_file=lambda n:self.files.get(n))
        self.factory=BuildingFactory(self.registry,self.assets,[(i,i,i) for i in range(256)],
                                     catalog(self.registry),strict=True,theater='URBAN')
        self.visible=pygame.Surface((8,8),pygame.SRCALPHA)
        self.visible.fill((90,90,90,255))
        self.empty=pygame.Surface((8,8),pygame.SRCALPHA)

    def test_newtheater_precedes_generic(self):
        names=self.factory._sprite_names('CASIN01W')
        self.assertEqual(names[:2],('cusin01w.shp','cgsin01w.shp'))
        self.assertIn('casin01w.urb',names)

    def test_theater_suffix_first(self):
        self.assertEqual(self.factory._sprite_names('YARD')[0],'yard.urb')
        self.files['yard.urb']=b'fixture'
        with patch('game.entities.building_factory.ShpParser',return_value=SimpleNamespace(frames=[self.visible])):
            self.assertIs(self.factory.create('YARD',0,0,'Soviet').current_image(),self.visible)

    def test_explicit_newtheater_preserves_priority(self):
        names=self.factory._sprite_names('YARD', {'theater':'yes','newtheater':'yes'})
        self.assertEqual(names[:3],('yurd.shp','ygrd.shp','yard.urb'))

    def test_neutral_prop_can_reuse_exact_other_theater_art(self):
        self.files['ctsin01w.shp']=b'fixture'
        with patch('game.entities.building_factory.ShpParser',return_value=SimpleNamespace(frames=[self.visible])):
            b=self.factory.create('CASIN01W',0,0,'Neutral')
        self.assertIs(b.current_image(),self.visible)
        self.assertEqual(b.build_spec.id,'CASIN01W')

    def test_neutral_prop_empty_first_frame_is_distinguished(self):
        self.files['cusin01w.shp']=b'fixture'
        with patch('game.entities.building_factory.ShpParser',return_value=SimpleNamespace(frames=[self.empty,self.visible])):
            b=self.factory.create('CASIN01W',0,0,'Neutral')
        self.assertIs(b.current_image(),self.visible)

    def test_missing_art_still_fails(self):
        with self.assertRaisesRegex(FileNotFoundError,r'cusin01w.shp: missing'):
            self.factory.create('CASIN01W',0,0,'Neutral')

    def test_empty_playable_building_does_not_become_damaged_frame(self):
        self.files['yard.urb']=b'fixture'
        with patch('game.entities.building_factory.ShpParser',return_value=SimpleNamespace(frames=[self.empty,self.visible])):
            with self.assertRaisesRegex(ValueError,'first frame transparent'):
                self.factory.create('YARD',0,0,'Soviet')


if __name__=='__main__': unittest.main()
