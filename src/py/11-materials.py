def material_fields(parent,material,grade):
    row=frame(parent)
    row.pack(fill='x',padx=inset,pady=(px(6),0))
    for column in (0,1):
        row.columnconfigure(column,weight=1,uniform='material')
    controls=[]
    for col,(caption,value) in enumerate((('Материал',material),('Класс прочности / твёрдости',grade))):
        padding=(0,px(4)) if col==0 else (px(4),0)
        label(row,caption,12,True).grid(row=0,column=col,sticky='w',padx=padding)
        field=ttk.Combobox(row,textvariable=value,state='readonly',font=font(13),width=10)
        field.grid(row=1,column=col,sticky='ew',padx=padding,pady=(px(3),0))
        controls.append(field)
    return controls

catalog_material_box,catalog_grade_box=material_fields(main,catalog_material,catalog_grade)

def catalog_pair():
    current=(catalog_material.get(),catalog_grade.get())
    if current[0] in materials.shared_choices():return current[0],materials.NO_CLASS
    return current if current in materials.options(family) else materials.DEFAULT

def update_catalog_material(*args):
    pairs=materials.options(family)
    if catalog_material.get() in materials.shared_choices():pairs+=((catalog_material.get(),materials.NO_CLASS),)
    allowed=list(dict.fromkeys(pair[0] for pair in pairs))
    if tuple(catalog_material_box['values'])!=tuple(allowed):
        catalog_material_box.configure(values=allowed,state='readonly' if len(allowed)>1 else 'disabled')
    if catalog_material.get() not in allowed:catalog_material.set(allowed[0])
    grades=[pair[1] for pair in pairs if pair[0]==catalog_material.get()]
    if tuple(catalog_grade_box['values'])!=tuple(grades):
        catalog_grade_box.configure(values=grades,state='readonly' if len(grades)>1 else 'disabled')
    if catalog_grade.get() not in grades:catalog_grade.set(grades[0])
    pair=catalog_pair()
    new_title=display_name(d,l,family,pair)
    if title_value.get()!=new_title:title_value.set(new_title)
    builtin_note.set_mass(mass_standard(family),d,l,pair)
    builtin_note.show(notes.builtin_key(d,l,family),pair,notes.torque_reference(d,family,pair))

def refresh_material_choices(previous):
    current={record['id']:choice for choice,record in materials.shared_choices().items()}
    def updated(value,fallback):
        row=previous.get(value)
        return current.get(row['id'],fallback) if row else value
    for state in workspace_states.values():
        if 'material' in state:
            state['material']=updated(state['material'],'A4')
    for variable,fallback in ((catalog_material,'A4'),(hardware_choice,materials.FROM_MODEL)):
        next_value=updated(variable.get(),fallback)
        if variable.get()!=next_value:variable.set(next_value)

def choose_shared_material(variable):
    choices=materials.shared_choices()
    dialog=tk.Toplevel(w)
    dialog.title('Материалы общей базы')
    dialog.transient(w)
    appearance.paint(dialog,bg='surface')
    query=tk.StringVar()
    entry=ttk.Entry(dialog,textvariable=query,width=75)
    wire_search(entry)
    dialog.bind('<Control-f>',lambda e:focus_search(entry,select=True))
    entry.pack(fill='x',padx=inset,pady=px(12))
    results=tk.Listbox(dialog,width=75,height=14,exportselection=False,bd=0)
    appearance.paint(results,bg='subtle',fg='text',selectbackground='selected',selectforeground='selected_text')
    results.pack(fill='both',expand=True,padx=inset)
    counter=label(dialog,'',12,False,gray)
    counter.pack(pady=px(4))
    favorites=set(local_settings.read(local_settings.PROFILE / ('Материалы-избранное-'+library_id+'.json'),[]))
    only_favorites=tk.BooleanVar()
    ttk.Checkbutton(dialog,text='★ Избранное',variable=only_favorites,command=lambda:filter_rows()).pack(anchor='w',padx=inset)
    indexed=[(name,materials.material_search_text(choices[name],name).casefold(),choices[name]['id'] in favorites)
             for name in sorted(choices)]
    def filter_rows(*_):
        words=query.get().casefold().split()
        only=only_favorites.get()
        found=[name for name,text,star in indexed if (star or not only) and materials.matches_material(text,words)]
        results.delete(0,'end')
        if found:results.insert('end',*found[:250])
        if found:results.selection_set(0)
        counter.configure(text=f'Найдено {len(found)}. Уточните поиск, если нужного материала нет в списке.' if len(found)>250 else f'Найдено {len(found)}')
    def select(event=None):
        if results.curselection():
            variable.set(results.get(results.curselection()[0]))
            dialog.destroy()
        return 'break'
    button(dialog,'Выбрать',select,True).pack(anchor='e',padx=inset,pady=px(8))
    query.trace_add('write',filter_rows)
    dialog.bind('<Escape>',lambda e:dialog.destroy())
    dialog.bind('<Return>',select)
    results.bind('<Double-Button-1>',select)
    filter_rows()
    dialog.update_idletasks()
    local_settings.place_window(dialog)
    appearance.apply_title_bar(dialog)
    if not dialog.winfo_viewable():dialog.wait_visibility()
    dialog.grab_set()
    entry.focus_set()
    focus_search(entry)

shared_material_button=button(main,'Материал из общей базы…',lambda:choose_shared_material(catalog_material))
shared_material_button.configure(font=font(12,True,'button'),pady=px(3))
shared_material_button.pack(anchor='e',padx=inset,pady=(px(7),0))
catalog_material_box.configure(postcommand=update_catalog_material)
catalog_material.trace_add('write',update_catalog_material)
catalog_grade.trace_add('write',update_catalog_material)

selectors=frame(main)
selectors.pack(pady=px(6),expand=True)
label(selectors,'Резьба',13,True).grid(row=0,column=0,pady=(0,px(5)))
label(selectors,'Длина, мм',13,True).grid(row=0,column=2,pady=(0,px(5)))
thread_list=frame(selectors);thread_list.grid(row=1,column=0)
length_list=frame(selectors);length_list.grid(row=1,column=2)
separator=frame(selectors,width=px(36))
separator.grid(row=1,column=1,sticky='ns')
label(separator,'×',24,True,blue).place(relx=0.5,rely=0.5,anchor='center')
diameter_strip=SizeStrip(thread_list,lambda n:'М'+lib.fmt(n),lambda n:choose(n,l))
length_strip=SizeStrip(length_list,str,lambda n:choose(d,n))
def display_name(diameter,length,fam,pair=materials.DEFAULT):
    return assembly_name(diameter,length,fam,pair,display_names).replace('2.5','2,5').replace('3.5','3,5').replace(' x ',' × ')

def assembly_name(diameter,length,fam,pair,names=None):
    default=materials.designation(name(diameter,length,fam),pair,fam)
    return component_names.format_name(component_names.builtin(fam,diameter),default,diameter,length,materials.label(pair,fam),names=names)

title_value=tk.StringVar()
title=copyable_name(main,title_value)
catalog_actions=frame(main)
catalog_actions.pack(side='bottom',fill='x',padx=inset,pady=(0,inset))
title.pack(before=builtin_note.holder,fill='x',padx=inset,pady=(px(7),px(2)))
