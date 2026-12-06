"""Original sound event lookup and playback (RA2 GABA v2 or loose WAV/OGG)."""
import io
from pathlib import Path
import pygame
from parsers.audio_bag import AudioBag
from parsers.ini_parser import IniParser

class StockAudio:
    def __init__(self,assets,root,edition='ra2'):
        self.assets=assets;self.root=Path(root);self.sounds={}
        self.events=None;self.bags=[];self._cursor={}
        try:
            if not pygame.mixer.get_init(): pygame.mixer.init()
            self.available=True
        except pygame.error:
            self.available=False
        self.music_buffer=None
        suffix='md' if edition=='yr' else ''
        self.sound_ini='sound'+suffix+'.ini'
        self.edition=edition
        self._loaded=False

    def _load_catalog(self):
        if self._loaded: return
        self._loaded=True
        for filename in (self.sound_ini,'sound.ini'):
            try:
                self.events=IniParser.load(filename,self.assets,self.root)
                break
            except FileNotFoundError:
                continue
        # Prefer expansion records but fall back to base game. Mounting audio
        # archives here avoids altering the graphics resource index.
        from parsers.mix_parser import MixParser
        for suffix in (('md','') if self.edition=='yr' else ('',)):
            pair=('audio'+suffix+'.idx','audio'+suffix+'.bag')
            data=[self._loose_or_mix(name) for name in pair]
            if not all(data):
                raw=self._loose_or_mix('audio'+suffix+'.mix')
                if raw:
                    mix=MixParser(raw)
                    try: data=[mix.read_file(name) for name in pair]
                    finally: mix.close()
            if all(data):
                try: self.bags.append(AudioBag(*data))
                except ValueError as exc: print('Audio catalog rejected:',exc)

    def _loose_or_mix(self,name):
        if Path(name).name!=name: return None
        path=self.root/name
        return path.read_bytes() if path.is_file() else self.assets.get_file(name)

    def data(self,name):
        for filename in (name,) if Path(name).suffix else (name+'.wav',name+'.ogg'):
            data=self._loose_or_mix(filename)
            if data: return data
        self._load_catalog()
        for bag in self.bags:
            try:
                data=bag.wav(name)
                if data: return data
            except ValueError:
                continue
        return None

    def event_samples(self,name):
        self._load_catalog()
        raw=self.events.get_string(name,'Sounds') if self.events else ''
        return tuple(s.lstrip('$#') for s in raw.split() if s.lstrip('$#')) or (name,)

    def play(self,name):
        if not self.available or not name: return False
        event=name.split(',')[0].strip()
        if not event or event.casefold()=='none': return False
        choices=self.event_samples(event)
        start=self._cursor.get(event.casefold(),0)%len(choices)
        for offset in range(len(choices)):
            key=choices[(start+offset)%len(choices)]
            if key not in self.sounds:
                data=self.data(key)
                try: self.sounds[key]=pygame.mixer.Sound(file=io.BytesIO(data)) if data else None
                except (pygame.error,ValueError): self.sounds[key]=None
            sound=self.sounds[key]
            if sound:
                self._cursor[event.casefold()]=start+offset+1
                sound.play();return True
        return False

    def music(self,name):
        if not self.available: return False
        data=self.data(name)
        if not data: return False
        self.music_buffer=io.BytesIO(data)
        try:
            pygame.mixer.music.load(self.music_buffer)
            pygame.mixer.music.play(-1)
            return True
        except (pygame.error,ValueError): return False


def command_voice_event(world,rules,target=None):
    """Choose a voice cue from the accepted selection/attack state."""
    selected=[u for u in world.units if u.selected and u.unit_type
              and world.controllable(u)]
    if not selected:
        return ''
    attacking=next((u for u in selected if target is not None and u.attack_target is target),None)
    unit=attacking or selected[0]
    return rules.get_string(unit.unit_type.id,'VoiceAttack' if attacking else 'VoiceMove',
                            rules.get_string(unit.unit_type.id,'VoiceMove'))
