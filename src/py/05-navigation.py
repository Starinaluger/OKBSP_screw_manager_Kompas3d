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
    if star:Tooltip(control,appearance,'Избранное')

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
Tooltip(search_clear,appearance,'Очистить поиск')
tab_search.trace_add('write',lambda *args:schedule_tab_search())

def mark_navigation(in_selection):
    paint_modes()
    draw_browser_tabs()

tab_nodes={}
tab_colors={}
locked_tabs=set()
tabs_file=local_settings.PROFILE/'Закреплённые вкладки.json'
