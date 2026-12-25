"""Окно программы и сервер для него. Базы крепежа здесь нет: окно открывается и без неё."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import socketserver
import subprocess
import sys
import threading
import time
from urllib.parse import unquote

import win32con
import win32gui

import local_settings
from web_desktop import Desktop

VERSION='4.0 · проба'
HERE=Path(__file__).resolve().parent
PAGE=HERE/'page'
IMAGES=HERE if getattr(sys,'frozen',False) else HERE.parent   # в exe значок лежит рядом с программой
TYPES={'.html':'text/html; charset=utf-8','.css':'text/css; charset=utf-8','.js':'text/javascript; charset=utf-8',
       '.png':'image/png','.ico':'image/x-icon'}
STARTED=time.monotonic()
LOG=local_settings.PROFILE/'Запуск.log'
RECENT='libraries'


def step(text,first=False):
    """Журнал последнего запуска: видно, на чём он остановился."""
    try:
        LOG.parent.mkdir(parents=True,exist_ok=True)
        with LOG.open('w' if first else 'a',encoding='utf-8') as log:
            log.write(f'{time.strftime("%d.%m.%Y %H:%M:%S")}  {time.monotonic()-STARTED:6.1f} с  {text}\n')
    except OSError:pass


def recent():
    """Папки баз, которые уже подключали: последняя первой."""
    values=local_settings.read(local_settings.PREFERENCES,{})
    found=values.get(RECENT) if isinstance(values,dict) else None
    return [path for path in found if isinstance(path,str)] if isinstance(found,list) else []


def remember(root):
    paths=[str(root),*(path for path in recent() if path.casefold()!=str(root).casefold())][:5]
    if paths!=recent():
        try:local_settings.set_option(RECENT,paths)
        except OSError:pass


class Host:
    page='index.html'

    def __init__(self):
        self.token=secrets.token_urlsafe(24)
        self.desktop=Desktop()

    def look(self):
        return {'theme':self.desktop.call(self.desktop.theme),'zoom':self.desktop.zoom(),'version':VERSION}

    def paths(self):
        return ()

    def finish(self,result):
        return result

    def closed(self):
        pass

    def restart(self,options):
        """Запомнить настройки и открыть программу заново. Не запустилась — вернуть прежние."""
        previous=local_settings.read(local_settings.PREFERENCES,{})
        for name,value in options.items():local_settings.set_option(name,value)
        try:
            subprocess.Popen([sys.executable] if getattr(sys,'frozen',False) else [sys.executable,str(HERE/'web_app.py')])
        except OSError:
            local_settings.write(local_settings.PREFERENCES,previous)
            raise
        if self.desktop.window:win32gui.PostMessage(self.desktop.window,win32con.WM_CLOSE,0,0)

    def browse(self,_=None):
        return {'path':self.desktop.open_folder('Выберите папку базы ОКБСП или папку «Модели»')}

    def serve(self):
        app=self

        class Handler(BaseHTTPRequestHandler):
            protocol_version='HTTP/1.1'

            def log_message(self,*args):pass

            def local(self):
                # Чужая страница в браузере не должна управлять КОМПАСом.
                return self.headers.get('Host')==f'127.0.0.1:{self.server.server_port}'

            def reply(self,body,kind,status=200):
                self.send_response(status)
                self.send_header('Content-Type',kind)
                self.send_header('Content-Length',str(len(body)))
                self.send_header('Cache-Control','no-store')
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                path=self.path
                if self.local():
                    if path=='/?'+app.token:return self.reply((PAGE/app.page).read_bytes(),TYPES['.html'])
                    if path=='/icon.ico':return self.reply((IMAGES/'OKBSP.ico').read_bytes(),TYPES['.ico'])
                    if path=='/cat.png':return self.reply((IMAGES/'cat64.png').read_bytes(),TYPES['.png'])
                    asset=PAGE/path.lstrip('/')
                    if asset.parent==PAGE and asset.suffix in ('.css','.js') and asset.is_file():
                        return self.reply(asset.read_bytes(),TYPES[asset.suffix])
                self.reply(b'','text/plain',404)

            def do_POST(self):
                body=self.rfile.read(int(self.headers.get('Content-Length') or 0))
                if not self.local() or self.headers.get('X-Token')!=app.token or not (self.path in app.paths() or self.path=='/upload'):
                    return self.reply(b'{}','application/json',403)
                try:
                    if self.path=='/upload':result=app.upload(unquote(self.headers.get('X-Name') or ''),body)
                    else:result=app.finish(app.answer(self.path,json.loads(body or b'{}')) or {})
                except Exception as error:
                    result={'error':True,'text':str(error) or type(error).__name__}
                    if '--serve' in sys.argv:
                        import traceback
                        traceback.print_exc()
                try:self.reply(json.dumps(result,ensure_ascii=False).encode('utf-8'),'application/json; charset=utf-8')
                except OSError:pass

        class Server(ThreadingHTTPServer):
            def server_bind(self):
                # Стандартный сервер спрашивает у DNS имя 127.0.0.1: без сети запуск ждал бы ответа.
                socketserver.TCPServer.server_bind(self)
                self.server_name,self.server_port=self.server_address[:2]

            def handle_error(self,request,address):
                # Закрытое окно обрывает соединения: это не ошибка.
                if not isinstance(sys.exc_info()[1],OSError):super().handle_error(request,address)

        self.server=Server(('127.0.0.1',0),Handler)
        self.server.daemon_threads=True
        threading.Thread(target=self.server.serve_forever,daemon=True).start()
        return f'http://127.0.0.1:{self.server.server_port}/?{self.token}'

    def run(self):
        address=self.serve()
        step('Страница готова')
        failed=[]
        def window():
            try:
                self.desktop.open(address)
                if self.desktop.process is None:
                    step('Окно открыто в браузере по умолчанию')
                    return
                step('Окно открыто' if self.desktop.window else 'Окно Edge не появилось за 20 с')
                self.desktop.process.wait()
            except Exception as error:
                step('Ошибка: '+str(error))
                failed.append(str(error))
            self.desktop.root.after(0,self.desktop.root.quit)
        if '--serve' in sys.argv:print(address,flush=True)
        else:threading.Thread(target=window,daemon=True).start()
        self.desktop.root.mainloop()
        self.closed()
        if failed:
            from tkinter import messagebox
            messagebox.showerror('Менеджер крепежа ОКБСП',failed[0])
        # Поток слежения за щелчком может ещё ждать: закрываем программу сразу.
        os._exit(0)
