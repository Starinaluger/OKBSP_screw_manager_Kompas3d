"""Менеджер крепежа ОКБСП с окном на HTML.

Python отдаёт страницу только этому компьютеру, окно показывает Edge из Windows.
Каталог, подбор, посадка и запись в КОМПАС — те же модули, что у прежнего окна.
"""
from concurrent.futures import ThreadPoolExecutor
import base64
import ctypes
import os
from pathlib import Path
import shutil
import sys
import tempfile
import threading

for folder in (Path(__file__).resolve().parent,Path(__file__).resolve().parents[1]):
    if str(folder) not in sys.path:sys.path.insert(0,str(folder))
try:ctypes.windll.shcore.SetProcessDpiAwareness(1)
except (AttributeError,OSError):pass

import local_settings
from web_host import PAGE, Host, VERSION, recent, remember, step
import web_offline

step('Запуск',True)
if web_offline.problem():
    step('База не найдена: '+(local_settings.selected_root() or 'папка не выбрана'))
    if __name__=='__main__':web_offline.Offline().run()
local_settings.start()
step('База найдена')
import pythoncom

import fasteners as f
import project_files
import web_data
from web_desktop import ManagerPeer
from web_kompas import Kompas
from web_materials import Materials

SOUNDS=local_settings.PROFILE/'Звук'
SOUND_NAME='щелчок'
OWN_CLICK=PAGE/'sound'/'click.wav'   # звучит, пока человек не положил свой файл
SOUND_TYPES=('.wav','.mp3','.ogg')
VOLUMES=tuple(range(5,101,5))
NOTE_SIZES=(0,12,13,14,15,16,18,20,22,24)
OPTIONS={'noteSize':NOTE_SIZES,'sound':(True,False),'soundVolume':VOLUMES,'windowPosition':('pointer','center'),'inheritTreeColors':(True,False),project_files.OPTION:(True,False)}


