main=frame(content)
main.grid(row=0,column=0,sticky='nsew')
empty=frame(content)
empty_title=label(empty,'',21,True,role='heading')
empty_title.pack(pady=(px(80),px(10)))
hint=label(empty,'',14,False,gray)
hint.pack()
row=panel(main)
family=FAMILY
family_title=CopyableHeading(row,'DIN 912 TX',21,True,role='heading')
family_title.pack(side='left',fill='x',expand=True,padx=px(16),pady=px(10))
family_text=label(row,'',13,False,gray)
family_text.pack(side='right',padx=px(16))
cv=tk.Canvas(main,width=px(486),height=px(164),highlightthickness=1)
appearance.paint(cv,bg='drawing',highlightbackground='line',highlightcolor='line')
cv.pack(padx=inset,fill='x')
note_rows={}
note_stamp=None
note_problem=''
def load_notes():
    global note_rows,note_stamp,note_problem
    try:
        note_stamp=notes.stamp()
        _,note_rows=notes.read()
        note_problem=''
    except Exception as exc:
        note_problem='Проверьте «Подсказки.md» — '+str(exc)
display_names=component_names.read()
def edit_note(key):
    global display_names
    dialog=notes.edit(w,key,appearance)
    if dialog:
        w.wait_window(dialog)
        display_names=component_names.read()
        refresh_notes()
        if selection_active:refresh_pick_preview()
        elif main.winfo_manager():update_catalog_material()
        elif hardware_panel.winfo_manager():refresh_hardware()
        elif custom.winfo_manager():show_details()
class NoteBar:
    def __init__(self,parent,side='top'):
        self.key=None
        self.pair=None
        self.reference=''
        holder=self.holder=frame(parent,pale,width=px(486),height=self.required_height())
        holder.pack(side=side,padx=px(16),pady=(px(4),0),fill='x')
        holder.pack_propagate(False)
        tools=frame(holder,pale)
        tools.pack(side='right',padx=(0,px(7)))
        self.mass=label(tools,'',12,True)
        self.edit=button(tools,'Редактировать компонент',lambda:edit_note(self.key))
        self.edit.configure(font=font(12,True,'button'),pady=px(4))
        appearance.paint(self.edit,bg=pale,fg='selected_text',highlightbackground=pale)
        self.edit.pack(side='bottom')
        self._init_text(holder)
    def set_mass(self,standard=None,diam=None,length=None,pair=None):
        from model_mass import GRAMS
        grams=GRAMS.get((standard,diam,length))
        if grams is None:
            self.mass.pack_forget()
            return
        if pair and pair[0]!='A4':
            shared=materials.shared_choices().get(pair[0])
            density=shared['density'] if shared else materials.DESIGNATIONS[pair[0]][1]
            grams*=density/materials.DESIGNATIONS['A4'][1]
        value=f'{grams:.3f}'.rstrip('0').rstrip('.').replace('.',',')
        self.mass.configure(text='Масса '+value+' г')
        if not self.mass.winfo_manager():self.mass.pack(side='top')
    def _init_text(self,holder):
        text_holder=frame(holder,pale)
        text_holder.pack(side='left',expand=True,fill='both',padx=(px(9),0),pady=px(3))
        text_holder.columnconfigure(0,weight=1)
        text_holder.rowconfigure(0,weight=1)
        self.view=tk.Text(text_holder,height=2,width=1,wrap='word',font=font(13,role='description'),
                          bd=0,highlightthickness=0,state='disabled',cursor='xterm',exportselection=True)
        appearance.paint(self.view,bg=pale,fg=navy,selectbackground='selected',selectforeground='selected_text')
        self.scroll=ttk.Scrollbar(text_holder,orient='vertical',command=self.view.yview)
        self.view.grid(row=0,column=0,sticky='nsew')
        self.view.configure(yscrollcommand=self.scroll_text)
        self.view.bind('<Double-1>',lambda e:edit_note(self.key) if self.key else None)
    def required_height(self):
        return max(px(61),3*font(13,role='description').metrics('linespace')+px(7))
    def scroll_text(self,first,last):
        self.scroll.set(first,last)
        if float(first)>0 or float(last)<1:
            self.scroll.grid(row=0,column=1,sticky='ns')
        else:
            self.scroll.grid_remove()
    def show(self,key,pair=None,reference=''):
        self.reference=reference
        self.key=key
        self.pair=pair
        enabled='normal' if key else 'disabled'
        if self.edit['state']!=enabled:self.edit.configure(state=enabled)
        text=note_problem or (note_rows[key][2] if key in note_rows else '')
        if pair and pair not in (materials.DEFAULT,('A4','70')) or reference:
            text='\n'.join(line for line in text.splitlines()
                           if not line.startswith(('Момент A4-70, сухая резьба ≤ ','Момент A4-70 ≤ ')))
        text=re.sub(r',?\s*сухая резьба', '', text, flags=re.IGNORECASE)
        if reference:text='\n'.join(filter(None,(text,reference)))
        metric=font(13,role='description')
        if '\n' not in text and '  ·  Фаска ' in text and metric.measure(text)>px(385):
            text=text.replace('  ·  Фаска ','\nФаска ',1)
        display_state=(text,bool(key))
        if getattr(self,'_last_display',None)==display_state:return
        self._last_display=display_state
        appearance.paint(self.view,fg=navy if text else gray)
        self.view.configure(state='normal')
        self.view.delete('1.0','end')
        self.view.insert('1.0',text or ('Добавьте подсказку к этому исполнению' if key else ''))
        self.view.configure(state='disabled',height=min(3,max(1,text.count('\n')+1)))
        self.view.yview_moveto(0)
def refresh_notes():
    load_notes()
    index_note_search()
    if tab_search.get().strip():schedule_tab_search()
    for bar in (builtin_note,custom_note,pick_note,hardware_note):bar.show(bar.key,bar.pair,bar.reference)
load_notes()
builtin_note=NoteBar(main)
