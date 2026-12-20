def update_own_tree(select=None):
    load_own_catalog()
    if select and select.startswith('user:standard:') and personal.DEFAULT_SECTION in hidden_folders and own_standard_data.get(select.rsplit(':',1)[1],{}).get('parent')==personal.DEFAULT_SECTION:
        restore_folder(personal.DEFAULT_SECTION)
    reload_tree()
    if select and tree.exists(select):
        parent=tree.parent(select)
        while parent:
            tree.item(parent,open=True)
            parent=tree.parent(parent)
        tree.selection_set(select)
        tree.focus(select)
        tree.see(select)
    show_category()

def record_name(caption):
    text=simpledialog.askstring(caption,'Название',parent=w)
    return ' '.join(text.split()) if text else ''

def add_own_section(parent=''):
    title=record_name('Новая папка')
    if title:update_own_tree(personal.add_section(title,parent))

def configure_own(parent,key=None,source=None,refresh=False):
    config=own_standard_data.get(key)
    template=personal.template_path(key) if key else None
    linked=template is not None and template.is_file()
    if linked:
        source=template
    elif source is None:
        file=filedialog.askopenfilename(parent=w,title='Выбрать модель КОМПАСа',filetypes=[('Деталь КОМПАС-3D','*.m3d')])
        if not file:return
        source=Path(file)
    try:
        if linked and config.get('executions') and not refresh:
            if key!=own_active or not own_panel.winfo_manager():
                update_own_tree(own_node(key))
            i=execution_box.current() if key==own_active else 0
            card=personal.parameter_card(config,i)
            variables=personal.execution_variables(source,card)
            if not variables:raise ValueError('У выбранного исполнения нет свободных числовых переменных.')
            added=personal_dialog.open_form(w,source,variables,appearance,card,key,parent)
            if added:
                mode_by_card[key]=(personal.execution_labels(config)[i],True)
                update_own_tree(own_node(key))
                show_own(key)
            return
        variables,executions=personal.inspect(source,include_executions=True)
        if executions or (config and config.get('executions')):
            if not executions:raise ValueError('В модели больше нет нескольких исполнений.')
            title=simpledialog.askstring('Исполнения КОМПАСа',f'Найдено исполнений — {len(executions)}. Название в каталоге',
                initialvalue=config['name'] if config else source.stem,parent=w)
            if title and title.strip():
                card=dict(config or {},name=title.strip(),parent=parent,fields=[],sizes=[],executions=executions,executionMarks=variables)
                if config and config.get('parameterSets') and (executions!=config.get('executions') or variables!=config.get('executionMarks')):
                    if not messagebox.askyesno('Изменились исполнения','Список изменился. Сбросить привязки переменных для этой модели?',parent=w):return
                    card.pop('parameterSets',None)
                update_own_tree(own_node(personal.save(source,card,key)))
            return
        initial=config
        if config is not None and not linked:
            initial=dict(config,fields=[{'variable':n,'label':tag} for n,tag in (('d','Резьба, мм'),('L','Длина, мм')) if n in variables])
            initial['sizes']=[[variables[field['variable']] for field in initial['fields']]] if initial['fields'] else []
        added=personal_dialog.open_form(w,source,variables,appearance,initial,key,parent)
        if added:update_own_tree(own_node(added))
    except Exception as exc:
        messagebox.showwarning('Своя модель',str(exc),parent=w)

# Keep visibility local to this workstation and library. Scanning never removes models.
import hashlib
library_id=hashlib.sha256(str(ROOT.resolve()).casefold().encode('utf8')).hexdigest()[:20]
hidden_path=local_settings.PROFILE/('Скрытые папки-'+library_id+'.json')
hidden_folders=local_settings.read(hidden_path,{})
if not isinstance(hidden_folders,dict):hidden_folders={}

def change_visibility(updated,prefer=None):
    global hidden_folders,pick_tree_key
    try:local_settings.write(hidden_path,updated)
    except OSError as error:
        messagebox.showwarning('Список папок',str(error),parent=w)
        return
    hidden_folders=updated
    pick_tree_key=None
    reload_tree(prefer)
    show_category()

