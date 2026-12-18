import tkinter as tk
from tkinter import messagebox, ttk
from tkinter.font import Font
import local_settings
local_settings.start()
from fasteners import *
import ctypes
import subprocess
import library as lib
import notes
from appearance import Appearance, THEME_NAMES, PROJECT_THEMES
from tree_preferences import TreePreferences
from popup import PopupMenu
import export_excel
import personal
import materials
import folder_placement
import component_names
import personal_dialog
import hardware_preview
import viewport
from tkinter import filedialog, simpledialog
import threading
import time
import json
import re
import part_views
import part_view_canvas
import settings_dialog
from dimension_layout import diameter_leader, diameter_span, centerlines
try: ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception: pass
navy='text'
blue='accent'
pale='note'
gray='muted'
bg='window'
w=tk.Tk()
local_settings.apply_icon(w)
local_settings.watch_dialogs(w)
w.title('База крепежа ОКБСП')
appearance=Appearance(w,local_settings.local_file('Тема.json'))
colors=appearance.colors
appearance.paint(w,bg=bg)
w.bind('<Map>',lambda event:appearance.apply_title_bar() if event.widget is w else None)
w.resizable(True,True)
resume={}
if '--restore-scale' in sys.argv:
    token=sys.argv[-1]
    if re.fullmatch('[a-f0-9]{32}',token):
        resume_file=local_settings.PROFILE/('zoom-'+token+'.json')
        resume=local_settings.read(resume_file,{})
        resume_file.unlink(missing_ok=True)
display=next((m for m in local_settings.monitors(w) if m['Device']==resume.get('display')),None) or local_settings.current_monitor(w,True)
w.launch_work=display['Work']
screen_width=w.launch_work[2]-w.launch_work[0]
screen_height=w.launch_work[3]-w.launch_work[1]
scale=local_settings.interface_scale(display,w.winfo_fpixels('1i'),local_settings.read(local_settings.PREFERENCES,{}).get('displayScale',{}))
def px(n):return round(n*scale)
def font(n,b=False,role='ui'):return appearance.font(-px(n),b,role)
inset=px(16)
from gallery import round_controls, FolderGallery
round_tab=round_controls(w,px)
from manager_ui import Kit
kit=Kit(w,appearance,px)
def frame(parent,role='surface',**kwargs):
    return appearance.paint(tk.Frame(parent,**kwargs),bg=role)

def panel(parent,role='surface'):
    f=frame(parent,role)
    f.pack(fill='x')
    return f

def label(parent,text,size,bold=False,fg=navy,role='ui',**kwargs):
    background=appearance.widgets[parent]['bg']
    widget=tk.Label(parent,text=text,font=font(size,bold,role),bd=0,**kwargs)
    return appearance.paint(widget,bg=background,fg=fg)

class CopyableHeading(tk.Entry):
    def __init__(self,parent,text,size,bold,role='heading',**kwargs):
        self.caption=tk.StringVar(parent,value=text)
        face=font(size,bold,role)
        super().__init__(parent,textvariable=self.caption,font=face,state='readonly',
                         relief='flat',bd=0,highlightthickness=0,cursor='xterm')
        surface=appearance.widgets[parent]['bg']
        appearance.paint(self,readonlybackground=surface,fg='text',selectbackground='selected',
                         selectforeground='selected_text')
        self.bind('<Control-a>',self.select_all)
    def select_all(self,event):
        self.selection_range(0,'end')
        return 'break'
    def configure(self,cnf=None,**kwargs):
        if 'text' in kwargs:
            value=kwargs.pop('text')
            if self.caption.get()!=value:self.caption.set(value)
        kwargs.pop('wraplength',None)
        if kwargs or cnf is not None:return super().configure(cnf,**kwargs)

def copyable_name(parent,variable):
    widget=tk.Entry(parent,textvariable=variable,state='readonly',justify='center',
                    relief='flat',bd=0,highlightthickness=0,font=font(16,True),cursor='xterm')
    appearance.paint(widget,bg='surface',readonlybackground='surface',fg='text',
                     selectbackground='selected',selectforeground='selected_text')
    def select_all(event):
        widget.selection_range(0,'end')
        return 'break'
    widget.bind('<Control-a>',select_all)
    return widget

def button(parent,text,command,primary=False):
    widget=tk.Button(parent,text=text,command=command,font=font(13,True,'button'),
                     relief='flat',bd=0,cursor='hand2',padx=px(11),pady=px(6),
                     highlightthickness=1,takefocus=True)
    button_style(widget,'primary' if primary else 'normal')
    symbol={'Открыть':'open','Открыть оригинал':'open','Вставить в сборку':'box','Сброс':'reset',
            'Актуализировать библиотеку':'refresh','Крепёж из сборки в Excel':'sheet',
            'Каталог':'tree','Подбор':'sliders','Сохранить':'check'}.get(text)
    if symbol:
        kit.decorate(widget,symbol)
    return widget

def button_style(widget,kind):
    surface,ink,hover={
        'primary':('accent','on_accent','accent_hover'),
        'normal':('subtle','text','hover'),
        'selected':('selected','selected_text','hover'),
        'quiet':('header','text','hover'),
    }[kind]
    appearance.paint(widget,bg=surface,fg=ink,activebackground=hover,
                            activeforeground=ink,disabledforeground='disabled',
                            highlightbackground='line' if kind=='normal' else surface,highlightcolor='focus')
    kit.recolor(widget)
    return widget

header=panel(w,'header')
cat_width=min((32,40,44,48,52,56,60,64,68,72,80,88),key=lambda width:abs(width-px(32)))
cat_icon=tk.PhotoImage(file=str(Path(__file__).with_name(f'cat{cat_width}.png')))
cat_badge=appearance.paint(tk.Label(header,image=cat_icon,bd=0,highlightthickness=0),bg='header')
cat_badge.pack(side='left',padx=(inset,px(8)),pady=px(7))
import material_catalog
from search_focus import focus_search, wire_search, focus_search_after_show
from tree_scroll import visible_row_y, restore_row_y
mat_page=None
section_active='Крепёж'
def change_section(value):
    global mat_page,section_active
    if value==section_active:return
    if value=='Материалы':
        if mat_page is None:mat_page=material_catalog.create(globals())
        for widget in (body,navigation,tab_rule,status):widget.pack_forget()
        mat_page.pack(fill='both',expand=True)
        mat_page.load()
        refresh_undo()
    elif mat_page is not None:
        mat_page.pack_forget()
        navigation.pack(fill='x',padx=inset,pady=(px(7),0))
        tab_rule.pack(fill='x')
        body.pack(fill='both',expand=True)
        status.pack(fill='x',padx=inset,pady=(px(7),px(8)))
    section_active=value
    paint_sections()

def paint_sections():
    for value,control in section_buttons.items():
        button_style(control,'selected' if value==section_active else 'quiet')

brand=label(header,'ОКБСП',14,True)
brand.pack(side='left')
section_bar=frame(header,'header')
section_bar.pack(side='left',padx=(px(14),0))
section_buttons={}
for column,value in enumerate(('Крепёж','Материалы')):
    section_bar.columnconfigure(column,weight=1,uniform='sections')
    control=button(section_bar,value,lambda v=value:change_section(v))
    control.configure(font=font(14,True),highlightthickness=0,padx=px(12),pady=px(3))
    control.grid(row=0,column=column,sticky='ew',padx=(0,px(4)))
    section_buttons[value]=control
paint_sections()
def header_action(symbol,command,margin=5,right=0):
    box=frame(header,'header',width=px(29),height=px(29))
    box.pack(side='right',padx=(px(margin),px(right)),pady=px(7))
    box.pack_propagate(False)
    control=button(box,symbol,command)
    control.configure(font=('Segoe UI Symbol',-px(15)),padx=0,pady=0,highlightthickness=0)
    button_style(control,'quiet')
    control.pack(fill='both',expand=True)
    return control

settings_button=header_action('⚙',lambda:open_settings(),right=16)
theme_button=header_action('',lambda:toggle_theme())
theme_button.bind('<Button-3>',lambda event:theme_menu(event.x_root,event.y_root))
theme_button.bind('<Shift-F10>',lambda event:theme_menu(theme_button.winfo_rootx(),
                                                      theme_button.winfo_rooty()+theme_button.winfo_height()))
def toggle_pin():
    pinned=not bool(w.attributes('-topmost'))
    w.attributes('-topmost',pinned)
    button_style(pin_button,'selected' if pinned else 'quiet')

pin_button=header_action('📌',toggle_pin)

# Лампочка: перетаскивание на деталь сборки меняет только прозрачность вставки.
lamp_solid=False
def lamp_percent():
    value=local_settings.read(local_settings.PREFERENCES,{}).get('dragTransparency',70)
    return value if isinstance(value,int) and 1<=value<=99 else 70

def toggle_lamp():
    global lamp_solid
    lamp_solid=not lamp_solid
    kit.decorate(lamp_button,'lamp_on' if lamp_solid else 'lamp',17)
    report(lamp_caption()+': перетащите лампочку на деталь в сборке')

def lamp_caption(item=None):
    return 'Непрозрачная' if lamp_solid else f'Прозрачность {lamp_percent()}%'

def set_lamp_percent(value):
    try:local_settings.set_option('dragTransparency',value)
    except OSError as error:return messagebox.showwarning('Прозрачность',str(error),parent=w)
    if lamp_solid:toggle_lamp()
    report(lamp_caption()+': перетащите лампочку на деталь в сборке')

def ask_lamp_percent():
    value=simpledialog.askinteger('Прозрачность','Прозрачность детали, % (1–99)',parent=w,
                                  initialvalue=lamp_percent(),minvalue=1,maxvalue=99)
    if value is not None:set_lamp_percent(value)

def lamp_menu(event):
    current=lamp_percent()
    steps=(20,30,40,50,60,70,80,90)
    menu=PopupMenu(lamp_button,colors)
    for value in steps:
        menu.add_command(f'{value}%'+('   ✓' if value==current else ''),lambda v=value:set_lamp_percent(v))
    menu.add_separator()
    menu.add_command('Другое…' if current in steps else f'Другое…   {current}%   ✓',ask_lamp_percent)
    menu.tk_popup(lamp_button.winfo_rootx(),lamp_button.winfo_rooty()+lamp_button.winfo_height())
    return 'break'

def drop_lamp(item,x,y):
    import kompas_drop
    percent=0 if lamp_solid else lamp_percent()
    try:
        found=kompas_drop.display_target((x,y))
        if found is None:return
        document,part=found
        undo=kompas_drop.set_transparency(document,part,percent)
        result=f'прозрачность {percent}%' if percent else 'непрозрачная'
        title=part.Name or 'Деталь'
        if undo:remember_change(f'{result} → {title}',undo)
        announce(f'{title}: '+(result if undo else 'уже '+result))
    except Exception as error:
        messagebox.showwarning('Прозрачность детали',str(error),parent=w)

lamp_button=header_action('',toggle_lamp,margin=10)
kit.decorate(lamp_button,'lamp',17)
if sys.platform=='win32':
    from catalog_drag import CatalogDrag
    lamp_drag=CatalogDrag(lamp_button,appearance,lamp_caption,drop_lamp,px(5))
    lamp_button.bind('<ButtonPress-1>',lambda event:lamp_drag.start(None,event))
    lamp_button.bind('<B1-Motion>',lambda event:lamp_drag.motion((event.x_root,event.y_root)))
    lamp_button.bind('<ButtonRelease-1>',lambda event:lamp_drag.release((event.x_root,event.y_root)) and None)
lamp_button.bind('<Button-3>',lamp_menu)
lamp_button.bind('<Shift-F10>',lamp_menu)

# Отмена назначений материала и прозрачности, пока программа открыта.
changes=[]
def announce(text,tone=blue):
    report(text,tone)
    if mat_page is not None:mat_page.notice(text)

def remember_change(caption,undo):
    changes.append((caption,undo))
    del changes[:-20]
    refresh_undo()

def refresh_undo():
    undo_header.configure(state='normal' if changes else 'disabled')
    if mat_page is not None:mat_page.show_undo(changes[-1][0] if changes else '')

def undo_change():
    import kompas_drop
    if not changes:return
    caption,undo=changes[-1]
    announce('КОМПАС-3D выполняет команду…')
    w.update_idletasks()
    try:
        try:result=undo()
        except kompas_drop.ChangedSince as changed:
            if not messagebox.askyesno('Отменить',f'{caption}\n\n{changed}\nВсё равно вернуть прежнее состояние?',parent=w):
                return announce('Отмена не выполнена')
            result=undo(True)
    except Exception as error:
        announce('Отмена не выполнена','error')
        if not messagebox.askyesno('Отменить',f'{caption}\n\n{error}\n\nУбрать это действие из списка отмены?',parent=w):return
        result=None
    changes.pop()
    refresh_undo()
    if result is not None:announce(f'Отменено: {caption}. {result}'.strip())

def undo_key(event):
    # Код клавиши Z не зависит от раскладки. В полях ввода Ctrl+Z остаётся за текстом.
    if event.keycode!=90 or event.state&1 or w.grab_current() is not None:return
    if event.widget.winfo_class() in ('Entry','TEntry','Text','TCombobox') and str(event.widget['state'])!='readonly':return
    undo_change()
    return 'break'

undo_header=header_action('↶',undo_change)
undo_header.configure(state='disabled')
w.bind('<Control-KeyPress>',undo_key,add='+')
label(header,('Общая база' if ROOT!=local_settings.APPLICATION else 'Локальная база')+'  ·  3.5.4',12,False,gray).pack(side='right')
header_rule=frame(w,'line',height=1)
header_rule.pack(fill='x')

body=panel(w,bg)
body.pack_configure(fill='both',expand=True)
body.columnconfigure(2,weight=1)
body.rowconfigure(0,weight=1)
side=frame(body)
side.grid(row=0,column=0,sticky='nsew',padx=(inset,0),pady=(px(12),0))
splitter=frame(body,'window',width=px(10),cursor='sb_h_double_arrow')
splitter.grid(row=0,column=1,sticky='ns',pady=(px(12),0))
splitter_mark=frame(splitter,'line',width=2,height=px(36),cursor='sb_h_double_arrow')
splitter_mark.place(relx=.5,rely=.5,anchor='center')
navigation=frame(w,bg)
navigation.pack(before=body,fill='x',padx=inset,pady=(px(7),0))
tab_rule=frame(w,'line',height=1)
tab_rule.pack(before=body,fill='x')
workspace_titles={'catalog':'Каталог','pick':'Подбор','favorites':'Избранное'}
workspace='catalog'
workspace_states={}
workspace_switching=False
MAX_TABS=5
active_tab=1
next_tab=2
browser_tabs={active_tab:workspace}
tab_widgets={}
search_job=None
search_bar=frame(side)
search_bar.pack(fill='x',padx=px(12),pady=(px(10),px(8)))
search_bar.columnconfigure(0,weight=1)
mode_bar=frame(search_bar)
mode_bar.grid(row=1,column=0,columnspan=2,sticky='ew',pady=(px(7),0))
mode_buttons={}
def choose_mode(key):
    switch_workspace('catalog' if key==workspace=='favorites' else key)

for col,key in enumerate(workspace_titles):
    star=key=='favorites'
    control=button(mode_bar,'☆' if star else workspace_titles[key],lambda k=key:choose_mode(k))
    control.configure(width=2 if star else 1,padx=px(3),pady=px(3),highlightthickness=0)
    if not star:control.configure(width=px(72),height=px(23))
    if star:control.configure(font=('Segoe UI Symbol',-px(18)),pady=0)
    else:mode_bar.columnconfigure(col,weight=1,uniform='modes')
    control.grid(row=0,column=col,sticky='nsew',padx=1,pady=1)
    mode_buttons[key]=control

def paint_modes():
    for key,control in mode_buttons.items():
        active=key==workspace
        button_style(control,'selected' if active else 'quiet')
        if key=='favorites':
            control.configure(text='★' if active else '☆')
            if active:
                gold='#efbe57' if appearance.mode=='dark' else '#94610a'
                control.configure(fg=gold,activeforeground=gold)

tab_search=tk.StringVar()
tab_search_entry=ttk.Entry(search_bar,textvariable=tab_search,font=font(13),width=10,style='Search.TEntry')
magnifier=appearance.paint(tk.Label(search_bar,bd=0,padx=0,pady=0),bg='surface')
magnifier.configure(image=kit.icon('search',colors['muted'],16))
magnifier.place(in_=tab_search_entry,relx=0,rely=.5,x=px(8),anchor='w')
tab_search_entry.grid(row=0,column=0,sticky='ew')
search_hint=label(search_bar,'Поиск в каталоге',12,False,gray)
appearance.paint(search_hint,bg='surface')
search_hint.place(in_=tab_search_entry,relx=0,rely=.5,x=px(30),anchor='w')
wire_search(tab_search_entry,magnifier,search_hint)
tab_search_entry.bind('<FocusIn>',lambda event:search_placeholder())
tab_search_entry.bind('<FocusOut>',lambda event:w.after_idle(search_placeholder))
search_clear=button(search_bar,'×',lambda:tab_search.set(''))
search_clear.configure(padx=px(6),pady=px(1))
search_clear.grid(row=0,column=1,sticky='nsew',padx=(px(4),0))
tab_search.trace_add('write',lambda *args:schedule_tab_search())

def mark_navigation(in_selection):
    paint_modes()
    draw_browser_tabs()

tab_nodes={}
tab_colors={}
locked_tabs=set()
tabs_file=local_settings.PROFILE/'Закреплённые вкладки.json'
def capture_tab():
    tree_preferences.remember_branches()
    workspace_states[(active_tab,workspace)]={
        'node':next(iter(tree.selection()),None),'scroll':tree.yview()[0],
        'branches':dict(tree_preferences.branch_state),'size':(d,l),
        'hardware':dict(hardware_last),'material':catalog_material.get(),'grade':catalog_grade.get(),
        'filters':tuple(var.get() for var in pick_filter_state),'kind':pick_kind,
        'execution':execution_box.get(),'parameterized':param_mode.get(),
        'own':tuple(field.get() for field in own_fields) if own_panel.winfo_manager() else (),
        'query':query.get(),'sort':(sort_field,sort_descending),'search':tab_search.get(),
    }

def save_tabs():
    capture_tab()
    data=[dict(mode=mode,color=tab_colors.get(key),state=workspace_states.get((key,mode),{}))
          for key,mode in browser_tabs.items() if key in locked_tabs]
    try:local_settings.write(tabs_file,data)
    except OSError as exc:report(str(exc))

def restore_tabs():
    global next_tab
    saved=resume.get('tabs') or local_settings.read(tabs_file,[])
    selected_tab=2
    if not isinstance(saved,list):return
    for entry in saved[:MAX_TABS]:
        if not isinstance(entry,dict) or entry.get('mode') not in workspace_titles or not isinstance(entry.get('state'),dict):continue
        key=next_tab
        next_tab+=1
        mode=entry['mode']
        state=entry['state']
        browser_tabs[key]=mode
        if entry.get('locked',True):locked_tabs.add(key)
        if entry.get('active'):selected_tab=key
        for other,other_state in entry.get('other',{}).items():
            workspace_states[key,other]=other_state
            tab_nodes[key,other]=other_state.get('node')
        color=entry.get('color')
        if color and re.fullmatch('#[0-9a-fA-F]{6}',str(color)):tab_colors[key]=color
        workspace_states[key,mode]=state
        tab_nodes[key,mode]=state.get('node')
    if len(browser_tabs)>1:
        activate_browser_tab(selected_tab)
        close_browser_tab(1)

def toggle_tab_lock(key):
    locked_tabs.symmetric_difference_update({key})
    order=sorted(browser_tabs.items(),key=lambda pair:pair[0] not in locked_tabs)
    browser_tabs.clear()
    browser_tabs.update(order)
    tab_widgets.clear()
    draw_browser_tabs()
    save_tabs()

def configure_tab_color(event,key):
    from tkinter import colorchooser
    from tree_preferences import swatches
    menu=PopupMenu(w,colors)
    menu.add_command('Открепить вкладку' if key in locked_tabs else 'Закрепить вкладку',lambda:toggle_tab_lock(key))
    palette=PopupMenu(w,colors)
    menu.add_cascade('Цвет вкладки',palette)
    def apply(value):
        if value:tab_colors[key]=value
        else:tab_colors.pop(key,None)
        draw_browser_tabs()
        if key in locked_tabs:save_tabs()
    def custom_color():
        _,value=colorchooser.askcolor(parent=w,title='Цвет вкладки',color=tab_colors.get(key,colors['selected']))
        if value:apply(value)
    palette.add_command('Без цвета',lambda:apply(None))
    for value in swatches():
        palette.add_command(value,lambda v=value:apply(v),swatch=value)
    palette.add_separator()
    palette.add_command('Другой цвет…',custom_color)
    menu.tk_popup(event.x_root,event.y_root)
    return 'break'

