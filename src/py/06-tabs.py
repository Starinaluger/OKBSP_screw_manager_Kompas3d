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
    Tooltip(plus,appearance,'Новая вкладка')
    plus.grid(row=0,column=len(browser_tabs),sticky='w')
    fit_tab_title()
