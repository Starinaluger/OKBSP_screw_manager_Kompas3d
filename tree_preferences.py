"""Local presentation settings keyed by the tree's permanent item IDs."""
import json
import local_settings
import re
import uuid
import tkinter as tk
from tkinter import colorchooser, simpledialog
from popup import PopupMenu

PRESETS = {
    'Бирюзовый': ('#c8eee5','#244841'),
    'Синий': ('#d4e6fb','#2d435f'),
    'Фиолетовый': ('#e9ddf7','#473859'),
    'Янтарный': ('#f8e3b2','#594727'),
    'Красный': ('#f8dbd9','#593535'),
}
HEX_COLOR = re.compile(r'^#[a-fA-F0-9]{6}$')

SWATCH_FILE=local_settings.PROFILE/'Палитра.json'
DEFAULT_SWATCHES=['#326561','#355475','#62517b','#865775','#844747','#805537','#59683a','#475363']

def swatches():
    values=local_settings.read(SWATCH_FILE)
    if isinstance(values,list) and len(values)==8 and all(isinstance(v,str) and HEX_COLOR.fullmatch(v) for v in values):
        return values
    return DEFAULT_SWATCHES.copy()

def readable_ink(color):
    channels=[n/255 for n in bytes.fromhex(color[1:])]
    linear=[n/12.92 if n<=.04045 else ((n+.055)/1.055)**2.4 for n in channels]
    light=sum(x*y for x,y in zip(linear,(.2126,.7152,.0722)))
    return '#000000' if light>.179 else '#ffffff'

