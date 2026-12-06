import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from game.world.economy import BuildSpec, House, Job
from game.world.production import ProductionPolicy, advance
from game.world.retail_checkpoint import (encode_job,decode_job,encode_campaign,
    decode_campaign,load,number,integer,boolean,VERSION)
from test_rb10_campaign import session

class PaymentTests(unittest.TestCase):
    def setUp(self):
        self.spec=BuildSpec('E2','infantry',101,5)
        self.policy=ProductionPolicy()
        self.house=House('Player',credits=200,production_policy=self.policy)
        factory=BuildSpec('FACTORY','building',1,1,factory='InfantryType')
        self.house.buildings=[SimpleNamespace(build_spec=factory,health=100)]
        self.job=Job(self.spec,stage=0,price=101,production_duration=5)
        advance(self.job,self.house,2.5)

    def test_exact_payment_and_resume(self):
        restored=decode_job(json.loads(json.dumps(encode_job(self.job))),self.spec,self.policy)
        other=House('Player',credits=self.house.credits,production_policy=self.policy,
                    buildings=self.house.buildings)
        advance(self.job,self.house,2.5);advance(restored,other,2.5)
        self.assertEqual(encode_job(restored),encode_job(self.job))
        self.assertEqual(self.house.credits,other.credits)
        self.assertEqual(other.credits,99)

    def test_paused_job(self):
        self.job.paused=True;self.job.status='paused'
        j=decode_job(encode_job(self.job),self.spec,self.policy)
        before=encode_job(j);advance(j,self.house,3)
        self.assertEqual(before,encode_job(j))

    def test_corrupt_payment_stage_and_quote(self):
        for field,value in [('paid',0),('stage',54),('duration',1),('price',102),('elapsed',float('nan'))]:
            row=encode_job(self.job);row[field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):
                decode_job(row,self.spec,self.policy)

    def test_legacy_job(self):
        j=Job(self.spec,2)
        self.assertEqual(encode_job(decode_job(encode_job(j),self.spec,None)),encode_job(j))
        with self.assertRaises(ValueError):
            decode_job(encode_job(j),self.spec,self.policy)

class MissionTests(unittest.TestCase):
    def test_once_not_replayed(self):
        args=('a=once\nb=once','a=always\nb=variable,0,1','a=set,0,1\nb=win')
        a,w,e=session(*args)
        a.advance(w,.1)
        b,w2,e2=session(*args);b.elapsed=a.elapsed
        decode_campaign(b,json.loads(json.dumps(encode_campaign(a))))
        self.assertEqual(encode_campaign(a),encode_campaign(b))
        self.assertEqual(b.advance(w2,.1),'victory')
        self.assertEqual([k for _,k in b.log],['a','b'])

    def test_edge_latch_survives_checkpoint(self):
        args=('a=edge','a=celltag,Player,tag1','a=message,entered')
        a,w,e=session(*args);w.units[0].movement.cell=(1,1);a.advance(w,1)
        b,w2,e2=session(*args);b.elapsed=a.elapsed;w2.units[0].movement.cell=(1,1)
        decode_campaign(b,encode_campaign(a));b.advance(w2,1)
        self.assertEqual(len(b.log),1)
        w2.units[0].movement.cell=(0,0);b.advance(w2,1)
        w2.units[0].movement.cell=(1,1);b.advance(w2,1)
        self.assertEqual(len(b.log),2)

    def test_bad_state_leaves_session_unchanged(self):
        a,w,e=session('a=once','a=always','a=win')
        original=encode_campaign(a)
        invalid=encode_campaign(a);invalid['enabled']['a']=1
        with self.assertRaises(ValueError):decode_campaign(a,invalid)
        self.assertEqual(original,encode_campaign(a))

    def test_unknown_trigger_and_future_log(self):
        a,w,e=session('a=once','a=always','a=win')
        for key,val in [('fired',['unknown']),('log',[(100,'a')])]:
            row=encode_campaign(a);row[key]=val
            with self.assertRaises(ValueError):decode_campaign(a,row)

class InputTests(unittest.TestCase):
    def test_format_version_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'save.json'
            for version in (False,True,0,3):
                p.write_text(json.dumps({'format':'chronostorm-retail','version':version}))
                with self.assertRaises(ValueError):load(p)
            p.write_text(json.dumps({'format':'chronostorm-retail','version':VERSION}))
            self.assertEqual(load(p)['version'],VERSION)
            p.write_text(json.dumps({'format':'chronostorm-retail','version':1}))
            self.assertEqual(load(p)['version'],1)

    def test_nonfinite_and_bool_rejected(self):
        for bad in (float('nan'),float('inf'),True,'1',None):
            with self.assertRaises(ValueError):number(bad)
            with self.assertRaises(ValueError):integer(bad)
        with self.assertRaises(ValueError):boolean(1)

class VoiceCommandTests(unittest.TestCase):
    def test_attack_and_move_choose_original_rules_events(self):
        from engine.stock_audio import command_voice_event
        from parsers.ini_parser import IniParser
        rules=IniParser(data='[E2]\nVoiceMove=ConscriptMove\nVoiceAttack=ConscriptAttack\n')
        enemy=object()
        u=SimpleNamespace(selected=True,unit_type=SimpleNamespace(id='E2'),attack_target=enemy)
        w=SimpleNamespace(units=[u],controllable=lambda v:True)
        self.assertEqual(command_voice_event(w,rules,enemy),'ConscriptAttack')
        self.assertEqual(command_voice_event(w,rules),'ConscriptMove')
        w.controllable=lambda v:False
        self.assertEqual(command_voice_event(w,rules,enemy),'')

    def test_missing_attack_voice_falls_back_but_none_is_respected(self):
        from engine.stock_audio import command_voice_event
        from parsers.ini_parser import IniParser
        enemy=object()
        u=SimpleNamespace(selected=True,unit_type=SimpleNamespace(id='E2'),attack_target=enemy)
        w=SimpleNamespace(units=[u],controllable=lambda v:True)
        self.assertEqual(command_voice_event(w,IniParser(data='[E2]\nVoiceMove=Move'),enemy),'Move')
        self.assertEqual(command_voice_event(w,IniParser(data='[E2]\nVoiceMove=Move\nVoiceAttack=none'),enemy),'none')

if __name__=='__main__':unittest.main()
