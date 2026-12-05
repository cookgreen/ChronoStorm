"""Original map overlay and terrain-object SHP loading."""
from parsers.overlay_types import overlay_ids, overlay_identifier
from parsers.shp_parser import ShpParser
from collections import Counter

def sprite_candidates(registry, identifier, extension):
    """Resolve Rules Image -> Art section -> Art Image -> theater filename.

    Keep the original logical identifier for gameplay and overlay indexing.
    Rules aliases such as BRIDGE1 and TIB2_01 are not asset filenames.
    """
    logical = identifier.strip()
    rules = getattr(registry, 'rules', None)
    art_key = (rules.get_string(logical, 'Image', logical).strip() or logical) if rules is not None else logical
    art = registry.art.section(art_key)
    if not art and art_key.casefold() != logical.casefold():
        art = registry.art.section(logical)
    image = (art.get('image') or art_key).strip().lower()
    for suffix in ('.shp', '.tem', '.sno', '.urb', '.ubn', '.des', '.lun'):
        if image.endswith(suffix):
            image = image[:-len(suffix)]
            break
    names = [image+'.shp', image+'.'+extension]
    if art.get('theater', 'no').casefold() in ('yes', 'true', '1'):
        names.reverse()
    if art.get('newtheater', 'no').casefold() in ('yes', 'true', '1') and len(image)>2:
        letter = {'tem':'t','sno':'a','urb':'u','ubn':'n','des':'d','lun':'l'}[extension]
        names[:0] = [image[0]+letter+image[2:]+'.shp', image[0]+'g'+image[2:]+'.shp']
    return tuple(dict.fromkeys(names))


class StockArt:
    def __init__(self,assets,registry,palette,extension):
        self.assets=assets;self.registry=registry;self.palette=palette;self.extension=extension
        self.cache={}
    def sprite(self,identifier):
        key=identifier.casefold()
        if key not in self.cache:
            names=sprite_candidates(self.registry,identifier,self.extension)
            low_bridge = key.startswith('lobrdg') and key[6:].isdigit()
            resolved_key=(names,low_bridge)
            if resolved_key in self.cache:
                self.cache[key]=self.cache[resolved_key]
                return self.cache[key]
            for filename in names:
                raw=self.assets.get_file(filename)
                if raw:
                    try:
                        # Transparent one-pixel terminal padding is handled
                        # generically. Keep the earlier low-bridge literal-tail
                        # compatibility narrowly scoped pending raw samples.
                        sprite=ShpParser(raw,self.palette,allow_rle_tail_pixel=low_bridge)
                        frames=sprite.frames
                        if sprite.rle_tail_pixels:
                            print(f'SHP compatibility: {filename}: discarded one tail pixel on {sprite.rle_tail_pixels} rows')
                    except ValueError as exc:
                        raise ValueError(f'{filename}: {exc}') from exc
                    if frames:
                        self.cache[key]=frames
                        self.cache[resolved_key]=frames
                        if filename.split('.')[0] != key:
                            print(f'Map art alias: {identifier} -> {filename}')
                        break
            else: raise FileNotFoundError(' / '.join(names))
        return self.cache[key]
    def attach(self,world,data):
        ore={};missing=[]
        counts=Counter()
        overlay_types=overlay_ids(self.registry.rules)
        for cell,index in data.overlays.items():
            if index==255: continue
            identifier=overlay_identifier(overlay_types,index)
            if not identifier:
                missing.append('overlay '+str(index));continue
            counts[identifier]+=1
            try:
                frames=self.sprite(identifier)
                frame=data.overlay_frames.get(cell,0)
                if not 0<=frame<len(frames): raise ValueError(f'overlay frame {frame} out of range (SHP frames={len(frames)}, index={index}, cell={cell})')
                c=data.normalize(*cell)
                is_ore=(self.registry.rules.get_bool(identifier,'Tiberium',False)
                        or self.registry.rules.get_bool(identifier,'Gem',False)
                        or identifier.upper().startswith(('TIB','GEM')))
                if is_ore: ore[c]=max(1,frame+1)*25
                world.static_art.append((c,frames[frame],is_ore))
            except (ValueError,FileNotFoundError,IndexError) as exc: missing.append(f'{identifier}: {exc}')
        for cell,identifier in data.terrain_objects.items():
            if cell not in data.tiles: continue
            try: world.static_art.append((data.normalize(*cell),self.sprite(identifier)[0],False))
            except (ValueError,FileNotFoundError,IndexError) as exc: missing.append(f'{identifier}: {exc}')
        print('Map overlay counts: '+', '.join(f'{k}={v}' for k,v in counts.most_common()))
        print(f'Mineable ore recognized: {len(ore)} cells / {sum(ore.values())} units')
        return ore,sorted(set(missing))
