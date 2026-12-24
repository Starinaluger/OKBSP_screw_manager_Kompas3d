own_panel=frame(content)
own_header=frame(own_panel)
own_header.pack(fill='x',padx=inset,pady=(px(12),px(6)))
own_gear=button(own_header,'⚙',lambda:configure_own(own_standard_data[own_active].get(
    'parent',personal.DEFAULT_SECTION),own_active))
own_gear.configure(font=('Segoe UI Symbol',-px(17)),padx=px(7),pady=px(3))
own_gear.pack(side='right',anchor='n',padx=(px(8),0))
own_caption=label(own_header,'',13,False,gray,cursor='hand2',wraplength=px(193),justify='right')
own_caption.pack(side='right',padx=(px(7),0))
own_caption.bind('<Double-Button-1>',lambda e:edit_caption(own_node(own_active)))
own_heading=CopyableHeading(own_header,'',21,True,role='heading',wraplength=px(445),justify='left')
own_heading.pack(side='left',fill='x',expand=True)
own_info=label(own_panel,'',14,False,gray,role='description',wraplength=px(475),justify='left')

own_canvas=tk.Canvas(own_panel,height=px(230),highlightthickness=1)
appearance.paint(own_canvas,bg='drawing',highlightbackground='line',highlightcolor='line')
own_view_data=None
own_preview_job=None
own_controls=frame(own_panel)
own_controls.pack(padx=inset,pady=(px(12),0))
own_note=frame(own_panel,'note')
own_note.pack(before=own_controls,fill='x',padx=inset,pady=(px(5),0))
own_tools=frame(own_note,'note')
own_tools.pack(side='right',padx=px(7))
own_mass=label(own_tools,'',12,True)
own_mass.pack()
own_note_edit=button(own_tools,'Редактировать описание',lambda:edit_own_description())
own_note_edit.configure(font=font(12,True,'button'),pady=px(4),highlightthickness=0,overrelief='flat')
appearance.paint(own_note_edit,bg='note',activebackground='note',fg='text',activeforeground='accent')
own_note_edit.bind('<Enter>',lambda e:own_note_edit.configure(fg=colors['accent']))
own_note_edit.bind('<Leave>',lambda e:own_note_edit.configure(fg=colors['text']))
own_note_edit.pack()
own_note_text=tk.Text(own_note,width=1,height=2,wrap='word',state='disabled',
                     bd=0,highlightthickness=0,font=font(13,role='description'),cursor='xterm')
appearance.paint(own_note_text,bg='note',fg='text',selectbackground='selected',selectforeground='selected_text')
own_note_text.pack(side='left',fill='x',expand=True,padx=px(9),pady=px(4))
for index in range(3):
    value=tk.StringVar()
    control=frame(own_controls)
    caption=label(control,'',13,True,anchor='center',wraplength=px(125))
    caption.pack(fill='x',pady=(0,px(3)))
    list_holder=frame(control)
    list_holder.pack()
    strip=SizeStrip(list_holder,personal.format_value,lambda size,i=index:choose_own_size(i,size))
    own_fields.append(value)
    own_boxes.append((caption,control,strip))
own_times2=label(own_controls,'×',24,True,blue)
own_times=label(own_controls,'×',24,True,blue)
own_actions=frame(own_panel)
own_actions.pack(side='bottom',fill='x',padx=inset,pady=(0,inset))
own_open=button(own_actions,'Открыть оригинал',lambda:run(False))
own_open.pack(side='left',padx=(0,px(8)))
own_insert=button(own_actions,'Вставить в сборку',lambda:run(True),True)
own_insert.pack(side='right',expand=True,fill='x')
own_title_value=tk.StringVar()
own_title=copyable_name(own_panel,own_title_value)
own_title.pack(side='bottom',fill='x',padx=inset,pady=px(6))
# Reserve the action row first on every card, even when the heading wraps.
for actions,name_widget in ((own_actions,own_title),(catalog_actions,title),
                            (pick_actions,pick_title),(hardware_actions,hardware_title)):
    actions.pack_configure(before=actions.master.pack_slaves()[0])
