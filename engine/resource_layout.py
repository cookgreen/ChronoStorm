"""Discover original RA2/YR MIX layers in explicit install directory."""
from pathlib import Path

BASE_ROOTS=('ra2.mix','language.mix','lang.mix','theme.mix','multi.mix')
YR_ROOTS=('ra2md.mix','langmd.mix','thememd.mix','multimd.mix')
NESTED=('cameo.mix','cache.mix','conquer.mix','generic.mix','isogen.mix','isosnow.mix','isotemp.mix',
        'isourb.mix','multi.mix','maps01.mix','maps02.mix','load.mix','local.mix','neutral.mix','netural.mix','sidec01.mix',
        'sidec02.mix','sidenc01.mix','sidenc02.mix','sno.mix','snow.mix','tem.mix',
        'temperat.mix','urb.mix','urban.mix')
YR_NESTED=('cameomd.mix','cachemd.mix','conqmd.mix','genermd.mix','isogenmd.mix','isourbmd.mix',
           'localmd.mix','multimd.mix','mapsmd03.mix','loadmd.mix','sidec01md.mix','sidec02md.mix','sidec03md.mix',
           'desert.mix','des.mix','lunarmd.mix','lun.mix','urbannmd.mix','ubn.mix')

def archive_paths(root,edition):
    root=Path(root)
    if edition not in ('ra2','yr'): raise ValueError('Unknown edition')
    files={p.name.casefold():p for p in sorted(root.iterdir()) if p.is_file()}
    if 'ra2.mix' not in files: raise FileNotFoundError(root/'ra2.mix')
    if edition=='yr' and 'ra2md.mix' not in files: raise FileNotFoundError(root/'ra2md.mix')
    names=list(BASE_ROOTS)
    names+=sorted(n for n in files if n.endswith(('.mmx','.yro')) and (edition=='yr' or n.endswith('.mmx')))
    # Optional expansion archives in lexical order, YR last.
    names+=sorted(n for n in files if n.startswith(('expand','ecache')) and n.endswith('.mix') and 'md' not in n)
    if edition=='yr':
        names+=list(YR_ROOTS)
        names+=sorted(n for n in files if n.startswith(('expandmd','ecachemd')) and n.endswith('.mix'))
    return [files[n] for n in dict.fromkeys(names) if n in files]

def mount_install(assets,root,edition):
    for path in archive_paths(root,edition):
        assets.mount_from_filepath(str(path),path.name)
        if path.name.casefold() in ('multi.mix','multimd.mix'):
            continue
        for nested in (YR_NESTED if 'md' in path.name.casefold() else NESTED):
            data=assets.get_file(nested)
            if data:
                # Avoid remounting an identical nested archive from earlier root.
                signature=(nested,id(assets.file_index.get(_crc(nested))))
                if signature not in getattr(assets,'_nested_loaded',set()):
                    if not hasattr(assets,'_nested_loaded'): assets._nested_loaded=set()
                    assets._nested_loaded.add(signature)
                    assets.mount_from_bytes(data,nested)

def _crc(filename):
    from parsers.mix_parser import ra2_crc
    return ra2_crc(filename)
