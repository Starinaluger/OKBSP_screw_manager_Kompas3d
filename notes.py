"""Per-embodiment reference text, shared by the client and the index updater."""
from pathlib import Path
import hashlib
import html
import os
import uuid
import re
import fasteners as f
import library as lib
import component_names

FILE = f.ROOT / 'База данных' / 'Подсказки.md'
HEADER = """# Подсказки к моделям ОКБСП

Меняйте столбец «Текст под рисунком» в клиенте или прямо здесь. Оставляйте код без изменений.
Новые строки добавляются при актуализации библиотеки. Пустая ячейка отключает текст.
Внутри ячейки перенос обозначается <br>, вертикальная черта записывается как &#124;.

Начальные значения для DIN 912 TX даны в мм для цилиндрической головки без шайбы.
Цековка подобрана по аналогии с диаметром D из [ГОСТ 12876-67, табл. 4](https://meganorm.ru/Data2/1/4294838/4294838304.htm).
Для внутренней резьбы с крупным шагом взята фаска z×45° по [ГОСТ 10549-80, черт. 7 и табл. 2](https://allgosts.ru/21/040/gost_10549-80).
Использован общий случай без наружной проточки типа 2. Для иной посадки, шага или шайбы проверьте размеры отдельно.

| Модель | Номинал | Текст под рисунком | Код |
| --- | --- | --- | --- |
"""
# Counterbore D per thread diameter. Internal thread lead-in z per coarse pitch.
BORE = {2:4.3, 2.5:5, 3:6, 3.5:7, 4:8, 5:10, 6:11, 8:15}
DRILL = {.4:1.6, .45:2.05, .5:2.5, .6:2.9, .7:3.3, .8:4.2, 1:5, 1.25:6.8}
TORQUE = {2:.4,2.5:.75,3:1.35,4:3,5:6.1,6:10,8:25}
CHAMFER = {.4:.3, .45:.3, .5:.5, .6:.5, .7:.5, .8:1, 1:1, 1.25:1.6}

def builtin_key(d,l,family=f.FAMILY):
    prefix='TX-A4-' if family is f.FAMILY else 'TX7985-A4-'
    if family.get('countersunk'):prefix='TX965-A4-'
    if family.get('hexSocket'):prefix='HEX912-A4-'
    if family.get('iso10642'):prefix='HEX10642-A4-'
    return family.get('notesPrefix',prefix)+f'M{d:g}x{l:g}'

# Marinetech, technical information, table 14c, coarse threads, total friction 0.20.
TORQUE_REFERENCE={3:(1.0,1.1,1.6),4:(1.3,2.6,3.5),5:(2.4,5.1,6.9),
                  6:(4.1,8.8,11.8),8:(10.1,21.5,28.7),10:(20.3,44,58),12:(34.8,74,100)}

def torque_reference(d,family=None,pair=None,spec=None):
    if d not in TORQUE_REFERENCE:return ''
    if family:
        if family.get('sourceFolder',family['folder']).split('/')[-1] not in ('DIN 912 TX','DIN 912 HEX'):
            return ''
        material,grade=pair
        if material not in ('A2','A4') or grade not in ('50','70','80'):return ''
        context=f'{material}-{grade}'
    elif spec and spec.get('kind')=='bolt' and spec.get('material','').removeprefix('Сталь ')=='A2':
        grade,context='70','A2-70'
    elif spec and spec.get('kind')=='nut' and spec.get('standard')=='DIN 934' and spec.get('material','').removeprefix('Сталь ')=='A4':
        grade,context='70','с болтом A4-70 и гайкой класса ≥70'
    else:return ''
    value=lib.fmt(TORQUE_REFERENCE[d][('50','70','80').index(grade)])
    return f'Ориентир {context} • μ=0,20 • {value} Н·м'


def model_key(item):
    path = item.get('hardware',{}).get('originalPath',item['path']).replace('\\','/').casefold()
    identifier = item.get('uid') or 'file'
    return 'F-'+hashlib.sha256((path+'\0'+identifier).encode('utf-8')).hexdigest()[:20]

def add_drill(text,pitch):
    drill='Сверло Ø'+lib.fmt(DRILL[pitch])+' мм'
    if text.startswith('Шаг ') and '  ·  ' in text:
        first, rest=text.split('  ·  ',1)
        return first+'  ·  '+drill+'\n'+rest.replace('\nФаска ','  ·  Фаска ',1)
    return drill+('\n'+text if text else '')

