"""Form for linking model variables to the size controls."""
import tkinter as tk
from tkinter import messagebox, ttk
import os
import math

import personal
import materials


def edit_description(parent,appearance,description,save):
    dialog=tk.Toplevel(parent)
    dialog.title('Описание модели')
    dialog.transient(parent)
    appearance.paint(dialog,bg='surface')
    text=tk.Text(dialog,width=52,height=8,wrap='word',font=appearance.font(10),
                 padx=8,pady=8,undo=True,relief='flat')
    appearance.paint(text,bg='subtle',fg='text',insertbackground='text',
                     selectbackground='selected',selectforeground='selected_text')
    text.insert('1.0',description)
    text.pack(fill='both',expand=True,padx=12,pady=12)
    buttons=ttk.Frame(dialog,padding=(12,0,12,12))
    buttons.pack(fill='x')
    def apply():
        try:
            save(text.get('1.0','end-1c'))
        except (OSError,ValueError,RuntimeError) as error:
            messagebox.showwarning('Описание модели',str(error),parent=dialog)
            return
        dialog.destroy()
    ttk.Button(buttons,text='Сохранить',command=apply).pack(side='right')
    ttk.Button(buttons,text='Отмена',command=dialog.destroy).pack(side='right',padx=(0,8))
    dialog.bind('<Escape>',lambda event:dialog.destroy())
    dialog.bind('<Control-Return>',lambda event:apply())
    dialog.grab_set()
    text.focus_set()
    appearance.apply_title_bar(dialog)
    return dialog


def dimension_values(columns):
    from itertools import product
    if not columns:return []
    options=[]
    for name,text in columns:
        if not text.strip():raise ValueError(f'Заполните значения переменной {name}.')
        try:options.append(sorted({personal.number(t) for t in text.replace(';',' ').split()}))
        except ValueError as exc:raise ValueError(f'{name} — {exc}') from exc
        if not options[-1]:raise ValueError(f'Укажите числа для {name}.')
    return [list(row) for row in product(*options)]


