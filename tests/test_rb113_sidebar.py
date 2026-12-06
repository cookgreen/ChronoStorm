import unittest
from types import SimpleNamespace as NS
from game.ui.production_sidebar import entries
from game.world.economy import House, BuildSpec
from game.world.production import ProductionPolicy

class RetailCatalogTests(unittest.TestCase):
    def setUp(self):
        self.house=House('Soviet',1000,'Russians',production_policy=ProductionPolicy())
        self.yard=BuildSpec('NACNST','building',0,1,factory='BuildingType',tech_level=-1)
        self.other=BuildSpec('GACNST','building',0,1,factory='BuildingType',tech_level=-1)
        self.own=BuildSpec('NAPOWR','building',500,2,prerequisites=('NACNST',),owners=('Russians','Americans'))
        self.enemy=BuildSpec('GAPOWR','building',500,2,prerequisites=('GACNST',),owners=('Russians','Americans'))
        self.soldier=BuildSpec('E2','infantry',100,1,prerequisites=('NAHAND',))
        self.state=NS(player=self.house,stock_options=True,registry=None,specs={s.id:s for s in (self.yard,self.other,self.own,self.enemy,self.soldier)})
        self.house.buildings=[NS(build_spec=self.yard,health=100)]
    def test_prerequisite_gates_shared_owner_structures(self):
        self.assertEqual(entries(self.state,'building'),[self.own])
    def test_capture_unlocks_other_faction(self):
        self.house.buildings.append(NS(build_spec=self.other,health=100))
        self.assertEqual(entries(self.state,'building'),[self.own,self.enemy])
    def test_unavailable_factory_hides_infantry(self):
        self.assertEqual(entries(self.state,'infantry'),[])
    def test_queued_job_survives_factory_loss(self):
        self.assertEqual(self.house.enqueue(self.own),'')
        self.house.buildings.clear()
        self.assertEqual(entries(self.state,'building'),[self.own])
    def test_insufficient_cash_does_not_hide_available_item(self):
        self.house.credits=0
        self.assertEqual(entries(self.state,'building'),[self.own])

class CrateVisualTests(unittest.TestCase):
    def fixture(self,identifier,raw,frames,crate=True):
        from game.world.stock_art import StockArt
        from parsers.ini_parser import IniParser
        rules=IniParser(data=f'[OverlayTypes]\n1={identifier}\n[{identifier}]\nCrate={"yes" if crate else "no"}')
        stock=StockArt(None,NS(rules=rules,art=NS(section=lambda _:{})),[],'tem')
        stock.sprite=lambda _:frames
        data=NS(overlays={(1,2):0},overlay_frames={(1,2):raw},terrain_objects={},tiles={},normalize=lambda x,y:(x,y))
        world=NS(static_art=[])
        ore,missing=stock.attach(world,data)
        return ore,missing,world,data
    def test_retail_crates_preserve_raw_data(self):
        for name,raw in [('CRATE',255),('WCRATE',10)]:
            ore,missing,w,data=self.fixture(name,raw,[object()])
            self.assertFalse(missing);self.assertFalse(ore)
            self.assertEqual(len(w.static_art),1)
            self.assertEqual(data.overlay_frames[(1,2)],raw)
    def test_other_overlay_out_of_range_remains_error(self):
        self.assertTrue(self.fixture('OTHER',255,[object()])[1])
        self.assertTrue(self.fixture('CRATE',255,[object(),object()])[1])
        self.assertTrue(self.fixture('CRATE',255,[object()],False)[1])
