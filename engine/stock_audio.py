"""Optional playback of real audio files, without synthesized substitutes."""
import io
from pathlib import Path
import pygame

class StockAudio:
    def __init__(self,assets,root):
        self.assets=assets;self.root=Path(root);self.sounds={}
        try:
            if not pygame.mixer.get_init(): pygame.mixer.init()
            self.available=True
        except pygame.error:
            self.available=False
        self.music_buffer=None

    def data(self,name):
        for filename in (name,) if Path(name).suffix else (name+'.wav',name+'.ogg'):
            if Path(filename).name!=filename: continue
            p=self.root/filename
            data=p.read_bytes() if p.is_file() else self.assets.get_file(filename)
            if data: return data
        return None

    def play(self,name):
        if not self.available or not name: return False
        key=name.split(',')[0].strip()
        if not key or key.casefold()=='none': return False
        if key not in self.sounds:
            data=self.data(key)
            try: self.sounds[key]=pygame.mixer.Sound(file=io.BytesIO(data)) if data else None
            except (pygame.error,ValueError): self.sounds[key]=None
        sound=self.sounds[key]
        if sound:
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
