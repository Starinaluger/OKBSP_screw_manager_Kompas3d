# Лампочка: перетаскивание на деталь сборки меняет только прозрачность вставки.
lamp_solid=False
def lamp_percent():
    value=local_settings.read(local_settings.PREFERENCES,{}).get('dragTransparency',70)
    return value if isinstance(value,int) and 1<=value<=99 else 70

def toggle_lamp():
    global lamp_solid
    lamp_solid=not lamp_solid
    kit.decorate(lamp_button,'lamp_on' if lamp_solid else 'lamp',17)
    report(lamp_caption()+': перетащите лампочку на деталь в сборке')

def lamp_caption(item=None):
    return 'Непрозрачная' if lamp_solid else f'Прозрачность {lamp_percent()}%'

def set_lamp_percent(value):
    try:local_settings.set_option('dragTransparency',value)
    except OSError as error:return messagebox.showwarning('Прозрачность',str(error),parent=w)
    if lamp_solid:toggle_lamp()
    report(lamp_caption()+': перетащите лампочку на деталь в сборке')

def ask_lamp_percent():
    value=simpledialog.askinteger('Прозрачность','Прозрачность детали, % (1–99)',parent=w,
                                  initialvalue=lamp_percent(),minvalue=1,maxvalue=99)
    if value is not None:set_lamp_percent(value)

def lamp_menu(event):
    current=lamp_percent()
    steps=(20,30,40,50,60,70,80,90)
    menu=PopupMenu(lamp_button,colors)
    for value in steps:
        menu.add_command(f'{value}%'+('   ✓' if value==current else ''),lambda v=value:set_lamp_percent(v))
    menu.add_separator()
    menu.add_command('Другое…' if current in steps else f'Другое…   {current}%   ✓',ask_lamp_percent)
    menu.tk_popup(lamp_button.winfo_rootx(),lamp_button.winfo_rooty()+lamp_button.winfo_height())
    return 'break'

def drop_lamp(item,x,y):
    import kompas_drop
    percent=0 if lamp_solid else lamp_percent()
    try:
        found=kompas_drop.display_target((x,y))
        if found is None:return
        document,part=found
        undo=kompas_drop.set_transparency(document,part,percent)
        result=f'прозрачность {percent}%' if percent else 'непрозрачная'
        title=part.Name or 'Деталь'
        if undo:remember_change(f'{result} → {title}',undo)
        announce(f'{title}: '+(result if undo else 'уже '+result))
    except Exception as error:
        messagebox.showwarning('Прозрачность детали',str(error),parent=w)

lamp_button=header_action('',toggle_lamp,margin=10)
kit.decorate(lamp_button,'lamp',17)
if sys.platform=='win32':
    from catalog_drag import CatalogDrag
    lamp_drag=CatalogDrag(lamp_button,appearance,lamp_caption,drop_lamp,px(5))
    lamp_button.bind('<ButtonPress-1>',lambda event:lamp_drag.start(None,event))
    lamp_button.bind('<B1-Motion>',lambda event:lamp_drag.motion((event.x_root,event.y_root)))
    lamp_button.bind('<ButtonRelease-1>',lambda event:lamp_drag.release((event.x_root,event.y_root)) and None)
lamp_button.bind('<Button-3>',lamp_menu)
lamp_button.bind('<Shift-F10>',lamp_menu)

# Отмена назначений материала и прозрачности, пока программа открыта.
changes=[]
def announce(text,tone=blue):
    report(text,tone)
    if mat_page is not None:mat_page.notice(text)

def remember_change(caption,undo):
    changes.append((caption,undo))
    del changes[:-20]
    refresh_undo()

def refresh_undo():
    undo_header.configure(state='normal' if changes else 'disabled')
    if mat_page is not None:mat_page.show_undo(changes[-1][0] if changes else '')

def undo_change():
    import kompas_drop
    if not changes:return
    caption,undo=changes[-1]
    announce('КОМПАС-3D выполняет команду…')
    w.update_idletasks()
    try:
        try:result=undo()
        except kompas_drop.ChangedSince as changed:
            if not messagebox.askyesno('Отменить',f'{caption}\n\n{changed}\nВсё равно вернуть прежнее состояние?',parent=w):
                return announce('Отмена не выполнена')
            result=undo(True)
    except Exception as error:
        announce('Отмена не выполнена','error')
        if not messagebox.askyesno('Отменить',f'{caption}\n\n{error}\n\nУбрать это действие из списка отмены?',parent=w):return
        result=None
    changes.pop()
    refresh_undo()
    if result is not None:announce(f'Отменено: {caption}. {result}'.strip())

def undo_key(event):
    # Код клавиши Z не зависит от раскладки. В полях ввода Ctrl+Z остаётся за текстом.
    if event.keycode!=90 or event.state&1 or w.grab_current() is not None:return
    if event.widget.winfo_class() in ('Entry','TEntry','Text','TCombobox') and str(event.widget['state'])!='readonly':return
    undo_change()
    return 'break'

undo_header=header_action('↶',undo_change)
undo_header.configure(state='disabled')
w.bind('<Control-KeyPress>',undo_key,add='+')
label(header,('Общая база' if ROOT!=local_settings.APPLICATION else 'Локальная база')+'  ·  3.5.5',12,False,gray).pack(side='right')
