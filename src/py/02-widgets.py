def frame(parent,role='surface',**kwargs):
    return appearance.paint(tk.Frame(parent,**kwargs),bg=role)

def panel(parent,role='surface'):
    f=frame(parent,role)
    f.pack(fill='x')
    return f

def label(parent,text,size,bold=False,fg=navy,role='ui',**kwargs):
    background=appearance.widgets[parent]['bg']
    widget=tk.Label(parent,text=text,font=font(size,bold,role),bd=0,**kwargs)
    return appearance.paint(widget,bg=background,fg=fg)

class CopyableHeading(tk.Entry):
    def __init__(self,parent,text,size,bold,role='heading',**kwargs):
        self.caption=tk.StringVar(parent,value=text)
        face=font(size,bold,role)
        super().__init__(parent,textvariable=self.caption,font=face,state='readonly',
                         relief='flat',bd=0,highlightthickness=0,cursor='xterm')
        surface=appearance.widgets[parent]['bg']
        appearance.paint(self,readonlybackground=surface,fg='text',selectbackground='selected',
                         selectforeground='selected_text')
        self.bind('<Control-a>',self.select_all)
    def select_all(self,event):
        self.selection_range(0,'end')
        return 'break'
    def configure(self,cnf=None,**kwargs):
        if 'text' in kwargs:
            value=kwargs.pop('text')
            if self.caption.get()!=value:self.caption.set(value)
        kwargs.pop('wraplength',None)
        if kwargs or cnf is not None:return super().configure(cnf,**kwargs)

def copyable_name(parent,variable):
    widget=tk.Entry(parent,textvariable=variable,state='readonly',justify='center',
                    relief='flat',bd=0,highlightthickness=0,font=font(16,True),cursor='xterm')
    appearance.paint(widget,bg='surface',readonlybackground='surface',fg='text',
                     selectbackground='selected',selectforeground='selected_text')
    def select_all(event):
        widget.selection_range(0,'end')
        return 'break'
    widget.bind('<Control-a>',select_all)
    return widget

def button(parent,text,command,primary=False):
    widget=tk.Button(parent,text=text,command=command,font=font(13,True,'button'),
                     relief='flat',bd=0,cursor='hand2',padx=px(11),pady=px(6),
                     highlightthickness=1,takefocus=True)
    button_style(widget,'primary' if primary else 'normal')
    symbol={'Открыть':'open','Открыть оригинал':'open','Вставить в сборку':'box','Сброс':'reset',
            'Актуализировать библиотеку':'refresh','Крепёж из сборки в Excel':'sheet',
            'Каталог':'tree','Подбор':'sliders','Сохранить':'check'}.get(text)
    if symbol:
        kit.decorate(widget,symbol)
    return widget

def button_style(widget,kind):
    surface,ink,hover={
        'primary':('accent','on_accent','accent_hover'),
        'normal':('subtle','text','hover'),
        'selected':('selected','selected_text','hover'),
        'quiet':('header','text','hover'),
    }[kind]
    appearance.paint(widget,bg=surface,fg=ink,activebackground=hover,
                            activeforeground=ink,disabledforeground='disabled',
                            highlightbackground='line' if kind=='normal' else surface,highlightcolor='focus')
    kit.recolor(widget)
    return widget

