"""Всё, что страница не умеет сама: окно Edge, перетаскивание наружу, выбор файлов, тема."""
import ctypes
import json
import msvcrt
import shutil
from pathlib import Path
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter.font import families

import pythoncom
import win32api
import win32con
import win32gui
import win32process

from appearance import (Appearance, DEFAULT_FONT_SIZE, FONT_ROLES, FONT_SIZES, PALETTES, PROJECT_THEMES, THEME_NAMES)
import local_settings

SIZE_FILE='Размер окна HTML.json'
MIN_SIZE=(860,640)
APP_ID='OKBSP.Fasteners.Window'   # своё: окно менеджера не должно попасть на кнопку другой программы


class Desktop:
    """Скрытое окно tkinter живёт в главном потоке: шрифты, тема и значок у курсора."""

    def __init__(self):
        self.root=tk.Tk()
        self.root.withdraw()
        local_settings.apply_icon(self.root)
        self.appearance=Appearance(self.root,local_settings.local_file('Тема.json'))
        self.window=0
        self.process=None
        self.pinned=False
        self.badge=None
        self.question=None
        self.size=local_settings.read(local_settings.PROFILE/SIZE_FILE,{})
        if not isinstance(self.size,dict):self.size={}

    def call(self,action):
        """Выполнить в потоке tkinter и вернуть ответ."""
        done=threading.Event()
        answer={}
        def work():
            try:answer['value']=action()
            except Exception as error:answer['error']=error
            done.set()
        self.root.after(0,work)
        if not done.wait(20):raise RuntimeError('Окно программы не отвечает.')
        if 'error' in answer:raise answer['error']
        return answer['value']

    # --- Тема и шрифты -------------------------------------------------------
    def theme(self):
        a=self.appearance
        return {'id':a.palette_id(),'choice':a.choice,'dark':a.mode=='dark','colors':dict(a.colors),
                'fonts':{role:a.typography(role) for role in FONT_ROLES}}

    def themes(self):
        return [{'id':key,'name':name,'main':key in PROJECT_THEMES,'dark':key.startswith('dark'),
                 'accent':self.appearance.palette(key)['accent'],'surface':self.appearance.palette(key)['surface']} for key,name in THEME_NAMES.items()]

    def choose_theme(self,choice=None):
        def work():
            saved=self.appearance.toggle() if choice is None else self.appearance.select(choice)
            return dict(self.theme(),saved=saved)
        return self.call(work)

    def theme_editor(self):
        def work():
            a=self.appearance
            fonts=sorted({name for name in families(self.root) if not name.startswith('@')},
                         key=lambda n:('gost' not in n.casefold() and 'гост' not in n.casefold(),n.casefold()))
            return {'names':THEME_NAMES,'main':list(PROJECT_THEMES),'palettes':{key:a.palette(key) for key in PALETTES},
                    'standard':PALETTES,'fonts':fonts,'sizes':list(FONT_SIZES),'roles':FONT_ROLES,'own':a.font_roles,
                    'base':a.typography(),'default_size':DEFAULT_FONT_SIZE,'current':self.theme()}
        return self.call(work)

    def edit_theme(self,data):
        def work():
            a=self.appearance
            for key,colors in data['palettes'].items():
                if key in PALETTES:
                    a.custom[key]=a.valid_colors({role:value for role,value in colors.items() if value!=PALETTES[key].get(role)})
            fonts=data['fonts']
            for role,prefs in fonts.items():
                if role not in FONT_ROLES or prefs['size'] not in FONT_SIZES:raise ValueError('Проверьте размер шрифта.')
            base=fonts['ui']
            key=data['theme'] if data['theme'] in PALETTES else a.palette_id()
            saved=a.edit(key,base['family'],a.custom.get(key,{}),size=base['size'],bold=base['bold'],italic=base['italic'],
                         font_roles={role:prefs for role,prefs in fonts.items() if role!='ui'})
            return dict(self.theme(),saved=saved)
        return self.call(work)

    # --- Масштаб -------------------------------------------------------------
    def monitor(self):
        if self.window and win32gui.IsWindow(self.window):
            return win32api.GetMonitorInfo(win32api.MonitorFromWindow(self.window,2))
        return win32api.GetMonitorInfo(win32api.MonitorFromPoint(win32api.GetCursorPos(),2))

    def zoom(self,display=None):
        """Масштаб в процентах от 96 точек на дюйм; 0 — как в Windows."""
        display=display or self.monitor()
        values=local_settings.read(local_settings.PREFERENCES,{}).get('displayScale',{})
        value=values.get(display['Device'],0) if isinstance(values,dict) else 0
        return value if value in local_settings.ZOOMS else 0

    def monitors(self):
        current=self.monitor()['Device']
        values=local_settings.read(local_settings.PREFERENCES,{}).get('displayScale',{})
        result=[]
        for item in win32api.EnumDisplayMonitors():
            info=win32api.GetMonitorInfo(item[0])
            left,top,right,bottom=info['Monitor']
            result.append({'device':info['Device'],'width':right-left,'height':bottom-top,
                           'current':info['Device']==current,'zoom':values.get(info['Device'],0)})
        return result

    # --- Окно Edge -----------------------------------------------------------
    def open(self,address):
        program=edge()
        if not program:raise RuntimeError('Для нового окна нужен Microsoft Edge.')
        profile,self.lock=own_profile()
        colors=self.appearance.colors
        paint_frame(profile,colors['header'],self.appearance.mode=='dark')
        display=win32api.GetMonitorInfo(win32api.MonitorFromPoint(win32api.GetCursorPos(),2))
        scale=ctypes.windll.user32.GetDpiForSystem()/96
        zoom=(self.zoom(display)/100/scale) if self.zoom(display) else 1
        left,top,right,bottom=display['Work']
        width=min(right-left-20,round(max(MIN_SIZE[0],self.size.get('width',980))*zoom*scale))
        height=min(bottom-top-20,round(max(MIN_SIZE[1],self.size.get('height',860))*zoom*scale))
        x,y=win32api.GetCursorPos()
        if local_settings.window_position()=='pointer':x,y=x-width//2,y+12
        else:x,y=(left+right-width)//2,(top+bottom-height)//2
        x,y=max(left,min(x,right-width)),max(top,min(y,bottom-height))
        command=[program,'--app='+address,'--user-data-dir='+str(profile),
            f'--window-size={round(width/scale)},{round(height/scale)}',f'--window-position={round(x/scale)},{round(y/scale)}',
            '--no-proxy-server','--autoplay-policy=no-user-gesture-required','--no-first-run','--no-default-browser-check','--disable-sync','--disable-background-mode',
            '--disable-features=msEdgeStartupBoost,TranslateUI,Translate','--disable-extensions']
        for _ in range(2):
            self.process=subprocess.Popen(command)
            deadline=time.monotonic()+20
            while time.monotonic()<deadline and self.process.poll() is None and not self.window:
                time.sleep(.05)
                self.window=self.find()
            if self.window:break
        if not self.window:
            import webbrowser
            webbrowser.open(address)
            self.process=None
            return
        if self.window:
            own_taskbar_icon(self.window)
            box=win32gui.GetWindowRect(self.window)
            if (box[0],box[1],box[2]-box[0],box[3]-box[1])!=(x,y,width,height):
                win32gui.SetWindowPos(self.window,0,x,y,width,height,win32con.SWP_NOZORDER|win32con.SWP_NOACTIVATE)

    def find(self):
        found=[]
        def look(handle,_):
            if (win32gui.IsWindowVisible(handle) and win32gui.GetClassName(handle).startswith('Chrome_WidgetWin')
                    and win32process.GetWindowThreadProcessId(handle)[1]==self.process.pid and win32gui.GetWindowText(handle)):
                found.append(handle)
        win32gui.EnumWindows(look,None)
        return found[0] if found else 0

    def remember_size(self,data):
        """Размер окна без масштаба; дерево — ширина списка слева."""
        self.size.update({key:round(value) for key,value in data.items() if key in ('width','height','tree') and value>0})
        if isinstance(data.get('blocks'),dict):
            self.size['blocks']={key:round(data['blocks'].get(key) or 0) for key in ('note','dials','under')}
        try:local_settings.write(local_settings.PROFILE/SIZE_FILE,self.size)
        except OSError:pass

    def own(self,point):
        hit=win32gui.WindowFromPoint(point)
        return bool(hit) and win32gui.GetAncestor(hit,win32con.GA_ROOT)==self.window

    def pin(self,value):
        self.pinned=bool(value)
        if self.window:
            win32gui.SetWindowPos(self.window,win32con.HWND_TOPMOST if value else win32con.HWND_NOTOPMOST,0,0,0,0,
                                  win32con.SWP_NOMOVE|win32con.SWP_NOSIZE|win32con.SWP_NOACTIVATE)
        return self.pinned

    def step_aside(self,target):
        """После вставки показать КОМПАС: закреплённое окно остаётся на месте."""
        if self.window and not self.pinned:
            win32gui.ShowWindow(self.window,win32con.SW_MINIMIZE)
        import web_ask
        web_ask.bring_front(target)

    # --- Вопрос у курсора ----------------------------------------------------
    def ask(self,data):
        """Размер или исполнение. Ждёт ответа сколько нужно; новый вопрос закрывает прежний."""
        answered=threading.Event()
        answer={}
        def done(value):
            answer['value']=value
            answered.set()
        def work():
            try:
                if self.question:self.question.cancel()
                percent=self.zoom()
                scale=percent/100 if percent else ctypes.windll.user32.GetDpiForSystem()/96
                import web_ask
                kind=web_ask.SizeWindow if data['dialog']=='size' else web_ask.EntryWindow
                self.question=kind(self.root,self.appearance,scale,data,done)
            except Exception as error:
                answer['error']=error
                answered.set()
        self.root.after(0,work)
        answered.wait()
        if 'error' in answer:raise answer['error']
        return answer['value']

    # --- Выбор файлов --------------------------------------------------------
    def owner(self):
        return self.window if self.window and win32gui.IsWindow(self.window) else 0

    def open_file(self,title,kind,pattern):
        try:
            name,_,_=win32gui.GetOpenFileNameW(hwndOwner=self.owner(),Title=title,Filter=f'{kind}\0{pattern}\0',MaxFile=4096,
                Flags=win32con.OFN_FILEMUSTEXIST|win32con.OFN_PATHMUSTEXIST|win32con.OFN_NOCHANGEDIR|win32con.OFN_EXPLORER)
            return name
        except win32gui.error:return ''

    def save_file(self,title,name,kind,suffix):
        try:
            name,_,_=win32gui.GetSaveFileNameW(hwndOwner=self.owner(),Title=title,File=name,DefExt=suffix,MaxFile=4096,
                Filter=f'{kind}\0*.{suffix}\0',Flags=win32con.OFN_OVERWRITEPROMPT|win32con.OFN_NOCHANGEDIR|win32con.OFN_EXPLORER)
            return name
        except win32gui.error:return ''

    def open_folder(self,title):
        from win32com.shell import shell,shellcon
        pythoncom.CoInitialize()
        try:
            dialog=pythoncom.CoCreateInstance(shell.CLSID_FileOpenDialog,None,pythoncom.CLSCTX_INPROC_SERVER,shell.IID_IFileOpenDialog)
            dialog.SetOptions(shellcon.FOS_PICKFOLDERS|shellcon.FOS_FORCEFILESYSTEM)
            dialog.SetTitle(title)
            try:dialog.Show(self.owner())
            except pythoncom.com_error:return ''
            return dialog.GetResult().GetDisplayName(shellcon.SIGDN_FILESYSPATH)
        finally:
            pythoncom.CoUninitialize()

    # --- Перетаскивание ------------------------------------------------------
    def drag(self,caption,peer=None):
        """Следит за мышью, пока держат кнопку. Возвращает точку сброса вне окна или None."""
        start=win32gui.GetCursorPos()
        moved=False
        try:
            while True:
                if win32api.GetAsyncKeyState(win32con.VK_ESCAPE)&0x8000:
                    if peer:peer.leave()
                    return None
                point=win32gui.GetCursorPos()
                primary=win32con.VK_RBUTTON if win32api.GetSystemMetrics(23) else win32con.VK_LBUTTON
                inside=self.own(point)
                if not win32api.GetAsyncKeyState(primary)&0x8000:
                    if inside or not moved:
                        if peer:peer.leave()
                        return None
                    return point
                moved=moved or max(abs(point[0]-start[0]),abs(point[1]-start[1]))>=4
                if inside:
                    if peer:peer.leave()
                    self.show_badge(None)
                else:
                    if peer:peer.hover()
                    text,ok=peer.hint if peer else ('',None)
                    self.show_badge(caption+('\n'+text if text else ''),point,ok)
                time.sleep(.016)
        finally:
            self.show_badge(None)

    def show_badge(self,text,point=None,ok=None):
        if text is None and self.badge is None:return
        def work():
            if text is None:
                if self.badge:self.badge[0].destroy()
                self.badge=None
                return
            colors=self.appearance.colors
            if self.badge is None:
                top=tk.Toplevel(self.root)
                top.withdraw()
                top.overrideredirect(True)
                top.attributes('-topmost',True)
                label=tk.Label(top,bg=colors['surface'],fg=colors['text'],font=self.appearance.font(10,True),padx=10,pady=5,justify='left')
                label.pack(padx=2,pady=2)
                top.update_idletasks()
                handle=win32gui.GetAncestor(top.winfo_id(),win32con.GA_ROOT)
                style=win32gui.GetWindowLong(handle,win32con.GWL_EXSTYLE)
                win32gui.SetWindowLong(handle,win32con.GWL_EXSTYLE,style|win32con.WS_EX_NOACTIVATE|win32con.WS_EX_TRANSPARENT)
                top.deiconify()
                self.badge=(top,label,handle)
            top,label,handle=self.badge
            if label['text']!=text:label.configure(text=text)
            top.configure(bg=colors['focus'] if ok is None else colors['accent'] if ok else colors['error'])
            win32gui.SetWindowPos(handle,win32con.HWND_TOPMOST,point[0]+15,point[1]+16,0,0,
                                  win32con.SWP_NOSIZE|win32con.SWP_NOACTIVATE)
        self.call(work)


