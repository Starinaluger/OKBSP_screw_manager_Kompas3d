selection_panel=frame(content)
pick_header=panel(selection_panel)
pick_heading=CopyableHeading(pick_header,'Подбор винта',21,True,role='heading')
pick_types=frame(pick_header)
pick_types.pack(side='right',padx=(px(8),inset))
# Заголовок занимает остаток строки, чтобы не вытеснять переключатель.
pick_heading.configure(width=1)
pick_heading.pack(side='left',fill='x',expand=True,padx=(inset,0),pady=px(10))
pick_tabs={}
for key,text in (('screw','Винт'),('nut','Гайка'),('washer','Шайба')):
    tab=button(pick_types,text,lambda kind=key:set_pick_kind(kind))
    tab.configure(padx=px(10),pady=px(3))
    tab.pack(side='left',padx=(px(4),0))
    pick_tabs[key]=tab
pick_canvas=tk.Canvas(selection_panel,width=px(486),height=px(164),highlightthickness=1)
appearance.paint(pick_canvas,bg='drawing',highlightbackground='line',highlightcolor='line')
pick_canvas.pack(padx=inset,fill='x')

drive_values=('Любой','HEX','TORX','Под ключ','Прямой','Крест')
head_values=('Любая','Цилиндр','Полукруглая','Низкая','Потайная','Без головки','Шестигранная')
reference_sizes={diam:row for specs in reversed(list(ROWS.values())) for diam,row in specs.items()}
diameter_values=('Любой',)+tuple('М'+lib.fmt(x) for x in sorted(reference_sizes))
pitch_values=('Любой','Стандартный')+tuple(lib.fmt(x) for x in sorted({r['pitchMm'] for specs in ROWS.values() for r in specs.values()}))
length_values=('Любая',)+tuple(str(x) for x in sorted({n for specs in ROWS.values() for r in specs.values() for n in r['lengthsMm']}))

def open_pick_menu(event,variable,values):
    return size_menu(event,values,variable.get(),str,variable.set)

for tag,var,values in (('pick_drive',selection_drive,drive_values),
                       ('pick_head',selection_head,head_values),
                       ('pick_diameter',selection_d,diameter_values)):
    pick_canvas.tag_bind(tag,'<Button-1>',lambda event,v=var,opts=values:open_pick_menu(event,v,pick_filter_widgets[2][1].values if v is selection_d else opts))
    pick_canvas.tag_bind(tag,'<Enter>',lambda event:pick_canvas.configure(cursor='hand2'))
    pick_canvas.tag_bind(tag,'<Leave>',lambda event:pick_canvas.configure(cursor=''))

class FilterWheel(tk.Canvas):
    def __init__(self,parent,var,values):
        super().__init__(parent,width=1,height=px(126),bd=0,highlightthickness=0,
                         cursor='hand2',takefocus=True)
        appearance.paint(self,bg='surface')
        self.var=var
        self.values=values
        self.bind('<Configure>',self.redraw)
        self.bind('<FocusIn>',self.redraw)
        self.bind('<FocusOut>',self.redraw)
        self.bind('<Button-1>',self.click)
        self.bind('<Button-3>',self.menu)
        self.bind('<MouseWheel>',lambda e:self.move(-1 if e.delta>0 else 1))
        self.bind('<Up>',lambda e:self.move(-1))
        self.bind('<Down>',lambda e:self.move(1))
        self.bind('<Return>',self.menu)
        self.bind('<space>',self.menu)
        var.trace_add('write',self.redraw)
    def set_values(self,values):
        self.values=values
        self.redraw()
    def move(self,step):
        i=self.index()+step
        if 0<=i<len(self.values):self.var.set(self.values[i])
        return 'break'
    def index(self):
        value=self.var.get()
        return self.values.index(value) if value in self.values else 0
    def menu(self,event):
        if event.keysym in ('Return','space'):
            event.x_root=self.winfo_rootx()
            event.y_root=self.winfo_rooty()+self.winfo_height()//2
        open_pick_menu(event,self.var,self.values)
        return 'break'
    def click(self,event):
        self.focus_set()
        ratio=event.y/self.winfo_height()
        if .34<=ratio<=.66:return self.menu(event)
        return self.move(-1 if ratio<.5 else 1)
    def redraw(self,*args):
        width,height=self.winfo_width(),self.winfo_height()
        if width<5:return
        self.delete('all')
        i=self.index()
        for delta,top,bot in ((-1,.13,.33),(0,.34,.66),(1,.67,.87)):
            if not 0<=i+delta<len(self.values):continue
            text=self.values[i+delta]
            active=delta==0
            fill=colors['selected' if active else 'size_near']
            edge=colors['focus'] if active else colors['surface']
            ink=colors['selected_text' if active else 'ink_near']
            self.create_rectangle(1,top*height,width-2,bot*height,outline=edge,fill=fill,
                                  width=2 if active and self.focus_get()==self else 1)
            for size in range(16 if active else 13,8,-1):
                face=font(size,active)
                if face.measure(text)<=width-px(6) and face.metrics('linespace')<=height*(bot-top)-2:break
            if face.measure(text)>width-px(6):
                text={'Шестигранная':'Шестигр.','Стандартный':'Станд.','Полукруглая':'Полукр.',
                      'Без головки':'Без гол.'}.get(text,text)
            self.create_text(width/2,(top+bot)*height/2,text=text,font=face,fill=ink,tags=('value',))
        for symbol,y,enabled in (('▴',.06,i>0),('▾',.94,i+1<len(self.values))):
            self.create_text(width/2,y*height,text=symbol,font=('Segoe UI Symbol',-px(14)),
                             fill=colors['selected_text' if enabled else 'disabled'])