def catalog(data):
    copies=lib.copied_families(data)
    for family in (*f.FAMILIES.values(),*copies.values()):
        for row in sorted(family['files'],key=lambda s:s['d']):
            d=row['d']
            z=CHAMFER[row['pitchMm']]
            pitch=lib.fmt(row['pitchMm'])
            if family.get('setPoint'):
                start=add_drill(f'Шаг {pitch} мм  ·  Ключ HEX {lib.fmt(row["drive"]["keyMm"])} мм',row['pitchMm'])
                for length in sorted(row['lengthsMm']):
                    point=(f'Конус {f.point_angle(row,length)}°' if family['setPoint']=='cone'
                           else f'Плоский конец Ø{lib.fmt(row["pointMm"])} мм')
                    if family['setPoint']=='dog':
                        point=f'Цапфа Ø{lib.fmt(row["pointMm"])}×{lib.fmt(row["dogLength"])} мм'
                    elif family['setPoint']=='cup':
                        point=f'Лунка Ø{lib.fmt(row["cupMm"])} мм, 120°'
                    tail=f'{point}  ·  Глубина HEX {lib.fmt(f.socket_depth(row,length))} мм'
                    yield builtin_key(d,length,family),'Винт '+family['name']+' · A4',f'М{lib.fmt(d)}×{length}',start+'\n'+tail
                continue
            if family.get('countersunk'):
                diameter=lib.fmt(row.get('seatMm',row['headMm']))
                text=f'Шаг {pitch} мм  ·  Зенковка Ø{diameter}×90°\nФаска {lib.fmt(z)}×45°'
            else:
                cap=family.get('boreSeries')=='cap' or family.get('sourceFolder',family['folder'])==f.FAMILY['folder'] or (
                    family.get('hexSocket') and family.get('boreSeries')!='button')
                bore=BORE[d] if cap else {2:4.5,2.5:5.5,3:6.5,4:9,5:11,6:13,8:18}[d]
                text=f'Шаг {pitch} мм  ·  Цековка Ø{lib.fmt(bore)} мм  ·  Фаска {lib.fmt(z)}×45°'
            text=add_drill(text,row['pitchMm'])
            if family.get('crossSocket') or family.get('boreSeries') or family.get('reducedLoad'):
                text+='\nГлубина шлица '+lib.fmt(row['drive']['depthMm'])+' мм'
            else:
                text+='\nМомент A4-70 ≤ '+lib.fmt(TORQUE[d])+' Н·м'
            for length in sorted(row['lengthsMm']):
                yield builtin_key(d,length,family),'Винт '+family['name']+' · A4',f'М{lib.fmt(d)}×{length}',text
    for folder, entries in lib.entries(data).items():
        if folder in copies:continue
        for item in entries:
            filename = Path(item['path']).stem
            model = (folder+' / ' if folder!='.' else '')+filename
            label = item['name'] or filename
            if item['d']:
                nominal = 'М'+lib.fmt(item['d'])
                if item['length']:
                    nominal += '×'+lib.fmt(item['length'])
                if not lib.size(label)[0]:
                    label = nominal+' · '+label
            yield model_key(item),model,label,''

def escape(value):
    return html.escape(value.strip(),quote=False).replace('|','&#124;').replace('\n','<br>')

def unescape(value):
    return html.unescape(value.strip().replace('<br>','\n'))

def stamp():
    try:
        info=FILE.stat()
        return info.st_mtime_ns, info.st_size
    except FileNotFoundError:
        return None

def read():
    raw = FILE.read_text('utf-8-sig')
    rows = {}
    if '| Код |' not in raw:
        raise ValueError('Не найдена шапка таблицы «Подсказки.md».')
    for n,line in enumerate(raw.splitlines(),1):
        if not line.startswith('|') or line.startswith(('| Модель | Номинал |','| --- |')):
            continue
        cells = line.strip().split('|')
        if len(cells)!=6 or cells[-1]:
            raise ValueError(f'Проверьте разделители в строке {n} файла «Подсказки.md».')
        key = cells[4].strip()
        if not key or key in rows:
            raise ValueError(f'Проверьте код в строке {n} файла «Подсказки.md».')
        rows[key] = (unescape(cells[1]),unescape(cells[2]),re.sub(r',?\s*сухая резьба','',unescape(cells[3]),flags=re.IGNORECASE),n-1)
    return raw,rows

