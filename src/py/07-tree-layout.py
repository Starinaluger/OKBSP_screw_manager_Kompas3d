style=appearance.style
def manager_styles():
    style.configure('Search.TEntry',padding=(px(29),px(4),px(5),px(4)),fieldbackground=colors['surface'])
    style.configure('Library.Treeview',font=font(13,role='tree'),indent=0,borderwidth=0,
                    rowheight=max(px(32),font(14,True,'tree').metrics('linespace')+px(8)))
    magnifier.configure(image=kit.icon('search',colors['muted'],16))
manager_styles()
style.configure('TCombobox',arrowsize=px(13))
style.configure('TEntry',padding=px(3))
style.configure('Catalog.Treeview',font=font(13,role='tree'),
                rowheight=max(px(30),font(14,True,'tree').metrics('linespace')+px(8)))
def report(text,tone=gray):
    if status['text']!=text:status.configure(text=text)
    if appearance.widgets[status].get('fg')!=tone:appearance.paint(status,fg=tone)
def refresh():
    try:
        subprocess.Popen([sys.executable,'--update'] if getattr(sys,'frozen',False) else [sys.executable,str(Path(__file__).with_name('update.pyw'))])
        report('Обновление запущено…')
    except OSError as err:
        messagebox.showwarning('База крепежа',str(err),parent=w)

def export_fasteners():
    try:
        doc=app().ActiveDocument
        rows=export_excel.collect(doc)
        if not rows:
            messagebox.showinfo('Крепёж из сборки','Крепёж в сборке не найден.',parent=w)
            return
        target=filedialog.asksaveasfilename(parent=w,title='Сохранить крепёж сборки',defaultextension='.xlsx',filetypes=[('Книга Excel','*.xlsx')],initialfile=Path(doc.Name).stem+' — крепёж.xlsx')
        if not target:return
        count=export_excel.save_xlsx(target,doc.Name,rows)
        report(f'Excel сохранён · {count} позиций · {sum(row[3] for row in rows)} шт.',blue)
        try:
            os.startfile(target)
        except OSError as exc:
            messagebox.showwarning('Файл Excel сохранён',f'{target}\nWindows не смогла открыть файл: {exc}',parent=w)
    except Exception as exc:
        messagebox.showerror('Крепёж из сборки',str(exc),parent=w)
side_actions=frame(side)
side_actions.pack(side='bottom',fill='x',padx=px(12),pady=(px(8),inset))
button(side_actions,'Крепёж из сборки в Excel',export_fasteners).pack(fill='x',pady=(0,px(6)))
refresh_button=button(side_actions,'Актуализировать библиотеку',refresh)
button_style(refresh_button,'quiet')
refresh_button.pack(fill='x')
def scrolled(parent,**options):
    holder=frame(parent)
    holder.pack(fill='both',expand=True)
    view=ttk.Treeview(holder,selectmode='browse',style='Catalog.Treeview',**options)
    vertical=ttk.Scrollbar(holder,orient='vertical',command=view.yview)
    horizontal=ttk.Scrollbar(holder,orient='horizontal',command=view.xview)
    scroll_state={}
    fade_job=None
    def fade():
        nonlocal fade_job
        fade_job=None
        for bar in (vertical,horizontal):bar.state(('alternate',))
    def reveal(event=None):
        nonlocal fade_job
        for bar in (vertical,horizontal):
            if bar.instate(('alternate',)):bar.state(('!alternate',))
        if fade_job is not None:holder.after_cancel(fade_job)
        fade_job=holder.after(1100,fade)
    for control in (view,vertical,horizontal):
        control.bind('<Enter>',reveal,add='+')
        control.bind('<Motion>',reveal,add='+')
    def track(bar,first,last):
        if scroll_state.get(bar)==(first,last):return
        scroll_state[bar]=(first,last)
        visible=float(first)>0 or float(last)<1
        if visible:
            bar.set(first,last)
            if not bar.winfo_manager():bar.grid()
            reveal()
        elif bar.winfo_manager():bar.grid_remove()
        if view is globals().get('tree') and 'tree_preferences' in globals():
            tree_preferences.refresh_stars_later()
    def update_horizontal(first,last):track(horizontal,first,last)
    def update_vertical(first,last):track(vertical,first,last)
    view.configure(yscrollcommand=update_vertical,xscrollcommand=update_horizontal)
    vertical.grid(row=0,column=1,sticky='ns')
    horizontal.grid(row=1,column=0,sticky='ew')
    view.grid(row=0,column=0,sticky='nsew')
    holder.columnconfigure(0,weight=1)
    holder.rowconfigure(0,weight=1)
    holder.bind('<Destroy>',lambda e:holder.after_cancel(fade_job) if fade_job is not None else None,add='+')
    return view