def tint_tab(key):
    from tree_preferences import readable_ink
    color=tab_colors.get(key)
    if color:
        name,close=tab_widgets[key]
        for widget in (name,close):
            widget.configure(bg=color,fg=readable_ink(color),activebackground=color,activeforeground=readable_ink(color))
        name.master.configure(bg=color)

def tab_caption(key):
    mode=browser_tabs[key]
    item=tab_nodes.get((key,mode))
    if item:
        caption=tree_preferences.labels.get(item) or tree_preferences.base_labels.get(item)
        if caption:return caption
    return workspace_titles[mode]

tab_layout_job=None
def fit_tab_title(key=None):
    global tab_layout_job
    if tab_layout_job is None:tab_layout_job=navigation.after_idle(layout_tabs)

def layout_tabs():
    global tab_layout_job
    tab_layout_job=None
    width=navigation.winfo_width()
    if width<=1 or not tab_widgets:return
    plus=navigation.grid_slaves(row=0,column=len(tab_widgets))[0]
    available=width-plus.winfo_reqwidth()-len(tab_widgets)*px(6)
    metrics=[]
    for key,(control,close) in tab_widgets.items():
        title=tab_caption(key)
        face=font(13,key==active_tab,'button')
        padding=close.winfo_reqwidth()+px(53)
        metrics.append((control,title,face,padding,max(px(136),padding+px(14)+face.measure(title))))
    lo,hi=0,max(item[-1] for item in metrics)
    while lo<hi:
        limit=(lo+hi+1)//2
        if sum(min(limit,item[-1]) for item in metrics)<=available:lo=limit
        else:hi=limit-1
    for i,(control,title,face,padding,requested) in enumerate(metrics):
        allocated=min(lo,requested)
        if face.measure(title)+padding>allocated:
            a,b=0,len(title)
            while a<b:
                mid=(a+b+1)//2
                if face.measure(title[:mid]+'…')<=allocated-padding:a=mid
                else:b=mid-1
            title=title[:a].rstrip()+'…'
        if control['text']!=title:control.configure(text=title)
        if navigation.grid_columnconfigure(i,'minsize')!=allocated:
            navigation.columnconfigure(i,minsize=allocated)

navigation.bind('<Configure>',fit_tab_title,add='+')

def sync_tab_title(event=None):
    item=next(iter(tree.selection()),None)
    identity=(active_tab,workspace)
    if event is None and identity in tab_nodes and tab_nodes[identity]==item:return
    tab_nodes[identity]=item
    for key in browser_tabs if event else (active_tab,):fit_tab_title(key)

def paint_tab(key):
    name,close=tab_widgets[key]
    selected=key==active_tab
    role='surface' if selected else 'window'
    ink='text' if selected else 'muted'
    name.configure(font=font(13,selected,'button'))
    tile=name.master
    appearance.paint(tile,bg='window')
    for control in (name,close):
        appearance.paint(control,bg=role,fg=ink,activebackground='hover',activeforeground='text')
    appearance.paint(tile.rule,bg='accent' if selected else 'window')
    tint_tab(key)
    kit.decorate(name,'tree',15)

def draw_browser_tabs():
    if tuple(tab_widgets)==tuple(browser_tabs):
        for key in tab_widgets:paint_tab(key)
        fit_tab_title()
        return
    for child in navigation.winfo_children():child.destroy()
    tab_widgets.clear()
    for column in range(MAX_TABS+1):
        navigation.columnconfigure(column,weight=0,minsize=0,uniform='')
    for column,(key,mode) in enumerate(browser_tabs.items()):
        selected=key==active_tab
        tile=frame(navigation,'line')
        tile.grid(row=0,column=column,sticky='ew',padx=(0,px(6)))
        navigation.columnconfigure(column,weight=0,minsize=px(65))
        tile.columnconfigure(0,weight=1)
        title=tab_caption(key)
        name=button(tile,title,lambda target=key:activate_browser_tab(target))
        name.configure(anchor='w',width=1,padx=px(9),pady=px(4),
                       font=font(13,selected,'button'),highlightthickness=0)
        appearance.paint(name,bg='selected' if selected else 'header',
                         fg='selected_text' if selected else 'text',activebackground='hover')
        name.grid(row=1,column=0,sticky='nsew',padx=(1,0))
        close=button(tile,'×',lambda target=key:close_browser_tab(target))
        tile._tab_edge='outer'
        name._tab_edge,close._tab_edge='left','right'
        if round_tab:tile.bind('<Configure>',round_tab,add='+')
        close.configure(padx=px(7),pady=px(5),highlightthickness=0)
        appearance.paint(close,bg='selected' if selected else 'header',fg='muted',
                         activebackground='hover')
        close.grid(row=1,column=1,sticky='ns',padx=(0,1))
        if key in locked_tabs:
            close.configure(text='📌',font=('Segoe UI Symbol',-px(13)),command=lambda k=key:activate_browser_tab(k))
        elif len(browser_tabs)==1:close.configure(state='disabled')
        tile.rowconfigure(2,minsize=px(2))
        tile.rule=frame(tile,'line')
        tile.rule.grid(row=2,column=0,columnspan=2,sticky='nsew')
        tab_widgets[key]=(name,close)
        paint_tab(key)
        for control in (name,close):control.bind('<Button-3>',lambda event,k=key:configure_tab_color(event,k))

    plus=button(navigation,'+',new_browser_tab)
    plus.configure(font=('Segoe UI Symbol',-px(17)),padx=px(10),pady=0,
                   state='normal' if len(browser_tabs)<MAX_TABS else 'disabled')
    plus.grid(row=0,column=len(browser_tabs),sticky='w')
    fit_tab_title()
style=appearance.style
def manager_styles():
    style.configure('Search.TEntry',padding=(px(29),px(4),px(5),px(4)),fieldbackground=colors['surface'])
    style.configure('Library.Treeview',font=font(13,role='tree'),indent=0,borderwidth=0,
                    rowheight=max(px(32),font(14,True,'tree').metrics('linespace')+px(8)))
    magnifier.configure(image=kit.icon('search',colors['muted'],16))
manager_styles()
style.configure('TCombobox',arrowsize=px(13))
style.configure('TEntry',padding=px(3))
style.configure('Catalog.Treeview',font=font(13,role='tree'),
                rowheight=max(px(30),font(14,True,'tree').metrics('linespace')+px(8)))
def report(text,tone=gray):
    if status['text']!=text:status.configure(text=text)
    if appearance.widgets[status].get('fg')!=tone:appearance.paint(status,fg=tone)
def refresh():
    try:
        subprocess.Popen([sys.executable,'--update'] if getattr(sys,'frozen',False) else [sys.executable,str(local_settings.APPLICATION/'Программа'/'update.pyw')])
        report('Обновление запущено…')
    except OSError as err:
        messagebox.showwarning('База крепежа',str(err),parent=w)

def export_fasteners():
    try:
        doc=app().ActiveDocument
        rows=export_excel.collect(doc)
        if not rows:
            messagebox.showinfo('Крепёж из сборки','Крепёж в сборке не найден.',parent=w)
            return
        target=filedialog.asksaveasfilename(parent=w,title='Сохранить крепёж сборки',defaultextension='.xlsx',filetypes=[('Книга Excel','*.xlsx')],initialfile=Path(doc.Name).stem+' — крепёж.xlsx')
        if not target:return
        count=export_excel.save_xlsx(target,doc.Name,rows)
        report(f'Excel сохранён · {count} позиций · {sum(row[3] for row in rows)} шт.',blue)
        try:
            os.startfile(target)
        except OSError as exc:
            messagebox.showwarning('Файл Excel сохранён',f'{target}\nWindows не смогла открыть файл: {exc}',parent=w)
    except Exception as exc:
        messagebox.showerror('Крепёж из сборки',str(exc),parent=w)
side_actions=frame(side)
side_actions.pack(side='bottom',fill='x',padx=px(12),pady=(px(8),inset))
button(side_actions,'Крепёж из сборки в Excel',export_fasteners).pack(fill='x',pady=(0,px(6)))
refresh_button=button(side_actions,'Актуализировать библиотеку',refresh)
button_style(refresh_button,'quiet')
refresh_button.pack(fill='x')
def scrolled(parent,**options):
    holder=frame(parent)
    holder.pack(fill='both',expand=True)
    view=ttk.Treeview(holder,selectmode='browse',style='Catalog.Treeview',**options)
    vertical=ttk.Scrollbar(holder,orient='vertical',command=view.yview)
    horizontal=ttk.Scrollbar(holder,orient='horizontal',command=view.xview)
    scroll_state={}
    fade_job=None
    def fade():
        nonlocal fade_job
        fade_job=None
        for bar in (vertical,horizontal):bar.state(('alternate',))
    def reveal(event=None):
        nonlocal fade_job
        for bar in (vertical,horizontal):
            if bar.instate(('alternate',)):bar.state(('!alternate',))
        if fade_job is not None:holder.after_cancel(fade_job)
        fade_job=holder.after(1100,fade)
    for control in (view,vertical,horizontal):
        control.bind('<Enter>',reveal,add='+')
        control.bind('<Motion>',reveal,add='+')
    def track(bar,first,last):
        if scroll_state.get(bar)==(first,last):return
        scroll_state[bar]=(first,last)
        visible=float(first)>0 or float(last)<1
        if visible:
            bar.set(first,last)
            if not bar.winfo_manager():bar.grid()
            reveal()
        elif bar.winfo_manager():bar.grid_remove()
        if view is globals().get('tree') and 'tree_preferences' in globals():
            tree_preferences.refresh_stars_later()
    def update_horizontal(first,last):track(horizontal,first,last)
    def update_vertical(first,last):track(vertical,first,last)
    view.configure(yscrollcommand=update_vertical,xscrollcommand=update_horizontal)
    vertical.grid(row=0,column=1,sticky='ns')
    horizontal.grid(row=1,column=0,sticky='ew')
    view.grid(row=0,column=0,sticky='nsew')
    holder.columnconfigure(0,weight=1)
    holder.rowconfigure(0,weight=1)
    holder.bind('<Destroy>',lambda e:holder.after_cancel(fade_job) if fade_job is not None else None,add='+')
    return view
window_settings=local_settings.local_file('Размер окна.json')
try:
    window_size=json.loads(window_settings.read_text('utf8'))
except (OSError,ValueError):
    window_size={}
tree_width=window_size.get('tree',252)
treebox=frame(side,width=px(tree_width),height=px(200))
treebox.pack(fill='both',expand=True,padx=px(12))
treebox.pack_propagate(False)
tree=scrolled(treebox,show='tree',columns=('favorite',),height=6)
tree.column('#0',width=px(204),stretch=True)
tree.column('favorite',width=px(28),minwidth=px(25),stretch=False,anchor='center')
tree.tag_configure('section',font=font(14,True,'tree'))
kit.setup_tree(tree)
tree_preferences=TreePreferences(tree,local_settings.local_file('Дерево.json'),appearance,report,px(5))
tree_preferences.inherit_colors=local_settings.read(local_settings.PREFERENCES,{}).get('inheritTreeColors',False)
content=frame(body)
content.grid(row=0,column=2,padx=(px(2),inset),pady=(px(12),0),sticky='nsew')

def save_window_size():
    if w.state()!='normal':return
    data={'width':round(w.winfo_width()/scale),'height':round(w.winfo_height()/scale),
          'tree':tree_width}
    try:
        personal.write_json(window_settings,data)
    except OSError:
        pass

def fit_tree_width():
    available=max(px(220),w.winfo_width()-px(515))
    target=min(px(tree_width),available)
    if treebox.winfo_reqwidth()!=target:treebox.configure(width=target)

def drag_splitter(event):
    global tree_width
    tree_width=max(220,round((event.x_root-side.winfo_rootx()-px(24))/scale))
    fit_tree_width()

for grip in (splitter,splitter_mark):
    grip.bind('<B1-Motion>',drag_splitter)
    grip.bind('<ButtonRelease-1>',lambda event:save_window_size())

from functools import lru_cache

@lru_cache(maxsize=2048)
def label_width(section,text):
    return font(14 if section else 13,section,'tree').measure(text)

column_job=None
def schedule_columns(event=None):
    global column_job
    if column_job is None:column_job=w.after_idle(fit_tree_columns)

def fit_tree_columns(event=None):
    global column_job
    if column_job is not None:
        w.after_cancel(column_job)
        column_job=None
    required=px(115)
    pending=[(item,0) for item in tree.get_children()]
    while pending:
        item,depth=pending.pop()
        children=tree.get_children(item)
        width=label_width(bool(children),tree.item(item,'text'))
        required=max(required,width+px(14*depth+(42 if children else 30)))
        if children and tree.item(item,'open'):
            pending.extend((child,depth+1) for child in children)
    width=max(required,tree.winfo_width()-px(29))
    if tree.column('#0','minwidth')!=required or tree.column('#0','width')!=width:
        tree.column('#0',minwidth=required,width=width,stretch=True)

for sequence in ('<<TreeviewOpen>>','<<TreeviewClose>>','<<TreeLabelsChanged>>'):
    tree.bind(sequence,schedule_columns,add='+')
main=frame(content)
main.grid(row=0,column=0,sticky='nsew')
empty=frame(content)
empty_title=label(empty,'',21,True,role='heading')
empty_title.pack(pady=(px(80),px(10)))
hint=label(empty,'',14,False,gray)
hint.pack()
row=panel(main)
family=FAMILY
family_title=CopyableHeading(row,'DIN 912 TX',21,True,role='heading')
family_title.pack(side='left',fill='x',expand=True,padx=px(16),pady=px(10))
family_text=label(row,'',13,False,gray)
family_text.pack(side='right',padx=px(16))
cv=tk.Canvas(main,width=px(486),height=px(164),highlightthickness=1)
appearance.paint(cv,bg='drawing',highlightbackground='line',highlightcolor='line')
cv.pack(padx=inset,fill='x')
note_rows={}
note_stamp=None
note_problem=''
def load_notes():
    global note_rows,note_stamp,note_problem
    try:
        note_stamp=notes.stamp()
        _,note_rows=notes.read()
        note_problem=''
    except Exception as exc:
        note_problem='Проверьте «Подсказки.md» — '+str(exc)
display_names=component_names.read()
def edit_note(key):
    global display_names
    dialog=notes.edit(w,key,appearance)
    if dialog:
        w.wait_window(dialog)
        display_names=component_names.read()
        refresh_notes()
        if selection_active:refresh_pick_preview()
        elif main.winfo_manager():update_catalog_material()
        elif hardware_panel.winfo_manager():refresh_hardware()
        elif custom.winfo_manager():show_details()
class NoteBar:
    def __init__(self,parent,side='top'):
        self.key=None
        self.pair=None
        self.reference=''
        holder=self.holder=frame(parent,pale,width=px(486),height=self.required_height())
        holder.pack(side=side,padx=px(16),pady=(px(4),0),fill='x')
        holder.pack_propagate(False)
        tools=frame(holder,pale)
        tools.pack(side='right',padx=(0,px(7)))
        self.mass=label(tools,'',12,True)
        self.edit=button(tools,'Редактировать компонент',lambda:edit_note(self.key))
        self.edit.configure(font=font(12,True,'button'),pady=px(4))
        appearance.paint(self.edit,bg=pale,fg='selected_text',highlightbackground=pale)
        self.edit.pack(side='bottom')
        self._init_text(holder)
    def set_mass(self,standard=None,diam=None,length=None,pair=None):
        from model_mass import GRAMS
        grams=GRAMS.get((standard,diam,length))
        if grams is None:
            self.mass.pack_forget()
            return
        if pair and pair[0]!='A4':
            shared=materials.shared_choices().get(pair[0])
            density=shared['density'] if shared else materials.DESIGNATIONS[pair[0]][1]
            grams*=density/materials.DESIGNATIONS['A4'][1]
        value=f'{grams:.3f}'.rstrip('0').rstrip('.').replace('.',',')
        self.mass.configure(text='Масса '+value+' г')
        if not self.mass.winfo_manager():self.mass.pack(side='top')
    def _init_text(self,holder):
        text_holder=frame(holder,pale)
        text_holder.pack(side='left',expand=True,fill='both',padx=(px(9),0),pady=px(3))
        text_holder.columnconfigure(0,weight=1)
        text_holder.rowconfigure(0,weight=1)
        self.view=tk.Text(text_holder,height=2,width=1,wrap='word',font=font(13,role='description'),
                          bd=0,highlightthickness=0,state='disabled',cursor='xterm',exportselection=True)
        appearance.paint(self.view,bg=pale,fg=navy,selectbackground='selected',selectforeground='selected_text')
        self.scroll=ttk.Scrollbar(text_holder,orient='vertical',command=self.view.yview)
        self.view.grid(row=0,column=0,sticky='nsew')
        self.view.configure(yscrollcommand=self.scroll_text)
        self.view.bind('<Double-1>',lambda e:edit_note(self.key) if self.key else None)
    def required_height(self):
        return max(px(61),3*font(13,role='description').metrics('linespace')+px(7))
    def scroll_text(self,first,last):
        self.scroll.set(first,last)
        if float(first)>0 or float(last)<1:
            self.scroll.grid(row=0,column=1,sticky='ns')
        else:
            self.scroll.grid_remove()
    def show(self,key,pair=None,reference=''):
        self.reference=reference
        self.key=key
        self.pair=pair
        enabled='normal' if key else 'disabled'
        if self.edit['state']!=enabled:self.edit.configure(state=enabled)
        text=note_problem or (note_rows[key][2] if key in note_rows else '')
        if pair and pair not in (materials.DEFAULT,('A4','70')) or reference:
            text='\n'.join(line for line in text.splitlines()
                           if not line.startswith(('Момент A4-70, сухая резьба ≤ ','Момент A4-70 ≤ ')))
        text=re.sub(r',?\s*сухая резьба', '', text, flags=re.IGNORECASE)
        if reference:text='\n'.join(filter(None,(text,reference)))
        metric=font(13,role='description')
        if '\n' not in text and '  ·  Фаска ' in text and metric.measure(text)>px(385):
            text=text.replace('  ·  Фаска ','\nФаска ',1)
        display_state=(text,bool(key))
        if getattr(self,'_last_display',None)==display_state:return
        self._last_display=display_state
        appearance.paint(self.view,fg=navy if text else gray)
        self.view.configure(state='normal')
        self.view.delete('1.0','end')
        self.view.insert('1.0',text or ('Добавьте подсказку к этому исполнению' if key else ''))
        self.view.configure(state='disabled',height=min(3,max(1,text.count('\n')+1)))
        self.view.yview_moveto(0)
def refresh_notes():
    load_notes()
    index_note_search()
    if tab_search.get().strip():schedule_tab_search()
    for bar in (builtin_note,custom_note,pick_note,hardware_note):bar.show(bar.key,bar.pair,bar.reference)
load_notes()
builtin_note=NoteBar(main)
def family_drive(fam):
    if fam.get('crossSocket'):return 'Крест'
    return 'HEX' if fam.get('hexSocket') else 'TORX'

