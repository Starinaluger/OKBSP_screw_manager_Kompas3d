"""Каталог, подписи, подсказки и личные настройки для страницы. КОМПАС здесь не нужен."""
import hashlib
from pathlib import Path
import re
import threading

import component_names
import fasteners as f
import hardware_preview
import library as lib
import local_settings
import materials
from model_mass import GRAMS
import notes
import personal
import screw_preview
import standard_captions as captions
from tree_preferences import DEFAULT_SWATCHES, HEX_COLOR, PRESETS, SWATCH_FILE, swatches
import web_svg

SPECIAL=':additional'
PLANNED={'Гайки/DIN 934':'Шестигранная гайка','Гайки/DIN 439':'Низкая шестигранная гайка',
         'Гайки/DIN 985':'Самоконтрящаяся гайка с неметаллической вставкой'}
KIND_CAPTIONS={'ГОСТ 10450-78':'Уменьшенная шайба','ГОСТ 11371-78':'Плоская шайба',
    'ГОСТ 6958-78':'Увеличенная шайба','ГОСТ 6402-70':'Пружинная шайба','ГОСТ 3128-70':'Цилиндрический штифт',
    'DIN 934':'Шестигранная гайка','DIN 439':'Низкая гайка','DIN 985':'Самоконтрящаяся гайка',
    'ГОСТ Р ИСО 4014-2013':'Неполная резьба','ГОСТ Р ИСО 4017-2013':'Полная резьба'}
POINTS={'flat':'Плоский конец','cone':'Конический конец','dog':'Цилиндрический конец','cup':'Засверленный конец'}
LIBRARY_ID=hashlib.sha256(str(f.ROOT.resolve()).casefold().encode('utf8')).hexdigest()[:20]
HIDDEN=local_settings.PROFILE/('Скрытые папки-'+LIBRARY_ID+'.json')
TREE=local_settings.local_file('Дерево.json')
TABS=local_settings.PROFILE/'Закреплённые вкладки.json'
VIEWS=local_settings.local_file('Виды своих моделей.json')


LOST='Нет связи с базой. Проверьте Яндекс Диск или выберите другую папку в настройках.'

# «Сверло Ø2,5 мм» — подпись и значение; так же делит подсказку страница (facts в cards.js).
FACT=re.compile(r'(\D.*?)\s+[≤≥≈]?\s*[Ø⌀∅MМTТRS]?\s*\d.*')


def fact_labels(notes_text):
    """Подписи всех размеров серии: у каждого размера одни и те же ячейки на одних местах."""
    found=[]
    for text in set(notes_text):
        parts=[part.strip() for part in re.split(r'\s+[·•]\s+|\n',text) if part.strip() and not MOMENT_LINE.fullmatch(part.strip())]
        matches=[FACT.fullmatch(part) for part in parts]
        if len(parts)>1 and all(matches):found.append([match[1] for match in matches])
    labels=[]
    for names in sorted(found,key=lambda names:(-len(names),names)):
        labels+=[name for name in names if name not in labels]
    return labels


def normalize(text):
    return ''.join(text.casefold().translate(str.maketrans('мх×,','mxx.')).split())


def shape(family):
    if family.get('setPoint'):return 'Без головки'
    if family.get('headType'):return family['headType']
    if family.get('countersunk'):return 'Потайная'
    return 'Полукруглая' if any(row.get('radiusMm') for row in family['files']) else 'Цилиндр'


def drive(family):
    return 'Крест' if family.get('crossSocket') else 'HEX' if family.get('hexSocket') else 'TORX'


def screw_folder(family):
    if 'sourceFolder' in family:return family['folder'].rpartition('/')[0]
    if family.get('setPoint'):return 'Установочные винты'
    return 'Винты/Винты '+('PH' if family.get('crossSocket') else 'Hex' if family.get('hexSocket') else 'Torx')


def prefix(row):
    return 'Ø' if row.get('hardware',{}).get('kind')=='pin' else 'М'


def nominal(row):
    if not row['d']:return '—'
    return prefix(row)+lib.fmt(row['d'])+('×'+lib.fmt(row['length']) if row['length'] else '')


