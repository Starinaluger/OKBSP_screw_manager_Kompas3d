"""Material navigation with workstation-local favorites and lazy folder expansion."""
import tkinter as tk
from tkinter import ttk,messagebox
import local_settings
from materials import material_search_text, matches_material
from search_focus import wire_search
from tree_scroll import visible_row_y, restore_row_y


class MaterialTree:
    def __init__(self, ui, left, show):
        self.ui = ui
        self.show = show
        self.px = px = ui['px']
        self.rows = {}
        self.expanded = set()
        self.drag_origin = None
        self.external = None
        self.job = None
        self.path = local_settings.PROFILE / ('Материалы-избранное-' + ui['library_id'] + '.json')
        self.favorites = set(local_settings.read(self.path, []))
        self.only = False
        self.query = tk.StringVar()
        frame, button = ui['frame'], ui['button']
        search = frame(left)
        search.pack(fill='x', padx=px(10), pady=(px(10),px(6)))
        button(search,'×',lambda:self.query.set('')).pack(side='right',padx=(px(4),0))
        self.entry = ttk.Entry(search,textvariable=self.query,width=12,font=ui['font'](13),style='Search.TEntry')
        self.entry.pack(fill='both',expand=True)
        self.mag = ui['label'](search,'',12)
        self.mag.place(in_=self.entry,x=px(7),rely=.5,anchor='w')
        wire_search(self.entry,self.mag)
        self.query.trace_add('write',self.schedule)
        modes = frame(left)
        modes.pack(fill='x',padx=px(10),pady=(0,px(7)))
        self.mode_buttons = []
        for i, caption in enumerate(('Каталог','★ Избранное')):
            modes.columnconfigure(i,weight=1,uniform='mode')
            b = button(modes,caption,lambda value=i:self.mode(bool(value)))
            b.grid(row=0,column=i,sticky='ew')
            self.mode_buttons.append(b)
        self.tree = ttk.Treeview(left,show='tree',columns=('star',),selectmode='browse',style='Library.Treeview')
        self.tree.column('#0',width=px(240),minwidth=px(110))
        self.tree.column('star',width=px(28),stretch=False,anchor='center')
        self.highlighted=None
        self.marker=tk.Frame(self.tree,bd=0,highlightthickness=0,takefocus=False)
        self.tree.bind('<ButtonPress-1>',self.press)
        self.tree.bind('<Escape>',self.cancel_drag)
        self.tree.bind('<Unmap>',self.cancel_drag)
        self.tree.bind('<B1-Motion>',self.drag)
        self.tree.bind('<ButtonRelease-1>',self.drop)
        self.tree.bind('<space>',lambda e:self.toggle(self.tree.focus()))
        self.tree.bind('<Right>',lambda e:self.expand(True))
        self.tree.bind('<Left>',lambda e:self.expand(False))
        self.tree.bind('<Double-1>',self.double_click)
        self.tree.bind('<<TreeviewSelect>>',self.selected)
        self.refresh_style()

    def refresh_style(self):
        palette=self.ui['appearance'].colors
        self.mag.image=self.ui['kit'].icon('search',palette['muted'],self.px(15))
        self.mag.configure(image=self.mag.image)
        for i,b in enumerate(self.mode_buttons):
            self.ui['button_style'](b,'selected' if i==self.only else 'normal')
        self.tree.tag_configure('folder',font=self.ui['font'](13,True,'tree'))
        self.tree.tag_configure('starred',foreground='#efbe57' if self.ui['appearance'].mode=='dark' else '#905900')
        if self.rows:self.render()

    def load(self,rows,key):
        self.rows=rows
        self.children={}
        self.index={}
        for uid,row in rows.items():
            self.children.setdefault(row['parent'],[]).append(uid)
            self.index[uid]=self.normalize(material_search_text(row,row.get('comment','')[:500]))
        if key in rows:
            self.only=False
            self.query.set('')
            self.refresh_style()
        self.render(key)

    @staticmethod
    def normalize(text):
        return text.casefold().replace('ё','е').replace('х','x')

    def schedule(self,*args):
        if self.job:self.tree.after_cancel(self.job)
        self.job=self.tree.after(120,self.render)

    def mode(self,value):
        self.only=value
        self.refresh_style()

    def selected(self,event):
        if self.tree.selection():
            self.show(self.tree.selection()[0])

    def toggle(self,key):
        if key in self.rows:
            updated=self.favorites.symmetric_difference({key})
            try:local_settings.write(self.path,sorted(updated))
            except OSError as exc:
                messagebox.showwarning('Избранное',str(exc),parent=self.tree)
                return 'break'
            self.favorites=updated
            self.render()
        return 'break'

    def expand(self,state):
        key=self.tree.focus()
        if key in self.children:
            self.set_open(key,state)
        return 'break'

    def set_open(self,key,state):
        if state:
            self.opened.add(key); self.expanded.add(key)
        else:
            self.opened.discard(key); self.expanded.discard(key)
        self.render(key,True)

    def double_click(self,event):
        key=self.tree.identify_row(event.y)
        if key in self.children:
            self.set_open(key,key not in self.opened)
            return 'break'

    def press(self,event):
        self.cancel_drag()
        t=self.tree
        key=t.identify_row(event.y)
        if not key:return
        if t.identify_column(event.x)=='#1':return self.toggle(key)
        if key in self.children and event.x<=self.px(18+14*self.depth[key]):
            self.set_open(key,key not in self.opened)
            return 'break'
        if t.selection()==(key,):self.show(key)
        if self.external is not None and 'density' in self.rows[key]:
            self.external.start(key,event)
        if not self.only and not self.query.get().strip():
            self.drag_origin=(key,event.x,event.y)
            self.dragging=False

    def destination(self,source,x,y):
        tree=self.tree
        if not (0<=x<tree.winfo_width() and 0<=y<tree.winfo_height()):
            return None
        target=tree.identify_row(y)
        bounds=tree.bbox(target) if target else ()
        if not bounds or target==source:
            return None
        _,top,_,height=bounds
        relative=y-top
        inside='density' not in self.rows[target] and height//4<relative<3*height//4
        parent=target if inside else self.rows[target]['parent']
        ancestor=parent
        while ancestor:
            if ancestor==source:
                return None
            ancestor=self.rows[ancestor]['parent']
        if inside:
            return target,parent,None,'inside'
        if relative<height//2:
            return target,parent,target,'above'
        return target,parent,tree.next(target) or None,'below'

    def clear_marker(self):
        self.marker.place_forget()
        tree=self.tree
        if self.highlighted and tree.exists(self.highlighted):
            tags=tree.item(self.highlighted,'tags')
            tree.item(self.highlighted,tags=tuple(tag for tag in tags if tag!='drop_folder'))
        self.highlighted=None

    def draw_marker(self,destination):
        self.clear_marker()
        if not destination:return
        target,_,_,side=destination
        tree=self.tree
        x=self.px(4+14*self.depth[target])
        _,y,_,height=tree.bbox(target)
        width=max(1,tree.winfo_width()-x-self.px(4))
        accent=self.ui['appearance'].colors['accent']
        thickness=max(2,self.px(2))
        if side=='inside':
            tree.tag_configure('drop_folder',background=self.ui['appearance'].colors['selected'])
            tree.item(target,tags=(*tree.item(target,'tags'),'drop_folder'))
            self.highlighted=target
            self.marker.configure(highlightthickness=thickness,highlightbackground=accent,
                                  bg=self.ui['appearance'].colors['selected'])
            self.marker.place(x=x,y=y+1,width=thickness*2,height=max(1,height-2))
        else:
            if side=='below':
                last=target
                while tree.item(last,'open') and tree.get_children(last):
                    last=tree.get_children(last)[-1]
                box=tree.bbox(last)
                y=box[1]+box[3] if box else tree.winfo_height()-2
            y=max(1,min(y-thickness//2,tree.winfo_height()-thickness-1))
            self.marker.configure(highlightthickness=0,bg=accent)
            self.marker.place(x=x,y=y,width=width,height=thickness)
        self.marker.lift()

    def cancel_drag(self,event=None):
        self.drag_origin=None
        self.dragging=False
        if self.external is not None:self.external.stop()
        self.clear_marker()
        self.tree.configure(cursor='')

    def drag(self,event):
        if not self.drag_origin:return
        source,x,y=self.drag_origin
        if abs(x-event.x)+abs(y-event.y)>=self.px(8):
            self.dragging=True
        if self.dragging:
            destination=self.destination(source,event.x,event.y)
            self.draw_marker(destination)
            leaving=(self.external is not None and self.external.origin is not None
                     and self.external.outside((event.x_root,event.y_root)))
            peer=getattr(self.external,'peer',None) if leaving else None
            # Над менеджером проекта курсор показывает, примут ли материал.
            cursor=getattr(peer,'cursor',None) or ('fleur' if destination or leaving else 'no')
            self.tree.configure(cursor=cursor)
            return 'break'

    def drop(self,event):
        origin=self.drag_origin
        dragging=self.dragging if origin else False
        # Сброс за пределами дерева: материал назначается детали в КОМПАСе.
        handled=self.external is not None and self.external.release((event.x_root,event.y_root))
        self.cancel_drag()
        if handled:return 'break'
        if not dragging:return
        source=origin[0]
        dest=self.destination(source,event.x,event.y)
        if dest:
            _,parent,before,_=dest
            self.move(source,parent,before)
        return 'break'

    def render(self,key=None,keep=False):
        self.cancel_drag()
        if self.job:self.tree.after_cancel(self.job)
        self.job=None
        t=self.tree
        previous=next(iter(t.selection()),None)
        pos=t.yview()[0]
        words=self.normalize(self.query.get()).split()
        filtered=bool(words or self.only)
        signature=(tuple(words),self.only)
        prior=getattr(self,'signature',None)
        clearing=bool(prior and prior[0] and not words and previous in self.rows)
        anchor=visible_row_y(t,previous) if clearing else None
        if signature!=prior:
            self.signature=signature
            self.opened=set() if filtered else self.expanded
            self.manual=False
            if clearing:
                selected=self.rows[previous]
                folder=previous if 'density' not in selected else selected['parent']
                while folder:
                    self.opened.add(folder)
                    folder=self.rows[folder]['parent']
        if keep:self.manual=True
        visible=None
        if filtered:
            visible=set()
            for uid in (self.favorites if self.only else self.rows):
                if uid not in self.rows or not matches_material(self.index[uid],words):continue
                parent=uid
                while parent and parent not in visible:
                    visible.add(parent)
                    parent=self.rows[parent]['parent']
                    if parent and not self.manual:self.opened.add(parent)
        target=key or previous
        if key in self.rows:
            parent=self.rows[key]['parent']
            while parent:
                self.opened.add(parent)
                parent=self.rows[parent]['parent']
        t.delete(*t.get_children())
        self.depth={}
        self.images={}
        colors=self.ui['appearance'].colors
        height=int(self.ui['style'].lookup('Library.Treeview','rowheight'))
        def add(parent,path):
            children=self.children.get(parent,[])
            if visible is not None:children=[x for x in children if x in visible]
            for i,uid in enumerate(children):
                row=self.rows[uid]
                folder='density' not in row
                opened=uid in self.opened if folder else None
                chain=path+(i<len(children)-1,) if parent else ()
                self.depth[uid]=len(chain)
                image=self.ui['kit'].branch(chain,opened,colors['accent'],colors['line'],height)
                self.images[uid]=image
                tags=['folder'] if folder else []
                if uid in self.favorites:tags.append('starred')
                t.insert(parent,'end',iid=uid,image=image,text=row['name'],tags=tags,
                         values=('★' if uid in self.favorites else '☆',),open=bool(opened))
                if opened:add(uid,chain)
        add('',())
        if target not in self.depth:
            target=next((k for k in self.depth if filtered and 'density' in self.rows[k]),next(iter(self.depth),None))
        if target:
            t.selection_set(target)
            t.focus(target)
            if clearing and target==previous:restore_row_y(t,target,anchor)
            elif keep or target==previous:t.yview_moveto(pos)
            else:t.see(target)
        self.show(target)