def draw(d,l,cv=cv,spec=None,drive_type=None,head_type=None,set_point=None):
    if spec is None:
        spec=ROWS[family['folder']][d]
        set_point=family.get('setPoint')
    drive_type=drive_type or family_drive(family)
    head_type=head_type or ('Без головки' if set_point else 'Потайная' if family.get('countersunk') else 'Полукруглая' if spec.get('radiusMm') else 'Цилиндр')
    coords,size_px,drawing_font=viewport.layout(
        cv,px,font,lambda:draw(d,l,cv,spec,drive_type,head_type,set_point))
    mini=getattr(cv,'thumbnail',False)
    def line(*a,c=gray,**kw):
        if not (mini and c=='dim'):cv.create_line(*coords(a),fill=colors[c],**kw)
    def poly(a,c):cv.create_polygon(*coords(a),outline=colors['edge'],fill=colors[c],width=size_px(1))
    def txt(x,y,t):
        if not mini:cv.create_text(*coords((x,y)),text=t,font=drawing_font(13,True),fill=colors['dim'])
    def ring(r,col):cv.create_oval(*coords([62-r,85-r,62+r,85+r]),fill=colors[col],outline=colors['edge'])
    headless=head_type=='Без головки'
    dk=spec['headMm']
    head=spec.get('heightMm',d)
    rounded=spec.get('radiusMm')
    countersunk=head_type=='Потайная'
    def outside(x1,y1,x2,y2,tag):
        line(x1,y1,x2,y2,c='dim',tags=(tag,))
        for a,b,sign in ((x1,y1,-1),(x2,y2,1)):
            line(a+sign*14,b,a,b,c='dim',arrow='last',arrowshape=tuple(size_px(n) for n in (8,9,3)),tags=(tag+'_arrow',))
    ring(50,'face' if headless else 'rim')
    if not headless:
        flat=50*spec['flatMm']/dk if 'domeMm' in spec else 50-100*rounded/dk if rounded else 46
        ring(flat,'face')
    drive=spec['drive']
    if drive_type=='HEX':
        radius=100*drive['diameterMm']/(dk*math.sqrt(3))
        points=[]
        for j in range(6):
            angle=j*math.pi/3
            points.extend((62+radius*math.cos(angle),85+radius*math.sin(angle)))
    elif drive_type=='TORX':
        # Radii and centre distances in units of the model's tx variable.
        tip,root=.05,.3074074077382
        a=.5-tip
        b=a*math.cos(math.pi/6)+math.sqrt((tip+root)**2-(a/2)**2)
        def center(i):return (a if i%2==0 else b)*complex(math.cos(math.radians(i*30+15)),math.sin(math.radians(i*30+15)))
        points=[]
        for j in range(12):
            u=center(j)
            def ang(k):
                v=center(k)-u
                return math.atan2(v.imag,v.real)
            start=ang(j-1);span=(ang(j+1)-start)%(2*math.pi)
            if j%2:span-=2*math.pi
            for n in range(18):
                q=start+span*n/18
                z=(u+(tip if j%2==0 else root)*complex(math.cos(q),math.sin(q)))*100*drive['diameterMm']/dk
                points.extend([62+z.real,85+z.imag])
    if drive_type in ('HEX','TORX'):
        poly(points,'socket')
    elif drive_type=='Крест' and 'wingMm' in drive:
        half=drive['wingMm']/2
        end=math.sqrt((drive['diameterMm']/2)**2-half**2)
        land=min(half*1.35,(end+half)/2)
        points=[]
        for i in range(4):
            for a,b in ((end,-half),(end,half),(land,half),(half,land)):
                point=complex(a,b)*1j**i*100/dk
                points.extend((62+point.real,85+point.imag))
        poly(points,'socket')
    elif drive_type in ('Прямой','Крест'):
        line(35,85,89,85,c='socket',width=size_px(8))
        if drive_type=='Крест':line(62,58,62,112,c='socket',width=size_px(8))
    drive_label=drive_type
    if drive_type=='HEX':drive_label='HEX '+lib.fmt(drive['keyMm'])
    elif drive_type=='TORX':drive_label='TORX '+drive['name']
    elif drive_type=='Крест' and 'wingMm' in drive:drive_label=drive['name']
    txt(62,149,drive_label)
    cv.addtag_withtag('pick_drive','all')
    centerlines(cv,62,85,50,colors['axis'],size_px,coords)
    if not headless and not mini:
        diameter_span(cv,(62,85),50,(121,26),40,colors['dim'],size_px,
                      ('head_diameter','diameter_arrow','pick_head'),coords)
        txt(141,13,'Ø'+lib.fmt(dk))
    if headless:
        scale_mm=min(22,268/l,75/d)
        radius=d*scale_mm/2
        x=313-l*scale_mm/2
        end=626-x
        y=82
        tip=spec.get('pointMm',d*.67)*scale_mm/2
        angle=point_angle(spec,l) if set_point=='cone' else 90
        shoulder=end-(radius-tip)/math.tan(math.radians(angle/2))
        upper=[x,y-radius,shoulder,y-radius,end,y-tip]
        if set_point=='dog':
            step=end-spec['dogLength']*scale_mm
            shoulder=step-.12*scale_mm
            upper=[x,y-radius,shoulder,y-radius,step,y-radius+.12*scale_mm,step,y-tip,end,y-tip]
        lower=[v for i in range(len(upper)-2,-1,-2) for v in (upper[i],2*y-upper[i+1])]
        cv.create_polygon(*coords(upper+lower),outline=colors['edge'],
                          fill=colors['shaft'],tags=('pick_diameter',))
        if set_point=='dog':
            line(step,y-tip,step,y+tip,tags=('dog_point',))
            line(step,y-radius,step,31,c='dim')
            line(end,y-tip,end,31,c='dim')
            outside(step,34,end,34,'dog_length')
            txt((step+end)/2,22,lib.fmt(spec['dogLength']))
        elif set_point=='cup':
            r=spec['cupMm']*scale_mm/2
            line(end,y-r,end-r/math.sqrt(3),y,end,y+r,dash=(4,2),tags=('cup_point',))
            line(end-r/math.sqrt(3),y,end-16,31,end-48,31,c='dim',arrow='first',
                 arrowshape=tuple(size_px(n) for n in (7,8,3)),tags=('cup_angle',))
            txt(end-32,20,'120°')
        thread=min(radius*.2,3)
        for sign in (-1,1):
            line(x,y+sign*(radius-thread),shoulder,y+sign*(radius-thread),tags=('pick_diameter',))
        line(x-8,y,end+8,y,c='axis',dash=(7,3,2,3),tags=('pick_diameter',))
        if not mini:cv.create_text(*coords((223,20)),text='Без головки',font=drawing_font(12,True),
                       fill=colors['dim'],tags=('pick_head',))
        inner=50*(1-thread/radius)
        cv.create_arc(*coords((62-inner,85-inner,62+inner,85+inner)),start=85,extent=270,
                      style='arc',outline=colors['edge'],tags=('thread_arc','pick_diameter'))
        if mini:return
        diameter_span(cv,(62,85),50,(121,26),40,colors['dim'],size_px,
                      ('thread_diameter','pick_diameter'),coords)
        cv.create_text(*coords((141,13)),text='М'+lib.fmt(d),font=drawing_font(13,True),
                       fill=colors['dim'],tags=('thread_label','pick_diameter'))
        line(x,y+radius+2,x,141,c='dim')
        line(end,y+tip+2,end,141,c='dim')
        outside(x,136,end,136,'length_line')
        txt(313,149,f'{l} мм')
        return
    shank=max(.3,l-head) if countersunk else l
    total=head+shank
    k=min(13,268/total,90/dk);h=dk*k/2;r=d*k/2
    x=313-total*k/2;y=82;u=x+head*k;v=u+shank*k
    old_items=set(cv.find_all())
    if countersunk:
        rim=u-(h-r)
        poly([x,y-h,rim,y-h,u,y-r,u,y+r,rim,y+h,x,y+h],'head')
    elif 'domeMm' in spec:
        radius=spec['domeMm']*k
        flat=spec['flatMm']*k/2
        center=x+math.sqrt(radius**2-flat**2)
        contour=[u,y-h]
        for sign in (-1,1):
            for i in range(16):
                position=i if sign<0 else 15-i
                z=h+(flat-h)*position/15
                contour.extend([center-math.sqrt(radius**2-z**2),y+sign*z])
        poly(contour+[u,y+h],'head')
    elif rounded:
        radius=rounded*k
        contour=[u,y-h]
        for sign in (-1,1):
            for i in range(13):
                angle=math.pi/2*(i if sign<0 else 12-i)/12
                contour.extend([x+radius*(1-math.sin(angle)),y+sign*(h-radius+radius*math.cos(angle))])
        poly(contour+[u,y+h],'head')
    else:
        poly([x,y-h+3,x+3,y-h,u,y-h,u,y+h,x+3,y+h,x,y+h-3],'head')
    for item in set(cv.find_all())-old_items:
        cv.addtag_withtag('pick_head',item)
    old_items=set(cv.find_all())
    bevel=min(3,r,(v-u)/3)
    poly([u,y-r,v-bevel,y-r,v,y-r+bevel,v,y+r-bevel,v-bevel,y+r,u,y+r],'shaft')
    line(u,y-r+bevel,v,y-r+bevel);line(u,y+r-bevel,v,y+r-bevel)
    tx=u+(v-bevel-u)*.65
    knee=max(u+24,tx+15)
    line(tx,y-r,knee,30,knee+36,30,c='dim',arrow='first',
         arrowshape=tuple(size_px(n) for n in (7,8,3)),tags=('thread_diameter',))
    txt(knee+18,18,'М'+lib.fmt(d))
    for item in set(cv.find_all())-old_items:
        cv.addtag_withtag('pick_diameter',item)
    line(x-9,y,v+10,y,c='axis',dash=(7,3,2,3))
    if mini:return
    datum=x if countersunk else u
    line(datum,y+h+2,datum,141);line(v,y+r+4,v,141);outside(datum,136,v,136,'length_line')
    txt((datum+v)/2,149,f'{l} мм')
    # Head diameter and height, shown on the side view.
    dimy=26
    cap_radius=flat if 'domeMm' in spec else h-(rounded*k if rounded else 0)
    line(x,y-cap_radius-2,x,dimy-3,c='dim')
    line(u,y-r if countersunk else y-h-2,u,dimy-3,c='dim',tags=('height_extension_at_shank',))
    outside(x,dimy,u,dimy,'height_line')
    cv.create_text(*coords(((x+u)/2,dimy-14)),text=lib.fmt(head),font=drawing_font(13,True),
                   fill=colors['dim'],tags=('height_label',))
def section(t):
    label(main,t,13,True).pack(anchor='w',padx=px(16),pady=(px(6),px(5)))
    f=frame(main);f.pack(fill='x',padx=px(14))
    return f
d,l=3,10
def family_caption(family,spec):
    point=family.get('setPoint')
    return ({'flat':'Плоский конец','cone':'Конический конец','dog':'Цилиндрический конец','cup':'Засверленный конец'}[point] if point else
             (family.get('headType') or ('Потайная' if family.get('countersunk') else 'Полукруглая'
                                        if spec.get('radiusMm') else 'Цилиндрическая'))+' головка')

def original_caption(key):
    if key in FAMILIES:
        fam=FAMILIES[key]
        return family_caption(fam,fam['files'][0])
    spec=next((r['hardware'] for r in groups.get(key,()) if r.get('hardware')),None)
    if not spec:return ''
    return {'ГОСТ 10450-78':'Уменьшенная шайба','ГОСТ 11371-78':'Плоская шайба',
            'ГОСТ 6958-78':'Увеличенная шайба','ГОСТ 6402-70':'Пружинная шайба',
            'ГОСТ 3128-70':'Цилиндрический штифт','DIN 934':'Шестигранная гайка',
            'DIN 439':'Низкая гайка','DIN 985':'Самоконтрящаяся гайка',
            'ГОСТ Р ИСО 4014-2013':'Неполная резьба','ГОСТ Р ИСО 4017-2013':'Полная резьба'}.get(spec['standard'],'')

import standard_captions as captions
try:
    caption_stamp=captions.stamp()
    shared_captions=captions.read()
except (OSError,ValueError):
    caption_stamp,shared_captions=False,{}

def caption_id(key):
    if key.startswith('user:standard:'):return key
    if key in FAMILIES:
        fam=FAMILIES[key]
        return 'Копия/'+key if fam.get('sourceFolder') else fam['name']
    return next((r['hardware']['standard'] for r in groups.get(key,()) if r.get('hardware')),None)

def card_detail(key):
    return shared_captions.get(caption_id(key)) or original_caption(key)

def visible_caption(key):
    return card_detail(key) or ('Добавить описание' if key.startswith('user:standard:') else '')

def mass_standard(fam):
    return FAMILIES.get(fam.get('sourceFolder'),fam)['name']

def choose(diam,length):
    global d,l
    d=diam
    specs=ROWS[family['folder']]
    family_title.configure(text=tree.item(family['folder'],'text') if tree.exists(family['folder']) else family['name'])
    caption=card_detail(family['folder'])
    if family_text['text']!=caption:family_text.configure(text=caption)
    lengths=sorted(specs[d]['lengthsMm'])
    l=length if length in lengths else lengths[0]
    diameter_strip.show(sorted(specs),d)
    length_strip.show(lengths,l)
    update_catalog_material()
    report('Выберите винт и укажите точку в сборке мышью')
    draw(d,l)
