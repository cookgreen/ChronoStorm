"""Retail checkpoint continuation with active economy and combat."""
import argparse
import json
from pathlib import Path
from engine.core import EngineCore
from game.world.stock_setup import StockSetup
from game.world.stock_scenario import StockAI
from game.world.retail_checkpoint import save_engine,load,restore,snapshot

def comparable(engine):
    row=json.loads(json.dumps(snapshot(engine),allow_nan=False))
    row.pop('message',None)
    return row

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',required=True);p.add_argument('--output',required=True)
    args=p.parse_args()
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    file=out/'advanced_save.json'
    def start():
        e=EngineCore(map_path='mix:multi.mix:97D325A0',asset_dir=args.assets,
                     stock_skirmish=True,setup=StockSetup(credits=10000))
        e.ai.append(StockAI(e.game_state,e.game_world.player_owner,5))
        return e
    def tick(e): e.update(.1,(0,0),True)
    e=start()
    try:
        for i in range(2400):
            tick(e)
            units=e.game_world.units
            moving=sum(bool(u.movement.path) for u in units)
            cargo=sum(u.cargo for u in units)
            targets=sum(u.attack_target is not None for u in units)
            queues=sum(len(q) for h in e.game_state.houses.values() for q in h.queues.values())
            if i>=500 and cargo and moving and targets and queues:
                break
        assert cargo and moving and targets and queues,(cargo,moving,targets,queues)
        save_engine(file,e)
        data=load(file);before=comparable(e)
        for _ in range(200): tick(e)
        expected=comparable(e)
    finally: e.close()
    e=start()
    try:
        restore(e,data)
        actual=comparable(e)
        assert actual==before,[(k,actual[k]==before[k]) for k in actual if actual[k]!=before[k]]
        for _ in range(200): tick(e)
        actual=comparable(e)
        if actual!=expected:
            (out/'advanced_expected.json').write_text(json.dumps(expected,indent=2))
            (out/'advanced_actual.json').write_text(json.dumps(actual,indent=2))
            raise AssertionError([k for k in actual if actual[k]!=expected[k]])
        from engine.stock_audio import command_voice_event
        unit=next(u for u in e.game_world.units if u.unit_type.id=='E2' and u.owner==e.game_world.player_owner)
        enemy=next(u for u in e.game_world.units if u.owner in e.opponents)
        for u in e.game_world.units:u.selected=False
        unit.selected=True;unit.attack_target=enemy
        cue=command_voice_event(e.game_world,e.type_registry.rules,enemy)
        assert cue==e.type_registry.rules.get_string('E2','VoiceAttack') and e.audio.play(cue),cue
        result=dict(attack_voice=cue,attack_voice_mixer=True,saved_at=data['match']['elapsed'],moving_units=moving,cargo=cargo,
                    attack_targets=targets,queued_jobs=queues,continued_steps=200,match=True)
        (out/'advanced_checkpoint_report.json').write_text(json.dumps(result,indent=2))
        print('RB121_ADVANCED',json.dumps(result))
    finally:e.close()

if __name__=='__main__':main()
