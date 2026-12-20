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


