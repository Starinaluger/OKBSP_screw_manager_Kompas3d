"""Theme-aware context menus with keyboard navigation and hover submenus."""
import tkinter as tk


class PopupMenu:
    def __init__(self,parent,colors,owner=None):
        self.parent=parent
        self.colors=colors
        self.owner=owner
        self.swatches={}
        self.entries=[]
        self.labels=[]
        self.popup=None
        self.child=None
        self.current=-1
        self.previous_focus=None

    def add_command(self,label,command,swatch=None):
        if swatch:self.swatches[len(self.entries)]=swatch
        self.entries.append((label,command,None))

    def add_cascade(self,label,menu):
        menu.owner=self
        self.entries.append((label,None,menu))

    def add_separator(self):
        self.entries.append((None,None,None))

    def index(self,index):
        return len(self.entries)-1 if self.entries else None

    @property
    def root_menu(self):
        return self.owner.root_menu if self.owner else self

    def close(self):
        if self.child:
            self.child.close()
            self.child=None
        if self.popup:
            popup,self.popup=self.popup,None
            if not self.owner:
                try:popup.grab_release()
                except tk.TclError:pass
            popup.destroy()
        if not self.owner and self.previous_focus and self.previous_focus.winfo_exists():
            self.previous_focus.focus_set()

    def tk_popup(self,x,y):
        if not self.entries:return
        if not self.owner:self.previous_focus=self.parent.focus_get()
        top_ptr=self.popup=tk.Toplevel(self.owner.popup if self.owner else self.parent,
                                       background=self.colors['line'])
        top_ptr.withdraw()
        top_ptr.overrideredirect(True)
        owner=self.owner.popup if self.owner else self.parent.winfo_toplevel()
        top_ptr.transient(owner)
        if owner.attributes('-topmost'):
            top_ptr.attributes('-topmost',True)
        box=tk.Frame(top_ptr,bg=self.colors['surface'],padx=3,pady=3)
        box.pack(fill='both',expand=True,padx=1,pady=1)
        self.labels=[]
        for index,(caption,command,submenu) in enumerate(self.entries):
            if caption is None:
                tk.Frame(box,bg=self.colors['line'],height=1).pack(fill='x',padx=5,pady=4)
                self.labels.append(None)
                continue
            row=tk.Label(box,text=caption+('     ›' if submenu else ''),anchor='w',
                         padx=12,pady=5,bg=self.colors['surface'],fg=self.colors['text'],
                         font='TkMenuFont',cursor='hand2')
            if index in self.swatches:
                row.sample=tk.PhotoImage(master=row,width=17,height=13)
                row.sample.put(self.swatches[index],to=(0,0,17,13))
                row.configure(image=row.sample,compound='left',text='   '+caption)
            row.pack(fill='x')
            row.bind('<Enter>',lambda event,i=index:self.highlight(i,True))
            row.bind('<ButtonRelease-1>',lambda event,i=index:self.invoke(i))
            self.labels.append(row)
        top_ptr.update_idletasks()
        width,height=top_ptr.winfo_reqwidth(),top_ptr.winfo_reqheight()
        # Use the monitor-independent Tk virtual screen bounds.
        right=self.parent.winfo_vrootx()+self.parent.winfo_vrootwidth()
        bottom=self.parent.winfo_vrooty()+self.parent.winfo_vrootheight()
        if self.owner and x+width>right:x=self.owner.popup.winfo_rootx()-width+1
        x=min(x,right-width)
        y=min(y,bottom-height)
        top_ptr.geometry(f'{x:+d}{y:+d}')
        top_ptr.bind('<Escape>',lambda event:self.root_menu.close())
        top_ptr.bind('<Down>',lambda event:self.step(1))
        top_ptr.bind('<Up>',lambda event:self.step(-1))
        top_ptr.bind('<Return>',lambda event:self.invoke(self.current))
        top_ptr.bind('<Right>',lambda event:self.open_submenu(self.current,True))
        top_ptr.bind('<Left>',lambda event:self.back())
        top_ptr.bind('<ButtonPress>',self.outside)
        top_ptr.deiconify()
        top_ptr.lift()
        if not self.owner:
            top_ptr.grab_set()
            top_ptr.focus_set()
            top_ptr.bind('<FocusOut>',lambda event:self.parent.after_idle(self.close_on_blur))

    def close_on_blur(self):
        if self.popup:
            focused=self.parent.focus_get()
            if focused is None or not self.contains(focused):
                self.close()

    def contains(self,widget):
        return ((self.popup and widget.winfo_toplevel() is self.popup)
                or bool(self.child and self.child.contains(widget)))

    def outside(self,event):
        target=self.parent.winfo_containing(event.x_root,event.y_root)
        if target is None or not self.root_menu.contains(target):
            self.root_menu.close()
            return 'break'

    def highlight(self,index,hover=False):
        if self.current!=index and self.child:
            self.child.close()
            self.child=None
        self.current=index
        for i,row in enumerate(self.labels):
            if row:
                row.configure(bg=self.colors['selected'] if i==index else self.colors['surface'],
                              fg=self.colors['selected_text'] if i==index else self.colors['text'])
        if hover:self.open_submenu(index)

    def step(self,delta):
        options=[i for i,row in enumerate(self.labels) if row]
        if options:
            pos=options.index(self.current)+delta if self.current in options else 0 if delta>0 else -1
            self.highlight(options[pos%len(options)])
        return 'break'

    def open_submenu(self,index,keyboard=False):
        if index<0:return
        submenu=self.entries[index][2]
        if submenu and self.child is not submenu:
            row=self.labels[index]
            self.child=submenu
            submenu.tk_popup(self.popup.winfo_rootx()+self.popup.winfo_width()-1,row.winfo_rooty()-3)
        if submenu and keyboard:
            submenu.popup.focus_set()
            submenu.step(1)

    def back(self):
        if self.owner:
            owner=self.owner
            self.close()
            owner.child=None
            owner.popup.focus_set()

    def invoke(self,index):
        if index<0:return
        _,action,submenu=self.entries[index]
        if submenu:self.open_submenu(index,True)
        elif action:
            self.root_menu.close()
            action()