class App(Host):
    def __init__(self):
        super().__init__()
        remember(f.ROOT)
        # КОМПАС вызывается из одного потока, по одной команде. Каталог не ждёт КОМПАСа.
        self.kompas_thread=ThreadPoolExecutor(1,initializer=pythoncom.CoInitialize)
        self.data_thread=ThreadPoolExecutor(1)
        self.catalog=web_data.Catalog()
        self.materials=Materials()
        self.kompas=Kompas(self.catalog,self.desktop,self.kompas_thread)
        self.uploads=Path(tempfile.mkdtemp(prefix='okbsp-'))
        step('Каталог прочитан')
        c,k,m=self.catalog,self.kompas,self.materials
        self.data={'/catalog':c.payload,'/card':c.card,'/drawing':c.drawing,'/tree/save':c.save_tree,'/hidden/save':c.save_hidden,
            '/tabs/save':c.save_tabs,'/caption/open':c.open_caption,'/caption/save':c.save_caption,'/name/open':c.open_name,
            '/name/save':c.save_name,'/components':c.components,'/components/save':c.save_component,'/components/rename':c.rename_component,
            '/own/views':c.own_views,'/own/describe':c.describe_own,'/own/remove':c.remove_own,'/own/section':c.add_section,
            '/swatches':web_data.palette,'/swatches/save':c.save_swatches,'/watch':self.watch,
            '/materials':m.tree,'/materials/search':m.search,'/materials/details':m.details,'/materials/toggle':m.toggle,
            '/materials/save':m.save,'/materials/move':m.move,'/materials/shift':m.shift,'/materials/duplicate':m.duplicate,
            '/materials/doomed':m.doomed,'/materials/remove':m.remove,'/materials/choices':m.choices}
        self.commands={'/open':k.open,'/insert':k.insert,'/hole':k.hole,'/picked':k.picked,'/accept':k.accept,'/undo':k.undo,
            '/placement':k.placement,'/placement/save':k.save_placement,'/own/preview':k.own_preview,'/row/preview':k.row_preview,
            '/own/inspect':k.inspect_own,'/own/save':k.save_own,'/scan':k.scan,'/material/assign':k.assign}
        self.direct={'/start':self.start,'/drag':self.drag,'/excel':self.excel,'/material/apply':self.apply_material,
            '/theme':lambda data:self.desktop.choose_theme(data.get('choice')),'/theme/editor':lambda _:self.desktop.theme_editor(),
            '/theme/save':self.desktop.edit_theme,'/pin':lambda data:{'pinned':self.desktop.pin(data['value'])},
            '/size':lambda data:self.desktop.remember_size(data) or {},'/settings':self.settings,'/settings/set':self.set_option,
            '/settings/zoom':self.set_zoom,'/settings/browse':self.browse,'/settings/library':self.set_library,
            '/sound':self.sound,'/sound/folder':self.sound_folder,'/lamp/percent':self.set_lamp,'/own/pick':self.pick_model,'/own/help':self.help,'/own/previews':self.previews}

    # --- Запуск и слежение ---------------------------------------------------
    def start(self,_=None):
        views=local_settings.read(web_data.VIEWS,{})
        import part_views
        return {'theme':self.desktop.call(self.desktop.theme),'themes':self.desktop.call(self.desktop.themes),'zoom':self.desktop.zoom(),'lamp':self.kompas.lamp_percent(),
                'noteSize':self.note_size(),'version':VERSION,'treeWidth':self.desktop.size.get('tree',270),'blocks':dict({'note':0,'dials':0,'under':0},**self.desktop.size.get('blocks',{})),'views':views if isinstance(views,dict) else {},
                'viewNames':[*part_views.VIEWS],'sectionNames':[*part_views.SECTIONS],'viewDefault':part_views.DEFAULT}

    def watch(self,data):
        """Раз в секунду: что изменилось в общей базе и чем закончились команды."""
        changed=self.catalog.refresh()
        messages,self.kompas.messages=self.kompas.messages,[]
        stamp=None
        if data.get('model') in self.catalog.own:
            try:
                info=f.ROOT.joinpath(web_data.personal.template_path(data['model'],self.catalog.own[data['model']])).stat()
                stamp=[info.st_size,info.st_mtime_ns]
            except OSError:pass
        return {'version':self.catalog.version,'changed':changed,'messages':messages,'undo':self.kompas.undo_caption(),
                'progress':self.kompas.progress,'zoom':self.desktop.zoom(),'model':stamp,'sound':self.sound_file()[1]}

    def previews(self,data):
        """Готовый рисунок отдаётся сразу, даже если КОМПАС занят другой командой."""
        action=self.kompas.row_preview if data.get('row') else self.kompas.own_preview
        return self.data_thread.submit(action,dict(data,cached=True)).result()

    # --- Перетаскивание ------------------------------------------------------
    def drag(self,data):
        kind=data['kind']
        peer=row=None
        if kind=='material':
            row=self.data_thread.submit(self.materials.ready,{'id':data['id']}).result()
            peer=ManagerPeer(self.data_thread.submit(self.materials.manager,data['id']).result())
        point=self.desktop.drag(data['caption'],peer)
        if point is None:return {'inside':True}
        if kind=='material':
            answer=peer.drop()
            return answer or self.kompas_thread.submit(self.kompas.material,row,point).result()
        if kind in ('lamp','solid'):return self.kompas_thread.submit(self.kompas.lamp,point,kind=='solid').result()
        return self.kompas_thread.submit(self.kompas.drop,data,point).result()

    def apply_material(self,data):
        row=self.data_thread.submit(self.materials.ready,data).result()
        return self.kompas_thread.submit(self.kompas.material,row).result()

    def excel(self,_):
        return self.kompas.excel(*self.kompas_thread.submit(self.kompas.collect).result())

    # --- Настройки -----------------------------------------------------------
    def settings(self,_=None):
        values=local_settings.read(local_settings.PREFERENCES,{})
        return {'library':str(f.ROOT),'recent':[path for path in recent() if path!=str(f.ROOT)],'copy':project_files.enabled(),'folder':project_files.FOLDER,
                'position':local_settings.window_position(),'inherit':bool(values.get('inheritTreeColors',False)),
                'monitors':self.desktop.monitors(),'zooms':local_settings.ZOOMS,'noteSizes':NOTE_SIZES,'noteSize':self.note_size()}

    @staticmethod
    def note_size():
        values=local_settings.read(local_settings.PREFERENCES,{})
        value=values.get('noteSize') if isinstance(values,dict) else 0
        return value if value in NOTE_SIZES else 0

    @staticmethod
    def set_option(data):
        f.require(data['name'] in OPTIONS and data['value'] in OPTIONS[data['name']],'Неизвестная настройка.')
        local_settings.set_option(data['name'],data['value'])
        return {}

    # --- Щелчок барабанов ----------------------------------------------------
    @staticmethod
    def sound_file():
        """(файл, метка для слежения). Проводник прячет расширения, поэтому «Щелчок.wav.wav» тоже подходит."""
        try:
            for path in sorted(SOUNDS.iterdir()):
                if path.name.casefold().split('.')[0].strip()==SOUND_NAME and path.suffix.lower() in SOUND_TYPES:
                    info=path.stat()
                    return path,f'{path.name}|{info.st_size}|{info.st_mtime_ns}'
        except OSError:pass
        return None,''

    def sound(self,_=None):
        values=local_settings.read(local_settings.PREFERENCES,{})
        values=values if isinstance(values,dict) else {}
        volume=values.get('soundVolume')
        path,stamp=self.sound_file()
        name=path.name if path else ''
        path=path or OWN_CLICK
        problem,data='',''
        if path:
            try:
                if path.stat().st_size>5_000_000:problem='Файл слишком большой, нужен короткий звук.'
                else:data=base64.b64encode(path.read_bytes()).decode('ascii')
            except OSError:problem='Файл занят другой программой.'
        return {'on':values.get('sound',True) is not False,'volume':volume if volume in VOLUMES else 50,
                'name':name,'stamp':stamp,'problem':problem,'data':data}

    @staticmethod
    def sound_folder(_=None):
        SOUNDS.mkdir(parents=True,exist_ok=True)
        os.startfile(str(SOUNDS))
        return {}

    def set_zoom(self,data):
        values=local_settings.read(local_settings.PREFERENCES,{}).get('displayScale',{})
        values=dict(values) if isinstance(values,dict) else {}
        values.update({device:value for device,value in data['values'].items() if value in local_settings.ZOOMS})
        local_settings.set_option('displayScale',values)
        return {'zoom':self.desktop.zoom(),'text':'Масштаб применён.'}

    def set_lamp(self,data):
        value=int(data['value'])
        f.require(1<=value<=99,'Укажите процент от 1 до 99.')
        local_settings.set_option('dragTransparency',value)
        return {'lamp':value}

    def set_library(self,data):
        f.require(data['path'].strip(),'Укажите папку библиотеки.')
        chosen=local_settings.library_root(data['path'].strip())
        if chosen==f.ROOT:return {'text':'Эта библиотека уже подключена.'}
        self.restart({'library':str(chosen)})
        return {'text':'Библиотека подключена, открывается новое окно.'}

    # --- Свои модели ---------------------------------------------------------
    def pick_model(self,_):
        return {'path':self.desktop.open_file('Выбрать модель КОМПАСа','Деталь КОМПАС-3D','*.m3d')}

    @staticmethod
    def help(_):
        try:os.startfile(str(f.ROOT/'База данных'/'Как привязать модель.md'))
        except OSError:
            return {'alert':'Сохраните деталь .m3d с одним исполнением. Создайте числовые глобальные переменные d и L и привяжите к ним '
                            'размеры. Здесь выберите эти переменные и в каждой строке задайте значения через пробел. '
                            'Библиотечная копия будет в папке выбранного раздела.'}
        return {}

    def upload(self,name,body):
        """Файл, брошенный в окно: браузер отдаёт содержимое, но не путь."""
        name=Path(name.replace('\\','/')).name
        f.require(name.casefold().endswith('.m3d'),'Перетащите файл детали .m3d.')
        folder=self.uploads/secrets.token_hex(4)
        folder.mkdir()
        (folder/name).write_bytes(body)
        return {'path':str(folder/name)}

    # --- Запросы -------------------------------------------------------------
    def answer(self,path,data):
        if path in self.direct:return self.direct[path](data)
        if path in self.data:return self.data_thread.submit(self.guarded,self.data[path],data).result()
        return self.kompas_thread.submit(self.commands[path],data).result()

    def finish(self,result):
        """Команда спросила размер или исполнение: показать окно у курсора и выполнить ответ."""
        if not result.get('dialog'):return result
        choice=self.desktop.ask(result)
        if choice is None:return {}
        return self.kompas_thread.submit(self.kompas.accept,dict(choice,token=result['token'])).result()

    def paths(self):
        return self.direct.keys()|self.data.keys()|self.commands.keys()

    def closed(self):
        shutil.rmtree(self.uploads,ignore_errors=True)

    def guarded(self,action,data):
        with self.catalog.lock:return action(data)



if __name__=='__main__':
    App().run()
