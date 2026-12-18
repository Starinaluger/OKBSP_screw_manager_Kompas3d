"""Shared visual language for the desktop catalog and the project manager."""
import tkinter as tk
from functools import lru_cache
from PIL import Image,ImageDraw,ImageTk
from appearance import PROJECT_THEMES,THEME_NAMES, mix_color
from tree_preferences import readable_ink
from popup import PopupMenu

GLYPHS={
 'box':[(12,2,2,7.5,12,13,22,7.5,12,2),(2,7.5,2,17,12,22,22,17,22,7.5),(12,13,12,22),(7,5,17,10)],
 'tree':[(4,3,10,3,10,8,4,8,4,3),(7,8,7,19,13,19),(7,12,13,12),(13,10,20,10,20,14,13,14,13,10),(13,17,20,17,20,21,13,21,13,17)],
 'sliders':[(3,7,9,7),(13,7,21,7),(3,17,14,17),(18,17,21,17),(9,4,13,4,13,10,9,10,9,4),(14,14,18,14,18,20,14,20,14,14)],
 'sheet':[(4,3,15,3,20,8,20,21,4,21,4,3),(15,3,15,8,20,8),(8,11,16,11),(8,15,16,15),(12,11,12,18)],
 'open':[(2,18,2,5,9,5,11,8,19,8,19,11),(2,19,6,11,22,11,18,19,2,19)],
 'refresh':[(3,4,3,11,10,11)],
 'reset':[(9,5,3,11,9,17),(3,11,14,11,17,12,20,15,21,19)],
 'edit':[(4,16,16,4,20,8,8,20,4,20,4,16),(13,7,17,11)],
 'search':[(15,15,21,21)],
 'check':[(4,12,10,18,21,6)],
 'lamp':[(9,18,15,18),(10,21,14,21)],
 'lamp_on':[(9,18,15,18),(10,21,14,21)]
}
S=4
def glyph(name,ink,size):
    n=size*S
    image=Image.new('RGBA',(n,n))
    d=ImageDraw.Draw(image)
    k=n/24
    width=max(3,round(1.7*k))
    for line in GLYPHS[name]:
        d.line([round(x*k) for x in line],fill=ink,width=width,joint='curve')
    if name=='search':d.ellipse([3*k,3*k,17*k,17*k],outline=ink,width=width)
    if name=='refresh':d.arc([3*k,3*k,21*k,21*k],185,503,fill=ink,width=width)
    if name in ('lamp','lamp_on'):
        fill=ink if name=='lamp_on' else None
        d.polygon([(8.2*k,13*k),(15.8*k,13*k),(14.5*k,16.5*k),(9.5*k,16.5*k)],fill=fill)
        d.ellipse([5.5*k,2*k,18.5*k,15*k],outline=ink,fill=fill,width=width)
        if not fill:
            d.rectangle([9.2*k,12.5*k,14.8*k,16*k],fill=(0,0,0,0))
            d.line([9*k,13.5*k,9.5*k,16.5*k],fill=ink,width=width)
            d.line([15*k,13.5*k,14.5*k,16.5*k],fill=ink,width=width)
    return image