class ManagerPeer:
    """Материал над «Менеджером проекта»: подсказка у курсора и сброс. Протокол — manager_link."""

    def __init__(self,material):
        import manager_link
        self.link,self.material=manager_link,material
        self.hint=('',None)
        self.active=self.busy=False
        self.over=None
        self.sent=0.

    def hover(self):
        self.active=True
        now=time.monotonic()
        if self.busy or now-self.sent<self.link.HOVER_PERIOD:return
        point=self.link.physical_cursor()
        if point is None:return
        self.busy,self.sent=True,now
        def work():
            answer=self.link.post('hover',point,self.material)
            self.busy=False
            if not self.active:return
            self.over=bool(answer and answer.get('over'))
            self.hint=(answer.get('text') or '',bool(answer.get('ok',True))) if self.over else ('',None)
        threading.Thread(target=work,daemon=True).start()

    def leave(self):
        if self.active:threading.Thread(target=self.link.post,args=('leave',None,None),daemon=True).start()
        self.active,self.over,self.hint=False,None,('',None)

    def drop(self):
        """Ответ менеджера или None, если курсор не над ним."""
        was,over=self.active,self.over
        self.active=False
        if not was:return None
        if over is False:
            self.link.post('leave',None,None)
            return None
        answer=self.link.post('drop',self.link.physical_cursor(),self.material)
        if not answer or not answer.get('over'):return None
        ok=bool(answer.get('ok'))
        return {'text':answer.get('text') or ('Материал передан в менеджер проекта.' if ok else 'Менеджер проекта не принял материал.'),
                'error':not ok}


