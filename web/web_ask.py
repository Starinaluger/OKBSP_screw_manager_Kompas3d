"""Окна у курсора: размер винта и выбор исполнения.

Позицию отпускают над КОМПАСом, поэтому вопрос появляется там же, а не в окне программы.
Работает в потоке tkinter. Ответ уходит в done(answer): {'d','l'}, {'choice'} или None.
"""
import ctypes
import tkinter as tk
from tkinter.font import Font

from PIL import Image, ImageDraw, ImageTk
import win32api
import win32con
import win32gui

import local_settings
from personal import format_value
from web_data import normalize

SMOOTH=4


def number(text):
    try:return float(text.strip().replace(',','.'))
    except ValueError:return None


def bring_front(handle):
    """Без присоединения к чужому потоку Windows не отдаёт передний план фоновой программе."""
    user,kernel=ctypes.windll.user32,ctypes.windll.kernel32
    front=user.GetWindowThreadProcessId(ctypes.c_void_p(user.GetForegroundWindow()),None)
    own=kernel.GetCurrentThreadId()
    joined=bool(front) and front!=own and user.AttachThreadInput(own,front,True)
    try:user.SetForegroundWindow(ctypes.c_void_p(handle))
    finally:
        if joined:user.AttachThreadInput(own,front,False)