pick_controls=frame(selection_panel)
pick_controls.pack(fill='x',padx=inset,pady=px(5))
pick_filter_widgets=[]
for caption,var,values in (('Шлиц',selection_drive,drive_values),
        ('Головка',selection_head,head_values),('Диаметр',selection_d,diameter_values),
        ('Шаг, мм',selection_pitch,pitch_values),('Длина, мм',selection_length,length_values)):
    pick_filter_widgets.append((label(pick_controls,caption,12,True),FilterWheel(pick_controls,var,values)))

def layout_pick_controls():
    columns={'screw':(0,1,2,3,4),'nut':(2,3),'washer':(2,)}[pick_kind]
    for col,(caption,box) in enumerate(pick_filter_widgets):
        caption.grid_forget()
        box.grid_forget()
        pick_controls.columnconfigure(col,weight=0,minsize=0,uniform='')
    for col,index in enumerate(columns):
        padding=(0 if col==0 else px(3),0 if col==len(columns)-1 else px(3))
        caption,box=pick_filter_widgets[index]
        pick_controls.columnconfigure(col,weight=(19,26,17,22,16)[index],uniform='filters')
        caption.grid(row=0,column=col,padx=padding)
        box.grid(row=1,column=col,sticky='ew',padx=padding,pady=(px(2),0))
        box.redraw()

layout_pick_controls()

pick_material_box,pick_grade_box=material_fields(selection_panel,selection_material,selection_grade)
pick_material_box.configure(values=('Любой','A4','A2'))
def update_pick_grades():
    material=selection_material.get()
    grades=['Любой',materials.NO_CLASS]
    if pick_kind=='screw':
        grades.extend(materials.GRADES.get(material,materials.GRADES['A4'])[1:])
        if material in ('Любой','A2'):grades.append('12H')
    pick_grade_box.configure(values=grades)
    if selection_grade.get() not in grades:selection_grade.set('Любой')

update_pick_grades()

def matching_materials(fam):
    material,grade=selection_material.get(),selection_grade.get()
    return [pair for pair in materials.options(fam)
            if material in ('Любой',pair[0]) and grade in ('Любой',pair[1])]

pick_summary=CopyableHeading(selection_panel,'',14,False,'description',wraplength=px(475),justify='left')
pick_summary.pack(fill='x',anchor='w',padx=px(16),pady=px(6))
pick_note=NoteBar(selection_panel)
pick_actions=frame(selection_panel)
pick_actions.pack(side='bottom',fill='x',padx=inset,pady=(0,inset))
button(pick_actions,'Сброс',lambda:reset_selection()).pack(side='left',padx=(0,px(8)),ipadx=px(10))
pick_insert=button(pick_actions,'Вставить в сборку',lambda:insert_picked(),True)
pick_insert.pack(side='right',expand=True,fill='x')
pick_title_value=tk.StringVar()
pick_title=copyable_name(selection_panel,pick_title_value)
pick_title.pack(side='bottom',fill='x',padx=inset,pady=(px(9),px(6)))

