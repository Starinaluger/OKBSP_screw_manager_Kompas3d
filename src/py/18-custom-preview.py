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

