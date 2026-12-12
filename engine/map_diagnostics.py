"""Persistent map diagnostics; never mask the original gameplay exception."""
from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import traceback


def record_failure(reference,edition,setup,exc,phase,output='logs/map-errors.jsonl'):
    record=dict(timestamp=datetime.now(timezone.utc).isoformat(),reference=reference,
                edition=edition,setup=asdict(setup) if is_dataclass(setup) else str(setup),
                phase=phase,error_type=type(exc).__name__,message=str(exc),
                notes=getattr(exc,'__notes__',[]),
                traceback=''.join(traceback.format_exception(exc)))
    try:
        path=Path(output)
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('a',encoding='utf-8') as stream:
            stream.write(json.dumps(record,ensure_ascii=False)+'\n')
    except OSError as error:
        print(f'Could not write map diagnostics: {error}')
    return record
