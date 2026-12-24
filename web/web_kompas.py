"""Команды КОМПАСа для страницы. Все выполняются в одном потоке, по очереди."""
import ctypes
import itertools
import math
import os
from pathlib import Path
import threading
import time

import win32api
import win32con
import win32gui
import win32process

import export_excel
import fasteners as f
import folder_drop
import folder_placement
import kompas_drop
import library as lib
import local_settings
import material_catalog
import materials
import notes
import part_view_canvas
import part_views
import personal
import personal_dialog
import seat
import web_data
import web_svg


def process(window):
    return win32process.GetWindowThreadProcessId(window)[1]


class Kompas:
    def __init__(self,catalog,desktop,executor):
        self.catalog,self.desktop,self.executor=catalog,desktop,executor
        self.messages=[]
        self.changes=[]
        # Окно размера и вопросы ждут ответа страницы: грани и детали хранятся здесь.
        self.pending={}
        self.tokens=itertools.count(1)
        self.progress=''

    def say(self,text,error=False,alert=False):
        self.messages.append({'text':text,'error':error,'alert':alert})
        del self.messages[:-20]

    def hold(self,**values):
        token=str(next(self.tokens))
        self.pending[token]=values
        for old in list(self.pending)[:-12]:del self.pending[old]
        return token

    def held(self,data):
        value=self.pending.pop(data['token'],None)
        f.require(value is not None,'Действие устарело. Повторите его.')
        return value

    @staticmethod
    def assembly():
        application=f.app()
        document=application.ActiveDocument
        f.require(document and document.DocumentType==5,'Сделайте сборку активной в КОМПАСе.')
        return application,document

    # --- Что вставить --------------------------------------------------------
    def operation(self,item,insert):
        """(папка настроек, действие, аргументы, наименование) для выбранной на странице позиции."""
        kind=item['kind']
        if kind=='family':
            family=self.catalog.families[item['folder']]
            d,l=item['d'],item['l']
            f.require(d in self.catalog.specs[item['folder']] and l in self.catalog.specs[item['folder']][d]['lengthsMm'],
                      'Такого размера нет в каталоге.')
            pair=self.catalog.pair(family,item)
            name=self.catalog.assembly_name(d,l,family,pair,True)
            if pair==materials.DEFAULT and name==f.name(d,l,family):
                return item['folder'],f.action,(d,l,insert,family),name
            return item['folder'],materials.use,(d,l,insert,family,pair,name),name
        if kind=='row':
            row=self.catalog.rows.get(item['row'])
            f.require(row,'Позиция изменилась. Выберите её заново.')
            name=self.catalog.row_name(row,True)
            choice=item.get('material')
            if choice and choice!=materials.FROM_MODEL:
                shared=materials.shared_choices().get(choice)
                f.require(shared,'Выберите материал из общей базы заново.')
                return item['folder'],materials.use_named_row,(row,name,insert,shared),''
            if name!=row['name']:return item['folder'],materials.use_named_row,(row,name,insert),''
            return item['folder'],lib.use,(row,insert),''
        key,config,values=self.own_card(item)
        return 'user:standard:'+key,personal.use,(key,config,values if insert else (),insert),''

    def own_card(self,item):
        key=item['key']
        config=self.catalog.own[key]
        if config.get('executions'):
            index=int(item.get('execution') or 0)
            if not item.get('parameterized'):return key,config,[index]
            config=personal.parameter_card(config,index)
        return key,config,[float(value) for value in item.get('values') or []]

    # --- Вставка -------------------------------------------------------------
    def open(self,data):
        _,action,args,_=self.operation(data['item'],False)
        return {'text':action(*args)}

    def insert(self,data):
        """Кнопка «Вставить в сборку»: винт садится по выделенным граням, если они есть."""
        return self.place(data['item'],self.faces(data['item']))

    def faces(self,item):
        """Выделенные в сборке плоскость и отверстие, если их хватает для посадки винта."""
        if item['kind']!='family':return None
        try:
            document=f.app().ActiveDocument
            found=seat.selected(document,bool(self.catalog.families[item['folder']].get('setPoint'))) if document and document.DocumentType==5 else None
            return found if found is not None and found.ready else None
        except Exception:return None

    def place(self,item,faces=None,target=None,window=None):
        if target is not None:
            active=f.app().ActiveDocument
            f.require(active and active.Reference==target,'Активная сборка изменилась. Перетащите позицию заново.')
        folder,action,args,name=self.operation(item,True)
        settings=folder_placement.inherited(folder_placement.read(),self.catalog.folders(folder))
        placement=folder_placement.Placement(settings,name) if settings or name else None
        token=folder_placement.CURRENT_INSERT.set(placement)
        try:
            with seat.seating(faces):result=action(*args)
        finally:
            folder_placement.CURRENT_INSERT.reset(token)
        window=window or int(f.app().MainWindowHandle)
        if faces is not None and faces.done:
            labels,errors=[],[faces.error] if faces.error else []
            if placement and placement.document:
                placement.count=faces.placed
                applied,failed=self.settle(placement)
                labels,errors=applied,errors+failed
            self.desktop.step_aside(window)
            return {'text':' · '.join([result,*labels,*errors]),'error':bool(errors),'alert':'\n'.join(errors)}
        self.desktop.step_aside(window)
        threading.Thread(target=self.confirm,args=(window,placement),daemon=True).start()
        if faces is not None and faces.error:
            return {'text':f'По граням не сел: {faces.error} {result}','error':True}
        return {'text':result}

    def settle(self,placement,wait=5):
        """Раздел, слой, цвет и наименование из настроек папки."""
        deadline=time.monotonic()+wait
        while True:
            try:
                application=f.app()
                document=application.ActiveDocument
                found=placement.candidates(document) if document and document.Reference==placement.document else []
                break_now=bool(found)
            except Exception as error:
                if time.monotonic()>deadline:return [],[f'Не удалось проверить вставку — {error}']
                found,break_now=[],False
            if break_now or time.monotonic()>deadline:break
            time.sleep(.15)
        if not found:return [],[]
        if len(found)>max(1,placement.count):return [],['Обнаружено несколько вставленных компонентов. Настройки не применены.']
        labels,errors=[],[]
        for part in found:
            applied,failed=placement.apply(application,document,part)
            labels.extend(text for text in applied if text not in labels)
            errors.extend(text for text in failed if text not in errors)
        return labels,errors

    def confirm(self,window,placement):
        """Первый щелчок в КОМПАСе ставит деталь: подтвердить его и применить настройки папки."""
        down=lambda key:win32api.GetAsyncKeyState(key)&0x8000
        deadline=time.monotonic()+180
        while time.monotonic()<deadline and down(win32con.VK_LBUTTON):time.sleep(.02)
        while time.monotonic()<deadline and not down(win32con.VK_LBUTTON):
            if down(win32con.VK_ESCAPE):return
            time.sleep(.02)
        while time.monotonic()<deadline and down(win32con.VK_LBUTTON):time.sleep(.02)
        if time.monotonic()>=deadline or not win32gui.IsWindow(window):return
        front,hit=win32gui.GetForegroundWindow(),win32gui.WindowFromPoint(win32gui.GetCursorPos())
        if not front or not hit or process(front)!=process(window) or process(hit)!=process(window):return
        win32api.keybd_event(win32con.VK_RETURN,0,0,0)
        win32api.keybd_event(win32con.VK_RETURN,0,win32con.KEYEVENTF_KEYUP,0)
        if not placement or not placement.document:return
        try:
            labels,errors=self.executor.submit(self.settle,placement).result()
            self.say(' · '.join(['Деталь вставлена',*labels,*errors]),bool(errors),bool(errors))
        except Exception as error:self.say(str(error),True)

    # --- Размер по отверстию -------------------------------------------------
    def specs(self,folder,sizes):
        """Размеры серии; sizes ограничивает их фильтрами подбора: {диаметр: [длины]}."""
        full=self.catalog.specs[folder]
        if not sizes:return full
        return {d:dict(full[d],lengthsMm=[l for l in full[d]['lengthsMm'] if l in lengths])
                for d,lengths in ((float(d),lengths) for d,lengths in sizes.items()) if d in full}

    def hole(self,data):
        """Что выделено в сборке и какой размер подходит. Модель только читается."""
        try:_,document=self.assembly()
        except RuntimeError as error:return {'ready':False,'text':str(error)}
        family=self.catalog.families[data['folder']]
        size,faces=seat.suggested(document,family,self.specs(data['folder'],data.get('sizes')))
        result={'ready':True,'seats':len(faces.every) if faces else 0}
        if size:result.update(d=size.d,l=size.length,note=size.note,warning=size.warning)
        return result

    def size_dialog(self,item,size,faces,target=None,window=None,export=None):
        family=self.catalog.families[item['folder']]
        lines=[size.note] if size else []
        if export is not None:lines.append(f'Файл сохранится в папку «{export.name or export}»')
        elif faces is None:lines.append('Место укажете щелчком в сборке')
        elif faces.others:lines.append(f'Винты сядут во все отверстия: {len(faces.every)}')
        else:lines.append('Винт сядет по выделенным граням')
        token=self.hold(item=item,faces=faces,target=target,window=window,export=export)
        return {'dialog':'size','token':token,'title':family['name'],'folder':item['folder'],'save':export is not None,
                'rows':[(d,sorted(row['lengthsMm'])) for d,row in sorted(self.catalog.specs[item['folder']].items())],
                'd':size.d if size else None,'l':size.length if size else None,'lines':lines,'warning':size.warning if size else ''}

    def accept(self,data):
        """Ответ окна размера или окна выбора исполнения."""
        held=self.held(data)
        item=dict(held['item'],**{key:data[key] for key in ('d','l') if key in data}) if 'choice' not in data else held['entries'][data['choice']]
        if held.get('export') is not None:return self.save_to(item,held['export'])
        return self.place(item,held.get('faces'),held.get('target'),held.get('window'))

    def picked(self,data):
        """«Вставить в сборку» в подборе: размер предлагается по выделенному отверстию."""
        item=data['item']
        application,document=self.assembly()
        size,faces=(None,None)
        if not data.get('exact'):
            size,faces=seat.suggested(document,self.catalog.families[item['folder']],self.specs(item['folder'],data.get('sizes')))
        if size is None and data.get('chosen'):return self.insert(data)
        return self.size_dialog(item,size,faces,document.Reference,int(application.MainWindowHandle))

    # --- Перетаскивание ------------------------------------------------------
    def entries(self,item):
        """Варианты позиции для окна выбора: (подпись, что вставить)."""
        if item['kind']=='own':
            config=self.catalog.own[item['key']]
            if config.get('executions'):
                return [(caption,dict(item,execution=index,parameterized=False,values=[]))
                        for index,caption in enumerate(personal.execution_labels(config))]
            if config.get('fields') and config.get('sizes'):
                return [(' × '.join(map(personal.format_value,sizes)),dict(item,values=list(sizes))) for sizes in config['sizes']]
            return [(config['name'],dict(item,values=[]))]
        folder=item['folder']
        rows=self.catalog.groups.get(folder,())
        result=[]
        for row in rows:
            if bool(row.get('hardware'))!=bool(item.get('hardware')):continue
            path=Path(row['path'])
            texts=(web_data.nominal(row) if row.get('d') else '',row['name'] or path.stem,'' if row.get('hardware') else path.name)
            result.append((' · '.join(filter(None,texts)),
                           {'kind':'row','folder':folder,'row':notes.model_key(row),'material':item.get('material')}))
        return result

    def drop(self,data,point):
        """Позицию отпустили вне окна программы: сборка КОМПАСа, папка или рабочий стол."""
        item=data['item']
        folder=folder_drop.folder_at(point)
        if folder is None:
            hit=win32gui.WindowFromPoint(point)
            application=f.app()
            window=win32gui.GetAncestor(hit,win32con.GA_ROOT) if hit else 0
            f.require(window and process(window)==process(int(application.MainWindowHandle)),
                      f'Перетащите {data["caption"]} в окно активной сборки КОМПАСа или в папку.')
            _,document=self.assembly()
        if data.get('exact'):
            # Тянули рисунок с карточки: размер или исполнение уже выбраны.
            return self.save_to(item,folder) if folder is not None else self.place(item,self.faces(item),document.Reference,window)
        if item['kind']=='family':
            if folder is not None:return self.size_dialog(item,None,None,export=folder)
            size,faces=seat.suggested(document,self.catalog.families[item['folder']],self.catalog.specs[item['folder']])
            asked=win32api.GetAsyncKeyState(win32con.VK_SHIFT)&0x8000
            if size is not None and not size.warning and faces is not None and not asked:
                return self.place(dict(item,d=size.d,l=size.length),faces,document.Reference,window)
            return self.size_dialog(item,size,faces,document.Reference,window)
        entries=self.entries(item)
        f.require(entries,'Для этой позиции нет доступных типоразмеров.')
        held=dict(entries=[entry for _,entry in entries],export=folder)
        if folder is None:held.update(target=document.Reference,window=window)
        return {'dialog':'entries','save':folder is not None,'token':self.hold(**held),'title':data['caption']+(f' → {folder.name}' if folder is not None else ''),
                'entries':[caption for caption,_ in entries]}

    def save_to(self,item,folder):
        _,action,args,_=self.operation(item,True)
        with f.saving_to_folder(folder):return {'text':action(*args)}

    # --- Лампочки прозрачности -----------------------------------------------
    @staticmethod
    def lamp_percent():
        value=local_settings.read(local_settings.PREFERENCES,{}).get('dragTransparency',70)
        return value if isinstance(value,int) and 1<=value<=99 else 70

    def lamp(self,point,solid):
        found=kompas_drop.display_target(point)
        if found is None:return {'text':'Перетащите лампочку на деталь в окне КОМПАСа.'}
        document,part=found
        title=part.Name or 'Деталь'
        if not solid:
            percent=self.lamp_percent()
            undo=kompas_drop.set_transparency(document,part,percent)
            result=f'прозрачность {percent}%'
        else:
            missing=[]
            undo,opacity=kompas_drop.restore_transparency(document,part,lambda name:self.opacity(name,missing))
            percent=round((1-opacity)*100)
            result=f'прозрачность {percent}%' if percent else 'непрозрачная'
            if document.DocumentType==5:result+=' (из файла детали)'
            elif missing and missing[0]:result+=f' (материала «{missing[0]}» нет в базе)'
            elif missing:result+=' (материал не назначен)'
            else:result+=f' ({part.Material})'
        if undo:self.remember(f'{result} → {title}',undo)
        return {'text':f'{title}: '+(result if undo else 'уже '+result)}

    @staticmethod
    def opacity(name,missing):
        key=name.strip().casefold()
        if key:
            for row in material_catalog.read()[1]:
                if 'density' in row and row['name'].strip().casefold()==key:return material_catalog.optical(row)['Transparency']
        missing.append(name.strip())
        return 1.

    # --- Отмена --------------------------------------------------------------
    def remember(self,caption,undo):
        self.changes.append((caption,undo))
        del self.changes[:-20]

    def undo_caption(self):
        return self.changes[-1][0] if self.changes else ''

    def undo(self,data):
        if not self.changes:return {}
        caption,action=self.changes[-1]
        if data.get('forget'):
            self.changes.pop()
            return {'text':'Действие убрано из списка отмены.'}
        try:result=action(True) if data.get('force') else action()
        except kompas_drop.ChangedSince as changed:
            return {'ask':f'{caption}\n\n{changed}\nВсё равно вернуть прежнее состояние?','path':'/undo','answer':{'force':True},
                    'title':'Отменить','no':'Отмена не выполнена'}
        except Exception as error:
            return {'ask':f'{caption}\n\n{error}\n\nУбрать это действие из списка отмены?','path':'/undo','answer':{'forget':True},
                    'title':'Отмена не выполнена','no':'Отмена не выполнена'}
        self.changes.pop()
        return {'text':f'Отменено: {caption}. {result}'.strip()}

    # --- Материал детали -----------------------------------------------------
    def material(self,row,point=None):
        """Назначить материал активной детали или детали под курсором."""
        f.require(row.get('density'),'Заполните плотность и сохраните материал.')
        if point is None:
            document,target=f.app().ActiveDocument,None
            f.require(document and document.DocumentType==4,'Активируйте деталь в КОМПАСе.')
        else:
            document=kompas_drop.part_document_at(point)
            target=None if document else kompas_drop.material_target(point)
            if document is None and target is None:return {'text':'Перетащите материал на деталь в окне КОМПАСа.'}
            if document:
                f.require(not document.PathName or not kompas_drop.in_library(document.PathName),
                          'Это файл библиотеки крепежа. Выберите материал в карточке крепежа перед вставкой.')
        part=f.doc3(document).TopPart if document else target.component
        token=self.hold(row=row,document=document,target=target)
        if kompas_drop.may_be_painted(part):
            return {'ask':'У тел и граней этой детали могут быть свои цвета, они закрывают цвет материала.\n\n'
                          'Перекрасить их тоже? Прежние цвета будут потеряны. На сложной модели это займёт время.',
                    'title':'Назначить материал','path':'/material/assign','answer':{'token':token,'repaint':True},
                    'decline':{'token':token,'repaint':False}}
        return self.assign({'token':token,'repaint':False})

    def assign(self,data):
        held=self.held(data)
        row,document,target=held['row'],held['document'],held['target']
        lost=lambda count:f'\nНе перекрашено тел и граней: {count}' if count else ''
        if document:
            failed,undo=kompas_drop.assign_to_document(document,row,material_catalog.assign,data['repaint'])
            self.remember(f'{row["name"]} → {document.Name}',undo)
            return {'text':'Назначено · '+document.Name+'\nСохраните деталь в КОМПАСе.'+lost(failed)}
        shown,failed,undo=kompas_drop.assign_material(target,row,material_catalog.assign,data['repaint'])
        self.remember(f'{row["name"]} → {target.name}',undo)
        return {'text':f'Назначено · {target.name}\nБыло: {target.material or "не задан"}\n'
                       +('Файл детали сохранён.' if shown else 'Файл детали сохранён. Перестройте сборку в КОМПАСе.')+lost(failed)}

    # --- Настройки вставки из папки ------------------------------------------
    def placement(self,data):
        settings=folder_placement.read()
        item=data['item']
        layers=[]
        try:
            document=f.app().ActiveDocument
            if document and document.DocumentType==5:
                layers=list(dict.fromkeys(layer.Name for layer in folder_placement.existing_layers(document) if layer.Name))
        except Exception:pass
        return {'current':settings.get(item,{}),'parents':folder_placement.inherited(settings,self.catalog.folders(item)[1:]),
                'sections':folder_placement.SECTIONS,'layers':layers,'byLayer':folder_placement.COLOR_BY_LAYER}

    @staticmethod
    def save_placement(data):
        folder_placement.write(data['item'],data['settings'],data['expected'])
        return {'text':'Настройки вставки сохранены.'}

    # --- Свои модели ---------------------------------------------------------
    def own_preview(self,data):
        """Два вида модели. Сначала из готовых, иначе КОМПАС строит их заново."""
        key,config,values=self.own_card(data['item'])
        cached=bool(data.get('cached'))
        if values and not config.get('executions'):values=next((row for row in config['sizes'] if row==values),values)
        views=personal.preview(key,config,values,tuple(data['views']),cached_only=cached)
        return self.views_svg(views,data)

    def row_preview(self,data):
        import preview_cache
        row=self.catalog.rows[data['row']]
        path=(f.ROOT/row['path']).resolve()
        f.require(path.is_relative_to(lib.MODELS.resolve()),'Модель вне папки библиотеки')
        variant=dict(i=row['i'],name=row['name']) if row.get('i') is not None else None
        build=None if data.get('cached') else lambda:personal.build_preview(path,[],part_views.DEFAULT,variant)
        return self.views_svg(preview_cache.get(path,variant or [],part_views.DEFAULT,build),data)

    @staticmethod
    def views_svg(views,data):
        if views is None:return {'svg':None}
        grams=views[0].get('massGrams')
        mass='Масса —'
        if grams:mass='Масса '+(f'{grams:.3f}'.rstrip('0').rstrip('.').replace('.',',') if grams>=.001 else '< 0,001')+' г'
        return {'mass':mass,'svg':web_svg.drawing(data['width'],data['height'],data.get('zoom',1),
            lambda canvas,colors,px,font:part_view_canvas.paint(canvas,views,colors,px,font),bool(data.get('mini')))}

    def inspect_own(self,data):
        """Прочитать переменные и исполнения модели перед настройкой карточки."""
        key,parent=data.get('key'),data.get('parent') or personal.DEFAULT_SECTION
        config=self.catalog.own.get(key) if key else None
        template=personal.template_path(key) if key else None
        linked=template is not None and template.is_file()
        source=template if linked else Path(data['source'])
        base={'key':key,'parent':parent,'source':str(source),'materials':[materials.label(pair) for pair in materials.PERSONAL],
              'title':'Настроить модель' if key else 'Добавить свою модель'}
        if linked and config.get('executions') and not data.get('refresh'):
            card=personal.parameter_card(config,int(data.get('execution') or 0))
            variables=personal.execution_variables(source,card)
            f.require(variables,'У выбранного исполнения нет свободных числовых переменных.')
            return dict(base,mode='form',variables=variables,config=self.form(card),token=self.hold(config=card))
        variables,executions=personal.inspect(source,include_executions=True)
        if executions or (config and config.get('executions')):
            f.require(executions,'В модели больше нет нескольких исполнений.')
            changed=bool(config and config.get('parameterSets') and
                         (executions!=config.get('executions') or variables!=config.get('executionMarks')))
            return dict(base,mode='executions',count=len(executions),changed=changed,name=config['name'] if config else source.stem,
                        token=self.hold(config=config,executions=executions,marks=variables,changed=changed))
        initial=config
        if config is not None and not linked:
            initial=dict(config,fields=[{'variable':n,'label':tag} for n,tag in (('d','Резьба, мм'),('L','Длина, мм')) if n in variables])
            initial['sizes']=[[variables[field['variable']] for field in initial['fields']]] if initial['fields'] else []
        return dict(base,mode='form',variables=variables,config=self.form(initial) if initial else None,
                    name=source.stem,token=self.hold(config=initial))

    @staticmethod
    def form(config):
        pair=tuple(config.get('material') or materials.PERSONAL[0])
        return {'name':config['name'],'fields':config['fields'],'sizes':config['sizes'],'assemblyName':config.get('assemblyName',''),
                'material':materials.label(pair),'base':bool(config.get('baseExecution'))}

    def save_own(self,data):
        held=self.pending.get(data['token'])
        f.require(held is not None,'Окно устарело. Откройте настройку заново.')
        config,source=held.get('config'),Path(data['source'])
        title=data['name'].strip()
        f.require(title,'Укажите название модели.')
        if 'executions' in held:
            card=dict(config or {},name=title,parent=data['parent'],fields=[],sizes=[],executions=held['executions'],executionMarks=held['marks'])
            if held['changed']:card.pop('parameterSets',None)
        else:
            fields=[{'variable':x['variable'],'label':x['label'].strip() or x['variable']} for x in data['fields']]
            f.require(len({x['variable'] for x in fields})==len(fields),'Выберите разные переменные.')
            f.require(not (config and config.get('baseExecution') and not fields),'Выберите хотя бы одну переменную.')
            f.require(len(fields)<=8,'Можно выбрать не больше восьми переменных.')
            total=math.prod(len(set(x['values'].replace(';',' ').split())) for x in data['fields'])
            f.require(total<=20000,f'Получается {total} сочетаний. Оставьте не больше 20 000: сократите списки значений.')
            sizes=(personal.parse_sizes(data['pairs'],2) if data.get('paired') and len(fields)==2
                   else personal_dialog.dimension_values([(x['variable'],x['values']) for x in data['fields']]))
            card=dict(config or {},name=title,fields=fields,sizes=sizes,assemblyName=data['assemblyName'].strip(),parent=data['parent'])
            pair={materials.label(pair):pair for pair in materials.PERSONAL}[data['material']]
            if pair[0]==materials.FROM_MODEL:card.pop('material',None)
            else:card['material']=pair
        key=personal.save(source,card,data.get('key'))
        self.pending.pop(data['token'],None)
        self.catalog.refresh()
        return {'item':'user:standard:'+key,'text':'Модель сохранена.','parameterized':bool(card.get('baseExecution'))}

    # --- Библиотека и Excel --------------------------------------------------
    def scan(self,_=None):
        """Актуализация: прежний отчёт, но в этом же окне."""
        def progress(name):self.progress=name
        try:
            data=lib.scan(progress)
            try:notes.sync(data)
            except Exception as error:data['warnings'].append('Не удалось дополнить таблицу подсказок. '+str(error))
        finally:self.progress=''
        self.catalog.refresh()
        records=data['files'].values()
        lines=[f'Встроенные винты — типоразмеров: {sum(len(r["lengthsMm"]) for family in f.FAMILIES.values() for r in family["files"])}',
               f'Добавленных файлов в базе: {len(records)}',f'Позиций в этих файлах: {sum(len(r["rows"]) for r in records)}']
        warnings=data['warnings']
        if warnings:lines+=['',*warnings[:5],*([f'Ещё сообщений: {len(warnings)-5}'] if len(warnings)>5 else [])]
        return {'text':'Библиотека обновлена.','report':'\n'.join(lines),'warning':bool(warnings)}

    def collect(self,_=None):
        document=f.app().ActiveDocument
        rows=export_excel.collect(document)
        return document.Name,rows

    def excel(self,name,rows):
        if not rows:return {'text':'Крепёж в сборке не найден.','alert':'Крепёж в сборке не найден.'}
        target=self.desktop.save_file('Сохранить крепёж сборки',Path(name).stem+' — крепёж.xlsx','Книга Excel','xlsx')
        if not target:return {}
        count=export_excel.save_xlsx(target,name,rows)
        text=f'Excel сохранён · позиций: {count} · штук: {sum(row[3] for row in rows)}'
        try:os.startfile(target)
        except OSError as error:return {'text':text,'alert':f'{target}\nWindows не смогла открыть файл: {error}'}
        return {'text':text}


def key_state(name):
    return bool(ctypes.windll.user32.GetAsyncKeyState(name)&0x8000)
