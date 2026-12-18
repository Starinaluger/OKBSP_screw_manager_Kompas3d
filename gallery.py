"""Theme-aware previews and Windows button contours."""
import ctypes
import sys
import tkinter as tk
from tkinter import ttk

def round_controls(root,px):
    if sys.platform!='win32':return
    make=ctypes.windll.gdi32.CreateRoundRectRgn
    make.argtypes=[ctypes.c_int]*6
    make.restype=ctypes.c_void_p
    apply=ctypes.windll.user32.SetWindowRgn
    apply.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.c_int]
    free=ctypes.windll.gdi32.DeleteObject
    free.argtypes=[ctypes.c_void_p]
    def shape(event):
        widget=event.widget
        if getattr(widget,"_square",False):return
        width,height=event.width,event.height
        if width<4 or height<4 or getattr(widget,'_rounded',None)==(width,height):return
        diameter=min(width,height,px(10))
        edge=getattr(widget,'_tab_edge',None)
        if edge:
            # One continuous tab outline. Extend the lower corners and the inner seam past the widget.
            d=px(14) if edge=='outer' else px(11)
            region=make(-d if edge=='right' else 0,0,width+1+(d if edge=='left' else 0),height+d,d,d)
        else:
            region=make(0,0,width+1,height+1,diameter,diameter)
        if region:
            if apply(widget.winfo_id(),region,1):widget._rounded=(width,height)
            else:free(region)
    for cls in ('Button','TButton'):
        root.bind_class(cls,'<Configure>',shape,add='+')

    return shape

class FolderGallery(tk.Frame):
    def __init__(self,parent,px,font,colors,render,select,detail,edit_detail):
        super().__init__(parent,bd=0)
        self.px,self.font,self.colors=px,font,colors
        self.detail=detail
        self.edit_detail=edit_detail
        self.render,self.select=render,select
        self.heading=tk.Label(self,anchor='w',font=font(19,True,'heading'))
        self.heading.pack(fill='x',padx=px(16),pady=px(10))
        self.view=tk.Canvas(self,bd=0,highlightthickness=0,width=1,height=1)
        self.bar=ttk.Scrollbar(self,orient='vertical',command=self.view.yview)
        self.view.configure(yscrollcommand=self.position,yscrollincrement=1)
        self.view.pack(side='left',expand=True,fill='both',padx=(px(12),px(6)),pady=(0,px(10)))
        self.view.bind('<Configure>',self.schedule)
        self.view.bind('<MouseWheel>',self.scroll)
        self.rows=[]
        self.tiles={}
        self.job=None
        self.pitch=px(154)
        self.bind('<Map>',self.schedule)
        self.bind('<Unmap>',lambda e:self.clear())
    def clear(self):
        for frame in self.tiles.values():frame.destroy()
        self.tiles.clear()
        self.view.delete('all')
    def populate(self,caption,rows,reset=True):
        self.clear()
        self.rows=rows
        self.configure(bg=self.colors['surface'])
        self.heading.configure(text=caption,bg=self.colors['surface'],fg=self.colors['text'])
        self.view.configure(bg=self.colors['surface'])
        if reset:self.view.yview_moveto(0)
        self.schedule()
    def scroll(self,e):
        self.view.yview_scroll(-max(1,abs(e.delta)//120)*self.px(48) if e.delta>0 else max(1,abs(e.delta)//120)*self.px(48),'units')
        return 'break'
    def position(self,a,b):
        self.bar.set(a,b)
        self.schedule()
    def schedule(self,event=None):
        if self.job is None:self.job=self.after_idle(self.layout)
    def layout(self):
        self.job=None
        if not self.winfo_ismapped():return
        v=self.view
        width,height=v.winfo_width(),v.winfo_height()
        if width<20 or height<20:return
        count=max(1,round(height/self.px(154)))
        pitch=max(self.px(125),min(self.px(180),(height+self.px(8))//count))
        if self.pitch!=pitch:
            self.clear()
            self.pitch=pitch
        total=max(0,len(self.rows)*self.pitch-self.px(8))
        if total>height and not self.bar.winfo_manager():self.bar.pack(side='right',fill='y',pady=(0,self.px(10)))
        elif total<=height and self.bar.winfo_manager():self.bar.pack_forget()
        size=(width,total)
        if getattr(self,'bounds',None)!=size:
            self.bounds=size
            v.configure(scrollregion=(0,0,width,total))
        top=max(0,int(v.canvasy(0)))
        visible=range(top//self.pitch,min(len(self.rows),(top+height-1)//self.pitch+1))
        for i in list(self.tiles):
            if i not in visible:
                self.tiles.pop(i).destroy()
                v.delete('row'+str(i))
        for i in visible:
            if i not in self.tiles:self.card(i,width)
            elif self.tiles[i].winfo_width()!=width:v.itemconfigure('row'+str(i),width=width)
    def card(self,i,width):
        key,title=self.rows[i]
        p,c=self.px,self.colors
        tile=self.tiles[i]=tk.Frame(self.view,bg=c['drawing'],highlightthickness=1,highlightbackground=c['line'])
        self.view.create_window(0,i*self.pitch,anchor='nw',window=tile,width=width,height=self.pitch-p(9),tags=('row'+str(i),))
        detail=self.detail(key)
        bar=tk.Frame(tile,bg=c['header'])
        bar.pack(side='bottom',fill='x')
        caption=tk.Label(bar,text=title,bg=c['header'],fg=c['text'],font=self.font(13,True),pady=p(4),bd=0)
        caption.pack(side='left',padx=p(10)) if detail else caption.pack()
        info=tk.Label(bar,text=detail,bg=c['header'],fg=c['muted'],font=self.font(12),bd=0,wraplength=p(230),justify='right')
        if detail:info.pack(side='right',padx=p(10))
        picture=tk.Canvas(tile,bg=c['drawing'],bd=0,highlightthickness=0,width=1,height=1)
        picture.thumbnail=True
        picture.pack(fill='both',expand=True)
        def hover(on):
            tile.configure(highlightbackground=c['accent' if on else 'line'])
            caption.configure(bg=c['selected' if on else 'header'],fg=c['selected_text' if on else 'text'])
            bar.configure(bg=caption['bg'])
            info.configure(bg=caption['bg'],fg=c['selected_text' if on else 'muted'])
        for widget in (tile,bar,caption,info,picture):
            widget.configure(cursor='hand2')
            widget.bind('<Button-1>',lambda e:self.select(key))
            widget.bind('<MouseWheel>',self.scroll)
            widget.bind('<Enter>',lambda e:hover(True))
            widget.bind('<Leave>',lambda e:hover(False))
        if detail:
            pending=None
            def defer(event):
                nonlocal pending
                if pending:self.after_cancel(pending)
                pending=self.after(510,lambda:self.select(key) if info.winfo_exists() and info.winfo_ismapped() else None)
            def edit(event):
                nonlocal pending
                if pending:self.after_cancel(pending)
                pending=None
                self.edit_detail(key)
                return 'break'
            info.bind('<Button-1>',defer)
            info.bind('<Double-Button-1>',edit)
        def ready(event):
            if event.width>10 and not getattr(picture,'started',False):
                picture.started=True
                self.render(picture,key)
        picture.bind('<Configure>',ready)