def size_menu(event,values,current,format_value,choose_value):
    if not values:return 'break'
    menu=PopupMenu(event.widget,colors)
    limit=max(6,min(22,(w.winfo_screenheight()-px(110))//px(32)))
    def populate(target,options):
        if len(options)>limit:
            step=max(limit,(len(options)+limit-1)//limit)
            for start in range(0,len(options),step):
                group=options[start:start+step]
                child=PopupMenu(event.widget,colors)
                mark='✓ ' if current in group else '   '
                caption=str(format_value(group[0]))
                if len(group)>1:caption+=' … '+str(format_value(group[-1]))
                target.add_cascade(mark+caption,child)
                populate(child,group)
        else:
            for value in options:
                mark='✓ ' if value==current else '   '
                target.add_command(mark+str(format_value(value)),lambda v=value:choose_value(v))
    populate(menu,list(values))
    menu.tk_popup(event.x_root,event.y_root)
    return 'break'

class SizeStrip:
    def __init__(self,parent,format_value,on_select):
        self.format_value=format_value
        self.on_select=on_select
        self.values=[]
        self.index=0
        self.cells=[]
        self.arrows=[]
        self.compact=False
        for step,symbol,row in ((-1,'▴',0),(1,'▾',6)):
            arrow=button(parent,symbol,lambda offset=step:self.move(offset))
            arrow.configure(font=('Segoe UI Symbol',-px(15)),pady=0,padx=0,width=4)
            appearance.paint(arrow,bg='surface',fg='selected_text',
                             highlightbackground='surface',activebackground='hover')
            arrow.grid(row=row,column=0,pady=px(1))
            self.arrows.append(arrow)
            for event_name in ('<MouseWheel>','<Button-4>','<Button-5>'):
                arrow.bind(event_name,self.wheel)
        for i in range(5):
            cell=label(parent,'',16,True,gray,width=7,pady=px(3),highlightthickness=1)
            cell.grid(row=i+1,column=0,sticky='ew',pady=px(2))
            cell.bind('<Button-1>',lambda e,offset=i-2:self.move(offset))
            for event_name in ('<MouseWheel>','<Button-4>','<Button-5>'):
                cell.bind(event_name,self.wheel)
            self.cells.append(cell)
        for control in (parent,*self.cells,*self.arrows):
            control.bind('<Button-3>',self.menu)
    def menu(self,event):
        if not self.values:return 'break'
        def select(value):
            if value in self.values:self.move(self.values.index(value)-self.index)
        return size_menu(event,self.values,self.values[self.index],self.format_value,select)
    def show(self,values,selected):
        values=list(values)
        if values==self.values and self.values and self.values[self.index]==selected:return
        self.values=values
        self.index=self.values.index(selected)
        for i,cell in enumerate(self.cells):
            pos=self.index+i-2
            valid=0<=pos<len(self.values)
            text=self.format_value(self.values[pos]) if valid else ''
            state=(valid,text)
            if getattr(cell,'_display',None)==state:continue
            cell._display=state
            active=i==2
            distance='near' if abs(i-2)==1 else 'far'
            appearance.paint(cell,bg='selected' if active else 'size_'+distance if valid else 'surface',
                             fg='selected_text' if active else 'ink_'+distance,
                             highlightbackground='focus' if active else 'surface')
            cell.configure(text=text,
                           font=font(23 if active else 16 if distance=='near' else 14,True),
                           cursor='hand2' if valid else '')
        self.arrows[0].configure(state='normal' if self.index>0 else 'disabled')
        self.arrows[1].configure(state='normal' if self.index<len(self.values)-1 else 'disabled')

    def set_compact(self,enabled):
        if self.compact==enabled:return
        self.compact=enabled
        for cell in (self.cells[0],self.cells[-1]):
            if enabled:cell.grid_remove()
            else:cell.grid()
    def move(self,offset):
        pos=max(0,min(len(self.values)-1,self.index+offset))
        if self.values and pos!=self.index:self.on_select(self.values[pos])
    def wheel(self,event):
        self.move(-1 if event.num==4 or getattr(event,'delta',0)>0 else 1)
        return 'break'
catalog_material=tk.StringVar(value='A4')
catalog_grade=tk.StringVar(value=materials.NO_CLASS)

def material_fields(parent,material,grade):
    row=frame(parent)
    row.pack(fill='x',padx=inset,pady=(px(6),0))
    for column in (0,1):
        row.columnconfigure(column,weight=1,uniform='material')
    controls=[]
    for col,(caption,value) in enumerate((('Материал',material),('Класс прочности / твёрдости',grade))):
        padding=(0,px(4)) if col==0 else (px(4),0)
        label(row,caption,12,True).grid(row=0,column=col,sticky='w',padx=padding)
        field=ttk.Combobox(row,textvariable=value,state='readonly',font=font(13),width=10)
        field.grid(row=1,column=col,sticky='ew',padx=padding,pady=(px(3),0))
        controls.append(field)
    return controls

catalog_material_box,catalog_grade_box=material_fields(main,catalog_material,catalog_grade)

def catalog_pair():
    current=(catalog_material.get(),catalog_grade.get())
    if current[0] in materials.shared_choices():return current[0],materials.NO_CLASS
    return current if current in materials.options(family) else materials.DEFAULT

def update_catalog_material(*args):
    pairs=materials.options(family)
    if catalog_material.get() in materials.shared_choices():pairs+=((catalog_material.get(),materials.NO_CLASS),)
    allowed=list(dict.fromkeys(pair[0] for pair in pairs))
    if tuple(catalog_material_box['values'])!=tuple(allowed):
        catalog_material_box.configure(values=allowed,state='readonly' if len(allowed)>1 else 'disabled')
    if catalog_material.get() not in allowed:catalog_material.set(allowed[0])
    grades=[pair[1] for pair in pairs if pair[0]==catalog_material.get()]
    if tuple(catalog_grade_box['values'])!=tuple(grades):
        catalog_grade_box.configure(values=grades,state='readonly' if len(grades)>1 else 'disabled')
    if catalog_grade.get() not in grades:catalog_grade.set(grades[0])
    pair=catalog_pair()
    new_title=display_name(d,l,family,pair)
    if title_value.get()!=new_title:title_value.set(new_title)
    builtin_note.set_mass(mass_standard(family),d,l,pair)
    builtin_note.show(notes.builtin_key(d,l,family),pair,notes.torque_reference(d,family,pair))

def refresh_material_choices(previous):
    current={record['id']:choice for choice,record in materials.shared_choices().items()}
    def updated(value,fallback):
        row=previous.get(value)
        return current.get(row['id'],fallback) if row else value
    for state in workspace_states.values():
        if 'material' in state:
            state['material']=updated(state['material'],'A4')
    for variable,fallback in ((catalog_material,'A4'),(hardware_choice,materials.FROM_MODEL)):
        next_value=updated(variable.get(),fallback)
        if variable.get()!=next_value:variable.set(next_value)

def choose_shared_material(variable):
    choices=materials.shared_choices()
    dialog=tk.Toplevel(w)
    dialog.title('Материалы общей базы')
    dialog.transient(w)
    appearance.paint(dialog,bg='surface')
    query=tk.StringVar()
    entry=ttk.Entry(dialog,textvariable=query,width=75)
    wire_search(entry)
    dialog.bind('<Control-f>',lambda e:focus_search(entry,select=True))
    entry.pack(fill='x',padx=inset,pady=px(12))
    results=tk.Listbox(dialog,width=75,height=14,exportselection=False,bd=0)
    appearance.paint(results,bg='subtle',fg='text',selectbackground='selected',selectforeground='selected_text')
    results.pack(fill='both',expand=True,padx=inset)
    counter=label(dialog,'',12,False,gray)
    counter.pack(pady=px(4))
    favorites=set(local_settings.read(local_settings.PROFILE / ('Материалы-избранное-'+library_id+'.json'),[]))
    only_favorites=tk.BooleanVar()
    ttk.Checkbutton(dialog,text='★ Избранное',variable=only_favorites,command=lambda:filter_rows()).pack(anchor='w',padx=inset)
    indexed=[(name,materials.material_search_text(choices[name],name).casefold(),choices[name]['id'] in favorites)
             for name in sorted(choices)]
    def filter_rows(*_):
        words=query.get().casefold().split()
        only=only_favorites.get()
        found=[name for name,text,star in indexed if (star or not only) and materials.matches_material(text,words)]
        results.delete(0,'end')
        if found:results.insert('end',*found[:250])
        if found:results.selection_set(0)
        counter.configure(text=f'Найдено {len(found)}. Уточните поиск, если нужного материала нет в списке.' if len(found)>250 else f'Найдено {len(found)}')
    def select(event=None):
        if results.curselection():
            variable.set(results.get(results.curselection()[0]))
            dialog.destroy()
        return 'break'
    button(dialog,'Выбрать',select,True).pack(anchor='e',padx=inset,pady=px(8))
    query.trace_add('write',filter_rows)
    dialog.bind('<Escape>',lambda e:dialog.destroy())
    dialog.bind('<Return>',select)
    results.bind('<Double-Button-1>',select)
    filter_rows()
    dialog.update_idletasks()
    local_settings.place_window(dialog)
    appearance.apply_title_bar(dialog)
    if not dialog.winfo_viewable():dialog.wait_visibility()
    dialog.grab_set()
    entry.focus_set()
    focus_search(entry)

button(main,'Материал из общей базы…',lambda:choose_shared_material(catalog_material)).pack(anchor='e',padx=inset,pady=(px(12),0))
catalog_material_box.configure(postcommand=update_catalog_material)
catalog_material.trace_add('write',update_catalog_material)
catalog_grade.trace_add('write',update_catalog_material)

selectors=frame(main)
selectors.pack(pady=px(6),expand=True)
label(selectors,'Резьба',13,True).grid(row=0,column=0,pady=(0,px(5)))
label(selectors,'Длина, мм',13,True).grid(row=0,column=2,pady=(0,px(5)))
thread_list=frame(selectors);thread_list.grid(row=1,column=0)
length_list=frame(selectors);length_list.grid(row=1,column=2)
separator=frame(selectors,width=px(36))
separator.grid(row=1,column=1,sticky='ns')
label(separator,'×',24,True,blue).place(relx=0.5,rely=0.5,anchor='center')
diameter_strip=SizeStrip(thread_list,lambda n:'М'+lib.fmt(n),lambda n:choose(n,l))
length_strip=SizeStrip(length_list,str,lambda n:choose(d,n))
def display_name(diameter,length,fam,pair=materials.DEFAULT):
    return assembly_name(diameter,length,fam,pair,display_names).replace('2.5','2,5').replace('3.5','3,5').replace(' x ',' × ')

def assembly_name(diameter,length,fam,pair,names=None):
    default=materials.designation(name(diameter,length,fam),pair,fam)
    return component_names.format_name(component_names.builtin(fam,diameter),default,diameter,length,materials.label(pair,fam),names=names)

title_value=tk.StringVar()
title=copyable_name(main,title_value)
catalog_actions=frame(main)
catalog_actions.pack(side='bottom',fill='x',padx=inset,pady=(0,inset))
title.pack(before=builtin_note.holder,fill='x',padx=inset,pady=(px(7),px(2)))
def perform(diameter,length,insert,selected_family,pair):
    requested=assembly_name(diameter,length,selected_family,pair)
    if pair==materials.DEFAULT and requested==name(diameter,length,selected_family):
        return action(diameter,length,insert,selected_family)
    return materials.use(diameter,length,insert,selected_family,pair,requested)

def placement_folders(item):
    while item:
        if item.startswith(special):
            item=item[len(special):]
        yield item
        if tree.exists(item):
            item=tree.parent(item)
        elif item in FAMILIES:
            item=screw_folder(FAMILIES[item])
        else:
            item=item.rpartition('/')[0]


def placement_settings_dialog(item):
    try:
        settings=folder_placement.read()
    except (OSError,ValueError) as error:
        return messagebox.showwarning('Настройки вставки',str(error),parent=w)
    current=settings.get(item,{})
    folders=list(placement_folders(item))
    parents=folder_placement.inherited(settings,folders[1:])
    dialog=tk.Toplevel(w)
    dialog.title('Настройки вставки из папки')
    dialog.transient(w)
    dialog.resizable(False,False)
    appearance.paint(dialog,bg='surface')
    label(dialog,tree.item(item,'text'),17,True).pack(anchor='w',padx=inset,pady=(inset,px(6)))
    inherit='Из родительской папки'
    unchanged='Оставить как в КОМПАСе'
    options={}
    try:
        document=app().ActiveDocument
        layer_names=tuple(dict.fromkeys(layer.Name for layer in folder_placement.existing_layers(document) if layer.Name)) if document and document.DocumentType==5 else ()
    except Exception:
        layer_names=()
    for field,caption,values in (
        ('section','Раздел спецификации',folder_placement.SECTIONS),
        ('layer','Слой 3D',layer_names),
    ):
        label(dialog,caption,13,True).pack(anchor='w',padx=inset,pady=(px(7),px(3)))
        box=ttk.Combobox(dialog,width=42,values=(inherit,unchanged,*values))
        box.set((current[field] or unchanged) if field in current else inherit)
        box.pack(fill='x',padx=inset)
        options[field]=box
        if field in parents:
            label(dialog,'У родительской папки — '+parents[field],12,False,gray).pack(anchor='w',padx=inset)
    label(dialog,'Новый слой можно ввести по имени. КОМПАС создаст его при вставке.',12,False,gray,wraplength=px(360),justify='left').pack(anchor='w',padx=inset,pady=px(8))
    def save(event=None):
        data={}
        for field,box in options.items():
            value=box.get().strip()
            if value and value!=inherit:
                data[field]=None if value==unchanged else value
        try:
            folder_placement.write(item,data,current)
        except (OSError,ValueError) as error:
            messagebox.showwarning('Настройки вставки',str(error),parent=dialog)
            return 'break'
        dialog.destroy()
        return 'break'
    controls=frame(dialog)
    controls.pack(fill='x',padx=inset,pady=(0,inset))
    button(controls,'Сохранить',save,True).pack(side='right')
    button(controls,'Отмена',dialog.destroy).pack(side='right',padx=px(8))
    dialog.bind('<Escape>',lambda e:dialog.destroy())
    dialog.bind('<Return>',save)
    local_settings.place_window(dialog)
    appearance.apply_title_bar(dialog)
    dialog.grab_set()
    options['section'].focus_set()


def watch_placement(placement, completed, started=None):
    if not completed.is_set():
        if time.monotonic() < placement.deadline:
            w.after(120,watch_placement,placement,completed)
        return
    if started is None:started=time.monotonic()
    try:
        a=app()
        doc=a.ActiveDocument
        matches=placement.candidates(doc) if doc and doc.Reference==placement.document else []
    except Exception as error:
        if time.monotonic()-started<5:
            w.after(150,watch_placement,placement,completed,started)
            return
        report(f'Не удалось проверить вставку — {error}','error')
        return
    if len(matches)==1:
        labels,errors=placement.apply(a,doc,matches[0])
        report(' · '.join((*labels,*errors)) or 'Винт вставлен', 'error' if errors else blue)
        if errors:messagebox.showwarning('Настройки вставки','\n'.join(errors),parent=w)
    elif len(matches)>1:
        report('Обнаружено несколько вставленных компонентов. Настройки не применены.','error')
    elif time.monotonic()-started<5:
        w.after(150,watch_placement,placement,completed,started)


def run(insert,quick=None):
    if tree_job is not None:
        w.after_cancel(tree_job)
        commit_selection()
    if quick is None and selection_active and (pick_job is not None or search_job is not None):return
    report('КОМПАС-3D выполняет команду…')
    w.update_idletasks()
    placement=None
    def execute(folder,operation,*args,component_name=''):
        nonlocal placement
        settings=folder_placement.inherited(folder_placement.read(),placement_folders(folder)) if insert else {}
        placement=folder_placement.Placement(settings,component_name) if settings or component_name else None
        token=folder_placement.CURRENT_INSERT.set(placement)
        try:
            return operation(*args)
        finally:
            folder_placement.CURRENT_INSERT.reset(token)
    try:
        if quick is not None:
            active=app().ActiveDocument
            require(active and active.Reference==quick['target'],'Активная сборка изменилась. Перетащите позицию заново.')
            result=execute(quick['folder'],quick['operation'],*quick['args'],component_name=quick.get('name',''))
        elif selection_active:
            if pick_hardware_result:
                result=execute(pick_hardware_result['hardware']['folder'],use_catalog_row,pick_hardware_result,insert)
            else:
                require(pick_result,'Выберите стандарт и типоразмер для вставки.')
                diameter,length,selected_family=pick_result
                result=execute(selected_family['folder'],perform,diameter,length,insert,selected_family,pick_pair)
        elif own_panel.winfo_manager():
            result=execute(own_node(own_active),personal.use,own_active,active_card(),own_values() if insert else (),insert)
        elif hardware_panel.winfo_manager():
            result=execute(hardware_folder,use_catalog_row,hardware_row,insert)
        elif main.winfo_manager():
            result=execute(family['folder'],perform,d,l,insert,family,catalog_pair())
        else:
            picked=table.selection()
            require(picked,'Выберите модель из списка.')
            row=visible[int(picked[0])]
            result=execute(next(iter(tree.selection()),''),use_catalog_row,row,insert)
        report(result,blue)
        if insert:
            hwnd=quick['window'] if quick is not None else int(app().MainWindowHandle)
            if not w.attributes('-topmost'):
                w.iconify()
            ctypes.windll.user32.SetForegroundWindow(ctypes.c_void_p(hwnd))
            completed=threading.Event() if placement and placement.document else None
            threading.Thread(target=finalize_insert_after_click,args=(hwnd,completed),daemon=True).start()
            if completed is not None:
                placement.deadline=time.monotonic()+180
                w.after(120,watch_placement,placement,completed)
    except Exception as e:
        report('Команда не завершена','error')
        messagebox.showwarning('База крепежа',str(e),parent=w)
button(catalog_actions,'Открыть',lambda:run(False)).pack(side='left',padx=(0,px(8)),ipadx=px(18))
button(catalog_actions,'Вставить в сборку',lambda:run(True),True).pack(side='left',expand=True,fill='x')
footer=panel(w,bg)
footer.pack_configure(side='bottom',before=body)
status=label(footer,'',12,False,gray,anchor='w',wraplength=px(760))
status.pack(fill='x',padx=inset,pady=(px(7),px(8)))

def finalize_insert_after_click(hwnd,completed=None):
    """Confirm KOMPAS placement after the user's first viewport click."""
    import win32gui
    import win32process

    left=0x01
    keyup=0x0002
    if not win32gui.IsWindow(hwnd):return
    _,process_id=win32process.GetWindowThreadProcessId(hwnd)
    deadline=time.monotonic()+180
    # Do not treat the click that launched this window as the placement click.
    while time.monotonic()<deadline and (ctypes.windll.user32.GetAsyncKeyState(left)&0x8000):
        time.sleep(0.02)
    pressed=False
    while time.monotonic()<deadline:
        if ctypes.windll.user32.GetAsyncKeyState(0x1B)&0x8000:return
        down=bool(ctypes.windll.user32.GetAsyncKeyState(left)&0x8000)
        if down:
            pressed=True
        elif pressed:
            foreground=win32gui.GetForegroundWindow()
            hit=win32gui.WindowFromPoint(win32gui.GetCursorPos())
            if foreground and hit and all(win32process.GetWindowThreadProcessId(handle)[1]==process_id
                                          for handle in (foreground,hit)):
                ctypes.windll.user32.keybd_event(0x0D,0,0,0)
                ctypes.windll.user32.keybd_event(0x0D,0,keyup,0)
                if completed is not None:completed.set()
            return
        time.sleep(0.02)

choose(3,10)
w.update_idletasks()
card_width=main.winfo_reqwidth()
card_height=main.winfo_reqheight()
card_font_size=appearance.font_size
content.configure(width=card_width,height=card_height)
content.grid_propagate(False)
content.columnconfigure(0,weight=1)
content.rowconfigure(0,weight=1)
empty_title.configure(wraplength=px(455))
custom=frame(content)
heading=CopyableHeading(custom,'',19,True,role='heading',wraplength=px(480),justify='left')
heading.pack(fill='x',anchor='w',padx=inset,pady=(px(12),px(6)))
filters=frame(custom)
filters.pack(fill='x',padx=inset)
label(filters,'Поиск',13,True).pack(side='left',padx=(0,px(8)))
query=tk.StringVar()
search=ttk.Entry(filters,textvariable=query,font=font(14))
wire_search(search)
search.pack(side='left',fill='x',expand=True,ipady=px(4))
button(filters,'Сбросить',lambda:query.set('')).pack(side='right',padx=(px(8),0))
buttons=panel(custom)
buttons.pack_configure(side='bottom',padx=inset,pady=(0,inset))
button(buttons,'Открыть',lambda:run(False)).pack(side='left',ipadx=px(18),padx=(0,px(8)))
button(buttons,'Вставить в сборку',lambda:run(True),True).pack(side='left',fill='x',expand=True)
custom_note=NoteBar(custom,'bottom')
details=label(custom,'',13,False,gray,role='description',wraplength=px(470),justify='left',anchor='w')
details.pack(side='bottom',fill='x',padx=inset,pady=px(5))
wrapper=frame(custom)
wrapper.pack(fill='both',expand=True,padx=inset,pady=(px(8),0))
custom_canvas=tk.Canvas(custom,height=px(164),highlightthickness=1)
appearance.paint(custom_canvas,bg='drawing',highlightbackground='line',highlightcolor='line')
table=scrolled(wrapper,show='headings',columns=('d','length','name'),height=8)
sort_field='d'
sort_descending=False
sort_titles={'d':'Диаметр','length':'Длина','name':'Исполнение'}
for key,width in [('d',90),('length',80),('name',205)]:
    table.heading(key,text=sort_titles[key],anchor='w',command=lambda field=key:sort_rows(field))
    table.column(key,width=px(width),stretch=key=='name',anchor='w')
table.tag_configure('alt',background=colors['subtle'])
visible=[]
current=[]
def nominal(row):
    if not row['d']:return '—'
    prefix='Ø' if row.get('hardware',{}).get('kind')=='pin' else 'М'
    return prefix+lib.fmt(row['d'])+('×'+lib.fmt(row['length']) if row['length'] else '')
def show_details(event=None):
    pick=table.selection()
    if not pick or int(pick[0])>=len(visible):return
    model=visible[int(pick[0])]
    custom_note.show(notes.model_key(model))
    spec=model.get('hardware')
    if spec:
        custom_canvas.pack(before=wrapper,fill='x',padx=inset,pady=(px(9),0))
        hardware_preview.draw(custom_canvas,spec,colors,px,font)
        details.configure(text=custom_assembly_name(model))
    else:
        custom_canvas.pack_forget()
        details.configure(text=Path(model['path']).name+'\n'+(custom_assembly_name(model) or 'По имени файла'))

def custom_assembly_name(row,fresh=False):
    spec=row.get('hardware',{})
    return component_names.format_name(component_names.for_row(row),row['name'],row['d'],row['length'],
                                       spec.get('material',''),'Ø' if spec.get('kind')=='pin' else 'М',names=None if fresh else display_names)
hardware_panel=frame(content)
hardware_heading=panel(hardware_panel)
hardware_standard=CopyableHeading(hardware_heading,'',21,True,role='heading')
hardware_standard.pack(side='left',fill='x',expand=True,padx=inset,pady=px(10))
hardware_meta=frame(hardware_heading)
hardware_meta.pack(side='right',padx=inset)
hardware_caption=label(hardware_meta,'',13,False,gray,cursor='hand2',wraplength=px(210))
hardware_caption.pack(anchor='e')
hardware_material=label(hardware_meta,'',12,False,gray)
hardware_material.pack(anchor='e')
hardware_canvas=tk.Canvas(hardware_panel,width=px(486),height=px(164),highlightthickness=1)
appearance.paint(hardware_canvas,bg='drawing',highlightbackground='line',highlightcolor='line')
hardware_canvas.pack(fill='x',padx=inset)
hardware_note=NoteBar(hardware_panel)
hardware_choice=tk.StringVar(value=materials.FROM_MODEL)
hardware_material_box=ttk.Combobox(hardware_panel,textvariable=hardware_choice,state='readonly')
hardware_material_box.pack(fill='x',padx=inset,pady=px(5))
button(hardware_panel,'Материал из общей базы…',lambda:choose_shared_material(hardware_choice)).pack(anchor='e',padx=inset)
hardware_material_box.configure(postcommand=lambda:hardware_material_box.configure(
    values=tuple(dict.fromkeys((materials.FROM_MODEL,hardware_choice.get())))))
hardware_controls=frame(hardware_panel)
hardware_controls.pack(pady=(px(12),0),expand=True)
hardware_d_caption=label(hardware_controls,'Диаметр',13,True)
hardware_d_caption.grid(row=0,column=0,pady=(0,px(5)))
hardware_d_list=frame(hardware_controls)
hardware_d_list.grid(row=1,column=0)
hardware_l_caption=label(hardware_controls,'Длина, мм',13,True)
hardware_l_caption.grid(row=0,column=2,pady=(0,px(5)))
hardware_l_list=frame(hardware_controls)
hardware_l_list.grid(row=1,column=2)
hardware_separator=frame(hardware_controls,width=px(36))
hardware_separator.grid(row=1,column=1,sticky='ns')
label(hardware_separator,'×',24,True,blue).place(relx=.5,rely=.5,anchor='center')
hardware_d_strip=SizeStrip(hardware_d_list,lambda size:hardware_d_prefix+lib.fmt(size),lambda size:change_hardware_d(size))
hardware_l_strip=SizeStrip(hardware_l_list,lib.fmt,lambda size:choose_hardware(hardware_row['d'],size))
hardware_actions=frame(hardware_panel)
hardware_actions.pack(side='bottom',fill='x',padx=inset,pady=(0,inset))
button(hardware_actions,'Открыть',lambda:run(False)).pack(side='left',padx=(0,px(8)),ipadx=px(18))
button(hardware_actions,'Вставить в сборку',lambda:run(True),True).pack(side='left',expand=True,fill='x')
hardware_title_value=tk.StringVar()
hardware_title=copyable_name(hardware_panel,hardware_title_value)
hardware_title.pack(side='bottom',fill='x',padx=inset,pady=(px(9),px(6)))
hardware_row=None
hardware_rows={}
hardware_folder=None
hardware_d_prefix='М'
hardware_last={}

def refresh_hardware():
    if hardware_row:
        hardware_title_value.set(custom_assembly_name(hardware_row))
        hardware_preview.draw(hardware_canvas,hardware_row['hardware'],colors,px,font)
        spec=hardware_row['hardware']
        hardware_note.set_mass(spec['standard'],spec['d'],spec.get('length'))
        hardware_note.show(notes.model_key(hardware_row),reference=notes.torque_reference(hardware_row['d'],spec=hardware_row['hardware']))

def change_hardware_d(size):
    choose_hardware(size,hardware_row['length'] if hardware_row else None)

def choose_hardware(diameter,length=None):
    global hardware_row
    available=hardware_rows[diameter]
    sizes=sorted(n for n in available if n is not None)
    if length not in available:
        length=sizes[0] if sizes else None
    hardware_row=available[length]
    hardware_last[hardware_folder]=(diameter,length)
    hardware_d_strip.show(sorted(hardware_rows),diameter)
    for widget in (hardware_l_caption,hardware_l_list,hardware_separator):
        if bool(sizes)!=bool(widget.winfo_manager()):
            if sizes:widget.grid()
            else:widget.grid_remove()
    if sizes:hardware_l_strip.show(sizes,length)
    refresh_hardware()

def show_hardware(item,rows):
    global hardware_rows,hardware_folder,hardware_d_prefix
    hardware_folder=item
    hardware_rows={}
    for row in rows:
        hardware_rows.setdefault(row['d'],{})[row['length']]=row
    spec=rows[0]['hardware']
    kind=spec['kind']
    hardware_d_prefix='Ø' if kind=='pin' else 'М'
    hardware_d_caption.configure(text='Резьба' if kind in ('nut','locknut','bolt') else
                                      'Диаметр' if kind=='pin' else 'Под резьбу')
    hardware_standard.configure(text=tree.item(item,'text'))
    hardware_material.configure(text=spec['material']+('  ·  70' if kind=='bolt' else ''))
    hardware_caption.configure(text=card_detail(item))
    if not hardware_panel.winfo_manager():hardware_panel.grid(row=0,column=0,sticky='nsew')
    previous_d,previous_l=hardware_last.get(item,(None,None))
    choose_hardware(previous_d if previous_d in hardware_rows else min(hardware_rows),previous_l)
    report('Выберите номинал. Размеры на рисунке — в миллиметрах.')

def use_catalog_row(row,insert,panel=None):
    requested=custom_assembly_name(row,True)
    if panel is None:panel=not selection_active and hardware_panel.winfo_ismapped()
    if panel and hardware_choice.get()!=materials.FROM_MODEL:
        shared=materials.shared_choices().get(hardware_choice.get())
        require(shared,'Выберите материал из общей базы заново.')
        return materials.use_named_row(row,requested,insert,shared)
    if requested!=row['name']:
        return materials.use_named_row(row,requested,insert)
    return lib.use(row,insert)

def normalize(text):
    return ''.join(text.casefold().translate(str.maketrans('мх×,','mxx.')).split())

def sort_rows(field):
    global sort_field,sort_descending
    sort_descending=field==sort_field and not sort_descending
    sort_field=field
    display_rows()

def row_sort_key(item):
    name=item['name'].casefold()
    diameter=item.get('d') or 0
    length=item.get('length') or 0
    if sort_field=='length':return length,diameter,name
    if sort_field=='name':return name,diameter,length
    return diameter,length,name

def display_rows(*args):
    global visible
    selected=table.selection()
    previous=visible[int(selected[0])] if selected else None
    for field,caption in sort_titles.items():
        arrow=(' ▼' if sort_descending else ' ▲') if field==sort_field else ''
        table.heading(field,text=caption+arrow)
    table.delete(*table.get_children())
    visible=[]
    token=normalize(query.get())
    for item in sorted(current,key=row_sort_key,reverse=sort_descending):
        label=item['name'] or Path(item['path']).stem
        if token not in normalize(' '.join((nominal(item),label,Path(item['path']).name))):continue
        values=(nominal(item).split('×')[0],lib.fmt(item['length']),label)
        n=len(visible)
        table.insert('','end',iid=str(n),values=values,tags=('alt',) if n%2 else ())
        visible.append(item)
    if visible:
        cellfont=Font(w,font=font(14))
        needed=max(cellfont.measure(r['name'] or Path(r['path']).stem) for r in visible)+px(18)
        table.column('name',minwidth=max(px(160),needed))
        target=str(visible.index(previous)) if previous in visible else '0'
        table.selection_set(target)
        table.focus(target)
        table.see(target)
        show_details()
    else:
        custom_canvas.pack_forget()
        details.configure(text='Совпадений нет')
        custom_note.show(None)
    report(f'Показано {len(visible)} из {len(current)}   ·   Выберите исполнение в таблице')
query.trace_add('write',display_rows)
table.bind('<<TreeviewSelect>>',show_details)
table.bind('<Double-1>',lambda e:run(False) if table.identify_row(e.y) else None)
special=':additional'
planned = {
    'Гайки/DIN 934': 'Шестигранная гайка',
    'Гайки/DIN 439': 'Низкая шестигранная гайка',
    'Гайки/DIN 985': 'Самоконтрящаяся гайка с неметаллической вставкой',
}
selection_active=False
selection_drive=tk.StringVar(value='Любой')
selection_head=tk.StringVar(value='Любая')
selection_d=tk.StringVar(value='Любой')
selection_pitch=tk.StringVar(value='Любой')
selection_length=tk.StringVar(value='Любая')
selection_material=tk.StringVar(value='Любой')
selection_grade=tk.StringVar(value='Любой')
pick_pair=materials.DEFAULT
pick_result=None
pick_hardware_result=None
pick_kind="screw"
selection_panel=frame(content)
pick_header=panel(selection_panel)
pick_heading=CopyableHeading(pick_header,'Подбор винта',21,True,role='heading')
pick_heading.pack(side='left',padx=inset,pady=px(10))
pick_types=frame(pick_header)
pick_types.pack(side='right',padx=inset)
pick_tabs={}
for key,text in (('screw','Винт'),('nut','Гайка'),('washer','Шайба')):
    tab=button(pick_types,text,lambda kind=key:set_pick_kind(kind))
    tab.configure(padx=px(10),pady=px(3))
    tab.pack(side='left',padx=(px(4),0))
    pick_tabs[key]=tab
pick_canvas=tk.Canvas(selection_panel,width=px(486),height=px(164),highlightthickness=1)
appearance.paint(pick_canvas,bg='drawing',highlightbackground='line',highlightcolor='line')
pick_canvas.pack(padx=inset,fill='x')

drive_values=('Любой','HEX','TORX','Под ключ','Прямой','Крест')
head_values=('Любая','Цилиндр','Полукруглая','Низкая','Потайная','Без головки','Шестигранная')
reference_sizes={diam:row for specs in reversed(list(ROWS.values())) for diam,row in specs.items()}
diameter_values=('Любой',)+tuple('М'+lib.fmt(x) for x in sorted(reference_sizes))
pitch_values=('Любой','Стандартный')+tuple(lib.fmt(x) for x in sorted({r['pitchMm'] for specs in ROWS.values() for r in specs.values()}))
length_values=('Любая',)+tuple(str(x) for x in sorted({n for specs in ROWS.values() for r in specs.values() for n in r['lengthsMm']}))

def open_pick_menu(event,variable,values):
    return size_menu(event,values,variable.get(),str,variable.set)

for tag,var,values in (('pick_drive',selection_drive,drive_values),
                       ('pick_head',selection_head,head_values),
                       ('pick_diameter',selection_d,diameter_values)):
    pick_canvas.tag_bind(tag,'<Button-1>',lambda event,v=var,opts=values:open_pick_menu(event,v,pick_filter_widgets[2][1].values if v is selection_d else opts))
    pick_canvas.tag_bind(tag,'<Enter>',lambda event:pick_canvas.configure(cursor='hand2'))
    pick_canvas.tag_bind(tag,'<Leave>',lambda event:pick_canvas.configure(cursor=''))

class FilterWheel(tk.Canvas):
    def __init__(self,parent,var,values):
        super().__init__(parent,width=1,height=px(126),bd=0,highlightthickness=0,
                         cursor='hand2',takefocus=True)
        appearance.paint(self,bg='surface')
        self.var=var
        self.values=values
        self.bind('<Configure>',self.redraw)
        self.bind('<FocusIn>',self.redraw)
        self.bind('<FocusOut>',self.redraw)
        self.bind('<Button-1>',self.click)
        self.bind('<Button-3>',self.menu)
        self.bind('<MouseWheel>',lambda e:self.move(-1 if e.delta>0 else 1))
        self.bind('<Up>',lambda e:self.move(-1))
        self.bind('<Down>',lambda e:self.move(1))
        self.bind('<Return>',self.menu)
        self.bind('<space>',self.menu)
        var.trace_add('write',self.redraw)
    def set_values(self,values):
        self.values=values
        self.redraw()
    def move(self,step):
        i=self.index()+step
        if 0<=i<len(self.values):self.var.set(self.values[i])
        return 'break'
    def index(self):
        value=self.var.get()
        return self.values.index(value) if value in self.values else 0
    def menu(self,event):
        if event.keysym in ('Return','space'):
            event.x_root=self.winfo_rootx()
            event.y_root=self.winfo_rooty()+self.winfo_height()//2
        open_pick_menu(event,self.var,self.values)
        return 'break'
    def click(self,event):
        self.focus_set()
        ratio=event.y/self.winfo_height()
        if .34<=ratio<=.66:return self.menu(event)
        return self.move(-1 if ratio<.5 else 1)
    def redraw(self,*args):
        width,height=self.winfo_width(),self.winfo_height()
        if width<5:return
        self.delete('all')
        i=self.index()
        for delta,top,bot in ((-1,.13,.33),(0,.34,.66),(1,.67,.87)):
            if not 0<=i+delta<len(self.values):continue
            text=self.values[i+delta]
            active=delta==0
            fill=colors['selected' if active else 'size_near']
            edge=colors['focus'] if active else colors['surface']
            ink=colors['selected_text' if active else 'ink_near']
            self.create_rectangle(1,top*height,width-2,bot*height,outline=edge,fill=fill,
                                  width=2 if active and self.focus_get()==self else 1)
            for size in range(16 if active else 13,8,-1):
                face=font(size,active)
                if face.measure(text)<=width-px(6) and face.metrics('linespace')<=height*(bot-top)-2:break
            if face.measure(text)>width-px(6):
                text={'Шестигранная':'Шестигр.','Стандартный':'Станд.','Полукруглая':'Полукр.',
                      'Без головки':'Без гол.'}.get(text,text)
            self.create_text(width/2,(top+bot)*height/2,text=text,font=face,fill=ink,tags=('value',))
        for symbol,y,enabled in (('▴',.06,i>0),('▾',.94,i+1<len(self.values))):
            self.create_text(width/2,y*height,text=symbol,font=('Segoe UI Symbol',-px(14)),
                             fill=colors['selected_text' if enabled else 'disabled'])

pick_controls=frame(selection_panel)
pick_controls.pack(fill='x',padx=inset,pady=px(5))
pick_filter_widgets=[]
for caption,var,values in (('Шлиц',selection_drive,drive_values),
        ('Головка',selection_head,head_values),('Диаметр',selection_d,diameter_values),
        ('Шаг, мм',selection_pitch,pitch_values),('Длина, мм',selection_length,length_values)):
    pick_filter_widgets.append((label(pick_controls,caption,12,True),FilterWheel(pick_controls,var,values)))

def layout_pick_controls():
    columns={'screw':(0,1,2,3,4),'nut':(2,3),'washer':(2,)}[pick_kind]
    for col,(caption,box) in enumerate(pick_filter_widgets):
        caption.grid_forget()
        box.grid_forget()
        pick_controls.columnconfigure(col,weight=0,minsize=0,uniform='')
    for col,index in enumerate(columns):
        padding=(0 if col==0 else px(3),0 if col==len(columns)-1 else px(3))
        caption,box=pick_filter_widgets[index]
        pick_controls.columnconfigure(col,weight=(19,26,17,22,16)[index],uniform='filters')
        caption.grid(row=0,column=col,padx=padding)
        box.grid(row=1,column=col,sticky='ew',padx=padding,pady=(px(2),0))
        box.redraw()

layout_pick_controls()

pick_material_box,pick_grade_box=material_fields(selection_panel,selection_material,selection_grade)
pick_material_box.configure(values=('Любой','A4','A2'))
def update_pick_grades():
    material=selection_material.get()
    grades=['Любой',materials.NO_CLASS]
    if pick_kind=='screw':
        grades.extend(materials.GRADES.get(material,materials.GRADES['A4'])[1:])
        if material in ('Любой','A2'):grades.append('12H')
    pick_grade_box.configure(values=grades)
    if selection_grade.get() not in grades:selection_grade.set('Любой')

update_pick_grades()

def matching_materials(fam):
    material,grade=selection_material.get(),selection_grade.get()
    return [pair for pair in materials.options(fam)
            if material in ('Любой',pair[0]) and grade in ('Любой',pair[1])]

pick_summary=CopyableHeading(selection_panel,'',14,False,'description',wraplength=px(475),justify='left')
pick_summary.pack(fill='x',anchor='w',padx=px(16),pady=px(6))
pick_note=NoteBar(selection_panel)
pick_actions=frame(selection_panel)
pick_actions.pack(side='bottom',fill='x',padx=inset,pady=(0,inset))
button(pick_actions,'Сброс',lambda:reset_selection()).pack(side='left',padx=(0,px(8)),ipadx=px(10))
pick_insert=button(pick_actions,'Вставить в сборку',lambda:run(True),True)
pick_insert.pack(side='right',expand=True,fill='x')
pick_title_value=tk.StringVar()
pick_title=copyable_name(selection_panel,pick_title_value)
pick_title.pack(side='bottom',fill='x',padx=inset,pady=(px(9),px(6)))

def family_shape(fam):
    if fam.get('setPoint'):return 'Без головки'
    if fam.get('headType'):return fam['headType']
    if fam.get('countersunk'):return 'Потайная'
    if any(row.get('radiusMm') for row in fam['files']):return 'Полукруглая'
    return 'Цилиндр'

def pitch_matches(row, selected):
    pitch=row.get('pitchMm',row.get('pitch'))
    if selected=='Стандартный':
        standard=reference_sizes.get(row['d'])
        return standard is not None and pitch==standard['pitchMm']
    return selected in ('Любой',lib.fmt(pitch))

def matching_sizes(fam):
    drive,head,diam,pitch,length=(selection_drive.get(),selection_head.get(),selection_d.get(),
                                 selection_pitch.get(),selection_length.get())
    if not matching_materials(fam):return []
    if drive not in ('Любой',family_drive(fam)) or head not in ('Любая',family_shape(fam)):
        return []
    return [(row,size) for row in fam['files']
            if diam in ('Любой','М'+lib.fmt(row['d'])) and pitch_matches(row,pitch)
            for size in row['lengthsMm'] if length in ('Любая',str(size))]

def matches_family(fam):
    return bool(matching_sizes(fam))

def schematic_preview():
    diam=3 if selection_d.get()=='Любой' else float(selection_d.get()[1:].replace(',','.'))
    length=10 if selection_length.get()=='Любая' else int(selection_length.get())
    drive='TORX' if selection_drive.get()=='Любой' else selection_drive.get()
    head='Цилиндр' if selection_head.get()=='Любая' else selection_head.get()
    row=next((ROWS[key][diam] for key,fam in FAMILIES.items()
              if diam in ROWS[key] and family_drive(fam)==drive and family_shape(fam)==head),None)
    if row is None:
        row=dict(reference_sizes[diam],heightMm=diam)
        if drive=='HEX':row['drive']={'diameterMm':diam*.75,'keyMm':diam*.75,'name':'HEX'}
        if head=='Низкая':row['heightMm']=diam*.55
        if head=='Полукруглая':row.update(heightMm=diam*.55,radiusMm=diam*.4)
        if head=='Потайная':row['heightMm']=diam*.55
    draw(diam,length,pick_canvas,row,drive,head)

def hardware_candidates():
    kinds={'screw':('bolt',),'nut':('nut','locknut'),'washer':('washer','spring')}[pick_kind]
    chosen_drive,chosen_head,chosen_d,chosen_pitch,chosen_length,chosen_material,chosen_grade=(v.get() for v in pick_filter_state)
    matches={}
    for folder,rows in groups.items():
        selected=[]
        for row in rows:
            spec=row.get('hardware')
            if not spec or spec['kind'] not in kinds:continue
            if chosen_d not in ('Любой','М'+lib.fmt(row['d'])):continue
            material=spec['material'].removeprefix('Сталь ')
            if chosen_material not in ('Любой',material):continue
            if pick_kind!='washer':
                if not pitch_matches(spec,chosen_pitch):continue
                grade='70' if pick_kind=='screw' else materials.NO_CLASS
                if chosen_grade not in ('Любой',grade):continue
            if pick_kind=='screw':
                if chosen_drive not in ('Любой','Под ключ'):continue
                if chosen_head not in ('Любая','Шестигранная'):continue
                if chosen_length not in ('Любая',str(row['length'])):continue
            selected.append(row)
        if selected:matches[folder]=selected
    return matches

def set_pick_kind(kind):
    global pick_kind
    if kind==pick_kind:return
    pick_kind=kind
    pick_heading.configure(text={'screw':'Подбор винта','nut':'Подбор гайки','washer':'Подбор шайбы'}[kind])
    for key,tab in pick_tabs.items():
        button_style(tab,'selected' if key==kind else 'normal')
    layout_pick_controls()
    material_values={'screw':('A4','A2'),'nut':('A4',),'washer':('12Х18Н10Т','30Х13')}
    pick_material_box.configure(values=('Любой',)+material_values[kind])
    for widget in [pick_grade_box,*pick_grade_box.master.grid_slaves(row=0,column=1)]:
        if kind=='washer':widget.grid_remove()
        else:widget.grid()
    pick_grade_box.master.columnconfigure(1,weight=0 if kind=='washer' else 1)
    all_d={spec['d'] for spec in lib.HARDWARE if
           spec['kind'] in {'screw':('bolt',),'nut':('nut','locknut'),'washer':('washer','spring')}[kind]}
    opts=('Любой',)+tuple('М'+lib.fmt(n) for n in sorted(all_d|set(reference_sizes) if kind=='screw' else all_d))
    pick_filter_widgets[2][1].set_values(opts)
    reset_selection()

last_pick_node=None
pick_job=None
pick_tree_key=None
match_key=None
match_data=None

def pick_matches():
    global match_key,match_data
    key=(pick_kind,*(v.get() for v in pick_filter_state))
    if key!=match_key:
        fasteners={}
        if pick_kind=='screw':
            for folder,fam in FAMILIES.items():
                sizes=matching_sizes(fam)
                if sizes:fasteners[folder]=sizes
        match_data=(fasteners,hardware_candidates())
        match_key=key
    return match_data

def cancel_pick():
    global pick_job
    if pick_job is not None:
        w.after_cancel(pick_job)
        pick_job=None

def invalidate_pick():
    global pick_result,pick_hardware_result
    pick_result=pick_hardware_result=None
    pick_insert.configure(state='disabled')
    pick_note.set_mass()
    pick_note.key=None
    pick_note.edit.configure(state='disabled')

def finish_pick():
    global pick_job
    pick_job=None
    if not selection_active or workspace_switching or search_job is not None:return
    reload_tree(reuse=True)
    refresh_pick_preview()

def refresh_pick_preview():
    global last_pick_node,pick_result,pick_pair,pick_hardware_result
    if pick_job is not None or search_job is not None:return
    last_pick_node=next(iter(tree.selection()),None)
    pick_result=pick_hardware_result=None
    fasteners,hardware=pick_matches()
    candidates={k:v for k,v in {**fasteners,**hardware}.items() if tree.exists(k)}
    selected=next(iter(tree.selection()),None)
    key=selected if selected in candidates else next(iter(candidates)) if len(candidates)==1 else None
    if key is None:
        pick_result=None
        pick_title_value.set('')
        if hardware and (pick_kind!='screw' or not fasteners):
            hardware_preview.draw(pick_canvas,next(iter(hardware.values()))[0]['hardware'],colors,px,font)
        elif pick_kind=='screw':
            schematic_preview()
        else:
            viewport.clear(pick_canvas)
        pick_summary.configure(text='Выберите стандарт в дереве.' if candidates else 'Нет моделей с выбранными параметрами.')
        pick_note.set_mass()
        pick_note.show(None)
        pick_insert.configure(state='disabled')
        return
    if key in hardware:
        previous=hardware_last.get(key,(d,l))
        row=min(hardware[key],key=lambda item:(abs(item['d']-previous[0]),
                                               abs((item['length'] or 0)-(previous[1] or 0))))
        spec=row['hardware']
        pick_hardware_result=row
        hardware_preview.draw(pick_canvas,spec,colors,px,font,interactive=True)
        pick_title_value.set(custom_assembly_name(row))
        pick_summary.configure(text=f"{spec['standard']}  ·  {nominal(row)}")
        pick_note.set_mass(spec['standard'],spec['d'],spec.get('length'))
        pick_note.show(notes.model_key(row),reference=notes.torque_reference(row['d'],spec=spec))
        pick_insert.configure(state='normal')
        return
    fam=FAMILIES[key]
    # Prefer the size shown in the catalog when it satisfies every filter.
    row,length=min(candidates[key],key=lambda item:(item[0]['d']!=d,abs(item[0]['d']-d),abs(item[1]-l),item[1]))
    diam=row['d']
    pick_result=(diam,length,fam)
    pairs=matching_materials(fam)
    pick_pair=catalog_pair() if catalog_pair() in pairs else pairs[0]
    pick_title_value.set(display_name(diam,length,fam,pick_pair))
    draw(diam,length,pick_canvas,row,family_drive(fam),family_shape(fam),fam.get('setPoint'))
    pick_summary.configure(text=f"{fam['name']}  ·  М{lib.fmt(diam)}×{length}")
    pick_note.set_mass(mass_standard(fam),diam,length,pick_pair)
    pick_note.show(notes.builtin_key(diam,length,fam),pick_pair,notes.torque_reference(diam,fam,pick_pair))
    pick_insert.configure(state='normal')

def update_selection(*args):
    global pick_job
    if not selection_active or workspace_switching:return
    if not args or args[0]==str(selection_material):update_pick_grades()
    # Let the wheel paint immediately. Only the last value in a burst needs a preview.
    if pick_job is None:invalidate_pick()
    cancel_pick()
    pick_job=w.after(48,finish_pick)

def reset_selection():
    global workspace_switching
    was_switching=workspace_switching
    workspace_switching=True
    try:
        for var,value in ((selection_drive,'Любой'),(selection_head,'Любая'),(selection_d,'Любой'),
                          (selection_pitch,'Любой'),(selection_length,'Любая'),
                          (selection_material,'Любой'),(selection_grade,'Любой')):
            var.set(value)
    finally:
        workspace_switching=was_switching
    if not was_switching:update_selection()

def selection_mode():
    global selection_active
    selection_active=True
    mark_navigation(True)
    for key,tab in pick_tabs.items():button_style(tab,'selected' if key==pick_kind else 'normal')
    for frame in (custom,empty,main,own_panel,hardware_panel,gallery):frame.grid_remove()
    selection_panel.grid(row=0,column=0,sticky='nsew')
    status.configure(text='')
    update_selection()

def catalog_mode():
    cancel_pick()
    global selection_active
    selection_active=False
    mark_navigation(False)
    selection_panel.grid_remove()
    reload_tree()
    show_category()

pick_filter_state=(selection_drive,selection_head,selection_d,selection_pitch,selection_length,
                   selection_material,selection_grade)
for var in pick_filter_state:
    var.trace_add('write',update_selection)


def switch_workspace(target,tab=None,*,destination=None):
    global workspace,workspace_switching,selection_active,d,l,hardware_last,active_tab,search_job
    global sort_field,sort_descending
    tab=active_tab if tab is None else tab
    if tab==active_tab and workspace==target and selection_active==(target=='pick'):return
    cancel_pick()
    if search_job is not None:
        w.after_cancel(search_job)
        search_job=None
    capture_tab()
    active_tab=tab
    workspace=target
    browser_tabs[tab]=target
    state=workspace_states.get((tab,target),{})
    if destination:
        # A previous catalog query or scroll position could hide the picked row.
        state=dict(state,search='',**destination)
    workspace_switching=True
    try:
        selection_active=target=='pick'
        tab_search.set(state.get('search',''))
        mark_navigation(selection_active)
        tree_preferences.branch_state=dict(state.get('branches',{}))
        d,l=state.get('size',(3,10))
        sort_field,sort_descending=state.get('sort',('d',False))
        hardware_last=dict(state.get('hardware',{}))
        tree.selection_remove(*tree.selection())
        if selection_active:
            set_pick_kind(state.get('kind','screw'))
            if not state:reset_selection()
            for var,value in zip(pick_filter_state,state.get('filters',())):
                var.set(value)
            update_pick_grades()
            for page in (custom,empty,main,own_panel,hardware_panel,gallery):page.grid_remove()
            selection_panel.grid(row=0,column=0,sticky='nsew')
            status.configure(text='')
        else:
            selection_panel.grid_remove()
        reload_tree(state.get('node'))
        if selection_active:
            refresh_pick_preview()
        else:
            show_category()
            if main.winfo_manager():
                if catalog_material.get()!=state.get('material','A4'):catalog_material.set(state.get('material','A4'))
                if catalog_grade.get()!=state.get('grade',materials.NO_CLASS):catalog_grade.set(state.get('grade',materials.NO_CLASS))
            if custom.winfo_manager():
                query.set(state.get('query',''))
        if destination:
            tree.see(destination['node'])
        elif state:tree.yview_moveto(state['scroll'])
    finally:
        workspace_switching=False


def open_picked_standard(event):
    if not selection_active or tree.identify_column(event.x)!='#0':return
    if 'indicator' in tree.identify_element(event.x,event.y).casefold():return
    item=tree.identify_row(event.y)
    if not item or tree.get_children(item):return
    # Finish any pending wheel/search update before using the displayed result.
    if search_job is not None:
        w.after_cancel(search_job)
        apply_tab_search()
    elif pick_job is not None:
        cancel_pick()
        finish_pick()
    if not tree.exists(item) or tree.selection()!=(item,):return 'break'
    if last_pick_node!=item:refresh_pick_preview()
    destination={'node':item}
    if pick_result and pick_result[2]['folder']==item:
        destination.update(size=pick_result[:2],material=pick_pair[0],grade=pick_pair[1])
    elif pick_hardware_result and pick_hardware_result['hardware']['folder']==item:
        sizes=dict(workspace_states.get((active_tab,'catalog'),{}).get('hardware',{}))
        sizes[item]=(pick_hardware_result['d'],pick_hardware_result['length'])
        destination['hardware']=sizes
    else:
        return 'break'
    switch_workspace('catalog',destination=destination)
    return 'break'


def activate_browser_tab(tab):
    switch_workspace(browser_tabs[tab],tab)


def new_browser_tab(event=None):
    global next_tab
    if len(browser_tabs)<MAX_TABS:
        tab=next_tab
        next_tab+=1
        browser_tabs[tab]='catalog'
        activate_browser_tab(tab)
        focus_search_after_show(tab_search_entry)
    return 'break'


def close_browser_tab(tab):
    if tab in locked_tabs or len(browser_tabs)<=1:return
    ordered=list(browser_tabs)
    if tab==active_tab:
        position=ordered.index(tab)
        next_tab_key=ordered[position-1] if position else ordered[1]
        activate_browser_tab(next_tab_key)
    browser_tabs.pop(tab)
    tab_colors.pop(tab,None)
    for mode in workspace_titles:tab_nodes.pop((tab,mode),None)
    for key in list(workspace_states):
        if key[0]==tab:del workspace_states[key]
    draw_browser_tabs()


def close_active_browser_tab(event=None):
    close_browser_tab(active_tab)
    return 'break'


def search_placeholder():
    search_clear.configure(state='normal' if tab_search.get() else 'disabled')
    if tab_search.get() or w.focus_get() is tab_search_entry:
        search_hint.place_forget()
    else:
        search_hint.place(in_=tab_search_entry,relx=0,rely=.5,x=px(30),anchor='w')


def schedule_tab_search():
    global search_job
    search_placeholder()
    if workspace_switching:return
    if selection_active:
        cancel_pick()
        invalidate_pick()
    if search_job is not None:w.after_cancel(search_job)
    search_job=w.after(55,apply_tab_search)


def apply_tab_search():
    global search_job
    search_job=None
    cancel_pick()
    selected_folder=next(iter(tree.selection()),None) if not tab_search.get().strip() else None
    anchor=visible_row_y(tree,selected_folder)
    reload_tree()
    if selected_folder and tree.exists(selected_folder):
        if tree.get_children(selected_folder):
            tree.item(selected_folder,open=True)
        restore_row_y(tree,selected_folder,anchor)
        kit.schedule()
    if selection_active or not tree.selection() or tree.selection()[0]!=last_catalog_node:
        show_category()


def focus_tab_search(event=None):
    return focus_search(tab_search_entry,select=True)

def screw_folder(fam):
    if 'sourceFolder' in fam:return fam['folder'].rpartition('/')[0]
    if fam.get('setPoint'):return 'Установочные винты'
    if fam.get('crossSocket'):return 'Винты/Винты PH'
    return 'Винты/Винты Hex' if fam.get('hexSocket') else 'Винты/Винты Torx'

stock_families=FAMILIES
stock_rows=ROWS
copies={}
catalog_ready=False
own_section_data={}
own_standard_data={}
own_fields=[]
own_boxes=[]
own_active=None
own_source=None
own_setting=False
own_panel=frame(content)
own_header=frame(own_panel)
own_header.pack(fill='x',padx=inset,pady=(px(12),px(6)))
own_gear=button(own_header,'⚙',lambda:configure_own(own_standard_data[own_active].get(
    'parent',personal.DEFAULT_SECTION),own_active))
own_gear.configure(font=('Segoe UI Symbol',-px(17)),padx=px(7),pady=px(3))
own_gear.pack(side='right',anchor='n',padx=(px(8),0))
own_caption=label(own_header,'',13,False,gray,cursor='hand2',wraplength=px(193),justify='right')
own_caption.pack(side='right',padx=(px(7),0))
own_caption.bind('<Double-Button-1>',lambda e:edit_caption(own_node(own_active)))
own_heading=CopyableHeading(own_header,'',21,True,role='heading',wraplength=px(445),justify='left')
own_heading.pack(side='left',fill='x',expand=True)
own_info=label(own_panel,'',14,False,gray,role='description',wraplength=px(475),justify='left')

own_canvas=tk.Canvas(own_panel,height=px(230),highlightthickness=1)
appearance.paint(own_canvas,bg='drawing',highlightbackground='line',highlightcolor='line')
own_view_data=None
own_preview_job=None
own_controls=frame(own_panel)
own_controls.pack(padx=inset,pady=(px(12),0))
own_note=frame(own_panel,'note')
own_note.pack(before=own_controls,fill='x',padx=inset,pady=(px(5),0))
own_tools=frame(own_note,'note')
own_tools.pack(side='right',padx=px(7))
own_mass=label(own_tools,'',12,True)
own_mass.pack()
own_note_edit=button(own_tools,'Редактировать описание',lambda:edit_own_description())
own_note_edit.configure(font=font(12,True,'button'),pady=px(4),highlightthickness=0,overrelief='flat')
appearance.paint(own_note_edit,bg='note',activebackground='note',fg='text',activeforeground='accent')
own_note_edit.bind('<Enter>',lambda e:own_note_edit.configure(fg=colors['accent']))
own_note_edit.bind('<Leave>',lambda e:own_note_edit.configure(fg=colors['text']))
own_note_edit.pack()
own_note_text=tk.Text(own_note,width=1,height=2,wrap='word',state='disabled',
                     bd=0,highlightthickness=0,font=font(13,role='description'),cursor='xterm')
appearance.paint(own_note_text,bg='note',fg='text',selectbackground='selected',selectforeground='selected_text')
own_note_text.pack(side='left',fill='x',expand=True,padx=px(9),pady=px(4))
for index in range(3):
    value=tk.StringVar()
    control=frame(own_controls)
    caption=label(control,'',13,True,anchor='center',wraplength=px(125))
    caption.pack(fill='x',pady=(0,px(3)))
    list_holder=frame(control)
    list_holder.pack()
    strip=SizeStrip(list_holder,personal.format_value,lambda size,i=index:choose_own_size(i,size))
    own_fields.append(value)
    own_boxes.append((caption,control,strip))
own_times2=label(own_controls,'×',24,True,blue)
own_times=label(own_controls,'×',24,True,blue)
own_actions=frame(own_panel)
own_actions.pack(side='bottom',fill='x',padx=inset,pady=(0,inset))
own_open=button(own_actions,'Открыть оригинал',lambda:run(False))
own_open.pack(side='left',padx=(0,px(8)))
own_insert=button(own_actions,'Вставить в сборку',lambda:run(True),True)
own_insert.pack(side='right',expand=True,fill='x')
own_title_value=tk.StringVar()
own_title=copyable_name(own_panel,own_title_value)
own_title.pack(side='bottom',fill='x',padx=inset,pady=px(6))
# Reserve the action row first on every card, even when the heading wraps.
for actions,name_widget in ((own_actions,own_title),(catalog_actions,title),
                            (pick_actions,pick_title),(hardware_actions,hardware_title)):
    actions.pack_configure(before=actions.master.pack_slaves()[0])
def edit_standard_name():
    global display_names
    row=None
    fam=None
    if selection_active:
        if pick_job is not None or search_job is not None:return
        if pick_hardware_result:row=pick_hardware_result
        elif pick_result:diameter,length,fam=pick_result
        else:return
    elif hardware_panel.winfo_manager():row=hardware_row
    elif main.winfo_manager():fam=family;diameter=d
    if fam:
        key=component_names.builtin(fam,diameter)
        keys=[component_names.builtin(fam,spec['d']) for spec in fam['files']]
        default=fam.get('namePattern',P['namePattern']).replace('{d}','{диаметр}').replace('{L}','{длина}').replace(' x ','×').replace('-A4','-{материал}')
    elif row:
        key=component_names.for_row(row)
        keys={component_names.for_row(r) for rows in groups.values() for r in rows if r.get('hardware') and r['hardware']['folder']==row['hardware']['folder']}
        keys.add(key)
        default=row['name']
        if row.get('d'):
            digits=re.escape(f"{row['d']:g}").replace(r'\.', '[.,]')
            default=re.sub(r'(?<![\d.,])'+digits+r'(?![\d.,])','{диаметр}',default,count=1)
        if row.get('length'):
            default=re.sub(r'([×xх]\s*)'+re.escape(f"{row['length']:g}")+r'(?![\d.,])',r'\1{длина}',default,count=1)
    else:return
    dialog=tk.Toplevel(w)
    dialog.title('Название в КОМПАСе')
    dialog.transient(w)
    dialog.resizable(True,False)
    appearance.paint(dialog,bg='surface')
    field=ttk.Entry(dialog,font=font(14),width=51)
    field.pack(padx=px(14),pady=px(14),fill='x',ipady=px(3))
    field.insert(0,display_names.get(key,default))
    field.icursor('end')
    def save_name(event=None):
        global display_names
        try:
            component_names.set_names(keys,field.get())
            display_names=component_names.read()
        except (OSError,ValueError) as error:
            messagebox.showwarning('Название в КОМПАСе',str(error),parent=dialog)
            return 'break'
        dialog.destroy()
        if selection_active:refresh_pick_preview()
        elif main.winfo_manager():update_catalog_material()
        elif hardware_panel.winfo_manager():refresh_hardware()
        return 'break'
    button(dialog,'Сохранить',save_name,True).pack(side='right',padx=(0,px(14)),pady=(0,px(12)))
    button(dialog,'Отмена',dialog.destroy).pack(side='right',padx=px(7),pady=(0,px(12)))
    dialog.bind('<Escape>',lambda e:dialog.destroy())
    field.bind('<Return>',save_name)
    dialog.update_idletasks()
    local_settings.place_window(dialog)
    appearance.apply_title_bar(dialog)
    dialog.grab_set()
    field.focus_set()

for widget,canvas in ((title,cv),(hardware_title,hardware_canvas),(pick_title,pick_canvas)):
    widget.pack_configure(side='top',after=canvas,padx=inset+px(27),pady=(px(5),px(2)))
    gear=button(widget.master,'⚙',edit_standard_name)
    gear.configure(font=('Segoe UI Symbol',-px(15)),padx=px(2),pady=0)
    button_style(gear,'quiet')
    gear.place(in_=widget,relx=1,rely=.5,x=px(3),anchor='w',width=px(24),height=px(23))
    widget.gear=gear

own_controls.pack_configure(side='bottom',after=own_actions)
own_note.pack_configure(side='bottom',after=own_controls,pady=(px(5),0))

own_title.pack_configure(after=own_note,pady=(px(5),px(2)))
param_mode=tk.BooleanVar(value=False)
execution_bar=frame(own_panel)
execution_box=ttk.Combobox(execution_bar,state='readonly',width=22,font=font(13))
execution_box.pack(side='left',fill='x',expand=True,padx=(0,px(6)))
param_check=ttk.Checkbutton(execution_bar,text='Параметризация',variable=param_mode,command=lambda:change_execution(True))
param_check.pack(side='right')
execution_box.bind('<<ComboboxSelected>>',lambda event:change_execution(False))
mode_by_card={}

def active_card():
    raw=own_standard_data[own_active]
    if raw.get('executions') and param_mode.get():
        return personal.parameter_card(raw,execution_box.current())
    return raw

def change_execution(configure):
    key=own_active
    idx=execution_box.current()
    if idx<0:return
    if param_mode.get() and not active_card()['fields']:
        param_mode.set(False)
        if configure:
            configure_own(own_standard_data[key]['parent'],key)
            return
    mode_by_card[key]=(execution_box.get(),param_mode.get())
    show_own(key)

def own_node(key):
    return 'user:standard:'+key

def show_own_description(config):
    own_note_text.configure(state='normal')
    own_note_text.delete('1.0','end')
    own_note_text.insert('1.0',config.get('description') or 'Добавьте описание модели')
    own_note_text.configure(state='disabled')

def edit_own_description():
    key=own_active
    def save(text):
        config=personal.set_description(key,text)
        own_standard_data[key]=config
        if own_active==key:show_own_description(config)
        if tab_search.get().strip():schedule_tab_search()
    personal_dialog.edit_description(w,appearance,own_standard_data[key].get('description',''),save)

def paint_own_preview(event=None):
    part_view_canvas.paint(own_canvas,own_view_data,colors,px,font)

own_canvas.bind('<Configure>',paint_own_preview)

own_orientation_path=local_settings.local_file('Виды своих моделей.json')
try:
    own_orientations=json.loads(own_orientation_path.read_text('utf8'))
except (OSError,ValueError):
    own_orientations={}

def selected_own_views():
    saved=own_orientations.get(own_active,part_views.DEFAULT)
    available=(*part_views.VIEWS,*part_views.SECTIONS)
    return tuple(saved) if len(saved)==2 and all(view in available for view in saved) else part_views.DEFAULT

def set_own_orientation(index,name):
    names=list(selected_own_views())
    if names[index]==name:return
    names[index]=name
    own_orientations[own_active]=names
    try:
        personal.write_json(own_orientation_path,own_orientations)
    except OSError:
        report('Ракурс изменён для текущего сеанса','error')
    update_own_size(len(own_fields))

def own_view_menu(event):
    index=int(event.x>=own_canvas.winfo_width()/2)
    current=selected_own_views()[index]
    menu=PopupMenu(own_canvas,colors)
    for name in (*part_views.VIEWS,None,*part_views.SECTIONS):
        if name is None:
            menu.add_separator()
            continue
        text=('✓  ' if name==current else '     ')+name
        menu.add_command(label=text,command=lambda value=name:set_own_orientation(index,value))
    menu.tk_popup(event.x_root,event.y_root)
    return 'break'

own_canvas.bind('<Button-3>',own_view_menu)

def show_own_preview(key,config,values,cached_only=True):
    global own_view_data,own_preview_job
    own_preview_job=None
    if key!=own_active or not own_panel.winfo_manager():return
    try:
        own_view_data=personal.preview(key,config,values,selected_own_views(),cached_only=cached_only)
        if own_view_data is None:
            own_preview_job=w.after(120,show_own_preview,key,config,values,False)
            return
        grams=own_view_data[0].get('massGrams')
        if grams:
            value=f'{grams:.3f}'.rstrip('0').rstrip('.').replace('.',',') if grams>=0.001 else '< 0,001'
            own_mass.configure(text='Масса '+value+' г')
        else:
            own_mass.configure(text='Масса —')
        paint_own_preview()
    except Exception as error:
        own_mass.configure(text='Масса —')
        own_canvas.delete('all')
        own_info.configure(text=f'Предпросмотр недоступен. {error}')
        own_info.pack(before=own_canvas,anchor='w',padx=inset,pady=px(5))

def show_own(key):
    global own_active,own_setting,own_source,watched_model
    status.configure(text='')
    own_active=key
    config=own_standard_data[key]
    own_source=personal.template_path(key,config)
    try:
        info=own_source.stat()
        ready=True
        watched_model=(own_source,(info.st_size,info.st_mtime_ns))
    except OSError:
        ready=False
        own_source=None
    own_panel.grid(row=0,column=0,sticky='nsew')
    own_caption.configure(text=visible_caption(own_node(key)))
    own_heading.configure(text=tree.item(own_node(key),'text'))
    show_own_description(config)
    own_info.configure(text=('Выберите нужные значения переменных модели.' if config['fields'] else
                             'Модель доступна в исходном размере.') if ready else
                            'Нажмите правой кнопкой на модель и выберите «Привязать модель».')
    state=workspace_states.get((active_tab,workspace),{})
    restoring=workspace_switching and state.get('node')==own_node(key)
    previous=state.get('own',()) if restoring else ()
    execution_bar.pack_forget()
    param_mode.set(False)
    if ready and config.get('executions'):
        labels=personal.execution_labels(config)
        label_value,mode=mode_by_card.get(key,('',False))
        if restoring:
            label_value=state.get('execution',previous[0] if previous else '')
            mode=state.get('parameterized',False)
        execution_box.configure(values=labels)
        execution_box.current(labels.index(label_value) if label_value in labels else 0)
        param_mode.set(bool(mode and config.get('parameterSets',{}).get(str(execution_box.current()))))
        execution_bar.pack(side='bottom',after=own_controls,padx=inset,pady=px(5),fill='x')
        config=active_card()
    for i,(caption,box,strip) in enumerate(own_boxes):
        if ready and i<len(config['fields']):
            caption.configure(text=config['fields'][i]['label'])
            box.grid(row=0,column=i*2)
        else:
            box.grid_remove()
    if ready and len(config['fields'])==3:own_times2.grid(row=0,column=3,padx=px(7),pady=(px(19),0))
    else:own_times2.grid_remove()
    if ready and len(config['fields'])>=2:
        own_times.grid(row=0,column=1,padx=px(10),pady=(px(19),0))
    else:
        own_times.grid_remove()
    own_open.configure(state='normal' if ready else 'disabled')
    own_insert.configure(state='normal' if ready else 'disabled')
    own_setting=True
    for i,value in enumerate(own_fields):
        value.set(previous[i] if i<len(previous) else '')
    own_setting=False
    update_own_size(len(own_fields) if previous else 0,ready)

def own_values():
    config=active_card()
    if config.get('executions'):return [execution_box.current()]
    return [personal.number(value.get()) for value in own_fields[:len(config['fields'])]]

def choose_own_size(index,size):
    own_fields[index].set(personal.format_value(size))
    update_own_size(index)

def update_own_size(changed,ready=True):
    global own_view_data,own_preview_job
    if own_setting or own_active is None:return
    config=active_card()
    if own_preview_job is not None:
        w.after_cancel(own_preview_job)
        own_preview_job=None
    own_view_data=None
    own_mass.configure(text='Масса …' if ready else '')
    own_canvas.delete('all')
    own_info.pack_forget()
    if not ready:
        own_info.pack(before=own_note,anchor='w',padx=inset,pady=px(8))
        own_canvas.pack_forget()
        own_title_value.set(config['name'])
        return
    for i in range(len(config['fields'])):
        prefix=tuple(personal.number(v.get()) for v in own_fields[:i])
        options=sorted({row[i] for row in config['sizes'] if tuple(row[:i])==prefix})
        labels=[personal.format_value(n) for n in options]
        if own_fields[i].get() not in labels:
            own_fields[i].set(labels[0])
        own_boxes[i][2].show(options,personal.number(own_fields[i].get()))
    suffix=' × '.join(v.get() for v in own_fields[:len(config['fields'])])
    own_title_value.set(execution_box.get() if config.get('executions') else
                        (config.get('assemblyName') or (config['name']+' {размер}')).replace('{размер}',suffix).strip())
    own_info.configure(text='')
    own_canvas.pack(padx=inset,pady=(px(4),0),fill='both',expand=True)
    own_preview_job=w.after(1,show_own_preview,own_active,config,own_values())

def update_own_tree(select=None):
    load_own_catalog()
    if select and select.startswith('user:standard:') and personal.DEFAULT_SECTION in hidden_folders and own_standard_data.get(select.rsplit(':',1)[1],{}).get('parent')==personal.DEFAULT_SECTION:
        restore_folder(personal.DEFAULT_SECTION)
    reload_tree()
    if select and tree.exists(select):
        parent=tree.parent(select)
        while parent:
            tree.item(parent,open=True)
            parent=tree.parent(parent)
        tree.selection_set(select)
        tree.focus(select)
        tree.see(select)
    show_category()

def record_name(caption):
    text=simpledialog.askstring(caption,'Название',parent=w)
    return ' '.join(text.split()) if text else ''

def add_own_section(parent=''):
    title=record_name('Новая папка')
    if title:update_own_tree(personal.add_section(title,parent))

def configure_own(parent,key=None,source=None,refresh=False):
    config=own_standard_data.get(key)
    template=personal.template_path(key) if key else None
    linked=template is not None and template.is_file()
    if linked:
        source=template
    elif source is None:
        file=filedialog.askopenfilename(parent=w,title='Выбрать модель КОМПАСа',filetypes=[('Деталь КОМПАС-3D','*.m3d')])
        if not file:return
        source=Path(file)
    try:
        if linked and config.get('executions') and not refresh:
            if key!=own_active or not own_panel.winfo_manager():
                update_own_tree(own_node(key))
            i=execution_box.current() if key==own_active else 0
            card=personal.parameter_card(config,i)
            variables=personal.execution_variables(source,card)
            if not variables:raise ValueError('У выбранного исполнения нет свободных числовых переменных.')
            added=personal_dialog.open_form(w,source,variables,appearance,card,key,parent)
            if added:
                mode_by_card[key]=(personal.execution_labels(config)[i],True)
                update_own_tree(own_node(key))
                show_own(key)
            return
        variables,executions=personal.inspect(source,include_executions=True)
        if executions or (config and config.get('executions')):
            if not executions:raise ValueError('В модели больше нет нескольких исполнений.')
            title=simpledialog.askstring('Исполнения КОМПАСа',f'Найдено исполнений — {len(executions)}. Название в каталоге',
                initialvalue=config['name'] if config else source.stem,parent=w)
            if title and title.strip():
                card=dict(config or {},name=title.strip(),parent=parent,fields=[],sizes=[],executions=executions,executionMarks=variables)
                if config and config.get('parameterSets') and (executions!=config.get('executions') or variables!=config.get('executionMarks')):
                    if not messagebox.askyesno('Изменились исполнения','Список изменился. Сбросить привязки переменных для этой модели?',parent=w):return
                    card.pop('parameterSets',None)
                update_own_tree(own_node(personal.save(source,card,key)))
            return
        initial=config
        if config is not None and not linked:
            initial=dict(config,fields=[{'variable':n,'label':tag} for n,tag in (('d','Резьба, мм'),('L','Длина, мм')) if n in variables])
            initial['sizes']=[[variables[field['variable']] for field in initial['fields']]] if initial['fields'] else []
        added=personal_dialog.open_form(w,source,variables,appearance,initial,key,parent)
        if added:update_own_tree(own_node(added))
    except Exception as exc:
        messagebox.showwarning('Своя модель',str(exc),parent=w)

# Keep visibility local to this workstation and library. Scanning never removes models.
import hashlib
library_id=hashlib.sha256(str(ROOT.resolve()).casefold().encode('utf8')).hexdigest()[:20]
hidden_path=local_settings.PROFILE/('Скрытые папки-'+library_id+'.json')
hidden_folders=local_settings.read(hidden_path,{})
if not isinstance(hidden_folders,dict):hidden_folders={}

def change_visibility(updated,prefer=None):
    global hidden_folders,pick_tree_key
    try:local_settings.write(hidden_path,updated)
    except OSError as error:
        messagebox.showwarning('Список папок',str(error),parent=w)
        return
    hidden_folders=updated
    pick_tree_key=None
    reload_tree(prefer)
    show_category()

def hide_folder(item):
    title=tree.item(item,'text')
    if not messagebox.askyesno('Удалить из списка',
            f'Убрать «{title}» и всё содержимое из списка на этом ПК?\n\nФайлы останутся на диске. Вернуть папку можно через меню «Вернуть в список».',parent=w):
        return
    chain=[]
    node=item
    while node:
        chain.append(tree.item(node,'text'))
        node=tree.parent(node)
    updated=hidden_folders.copy()
    updated[item]=' / '.join(reversed(chain))
    change_visibility(updated,tree.parent(item))

def restore_folder(item):
    updated=hidden_folders.copy()
    updated.pop(item,None)
    change_visibility(updated,item)

def remove_own(item):
    title=tree.item(item,'text')
    if messagebox.askyesno('Удалить модель',f'Убрать «{title}» из общей библиотеки для всех пользователей? Файлы останутся на диске.',parent=w):
        key=item.rsplit(':',1)[1]
        personal.archive_standard(key,own_standard_data[key])
        update_own_tree(tree.parent(item))

def own_commands(menu,item):
    if item and caption_id(item):
        menu.add_command(label='Изменить описание стандарта…',command=lambda:edit_caption(item))
    if selection_active:return
    item=item or ''
    if item.startswith('user:standard:'):
        key=item.rsplit(':',1)[1]
        parent=own_standard_data[key].get('parent',personal.DEFAULT_SECTION)
        caption='Настроить переменные…' if personal.template_path(key).is_file() else 'Привязать модель…'
        menu.add_command(label=caption,command=lambda:configure_own(parent,key))
        if own_standard_data[key].get('executions'):
            menu.add_command(label='Обновить исполнения…',command=lambda:configure_own(parent,key,refresh=True))
        menu.add_command(label='Удалить модель…',command=lambda:remove_own(item))
    else:
        if item and not item.startswith(special):
            menu.add_command(label='Настройки вставки…',command=lambda:placement_settings_dialog(item))
        if not item or (item not in FAMILIES and item not in planned and not item.startswith(special)):
            menu.add_command(label='Добавить модель…',command=lambda:configure_own(item or personal.DEFAULT_SECTION))
            menu.add_command(label='Добавить папку…',command=lambda:add_own_section(item))
        if item and not item.startswith(special):
            menu.add_command(label='Удалить папку из списка…',command=lambda:hide_folder(item))
    if hidden_folders:
        restore=PopupMenu(tree,colors)
        for key,title in sorted(hidden_folders.items(),key=lambda entry:entry[1].casefold()):
            restore.add_command(title,lambda k=key:restore_folder(k))
        if len(hidden_folders)>1:
            restore.add_separator()
            restore.add_command('Вернуть все папки',lambda:change_visibility({}))
        menu.add_cascade('Вернуть в список',restore)

def load_own_catalog():
    global own_section_data,own_standard_data
    own_section_data=personal.sections()
    own_standard_data=personal.load()


def insert_own_nodes():
    if not tree.exists(personal.DEFAULT_SECTION):
        tree.insert('','end',iid=personal.DEFAULT_SECTION,text='Свои модели',open=True)
    pending={key:row for key,row in own_section_data.items() if not row.get('archived')}
    while pending:
        ready=[(key,row) for key,row in pending.items() if not row['parent'] or tree.exists(row['parent'])]
        if not ready:break
        for key,row in ready:
            tree.insert(row['parent'],'end',iid=key,text=row['name'],open=True)
            pending.pop(key)
    for key,config in own_standard_data.items():
        parent=config.get('parent',personal.DEFAULT_SECTION)
        if not config.get('archived') and tree.exists(parent):
            tree.insert(parent,'end',iid=own_node(key),text=config['name'])
tree_preferences.add_commands=own_commands

hint.configure(wraplength=px(450),justify='left')

def folder_rows(parent):
    for node in tree.get_children(parent):
        if node in FAMILIES or node.startswith('user:standard:') or groups.get(node) or node in planned:
            yield node,tree.item(node,'text')
        yield from folder_rows(node)

def visit_card(key):
    if not tree.exists(key):return
    parent=tree.parent(key)
    while parent:
        tree.item(parent,open=True)
        parent=tree.parent(parent)
    tree.selection_set(key)
    tree.focus(key)
    tree.see(key)
    tree.focus_set()

def render_card(canvas,key):
    if key in FAMILIES:
        fam=FAMILIES[key]
        spec=min(fam['files'],key=lambda r:abs(r['d']-5))
        length=min(spec['lengthsMm'],key=lambda n:abs(n-12))
        draw(spec['d'],length,canvas,spec,family_drive(fam),family_shape(fam),fam.get('setPoint'))
        return
    specs=[r['hardware'] for r in groups.get(key,[]) if r.get('hardware')]
    if specs:
        hardware_preview.draw(canvas,min(specs,key=lambda r:(abs(r['d']-5),abs((r.get('length') or 12)-12))),colors,px,font)
        return
    def message(text):
        canvas.delete('all')
        canvas.create_text(canvas.winfo_width()/2,canvas.winfo_height()/2,text=text,font=font(13),fill=colors['muted'])
    if key.startswith('user:standard:'):
        uid=key.rsplit(':',1)[1]
        config=own_standard_data[uid]
        values=[0] if config.get('executions') else next(iter(config['sizes']),[])
        views=tuple(own_orientations.get(uid,part_views.DEFAULT))
        def get_views(cached):return personal.preview(uid,config,values,views,cached_only=cached)
    else:
        import preview_cache
        row=next((r for r in groups.get(key,[]) if r['path'].lower().endswith('.m3d')),None)
        if not row:
            message('Модель не создана' if key in planned else 'Открыть список моделей')
            return
        path=(ROOT/row['path']).resolve()
        if not path.is_relative_to(lib.MODELS.resolve()):
            message('Модель вне папки библиотеки')
            return
        variant=dict(i=row['i'],name=row['name']) if row.get('i') is not None else None
        def get_views(cached):
            return preview_cache.get(path,variant or [],part_views.DEFAULT,None if cached else
                                     lambda:personal.build_preview(path,[],part_views.DEFAULT,variant))
    def request(cached):
        if not canvas.winfo_exists() or not gallery.winfo_ismapped():return
        try:
            data=get_views(cached)
            if data is None:
                message('Загрузка вида…')
                gallery.after(350,lambda:request(False))
                return
            def repaint(event=None):part_view_canvas.paint(canvas,data,colors,px,font)
            canvas.bind('<Configure>',repaint)
            repaint()
        except Exception:
            message('Открыть модель · предпросмотр недоступен')
    request(True)

def sync_captions(data):
    global shared_captions
    if data==shared_captions:return
    shared_captions=data
    if own_active and own_panel.winfo_manager():own_caption.configure(text=visible_caption(own_node(own_active)))
    if tab_search.get().strip():schedule_tab_search()
    if main.winfo_manager():family_text.configure(text=card_detail(family['folder']))
    if hardware_panel.winfo_manager():hardware_caption.configure(text=card_detail(hardware_folder))
    if gallery.winfo_manager():gallery.populate(gallery.heading['text'],gallery.rows,False)

def edit_caption(key):
    uid=caption_id(key)
    default=original_caption(key)
    if not uid:return
    try:data=captions.read()
    except (OSError,ValueError) as err:
        messagebox.showwarning('Описание стандарта',str(err),parent=w)
        return
    dialog=tk.Toplevel(w)
    dialog.title('Описание стандарта')
    dialog.transient(w)
    dialog.resizable(True,False)
    appearance.paint(dialog,bg='surface')
    label(dialog,tree.item(key,'text'),15,True).pack(anchor='w',padx=inset,pady=(inset,px(6)))
    field=ttk.Entry(dialog,font=font(14),width=48)
    field.pack(padx=inset,fill='x',ipady=px(3))
    field.insert(0,data.get(uid,default))
    field.selection_range(0,'end')
    label(dialog,'Для всех размеров и пользователей общей базы',12,False,gray).pack(anchor='w',padx=inset,pady=px(8))
    def save(event=None):
        value=field.get().strip()
        try:updated=captions.save(uid,'' if value==default else value,data.get(uid))
        except (OSError,ValueError) as err:
            messagebox.showwarning('Описание стандарта',str(err),parent=dialog)
            return 'break'
        dialog.destroy()
        sync_captions(updated)
        return 'break'
    def reset():
        field.delete(0,'end')
        field.insert(0,default)
        field.focus_set()
    actions=frame(dialog)
    actions.pack(fill='x',padx=inset,pady=(0,inset))
    button(actions,'По умолчанию',reset).pack(side='left')
    button(actions,'Сохранить',save,True).pack(side='right')
    button(actions,'Отмена',dialog.destroy).pack(side='right',padx=px(7))
    dialog.bind('<Escape>',lambda e:dialog.destroy())
    field.bind('<Return>',save)
    dialog.update_idletasks()
    local_settings.place_window(dialog)
    appearance.apply_title_bar(dialog)
    dialog.grab_set()
    field.focus_set()

family_text.configure(cursor='hand2',wraplength=px(210))
family_text.bind('<Double-Button-1>',lambda e:edit_caption(family['folder']))
hardware_caption.bind('<Double-Button-1>',lambda e:edit_caption(hardware_folder))
gallery=FolderGallery(content,px,font,colors,render_card,visit_card,visible_caption,edit_caption)
last_catalog_node=None
def show_category(event=None):
    global current,family,last_catalog_node
    if selection_active:
        if event is None or next(iter(tree.selection()),None)!=last_pick_node:
            refresh_pick_preview()
        return
    selected=tree.selection()
    item=selected[0] if selected else None
    if event is not None and item==last_catalog_node:return
    last_catalog_node=item
    folder=item[len(special):] if item and item.startswith(special) else item
    rows=groups.get(folder,())
    hardware=[row for row in rows if row.get('hardware')]
    if item in FAMILIES:page=main
    elif item and item.startswith('user:standard:'):page=own_panel
    elif hardware and not item.startswith(special):page=hardware_panel
    elif rows:page=custom
    elif item and tree.get_children(item):page=gallery
    else:page=empty
    for visible_page in content.grid_slaves():
        if visible_page is not page:visible_page.grid_remove()
    if item is None:
        empty_title.configure(text=workspace_titles[workspace])
        if tab_search.get().strip():
            hint.configure(text='По этому запросу ничего не найдено.')
        elif workspace=='favorites':
            hint.configure(text='Отметьте нужные позиции звёздочкой в каталоге.')
        else:
            hint.configure(text='Выберите позицию в дереве.')
        empty.grid(row=0,column=0,sticky='nsew')
        status.configure(text='')
        return
    if page is gallery:
        rows_in_folder=list(folder_rows(item))
        if rows_in_folder:
            tree.item(item,open=True)
            gallery.grid(row=0,column=0,sticky='nsew')
            gallery.populate(tree.item(item,'text'),rows_in_folder)
            status.configure(text='')
            return
    if item.startswith('user:standard:'):
        show_own(item.rsplit(':',1)[1])
        return
    if item in FAMILIES:
        family=FAMILIES[item]
        if not main.winfo_manager():main.grid()
        choose(d if d in ROWS[item] else min(ROWS[item]),l)
        return
    if hardware and not item.startswith(special):
        show_hardware(item,hardware)
        return
    current=[row for row in rows if not row.get('hardware')] if item.startswith(special) else rows
    caption=tree.item(item,'text')
    if current:
        heading.configure(text=caption)
        custom.grid(row=0,column=0,sticky='nsew')
        query.set('')
        return
    empty_title.configure(text=caption)
    empty.grid(row=0,column=0,sticky='nsew')
    children=tree.get_children(item)
    planned_children=[(key.rsplit('/',1)[1],desc) for key,desc in planned.items()
                      if key.rpartition('/')[0]==item and key not in FAMILIES and not groups.get(key)]
    if item in planned:
        hint.configure(text=planned[item]+'\n\nМодель не создана')
    elif planned_children:
        listing='\n'.join(f'{standard} — {desc}' for standard,desc in planned_children)
        hint.configure(text='В планах\n'+listing+'\n\nГотовые модели доступны в дереве слева.')
    elif children:
        tree.item(item,open=True)
        hint.configure(text='Выберите вложенную папку слева')
    elif item==personal.DEFAULT_SECTION or item in own_section_data:
        hint.configure(text='Нажмите правой кнопкой и выберите «Добавить модель».')
    else:
        hint.configure(text='Добавьте модели и актуализируйте библиотеку')
    status.configure(text='')
def stamp():
    try:return lib.INDEX.stat().st_mtime_ns
    except FileNotFoundError:return None
def load_catalog():
    global match_key,pick_tree_key
    match_key=pick_tree_key=None
    global groups,last,FAMILIES,ROWS,screw_folders,copies,catalog_ready,search_names
    last=stamp()
    try:
        index=lib.read_index()
        groups=lib.entries(index)
        copies=lib.copied_families(index)
        load_own_catalog()
    except (ValueError,KeyError,OSError) as exc:
        messagebox.showwarning('Индекс библиотеки','Повторите актуализацию.\n'+str(exc),parent=w)
        groups={}
        copies={}
    FAMILIES={**stock_families,**copies}
    ROWS={**stock_rows,**{key:{r['d']:r for r in fam['files']} for key,fam in copies.items()}}
    screw_folders={key:screw_folder(fam) for key,fam in FAMILIES.items()}
    search_names={key:tuple(normalize(row.get('name') or '') for row in rows) for key,rows in groups.items()}
    for key,fam in FAMILIES.items():
        search_names[key]=search_names.get(key,())+tuple(
            normalize(name(row['d'],length,fam)) for row in fam['files'] for length in row['lengthsMm'])
    index_note_search()
    catalog_ready=True


def reload_tree(preferred=None,reuse=False):
    global pick_tree_key
    if not catalog_ready:load_catalog()
    if selection_active:
        fasteners,hardware=pick_matches()
        matching=set(fasteners)
        tree_key=(frozenset(matching),frozenset(hardware),tab_search.get())
        if reuse and tree_key==pick_tree_key:return
        paths=matching|{screw_folders[key] for key in matching}|set(hardware)
        pick_tree_key=tree_key
    else:
        pick_tree_key=None
        matching=set(FAMILIES)
        paths=set(groups)|matching|set(planned)|set(screw_folders.values())|{'Винты','Гайки','Шайбы','Штифты'}
    old=tree.selection()
    if not workspace_switching:tree_preferences.remember_branches()
    tree.delete(*tree.get_children())
    paths.discard('')
    for path in list(paths):
        parent=path.rpartition('/')[0]
        while parent:
            paths.add(parent)
            parent=parent.rpartition('/')[0]
    for path in sorted(paths,key=lambda k:(k.count('/'),k.casefold())):
        parent,_,folder=path.rpartition('/')
        if path in screw_folders:continue
        tree.insert(parent,'end',iid=path,text='Без папки' if path=='.' else folder,open=True)
    for key in FAMILIES:
        if key not in matching:continue
        tree.insert(screw_folders[key],'end',iid=key,text=FAMILIES[key]['name'],open=True)
        if not selection_active and key not in copies and groups.get(key):
            tree.insert(key,'end',iid=special+key,text='Другие модели',open=True)
    if not selection_active:
        for key,rows in groups.items():
            if (key not in FAMILIES and tree.exists(key) and any(row.get('hardware') for row in rows)
                and any(not row.get('hardware') for row in rows)):
                tree.insert(key,'end',iid=special+key,text='Другие модели',open=True)
        insert_own_nodes()
    for hidden in hidden_folders:
        if tree.exists(hidden):tree.delete(hidden)
    tree_preferences.planned={item for item in planned if item not in FAMILIES and not groups.get(item)}
    tree_preferences.apply(full_tree=not selection_active)
    fallback=None
    if not selection_active:
        if workspace=='favorites':
            retain_favorites()
            fallback=next((item for item in sorted(tree_preferences.favorites) if tree.exists(item)),None)
        else:
            fallback=lib.BUILTIN
    tokens=tuple(normalize(word) for word in tab_search.get().split())
    if tokens:filter_catalog_tree(tokens)
    selected=next((item for item in (preferred,*old,fallback) if item and tree.exists(item)),None)
    if selected is None and (tokens or hidden_folders):
        selected=first_search_result()
    tree_preferences.restore_branches()
    kit.schedule()
    if tokens:
        for item in list(tree_preferences.branch_state):
            if tree.exists(item):tree.item(item,open=True)
    if selected:
        tree.selection_set(selected)
        tree.focus(selected)
        if workspace_switching or not old or selected!=old[0]:tree.see(selected)
    sync_tab_title()
    schedule_columns()


def index_note_search():
    global note_search
    note_search={}
    for key,fam in FAMILIES.items():
        note_search[key]=tuple(normalize(note_rows.get(notes.builtin_key(row['d'],length,fam),('','',''))[2])
                               for row in fam['files'] for length in row['lengthsMm'])
    for key,rows in groups.items():
        note_search[key]=note_search.get(key,())+tuple(normalize(note_rows.get(notes.model_key(row),('','',''))[2]) for row in rows)

def filter_catalog_tree(tokens):
    def prune(parent):
        for item in tree.get_children(parent):
            label=normalize(' '.join((tree.item(item,'text'),item,original_caption(item),shared_captions.get(caption_id(item),''))))
            if all(token in label for token in tokens):continue
            if any(all(token in record or token in label for token in tokens)
                   for record in (*search_names.get(item,()),*note_search.get(item,()),
                                  normalize(own_standard_data.get(item.rsplit(':',1)[-1],{}).get('description','')))):continue
            prune(item)
            if not tree.get_children(item):tree.delete(item)
    prune('')


def first_search_result(parent=''):
    for item in tree.get_children(parent):
        if item in FAMILIES or item.startswith('user:standard:') or groups.get(item):
            return item
        found=first_search_result(item)
        if found:return found
    return None


def retain_favorites():
    favorites=tree_preferences.favorites
    def prune(parent):
        for item in tree.get_children(parent):
            if item in favorites:continue
            prune(item)
            if not tree.get_children(item):
                tree.delete(item)
    prune('')


def refresh_favorites(event=None):
    if workspace=='favorites':
        reload_tree()
        show_category()
from concurrent.futures import ThreadPoolExecutor
watch_pool=ThreadPoolExecutor(max_workers=1)
pending_watch=None
def name_stamp():
    try:
        info=component_names.FILE.stat()
        return info.st_size,info.st_mtime_ns
    except FileNotFoundError:return None

last_names=name_stamp()
def caption_update():
    try:
        version=captions.stamp()
        if version!=caption_stamp:return version,captions.read()
    except (OSError,ValueError):pass

def check_files(source):
    try:
        info=source.stat() if source else None
        return stamp(),notes.stamp(),(info.st_size,info.st_mtime_ns) if info else None,name_stamp(),caption_update()
    except (OSError,ValueError):return None

watched_model=None
def watch():
    global pending_watch,watched_model,display_names,last_names
    source=own_source if own_panel.winfo_manager() else None
    if pending_watch is None:
        pending_watch=(source,watch_pool.submit(check_files,source))
    origin,job=pending_watch
    if not job.done():
        w.after(100,watch)
        return
    pending_watch=None
    w.after(1100,watch)
    result=job.result()
    if result is None:return
    global caption_stamp
    index_time,notes_time,signature,names,changed=result
    if changed:
        caption_stamp,data=changed
        sync_captions(data)
    if last_names!=names:
        try:display_names=component_names.read()
        except (OSError,ValueError):return
        last_names=names
        if selection_active:refresh_pick_preview()
        elif main.winfo_manager():update_catalog_material()
        elif hardware_panel.winfo_manager():refresh_hardware()
        elif custom.winfo_manager():show_details()
    if index_time!=last:
        load_catalog()
        reload_tree()
        show_category()
    if notes_time!=note_stamp:refresh_notes()
    if origin and origin==source and watched_model and watched_model[0]==source and watched_model[1]!=signature:
        update_own_size(len(own_fields))
    if origin==source:watched_model=(source,signature)
def update_theme_icon():
    theme_button.configure(text='☀' if appearance.mode=='dark' else '☾')

def toggle_theme(choice=None):
    persisted=appearance.toggle() if choice is None else appearance.select(choice)
    refresh_appearance()
    if not persisted:report('Тема изменена для этого сеанса','error')

def refresh_appearance():
    manager_styles()
    if mat_page is not None:mat_page.browser.refresh_style()
    kit.refresh()
    kit.schedule()
    update_theme_icon()
    paint_modes()
    draw_browser_tabs()
    tree_preferences.inherit_colors=local_settings.read(local_settings.PREFERENCES,{}).get('inheritTreeColors',False)
    style.configure('Catalog.Treeview',rowheight=max(px(30),font(14,True,'tree').metrics('linespace')+px(8)))
    label_width.cache_clear()
    for key in browser_tabs:fit_tab_title(key)
    tree_preferences.refresh_colors()
    fit_tree_columns()
    table.tag_configure('alt',background=colors['subtle'])
    if gallery.winfo_manager():gallery.populate(gallery.heading['text'],gallery.rows,False)
    if main.winfo_manager():draw(d,l)
    if selection_active:refresh_pick_preview()
    if custom.winfo_manager():show_details()
    if hardware_panel.winfo_manager():refresh_hardware()
    if own_panel.winfo_manager():paint_own_preview()
    for bar in (builtin_note,hardware_note,pick_note,custom_note):
        bar.holder.configure(height=bar.required_height())
    w.minsize(*minimum_window())
    resize_content()

def open_settings():
    settings_dialog.show(w,appearance,ROOT,restart_with_library,refresh_appearance,restart_scale)

def restart_scale(values):
    import uuid
    token=uuid.uuid4().hex
    target=local_settings.PROFILE/('zoom-'+token+'.json')
    save_tabs()
    save_window_size()
    tabs=[dict(mode=mode,color=tab_colors.get(key),locked=key in locked_tabs,active=key==active_tab,
               state=workspace_states.get((key,mode),{}),
               other={m:v for (k,m),v in workspace_states.items() if k==key and m!=mode})
          for key,mode in browser_tabs.items()]
    local_settings.write(target,dict(tabs=tabs,display=local_settings.current_monitor(w)['Device']))
    try:
        local_settings.set_option('displayScale',values)
        cmd=[sys.executable] if getattr(sys,'frozen',False) else [sys.executable,str(Path(__file__).resolve())]
        subprocess.Popen(cmd+['--restore-scale',token])
    except OSError:
        target.unlink(missing_ok=True)
        raise
    w.destroy()

def restart_with_library(chosen):
    previous=local_settings.selected_root()
    save_window_size()
    local_settings.set_library(chosen)
    try:
        subprocess.Popen([sys.executable] if getattr(sys,'frozen',False) else [sys.executable,str(local_settings.APPLICATION/'Программа'/'client.pyw')])
    except OSError:
        local_settings.set_library(previous)
        raise
    w.destroy()

def theme_menu(x,y):
    return kit.themes(theme_button,toggle_theme)

def minimum_window():
    extra=max(0,max(appearance.typography(role)['size'] for role in ('ui','heading','description','button'))-10)
    return (min(px(740+30*extra),screen_width-px(20)),
            min(px(685+38*extra),screen_height-px(40)))

def resize_content(event=None):
    if event is not None and event.widget is not content:return
    inner_width=max(px(200),content.winfo_width()-2*inset)
    font_space=px(39*(max(appearance.typography(role)['size']
                         for role in ('ui','heading','description','button'))-card_font_size))
    remaining_height=content.winfo_height()-card_height-font_space
    compact=remaining_height < -px(25)
    for strip in (diameter_strip,length_strip,hardware_d_strip,hardware_l_strip):
        strip.set_compact(compact)
    for picker in (selectors,hardware_controls):
        picker.pack_configure(pady=px(3 if compact else 6))
    for actions in (catalog_actions,hardware_actions,pick_actions,own_actions):
        actions.pack_configure(pady=(0,px(8) if compact else inset))
    for name in (title,hardware_title,pick_title):
        name.pack_configure(pady=(px(4),px(3)) if compact else (px(9),px(6)))
    preview_adjustment=remaining_height+px(60) if compact else remaining_height if remaining_height<0 else remaining_height//2
    bonus=max(0,min(px(18),content.winfo_height()-px(575)-max(0,font_space)//3))
    preview_height=min(px(264),max(px(125),px(164)+preview_adjustment)+bonus)
    for canvas in (cv,custom_canvas):
        canvas.configure(height=preview_height)
    hardware_canvas.configure(height=max(px(154)+bonus,preview_height)+max(0,min(px(32),remaining_height+px(20))))
    for _,_,strip in own_boxes:
        strip.set_compact(content.winfo_height()<px(635+30*max(0,appearance.typography('ui')['size']-10)))
    wheel_height=max(px(92),min(px(148),content.winfo_height()-px(502)))
    for caption,wheel in pick_filter_widgets:
        if wheel.winfo_reqheight()!=wheel_height:wheel.configure(height=wheel_height)
        if event is None:wheel.redraw()
    pick_canvas.configure(height=max(px(94),min(px(226),content.winfo_height()-wheel_height-px(353)+bonus)))
    narrow=inner_width<px(425)
    for bar in (builtin_note,hardware_note,pick_note,custom_note):
        bar.edit.configure(wraplength=px(126) if narrow else 0,padx=px(10 if narrow else 14))
    for widget in (pick_summary,heading,details,own_heading,own_info,empty_title,hint):
        widget.configure(wraplength=inner_width)
    own_heading.configure(wraplength=inner_width-px(46))

update_theme_icon()
paint_modes()
draw_browser_tabs()
search_placeholder()
tree.bindtags(('PickNavigation',*tree.bindtags()))
tree.bind_class('PickNavigation','<Double-Button-1>',open_picked_standard)
# Coalesce keyboard repeats without delaying the selection highlight.
tree_job=None
def commit_selection():
    global tree_job
    tree_job=None
    sync_tab_title()
    show_category(True)

def queue_selection(event):
    global tree_job
    if tree_job is None:tree_job=w.after_idle(commit_selection)

tree.bind('<<TreeviewSelect>>',queue_selection,add='+')
tree.bind('<<TreeLabelsChanged>>',sync_tab_title,add='+')
tree.bind('<<TreeLabelsChanged>>',lambda e:show_category() if gallery.winfo_manager() else None,add='+')
tree.bind('<<FavoritesChanged>>',refresh_favorites)


def drag_kind(item):
    """Как вставлять позицию дерева перетаскиванием: family, own, hardware, rows или None."""
    if item in FAMILIES:return 'family'
    if item.startswith('user:standard:'):
        key=item.rsplit(':',1)[1]
        config=own_standard_data.get(key)
        return 'own' if config and personal.template_path(key,config).is_file() else None
    folder=item[len(special):] if item.startswith(special) else item
    rows=groups.get(folder) or ()
    if item.startswith(special):
        return 'rows' if any(not row.get('hardware') for row in rows) else None
    if any(row.get('hardware') for row in rows):return 'hardware'
    return 'rows' if rows else None


def quick_drag_enabled(item):
    # Любая позиция каталога с моделью: винты, гайки, шайбы, обычные и свои модели.
    return drag_kind(item) is not None


def drag_label(item):
    return FAMILIES[item]['name'] if item in FAMILIES else tree.item(item,'text')


def drag_entries(item,kind):
    """Варианты для окна выбора: (подпись, параметры вставки для run)."""
    result=[]
    if kind=='own':
        key=item.rsplit(':',1)[1]
        config=own_standard_data[key]
        if config.get('executions'):
            for index,caption in enumerate(personal.execution_labels(config)):
                result.append((caption,dict(folder=item,operation=personal.use,args=(key,config,[index],True))))
        elif config.get('fields') and config.get('sizes'):
            for sizes in config['sizes']:
                result.append((' × '.join(personal.format_value(n) for n in sizes),
                               dict(folder=item,operation=personal.use,args=(key,config,list(sizes),True))))
        else:
            result.append((config['name'],dict(folder=item,operation=personal.use,args=(key,config,[],True))))
        return result
    folder=item[len(special):] if item.startswith(special) else item
    rows=groups.get(folder,())
    if kind=='hardware':
        panel=not selection_active and hardware_panel.winfo_ismapped() and hardware_folder==item
        for row in rows:
            if not row.get('hardware'):continue
            caption=' · '.join(x for x in (nominal(row),row['name']) if x)
            result.append((caption,dict(folder=item,operation=use_catalog_row,args=(row,True,panel))))
    else:
        for row in rows:
            if item.startswith(special) and row.get('hardware'):continue
            caption=' · '.join(x for x in (nominal(row) if row.get('d') else '',
                                          row['name'] or Path(row['path']).stem,Path(row['path']).name) if x)
            result.append((caption,dict(folder=item,operation=use_catalog_row,args=(row,True,False))))
    return result


def entry_dialog(title,entries,accept):
    """Окно выбора типоразмера со строкой поиска. Enter или двойной щелчок вставляют позицию."""
    dialog=tk.Toplevel(w)
    dialog.withdraw()
    dialog.title(title)
    dialog.resizable(False,False)
    dialog.transient(w)
    dialog.attributes('-topmost',True)
    appearance.paint(dialog,bg='surface')
    text=tk.StringVar()
    field=ttk.Entry(dialog,textvariable=text,width=52,font=font(14))
    field.pack(fill='x',padx=inset,pady=(inset,px(6)),ipady=px(3))
    results=tk.Listbox(dialog,width=52,height=12,exportselection=False,bd=0,activestyle='none',font=font(13))
    appearance.paint(results,bg='subtle',fg='text',selectbackground='selected',selectforeground='selected_text')
    results.pack(fill='both',expand=True,padx=inset)
    hint_text='Enter / двойной щелчок — вставить    Esc — отмена'
    feedback=label(dialog,hint_text,12,False,gray,anchor='w')
    feedback.pack(fill='x',padx=inset,pady=(px(6),inset))
    shown=[]

    def refill(*args):
        words=[normalize(word) for word in text.get().split()]
        shown.clear()
        results.delete(0,'end')
        for caption,spec in entries:
            haystack=normalize(caption)
            if all(word in haystack for word in words):
                shown.append(spec)
                results.insert('end',caption)
        if shown:results.selection_set(0)
        feedback.configure(text=hint_text if shown else 'Ничего не найдено')

    def move(step):
        if not shown:return 'break'
        picked=results.curselection()
        index=max(0,min(len(shown)-1,(picked[0] if picked else 0)+step))
        results.selection_clear(0,'end')
        results.selection_set(index)
        results.see(index)
        return 'break'

    def choose(event=None):
        picked=results.curselection()
        if not picked:return 'break'
        spec=shown[picked[0]]
        dialog.destroy()
        accept(spec)
        return 'break'

    text.trace_add('write',refill)
    for sequence,step in (('<Down>',1),('<Up>',-1),('<Next>',8),('<Prior>',-8)):
        field.bind(sequence,lambda event,offset=step:move(offset))
    for control in (field,dialog):
        for sequence in ('<Return>','<KP_Enter>'):
            control.bind(sequence,choose)
    results.bind('<Double-Button-1>',choose)
    dialog.bind('<Escape>',lambda e:dialog.destroy())
    refill()
    dialog.update_idletasks()
    local_settings.place_window(dialog)
    dialog._okbsp_placed=True
    dialog.deiconify()
    appearance.apply_title_bar(dialog)
    dialog.grab_set()
    dialog.lift()
    dialog.focus_force()
    field.focus_set()
    return dialog


def drop_standard(item,x,y):
    import win32gui
    import win32process

    hit=win32gui.WindowFromPoint((x,y))
    if not hit:return
    target_window=win32gui.GetAncestor(hit,2)
    if target_window==win32gui.GetAncestor(w.winfo_id(),2):return
    kind=drag_kind(item)
    if kind is None:return
    try:
        application=app()
        main_window=int(application.MainWindowHandle)
        if win32process.GetWindowThreadProcessId(target_window)[1]!=win32process.GetWindowThreadProcessId(main_window)[1]:
            report('Перетащите '+drag_label(item)+' в окно активной сборки КОМПАСа.')
            return
        document=application.ActiveDocument
        require(document and document.DocumentType==5,'Сделайте сборку активной в КОМПАСе.')
    except Exception as error:
        report(str(error),'error')
        return
    if kind=='family':
        selected_family=FAMILIES[item]
        pair=catalog_pair() if family is selected_family and main.winfo_manager() else materials.DEFAULT
        quick_size_dialog(selected_family,pair,document.Reference,target_window)
        return
    entries=drag_entries(item,kind)
    if not entries:
        report('Для этой позиции нет доступных типоразмеров.','error')
        return
    target=document.Reference
    entry_dialog(drag_label(item),entries,
                 lambda spec:run(True,dict(spec,target=target,window=target_window)))


def quick_size_dialog(selected_family,pair,target,target_window):
    dialog=tk.Toplevel(w)
    dialog.withdraw()
    dialog.title(selected_family['name'])
    dialog.resizable(False,False)
    dialog.transient(w)
    dialog.attributes('-topmost',True)
    appearance.paint(dialog,bg='surface')
    fields=frame(dialog)
    fields.pack(fill='both',padx=inset,pady=(inset,px(6)))
    entries=[]
    captions=[]
    for column,caption in enumerate(('Диаметр, мм','Длина, мм')):
        text=label(fields,caption,13,True)
        text.grid(row=0,column=column,sticky='w',padx=(0,px(10)),pady=(0,px(4)))
        field=ttk.Entry(fields,width=11,font=font(18,True),justify='center')
        field.grid(row=1,column=column,sticky='ew',padx=(0,px(10)))
        entries.append(field)
        captions.append(text)
    feedback=label(dialog,'ЛКМ / Tab — поле    Enter / пробел — вставить',12,False,gray,anchor='w')
    feedback.pack(fill='x',padx=inset,pady=(0,inset))

    def focus(index):
        entries[index].focus_set()
        entries[index].selection_range(0,'end')
        for i,caption in enumerate(captions):
            appearance.paint(caption,fg='accent' if i==index else 'text')

    active_index=0
    def cycle(event=None):
        nonlocal active_index
        active_index=1-active_index
        focus(active_index)
        return 'break'

    def read_size(index):
        return float(entries[index].get().strip().replace(',','.'))

    def accept(event=None):
        nonlocal active_index
        specs=ROWS[selected_family['folder']]
        for index in range(2):
            try:
                number=read_size(index)
            except ValueError:
                number=None
            if index==0 and number in specs:
                diameter=specs[number]['d']
            elif index==1 and number in specs[diameter]['lengthsMm']:
                lengths=specs[diameter]['lengthsMm']
                length=lengths[lengths.index(number)]
            else:
                active_index=index
                message='Укажите диаметр из каталога.' if index==0 else f'Для М{diameter:g} такой длины нет.'
                feedback.configure(text=message)
                appearance.paint(feedback,fg='error')
                focus(index)
                return 'break'
        dialog.destroy()
        run(True,dict(folder=selected_family['folder'],operation=perform,
                      args=(diameter,length,True,selected_family,pair),
                      name=assembly_name(diameter,length,selected_family,pair),
                      target=target,window=target_window))
        return 'break'

    for control in (*entries,*captions,fields,feedback,dialog):
        control.bind('<Button-1>',cycle)
    for control in (*entries,dialog):
        for sequence in ('<Tab>','<Shift-Tab>'):
            control.bind(sequence,cycle)
        for sequence in ('<Return>','<KP_Enter>','<space>'):
            control.bind(sequence,accept)
    dialog.bind('<Escape>',lambda e:dialog.destroy())
    dialog.update_idletasks()
    local_settings.place_window(dialog)
    dialog._okbsp_placed=True
    dialog.deiconify()
    appearance.apply_title_bar(dialog)
    dialog.grab_set()
    dialog.lift()
    dialog.focus_force()
    focus(0)
    return dialog


if sys.platform=='win32':
    from catalog_drag import CatalogDrag
    tree_preferences.external=CatalogDrag(tree,appearance,drag_label,drop_standard,px(5))
    tree_preferences.external_enabled=quick_drag_enabled


def insert_on_enter(event):
    if mat_page is not None and mat_page.winfo_manager():return
    if isinstance(event.widget,FilterWheel) or event.widget.winfo_class() in ('Entry','TEntry','Text','TCombobox','Button','TButton'):return
    if w.grab_current() is not None:return
    if (selection_active and (pick_result or pick_hardware_result)) or any(
            page.winfo_manager() for page in (main,hardware_panel,own_panel,custom)):
        if own_panel.winfo_manager() and own_insert['state']=='disabled':return
        run(True)
        return 'break'

def import_dropped(paths):
    if mat_page is not None and mat_page.winfo_manager():return
    if w.grab_current() is not None:return
    for path in paths:
        if path.suffix.casefold()=='.m3d' and path.is_file():
            configure_own(personal.DEFAULT_SECTION,source=path)

if sys.platform=='win32':
    import file_drop
    w.after_idle(lambda:file_drop.enable(w,import_dropped))
w.bind('<Return>',insert_on_enter,add='+')
w.bind('<Control-t>',lambda e: 'break' if mat_page is not None and mat_page.winfo_manager() else new_browser_tab(e))
w.bind('<Control-w>',lambda e: 'break' if mat_page is not None and mat_page.winfo_manager() else close_active_browser_tab(e))
w.bind('<Control-f>',lambda e: focus_search(mat_page.browser.entry,select=True) if mat_page is not None and mat_page.winfo_manager() else focus_tab_search(e))
reload_tree()
restore_tabs()
watch()
w.update_idletasks()
content.bind('<Configure>',resize_content)
w.minsize(*minimum_window())
if 'width' in window_size and 'height' in window_size:
    min_width,min_height=minimum_window()
    width=max(min_width,min(px(window_size['width']),screen_width-px(20)))
    height=max(min_height,min(px(window_size['height']),screen_height-px(40)))
    local_settings.place_window(w,width,height)
else:
    local_settings.place_window(w,max(minimum_window()[0],min(px(850),screen_width-18)),max(minimum_window()[1],min(px(800),screen_height-40)))
w.bind('<Configure>',lambda event:fit_tree_width() if event.widget is w else None,add='+')
w.protocol('WM_DELETE_WINDOW',lambda:(save_tabs(),save_window_size(),w.destroy()))
if __name__=='__main__':w.mainloop()
