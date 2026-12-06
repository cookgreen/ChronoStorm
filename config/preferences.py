"""Versioned local menu defaults; failed loads never modify the file."""
from dataclasses import asdict
import json
from pathlib import Path
from game.world.stock_setup import StockSetup
from game.world.skirmish_state import save

LIMIT=16384

def load_preferences(path):
    path=Path(path)
    if not path.exists():
        return None
    with path.open('rb') as f:
        raw=f.read(LIMIT+1)
    if len(raw)>LIMIT:
        raise ValueError('Preferences exceed size limit')
    data=json.loads(raw)
    if not isinstance(data,dict) or type(data.get('version')) is not int or data['version']!=1:
        raise ValueError('Unsupported preferences version')
    values=data.get('skirmish')
    if not isinstance(values,dict) or set(values)!={'faction','opponents','credits','difficulty'}:
        raise ValueError('Invalid preferences fields')
    return StockSetup(spawn=None,**values)

def save_preferences(path,setup):
    if not isinstance(setup,StockSetup):
        raise TypeError('Expected StockSetup')
    values=asdict(setup)
    values.pop('spawn')
    save(path,dict(version=1,skirmish=values))
