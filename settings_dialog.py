"""Preferences for a workstation and a local theme editor."""
import tkinter as tk
import re
from tkinter import colorchooser,filedialog,messagebox,ttk
from tkinter.font import Font,families

from appearance import FONT_ROLES,FONT_SIZES,PALETTES,PROJECT_THEMES,THEME_NAMES
import local_settings
import project_files


COLOR_NAMES={
    'window':'Фон окна','surface':'Фон панелей','header':'Шапка','line':'Границы',
    'text':'Основной текст','muted':'Второстепенный текст','subtle':'Кнопки и поля',
    'hover':'Наведение','accent':'Основная кнопка','accent_hover':'Наведение на основную кнопку',
    'on_accent':'Текст основной кнопки','selected':'Фон выделения','selected_text':'Текст выделения',
    'note':'Фон подсказок','focus':'Рамка активного элемента','error':'Текст ошибки',
    'disabled':'Недоступный элемент','scroll':'Полоса прокрутки','drawing':'Фон предпросмотра',
    'edge':'Контур детали','dim':'Размеры','axis':'Оси','rim':'Кромка головки',
    'face':'Торец','head':'Головка','shaft':'Стержень','socket':'Шлиц',
}


def show(parent,appearance,root,restart,refresh,restart_scale=None):
    dialog=tk.Toplevel(parent)
    dialog.title('Настройки · ОКБСП')
    dialog.transient(parent)
    dialog.minsize(630,550)
    appearance.paint(dialog,bg='window')
    tabs=ttk.Notebook(dialog)
    tabs.pack(fill='both',expand=True,padx=12,pady=12)
    library=appearance.paint(tk.Frame(tabs,padx=16,pady=14),bg='surface')
    editor=appearance.paint(tk.Frame(tabs,padx=16,pady=14),bg='surface')
    tabs.add(library,text='Библиотека')
    tabs.add(editor,text='Тема и шрифт')
    windows=appearance.paint(tk.Frame(tabs,padx=16,pady=14),bg='surface')
    tabs.add(windows,text='Окна')

    def caption(frame,text,**options):
        return appearance.paint(tk.Label(frame,text=text,anchor='w',justify='left',**options),
                                fg='text',bg='surface')

    from tree_preferences import swatches,DEFAULT_SWATCHES,SWATCH_FILE,HEX_COLOR
    samples=appearance.paint(tk.Frame(tabs,padx=16,pady=14),bg='surface')
    tabs.add(samples,text='Цвета папок')
    caption(samples,'Цвета вкладок и дерева',font=appearance.font(12,True)).pack(fill='x')
    caption(samples,'Нажмите на образец или вставьте код цвета в поле рядом.').pack(fill='x',pady=(4,16))
    cards=appearance.paint(tk.Frame(samples),bg='surface')
    cards.pack(fill='x')
    edits=[]
    def select_sample(var):
        _,color=colorchooser.askcolor(color=var.get() if HEX_COLOR.fullmatch(var.get()) else '#557788',parent=dialog)
        if color:var.set(color)
    for i,code in enumerate(swatches()):
        cards.columnconfigure(i%2,weight=1)
        cell=appearance.paint(tk.Frame(cards),bg='surface')
        cell.grid(row=i//2,column=i%2,sticky='ew',pady=7,padx=(0,12))
        value=tk.StringVar(cell,value=code)
        edits.append(value)
        sample=tk.Button(cell,width=7,height=2,bg=code,activebackground=code,bd=0,cursor='hand2',command=lambda v=value:select_sample(v))
        sample.pack(side='left',padx=(0,10))
        ttk.Entry(cell,textvariable=value,width=12).pack(side='left',fill='x',expand=True)
        def redraw(*args,v=value,b=sample):
            if HEX_COLOR.fullmatch(v.get()):b.configure(bg=v.get(),activebackground=v.get())
        value.trace_add('write',redraw)
    feedback=caption(samples,'')
    feedback.pack(fill='x',pady=10)
    def save_samples():
        codes=[v.get().strip() for v in edits]
        if not all(HEX_COLOR.fullmatch(c) for c in codes):
            feedback.configure(text='Укажите все восемь цветов в формате #RRGGBB.')
            return
        try:local_settings.write(SWATCH_FILE,codes)
        except OSError as exc:messagebox.showerror('Палитра',str(exc),parent=dialog)
        else:feedback.configure(text='Палитра сохранена на этом компьютере.')
    ttk.Button(samples,text='По умолчанию',command=lambda:[v.set(c) for v,c in zip(edits,DEFAULT_SWATCHES)]).pack(side='left',anchor='n')
    ttk.Button(samples,text='Сохранить палитру',command=save_samples).pack(side='right',anchor='n')
    caption(windows,'Открывать новые окна',font=appearance.font(12,True)).pack(fill='x',pady=(0,8))
    window_position=tk.StringVar(windows,value=local_settings.window_position())
    def apply_window_position():
        try:
            local_settings.set_option('windowPosition',window_position.get())
        except OSError as error:
            messagebox.showwarning('Окна',str(error),parent=dialog)
    for mode,title in (('pointer','Под указателем'),('center','По центру экрана')):
        ttk.Radiobutton(windows,text=title,value=mode,variable=window_position,
                        command=apply_window_position).pack(anchor='w',pady=3)

    inherited=tk.BooleanVar(dialog,value=local_settings.read(local_settings.PREFERENCES,{}).get('inheritTreeColors',False))
    def save_tree_color():
        local_settings.set_option('inheritTreeColors',inherited.get())
        refresh()
    ttk.Checkbutton(samples,text='Распространять цвет папки на вложенные позиции',
                    variable=inherited,command=save_tree_color).pack(before=feedback,anchor='w',pady=(18,0))

    if restart_scale:
        zoom_page=appearance.paint(tk.Frame(tabs,padx=16,pady=14),bg='surface')
        tabs.add(zoom_page,text='Масштаб')
        caption(zoom_page,'Масштаб интерфейса',font=appearance.font(12,True)).pack(fill='x',pady=(0,10))
        caption(zoom_page,'Настройка сохраняется на этом ПК. При запуске используется экран под указателем.\nЕсли окно не помещается на экране, масштаб уменьшается.',wraplength=550).pack(fill='x',pady=(0,14))
        settings=local_settings.read(local_settings.PREFERENCES,{}).get('displayScale',{}).copy()
        current=local_settings.current_monitor(parent)['Device']
        changes={}
        options={'Авто' if not x else f'{x} %':x for x in local_settings.ZOOMS}
        for i,m in enumerate(local_settings.monitors(parent),1):
            device=m['Device']
            left,top,right,bottom=m['Monitor']
            row_zoom=appearance.paint(tk.Frame(zoom_page),bg='surface')
            row_zoom.pack(fill='x',pady=6)
            caption(row_zoom,f'Монитор {i}   ·   {right-left} × {bottom-top}'+('   ·   текущий' if device==current else '')).pack(side='left')
            chosen=tk.StringVar(row_zoom,value=next((label for label,num in options.items() if num==settings.get(device)),'Авто'))
            changes[device]=chosen
            ttk.Combobox(row_zoom,values=list(options),textvariable=chosen,width=12,state='readonly').pack(side='right')
        def apply_zoom():
            settings.update({key:options[var.get()] for key,var in changes.items()})
            try:restart_scale(settings)
            except OSError as error:messagebox.showerror('Масштаб',str(error),parent=dialog)
        caption(zoom_page,'При применении клиент перезапустится с открытыми вкладками.').pack(fill='x',pady=14)
        ttk.Button(zoom_page,text='Применить и перезапустить',command=apply_zoom).pack(anchor='e')
    caption(library,'Папка общей библиотеки',font=appearance.font(12,True)).pack(fill='x',pady=(0,8))
    path=tk.StringVar(library,value=str(root))
    path_row=appearance.paint(tk.Frame(library),bg='surface')
    path_row.pack(fill='x')
    ttk.Entry(path_row,textvariable=path).pack(side='left',expand=True,fill='x',padx=(0,8))
    def browse():
        selected=filedialog.askdirectory(parent=dialog,title='Выберите библиотеку или папку «Модели»')
        if selected:path.set(selected)
    ttk.Button(path_row,text='Обзор…',command=browse).pack(side='right')
    caption(library,'Можно выбрать папку всей базы ОКБСП или папку «Модели» внутри неё.\n'
                    'Для сетевой библиотеки укажите общий сетевой путь.',wraplength=550).pack(fill='x',pady=12)
    copying=tk.BooleanVar(dialog,value=project_files.enabled())
    def save_copying():
        try:local_settings.set_option(project_files.OPTION,copying.get())
        except OSError as error:messagebox.showwarning('Библиотека',str(error),parent=dialog)
    ttk.Checkbutton(library,text='Копировать крепёж в папку проекта при вставке',
                    variable=copying,command=save_copying).pack(anchor='w',pady=(6,0))
    caption(library,f'Копии хранятся в папке «{project_files.FOLDER}» рядом со сборкой. Если выключить, '
                    'сборка будет ссылаться на файлы общей библиотеки.',wraplength=550).pack(fill='x',pady=(4,0))
    def apply_library():
        try:
            if not path.get().strip():raise ValueError('Укажите папку библиотеки.')
            chosen=local_settings.library_root(path.get().strip())
            if chosen==root:
                dialog.destroy()
                return
            restart(chosen)
        except (ValueError,OSError) as exc:
            messagebox.showerror('Библиотека',str(exc),parent=dialog)
    ttk.Button(library,text='Подключить и перезапустить',command=apply_library).pack(side='bottom',anchor='e')

    row=appearance.paint(tk.Frame(editor),bg='surface')
    row.pack(fill='x')
    for column in (0,1):row.columnconfigure(column,weight=1)
    theme=tk.StringVar(editor,value=THEME_NAMES[appearance.palette_id()])
    family=tk.StringVar(editor,value=appearance.family)
    size=tk.IntVar(editor,value=appearance.font_size)
    bold=tk.BooleanVar(editor,value=appearance.bold)
    italic=tk.BooleanVar(editor,value=appearance.italic)
    installed=sorted({n for n in families(dialog) if not n.startswith('@')},
                     key=lambda n:('gost' not in n.casefold() and 'гост' not in n.casefold(),n.casefold()))
    caption(row,'Основа темы').grid(row=0,column=0,sticky='w')
    caption(row,'Группа текста').grid(row=0,column=1,sticky='w',padx=(8,0))
    theme_box=ttk.Combobox(row,textvariable=theme,state='readonly')
    theme_box.grid(row=1,column=0,sticky='ew')
    older=tk.BooleanVar(editor,value=False)
    def list_themes():
        # Прежние темы не мешают выбору, но выбранная остаётся в списке.
        theme_box.configure(values=[name for key,name in THEME_NAMES.items()
                                    if older.get() or key in PROJECT_THEMES or name==theme.get()])
    ttk.Checkbutton(row,text='Показывать прежние темы',variable=older,command=list_themes).grid(row=4,column=0,sticky='w',pady=(5,0))
    list_themes()
    role=tk.StringVar(editor,value=FONT_ROLES['ui'])
    role_keys={caption:key for key,caption in FONT_ROLES.items()}
    ttk.Combobox(row,textvariable=role,values=tuple(FONT_ROLES.values()),state='readonly').grid(row=1,column=1,sticky='ew',padx=(8,0))
    caption(row,'Шрифт').grid(row=2,column=0,sticky='w',pady=(7,0))
    ttk.Combobox(row,textvariable=family,values=installed,state='readonly').grid(row=3,column=0,sticky='ew')
    font_draft={'ui':dict(appearance.typography()),**appearance.font_roles}
    switching=False
    typography=appearance.paint(tk.Frame(row),bg='surface')
    typography.grid(row=3,column=1,sticky='w',padx=(8,0))
    caption(typography,'Размер, пт').pack(side='left',padx=(0,8))
    ttk.Combobox(typography,textvariable=size,values=FONT_SIZES,state='readonly',width=4).pack(side='left')
    ttk.Checkbutton(typography,text='Жирный',variable=bold).pack(side='left',padx=(10,6))
    ttk.Checkbutton(typography,text='Курсив',variable=italic).pack(side='left')

    def choose_font_role(*args):
        nonlocal switching
        switching=True
        current=role_keys[role.get()]
        prefs=font_draft.get(current,font_draft['ui'])
        family.set(prefs['family'])
        size.set(prefs['size'])
        bold.set(prefs['bold'])
        italic.set(prefs['italic'])
        reset_font.configure(state='disabled' if current=='ui' or current not in font_draft else 'normal')
        switching=False
        preview()

    def inherit_font():
        font_draft.pop(role_keys[role.get()],None)
        choose_font_role()

    reset_font=ttk.Button(row,text='Как общий шрифт',command=inherit_font,state='disabled')
    reset_font.grid(row=4,column=1,sticky='w',padx=(8,0),pady=(5,0))
    choice_by_caption={name:key for key,name in THEME_NAMES.items()}
    draft={}

    table_frame=appearance.paint(tk.Frame(editor),bg='surface')
    table_frame.pack(fill='both',expand=True,pady=10)
    table=ttk.Treeview(table_frame,show='headings',columns=('name','color'),selectmode='browse',height=9)
    table.heading('name',text='Элемент')
    table.heading('color',text='Цвет')
    table.column('name',width=330,anchor='w')
    table.column('color',width=105,anchor='w',stretch=False)
    bar=ttk.Scrollbar(table_frame,command=table.yview)
    table.configure(yscrollcommand=bar.set)
    bar.pack(side='right',fill='y')
    table.pack(fill='both',expand=True)
    sample_font=Font(dialog,family=family.get(),size=12)
    sample=tk.Label(editor,text='ОКБСП  •  Винт М4×12  •  Ø8,5',font=sample_font,pady=9)
    sample.pack(fill='x',pady=(0,9))
    swatch=tk.Label(editor,text='',width=18,pady=5)
    swatch.pack(fill='x',pady=(0,9))

    def key():
        return choice_by_caption[theme.get()]

    def palette():
        return draft.setdefault(key(),appearance.palette(key()))

    def preview(*args):
        values=palette()
        sample_font.configure(family=family.get(),size=size.get(),
                              weight='bold' if bold.get() else 'normal',
                              slant='italic' if italic.get() else 'roman')
        sample.configure(bg=values['surface'],fg=values['text'])
        selected=table.selection()
        swatch.configure(bg=values[selected[0]] if selected else values['accent'])

    def display(*args):
        values=palette()
        table.delete(*table.get_children())
        for role,name in COLOR_NAMES.items():
            table.insert('','end',iid=role,values=(name,values[role]))
        table.selection_set('window')
        preview()

    hex_value=tk.StringVar(dialog)
    hex_row=ttk.Frame(editor)
    hex_row.pack(fill='x',pady=(4,6))
    ttk.Label(hex_row,text='Код цвета').pack(side='left',padx=(0,8))
    hex_entry=ttk.Entry(hex_row,width=13,textvariable=hex_value)
    hex_entry.pack(side='left')
    def select_color(event=None):
        chosen=table.selection()
        hex_value.set(palette()[chosen[0]] if chosen else '')
        preview()
    def apply_code(event=None):
        chosen=table.selection()
        if chosen:
            value=hex_value.get().strip()
            if re.fullmatch(r'#?[0-9a-fA-F]{6}',value):
                value='#'+value.lstrip('#').lower()
                palette()[chosen[0]]=value
                table.set(chosen[0],'color',value)
                select_color()
            else:messagebox.showwarning('Цвет','Введите код в формате #RRGGBB.',parent=dialog)
        return 'break'
    def copy_code(event=None):
        chosen=table.selection()
        if chosen:
            dialog.clipboard_clear()
            dialog.clipboard_append(palette()[chosen[0]])
        return 'break'
    ttk.Button(hex_row,text='Установить',command=apply_code).pack(side='left',padx=5)
    ttk.Button(hex_row,text='Копировать',command=copy_code).pack(side='left')
    hex_entry.bind('<Return>',apply_code)
    table.bind('<Control-c>',copy_code)

    def change_color(event=None):
        selected=table.selection()
        if not selected:return
        role=selected[0]
        _,value=colorchooser.askcolor(color=palette()[role],title=COLOR_NAMES[role],parent=dialog)
        if value:
            palette()[role]=value
            table.set(role,'color',value)
            select_color()

    def reset():
        draft[key()]=dict(PALETTES[key()])
        display()

    def apply_theme():
        for name,colors in draft.items():
            appearance.custom[name]={role:value for role,value in colors.items() if value!=PALETTES[name][role]}
        common=font_draft['ui']
        overrides={name:prefs for name,prefs in font_draft.items() if name!='ui'}
        if not appearance.edit(key(),common['family'],appearance.custom[key()],
                               size=common['size'],bold=common['bold'],italic=common['italic'],
                               font_roles=overrides):
            messagebox.showwarning('Тема','Настройки применены к сеансу. Windows не сохранила файл настроек.',parent=dialog)
        appearance.apply_title_bar(dialog)
        refresh()

    buttons=appearance.paint(tk.Frame(editor),bg='surface')
    buttons.pack(fill='x')
    ttk.Button(buttons,text='Изменить цвет…',command=change_color).pack(side='left',padx=(0,5))
    ttk.Button(buttons,text='Сбросить цвета',command=reset).pack(side='left')
    ttk.Button(buttons,text='Применить тему',command=apply_theme).pack(side='right')
    table.bind('<<TreeviewSelect>>',select_color)
    table.bind('<Double-1>',change_color)
    theme.trace_add('write',display)
    def change_font(*args):
        if switching:return
        current=role_keys[role.get()]
        font_draft[current]={'family':family.get(),'size':size.get(),'bold':bold.get(),'italic':italic.get()}
        reset_font.configure(state='disabled' if current=='ui' else 'normal')
        preview()
    for setting in (family,size,bold,italic):
        setting.trace_add('write',change_font)
    role.trace_add('write',choose_font_role)
    display()
    dialog.update_idletasks()
    appearance.apply_title_bar(dialog)
    dialog.grab_set()
    return dialog
