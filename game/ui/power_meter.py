"""Compact sidebar power supply/demand indicator."""
import pygame
from game.ui.widget import Widget


class PowerMeter(Widget):
    def __init__(self,name,x,y,width,height):
        super().__init__(name,x,y,width,height)
        self.output=0
        self.drain=0

    def draw(self,surface):
        if not self.is_visible: return
        r=self.absolute_rect
        pygame.draw.rect(surface,(9,13,10),r)
        inner=r.inflate(-2,-2)
        maximum=max(100,self.output,self.drain)
        height=round(inner.height*max(0,self.output)/maximum)
        color=(75,208,68) if self.output>=self.drain else (226,70,42)
        if height: pygame.draw.rect(surface,color,(inner.x,inner.bottom-height,inner.width,height))
        y=inner.bottom-1-round(max(0,self.drain)/maximum*max(0,inner.height-1))
        pygame.draw.line(surface,(245,225,95),(inner.left,y),(inner.right-1,y))
        pygame.draw.rect(surface,(103,102,84),r,1)