def replace(raw,expected):
    tmp=FILE.with_name('notes-'+uuid.uuid4().hex+'.tmp')
    try:
        tmp.write_text(raw,encoding='utf-8-sig')
        if stamp()!=expected:
            raise RuntimeError('Таблица изменилась в другом окне. Откройте её заново.')
        os.replace(tmp,FILE)
    finally:
        tmp.unlink(missing_ok=True)

def sync(data):
    before=stamp()
    raw,rows=read() if before else (HEADER,{})
    extra=[]
    for key,model,size,text in catalog(data):
        if key not in rows:
            extra.append(f'| {escape(model)} | {escape(size)} | {escape(text)} | {key} |')
    if extra:
        replace(raw.rstrip('\n')+'\n'+'\n'.join(extra)+'\n',before)
    return len(extra)

def write_text(keys,text,expected):
    if expected!=stamp():
        raise RuntimeError('Таблица изменилась. Откройте редактор заново, чтобы увидеть правки.')
    raw,rows=read()
    lines=raw.splitlines(keepends=True)
    for key in keys:
        i=rows[key][3]
        cells=lines[i].split('|')
        cells[3]=' '+escape(text)+' '
        lines[i]='|'.join(cells)
    replace(''.join(lines),expected)


def edit(parent,selected=None,appearance=None):
    import tkinter as tk
    from tkinter import messagebox,simpledialog,ttk
    from tkinter.font import Font
    try:
        index=lib.read_index()
        sync(index)
        version=stamp()
        _,rows=read()
        active=[r[0] for r in catalog(index)]
        identity={}
        for fam in (*f.FAMILIES.values(),*lib.copied_families(index).values()):
            for spec in fam['files']:
                d=spec['d']
                default=f.name(d,spec['lengthsMm'][0],fam)
                template=fam.get('namePattern',f.P['namePattern']).replace('{d}',f'{d:g}').replace('{L}','{длина}').replace(' x ','×').replace('-A4','-{материал}')
                for length in spec['lengthsMm']:
                    identity[builtin_key(d,length,fam)]=(component_names.builtin(fam,d),f'М{d:g}',template)
        for models in lib.entries(index).values():
            for item in models:
                d=item['d']
                title=item['name'] or Path(item['path']).stem
                if item.get('length'):
                    length=f"{item['length']:g}"
                    title=re.sub(r'([×xх]\s*)'+re.escape(length)+r'(?![\d.])',r'\1{длина}',title,count=1)
                prefix='Ø' if item.get('hardware',{}).get('kind')=='pin' else 'М'
                identity[model_key(item)]=(component_names.for_row(item),prefix+f'{d:g}' if d else '—',title)
        members, metadata, aliases={}, {}, {}
        for key in active:
            group,nominal,template=identity[key]
            representative=aliases.setdefault(group,key)
            members.setdefault(representative,[]).append(key)
            metadata[representative]=(group,nominal,template) if representative==key else metadata[representative]
        selected_member=selected
        selected=aliases.get(identity[selected][0]) if selected in identity else None
        if selected and selected_member!=selected:
            members[selected].remove(selected_member)
            members[selected].insert(0,selected_member)
        active=list(members)
        names=component_names.read()
    except Exception as exc:
        messagebox.showwarning('Подсказки',str(exc),parent=parent)
        return
    top=tk.Toplevel(parent)
    top.title('Редактировать компонент  ·  ОКБСП')
    if appearance is None:
        from appearance import Appearance
        appearance=Appearance(parent,f.local_settings.local_file('Тема.json'))
    colors=appearance.colors
    top.configure(bg=colors['surface'])
    top.bind('<Map>',lambda event:appearance.apply_title_bar(top) if event.widget is top else None)
    top.transient(parent)
    top.grab_set()
    factor=min(top.winfo_screenwidth()/1000,top.winfo_screenheight()/730,max(1,top.winfo_fpixels('1i')/96))
    def px(v):return round(v*factor)
    def font(n,b=False):return appearance.font(-px(n),b)
    style=ttk.Style(top)
    style.configure('Notes.Treeview',font=font(13),rowheight=max(px(28),font(13).metrics('linespace')+px(8)),
                    foreground=colors['text'])
    style.map('Notes.Treeview',background=[('selected',colors['selected'])],foreground=[('selected',colors['selected_text'])])
    top.geometry(f'{px(942)}x{px(592)}')
    top.minsize(px(610),px(420))
    top.columnconfigure(0,weight=1)
    top.rowconfigure(1,weight=1)
    head=tk.Frame(top,bg=colors['surface'])
    head.grid(row=0,column=0,sticky='ew',padx=px(16),pady=px(12))
    tk.Label(head,text='Редактировать компонент',bg=colors['surface'],fg=colors['text'],font=font(19,True)).pack(side='left')
    q=tk.StringVar()
    entry=ttk.Entry(head,textvariable=q,font=font(14),width=27)
    entry.pack(side='right',ipady=px(4))
    tk.Label(head,text='Поиск',bg=colors['surface'],fg=colors['muted'],font=font(13)).pack(side='right',padx=px(8))
    only=tk.BooleanVar(top,value=bool(selected))
    scope=component_names.series(metadata[selected][0]) if selected else None
    if scope:
        ttk.Checkbutton(head,text='Только выбранный стандарт',variable=only,command=lambda:populate()).pack(side='left',padx=px(12))
    box=tk.Frame(top,bg=colors['surface'])
    box.grid(row=1,column=0,sticky='nsew',padx=px(16))
    box.columnconfigure(0,weight=1)
    box.rowconfigure(0,weight=1)
    cellfont=Font(top,font=font(13))
    grid=ttk.Treeview(box,columns=('model','size','text'),show='headings',selectmode='browse',style='Notes.Treeview')
    for col,name,width in [('model','Название в КОМПАСе',325),('size','Диаметр',80),('text','Текст под рисунком',430)]:
        grid.heading(col,text=name,anchor='w')
        pos=('model','size','text').index(col)
        needed=max(cellfont.measure(' '.join(rows[k][pos].split())) for k in active)+px(18)
        actual=px(width) if col=="size" else max(px(width),min(px(700),needed))
        grid.column(col,width=actual,anchor='w',minwidth=actual,stretch=col=='text')
    sb=ttk.Scrollbar(box,command=grid.yview)
    sx=ttk.Scrollbar(box,command=grid.xview,orient='horizontal')
    grid.configure(yscrollcommand=sb.set,xscrollcommand=sx.set)
    grid.grid(row=0,column=0,sticky='nsew')
    sb.grid(row=0,column=1,sticky='ns')
    sx.grid(row=1,column=0,sticky='ew')
    grid.tag_configure('alt',background=colors['subtle'])
    caption=tk.Label(top,text='',font=font(14,True),anchor='w',bg=colors['surface'],fg=colors['text'])
    caption.grid(row=2,column=0,sticky='ew',padx=px(16),pady=(px(7),px(4)))
    body=tk.Text(top,wrap='word',font=font(14),height=3,undo=True,relief='flat',bd=0,padx=px(8),pady=px(5),
                 bg=colors['subtle'],fg=colors['text'],insertbackground=colors['text'],
                 highlightthickness=1,highlightbackground=colors['line'],highlightcolor=colors['focus'],
                 selectbackground=colors['selected'],selectforeground=colors['selected_text'])
    body.grid(row=3,column=0,sticky='ew',padx=px(16))
    foot=tk.Frame(top,bg=colors['surface'])
    foot.grid(row=4,column=0,sticky='ew',padx=px(16),pady=px(12))
    tk.Label(foot,text='Двойной щелчок по названию для редактирования',font=font(12),
             bg=colors['surface'],fg=colors['muted']).pack(side='left')
    current=None
    def changed():
        return bool(current and body.get('1.0','end-1c').strip()!=rows[members[current][0]][2])
    def save():
        nonlocal version,rows
        if not current:return True
        if not changed():return True
        keys=members[current]
        try:
            write_text(keys,body.get('1.0','end-1c').strip(),version)
            version=stamp()
            _,rows=read()
        except Exception as exc:
            messagebox.showerror('Изменения не сохранены',str(exc),parent=top)
            return False
        grid.set(current,'text',' '.join(rows[current][2].split()))
        caption.configure(text='Сохранено для всех длин  ·  '+metadata[current][1])
        return True
    def leave():
        if not changed():return True
        response=messagebox.askyesnocancel('Подсказки','Сохранить изменённый текст?',parent=top)
        return response is False or (response is True and save())
    def close():
        if leave():top.destroy()
    def choose(event=None):
        nonlocal current
        key=next(iter(grid.selection()),None)
        if key==current:return
        if current and not leave():
            if grid.exists(current):grid.selection_set(current)
            return
        current=key
        body.configure(state='normal')
        body.delete('1.0','end')
        if key:
            caption.configure(text=rows[key][0]+'  ·  '+metadata[key][1])
            body.insert('1.0',rows[members[key][0]][2])
        else:
            caption.configure(text='Нет совпадений')
            body.configure(state='disabled')
        body.edit_reset()
    def populate(*args):
        nonlocal current
        if not leave():return
        target=current or selected
        current=None
        grid.delete(*grid.get_children())
        def norm(s):return ''.join(s.casefold().translate(str.maketrans('мх×,','mxx.')).split())
        token=norm(q.get())
        n=0
        for key in active:
            group,size,default=metadata[key]
            if only.get() and component_names.series(group)!=scope:continue
            model=names.get(group,default)
            if size!='—':model=model.replace('{диаметр}',size[1:].replace('.',','))
            text=rows[members[key][0]][2]
            if token and token not in norm(model+' '+size+' '+text):continue
            grid.insert('','end',iid=key,values=(model,size,' '.join(text.split())),tags=('alt',) if n%2 else ())
            n+=1
        if n:
            key=target if target and grid.exists(target) else grid.get_children()[0]
            grid.selection_set(key)
            grid.focus(key)
            grid.see(key)
        else:
            caption.configure(text='Нет совпадений')
            body.delete('1.0','end')
            body.configure(state='disabled')
        choose()
    for title,fn,color,fg,hover in [('Сохранить',save,'accent','on_accent','accent_hover'),('Закрыть',close,'subtle','text','hover')]:
        tk.Button(foot,text=title,command=fn,bg=colors[color],fg=colors[fg],activebackground=colors[hover],activeforeground=colors[fg],bd=0,padx=px(14),pady=px(7),font=font(14,True),cursor='hand2').pack(side='right',padx=px(4))
    grid.bind('<<TreeviewSelect>>',choose)
    def edit_assembly_name(event):
        key=grid.identify_row(event.y)
        if not key:return
        if grid.identify_column(event.x)!='#1':
            body.focus_set()
            return
        group,nominal,default=metadata[key]
        if not leave():return
        family=component_names.series(group)
        targets=[g for g,_,_ in metadata.values() if component_names.series(g)==family]
        class Rename(simpledialog.Dialog):
            def body(self,holder):
                self.configure(bg=colors['surface'])
                holder.configure(bg=colors['surface'])
                self.all_sizes=tk.BooleanVar(self,value=len(targets)>1)
                self.input=ttk.Entry(holder,width=54,font=font(14))
                self.input.insert(0,names.get(group,default))
                self.input.pack(fill='x',pady=px(6))
                if len(targets)>1:
                    ttk.Checkbutton(holder,text='Для всех диаметров стандарта',variable=self.all_sizes).pack(anchor='w')
                tk.Label(holder,text='Сохраните '+nominal+' или используйте {диаметр}, {длина}, {размер}, {материал}.\nПустое поле возвращает исходное название.',justify='left',
                         bg=colors['surface'],fg=colors['muted'],font=font(13)).pack(anchor='w',pady=px(6))
                return self.input
            def buttonbox(self):
                for title,fn in [('Сохранить',self.ok),('Отмена',self.cancel)]:
                    tk.Button(self,text=title,command=fn,bg=colors['subtle'],fg=colors['text'],
                              activebackground=colors['hover'],activeforeground=colors['text'],bd=0,padx=12,pady=6).pack(side='right',padx=5,pady=6)
                self.bind('<Return>',self.ok)
                self.bind('<Escape>',self.cancel)
            def validate(self):
                text=self.input.get().strip()
                try:
                    if self.all_sizes.get():text=component_names.adapt(text,nominal)
                    keys=targets if self.all_sizes.get() else [group]
                    component_names.set_names(keys,text)
                except (OSError,ValueError) as exc:
                    messagebox.showwarning('Название в КОМПАСе',str(exc),parent=self)
                    return False
                self.result=len(keys)
                return True
        dialog=Rename(top,'Название в КОМПАСе')
        top.grab_set()
        if dialog.result:
            names.clear()
            names.update(component_names.read())
            populate()
            caption.configure(text=f'Название сохранено для всех длин  ·  Диаметров — {dialog.result}')
    grid.bind('<Double-1>',edit_assembly_name)
    top.protocol('WM_DELETE_WINDOW',close)
    top.bind('<Escape>',lambda e:close())
    top.bind('<Control-s>',lambda e:save())
    top.update_idletasks()
    populate()
    q.trace_add('write',populate)
    body.focus_set()
    return top
