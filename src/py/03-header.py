header=panel(w,'header')
cat_width=min((32,40,44,48,52,56,60,64,68,72,80,88),key=lambda width:abs(width-px(32)))
cat_icon=tk.PhotoImage(file=str(Path(__file__).with_name(f'cat{cat_width}.png')))
cat_badge=appearance.paint(tk.Label(header,image=cat_icon,bd=0,highlightthickness=0),bg='header')
cat_badge.pack(side='left',padx=(inset,px(8)),pady=px(7))
import material_catalog
from tooltip import Tooltip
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

brand=label(header,'ОКБСП',11,False,gray)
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
def header_action(symbol,command,tip,margin=5,right=0):
    box=frame(header,'header',width=px(29),height=px(29))
    box.pack(side='right',padx=(px(margin),px(right)),pady=px(7))
    box.pack_propagate(False)
    control=button(box,symbol,command)
    control.configure(font=('Segoe UI Symbol',-px(15)),padx=0,pady=0,highlightthickness=0)
    button_style(control,'quiet')
    control.pack(fill='both',expand=True)
    Tooltip(control,appearance,tip)
    return control

settings_button=header_action('⚙',lambda:open_settings(),'Настройки',right=16)
theme_button=header_action('',lambda:toggle_theme(),'Светлая или тёмная тема\nПравая кнопка — выбрать другую')
theme_button.bind('<Button-3>',lambda event:theme_menu(event.x_root,event.y_root))
theme_button.bind('<Shift-F10>',lambda event:theme_menu(theme_button.winfo_rootx(),
                                                      theme_button.winfo_rooty()+theme_button.winfo_height()))
def toggle_pin():
    pinned=not bool(w.attributes('-topmost'))
    w.attributes('-topmost',pinned)
    button_style(pin_button,'selected' if pinned else 'quiet')

pin_button=header_action('📌',toggle_pin,'Держать окно поверх других')