def hide_folder(item):
    title=tree.item(item,'text')
    if not messagebox.askyesno('Удалить из списка',
            f'Убрать «{title}» и всё содержимое из списка на этом ПК?\n\nФайлы останутся на диске. Вернуть папку можно через меню «Вернуть в список».',parent=w):
        return
    chain=[]
    node=item
    while node:
        chain.append(tree.item(node,'text'))
        node=tree.parent(node)
    updated=hidden_folders.copy()
    updated[item]=' / '.join(reversed(chain))
    change_visibility(updated,tree.parent(item))

def restore_folder(item):
    updated=hidden_folders.copy()
    updated.pop(item,None)
    change_visibility(updated,item)

def remove_own(item):
    title=tree.item(item,'text')
    if messagebox.askyesno('Удалить модель',f'Убрать «{title}» из общей библиотеки для всех пользователей? Файлы останутся на диске.',parent=w):
        key=item.rsplit(':',1)[1]
        personal.archive_standard(key,own_standard_data[key])
        update_own_tree(tree.parent(item))

def own_commands(menu,item):
    if item and caption_id(item):
        menu.add_command(label='Изменить описание стандарта…',command=lambda:edit_caption(item))
    if selection_active:return
    item=item or ''
    if item.startswith('user:standard:'):
        key=item.rsplit(':',1)[1]
        parent=own_standard_data[key].get('parent',personal.DEFAULT_SECTION)
        caption='Настроить переменные…' if personal.template_path(key).is_file() else 'Привязать модель…'
        menu.add_command(label=caption,command=lambda:configure_own(parent,key))
        if own_standard_data[key].get('executions'):
            menu.add_command(label='Обновить исполнения…',command=lambda:configure_own(parent,key,refresh=True))
        menu.add_command(label='Удалить модель…',command=lambda:remove_own(item))
    else:
        if item and not item.startswith(special):
            menu.add_command(label='Настройки вставки…',command=lambda:placement_settings_dialog(item))
        if not item or (item not in FAMILIES and item not in planned and not item.startswith(special)):
            menu.add_command(label='Добавить модель…',command=lambda:configure_own(item or personal.DEFAULT_SECTION))
            menu.add_command(label='Добавить папку…',command=lambda:add_own_section(item))
        if item and not item.startswith(special):
            menu.add_command(label='Удалить папку из списка…',command=lambda:hide_folder(item))
    if hidden_folders:
        restore=PopupMenu(tree,colors)
        for key,title in sorted(hidden_folders.items(),key=lambda entry:entry[1].casefold()):
            restore.add_command(title,lambda k=key:restore_folder(k))
        if len(hidden_folders)>1:
            restore.add_separator()
            restore.add_command('Вернуть все папки',lambda:change_visibility({}))
        menu.add_cascade('Вернуть в список',restore)

def load_own_catalog():
    global own_section_data,own_standard_data
    own_section_data=personal.sections()
    own_standard_data=personal.load()


def insert_own_nodes():
    if not tree.exists(personal.DEFAULT_SECTION):
        tree.insert('','end',iid=personal.DEFAULT_SECTION,text='Свои модели',open=True)
    pending={key:row for key,row in own_section_data.items() if not row.get('archived')}
    while pending:
        ready=[(key,row) for key,row in pending.items() if not row['parent'] or tree.exists(row['parent'])]
        if not ready:break
        for key,row in ready:
            tree.insert(row['parent'],'end',iid=key,text=row['name'],open=True)
            pending.pop(key)
    for key,config in own_standard_data.items():
        parent=config.get('parent',personal.DEFAULT_SECTION)
        if not config.get('archived') and tree.exists(parent):
            tree.insert(parent,'end',iid=own_node(key),text=config['name'])
tree_preferences.add_commands=own_commands

hint.configure(wraplength=px(450),justify='left')

