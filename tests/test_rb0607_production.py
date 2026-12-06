import unittest
from types import SimpleNamespace as NS
from game.world.economy import House, BuildSpec, Job
from game.world.production import ProductionPolicy, map_credits, native_interval_reference, amount_due
from game.ui.production_sidebar import SidebarModel, entries, slot_index, layout, initialize, refresh
from parsers.ini_parser import IniParser

YARD=BuildSpec('YARD','building',0,1,factory='BuildingType',power=100)
BARR=BuildSpec('BARR','building',0,1,factory='InfantryType')
FACT=BuildSpec('FACT','building',0,1,factory='UnitType')
ITEM=BuildSpec('X','infantry',101,54)
DEF=BuildSpec('DEF','building',54,54)
def b(spec, **kwargs):
    return NS(build_spec=spec,**kwargs)
def house(credits=200,policy=None):
    h=House('Player',credits,country='Americans')
    h.buildings=[b(YARD),b(BARR),b(FACT)]
    h.production_policy=policy or ProductionPolicy(multiple_factory=0)
    return h

class ProductionTests(unittest.TestCase):
    def test_map_money(self):
        self.assertEqual(map_credits('100',999),10000)
        self.assertEqual(map_credits('0',999),0)
        self.assertEqual(map_credits('',999),999)
        self.assertEqual(map_credits('-1',999),999)
    def test_reference_interval(self):
        self.assertEqual([native_interval_reference(x) for x in (0,53,54,108,99999)],[1,1,1,2,255])
    def test_incremental_debit_and_total(self):
        h=house()
        self.assertEqual(h.enqueue(ITEM),'')
        self.assertEqual(h.credits,200)
        job=h.queues['infantry'][0]
        h.update(27,lambda _:False)
        self.assertEqual((job.stage,job.paid,h.credits),(27,50,150))
        h.update(27,lambda _:False)
        self.assertEqual((job.stage,job.paid,h.credits,job.status),(54,101,99,'exit blocked'))
        h.update(1,lambda _:True)
        self.assertFalse(h.queues['infantry']);self.assertEqual(h.credits,99)
    def test_all_price_rounding(self):
        for price in range(250):
            dues=[amount_due(price,s) for s in range(55)]
            self.assertEqual(dues[-1],price)
            self.assertTrue(all(a<=b for a,b in zip(dues,dues[1:])))
    def test_insufficient_and_resume(self):
        h=house(10);h.enqueue(ITEM);j=h.queues['infantry'][0]
        h.update(54,lambda _:False)
        self.assertEqual(j.status,'funds');self.assertGreaterEqual(h.credits,0)
        self.assertEqual(j.stage,5);self.assertEqual(j.paid,9)
        h.credits+=100
        h.update(49,lambda _:False)
        self.assertEqual(j.stage,54);self.assertEqual(h.credits,9)
    def test_pause(self):
        h=house();h.enqueue(ITEM);h.update(10,lambda _:False)
        j=h.queues['infantry'][0];self.assertTrue(h.toggle_pause('infantry'))
        h.update(100,lambda _:False);self.assertEqual(j.stage,10)
        self.assertTrue(h.toggle_pause('infantry'));h.update(1,lambda _:False)
        self.assertEqual(j.stage,11)
    def test_cancel_last_waiting_no_money_creation(self):
        h=house();h.enqueue(ITEM);h.enqueue(ITEM)
        self.assertTrue(h.cancel('infantry'));self.assertEqual(h.credits,200)
        self.assertEqual(len(h.queues['infantry']),1)
    def test_cancel_active_refund_paid_fraction(self):
        h=house(policy=ProductionPolicy(refund=.5,multiple_factory=0))
        h.enqueue(ITEM);h.update(27,lambda _:False)
        h.cancel('infantry');self.assertEqual(h.credits,175)
    def test_fifo_waiting_limit(self):
        h=house(policy=ProductionPolicy(maximum_waiting=1,multiple_factory=0))
        second=BuildSpec('Y','infantry',0,1)
        self.assertEqual(h.enqueue(ITEM),'');self.assertEqual(h.enqueue(second),'')
        self.assertEqual(h.enqueue(second),'Queue full')
        out=[];h.update(54,lambda s:out.append(s.id) or True)
        h.update(1,lambda s:out.append(s.id) or True)
        self.assertEqual(out,['X','Y'])
    def test_building_ready_placement_once(self):
        h=house();h.enqueue(DEF);h.update(54,lambda _:False)
        self.assertEqual(h.ready_building(),DEF)
        self.assertFalse(h.place(lambda _:False));self.assertEqual(h.credits,146)
        self.assertTrue(h.place(lambda _:True));self.assertFalse(h.place(lambda _:True))
    def test_lost_factory_retains_job(self):
        h=house();h.enqueue(ITEM);h.buildings=[b(YARD)];h.update(54,lambda _:True)
        self.assertEqual(h.queues['infantry'][0].status,'no factory')
        self.assertEqual(h.credits,200)
        h.buildings.append(b(BARR));h.update(54,lambda _:True)
        self.assertFalse(h.queues['infantry'])
    def test_under_construction_power_and_factory(self):
        h=house();h.buildings=[b(YARD,is_constructing=True),b(BARR,health=0)]
        self.assertEqual(h.power_output,0);self.assertFalse(h.has_factory('infantry'))
    def test_power_and_factory_multipliers(self):
        h=house(policy=ProductionPolicy(low_min=.5,low_max=.5,multiple_factory=.5))
        h.buildings.extend([b(BARR),b(BuildSpec('LOAD','building',0,1,power=-200))])
        self.assertAlmostEqual(h.production_policy.speed(h,'infantry'),.75)
        h.enqueue(ITEM);h.update(4,lambda _:False)
        self.assertEqual(h.queues['infantry'][0].stage,3)
    def test_rules_and_country_modifiers(self):
        ini=IniParser(data='[General]\nMaximumQueuedObjects=3\nRefundPercent=50%\n[Americans]\nCostUnitsMult=1.5\nBuildTimeUnitsMult=2\nIncomeMult=1.2')
        p=ProductionPolicy.from_rules(ini,'Americans')
        self.assertEqual((p.maximum_waiting,p.refund,p.quote(ITEM),p.income),(3,.5,(152,108),1.2))
        self.assertEqual(p.quote(DEF),(54,54))
    def test_legacy_prepay_and_refund(self):
        h=House('Legacy',200);h.buildings=[b(BARR)]
        h.enqueue(ITEM);self.assertEqual(h.credits,99)
        h.cancel('infantry');self.assertEqual(h.credits,200)
    def test_invalid_dt(self):
        h=house();h.enqueue(ITEM)
        for dt in (float('nan'),float('inf'),-1):h.update(dt,lambda _:False)
        self.assertEqual(h.queues['infantry'][0].stage,0)

