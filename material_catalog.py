"""Shared material catalog. Density in g/cm³, display colors in RGB."""
import json,uuid,re,math,msvcrt,os
from decimal import Decimal, InvalidOperation
import tkinter as tk
from tkinter import ttk,messagebox,colorchooser
import fasteners as f
from popup import PopupMenu
import material_structure as structure

FILE=f.ROOT/'База данных'/'Материалы.json'
COLORS=['#94A5B5','#CCAC71','#AAB9BB','#A36F58','#778D81','#565F70','#9A8197','#D3D7DE']

OPT={'Transparency':('Прозрачность',1.),'Ambient':('Фоновый свет',.5),'Diffuse':('Диффузия',.6),'Emission':('Излучение',.5),'Shininess':('Блеск',.8),'Specularity':('Зеркальность',.8)}
def optical(r):
    result={k:float(r.get('optics',{}).get(k,v)) for k,(_,v) in OPT.items()}
    if not all(0<=v<=1 for v in result.values()):raise ValueError('Коэффициенты должны быть от 0 до 1.')
    return result

def read():
    if not FILE.exists():
        try:
            with FILE.open('x',encoding='utf8') as stream:
                json.dump({'version':1,'items':[]},stream,indent=2)
        except FileExistsError:pass
    raw=FILE.read_bytes()
    rows=json.loads(raw.decode('utf-8-sig'))['items']
    validate(rows)
    return raw,rows

def validate(rows):
    if not isinstance(rows,list):raise ValueError('Ожидается список items')
    ids={''}
    for r in rows:
        if not r['name'].strip() or not r['id'] or r['id'] in ids:raise ValueError('Проверьте название и id')
        ids.add(r['id'])
        if 'density' in r:
            if not re.fullmatch('#[a-fA-F0-9]{6}',r['color']) or (r['density'] is not None and not 0<float(r['density'])<float('inf')):
                raise ValueError('Проверьте плотность и цвет')
    folders={r['id']:r['parent'] for r in rows if 'density' not in r}
    for r in rows:
        k=r['parent']
        seen=set()
        while k:
            if k in seen:raise ValueError('Циклическая вложенность')
            seen.add(k)
            k=folders[k]

def save(raw,rows):
    validate(rows)
    with FILE.with_suffix('.lock').open('a+b') as handle:
        handle.seek(0)
        msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
        if FILE.read_bytes()!=raw:raise ValueError('База изменилась. Обновите список перед сохранением.')
        tmp=FILE.with_name(uuid.uuid4().hex+'.tmp')
        try:
            data=json.loads(raw.decode('utf-8-sig'))
            data['items']=rows
            with tmp.open('x',encoding='utf8') as output:
                json.dump(data,output,ensure_ascii=False,indent=2,allow_nan=False)
                output.flush()
                os.fsync(output.fileno())
            tmp.replace(FILE)
        finally:tmp.unlink(missing_ok=True)

def assign(doc,r):
    f.require(doc and doc.DocumentType==4,'Активируйте деталь в КОМПАСе.')
    p=f.doc3(doc).TopPart
    e=f.manager(p).CurrentEmbodiment
    color=f.cast(p,'IColorParam7')
    value=int.from_bytes(bytes.fromhex(r['color'][1:]),'little')
    density=float(r['density'])
    optics=optical(r)
    original={k:getattr(color,k) for k in OPT}
    old=(e.Material,e.Density,color.UseColor,color.Color)
    try:
        f.require(e.SetMaterial(r['name'],density) and e.Update(),'Не удалось назначить материал.')
        # Если цвет уже такой, КОМПАСу нечего менять и Update() возвращает False.
        if color.Color!=value or any(not math.isclose(getattr(color,k),v,abs_tol=1e-3) for k,v in optics.items()):
            color.UseColor=-1
            color.Color=value
            for k,v in optics.items():setattr(color,k,v)
            f.require(p.Update(),'Не удалось обновить цвет.')
        part=f.doc3(doc).TopPart
        f.require(part.Material==r['name'] and math.isclose(part.Density,density,rel_tol=1e-6) and
                  f.cast(part,'IColorParam7').Color==value,'Проверьте свойства детали.')
    except Exception:
        e.SetMaterial(*old[:2])
        e.Update()
        color.UseColor,color.Color=old[2:]
        for k,v in original.items():setattr(color,k,v)
        p.Update()
        raise

