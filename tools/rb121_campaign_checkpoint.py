"""Run an opted-in mission on a user-owned map, save and resume its triggers."""
import argparse
import json
import tempfile
from pathlib import Path
from engine.asset_manager import AssetManager
from engine.resource_layout import mount_install
from engine.core import EngineCore
from game.world.stock_setup import StockSetup
from game.world.retail_checkpoint import save_engine,load,restore,encode_campaign

SCRIPT = b"""
[Basic]
Player=Player
[ChronoStormScenario]
Enabled=yes
[VariableNames]
0=RB121Ready,0
1=RB121Finished,0
[ChronoStormTriggers]
rb121start=once
rb121finish=once
[ChronoStormEvents]
rb121start=elapsed,1
rb121finish=elapsed,3|variable,0,1
[ChronoStormActions]
rb121start=set,0,1|message,Ready
rb121finish=set,1,1|win
"""

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',required=True);p.add_argument('--output',required=True)
    args=p.parse_args()
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    assets=AssetManager()
    try:
        mount_install(assets,args.assets,'ra2')
        raw=assets.read_map_reference('mix:multi.mix:97D325A0')
    finally: assets.close()
    with tempfile.TemporaryDirectory() as temp:
        mapfile=Path(temp)/'mission.map';mapfile.write_bytes(raw+SCRIPT)
        savefile=Path(temp)/'checkpoint.json'
        def start():return EngineCore(map_path=str(mapfile),asset_dir=args.assets,
                                      stock_skirmish=False,setup=StockSetup())
        e=start()
        try:
            for _ in range(12):e.update(.1,(0,0),True)
            assert e.match.variables[0] and not e.match.variables[1]
            assert len(e.match.log)==1 and e.result=='playing'
            save_engine(savefile,e);data=load(savefile)
        finally:e.close()
        e=start()
        try:
            restore(e,data)
            assert e.match.variables[0] and len(e.match.log)==1
            for _ in range(40):
                e.update(.1,(0,0),True)
                if e.result!='playing':break
            assert e.result=='victory' and e.match.variables[1]
            assert [key for _,key in e.match.log]==['rb121start','rb121finish']
            report=dict(result=e.result,elapsed=e.match.elapsed,trigger_state=encode_campaign(e.match))
            (out/'campaign_checkpoint_report.json').write_text(json.dumps(report,indent=2))
            print('RB121_CAMPAIGN',json.dumps(report))
        finally:e.close()

if __name__=='__main__':main()
