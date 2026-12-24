def seat_tip(fam):
    where='упор и отверстие' if fam.get('setPoint') else 'плоскость и отверстие'
    return f'Выделите в КОМПАСе {where} — винт сядет сам. Без выделения место укажете щелчком'

def choose(diam,length):
    global d,l
    d=diam
    specs=ROWS[family['folder']]
    family_title.configure(text=tree.item(family['folder'],'text') if tree.exists(family['folder']) else family['name'])
    caption=card_detail(family['folder'])
    if family_text['text']!=caption:family_text.configure(text=caption)
    lengths=sorted(specs[d]['lengthsMm'])
    l=length if length in lengths else lengths[0]
    diameter_strip.show(sorted(specs),d)
    length_strip.show(lengths,l)
    update_catalog_material()
    report(seat_tip(family))
    draw(d,l)
def size_menu(event,values,current,format_value,choose_value):
    if not values:return 'break'
    menu=PopupMenu(event.widget,colors)
    limit=max(6,min(22,(w.winfo_screenheight()-px(110))//px(32)))
    def populate(target,options):
        if len(options)>limit:
            step=max(limit,(len(options)+limit-1)//limit)
            for start in range(0,len(options),step):
                group=options[start:start+step]
                child=PopupMenu(event.widget,colors)
                mark='✓ ' if current in group else '   '
                caption=str(format_value(group[0]))
                if len(group)>1:caption+=' … '+str(format_value(group[-1]))
                target.add_cascade(mark+caption,child)
                populate(child,group)
        else:
            for value in options:
                mark='✓ ' if value==current else '   '
                target.add_command(mark+str(format_value(value)),lambda v=value:choose_value(v))
    populate(menu,list(values))
    menu.tk_popup(event.x_root,event.y_root)
    return 'break'

class SizeStrip:
    def __init__(self,parent,format_value,on_select):
        self.format_value=format_value
        self.on_select=on_select
        self.values=[]
        self.index=0
        self.cells=[]
        self.arrows=[]
        self.compact=False
        for step,symbol,row in ((-1,'▴',0),(1,'▾',6)):
            arrow=button(parent,symbol,lambda offset=step:self.move(offset))
            arrow.configure(font=('Segoe UI Symbol',-px(15)),pady=0,padx=0,width=4)
            appearance.paint(arrow,bg='surface',fg='selected_text',
                             highlightbackground='surface',activebackground='hover')
            arrow.grid(row=row,column=0,pady=px(1))
            self.arrows.append(arrow)
            for event_name in ('<MouseWheel>','<Button-4>','<Button-5>'):
                arrow.bind(event_name,self.wheel)
        for i in range(5):
            cell=label(parent,'',16,True,gray,width=7,pady=px(3),highlightthickness=1)
            cell.grid(row=i+1,column=0,sticky='ew',pady=px(2))
            cell.bind('<Button-1>',lambda e,offset=i-2:self.move(offset))
            for event_name in ('<MouseWheel>','<Button-4>','<Button-5>'):
                cell.bind(event_name,self.wheel)
            self.cells.append(cell)
        for control in (parent,*self.cells,*self.arrows):
            control.bind('<Button-3>',self.menu)
    def menu(self,event):
        if not self.values:return 'break'
        def select(value):
            if value in self.values:self.move(self.values.index(value)-self.index)
        return size_menu(event,self.values,self.values[self.index],self.format_value,select)
    def show(self,values,selected):
        values=list(values)
        if values==self.values and self.values and self.values[self.index]==selected:return
        self.values=values
        self.index=self.values.index(selected)
        for i,cell in enumerate(self.cells):
            pos=self.index+i-2
            valid=0<=pos<len(self.values)
            text=self.format_value(self.values[pos]) if valid else ''
            state=(valid,text)
            if getattr(cell,'_display',None)==state:continue
            cell._display=state
            active=i==2
            distance='near' if abs(i-2)==1 else 'far'
            appearance.paint(cell,bg='selected' if active else 'size_'+distance if valid else 'surface',
                             fg='selected_text' if active else 'ink_'+distance,
                             highlightbackground='focus' if active else 'surface')
            cell.configure(text=text,
                           font=font(23 if active else 16 if distance=='near' else 14,True),
                           cursor='hand2' if valid else '')
        self.arrows[0].configure(state='normal' if self.index>0 else 'disabled')
        self.arrows[1].configure(state='normal' if self.index<len(self.values)-1 else 'disabled')

    def set_compact(self,enabled):
        if self.compact==enabled:return
        self.compact=enabled
        for cell in (self.cells[0],self.cells[-1]):
            if enabled:cell.grid_remove()
            else:cell.grid()
    def move(self,offset):
        pos=max(0,min(len(self.values)-1,self.index+offset))
        if self.values and pos!=self.index:self.on_select(self.values[pos])
    def wheel(self,event):
        self.move(-1 if event.num==4 or getattr(event,'delta',0)>0 else 1)
        return 'break'
catalog_material=tk.StringVar(value='A4')
catalog_grade=tk.StringVar(value=materials.NO_CLASS)