class Window:
    """Общее: цвета темы, скруглённые поля и кнопки, место у курсора."""

    def __init__(self,root,appearance,scale,title,done):
        self.colors,self.scale,self.done=dict(appearance.colors),scale,done
        self.family=appearance.typography('ui')['family']
        self.images,self.fonts={},{}
        self.point=win32gui.GetCursorPos()
        self.top=top=tk.Toplevel(root,bg=self.colors['surface'])
        top.withdraw()
        top.title(title)
        top.resizable(False,False)
        top.attributes('-topmost',True)
        local_settings.apply_icon(top)
        top.protocol('WM_DELETE_WINDOW',self.cancel)
        top.bind('<Escape>',lambda event:self.cancel())
        self.body=tk.Frame(top,bg=self.colors['surface'],padx=self.px(18),pady=self.px(16))
        self.body.pack(fill='both',expand=True)
        self.build()
        top.update_idletasks()
        self.place()
        top.deiconify()
        appearance.apply_title_bar(top)
        top.lift()
        bring_front(win32gui.GetAncestor(top.winfo_id(),win32con.GA_ROOT))
        top.focus_force()
        self.ready()

    def px(self,value):return round(value*self.scale)

    def font(self,size,bold=False):
        key=(size,bold)
        if key not in self.fonts:
            self.fonts[key]=Font(self.top,family=self.family,size=-self.px(size),weight='bold' if bold else 'normal')
        return self.fonts[key]

    def plate(self,width,height,fill,edge=None,line=1,radius=7):
        """Скруглённая подложка с ровными краями: сам tkinter их не сглаживает."""
        key=(width,height,fill,edge,line,radius)
        if key not in self.images:
            n=SMOOTH
            image=Image.new('RGB',(width*n,height*n),self.colors['surface'])
            ImageDraw.Draw(image).rounded_rectangle((0,0,width*n-1,height*n-1),self.px(radius)*n,fill=self.colors[fill],
                outline=self.colors[edge] if edge else None,width=max(1,self.px(line))*n if edge else 0)
            self.images[key]=ImageTk.PhotoImage(image.resize((width,height),Image.Resampling.LANCZOS),master=self.top)
        return self.images[key]

    def label(self,parent,text='',size=13,bold=False,ink='text',**options):
        return tk.Label(parent,text=text,font=self.font(size,bold),bg=self.colors['surface'],fg=self.colors[ink],bd=0,padx=0,pady=0,**options)

    def button(self,parent,text,run,width,height=36,primary=False):
        width,height=self.px(width),self.px(height)
        fill,over=('accent','accent_hover') if primary else ('subtle','hover')
        node=tk.Label(parent,text=text,image=self.plate(width,height,fill),compound='center',font=self.font(14 if primary else 13,True),
                      bg=self.colors['surface'],fg=self.colors['on_accent' if primary else 'text'],bd=0,padx=0,pady=0,cursor='hand2')
        node.bind('<Enter>',lambda event:node.configure(image=self.plate(width,height,over)))
        node.bind('<Leave>',lambda event:node.configure(image=self.plate(width,height,fill)))
        node.bind('<Button-1>',lambda event:run())
        return node

    def field(self,parent,width,height=46,size=24,justify='center'):
        """Рамка фокуса повторяет скругление поля."""
        width,height=self.px(width),self.px(height)
        box=tk.Canvas(parent,width=width,height=height,bg=self.colors['surface'],highlightthickness=0,bd=0,cursor='xterm')
        back=box.create_image(0,0,anchor='nw',image=self.plate(width,height,'subtle','line'))
        entry=tk.Entry(box,font=self.font(size,size>16),justify=justify,bd=0,relief='flat',highlightthickness=0,
                       bg=self.colors['subtle'],fg=self.colors['text'],insertbackground=self.colors['text'],
                       selectbackground=self.colors['selected'],selectforeground=self.colors['selected_text'])
        box.create_window(width//2,height//2,window=entry,width=width-self.px(20))
        entry.bind('<FocusIn>',lambda event:box.itemconfigure(back,image=self.plate(width,height,'subtle','focus',2)),add='+')
        entry.bind('<FocusOut>',lambda event:box.itemconfigure(back,image=self.plate(width,height,'subtle','line')),add='+')
        box.bind('<Button-1>',lambda event:entry.focus_set())
        return box,entry

    def place(self):
        x,y=self.point
        width,height=self.top.winfo_reqwidth(),self.top.winfo_reqheight()+self.px(34)
        left,top,right,bottom=win32api.GetMonitorInfo(win32api.MonitorFromPoint(self.point,2))['Work']
        x=max(left,min(x-width//2,right-width))
        y=max(top,min(y+self.px(10),bottom-height))
        # Отрицательные координаты tkinter понимает иначе, поэтому двигаем само окно Windows.
        self.top.geometry('+0+0')
        self.top.update_idletasks()
        win32gui.SetWindowPos(win32gui.GetAncestor(self.top.winfo_id(),win32con.GA_ROOT),0,x,y,0,0,
                              win32con.SWP_NOSIZE|win32con.SWP_NOZORDER|win32con.SWP_NOACTIVATE)

    def finish(self,answer):
        done,self.done=self.done,None
        if done is None:return
        self.top.destroy()
        done(answer)

    def cancel(self):self.finish(None)


class SizeWindow(Window):
    """Диаметр и длина. Под полями — то, что есть в каталоге: можно щёлкнуть или прокрутить колесом."""
    COLUMNS=8

    def __init__(self,root,appearance,scale,data,done):
        self.data=data
        self.rows={float(d):[float(x) for x in lengths] for d,lengths in data['rows']}
        self.active=0
        super().__init__(root,appearance,scale,data['title'],done)

    def build(self):
        fields=tk.Frame(self.body,bg=self.colors['surface'])
        fields.pack(anchor='w')
        self.captions,self.entries=[],[]
        for index,(caption,value) in enumerate((('Диаметр, мм',self.data['d']),('Длина, мм',self.data['l']))):
            text=self.label(fields,caption,13,True)
            text.grid(row=0,column=index*2,sticky='w',pady=(0,self.px(5)))
            box,entry=self.field(fields,176)
            box.grid(row=1,column=index*2)
            if value is not None:entry.insert(0,format_value(value))
            entry.bind('<FocusIn>',lambda event,i=index:self.activate(i),add='+')
            entry.bind('<KeyRelease>',lambda event:self.show_values())
            for node in (box,entry):node.bind('<MouseWheel>',lambda event,i=index:self.step(i,-1 if event.delta>0 else 1))
            for keys,run in ((('<Return>','<KP_Enter>','<space>'),self.accept),(('<Tab>','<Shift-Tab>','<ISO_Left_Tab>'),self.switch)):
                for key in keys:
                    try:entry.bind(key,lambda event,run=run:run() or 'break')
                    except tk.TclError:pass
            entry.bind('<Up>',lambda event,i=index:self.step(i,-1))
            entry.bind('<Down>',lambda event,i=index:self.step(i,1))
            self.captions.append(text)
            self.entries.append(entry)
        self.label(fields,'×',22,True,'selected_text').grid(row=1,column=1,padx=self.px(10))
        # Места хватает на самый длинный список: окно не меняет размер.
        most=max([len(self.rows),*map(len,self.rows.values())])
        self.values=tk.Frame(self.body,bg=self.colors['surface'],width=self.px(384),
                             height=self.px(32)*-(-most//self.COLUMNS))
        self.values.pack(anchor='w',pady=(self.px(10),self.px(4)))
        self.values.grid_propagate(False)
        self.label(self.body,'\n'.join(self.data['lines']),12,False,'muted',justify='left',wraplength=self.px(384)).pack(anchor='w',pady=(self.px(4),0))
        self.wrong=self.label(self.body,self.data.get('warning') or '',12,True,'error',justify='left',anchor='w',wraplength=self.px(384),height=2)
        self.wrong.pack(fill='x',pady=(self.px(4),self.px(6)))
        actions=tk.Frame(self.body,bg=self.colors['surface'])
        actions.pack(fill='x')
        self.button(actions,'Отмена',self.cancel,110).pack(side='left')
        self.button(actions,'Сохранить файл' if self.data.get('save') else 'Вставить',self.accept,264,primary=True).pack(side='right')

    def ready(self):
        # Размеры подставлены: чаще правят длину.
        self.focus(0 if self.data['d'] is None else 1)

    def focus(self,index):
        self.entries[index].focus_set()
        self.entries[index].selection_range(0,'end')
        self.activate(index)

    def activate(self,index):
        self.active=index
        for i,caption in enumerate(self.captions):caption.configure(fg=self.colors['selected_text' if i==index else 'text'])
        self.show_values()

    def switch(self):self.focus(1-self.active)

    def options(self,index):
        return sorted(self.rows) if index==0 else sorted(self.rows.get(number(self.entries[0].get()),()))

    def show_values(self):
        index=self.active
        current=number(self.entries[index].get())
        state=(index,current,tuple(self.options(index)))
        if state==getattr(self,'shown',None):return
        self.shown=state
        for node in self.values.winfo_children():node.destroy()
        if not state[2]:
            self.label(self.values,'Сначала укажите диаметр',12,False,'muted').grid(sticky='w',pady=self.px(6))
        for i,value in enumerate(state[2]):
            on=value==current
            fill='selected' if on else 'subtle'
            size=(self.px(44),self.px(28))
            node=tk.Label(self.values,text=('М' if index==0 else '')+format_value(value),font=self.font(12,on),compound='center',
                          image=self.plate(*size,fill,'focus' if on else None,1,6),bg=self.colors['surface'],
                          fg=self.colors['selected_text' if on else 'text'],bd=0,padx=0,pady=0,cursor='hand2')
            node.grid(row=i//self.COLUMNS,column=i%self.COLUMNS,padx=(0,self.px(4)),pady=(0,self.px(4)))
            node.bind('<Button-1>',lambda event,value=value:self.choose(value))
            node.bind('<Double-Button-1>',lambda event:self.accept())
            node.bind('<MouseWheel>',lambda event,i=index:self.step(i,-1 if event.delta>0 else 1))

    def write(self,index,value):
        self.entries[index].delete(0,'end')
        self.entries[index].insert(0,format_value(value))
        self.wrong.configure(text='')

    def choose(self,value):
        index=self.active
        self.write(index,value)
        if index==0:self.focus(1)
        else:self.focus(index)

    def step(self,index,move):
        """Колесо и стрелки: соседнее значение каталога."""
        values=self.options(index)
        if values:
            current=number(self.entries[index].get())
            if current in values:at=max(0,min(len(values)-1,values.index(current)+move))
            else:at=0 if current is None else min(range(len(values)),key=lambda i:abs(values[i]-current))
            self.write(index,values[at])
            self.focus(index)
        return 'break'

    def accept(self):
        d,l=(number(entry.get()) for entry in self.entries)
        if d not in self.rows:
            self.wrong.configure(text='Выберите диаметр из списка.')
            return self.focus(0)
        lengths=sorted(self.rows[d])
        if l not in lengths:
            if not self.entries[1].get().strip():
                # Диаметр введён, длина ещё нет: это не ошибка, а следующий шаг.
                text='' if self.active==0 else f'Укажите длину для М{format_value(d)}.'
            elif l is None:text='Длина — число в миллиметрах.'
            else:
                near=sorted(sorted(lengths,key=lambda x:abs(x-l))[:2])
                text=f'У М{format_value(d)} нет длины {format_value(l)}. Ближайшие: '+' и '.join(map(format_value,near))+'.'
            self.wrong.configure(text=text)
            return self.focus(1)
        self.finish({'d':d,'l':l})


class EntryWindow(Window):
    """Список исполнений с поиском."""

    def __init__(self,root,appearance,scale,data,done):
        self.data=data
        self.keys=[normalize(text) for text in data['entries']]
        self.found=[]
        super().__init__(root,appearance,scale,data['title'],done)

    def build(self):
        box,self.query=self.field(self.body,520,36,14,'left')
        box.pack(anchor='w')
        holder=tk.Frame(self.body,bg=self.colors['surface'])
        holder.pack(fill='x',pady=self.px(10))
        self.list=tk.Listbox(holder,height=min(12,max(4,len(self.data['entries']))),font=self.font(13),activestyle='none',bd=0,relief='flat',
                             highlightthickness=0,bg=self.colors['surface'],fg=self.colors['text'],exportselection=False,
                             selectbackground=self.colors['selected'],selectforeground=self.colors['selected_text'])
        self.list.pack(fill='x')
        self.info=self.label(self.body,'',12,False,'muted')
        self.info.pack(anchor='w',pady=(0,self.px(10)))
        actions=tk.Frame(self.body,bg=self.colors['surface'])
        actions.pack(fill='x')
        self.button(actions,'Отмена',self.cancel,110).pack(side='left')
        self.button(actions,'Сохранить файл' if self.data.get('save') else 'Вставить',self.accept,264,primary=True).pack(side='right')
        self.query.bind('<KeyRelease>',lambda event:self.fill())
        self.list.bind('<Double-Button-1>',lambda event:self.accept())
        for node in (self.query,self.list):
            for key in ('<Return>','<KP_Enter>'):node.bind(key,lambda event:self.accept() or 'break')
        for key,step in (('<Up>',-1),('<Down>',1),('<Prior>',-10),('<Next>',10)):
            self.query.bind(key,lambda event,step=step:self.move(step) or 'break')

    def ready(self):
        self.fill()
        self.query.focus_set()

    def fill(self):
        words=[normalize(word) for word in self.query.get().split()]
        found=[i for i,key in enumerate(self.keys) if all(word in key for word in words)]
        if found==self.found:return
        self.found=found
        self.list.delete(0,'end')
        self.list.insert('end',*(self.data['entries'][i] for i in found))
        self.info.configure(text='Начните вводить для поиска. Enter или двойной щелчок — вставить.' if found else 'Ничего не найдено')
        self.select(0)

    def select(self,at):
        self.list.selection_clear(0,'end')
        if self.found:
            self.list.selection_set(at)
            self.list.see(at)

    def move(self,step):
        chosen=self.list.curselection()
        self.select(max(0,min(len(self.found)-1,(chosen[0] if chosen else 0)+step)))

    def accept(self):
        chosen=self.list.curselection()
        if chosen and self.found:self.finish({'choice':self.found[chosen[0]]})