def edge():
    import winreg
    for root in (winreg.HKEY_LOCAL_MACHINE,winreg.HKEY_CURRENT_USER):
        try:return winreg.QueryValue(root,r'SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe')
        except OSError:pass
    return shutil.which('msedge')


def paint_frame(profile,color,dark):
    """Шапка окна цветом темы. Иначе Windows красит активное окно своим цветом акцента."""
    path=profile/'Default'/'Preferences'
    try:
        values=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
        rgb=[int(color[i:i+2],16) for i in (1,3,5)]
        # Слишком светлый цвет Edge сам делает темнее и ярче; чуть приглушённый оставляет как есть.
        if not dark:rgb=[round(x*.91) for x in rgb]
        number=int('ff%02x%02x%02x'%tuple(rgb),16)-(1<<32)
        theme=values.setdefault('browser',{}).setdefault('theme',{})
        theme.update(color_scheme=2 if dark else 1,follows_system_colors=False,user_color=number,user_color2=number)
        values.setdefault('extensions',{}).setdefault('theme',{})['id']='user_color_theme_id'
        path.parent.mkdir(parents=True,exist_ok=True)
        fresh=path.with_suffix('.new')
        fresh.write_text(json.dumps(values,ensure_ascii=False),encoding='utf-8')
        fresh.replace(path)
    except (OSError,ValueError,AttributeError,TypeError):pass