def open_form(parent, source, variables, appearance, config=None, key=None, section=None):
    dialog = tk.Toplevel(parent)
    dialog.title('Настроить модель' if key else 'Добавить свою модель')
    dialog.transient(parent)
    dialog.resizable(False, False)
    appearance.paint(dialog, bg='surface')
    dialog.bind('<Map>', lambda event: appearance.apply_title_bar(dialog) if event.widget is dialog else None)
    form = ttk.Frame(dialog, padding=18)
    form.pack(fill='both', expand=True)
    form.columnconfigure(1, weight=1)

    name = tk.StringVar(dialog, value=config['name'] if config else source.stem)
    ttk.Label(form, text='Название в каталоге').grid(row=0, column=0, columnspan=2, sticky='w')
    ttk.Entry(form, textvariable=name, width=52).grid(row=1, column=0, columnspan=2, sticky='ew', pady=(3, 10))
    grid=ttk.Frame(form)
    grid.grid(row=2,column=0,columnspan=2,sticky='ew',pady=(4,0))
    grid.columnconfigure(2,weight=1)
    for col,text in enumerate(('Переменная','Подпись в клиенте','Допустимые значения')):
        ttk.Label(grid,text=text).grid(row=0,column=col,sticky='w',pady=(0,3))
    unused='—'
    choices=(unused,*sorted(variables,key=str.casefold))
    fields=config['fields'] if config else []
    rows=config.get('sizes',[]) if config else []
    selected,captions,entries,lists=[],[],[],[]
    contents={}
    for i,field in enumerate(fields):
        contents[field['variable']]=(field['label'],' '.join(personal.format_value(v) for v in sorted({row[i] for row in rows})))
    def initial_values(key):
        if key==unused:return '',''
        return contents.get(key,({'L':'Длина, мм','D':'Диаметр, мм','d':'Резьба, мм'}.get(key,key),
                                personal.format_value(variables[key]) if key in variables else ''))
    if config and config.get('baseExecution') and not fields:
        fields=[dict(variable=n,label=label) for n,label in (('h','Толщина, мм'),('d','Внутр. Ø, мм'),('D','Наруж. Ø, мм')) if n in variables]
        rows=[[variables[x['variable']] for x in fields]]
    for i,guess in enumerate(('d','L','')):
        initial_key=fields[i]['variable'] if i<len(fields) else guess if not config and guess in variables else unused
        title,values=initial_values(initial_key)
        if i<len(fields) and initial_key not in contents:title=fields[i]['label']
        selected.append(tk.StringVar(dialog,value=initial_key))
        captions.append(tk.StringVar(dialog,value=title))
        lists.append(tk.StringVar(dialog,value=values))
        ttk.Combobox(grid,textvariable=selected[i],values=choices,width=13,
                     state='readonly' if variables else 'disabled').grid(row=i+1,column=0,sticky='ew',padx=(0,8),pady=3)
        cap=ttk.Entry(grid,textvariable=captions[i],width=20)
        cap.grid(row=i+1,column=1,sticky='ew',padx=(0,8),pady=3)
        values=ttk.Entry(grid,textvariable=lists[i],width=31)
        values.grid(row=i+1,column=2,sticky='ew',pady=3)
        entries.append((cap,values))
    previous=[v.get() for v in selected]
    paired=tk.BooleanVar(dialog,value=len(fields)==2 and len(rows)!=len({a for a,b in rows})*len({b for a,b in rows}))
    option=ttk.Checkbutton(form,text='Только заданные сочетания',variable=paired)
    option.grid(row=4,column=0,columnspan=2,sticky='w',pady=(8,4))
    sizes=tk.Text(form,height=4,width=40,wrap='word',highlightthickness=1,relief='flat',undo=True)
    appearance.paint(sizes,bg='subtle',fg='text',insertbackground='text',highlightbackground='line',
                     highlightcolor='focus',selectbackground='selected',selectforeground='selected_text')
    def pair_text(values):
        by_first={}
        for first,second in values:
            by_first.setdefault(first,[]).append(personal.format_value(second))
        return '\n'.join(f"{personal.format_value(first)}: {' '.join(opts)}" for first,opts in by_first.items())
    if len(fields)==2 and paired.get():sizes.insert('1.0',pair_text(rows))
    hint=ttk.Label(form,wraplength=550,justify='left')
    hint.grid(row=7,column=0,columnspan=2,sticky='w',pady=(3,12))
    stock_names={materials.label(pair):pair for pair in materials.PERSONAL}
    old_material=tuple(config.get('material',materials.PERSONAL[0])) if config else materials.PERSONAL[0]
    stock=tk.StringVar(dialog,value=materials.label(old_material))
    ttk.Label(form,text='Материал и класс').grid(row=8,column=0,sticky='w')
    ttk.Combobox(form,textvariable=stock,values=tuple(stock_names),state='readonly').grid(
        row=8,column=1,sticky='ew',pady=(0,8))
    assembly_name=tk.StringVar(dialog,value=config.get('assemblyName','') if config else '')
    ttk.Label(form,text='Название в КОМПАСе').grid(row=9,column=0,sticky='w')
    ttk.Entry(form,textvariable=assembly_name,width=27).grid(row=9,column=1,sticky='ew',pady=(0,4))
    ttk.Label(form,text='Если поле пусто, берётся название в каталоге. Можно добавить {размер}.').grid(
        row=10,column=0,columnspan=2,sticky='w',pady=(0,8))

    def columns():
        return [(key.get(),value.get()) for key,value in zip(selected,lists) if key.get()!=unused]
    def update_hint(*_):
        count=len(columns())
        option.configure(state='normal' if count==2 else 'disabled')
        restricted=count==2 and paired.get()
        for i,(cap,entry) in enumerate(entries):
            enabled=selected[i].get()!=unused
            cap.configure(state='normal' if enabled else 'disabled')
            entry.configure(state='readonly' if restricted else 'normal' if enabled else 'disabled')
        if restricted:
            sizes.grid(row=6,column=0,columnspan=2,sticky='ew')
            first,second=[key for key,_ in columns()]
            hint.configure(text=f'Слева {first}, справа значения {second}. Снимите галочку для независимых списков.')
        else:
            sizes.grid_remove()
            if not count:
                hint.configure(text='Модель будет доступна в исходном размере.')
                return
            try:
                counts=[len({personal.number(t) for t in text.replace(';',' ').split()}) for _,text in columns()]
                total=math.prod(counts)
                summary='   ·   Исполнений '+str(total) if total else ''
            except ValueError:summary=''
            hint.configure(text='Числа через пробел, например 11,5 15 20 25 30.'+summary)
    pair_backups={}
    def change_variable(i):
        old=previous[i]
        key=selected[i].get()
        if key==old:return
        if paired.get():pair_backups[tuple(previous)]=sizes.get('1.0','end-1c')
        if old!=unused:contents[old]=(captions[i].get(),lists[i].get())
        previous[i]=key
        caption,text=initial_values(key)
        captions[i].set(caption)
        lists[i].set(text)
        paired.set(False)
        sizes.delete('1.0','end')
        if tuple(previous) in pair_backups:
            sizes.insert('1.0',pair_backups[tuple(previous)])
            paired.set(True)
        update_hint()
    def enabled_lists():
        return [v for k,v in zip(selected,lists) if k.get()!=unused]
    def sync_pair_values(*_):
        if not paired.get():return
        try:values=personal.parse_sizes(sizes.get('1.0','end'),2)
        except ValueError:return
        for i,var in enumerate(enabled_lists()):
            var.set(' '.join(personal.format_value(x) for x in sorted({row[i] for row in values})))
    sizes.bind('<KeyRelease>',sync_pair_values)
    def change_mode():
        if paired.get() and not sizes.get('1.0','end').strip():
            try:sizes.insert('1.0',pair_text(dimension_values(columns())))
            except ValueError:pass
        elif not paired.get():
            try:values=personal.parse_sizes(sizes.get('1.0','end'),2)
            except ValueError:values=[]
            sizes.delete('1.0','end')
            for i,var in enumerate(enabled_lists()):
                if values:var.set(' '.join(personal.format_value(x) for x in sorted({row[i] for row in values})))
        update_hint()
    option.configure(command=change_mode)
    for i,variable in enumerate(selected):
        variable.trace_add('write',lambda *_,idx=i:change_variable(idx))
        lists[i].trace_add('write',update_hint)
    update_hint()

    result = None

    def accept():
        nonlocal result
        try:
            title = name.get().strip()
            if not title:
                raise ValueError('Укажите название модели.')
            fields = [
                {'variable': variable.get(), 'label': caption.get().strip() or variable.get()}
                for variable, caption in zip(selected, captions) if variable.get() != unused
            ]
            used = {field['variable'] for field in fields}
            if not used.issubset(variables):
                raise ValueError('Выберите существующие переменные КОМПАСа.')
            if len(used) != len(fields):
                raise ValueError('Выберите разные переменные.')
            values = personal.parse_sizes(sizes.get('1.0','end'),2) if paired.get() and len(fields)==2 else dimension_values(columns())
            dialog.configure(cursor='watch')
            dialog.update_idletasks()
            if config and config.get('baseExecution') and not fields:raise ValueError('Выберите хотя бы одну переменную.')
            settings=dict(config or {},name=title,fields=fields,sizes=values)
            settings['assemblyName']=assembly_name.get().strip()
            choice=stock_names[stock.get()]
            if choice[0]==materials.FROM_MODEL:settings.pop('material',None)
            else:settings['material']=choice
            if section is not None:
                settings['parent']=section
            result = personal.save(source, settings, key)
        except Exception as exc:
            dialog.configure(cursor='')
            messagebox.showwarning('Своя модель', str(exc), parent=dialog)
            return
        dialog.destroy()

    actions = ttk.Frame(form)
    actions.grid(row=11, column=0, columnspan=2, sticky='e')
    ttk.Button(actions, text='Отмена', command=dialog.destroy).pack(side='left', padx=(0, 8))
    ttk.Button(actions, text='Сохранить', command=accept).pack(side='left')
    def open_help():
        if config and config.get('baseExecution'):
            messagebox.showinfo('Параметризация','Выберите до трёх независимых числовых переменных выбранного исполнения. Введите значения через пробел. Для возврата к готовому исполнению снимите галочку на карточке.',parent=dialog)
            return
        path=personal.f.ROOT/'База данных'/'Как привязать модель.md'
        try:os.startfile(str(path))
        except OSError:
            messagebox.showinfo('Как подготовить модель',
                'Сохраните деталь .m3d с одним исполнением. Создайте числовые глобальные переменные '
                'd и L и привяжите к ним размеры. В клиенте выберите эти переменные. '
                'В каждой строке задайте свой список значений через пробел. '
                'Библиотечная копия будет в папке выбранного раздела.',parent=dialog)
    ttk.Button(form,text='Как подготовить модель',command=open_help).grid(row=11,column=0,sticky='w')
    dialog.bind('<Escape>', lambda event: dialog.destroy())
    dialog.grab_set()
    parent.wait_window(dialog)
    return result
