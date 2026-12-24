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
    import folder_drop
    try:
        folder=folder_drop.folder_at((x,y))
    except Exception as error:
        report(str(error),'error')
        return
    if folder is not None:
        drop_to_folder(item,kind,folder)
        return
    try:
        application=app()
        main_window=int(application.MainWindowHandle)
        if win32process.GetWindowThreadProcessId(target_window)[1]!=win32process.GetWindowThreadProcessId(main_window)[1]:
            report('Перетащите '+drag_label(item)+' в окно активной сборки КОМПАСа или в папку.')
            return
        document=application.ActiveDocument
        require(document and document.DocumentType==5,'Сделайте сборку активной в КОМПАСе.')
    except Exception as error:
        report(str(error),'error')
        return
    if kind=='family':
        selected_family=FAMILIES[item]
        pair=catalog_pair() if family is selected_family and main.winfo_manager() else materials.DEFAULT
        hole,faces=selected_hole(document,selected_family)
        asked=ctypes.windll.user32.GetAsyncKeyState(0x10)&0x8000
        if hole is not None and not hole.warning and faces is not None and not asked:
            # Место и размер известны: вставляем сразу. С Shift или при замечании — через окно.
            insert_size(selected_family,pair,hole.d,hole.length,document.Reference,target_window,seat_faces=faces)
            return
        quick_size_dialog(selected_family,pair,document.Reference,target_window,hole=hole,seat_faces=faces)
        return
    entries=drag_entries(item,kind)
    if not entries:
        report('Для этой позиции нет доступных типоразмеров.','error')
        return
    target=document.Reference
    entry_dialog(drag_label(item),entries,
                 lambda spec:run(True,dict(spec,target=target,window=target_window)))


def drop_to_folder(item,kind,folder):
    """Сохранить выбранное исполнение позиции файлом в папку Проводника или на рабочий стол."""
    if kind=='family':
        selected_family=FAMILIES[item]
        pair=catalog_pair() if family is selected_family and main.winfo_manager() else materials.DEFAULT
        quick_size_dialog(selected_family,pair,None,None,export=folder)
        return
    entries=drag_entries(item,kind)
    if not entries:
        report('Для этой позиции нет доступных типоразмеров.','error')
        return
    entry_dialog(drag_label(item)+' → '+folder.name,entries,lambda spec:run(True,dict(spec,export=folder)))


def selected_hole(document,selected_family,specs=None):
    """(размер по выделенному отверстию, грани для посадки). None — не выделено или не подобрано."""
    import hole_size
    import seat
    hole=faces=None
    try:
        pointed=bool(selected_family.get('setPoint'))
        faces=seat.selected(document,pointed)
        specs=specs or ROWS[selected_family['folder']]
        found=[]
        if pointed:
            # Установочный винт: длина от упора до края отверстия.
            for one in faces.every:
                room=seat.stop_room(document,one) if one.hole is not None else None
                if room is not None:found.append(hole_size.suggest_set(hole_size.measure(one.hole),*room,specs))
            if not found:faces=None
        else:
            for one in faces.every:
                holes=[hole_size.measure(face) for face in one.holes]
                if selected_family.get('countersunk') and one.cone is not None and holes:
                    # Длина потайного винта считается вместе с головкой.
                    largest=max(holes,key=lambda item:item.diameter)
                    largest.depth+=one.cone.GetConeParam()[1]
                found.append(hole_size.suggest(holes,specs))
        # Для разных отверстий: меньший диаметр и длина, которая подходит всем.
        hole=min(filter(None,found),key=lambda item:(item.d,item.length),default=None)
    except Exception:
        # Подсказка необязательна: без неё размеры вводят вручную.
        pass
    return hole,faces if faces is not None and faces.ready else None


def insert_picked():
    """Кнопка «Вставить в сборку» в подборе: размер предлагается по выделенному отверстию."""
    if pick_job is not None or search_job is not None:return
    if pick_hardware_result or not (pick_result or can_pick_by_head()):
        return run(True)
    if pick_result:
        return insert_family(pick_result[2])
    families=[FAMILIES[folder] for folder in pick_matches()[0]]
    if len(families)==1:
        return insert_family(families[0])
    from types import SimpleNamespace
    names={fam['name']:fam for fam in families}
    place=SimpleNamespace(widget=pick_insert,x_root=pick_insert.winfo_rootx(),y_root=pick_insert.winfo_rooty())
    size_menu(place,list(names),None,str,lambda name:insert_family(names[name]))


def insert_family(selected_family):
    specs={}
    for row,length in matching_sizes(selected_family):
        specs.setdefault(row['d'],dict(row,lengthsMm=[]))['lengthsMm'].append(length)
    exact=sum(len(row['lengthsMm']) for row in specs.values())==1
    try:
        application=app()
        document=application.ActiveDocument
        require(document and document.DocumentType==5,'Сделайте сборку активной в КОМПАСе.')
        window=int(application.MainWindowHandle)
    except Exception as error:
        report(str(error),'error')
        messagebox.showwarning('База крепежа',str(error),parent=w)
        return
    # Размер целиком задан фильтрами: предлагать нечего.
    hole,faces=(None,None) if exact and pick_result else selected_hole(document,selected_family,specs)
    if hole is None and pick_result:
        return run(True)
    pairs=matching_materials(selected_family)
    pair=catalog_pair() if catalog_pair() in pairs else pairs[0]
    quick_size_dialog(selected_family,pair,document.Reference,window,hole=hole,seat_faces=faces)


def insert_size(selected_family,pair,diameter,length,target,target_window,export=None,seat_faces=None):
    run(True,dict(folder=selected_family['folder'],operation=perform,
                  args=(diameter,length,True,selected_family,pair),
                  name=assembly_name(diameter,length,selected_family,pair),
                  target=target,window=target_window,export=export,seat=seat_faces))


def quick_size_dialog(selected_family,pair,target,target_window,export=None,hole=None,seat_faces=None):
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
    if hole is not None:
        entries[0].insert(0,f'{hole.d:g}'.replace('.',','))
        entries[1].insert(0,f'{hole.length:g}'.replace('.',','))
    if hole is not None or seat_faces is not None:
        lines=[hole.note] if hole is not None else []
        if hole is not None and hole.warning:lines.append(hole.warning)
        lines.append('Enter / пробел — '+('вставить щелчком' if seat_faces is None else 'вставить по выделенным граням' if not seat_faces.others
                                           else f'вставить во все отверстия: {len(seat_faces.every)}'))
        feedback.configure(text='\n'.join(lines),justify='left')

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
        insert_size(selected_family,pair,diameter,length,target,target_window,export,seat_faces)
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
    # Размеры подставлены: чаще правят длину.
    active_index=0 if hole is None else 1
    focus(active_index)
    return dialog


if sys.platform=='win32':
    from catalog_drag import CatalogDrag
    tree_preferences.external=CatalogDrag(tree,appearance,drag_label,drop_standard,px(5))
    tree_preferences.external_enabled=quick_drag_enabled