def photo(img,master):
    return ImageTk.PhotoImage(img.resize((img.width//S,img.height//S),Image.Resampling.LANCZOS),master=master)

class Kit:
    def __init__(self,w,appearance,px):
        self.w,self.a,self.px=w,appearance,px
        self.icons={}
        self.buttons={}
    @lru_cache(maxsize=240)
    def icon(self,name,ink,size):
        return photo(glyph(name,ink,self.px(size)),self.w)
    def decorate(self,button,name,size=16):
        button._symbol=(name,size)
        self.recolor(button)
    def recolor(self,widget):
        if not hasattr(widget,'_symbol'):return
        name,size=widget._symbol
        img=self.icon(name,widget.cget('fg'),size)
        widget._img=img
        widget.configure(image=img,compound='left')
    def refresh(self):
        for widget in list(self.a.widgets):
            if hasattr(widget,'_symbol') and widget.winfo_exists():self.recolor(widget)
    def setup_tree(self,tree):
        self.tree=tree
        self.pending=None
        self.a.style.layout('Library.Treeview.Item',[('Treeitem.padding',{'sticky':'nswe','children':[
            ('Treeitem.image',{'side':'left','sticky':'w'}),
            ('Treeitem.text',{'side':'left','sticky':'nswe'})]})])
        tree.configure(style='Library.Treeview')
        tree.bind('<ButtonPress-1>',self.press,add='+')
        for seq in ('<<TreeviewOpen>>','<<TreeviewClose>>','<<TreeLabelsChanged>>','<<TreeviewSelect>>','<ButtonRelease-1>'):
            tree.bind(seq,self.schedule,add='+')
    def schedule(self,event=None):
        if self.pending is None:self.pending=self.tree.after_idle(self.render_tree)
    def press(self,event):
        t=self.tree
        key=t.identify_row(event.y)
        if not key or not t.get_children(key):return
        box=t.bbox(key,'#0')
        if not box:return
        depth=0
        ancestor=t.parent(key)
        while ancestor:
            depth+=1
            ancestor=t.parent(ancestor)
        x=event.x-box[0]-depth*self.px(14)
        if 0<=x<=self.px(17):
            t.item(key,open=not t.item(key,'open'))
            t.event_generate('<<TreeLabelsChanged>>')
            self.schedule()
            return 'break'
    @lru_cache(maxsize=256)
    def branch(self,path,expanded,color,connector,height):
        p=self.px
        depth=len(path)
        step=p(14)*S
        gap=p(16)*S if expanded is not None else p(4)*S
        width=depth*step+gap+p(21)*S
        h=height*S
        mid=h//2
        img=Image.new('RGBA',(width,h))
        draw=ImageDraw.Draw(img)
        for i,continues in enumerate(path):
            x=i*step+p(8)*S
            if continues or i==depth-1:
                draw.line((x,0,x,h if continues else mid),fill=connector,width=S)
            if i==depth-1:draw.line((x,mid,depth*step+p(2)*S,mid),fill=connector,width=S)
        x=depth*step
        if expanded is not None:
            center=x+p(8)*S
            r=p(4)*S
            pts=[(center-r,mid-r//2),(center,mid+r//2),(center+r,mid-r//2)] if expanded else [(center-r//2,mid-r),(center+r//2,mid),(center-r//2,mid+r)]
            draw.line(pts,fill=color,width=5,joint='curve')
        icon=glyph('tree' if expanded is not None else 'box',color,p(16))
        img.alpha_composite(icon,(x+gap,mid-icon.height//2))
        return photo(img,self.w)
    def render_tree(self):
        self.pending=None
        t=self.tree
        a=self.a
        c=a.colors
        height=int(a.style.lookup('Library.Treeview','rowheight'))
        images={}
        def visit(parent,path):
            children=t.get_children(parent)
            for i,key in enumerate(children):
                opened=bool(t.item(key,'open')) if t.get_children(key) else None
                color=c['accent']
                for tag in t.item(key,'tags'):
                    if tag.startswith('row_'):color=readable_ink('#'+tag[4:])
                connector=mix_color(c['surface'],c['accent'],.48)
                chain=path+(i<len(children)-1,) if parent else ()
                img=self.branch(chain,opened,color,connector,height)
                images[key]=img
                if self.icons.get(key) is not img or not t.item(key,'image'):t.item(key,image=img)
                if opened is not None:visit(key,chain)
        visit('',())
        self.icons=images
    @lru_cache(maxsize=96)
    def sample(self,bg,accent,edge):
        n=self.px(22)*S
        tile=Image.new('RGBA',(n,n),bg)
        draw=ImageDraw.Draw(tile)
        draw.polygon([(n*.72,0),(n,0),(n,n),(n*.28,n)],fill=accent)
        mask=Image.new('L',(n,n))
        ImageDraw.Draw(mask).rounded_rectangle((0,0,n-1,n-1),radius=n//5,fill=255)
        tile.putalpha(mask)
        draw.rounded_rectangle((1,1,n-2,n-2),radius=n//5,outline=edge,width=S)
        return photo(tile,self.w)
    def themes(self,anchor,choose):
        a,c,p=self.a,self.a.colors,self.px
        pop=tk.Toplevel(self.w,bg=c['line'])
        pop.withdraw()
        pop.overrideredirect(True)
        pop.transient(self.w)
        if self.w.attributes('-topmost'):pop.attributes('-topmost',True)
        box=tk.Frame(pop,bg=c['surface'],padx=p(9),pady=p(8))
        box.pack(padx=1,pady=1)
        def select(key):
            pop.destroy()
            choose(key)
        for i,mode in enumerate(('light','dark')):
            col=tk.Frame(box,bg=c['surface'])
            col.grid(row=0,column=i,padx=p(4))
            tk.Label(col,text=('Светлые','Тёмные')[i],bg=c['surface'],fg=c['muted'],font=a.font(-p(12),True),anchor='w').pack(fill='x',pady=p(4))
            for key,title in PROJECT_THEMES.items():
                if not key.startswith(mode):continue
                scheme=a.palette(key)
                active=key==a.palette_id()
                img=self.sample(scheme['window'],scheme['accent'],scheme['line'])
                btn=tk.Button(col,text='  '+title+('   ✓' if active else ''),image=img,compound='left',anchor='w',
                              width=p(144),height=p(31),relief='flat',bd=0,highlightthickness=0,padx=p(9),pady=p(2),
                              bg=c['selected' if active else 'subtle'],fg=c['text'],activebackground=c['hover'],activeforeground=c['text'],
                              cursor='hand2',font=a.font(-p(13),active),command=lambda k=key:select(k))
                btn._img=img
                btn.pack(pady=p(2))
        def legacy():
            pop.destroy()
            menu=PopupMenu(anchor,c)
            for key,title in THEME_NAMES.items():
                if key not in PROJECT_THEMES:menu.add_command(title,lambda k=key:choose(k),swatch=a.palette(key)['accent'])
            menu.tk_popup(anchor.winfo_rootx(),anchor.winfo_rooty()+anchor.winfo_height())
        for i,(name,fn) in enumerate([('Как в Windows',lambda:select('system')),('Прежние темы  ›',legacy)]):
            tk.Button(box,text=name,command=fn,bg=c['surface'],fg=c['muted'],activebackground=c['hover'],activeforeground=c['text'],
                      bd=0,highlightthickness=0,anchor='w',font=a.font(-p(12)),cursor='hand2').grid(row=1,column=i,sticky='ew',padx=p(6),pady=(p(7),0))
        pop.update_idletasks()
        x=anchor.winfo_rootx()+anchor.winfo_width()+p(36)-pop.winfo_reqwidth()
        y=anchor.winfo_rooty()+anchor.winfo_height()+p(6)
        import local_settings
        l,t,r,b=local_settings.current_monitor(anchor)['Work']
        x=max(l,min(x,r-pop.winfo_reqwidth()))
        y=max(t,min(y,b-pop.winfo_reqheight()))
        pop.geometry(f'+{max(0,x)}+{max(0,y)}')
        pop.deiconify()
        if x<0 or y<0:
            import win32gui,win32con
            win32gui.SetWindowPos(win32gui.GetParent(pop.winfo_id()),0,x,y,0,0,win32con.SWP_NOSIZE|win32con.SWP_NOZORDER)
        pop.lift()
        pop.grab_set()
        pop.focus_set()
        pop.bind('<Escape>',lambda e:pop.destroy())
        pop.bind('<ButtonPress>',lambda e:pop.destroy() if e.widget==pop else None)
        pop.bind('<FocusOut>',lambda e:pop.after_idle(lambda:pop.destroy() if pop.winfo_exists() and not pop.focus_displayof() else None))
        return pop
