import unittest,os,tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from hashlib import sha256
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
import pygame
from game.ui.retail_skin import RetailSkin,View,nine_slice,signed_crc,fit
from game.retail_frontend import MainMenu,CampaignMenu,OptionsMenu,Mission,discover_missions,checkpoint_reference
from game.map_menu import Lobby,Selection
from game.world.stock_setup import StockSetup

def click(model,rect,release=None):
    model.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,pos=rect.center))
    return model.event(pygame.event.Event(pygame.MOUSEBUTTONUP,button=1,pos=release or rect.center))

def entry(name,reference,max_players=4):
    return SimpleNamespace(name=name,filename='',theater='TEMPERATE',archive='multi.mix',
                           modes=(),reference=reference,max_players=max_players,width=60,height=60)
class FrontendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):pygame.init();pygame.display.set_mode((1120,760))
    @classmethod
    def tearDownClass(cls):pygame.quit()

    def test_menu_disabled_load_and_keyboard(self):
        menu=MainMenu(has_save=False)
        self.assertIsNone(click(menu,menu.BUTTONS[2][2]))
        menu.focus=1
        menu.event(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_DOWN))
        self.assertEqual(menu.event(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_RETURN)),'options')
        self.assertEqual(click(MainMenu(has_save=True),menu.BUTTONS[2][2]),'load')

    def test_click_requires_press_and_release_same_button(self):
        m=MainMenu()
        self.assertIsNone(click(m,m.BUTTONS[0][2],m.BUTTONS[1][2].center))
        m.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,pos=m.BUTTONS[0][2].center))
        m.event(pygame.event.Event(pygame.WINDOWFOCUSLOST))
        self.assertIsNone(m.event(pygame.event.Event(pygame.MOUSEBUTTONUP,button=1,pos=m.BUTTONS[0][2].center)))

    def test_options_change_setup(self):
        o=OptionsMenu(StockSetup(credits=7500))
        o.cycle(0,1);o.cycle(1,1)
        selected=click(o,o.APPLY)
        self.assertEqual((selected.faction,selected.opponents,selected.credits),('Allied',2,7500))
        self.assertEqual(click(o,o.DEMO),'demo')

    def test_campaign_filters_and_invalid_native(self):
        a=Mission('nonexistent.map','Custom','Allied','brief',True,'ok','SNOW')
        b=Mission('other.map','Native','Soviet','',False,'native triggers unsupported','SNOW')
        m=CampaignMenu((b,a),'campaigns')
        self.assertIsNone(m.start())
        click(m,m.FILTERS[1][1])
        self.assertEqual(click(m,m.START),a)
        click(m,m.FILTERS[2][1]);self.assertIsNone(click(m,m.START))

    def test_catalog_malformed_and_disabled(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            (p/'native.map').write_text('[Basic]\nName=Native\n')
            (p/'bad.map').write_text('[ChronoStormScenario]\nEnabled=yes\n')
            (p/'not-map.txt').write_text('ignored')
            missions=discover_missions(p)
            self.assertEqual(len(missions),2)
            self.assertTrue(all(not m.playable for m in missions))
            self.assertIn('Native numeric',next(m.reason for m in missions if m.title=='Native'))

    def test_lobby_named_first_and_launch_constraints(self):
        with patch.object(Lobby,'details',return_value=(None,{0:(0,0),2:(4,4)},'','')):
            m=Lobby([entry('FFFFFFFF','id'),entry('City','city')],'ra2',initial=StockSetup(opponents=7))
            self.assertEqual(m.current.name,'City')
            self.assertEqual(m.launch().setup.opponents,1)
            self.assertEqual(m.launch().reference,'city')
            m.cycle(1,1);self.assertEqual(m.launch().setup.spawn,0)
            m.event(pygame.event.Event(pygame.TEXTINPUT,text='no matches'))
            self.assertIsNone(m.launch())
    def test_lobby_invalid_map_cannot_start(self):
        with patch.object(Lobby,'details',return_value=(None,{},'','broken')):
            m=Lobby([entry('Broken','bad')],'ra2')
            self.assertIsNone(click(m,m.START))
    def test_nine_slice_corners(self):
        im=pygame.Surface((12,12));im.fill((9,9,9))
        im.set_at((0,0),(255,0,0));im.set_at((11,11),(0,255,0))
        result=nine_slice(im,(60,32))
        self.assertEqual(result.get_size(),(60,32))
        self.assertEqual(result.get_at((0,0))[:3],(255,0,0))
        self.assertEqual(result.get_at((59,31))[:3],(0,255,0))
    def test_resize_mapping(self):
        view=View('test');view.screen=pygame.Surface((1600,760))
        self.assertEqual(view.point((800,380)),(560,380))
        self.assertEqual(view.point((10,10)),(-1,-1))
    def test_fallback_explicit(self):
        skin=RetailSkin(None)
        self.assertFalse(skin.provenance)
        self.assertTrue(skin.errors)
        MainMenu().draw(pygame.Surface((1120,760)),skin)
        self.assertEqual(signed_crc('FFFFFFFF'),-1)
    def test_checkpoint_exact_map_hash(self):
        assets=SimpleNamespace(read_map_reference=lambda ref:ref.encode())
        rows=[entry('Map','a'),entry('Map','b')]
        ident=dict(stock_skirmish=True,map_sha256=sha256(b'b').hexdigest())
        self.assertEqual(checkpoint_reference(ident,assets,rows,[]),'b')
        ident['map_sha256']=sha256(b'unknown').hexdigest()
        with self.assertRaises(ValueError):checkpoint_reference(ident,assets,rows,[])
    def test_cjk_font_selection(self):
        skin=RetailSkin(None)
        if skin.cjk_path:
            f=skin.font(18,'城市突击战')
            self.assertTrue(all(metric is not None for metric in f.metrics('城市突击战')))
        skin.text(pygame.Surface((320,60)),'城市突击战',(0,0),18)
    def test_fit_preserves_alpha(self):
        im=pygame.Surface((2,2),pygame.SRCALPHA);im.set_at((1,1),(255,0,0,255))
        scaled=fit(im,pygame.Rect(0,0,8,8))
        self.assertEqual(scaled.get_at((0,0)).a,0)
        self.assertEqual(scaled.get_size(),(8,8))
if __name__=='__main__':unittest.main()