def edit_standard_name():
    global display_names
    row=None
    fam=None
    if selection_active:
        if pick_job is not None or search_job is not None:return
        if pick_hardware_result:row=pick_hardware_result
        elif pick_result:diameter,length,fam=pick_result
        else:return
    elif hardware_panel.winfo_manager():row=hardware_row
    elif main.winfo_manager():fam=family;diameter=d
    if fam:
        key=component_names.builtin(fam,diameter)
        keys=[component_names.builtin(fam,spec['d']) for spec in fam['files']]
        default=fam.get('namePattern',P['namePattern']).replace('{d}','{диаметр}').replace('{L}','{длина}').replace(' x ','×').replace('-A4','-{материал}')
    elif row:
        key=component_names.for_row(row)
        keys={component_names.for_row(r) for rows in groups.values() for r in rows if r.get('hardware') and r['hardware']['folder']==row['hardware']['folder']}
        keys.add(key)
        default=row['name']
        if row.get('d'):
            digits=re.escape(f"{row['d']:g}").replace(r'\.', '[.,]')
            default=re.sub(r'(?<![\d.,])'+digits+r'(?![\d.,])','{диаметр}',default,count=1)
        if row.get('length'):
            default=re.sub(r'([×xх]\s*)'+re.escape(f"{row['length']:g}")+r'(?![\d.,])',r'\1{длина}',default,count=1)
    else:return
    dialog=tk.Toplevel(w)
    dialog.title('Название в КОМПАСе')
    dialog.transient(w)
    dialog.resizable(True,False)
    appearance.paint(dialog,bg='surface')
    field=ttk.Entry(dialog,font=font(14),width=51)
    field.pack(padx=px(14),pady=px(14),fill='x',ipady=px(3))
    field.insert(0,display_names.get(key,default))
    field.icursor('end')
    def save_name(event=None):
        global display_names
        try:
            component_names.set_names(keys,field.get())
            display_names=component_names.read()
        except (OSError,ValueError) as error:
            messagebox.showwarning('Название в КОМПАСе',str(error),parent=dialog)
            return 'break'
        dialog.destroy()
        if selection_active:refresh_pick_preview()
        elif main.winfo_manager():update_catalog_material()
        elif hardware_panel.winfo_manager():refresh_hardware()
        return 'break'
    button(dialog,'Сохранить',save_name,True).pack(side='right',padx=(0,px(14)),pady=(0,px(12)))
    button(dialog,'Отмена',dialog.destroy).pack(side='right',padx=px(7),pady=(0,px(12)))
    dialog.bind('<Escape>',lambda e:dialog.destroy())
    field.bind('<Return>',save_name)
    dialog.update_idletasks()
    local_settings.place_window(dialog)
    appearance.apply_title_bar(dialog)
    dialog.grab_set()
    field.focus_set()

for widget,canvas in ((title,cv),(hardware_title,hardware_canvas),(pick_title,pick_canvas)):
    widget.pack_configure(side='top',after=canvas,padx=inset+px(27),pady=(px(5),px(2)))
    gear=button(widget.master,'⚙',edit_standard_name)
    gear.configure(font=('Segoe UI Symbol',-px(15)),padx=px(2),pady=0)
    button_style(gear,'quiet')
    Tooltip(gear,appearance,'Настроить наименование')
    gear.place(in_=widget,relx=1,rely=.5,x=px(3),anchor='w',width=px(24),height=px(23))
    widget.gear=gear

own_controls.pack_configure(side='bottom',after=own_actions)
own_note.pack_configure(side='bottom',after=own_controls,pady=(px(5),0))

own_title.pack_configure(after=own_note,pady=(px(5),px(2)))
param_mode=tk.BooleanVar(value=False)