def comment_text(row):
    text=row.get('comment','')
    if text.lstrip().startswith(r'{\rtf'):
        from material_rtf import rtf_to_text
        try:
            return rtf_to_text(text,encoding='cp1251',errors='replace').strip()
        except (ValueError,LookupError,UnicodeError):
            return text
    return text

def create(ui):
    w,px,frame,label,button,appearance=[ui[k] for k in ('w','px','frame','label','button','appearance')]
    page=frame(w,'window')
    left=frame(page)
    left.pack(side='left',fill='both',padx=px(14),pady=px(12))
    right=frame(page)
    right.pack(expand=True,fill='both',padx=(0,px(14)),pady=px(12))
    from material_tree import MaterialTree
    browser=MaterialTree(ui,left,lambda key:select_row(key))
    page.browser=browser
    tree=browser.tree
    msg=label(right,'',13,False,'muted',wraplength=px(350),justify='left')
    msg.pack(side='bottom',fill='x',pady=px(6))
    undo_button=button(right,'',lambda:ui['undo_change']())
    def show_undo(caption):
        if caption:
            undo_button.configure(text='↶  Отменить: '+(caption if len(caption)<46 else caption[:45]+'…'))
            undo_button.pack(side='bottom',fill='x',padx=px(20),pady=(px(4),0),after=msg)
        else:undo_button.pack_forget()
    page.show_undo=show_undo
    page.notice=lambda text:msg.configure(text=text)
    name,density,color=tk.StringVar(),tk.StringVar(),tk.StringVar()
    grade,standard=tk.StringVar(),tk.StringVar()
    rows={}
    active=None
    raw=None
    def guard(fn):
        def run(*a):
            try:return fn(*a)
            except Exception as err:messagebox.showwarning('Материалы',str(err),parent=w)
        return run
    def load(key=None):
        nonlocal raw,rows,active
        data,items=read()
        if raw==data and key is None:return
        raw=data
        rows={r['id']:r for r in items}
        active=None
        browser.load(rows,key)

    def select_row(key):
        if not key:
            title.configure(text='Избранное пусто' if browser.only and not browser.query.get() else 'Нет материалов')
            for widget in (entry,extras,actions,name_label):widget.pack_forget()
            msg.configure(text='Нажмите ☆ в каталоге' if browser.only else 'Измените запрос или создайте материал')
            return
        if not active or active[0]!=key or not entry.winfo_manager():display(key)

    def display(key,folder=False,parent=''):
        nonlocal active
        if not entry.winfo_manager():
            name_label.pack(anchor='w',padx=px(20),pady=px(6))
            entry.pack(fill='x',padx=px(20),ipady=px(4))
            actions.pack(side='bottom',fill='x',padx=px(20),pady=px(10))
        r=rows.get(key)
        if r:folder='density' not in r
        active=(key,folder,r['parent'] if r else parent)
        caption=r['name'] if r else ('Новая папка' if folder else 'Новый материал')
        title.configure(text=caption if len(caption)<36 else caption[:33]+'…')
        name.set(r['name'] if r else '')
        grade.set((r or {}).get('grade',''))
        standard.set((r or {}).get('standard',''))
        density.set(str(r['density']).replace('.',',') if r and r.get('density') is not None else '')
        color.set(r.get('color','#94A5B5') if r else COLORS[sum('density' in x for x in rows.values())%len(COLORS)])
        for k,v in optical(r or {}).items():
            displayed=Decimal(1)-Decimal(str(v)) if k=='Transparency' else v
            coeff[k].set(str(displayed).replace('.',','))
        comment.delete('1.0','end')
        comment.insert('1.0',comment_text(r or {}))
        extras.pack_forget()
        apply.pack_forget()
        if not folder:
            extras.pack(fill='x',before=actions)
            if r:
                apply.configure(state='normal' if r.get('density') else 'disabled')
                apply.pack(side='right')
        if r and not folder and not r.get('density'):
            msg.configure(text='Заполните плотность и сохраните материал')
        elif folder and r:
            msg.configure(text='В папке • '+str(len(browser.children.get(key,()))))
        else:
            msg.configure(text=rows[active[2]]['name'] if active[2] else 'Корень библиотеки')
    def focus_name(select=False):
        # Wait until Windows has finished dismissing the transient menu.
        def activate():
            if page.winfo_ismapped() and entry.winfo_ismapped():
                entry.focus_force()
                entry.icursor('end')
                if select:
                    entry.selection_range(0,'end')
        entry.after_idle(activate)

    def new(folder,parent=None):
        if parent is None:
            parent=next(iter(tree.selection()),'')
            if parent and 'density' in rows[parent]:parent=rows[parent]['parent']
        # Clear the selection before editing. A queued TreeviewSelect from
        # opening a menu on another row must not replace the new draft.
        selected=tree.selection()
        if selected:
            tree.selection_remove(*selected)
        display(None,folder,parent)
        focus_name()
    def item():
        key,folder,parent=active
        text=name.get().strip()
        if not text:raise ValueError('Введите название.')
        r=dict(rows.get(key,{}),id=key or uuid.uuid4().hex,name=text,parent=parent)
        if not key or text!=rows[key]['name']:
            structure.check_name(rows,r)
        if not folder:
            number=density.get().strip().replace(',','.')
            try:value=float(number) if number else None
            except ValueError:raise ValueError('Введите плотность в г/см³.')
            if value is not None and (not math.isfinite(value) or value<=0):
                raise ValueError('Плотность должна быть положительным конечным числом.')
            for attr,field in (('grade',grade),('standard',standard)):
                edited=field.get().strip()
                if edited or attr in r:r[attr]=edited
            if not re.fullmatch('#[A-Fa-f0-9]{6}',color.get()):raise ValueError('Введите цвет #RRGGBB.')
            try:
                values={k:x.get().replace(',','.') for k,x in coeff.items()}
                values['Transparency']=Decimal(1)-Decimal(values['Transparency'])
                optics=optical({'optics':values})
                if optics!=optical(r):
                    r['optics']=dict(r.get('optics',{}),**optics)
            except (ValueError,InvalidOperation):raise ValueError('Введите оптические параметры от 0 до 1.')
            edited=comment.get('1.0','end-1c').strip()
            if edited!=comment_text(r).strip() or 'comment' not in r:
                r['comment']=edited
            r.update(density=value,color=color.get().upper())
        return r
    @guard
    def commit():
        r=item()
        data=rows.copy()
        data[r['id']]=r
        persist(list(data.values()),r['id'])
    @guard
    def use():
        r=item()
        saved=rows[r['id']]
        baseline=dict(saved,color=saved['color'].upper())
        if r!=baseline or FILE.read_bytes()!=raw:raise ValueError('Сохраните изменения или обновите список.')
        app=f.app()
        doc=app.ActiveDocument
        f.require(doc and doc.DocumentType==4,'Активируйте деталь в КОМПАСе.')
        apply_to_document(doc,r)

    def ask_repaint(part):
        import kompas_drop
        msg.configure(text='Проверяю цвета детали…')
        w.update_idletasks()
        return kompas_drop.may_be_painted(part) and messagebox.askyesno('Назначить материал',
            'У тел и граней этой детали могут быть свои цвета, они закрывают цвет материала.\n\n'
            'Перекрасить их тоже? Прежние цвета будут потеряны. На сложной модели это займёт время.',parent=w)

    def unpainted(failed):
        return f'\nНе перекрашено тел и граней: {failed}' if failed else ''

    def apply_to_document(doc,r):
        import kompas_drop
        try:
            repaint=ask_repaint(f.doc3(doc).TopPart)
            msg.configure(text='КОМПАС-3D выполняет команду…')
            w.update_idletasks()
            failed,undo=kompas_drop.assign_to_document(doc,r,assign,repaint)
        except Exception:
            msg.configure(text='Материал не назначен')
            raise
        ui['remember_change'](f'{r["name"]} → {doc.Name}',undo)
        msg.configure(text='Назначено • '+doc.Name+'\nСохраните деталь в КОМПАСе.'+unpainted(failed))
    @guard
    def drop_on_part(key,x,y):
        import kompas_drop
        r=rows.get(key)
        if not r:return
        part_doc=kompas_drop.part_document_at((x,y))
        target=None if part_doc else kompas_drop.material_target((x,y))
        if part_doc is None and target is None:return
        if not r.get('density'):raise ValueError('Заполните плотность и сохраните материал.')
        if FILE.read_bytes()!=raw:raise ValueError('База материалов изменилась. Обновите список.')
        if part_doc:
            f.require(not part_doc.PathName or not kompas_drop.in_library(part_doc.PathName),
                      'Это файл библиотеки крепежа. Выберите материал в карточке крепежа перед вставкой.')
            apply_to_document(part_doc,r)
            return
        repaint=ask_repaint(target.component)
        msg.configure(text='КОМПАС-3D выполняет команду…')
        w.update_idletasks()
        try:
            refreshed,failed,undo=kompas_drop.assign_material(target,r,assign,repaint)
        except Exception:
            msg.configure(text='Материал не назначен')
            raise
        ui['remember_change'](f'{r["name"]} → {target.name}',undo)
        msg.configure(text=f'Назначено • {target.name}\nБыло: {target.material or "не задан"}\n'+
                      ('Файл детали сохранён.' if refreshed else 'Файл детали сохранён. Перестройте сборку в КОМПАСе.')+
                      unpainted(failed))
    def persist(items,selected=None):
        if items!=list(rows.values()):
            old_choices=ui['materials'].shared_choices()
            save(raw,items)
            ui['refresh_material_choices'](old_choices)
        load(selected)

    @guard
    def move_to(key,parent,before=None):
        persist(structure.move(rows,key,parent,before),key)

    @guard
    def reorder(key,direction):
        persist(structure.shift(rows,key,direction),key)

    @guard
    def duplicate(key):
        original=rows[key]
        existing={r['name'].casefold() for r in rows.values() if r['parent']==original['parent']}
        title=original['name']+' — копия'
        caption=title
        counter=2
        while caption.casefold() in existing:
            caption=f'{title} {counter}'
            counter+=1
        copied=dict(original,id=uuid.uuid4().hex,name=caption)
        items=list(rows.values())
        items.insert(list(rows).index(key)+1,copied)
        persist(items,copied['id'])
        focus_name(select=True)

    def make_dialog(caption):
        dialog=tk.Toplevel(w)
        dialog.title(caption)
        dialog.transient(w)
        appearance.paint(dialog,bg='surface')
        dialog.bind('<Escape>',lambda e:dialog.destroy())
        return dialog

    def show_dialog(dialog):
        dialog.update_idletasks()
        ui['local_settings'].place_window(dialog)
        appearance.apply_title_bar(dialog)
        dialog.grab_set()

    def move_dialog(key):
        excluded=set(structure.descendants(rows,key))
        paths={'':'Корень библиотеки'}
        def folder_path(uid):
            if uid not in paths:
                row=rows[uid]
                paths[uid]=folder_path(row['parent'])+' / '+row['name']
            return paths[uid]
        folders=[uid for uid,row in rows.items() if uid not in excluded and 'density' not in row]
        folders=['']+sorted(folders,key=lambda uid:folder_path(uid).casefold())
        dialog=make_dialog('Переместить в папку')
        label(dialog,rows[key]['name'],15,True,wraplength=px(450)).pack(padx=px(16),pady=px(12))
        target=ttk.Combobox(dialog,state='readonly',width=65,values=tuple(folder_path(uid) for uid in folders))
        target.current(folders.index(rows[key]['parent']))
        target.pack(fill='x',padx=px(16))
        def confirm(event=None):
            parent=folders[target.current()]
            try:
                if rows[key]['parent']!=parent:persist(structure.move(rows,key,parent),key)
            except (OSError,ValueError) as err:
                messagebox.showwarning('Переместить',str(err),parent=dialog)
                return 'break'
            dialog.destroy()
            return 'break'
        button(dialog,'Переместить',confirm,True).pack(anchor='e',padx=px(16),pady=px(12))
        dialog.bind('<Return>',confirm)
        show_dialog(dialog)
        target.focus_set()

    def remove(key):
        doomed=list(structure.descendants(rows,key))
        dialog=make_dialog('Удалить из библиотеки')
        label(dialog,'Будут удалены следующие позиции',16,True).pack(anchor='w',padx=px(16),pady=px(10))
        panel=frame(dialog)
        panel.pack(fill='both',expand=True,padx=px(16))
        contents=tk.Text(panel,width=65,height=min(16,max(3,len(doomed))),wrap='word',bd=0)
        appearance.paint(contents,bg='subtle',fg='text')
        scrollbar=ttk.Scrollbar(panel,command=contents.yview)
        scrollbar.pack(side='right',fill='y')
        contents.configure(yscrollcommand=scrollbar.set)
        contents.pack(fill='both',expand=True)
        depth={rows[key]['parent']:-1}
        for uid in doomed:
            row=rows[uid]
            depth[uid]=depth[row['parent']]+1
            kind='Материал' if 'density' in row else 'Папка'
            contents.insert('end','    '*depth[uid]+kind+' — '+row['name']+'\n')
        contents.configure(state='disabled')
        actions=frame(dialog)
        actions.pack(fill='x',padx=px(16),pady=px(10))
        def confirm():
            deleted=set(doomed)
            try:persist([row for uid,row in rows.items() if uid not in deleted],rows[key]['parent'] or None)
            except (OSError,ValueError) as err:
                messagebox.showwarning('Удалить',str(err),parent=dialog)
                return
            dialog.destroy()
        button(actions,'Удалить',confirm).pack(side='right')
        cancel=button(actions,'Отмена',dialog.destroy)
        cancel.pack(side='right',padx=px(8))
        show_dialog(dialog)
        cancel.focus_set()

    def rename(key):
        if tree.selection()!=(key,):
            tree.selection_set(key)
        display(key)
        focus_name(select=True)

    def menu(e):
        k=tree.identify_row(e.y)
        if k:
            mlabel='Убрать из избранного' if k in browser.favorites else 'В избранное'
        parent=rows[k]['parent'] if k and 'density' in rows[k] else k
        m=PopupMenu(tree,appearance.colors)
        if k:m.add_command(mlabel,lambda:browser.toggle(k))
        m.add_command('Добавить папку',lambda:new(True,parent))
        m.add_command('Добавить материал',lambda:new(False,parent))
        m.add_command('Папка в корне',lambda:new(True,''))
        if k:
            m.add_separator()
            m.add_command('Переименовать',lambda:rename(k))
            if 'density' in rows[k]:m.add_command('Копировать материал',lambda:duplicate(k))
            m.add_command('Переместить в папку…',lambda:move_dialog(k))
            m.add_command('Выше',lambda:reorder(k,-1))
            m.add_command('Ниже',lambda:reorder(k,1))
            m.add_separator()
            m.add_command('Удалить…',lambda:remove(k))
        m.tk_popup(e.x_root,e.y_root)
    for text,cmd in [('Обновить список',guard(lambda:load(active[0] if active else None))),('+ Материал',lambda:new(False)),('+ Папка',lambda:new(True))]:
        button(left,text,cmd).pack(side='bottom',fill='x',padx=px(10),pady=px(4))
    bar=ttk.Scrollbar(left,command=tree.yview)
    bar.pack(side='right',fill='y')
    tree.configure(yscrollcommand=bar.set)
    tree.pack(fill='both',expand=True,padx=(px(8),0))
    tree.bind('<Button-3>',menu)
    browser.move=move_to
    from catalog_drag import CatalogDrag
    from manager_link import ManagerLink
    def manager_material(key):
        r=rows[key]
        try:rho=float(r.get('density') or 0)
        except (TypeError,ValueError):rho=0
        return {'name':r['name'],'color':r['color'],'finish':r.get('optics') or None,'rho':rho}
    def manager_result(text,ok):
        msg.configure(text=text)
        if not ok:w.bell()
    link=ManagerLink(tree,manager_material,lambda text,ok:browser.external.hint(text,ok),manager_result)
    browser.external=CatalogDrag(tree,appearance,lambda key:rows[key]['name'],drop_on_part,px(8),peer=link)
    title=label(right,'',21,True)
    title.pack(anchor='w',padx=px(20),pady=px(10))
    def field(parent,caption,var):
        field_label=label(parent,caption,13,True)
        field_label.pack(anchor='w',padx=px(20),pady=px(6))
        box=ttk.Entry(parent,textvariable=var,font=ui['font'](14))
        box.pack(fill='x',padx=px(20),ipady=px(4))
        box.caption=field_label
        return box
    entry=field(right,'Название',name)
    entry.bind('<Return>',lambda e:commit())
    name_label=entry.caption
    extras=frame(right)
    for fields in ((('Марка',grade),('Стандарт',standard)),(('Плотность, г/см³',density),('Цвет модели',color))):
        line=frame(extras)
        line.pack(fill='x',padx=px(16))
        for column,(caption,var) in enumerate(fields):
            line.columnconfigure(column,weight=1,uniform='properties')
            cell=frame(line)
            cell.grid(row=0,column=column,sticky='ew',padx=px(4))
            label(cell,caption,13,True).pack(anchor='w',pady=px(3))
            ttk.Entry(cell,textvariable=var,width=12,font=ui['font'](14)).pack(fill='x',ipady=px(3))
    swatch=tk.Canvas(extras,height=px(27),bd=0,highlightthickness=0,cursor='hand2')
    swatch.pack(fill='x',padx=px(20),pady=px(10))
    color.trace_add('write',lambda *_:swatch.configure(bg=color.get() if re.fullmatch('#[A-Fa-f0-9]{6}',color.get()) else appearance.colors['line']))
    def choose(e):
        value=colorchooser.askcolor(swatch['bg'],parent=w)[1]
        if value:color.set(value.upper())
    swatch.bind('<Button-1>',choose)
    palette=frame(extras)
    palette.pack(anchor='w',padx=px(20))
    for value in COLORS:
        chip=tk.Canvas(palette,bg=value,width=px(23),height=px(20),bd=0,highlightthickness=0,cursor='hand2')
        chip.pack(side='left',padx=px(2))
        chip.bind('<Button-1>',lambda e,v=value:color.set(v))
    label(extras,'Оптические свойства КОМПАСа  ·  0–1',13,True).pack(anchor='w',padx=px(20),pady=px(8))
    grid=frame(extras)
    grid.pack(fill='x',padx=px(20))
    coeff={}
    for i,(k,(caption,_)) in enumerate(OPT.items()):
        col=i%2*2
        grid.columnconfigure(col,weight=1)
        label(grid,caption,12).grid(row=i//2,column=col,sticky='w')
        coeff[k]=tk.StringVar()
        ttk.Entry(grid,width=6,textvariable=coeff[k]).grid(row=i//2,column=col+1,padx=px(6),pady=px(2))
    label(extras,'Комментарий',13,True).pack(anchor='w',padx=px(20),pady=px(5))
    comment=tk.Text(extras,height=3,width=1,wrap='word',font=ui['font'](13),bd=0,padx=px(6),pady=px(4),highlightthickness=1)
    appearance.paint(comment,bg='subtle',fg='text',insertbackground='text',highlightbackground='line',highlightcolor='accent')
    comment.pack(fill='x',padx=px(20))
    actions=frame(right)
    actions.pack(side='bottom',fill='x',padx=px(20),pady=px(10))
    button(actions,'Сохранить',commit).pack(side='left')
    apply=button(actions,'Применить к детали',use,True)
    page.load=guard(load)
    return page

