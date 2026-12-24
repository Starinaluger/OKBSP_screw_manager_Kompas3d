"""Workstation settings and the location of the shared fastener library."""
import json
import sys
import os
from pathlib import Path
import shutil
import tempfile
import threading
import time


APPLICATION = Path(sys.executable).parent if getattr(sys,'frozen',False) else Path(__file__).resolve().parents[1]
PROFILE = Path(os.environ.get('OKBSP_PROFILE_DIR') or os.environ.get('LOCALAPPDATA') or Path.home())
if not os.environ.get('OKBSP_PROFILE_DIR'):
    PROFILE = PROFILE / 'OKBSP' / 'Крепёж'
PREFERENCES = PROFILE / 'Настройки.json'
CATALOG = Path('База данных') / 'Каталог.json'
session_root = None
_options = threading.Lock()


def read(path, default=None):
    try:
        return json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError,ValueError):
        return default


def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf8',dir=path.parent,delete=False) as handle:
        pending=Path(handle.name)
    try:
        pending.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
        for attempt in range(20):
            try:
                pending.replace(path)
                break
            except PermissionError:   # файл в этот миг читают
                if attempt==19:raise
                time.sleep(.02)
    finally:
        pending.unlink(missing_ok=True)


def local_file(name):
    target=PROFILE/name
    old=APPLICATION/'База данных'/name
    if not target.exists() and old.is_file():
        try:
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(old,target)
        except OSError:
            pass
    return target


def selected_root():
    settings=read(PREFERENCES,{})
    return settings.get('library','') if isinstance(settings,dict) else ''


def library_root(path):
    path=Path(path).expanduser().resolve()
    for candidate in (path,path.parent):
        catalog=read(candidate/CATALOG)
        if not isinstance(catalog,dict) or not isinstance(catalog.get('models'),str):
            continue
        models=(candidate/catalog['models']).resolve()
        if candidate==path or models==path:
            if models.is_dir() and catalog.get('families'):
                return candidate
    raise ValueError('Выберите папку всей базы ОКБСП или её папку «Модели». '
                     'Рядом с моделями должен быть каталог «База данных».')


def set_library(root):
    set_option('library',str(root))


def set_option(name,value):
    with _options:
        settings=read(PREFERENCES,{})
        if not isinstance(settings,dict):settings={}
        settings[name]=value
        write(PREFERENCES,settings)


def window_position():
    settings=read(PREFERENCES,{})
    return 'pointer' if isinstance(settings,dict) and settings.get('windowPosition')=='pointer' else 'center'


ZOOMS=(0,85,90,100,110,125,140,150,175,200)
def monitors(window):
    try:
        import win32api
        return [win32api.GetMonitorInfo(m[0]) for m in win32api.EnumDisplayMonitors()]
    except Exception:
        rect=(0,0,window.winfo_screenwidth(),window.winfo_screenheight())
        return [dict(Device='default',Work=rect,Monitor=rect)]

def current_monitor(window,at_pointer=False):
    try:
        import win32api
        point=window.winfo_pointerxy() if at_pointer else (window.winfo_rootx()+window.winfo_width()//2,window.winfo_rooty()+window.winfo_height()//2)
        return win32api.GetMonitorInfo(win32api.MonitorFromPoint(point,2))
    except Exception:return monitors(window)[0]

def interface_scale(display,dpi,preferences):
    left,top,right,bottom=display['Work']
    value=preferences.get(display['Device'],0)
    requested=value/100 if value in ZOOMS and value else max(1,dpi/96)
    return min(requested,(right-left-18)/850,(bottom-top-40)/780)

def place_window(window,width=None,height=None):
    x,y=window.winfo_pointerxy()
    try:
        import win32api
        screen=win32api.GetMonitorInfo(win32api.MonitorFromPoint((x,y),2))['Work']
    except (ImportError,OSError):
        screen=(0,0,window.winfo_screenwidth(),window.winfo_screenheight())
    screen=getattr(window,'launch_work',screen)
    left,top,right,bottom=screen
    requested_width=width or max(window.winfo_width(),window.winfo_reqwidth())
    requested_height=height or max(window.winfo_height(),window.winfo_reqheight())
    if window_position()=='pointer':
        xpos,ypos=x-requested_width//2,y+12
    else:
        xpos,ypos=(left+right-requested_width)//2,(top+bottom-requested_height)//2
    xpos=max(left,min(xpos,right-requested_width))
    ypos=max(top,min(ypos,bottom-requested_height))
    # Tk interprets negative geometry coordinates as offsets from the far edge.
    # Move the realized HWND directly on monitors left or above the primary one.
    if xpos<0 or ypos<0:
        import win32con,win32gui
        handle=win32gui.GetAncestor(window.winfo_id(),win32con.GA_ROOT)
        if width and height:window.geometry(f'{width}x{height}')
        window.update_idletasks()
        win32gui.SetWindowPos(handle,0,xpos,ypos,0,0,
                             win32con.SWP_NOSIZE|win32con.SWP_NOZORDER|win32con.SWP_NOACTIVATE)
    else:
        size=f'{width}x{height}' if width and height else ''
        window.geometry(f'{size}+{xpos}+{ypos}')


def watch_dialogs(root):
    from tkinter import Toplevel
    def mapped(event):
        dialog=event.widget
        if isinstance(dialog,Toplevel) and not dialog.overrideredirect() and not getattr(dialog,'_okbsp_placed',False):
            dialog._okbsp_placed=True
            place_window(dialog)
    root.bind_all('<Map>',mapped,add='+')


def root():
    return session_root or library_root(selected_root() or APPLICATION)


def apply_icon(window):
    import tkinter
    icon=Path(__file__).with_name('OKBSP.ico')
    try:
        window.iconbitmap(default=str(icon))
        window.iconbitmap(str(icon))
    except tkinter.TclError:
        pass


def start():
    """First run and unavailable share handling, before loading the catalog."""
    global session_root
    if sys.platform=='win32':
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('OKBSP.Fasteners.Desktop')
    try:
        session_root=root()
        return
    except (ValueError,OSError) as exc:
        reason=str(exc)
    import tkinter as tk
    from tkinter import filedialog,messagebox
    dialog=tk.Tk()
    dialog.withdraw()
    apply_icon(dialog)
    try:
        if selected_root():messagebox.showwarning('База крепежа ОКБСП',reason,parent=dialog)
        while True:
            value=filedialog.askdirectory(parent=dialog,title='Выберите общую библиотеку ОКБСП')
            if not value:raise SystemExit(0)
            try:
                root_path=library_root(value)
                set_library(root_path)
                session_root=root_path
                return
            except (ValueError,OSError) as exc:
                messagebox.showerror('База крепежа ОКБСП',str(exc),parent=dialog)
    finally:
        dialog.destroy()
