"""Check dependencies, local MIX archives and original menu resources."""
import argparse
import json
import os
from pathlib import Path
import sys

def inspect_install(directory,edition):
    report={'status':'failed','edition':edition,'assets':str(directory),'python':sys.version.split()[0],
            'dependencies':{},'archives':[],'maps':0,'ui_loaded':0,'ui_missing':{},'errors':[]}
    try:
        import pygame
        from Crypto.Cipher import Blowfish
        report['dependencies']={'pygame':pygame.version.ver,'blowfish':True}
        from engine.asset_manager import AssetManager
        from engine.resource_layout import archive_paths,mount_install
        from engine.map_catalog import discover_maps
        from game.ui.retail_skin import RetailSkin,ELEMENTS
        paths=archive_paths(directory,edition)
        report['archives']=[p.name for p in paths]
        assets=AssetManager()
        try:
            pygame.init()
            pygame.display.set_mode((320,240))
            mount_install(assets,directory,edition)
            entries,warnings=discover_maps(assets,directory,edition)
            report['maps']=len(entries)
            report['catalog_warnings']=list(warnings)
            skin=RetailSkin(assets)
            report['ui_loaded']=len(skin.images)
            report['ui_missing']=skin.errors
            if not entries:report['errors'].append('No playable multiplayer map headers')
            if len(skin.images)!=len(ELEMENTS):report['errors'].append('Required original menu art missing')
        finally:
            try:assets.close()
            finally:pygame.quit()
    except Exception as exc:
        report['errors'].append(f'{type(exc).__name__}: {exc}')
    if not report['errors']:report['status']='passed'
    return report

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',default='assets/mix')
    p.add_argument('--edition',choices=('ra2','yr'),default='ra2')
    p.add_argument('--output',default='doctor-report.json')
    a=p.parse_args(argv)
    os.environ.setdefault('SDL_VIDEODRIVER','dummy')
    os.environ.setdefault('SDL_AUDIODRIVER','dummy')
    report=inspect_install(a.assets,a.edition)
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
    print(json.dumps(report,indent=2,ensure_ascii=False))
    return int(report['status']!='passed')

if __name__=='__main__':raise SystemExit(main())
