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