class TreePreferences:
    def __init__(self, tree, path, appearance, report, drag_threshold=5):
        self.tree=tree
        self.path=path
        self.appearance=appearance
        self.report=report
        self.drag_threshold=drag_threshold
        self.labels={}
        self.colors={}
        self.orders={}
        self.favorites=set()
        try:
            data=json.loads(path.read_text(encoding='utf8'))
            if isinstance(data,dict):
                self.labels={k:v for k,v in data.get('labels',{}).items() if isinstance(v,str) and v}
                self.colors={k:v for k,v in data.get('colors',{}).items()
                             if isinstance(v,str) and (v in PRESETS or HEX_COLOR.fullmatch(v))}
                self.orders={k:list(dict.fromkeys(x for x in v if isinstance(x,str)))
                             for k,v in data.get('orders',{}).items() if isinstance(v,list)}
                self.favorites={k for k in data.get('favorites',[]) if isinstance(k,str)}
        except (OSError,ValueError,TypeError,AttributeError):
            pass
        self.base_labels={}
        self.catalog_orders={}
        self.branch_state={}
        self.drag=None
        self.target=None
        self.external=None
        self.external_enabled=None
        self.add_commands=None
        self.star_labels={}
        self.star_refresh_pending=False
        self.menu=None
        for sequence,callback in (('<ButtonPress-1>',self.press),('<B1-Motion>',self.motion),
                                  ('<ButtonRelease-1>',self.release),('<Button-3>',self.context),
                                  ('<Shift-F10>',self.keyboard_menu)):
            tree.bind(sequence,callback,add='+')
        for sequence in ('<Configure>','<<TreeviewSelect>>','<<TreeviewOpen>>',
                         '<<TreeviewClose>>','<<TreeViewportChanged>>'):
            tree.bind(sequence,lambda event:self.refresh_stars_later(),add='+')

    def save(self):
        data=dict(labels=self.labels,colors=self.colors,orders=self.orders,favorites=sorted(self.favorites))
        tmp=self.path.with_name('.tree-'+uuid.uuid4().hex+'.tmp')
        try:
            tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
            tmp.replace(self.path)
        except OSError:
            self.report('Изменения дерева сохранены только в этом сеансе','error')
        finally:
            try:tmp.unlink(missing_ok=True)
            except OSError:pass

    def ordered(self,parent,children):
        ranks={key:index for index,key in enumerate(self.orders.get(parent,()))}
        return sorted(children,key=lambda x:ranks.get(x,len(ranks)))

    def remember_branches(self,parent=''):
        for item in self.tree.get_children(parent):
            if self.tree.get_children(item):
                self.branch_state[item]=self.tree.item(item,'open')
                self.remember_branches(item)

    def restore_branches(self):
        for item,opened in self.branch_state.items():
            if self.tree.exists(item):
                self.tree.item(item,open=opened)
        self.refresh_stars_later()

    def apply(self,full_tree=False):
        self.tree.tag_configure('drop_target',background=self.appearance.colors['hover'])
        def style_children(parent):
            children=self.tree.get_children(parent)
            if full_tree:self.catalog_orders[parent]=list(children)
            ordered=self.ordered(parent,children)
            if tuple(ordered)!=tuple(children):self.tree.set_children(parent,*ordered)
            for item in ordered:
                self.base_labels[item]=self.tree.item(item,'text')
                self.render(item)
                style_children(item)
        style_children('')

    def row_color(self,item):
        while item:
            color=self.colors.get(item)
            if color:return PRESETS[color][self.appearance.mode=='dark'] if color in PRESETS else color
            if not getattr(self,'inherit_colors',False):break
            item=self.tree.parent(item)
        return None

    def render(self,item):
        color=self.row_color(item)
        tags=('section',) if self.tree.get_children(item) else ()
        if color:
            if color in PRESETS:color=PRESETS[color][self.appearance.mode=='dark']
            name='row_'+color[1:]
            self.tree.tag_configure(name,background=color,foreground=readable_ink(color))
            tags+=name,
        self.tree.item(item,text=self.labels.get(item,self.base_labels[item])+('  ·  в плане' if item in getattr(self,'planned',()) else ''),
                       values=('★' if item in self.favorites else '☆',),tags=tags)
        self.refresh_stars_later()

    def refresh_stars_later(self):
        if (self.favorites or self.star_labels) and not self.star_refresh_pending:
            self.star_refresh_pending=True
            self.tree.after_idle(self.refresh_stars)

    def refresh_stars(self):
        self.star_refresh_pending=False
        palette=self.appearance.colors
        for item,widget in list(self.star_labels.items()):
            if item not in self.favorites or not self.tree.exists(item):
                widget.destroy()
                del self.star_labels[item]
        selection=set(self.tree.selection())
        for item in self.favorites:
            if not self.tree.exists(item):continue
            box=self.tree.bbox(item,'favorite')
            widget=self.star_labels.get(item)
            if not box:
                if widget:widget.place_forget()
                continue
            x,y,width,height=box
            if x+width<0 or x>=self.tree.winfo_width():
                if widget:widget.place_forget()
                continue
            if widget is None:
                widget=tk.Label(self.tree,text='★',cursor='hand2',bd=0,padx=0,pady=0,
                                font=('Segoe UI Symbol',12))
                widget.bind('<Button-1>',lambda event,key=item:self.toggle_favorite(key))
                widget.bind('<Button-3>',lambda event,key=item:self.open_menu(key,event.x_root,event.y_root))
                self.star_labels[item]=widget
            color=self.row_color(item) or palette['surface']
            if color in PRESETS:color=PRESETS[color][self.appearance.mode=='dark']
            if item in selection:color=palette['selected']
            gold='#94610a' if readable_ink(color)=='#000000' else '#efbe57'
            if getattr(widget,'_ink',None)!=(color,gold):
                widget.configure(bg=color,fg=gold)
                widget._ink=(color,gold)
            if getattr(widget,'_bounds',None)!=box or not widget.winfo_manager():
                widget.place(x=x,y=y,width=width,height=height)
                widget._bounds=box

    def refresh_colors(self):
        self.tree.tag_configure('drop_target',background=self.appearance.colors['hover'])
        for item in self.base_labels:
            if self.tree.exists(item):self.render(item)

    def toggle_favorite(self,item):
        self.favorites.symmetric_difference_update((item,))
        self.render(item)
        self.save()
        self.tree.event_generate('<<FavoritesChanged>>',when='tail')

    def rename(self,item):
        current=self.labels.get(item,self.base_labels[item])
        value=simpledialog.askstring('Переименовать','Подпись позиции в каталоге',initialvalue=current,
                                     parent=self.tree.winfo_toplevel())
        if value is None:return
        value=' '.join(value.split())
        if value and value!=self.base_labels[item]:self.labels[item]=value
        else:self.labels.pop(item,None)
        self.render(item)
        self.tree.event_generate('<<TreeLabelsChanged>>')
        self.save()

    def change_color(self,item,color=None):
        if color:self.colors[item]=color
        else:self.colors.pop(item,None)
        self.refresh_colors()
        self.save()
        self.tree.event_generate('<<TreeLabelsChanged>>')

    def custom_color(self,item):
        initial=self.colors.get(item,self.appearance.colors['surface'])
        if initial in PRESETS:initial=PRESETS[initial][self.appearance.mode=='dark']
        _,color=colorchooser.askcolor(color=initial,title='Цвет позиции',parent=self.tree.winfo_toplevel())
        if color:self.change_color(item,color)

    def context(self,event):
        item=self.tree.identify_row(event.y)
        self.open_menu(item,event.x_root,event.y_root)
        return 'break'

    def keyboard_menu(self,event):
        item=self.tree.focus()
        if item:
            x,y,_,height=self.tree.bbox(item) or (0,0,0,0)
            self.open_menu(item,self.tree.winfo_rootx()+x+12,self.tree.winfo_rooty()+y+height)
        return 'break'

    def open_menu(self,item,x,y):
        if self.menu:self.menu.close()
        menu=self.menu=PopupMenu(self.tree,self.appearance.colors)
        submenu=PopupMenu(self.tree,self.appearance.colors)
        if self.add_commands:
            self.add_commands(menu,item)
        if not item:
            if menu.index('end') is not None:
                menu.tk_popup(x,y)
            return
        if menu.index('end') is not None:
            menu.add_separator()
        menu.add_command(label='Переименовать…',command=lambda:self.rename(item))
        if item in self.labels:
            menu.add_command(label='Вернуть исходное название',command=lambda:self.restore_name(item))
        menu.add_cascade(label='Цвет',menu=submenu)
        submenu.add_command(label='Без цвета',command=lambda:self.change_color(item))
        for label in PRESETS:
            submenu.add_command(label=label,command=lambda color=label:self.change_color(item,color),swatch=PRESETS[label][self.appearance.mode=='dark'])
        palette=PopupMenu(self.tree,self.appearance.colors)
        submenu.add_cascade('Палитра',palette)
        for value in swatches():
            palette.add_command(value,lambda color=value:self.change_color(item,color),swatch=value)
        submenu.add_separator()
        submenu.add_command(label='Другой цвет…',command=lambda:self.custom_color(item))
        menu.tk_popup(x,y)

    def restore_name(self,item):
        self.labels.pop(item,None)
        self.render(item)
        self.tree.event_generate('<<TreeLabelsChanged>>')
        self.save()

    def press(self,event):
        self.finish_drag()
        item=self.tree.identify_row(event.y)
        if not item:return
        if self.tree.identify_column(event.x)=='#1':
            self.toggle_favorite(item)
            return 'break'
        if 'indicator' in self.tree.identify_element(event.x,event.y).casefold():
            if self.tree.get_children(item):
                self.tree.item(item,open=not self.tree.item(item,'open'))
                self.refresh_stars_later()
                self.tree.event_generate('<<TreeLabelsChanged>>')
            return 'break'
        self.drag=(item,event.x,event.y)
        if self.external_enabled and self.external_enabled(item):
            self.external.start(item,event)

    def outside(self,x,y):
        return not (0<=x<self.tree.winfo_width() and 0<=y<self.tree.winfo_height())

    def motion(self,event):
        if self.drag is None:return
        source,x,y=self.drag
        if max(abs(event.x-x),abs(event.y-y))<self.drag_threshold and self.target is None:return
        outside=self.outside(event.x,event.y)
        if self.external is not None:self.external.motion((event.x_root,event.y_root))
        target='' if outside else self.tree.identify_row(event.y)
        if self.target and self.tree.exists(self.target):self.render(self.target)
        self.target=None
        if (target and target!=source and self.tree.exists(source) and
                self.tree.parent(source)==self.tree.parent(target)):
            self.target=target
            tags=self.tree.item(target,'tags')
            self.tree.item(target,tags=(*tags,'drop_target'))
        external=outside and self.external_enabled and self.external_enabled(source)
        self.tree.configure(cursor='fleur' if self.target or external else '')
        return 'break'

    def finish_drag(self):
        target=self.target
        self.drag=self.target=None
        if self.external is not None:self.external.stop()
        if target and self.tree.exists(target):
            self.render(target)
        self.tree.configure(cursor='')

    def release(self,event):
        drag,target=self.drag,self.target
        handled=self.external and self.external.release((event.x_root,event.y_root))
        self.finish_drag()
        if handled:return 'break'
        if not drag:return
        source,x,y=drag
        if not self.tree.exists(source):return
        if self.outside(event.x,event.y):return
        if not target or not self.tree.exists(target):return
        bounds=self.tree.bbox(target)
        if not bounds or self.tree.identify_row(event.y)!=target:return
        self.move(source,target,event.y>=bounds[1]+bounds[3]/2)
        return 'break'

    def move(self,source,target,after=False):
        parent=self.tree.parent(source)
        if source==target or self.tree.parent(target)!=parent:return
        visible=list(self.tree.get_children(parent))
        reordered=[item for item in visible if item!=source]
        reordered.insert(reordered.index(target)+int(after),source)
        if reordered==visible:return
        catalog=self.catalog_orders.get(parent,[])
        all_items=self.ordered(parent,list(dict.fromkeys(catalog+visible)))
        seq=iter(reordered)
        visible_set=set(visible)
        self.orders[parent]=[next(seq) if item in visible_set else item for item in all_items]
        for index,item in enumerate(reordered):self.tree.move(item,parent,index)
        self.save()