class SidebarTests(unittest.TestCase):
    def test_scroll_bounds_and_odd_count(self):
        m=SidebarModel(2); options=list(range(7))
        m.step(99,len(options));self.assertEqual(m.scroll,2)
        self.assertEqual(m.page(options),[4,5,6]);self.assertEqual(slot_index(2,2),6)
        self.assertEqual(m.page([1]),[1]);self.assertEqual(m.scroll,0)
    def test_tab_switch_and_shared_queue(self):
        m=SidebarModel(2);m.scroll=5;m.set_tab('defense')
        self.assertEqual((m.tab,m.scroll,m.queue),('defense',0,'building'))
    def test_categories_and_restrictions(self):
        h=house();r=NS(rules=IniParser(data='[DEF]\nBuildCat=Combat'))
        s=NS(player=h,specs={x.id:x for x in (DEF,YARD,ITEM,BuildSpec('R','vehicle',0,1,owners=('Russians',)))},registry=r,stock_options=True)
        self.assertEqual(entries(s,'defense'),[DEF])
        self.assertEqual(entries(s,'building'),[YARD])
        self.assertEqual(entries(s,'vehicle'),[])
    def test_layout_no_overflow(self):
        for height in range(94,900):
            n=layout(0,height);self.assertLessEqual(94+50*n,height)
    def test_fake_widget_integration(self):
        class Button:
            def __init__(self,name,x,y,w,h,text):
                self.name=name;self.text=text;self.box=(x,y,w,h)
        container=NS(add_child=lambda b:None)
        h=house();state=NS(player=h,specs={'x':ITEM},registry=None,stock_options=True,
            enqueue=lambda identifier:h.enqueue(ITEM) if identifier==ITEM.id else False,cancel=h.cancel,cancel_action=lambda:None)
        ui=NS(game_state=state,production_buttons=[],option_ids=[],cameo=lambda s:None)
        initialize(ui,container,227,559,Button)
        self.assertEqual(len(ui.production_buttons),8)
        ui.tab_buttons[2].on_click()
        ui.production_buttons[0].on_click()
        self.assertEqual(len(h.queues['infantry']),1)
        self.assertEqual(ui.production_buttons[0].queue_count,1)
        ui.control_buttons[0].on_click()
        self.assertTrue(h.queues['infantry'][0].paused)
        ui.control_buttons[1].on_click()
        self.assertFalse(h.queues['infantry'])
