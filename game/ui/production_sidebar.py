"""Four visual tabs sharing the existing three production queues."""
from dataclasses import dataclass

TABS=('building','defense','infantry','vehicle')
QUEUE={'building':'building','defense':'building','infantry':'infantry','vehicle':'vehicle'}

def category(spec,registry):
    if spec.category!='building': return spec.category
    rules=registry.rules if registry else None
    data=rules.section(spec.id) if rules else {}
    if (data.get('buildcat','').casefold()=='combat'
            or data.get('isbasedefense','').casefold() in ('yes','true','1')):
        return 'defense'
    return 'building'

def entries(state,tab):
    h=state.player
    specs=state.specs.values() if state.stock_options else (s for s in state.options() if s)
    country=(h.country or h.name).casefold()
    queued={j.spec.id.casefold() for q in h.queues.values() for j in q}
    queue_category=QUEUE[tab]
    has_factory=not state.stock_options or h.has_factory(queue_category)
    def visible(s):
        if s.category!=queue_category:
            return False
        # Keep paid/queued jobs visible even if their prerequisites were lost.
        if s.id.casefold() not in queued:
            if not (has_factory and 0<=s.tech_level<=h.tech_level and
                    (not s.owners or country in {o.casefold() for o in s.owners})):
                return False
            # Do not inspect Art/Rules for locked or foreign entries.
            if state.stock_options and not h.meets(s):
                return False
        return category(s,state.registry)==tab
    return [s for s in specs if visible(s)]

@dataclass
class SidebarModel:
    rows: int
    tab: str = 'building'
    scroll: int = 0

    def set_tab(self,tab):
        if tab not in TABS: raise ValueError('Unknown production tab')
        if tab!=self.tab:
            self.tab=tab; self.scroll=0

    def max_scroll(self,count):
        return max(0,(count+1)//2-self.rows)

    def page(self,options):
        self.scroll=max(0,min(self.scroll,self.max_scroll(len(options))))
        return options[2*self.scroll:2*self.scroll+2*self.rows]

    def step(self,delta,count):
        self.scroll=max(0,min(self.max_scroll(count),self.scroll+delta))

    @property
    def queue(self): return QUEUE[self.tab]

def slot_index(slot,scroll_rows):
    return slot+2*scroll_rows

def layout(start,end):
    # 25px tabs, 23px scroll controls, 46px action controls.
    return max(0,(end-start-94)//50)

def initialize(ui,main_sidebar,start,end,Button):
    if end-start<94:
        print('RB07: insufficient sidebar height for production controls')
        return
    rows=layout(start,end)
    ui.production_model=SidebarModel(rows)
    ui.tab_buttons=[];ui.scroll_buttons=[];ui.control_buttons=[]
    for i,(tab,label) in enumerate(zip(TABS,('Bld','Def','Inf','Veh'))):
        b=Button('RB07Tab'+str(i),16+i*35,start,34,23,label)
        b.on_click=lambda t=tab:select_tab(ui,t)
        main_sidebar.add_child(b);ui.tab_buttons.append(b)
    y=start+25
    for i in range(rows*2):
        b=Button('Production'+str(i),16+(i%2)*70,y+(i//2)*50,60,48,'')
        b.preserve_icon_aspect=True
        b.on_click=lambda index=i:click(ui,index)
        main_sidebar.add_child(b);ui.production_buttons.append(b)
    y+=50*rows
    for i,label in enumerate(('Up','Down')):
        b=Button('RB07Scroll'+str(i),16+70*i,y,69,22,label)
        b.on_click=lambda delta=(-1 if i==0 else 1):scroll(ui,delta)
        main_sidebar.add_child(b);ui.scroll_buttons.append(b)
    y+=23
    for i,label in enumerate(('Pause','Cancel last','Place building')):
        b=Button('RB07Control'+str(i),16+(i%2)*70,y+(i//2)*23,
                 138 if i==2 else 69,22,label)
        b.on_click=lambda index=i:control(ui,index)
        main_sidebar.add_child(b);ui.control_buttons.append(b)

def select_tab(ui,tab):
    ui.production_model.set_tab(tab)
    ui.option_ids=[]
    if ui.game_state is not None: refresh(ui,ui.game_state)

def scroll(ui,delta):
    if ui.game_state is None: return
    m=ui.production_model
    m.step(delta,len(entries(ui.game_state,m.tab)))
    refresh(ui,ui.game_state)

def click(ui,index):
    state=ui.game_state
    if state is not None and 0<=index<len(ui.option_ids) and ui.option_ids[index]:
        state.enqueue(ui.option_ids[index])
        refresh(ui,state)

def control(ui,index):
    state=ui.game_state
    if state is None: return
    q=ui.production_model.queue
    if index==0: state.player.toggle_pause(q)
    elif index==1: state.cancel(q)
    elif index==2:
        state.cancel_action()
        state.placing=state.player.ready_building() is not None
    refresh(ui,state)

def refresh(ui,state):
    m=ui.production_model;h=state.player
    options=entries(state,m.tab);visible=m.page(options)
    ui.option_ids=[s.id for s in visible]
    for tab,b in zip(TABS,ui.tab_buttons):
        b.disabled=tab==m.tab
        b.text=('['+tab[:3]+']') if b.disabled else tab[:3]
    for i,b in enumerate(ui.production_buttons):
        spec=visible[i] if i<len(visible) else None
        b.icon=ui.cameo(spec) if spec else None
        q=h.queues.get(spec.category,()) if spec else ()
        active=q[0] if q and q[0].spec.id.casefold()==spec.id.casefold() else None
        count=sum(j.spec.id.casefold()==spec.id.casefold() for j in q) if spec else 0
        price=h.production_policy.quote(spec)[0] if spec and h.production_policy else (spec.cost if spec else 0)
        b.text=f'{spec.id} ${price}' if spec else ''
        b.queue_count=count
        b.disabled=spec is None or bool(h.eligibility(spec))
        b.progress=active.progress if active else 0
        b.production_status=active.status if active else ''
    ui.scroll_buttons[0].disabled=m.scroll==0
    ui.scroll_buttons[1].disabled=m.scroll>=m.max_scroll(len(options))
    q=h.queues[m.queue];active=q[0] if q else None
    pause,cancel,place=ui.control_buttons
    pause.disabled=not active or active.stage is None or active.progress>=1
    pause.text='Resume' if active and active.paused else 'Pause'
    cancel.disabled=not q;cancel.text=f'Cancel ({len(q)})'
    ready=h.ready_building()
    place.disabled=ready is None
    place.text=('Place '+ready.id) if ready else (
        f'{active.status} {int(active.progress*100)}%' if active else 'Place building')
