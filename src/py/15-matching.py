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

def pick_tip():
    return 'Выберите головку, выделите в КОМПАСе плоскость и отверстие — программа предложит размер' if pick_kind=='screw' else ''

def set_pick_kind(kind):
    global pick_kind
    if kind==pick_kind:return
    pick_kind=kind
    pick_heading.configure(text={'screw':'Подбор винта','nut':'Подбор гайки','washer':'Подбор шайбы'}[kind])
    for key,tab in pick_tabs.items():
        button_style(tab,'selected' if key==kind else 'normal')
    report(pick_tip())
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

def can_pick_by_head():
    """Головка выбрана: стандарт и размер можно выбрать уже при вставке."""
    return pick_kind=='screw' and selection_head.get()!='Любая' and bool(pick_matches()[0])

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
        by_head=can_pick_by_head()
        pick_summary.configure(text='Выберите стандарт в дереве или нажмите «Вставить в сборку».' if by_head else
                               'Выберите стандарт в дереве.' if candidates else 'Нет моделей с выбранными параметрами.')
        pick_note.set_mass()
        pick_note.show(None)
        pick_insert.configure(state='normal' if by_head else 'disabled')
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
    report(pick_tip())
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