def own_taskbar_icon(window):
    """Отдельная кнопка на панели задач со значком программы. Иначе Windows считает окно браузером и рисует значок Edge."""
    from win32com.propsys import propsys
    pythoncom.CoInitialize()
    try:
        store=propsys.SHGetPropertyStoreForWindow(window,propsys.IID_IPropertyStore)
        frozen=getattr(sys,'frozen',False)
        here=Path(__file__).resolve().parent
        command=[sys.executable] if frozen else [sys.executable,str(here/'web_app.py')]
        icon=sys.executable if frozen else here.parent/'OKBSP.ico'
        # Команда, имя и значок нужны, чтобы программу можно было закрепить на панели задач.
        for name,value in (('ID',APP_ID),('RelaunchCommand',subprocess.list2cmdline(command)),
                           ('RelaunchDisplayNameResource','Менеджер крепежа ОКБСП'),('RelaunchIconResource',f'{icon},0')):
            store.SetValue(propsys.PSGetPropertyKeyFromName('System.AppUserModel.'+name),propsys.PROPVARIANTType(value,pythoncom.VT_LPWSTR))
        store.Commit()
    except Exception:pass   # без значка программа работает как обычно


def own_profile():
    """Своя папка Edge для каждого открытого окна программы: обычный Edge не затрагивается."""
    for index in range(1,10):
        folder=local_settings.PROFILE/'Окно'/str(index)
        folder.mkdir(parents=True,exist_ok=True)
        handle=(folder/'занято.lock').open('a+b')
        try:
            handle.seek(0)
            msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
            return folder,handle
        except OSError:handle.close()
    raise RuntimeError('Открыто слишком много окон программы.')
