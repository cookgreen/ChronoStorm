"""Run from project root: python -m tools.rb10_scenario_audit map.map"""
import argparse
import json
from parsers.map_parser import MapData
from game.world.campaign import ScenarioData

def report(data):
    s=ScenarioData(data)
    return dict(name=s.name, enabled=s.enabled, native_records={k:len(v) for k,v in s.raw.items()},
                waypoints=s.waypoints, cell_tags=[dict(cell=c,tag=t) for c,t in s.cell_tags.items()],
                variables={n:dict(name=v.name,initial=v.initial) for n,v in s.variables.items()},
                custom_triggers=list(s.triggers), next_scenario=s.next_scenario,
                alt_next_scenario=s.alt_next_scenario,carry_over_money=s.carry_over_money,
                ignore_global_ai_triggers=s.ignore_global_ai_triggers,
                diagnostics=s.diagnostics)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('map')
    a=p.parse_args()
    try:
        print(json.dumps(report(MapData.from_file(a.map)),ensure_ascii=False,indent=2))
    except (ValueError,OSError) as exc:
        p.exit(1,str(exc)+'\n')

if __name__=='__main__':
    main()
