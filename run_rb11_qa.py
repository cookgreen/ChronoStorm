"""Run complete-checkout QA and optional retail probes; outputs JSON and logs."""
import argparse
import importlib.util
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import time

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--checkout',type=Path,default=Path.cwd())
    p.add_argument('--assets',type=Path)
    p.add_argument('--map',dest='map_path',help='Actual loose MAP/MPR/YRM path or supported map reference')
    p.add_argument('--edition',choices=('ra2','yr'),default='ra2')
    p.add_argument('--output',type=Path,default=Path('rb11-qa-output'))
    p.add_argument('--maps-only',action='store_true')
    p.add_argument('--steps',type=int,default=2400)
    p.add_argument('--timeout',type=int,default=1800,help='Maximum seconds per command')
    a=p.parse_args()
    root=a.checkout.resolve();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    env=dict(os.environ,SDL_VIDEODRIVER='dummy',SDL_AUDIODRIVER='dummy',PYGAME_HIDE_SUPPORT_PROMPT='1')
    rows=[]
    def run(name,args):
        started=time.monotonic()
        log=out/(name+'.log')
        with log.open('wb') as f:
            try:
                result=subprocess.run([sys.executable,*args],cwd=root,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=a.timeout)
                status='pass' if result.returncode==0 else 'fail'
                code=result.returncode
            except subprocess.TimeoutExpired:
                status='timeout';code=None
            except OSError as exc:
                f.write(str(exc).encode());status='fail';code=None
        row={'name':name,'status':status,'exit_code':code,'seconds':round(time.monotonic()-started,3),'log':log.name}
        if name=='unittest':
            output=log.read_text(encoding='utf-8',errors='replace')
            match=re.search(r'Ran (\d+) tests?',output)
            if match: row['tests']=int(match.group(1))
            skipped=re.search(r'skipped=(\d+)',output)
            if skipped:
                row['skipped']=int(skipped.group(1))
                if status=='pass':row['status']='pass_with_skips'
        rows.append(row);print(name,row['status'],flush=True)
        return row
    def blocked(name,reason):
        rows.append({'name':name,'status':'blocked','reason':reason})
        print(name,'blocked:',reason,flush=True)
    required=('main.py','engine/core.py','data/sidebar_sov.py','parsers/map_parser.py','game/world/world.py','tools/accept_real_assets.py','tools/retail_asset_validator.py','tools/benchmark_skirmish.py')
    missing=[x for x in required if not (root/x).is_file()]
    if missing:
        blocked('full_checkout','Missing '+', '.join(missing))
    else:
        run('compile',['-m','compileall','-q','game','engine','parsers','tools','data','main.py'])
        run('unittest',['-m','unittest','discover','-s','tests','-v'])
        if importlib.util.find_spec('pygame') is None:
            blocked('pygame_benchmark','pygame unavailable')
            blocked('retail_probe','pygame unavailable')
            blocked('retail_validator','pygame unavailable')
        else:
            run('pygame_benchmark',['-m','tools.benchmark_skirmish','--steps',str(a.steps),'--screenshot',str(out/'skirmish.png')])
            if a.assets is None or not a.assets.is_dir():
                blocked('retail_validator','Provide existing legal game asset directory with --assets')
                blocked('retail_probe','Provide --assets and --map')
            else:
                extra=['--maps-only'] if a.maps_only else []
                run('retail_validator',['-m','tools.retail_asset_validator','--assets',str(a.assets.resolve()),'--edition',a.edition,'--output',str(out/'retail-validation.json'),*extra])
                if not a.map_path:
                    blocked('retail_probe','Provide --map')
                else:
                    mp=Path(a.map_path)
                    map_arg=str(mp.resolve()) if mp.exists() else a.map_path
                    run('retail_probe',['-m','tools.accept_real_assets','--assets',str(a.assets.resolve()),'--edition',a.edition,'--map',map_arg,'--output',str(out/'retail-probe')])
    # A zero test exit code does not guarantee all tests ran or assets were verified.
    report={'python':sys.version,'checkout':str(root),'edition':a.edition,'checks':rows,
            'manual_playthrough':'not performed by this runner',
            'release_gate':'not certified; review retail coverage, skips and manual acceptance checklist'}
    (out/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
    print('Report:',out/'report.json')
    return 0 if rows and all(r['status']=='pass' for r in rows) else 1
if __name__=='__main__':raise SystemExit(main())
