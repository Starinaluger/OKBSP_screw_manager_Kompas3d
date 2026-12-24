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
        ('color_mode','Цвет · способ задания',(folder_placement.COLOR_BY_LAYER,)),
    ):
        label(dialog,caption,13,True).pack(anchor='w',padx=inset,pady=(px(7),px(3)))
        box=ttk.Combobox(dialog,width=42,values=(inherit,unchanged,*values),
                         state='readonly' if field=='color_mode' else 'normal')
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
    if matches and len(matches)<=placement.count:
        labels,errors=[],[]
        for part in matches:
            applied,failed=placement.apply(a,doc,part)
            labels.extend(text for text in applied if text not in labels)
            errors.extend(text for text in failed if text not in errors)
        if len(matches)>1:labels.append(f'винтов: {len(matches)}')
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
    seat_faces=quick.get('seat') if quick is not None else None
    def selected_seat(selected_family):
        """Выделенные в сборке плоскость и отверстие: винт сядет по ним без щелчка."""
        nonlocal seat_faces
        if not insert:return
        import seat
        try:
            document=app().ActiveDocument
            faces=seat.selected(document,bool(selected_family.get('setPoint'))) if document and document.DocumentType==5 else None
            seat_faces=faces if faces is not None and faces.ready else None
        except Exception:
            seat_faces=None
    def execute(folder,operation,*args,component_name=''):
        nonlocal placement
        settings=folder_placement.inherited(folder_placement.read(),placement_folders(folder)) if insert else {}
        placement=folder_placement.Placement(settings,component_name) if settings or component_name else None
        token=folder_placement.CURRENT_INSERT.set(placement)
        import seat
        try:
            with seat.seating(seat_faces):
                return operation(*args)
        finally:
            folder_placement.CURRENT_INSERT.reset(token)
    try:
        if quick is not None and quick.get('export') is not None:
            # Перетаскивание в папку: файл исполнения сохраняется туда, сборка не нужна.
            with saving_to_folder(quick['export']):
                result=quick['operation'](*quick['args'])
            report(result,blue)
            return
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
                selected_seat(selected_family)
                result=execute(selected_family['folder'],perform,diameter,length,insert,selected_family,pick_pair)
        elif own_panel.winfo_manager():
            result=execute(own_node(own_active),personal.use,own_active,active_card(),own_values() if insert else (),insert)
        elif hardware_panel.winfo_manager():
            result=execute(hardware_folder,use_catalog_row,hardware_row,insert)
        elif main.winfo_manager():
            selected_seat(family)
            result=execute(family['folder'],perform,d,l,insert,family,catalog_pair())
        else:
            picked=table.selection()
            require(picked,'Выберите модель из списка.')
            row=visible[int(picked[0])]
            result=execute(next(iter(tree.selection()),''),use_catalog_row,row,insert)
        if seat_faces is not None and seat_faces.done:
            if placement:placement.count=seat_faces.placed
            if seat_faces.error:messagebox.showwarning('Вставка по граням',seat_faces.error,parent=w)
        elif seat_faces is not None and seat_faces.error:
            result=f'По граням не сел: {seat_faces.error} {result}'
        report(result,blue)
        if insert:
            hwnd=quick['window'] if quick is not None else int(app().MainWindowHandle)
            if not w.attributes('-topmost'):
                w.iconify()
            ctypes.windll.user32.SetForegroundWindow(ctypes.c_void_p(hwnd))
            if seat_faces is not None and seat_faces.done:
                # Винт уже на месте: щелчка не ждём, сразу применяем настройки папки.
                if placement and placement.document:
                    completed=threading.Event()
                    completed.set()
                    watch_placement(placement,completed)
                return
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
