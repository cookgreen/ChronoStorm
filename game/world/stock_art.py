"""Original map overlay and terrain-object SHP loading."""
from parsers.overlay_types import overlay_ids, overlay_identifier
from parsers.shp_parser import ShpParser
from collections import Counter

class StockArt:
    def __init__(self,assets,registry,palette,extension):
        self.assets=assets;self.registry=registry;self.palette=palette;self.extension=extension
        self.cache={}
    def sprite(self,identifier):
        key=identifier.casefold()
        if key not in self.cache:
            a=self.registry.art.section(identifier)
            image=(a.get('image') or identifier).lower().removesuffix('.shp')
            names=[image+'.shp',image+'.'+self.extension]
            if a.get('theater','no').casefold()=='yes': names.reverse()
            if a.get('newtheater','no').casefold()=='yes' and len(image)>2:
                letter={'tem':'t','sno':'a','urb':'u','ubn':'n','des':'d','lun':'l'}[self.extension]
                names[:0]=[image[0]+letter+image[2:]+'.shp',image[0]+'g'+image[2:]+'.shp']
            for filename in names:
                raw=self.assets.get_file(filename)
                if raw:
                    try:
                        # Transparent one-pixel terminal padding is handled
                        # generically. Keep the earlier low-bridge literal-tail
                        # compatibility narrowly scoped pending raw samples.
                        low_bridge = key.startswith('lobrdg') and key[6:].isdigit()
                        sprite=ShpParser(raw,self.palette,allow_rle_tail_pixel=low_bridge)
                        frames=sprite.frames
                        if sprite.rle_tail_pixels:
                            print(f'SHP compatibility: {filename}: discarded one tail pixel on {sprite.rle_tail_pixels} rows')
                    except ValueError as exc:
                        raise ValueError(f'{filename}: {exc}') from exc
                    if frames:
                        self.cache[key]=frames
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
