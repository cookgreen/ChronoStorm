# assets/ui/sidebar_sov.py

import pygame
import io
from game.ui.panel import Panel
from game.ui.button import Button
from parsers.shp_parser import ShpParser

class UIScript:
    def __init__(self, ui_manager, root_widget):
        self.ui_manager = ui_manager
        self.root = root_widget
        
        self.lbl_credit = self.root.find_widget("TextCredit")
        self.btn_repair = self.root.find_widget("BtnRepair")
        self.btn_sell = self.root.find_widget("BtnSell")
        
        self.radar_panel = self.root.find_widget("Radar")
        self.radar_active = False 
        
        if self.btn_repair:
            self.btn_repair.on_click = self.on_repair_clicked
        if self.btn_sell:
            self.btn_sell.on_click = self.on_sell_clicked
            
        self.game_state = None
        self.production_buttons = []
        self.option_ids = []
        self.build_dynamic_sidebar()
        
    def build_dynamic_sidebar(self):
        main_sidebar = self.root.find_widget("MainSidebar")
        
        opt_buttons = self.root.find_widget("OptButtons")
        bottom02 = self.root.find_widget("Bottom02")
        
        if not (main_sidebar and opt_buttons and bottom02):
            print("找不到关键锚点组件，放弃动态填充！")
            return

        start_y = opt_buttons.local_rect.bottom 
        end_y = bottom02.local_rect.top 
        
        # 可用总高度
        available_height = end_y - start_y
        
        unit_height = 50
        panel_count = available_height // unit_height
        remainder = available_height % unit_height

        shp_frames = None
        data = self.ui_manager.assets.get_file("side2.shp")
        if data:
            parser = ShpParser(data, self.ui_manager.pal_colors)
            shp_frames = parser.frames

        for i in range(panel_count):
            current_y = start_y + (i * unit_height)
            
            actual_height = unit_height
            # Keep the retail 50-pixel slot pitch; don't stretch the last tile.
            
            tile_panel = Panel(
                name=f"Unit_Tile_{i}", 
                x=0, 
                y=current_y, 
                width=168, 
                height=actual_height, 
                shp_frames=shp_frames
            )
            
            main_sidebar.add_child(tile_panel)

        # Eight original-art production slots followed by queue controls.
        row_height=50
        for i in range(8):
            button=Button('Production'+str(i),16+(i%2)*70,start_y+(i//2)*row_height+2,64,46,'')
            button.preserve_icon_aspect=True
            button.on_click=lambda index=i:self.production_clicked(index)
            main_sidebar.add_child(button)
            self.production_buttons.append(button)
        self.control_buttons=[]
        for i,label in enumerate(('Place building','Cancel build','Cancel inf','Cancel vehicle')):
            button=Button('Control'+str(i),16,start_y+4*row_height+i*23,138,22,label)
            button.on_click=lambda index=i:self.production_clicked(8+index)
            main_sidebar.add_child(button)
            self.control_buttons.append(button)
        self.cameos={}
        from game.ui.power_meter import PowerMeter
        meter=PowerMeter('PowerMeter',3,start_y+4,9,max(1,available_height-8))
        main_sidebar.add_child(meter)
        self.power_meter=meter
        from parsers.pal_parser import PalParser
        raw=self.ui_manager.assets.get_file('cameo.pal')
        self.cameo_palette=PalParser(raw).colors if raw and len(raw)>=768 else self.ui_manager.pal_colors

    def cameo(self,spec):
        if spec.id not in self.cameos:
            registry=self.game_state.registry
            art=registry.art.section(registry.rules.get_string(spec.id,'Image',spec.id)) if registry else {}
            name=art.get('cameo','')
            image=None
            if name:
                raw=self.ui_manager.assets.get_file(name if name.lower().endswith('.shp') else name+'.shp')
                if raw:
                    try:
                        frames=ShpParser(raw,self.cameo_palette).frames
                        image=frames[0] if frames else None
                    except (ValueError,IndexError,EOFError): pass
            self.cameos[spec.id]=image
        return self.cameos[spec.id]

    def production_clicked(self, index):
        state=self.game_state
        if state is None: return
        if index<8:
            if index<len(self.option_ids) and self.option_ids[index]: state.enqueue(self.option_ids[index])
        elif index==8:
            state.cancel_action()
            state.placing=state.player.ready_building() is not None
        elif index in (9,10,11):
            state.cancel(('building','infantry','vehicle')[index-9])

    def on_repair_clicked(self):
        if self.game_state is not None:
            self.game_state.set_action('repair')
        
    def on_sell_clicked(self):
        if self.game_state is not None:
            self.game_state.set_action('sell')

    def update(self, dt, game_state):
        """引擎每帧或逻辑更新时调用，用于刷新动态数据"""
        if not game_state: return
        self.game_state = game_state
        if hasattr(self,'power_meter'):
            self.power_meter.output=game_state.player.power_output
            self.power_meter.drain=game_state.player.power_drain
        from game.world.stock_setup import faction_of
        if self.lbl_credit:
            self.lbl_credit.text_color = ((130, 200, 255) if faction_of(game_state.player.name) == 'Allied'
                                          else (255, 190, 120))
        if self.production_buttons:
            options = game_state.options()
            self.option_ids = [s.id if s else None for s in options]
            for i,button in enumerate(self.production_buttons):
                spec=options[i] if i<len(options) else None
                button.text=f'{spec.id} ${spec.cost}' if spec else 'Unavailable'
                button.icon=self.cameo(spec) if spec else None
                button.disabled=spec is None or bool(game_state.player.eligibility(spec))
                button.progress=game_state.player.queues[spec.category][0].progress if spec and game_state.player.queues[spec.category] and game_state.player.queues[spec.category][0].spec.id==spec.id else 0
            bq = game_state.player.queues['building']
            iq = game_state.player.queues['infantry']
            self.control_buttons[0].text = ('Place '+bq[0].spec.id if game_state.player.ready_building() else
                f'Build {int(bq[0].progress*100)}%' if bq else 'Place building')
            self.control_buttons[1].text = f'Cancel build ({len(bq)})'
            self.control_buttons[2].text = f'Cancel inf ({len(iq)})' + (f' {int(iq[0].progress*100)}%' if iq else '')
            vq=game_state.player.queues['vehicle']
            self.control_buttons[3].text=f'Cancel vehicle ({len(vq)})'
        
        self.radar_panel.update(dt)
        
        # 1. 动态刷新金钱显示
        if self.lbl_credit:
            self.lbl_credit.text = f"${game_state.player_credits}"
            
        # 2. 动态隐藏/显示建筑 Tab 页 (举例：没有雷达时隐藏选项卡)
        # 假设游戏状态里有 has_radar 标志
        # unit_panel = self.root.find_widget("OptButtons")
        # if unit_panel:
        #     unit_panel.set_visible(game_state.has_radar)
        
        should_radar_be_active = game_state.has_radar_building and game_state.has_power
        
        if should_radar_be_active and not self.radar_active:
            self.radar_panel.play()
            self.radar_active = True
            
        elif not should_radar_be_active and self.radar_active:
            self.radar_panel.reverse()
            self.radar_active = False