# Строка таблицы «Подсказки.md»: наибольший момент для класса 70.
MOMENT_LINE=re.compile(r'Момент [AА]4-70(?:,?\s*сухая резьба)?\s*≤\s*(\d+(?:[.,]\d+)?)\s*Н·м',re.IGNORECASE)


class Catalog:
    def __init__(self):
        self.lock=threading.RLock()
        self.version=0
        self.warning=''
        self.lost=False
        self.load()

    # --- Чтение --------------------------------------------------------------
    def load(self):
        self.version+=1
        self.warning=''
        self.stamps=self.read_stamps()
        try:
            index=lib.read_index()
            self.groups=lib.entries(index)
            copies=lib.copied_families(index)
            self.sections=personal.sections()
            self.own=personal.load()
        except (ValueError,KeyError,OSError) as error:
            self.groups,copies=getattr(self,'groups',{}),{}
            self.sections,self.own=getattr(self,'sections',{}),getattr(self,'own',{})
            self.warning='Индекс библиотеки не прочитан. Повторите актуализацию. '+str(error)
        self.families={**f.FAMILIES,**copies}
        self.copies=copies
        self.specs={key:{row['d']:row for row in family['files']} for key,family in self.families.items()}
        self.rows={notes.model_key(row):row for rows in self.groups.values() for row in rows}
        self.load_texts()

    def load_texts(self):
        try:self.names=component_names.read()
        except (OSError,ValueError):self.names=getattr(self,'names',{})
        try:self.captions=captions.read()
        except (OSError,ValueError):self.captions=getattr(self,'captions',{})
        self.note_problem=''
        try:self.notes=notes.read()[1]
        except Exception as error:
            self.notes=getattr(self,'notes',{})
            self.note_problem='Проверьте «Подсказки.md» — '+str(error)

    @staticmethod
    def read_stamps():
        def stamp(path):
            try:
                info=path.stat()
                return info.st_mtime_ns,info.st_size
            except OSError:return None
        return {'index':stamp(lib.INDEX),'notes':stamp(notes.FILE),'names':stamp(component_names.FILE),
                'captions':stamp(captions.FILE),'sections':stamp(personal.SECTIONS),
                'own':tuple(sorted((path.parent.name,stamp(path)) for path in personal.STORE.glob(f'*/{personal.MANIFEST}')))}

    def refresh(self):
        """Общие файлы изменили на другом ПК или вручную."""
        with self.lock:
            lost=not (f.ROOT/local_settings.CATALOG).is_file()
            if lost!=self.lost:
                self.lost=lost
                self.version+=1
                if lost:return True
                self.stamps=None
            if lost:return False
            fresh=self.read_stamps()
            if fresh==self.stamps:return False
            if self.stamps is None or any(fresh[key]!=self.stamps[key] for key in ('index','sections','own')):self.load()
            else:
                self.stamps=fresh
                self.version+=1
                self.load_texts()
            return True

    # --- Подписи -------------------------------------------------------------
    def caption_id(self,key):
        if key.startswith('user:standard:'):return key
        if key in self.families:
            family=self.families[key]
            return 'Копия/'+key if family.get('sourceFolder') else family['name']
        return next((r['hardware']['standard'] for r in self.groups.get(key,()) if r.get('hardware')),None)

    def original_caption(self,key):
        if key in self.families:
            family=self.families[key]
            if family.get('setPoint'):return POINTS[family['setPoint']]
            head=family.get('headType') or ('Потайная' if family.get('countersunk') else 'Полукруглая'
                                            if family['files'][0].get('radiusMm') else 'Цилиндрическая')
            return head+' головка'
        spec=next((r['hardware'] for r in self.groups.get(key,()) if r.get('hardware')),None)
        return KIND_CAPTIONS.get(spec['standard'],'') if spec else ''

    def caption(self,key):
        return (self.captions.get(self.caption_id(key)) or self.original_caption(key)
                or ('Добавить описание' if key.startswith('user:standard:') else ''))

    def assembly_name(self,d,l,family,pair,fresh=False):
        default=materials.designation(f.name(d,l,family),pair,family)
        return component_names.format_name(component_names.builtin(family,d),default,d,l,materials.label(pair,family),
                                           names=None if fresh else self.names)

    def display_name(self,*args):
        return self.assembly_name(*args).replace('2.5','2,5').replace('3.5','3,5').replace(' x ',' × ')

    def row_name(self,row,fresh=False):
        return component_names.format_name(component_names.for_row(row),row['name'],row['d'],row['length'],
            row.get('hardware',{}).get('material',''),prefix(row),names=None if fresh else self.names)

    # --- Данные страницы -----------------------------------------------------
    def payload(self,_=None):
        reference={}
        for specs in reversed(list(f.ROWS.values())):
            for d,row in specs.items():reference[d]=row['pitchMm']
        search={}
        families={}
        for key,family in self.families.items():
            families[key]={'name':family['name'],'drive':drive(family),'shape':shape(family),'point':family.get('setPoint'),
                'folder':screw_folder(family),'copy':key in self.copies,'options':materials.options(family),
                'rows':[{'d':row['d'],'pitch':row['pitchMm'],'lengths':sorted(row['lengthsMm'])} for row in family['files']]}
            search[key]=[normalize(f.name(row['d'],length,family)) for row in family['files'] for length in row['lengthsMm']]
            search[key]+=[normalize(self.note(notes.builtin_key(row['d'],length,family)))
                          for row in family['files'] for length in row['lengthsMm']]
        groups={}
        for key,rows in self.groups.items():
            groups[key]=[{'key':notes.model_key(row),'d':row['d'],'length':row['length'],'nominal':nominal(row),
                          'name':row['name'] or Path(row['path']).stem,'title':self.row_name(row) or 'По имени файла',
                          'file':Path(row['path']).name,'hardware':self.hardware(row)} for row in rows]
            search[key]=search.get(key,[])+[normalize(row['name'] or '') for row in rows]
            search[key]+=[normalize(self.note(notes.model_key(row))) for row in rows]
        search={key:sorted({text for text in values if text}) for key,values in search.items()}
        own={}
        for key,config in self.own.items():
            if config.get('archived'):continue
            try:linked=personal.template_path(key,config).is_file()
            except Exception:linked=False
            own[key]={name:config.get(name) for name in ('name','fields','sizes','parameterSets','assemblyName')}
            own[key].update(linked=linked,parent=config.get('parent',personal.DEFAULT_SECTION),description=config.get('description',''),
                            executions=personal.execution_labels(config) if config.get('executions') else [])
        keys=[*families,*groups,*('user:standard:'+key for key in own)]
        preferences=local_settings.read(TREE,{})
        settings=local_settings.read(local_settings.PREFERENCES,{})
        hidden=local_settings.read(HIDDEN,{})
        lengths=sorted({n for specs in f.ROWS.values() for row in specs.values() for n in row['lengthsMm']})
        return {'version':self.version,'warning':LOST if self.lost else self.warning,'lost':self.lost,'shared':f.ROOT!=local_settings.APPLICATION,
            'families':families,'groups':groups,'planned':PLANNED,'own':own,'sections':self.sections,
            'defaultSection':personal.DEFAULT_SECTION,'search':search,
            'captions':{key:self.caption(key) for key in keys},'original':{key:self.original_caption(key) for key in keys},
            'describable':[key for key in keys if self.caption_id(key)],
            'reference':reference,'lengths':lengths,'grades':materials.GRADES,'noClass':materials.NO_CLASS,'fromModel':materials.FROM_MODEL,
            'hardwareD':{kind:sorted({spec['d'] for spec in lib.HARDWARE if spec['kind'] in kinds}) for kind,kinds in
                         (('screw',('bolt',)),('nut',('nut','locknut')),('washer',('washer','spring')))},
            'tree':preferences if isinstance(preferences,dict) else {},'hidden':hidden if isinstance(hidden,dict) else {},
            'presets':PRESETS,'swatches':swatches(),'inherit':bool(settings.get('inheritTreeColors',False)),
            'tabs':local_settings.read(TABS,[]),'treeWidth':None}

    @staticmethod
    def hardware(row):
        spec=row.get('hardware')
        if not spec:return None
        return {'kind':spec['kind'],'standard':spec['standard'],'material':spec['material'],'pitch':spec.get('pitch',spec.get('pitchMm'))}

    def note(self,key):
        return self.notes[key][2] if key in self.notes else ''

    # --- Карточка ------------------------------------------------------------
    @staticmethod
    def pair(family,data):
        pair=(data.get('material') or materials.DEFAULT[0],data.get('grade') or materials.NO_CLASS)
        if pair[0] in materials.shared_choices():return pair[0],materials.NO_CLASS
        return pair if pair in materials.options(family) else materials.DEFAULT

    def card(self,data):
        if data.get('row'):
            row=self.rows[data['row']]
            spec=row.get('hardware')
            result=self.note_view(data['row'],row['d'],spec=spec)
            return dict(result,title=self.row_name(row) or 'По имени файла',
                        mass=self.mass(spec['standard'],spec['d'],spec.get('length')) if spec else '')
        family=self.families[data['folder']]
        d,l=data['d'],data['l']
        pair=self.pair(family,data)
        standard=self.families.get(family.get('sourceFolder'),family)['name']
        result=self.note_view(notes.builtin_key(d,l,family),d,family,pair)
        labels=fact_labels(self.note(notes.builtin_key(size,length,family)) for size,row in self.specs[data['folder']].items() for length in row['lengthsMm'])
        # Биту каталог знает сам: в подсказках она вписана не у всех размеров.
        known={'Бита Torx':self.specs[data['folder']][d]['drive'].get('name','')} if drive(family)=='TORX' else {}
        return dict(result,labels=labels,known=known,title=self.display_name(d,l,family,pair),mass=self.mass(standard,d,l,pair),pair=pair)

    def note_view(self,key,d,family=None,pair=None,spec=None):
        """Текст подсказки и отдельно момент: он зависит от материала и класса, а его место в карточке — нет."""
        kept,limit=[],''
        for line in (self.note_problem or self.note(key)).splitlines():
            found=MOMENT_LINE.fullmatch(line.strip())
            if found:limit=found[1]
            else:kept.append(line)
        text='\n'.join(kept)
        return {'key':key,'note':text,'moment':self.moment(d,family,pair,spec,limit,bool(text or limit))}

    @staticmethod
    def moment(d,family,pair,spec,limit,shown):
        """limit — наибольший момент для класса 70 из таблицы подсказок. Нет данных — прочерк, а не пустое место."""
        def number(reference):return reference.rsplit(' • ',1)[-1].removesuffix(' Н·м')
        if not family:
            reference=notes.torque_reference(d,spec=spec) if spec else ''
            if not reference:return None
            nut=spec.get('kind')=='nut'
            return {'label':'Момент с болтом A4-70' if nut else 'Момент A2-70','value':number(reference)+' Н·м',
                    'tip':'Ориентир при коэффициенте трения 0,20'+('\nГайка класса не ниже 70' if nut else '')}
        if not shown or not (limit or notes.torque_reference(d,family,('A4','70'))):return None
        material,grade=pair
        if material not in ('A2','A4'):return {'label':'Момент','value':'—','tip':'Для этого материала данных нет'}
        assumed=grade==materials.NO_CLASS
        grade='70' if assumed else grade
        reference=notes.torque_reference(d,family,(material,grade))
        limit=limit if grade=='70' else ''
        tip=['Класс не указан, показан момент для класса 70'] if assumed else []
        if reference:tip.append(number(reference)+' Н·м — ориентир при коэффициенте трения 0,20')
        if limit:tip.append(limit+' Н·м — наибольший для сухой резьбы')
        if not (reference or limit):tip.append('Для этого класса данных нет')
        value=f'{number(reference)} (≤ {limit}) Н·м' if reference and limit else number(reference)+' Н·м' if reference else f'≤ {limit} Н·м' if limit else '—'
        return {'label':f'Момент {material}-{grade}','value':value,'tip':'\n'.join(tip)}

    @staticmethod
    def mass(standard,d,l,pair=None):
        grams=GRAMS.get((standard,d,l))
        if grams is None:return ''
        if pair and pair[0]!='A4':
            shared=materials.shared_choices().get(pair[0])
            grams*=(shared['density'] if shared else materials.DESIGNATIONS[pair[0]][1])/materials.DESIGNATIONS['A4'][1]
        return 'Масса '+f'{grams:.3f}'.rstrip('0').rstrip('.').replace('.',',')+' г'

    def schematic(self,data):
        """Условный винт для подбора, пока стандарт не выбран."""
        d,l=data.get('d') or 3,data.get('l') or 10
        kind,head=data.get('drive') or 'TORX',data.get('shape') or 'Цилиндр'
        row=next((self.specs[key][d] for key,family in self.families.items()
                  if d in self.specs[key] and drive(family)==kind and shape(family)==head),None)
        if row is None:
            base=next((specs[d] for specs in f.ROWS.values() if d in specs),None)
            if base is None:return None
            row=dict(base,heightMm=d*.55 if head in ('Низкая','Полукруглая','Потайная') else d)
            if kind=='HEX':row['drive']={'diameterMm':d*.75,'keyMm':d*.75,'name':'HEX'}
            if head=='Полукруглая':row['radiusMm']=d*.4
        return d,l,row,kind,head,None

    def drawing(self,data):
        size=(data['width'],data['height'],data.get('zoom',1))
        thumbnail=bool(data.get('mini'))
        if data.get('row'):
            spec=self.rows[data['row']].get('hardware')
            if not spec:return {'svg':''}
            return {'svg':web_svg.drawing(*size,lambda canvas,colors,px,font:
                hardware_preview.draw(canvas,spec,colors,px,font,interactive=True),thumbnail)}
        if data.get('folder'):
            family=self.families[data['folder']]
            args=(data['d'],data['l'],self.specs[data['folder']][data['d']],drive(family),shape(family),family.get('setPoint'))
        else:args=self.schematic(data)
        if args is None:return {'svg':''}
        d,l,row,kind,head,point=args
        return {'svg':web_svg.drawing(*size,lambda canvas,colors,px,font:
            screw_preview.draw(d,l,canvas,row,kind,head,point,colors,px,font),thumbnail)}

    # --- Личные настройки ----------------------------------------------------
    def save_tree(self,data):
        value={'labels':{str(k):str(v) for k,v in data['labels'].items() if v},
               'colors':{k:v for k,v in data['colors'].items() if v in PRESETS or HEX_COLOR.fullmatch(str(v))},
               'orders':{k:list(v) for k,v in data['orders'].items()},'favorites':sorted(data['favorites'])}
        local_settings.write(TREE,value)
        return {}

    def save_hidden(self,data):
        local_settings.write(HIDDEN,{str(k):str(v) for k,v in data['hidden'].items()})
        return {}

    def save_tabs(self,data):
        local_settings.write(TABS,data['tabs'])
        return {}

    def save_swatches(self,data):
        codes=[str(code).strip() for code in data['codes']]
        f.require(len(codes)==8 and all(HEX_COLOR.fullmatch(code) for code in codes),'Укажите все восемь цветов в формате #RRGGBB.')
        local_settings.write(SWATCH_FILE,codes)
        return {'swatches':codes,'text':'Палитра сохранена на этом компьютере.'}

    # --- Описание стандарта --------------------------------------------------
    def open_caption(self,data):
        key=self.caption_id(data['item'])
        f.require(key,'У этой позиции нет описания.')
        saved=captions.read()
        default=self.original_caption(data['item'])
        return {'value':saved.get(key,default),'default':default,'expected':saved.get(key)}

    def save_caption(self,data):
        value=data['value'].strip()
        captions.save(self.caption_id(data['item']),'' if value==data['default'] else value,data.get('expected'))
        self.refresh()
        return {}

    # --- Наименование в КОМПАСе ----------------------------------------------
    def name_target(self,data):
        """(все диаметры серии, свой ключ, исходное название)."""
        if data.get('folder'):
            family=self.families[data['folder']]
            keys=[component_names.builtin(family,spec['d']) for spec in family['files']]
            default=(family.get('namePattern',f.P['namePattern']).replace('{d}','{диаметр}').replace('{L}','{длина}')
                     .replace(' x ','×').replace('-A4','-{материал}'))
            return keys,component_names.builtin(family,data['d']),default
        row=self.rows[data['row']]
        key=component_names.for_row(row)
        keys={component_names.for_row(r) for rows in self.groups.values() for r in rows
              if r.get('hardware') and row.get('hardware') and r['hardware']['folder']==row['hardware']['folder']}|{key}
        default=row['name']
        if row.get('d'):
            digits=re.escape(f"{row['d']:g}").replace(r'\.','[.,]')
            default=re.sub(r'(?<![\d.,])'+digits+r'(?![\d.,])','{диаметр}',default,count=1)
        if row.get('length'):
            default=re.sub(r'([×xх]\s*)'+re.escape(f"{row['length']:g}")+r'(?![\d.,])',r'\1{длина}',default,count=1)
        return sorted(keys),key,default

    def open_name(self,data):
        _,key,default=self.name_target(data)
        return {'value':component_names.read().get(key,default),'default':default}

    def save_name(self,data):
        component_names.set_names(self.name_target(data)[0],data['value'])
        self.refresh()
        return {}

    # --- Редактировать компонент ---------------------------------------------
    def components(self,data):
        """Таблица «название — диаметр — текст под рисунком»: одна строка на все длины."""
        index=lib.read_index()
        notes.sync(index)
        version,rows=notes.stamp(),notes.read()[1]
        identity={}
        for family in (*f.FAMILIES.values(),*lib.copied_families(index).values()):
            template=(family.get('namePattern',f.P['namePattern']).replace('{L}','{длина}').replace(' x ','×').replace('-A4','-{материал}'))
            for spec in family['files']:
                d=spec['d']
                for length in spec['lengthsMm']:
                    identity[notes.builtin_key(d,length,family)]=(component_names.builtin(family,d),f'М{d:g}',template.replace('{d}',f'{d:g}'))
        for models in lib.entries(index).values():
            for item in models:
                title=item['name'] or Path(item['path']).stem
                if item.get('length'):
                    title=re.sub(r'([×xх]\s*)'+re.escape(f"{item['length']:g}")+r'(?![\d.])',r'\1{длина}',title,count=1)
                identity[notes.model_key(item)]=(component_names.for_row(item),prefix(item)+f"{item['d']:g}" if item['d'] else '—',title)
        table={}
        chosen=identity.get(data.get('key'),('',))[0]
        for key,*_ in notes.catalog(index):
            group,size,default=identity[key]
            entry=table.setdefault(group,{'group':group,'series':component_names.series(group),'size':size,'default':default,
                                          'keys':[],'model':rows[key][0],'text':rows[key][2]})
            entry['keys'].append(key)
            if key==data.get('key'):entry['text'],entry['model']=rows[key][2],rows[key][0]
        names=component_names.read()
        for entry in table.values():entry['name']=names.get(entry['group'],entry['default'])
        return {'rows':list(table.values()),'chosen':chosen,'version':version}

    def save_component(self,data):
        notes.write_text(data['keys'],data['text'].strip(),tuple(data['version']) if data['version'] else None)
        self.refresh()
        return {'version':notes.stamp(),'text':'Сохранено для всех длин'}

    def rename_component(self,data):
        text=data['value'].strip()
        if len(data['groups'])>1:text=component_names.adapt(text,data['size'])
        component_names.set_names(data['groups'],text)
        self.refresh()
        return {'names':component_names.read(),'text':f'Название сохранено для всех длин · диаметров: {len(data["groups"])}'}

    # --- Свои модели ---------------------------------------------------------
    def own_views(self,data):
        views=local_settings.read(VIEWS,{})
        views=views if isinstance(views,dict) else {}
        views[data['key']]=data['views']
        personal.write_json(VIEWS,views)
        return {}

    def describe_own(self,data):
        personal.set_description(data['key'],data['text'])
        self.refresh()
        return {}

    def remove_own(self,data):
        personal.archive_standard(data['key'],self.own[data['key']])
        self.refresh()
        return {}

    def add_section(self,data):
        title=' '.join(data['name'].split())
        f.require(title,'Введите название папки.')
        key=personal.add_section(title,data.get('parent',''))
        self.refresh()
        return {'item':key}

    def parent(self,item):
        if item.startswith('user:standard:'):
            return self.own.get(item.rsplit(':',1)[1],{}).get('parent',personal.DEFAULT_SECTION)
        if item in self.sections:return self.sections[item]['parent']
        if item in self.families:return screw_folder(self.families[item])
        return item.rpartition('/')[0]

    def folders(self,item):
        """Позиция и все папки над ней: по ним наследуются настройки вставки."""
        seen=[]
        while item and item not in seen:
            if item.startswith(SPECIAL):item=item[len(SPECIAL):]
            seen.append(item)
            item=self.parent(item)
        return seen


def palette(_=None):
    return {'swatches':swatches(),'default':DEFAULT_SWATCHES}
