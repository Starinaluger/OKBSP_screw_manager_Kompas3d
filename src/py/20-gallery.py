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