window_settings=local_settings.local_file('Размер окна.json')
try:
    window_size=json.loads(window_settings.read_text('utf8'))
except (OSError,ValueError):
    window_size={}
tree_width=window_size.get('tree',252)
treebox=frame(side,width=px(tree_width),height=px(200))
treebox.pack(fill='both',expand=True,padx=px(12))
treebox.pack_propagate(False)
tree=scrolled(treebox,show='tree',columns=('favorite',),height=6)
tree.column('#0',width=px(204),stretch=True)
tree.column('favorite',width=px(28),minwidth=px(25),stretch=False,anchor='center')
tree.tag_configure('section',font=font(14,True,'tree'))
kit.setup_tree(tree)
tree_preferences=TreePreferences(tree,local_settings.local_file('Дерево.json'),appearance,report,px(5))
tree_preferences.inherit_colors=local_settings.read(local_settings.PREFERENCES,{}).get('inheritTreeColors',False)
content=frame(body)
content.grid(row=0,column=2,padx=(px(2),inset),pady=(px(12),0),sticky='nsew')

def save_window_size():
    if w.state()!='normal':return
    data={'width':round(w.winfo_width()/scale),'height':round(w.winfo_height()/scale),
          'tree':tree_width}
    try:
        personal.write_json(window_settings,data)
    except OSError:
        pass

def fit_tree_width():
    available=max(px(220),w.winfo_width()-px(515))
    target=min(px(tree_width),available)
    if treebox.winfo_reqwidth()!=target:treebox.configure(width=target)

def drag_splitter(event):
    global tree_width
    tree_width=max(220,round((event.x_root-side.winfo_rootx()-px(24))/scale))
    fit_tree_width()

for grip in (splitter,splitter_mark):
    grip.bind('<B1-Motion>',drag_splitter)
    grip.bind('<ButtonRelease-1>',lambda event:save_window_size())

from functools import lru_cache

@lru_cache(maxsize=2048)
def label_width(section,text):
    return font(14 if section else 13,section,'tree').measure(text)

column_job=None
def schedule_columns(event=None):
    global column_job
    if column_job is None:column_job=w.after_idle(fit_tree_columns)

def fit_tree_columns(event=None):
    global column_job
    if column_job is not None:
        w.after_cancel(column_job)
        column_job=None
    required=px(115)
    pending=[(item,0) for item in tree.get_children()]
    while pending:
        item,depth=pending.pop()
        children=tree.get_children(item)
        width=label_width(bool(children),tree.item(item,'text'))
        required=max(required,width+px(14*depth+(42 if children else 30)))
        if children and tree.item(item,'open'):
            pending.extend((child,depth+1) for child in children)
    width=max(required,tree.winfo_width()-px(29))
    if tree.column('#0','minwidth')!=required or tree.column('#0','width')!=width:
        tree.column('#0',minwidth=required,width=width,stretch=True)

for sequence in ('<<TreeviewOpen>>','<<TreeviewClose>>','<<TreeLabelsChanged>>'):
    tree.bind(sequence,schedule_columns,add='+')
