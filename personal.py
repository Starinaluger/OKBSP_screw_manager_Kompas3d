"""Own KOMPAS models and the allowed values of their driving variables."""
from contextlib import contextmanager, suppress
import hashlib
import json
import math
import re
import shutil
import uuid
from pathlib import Path

import fasteners as f
import library as lib


STORE = f.ROOT / 'Шаблоны' / 'Свои модели'
TEMPLATE = 'Шаблон.m3d'
MANIFEST = 'Модель.json'
SECTIONS = STORE / 'Разделы.json'
DEFAULT_SECTION = 'user:models'
PERSONAL_MARKER = '.okbsp-personal'


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    pending = path.with_name(f'.{uuid.uuid4().hex}.tmp')
    try:
        pending.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
        pending.replace(path)
    finally:
        pending.unlink(missing_ok=True)


def sections():
    if not SECTIONS.exists():
        return {}
    return json.loads(SECTIONS.read_text(encoding='utf-8'))


def add_section(name, parent=''):
    entries = sections()
    key = 'user:section:' + uuid.uuid4().hex
    entries[key] = {'name': name, 'parent': parent}
    write_json(SECTIONS, entries)
    return key


def archive_section(key):
    entries = sections()
    entries[key]['archived'] = True
    write_json(SECTIONS, entries)


def empty_standard(name, parent):
    key = uuid.uuid4().hex
    write_json(STORE / key / MANIFEST, {'name': name, 'parent': parent, 'fields': [], 'sizes': []})
    return key


def archive_standard(key, config):
    write_json(STORE / key / MANIFEST, dict(config, archived=True))


def load():
    return {
        manifest.parent.name: json.loads(manifest.read_text(encoding='utf-8'))
        for manifest in sorted(STORE.glob(f'*/{MANIFEST}'))
    }


def set_description(key,text):
    manifest=STORE/key/MANIFEST
    config=json.loads(manifest.read_text(encoding='utf-8'))
    f.require(not config.get('archived'),'Модель уже убрана из каталога.')
    config['description']=text.strip()
    write_json(manifest,config)
    return config


def model_directory(key,config=None):
    if config is None:
        manifest=STORE/key/MANIFEST
        config=json.loads(manifest.read_text(encoding='utf8')) if manifest.exists() else {}
    if config.get('modelFolder'):
        models=(f.ROOT/f.CFG['models']).resolve()
        folder=(models/config['modelFolder']).resolve()
        f.require(folder!=models and folder.is_relative_to(models),'Папка модели находится вне библиотеки.')
        return folder
    return STORE/key


def template_path(key,config=None):
    return model_directory(key,config)/TEMPLATE


def folder_label(name):
    label=re.sub(r'[<>:"/\\|?*\x00-\x1f]',' ',name)
    label=' '.join(label.split()).strip(' .')[:65].rstrip(' .')
    if not label or re.fullmatch(r'CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]',label.split('.')[0],re.I):
        label='Раздел '+label
    return label.strip()


def section_directory(parent):
    if not parent or parent==DEFAULT_SECTION:
        return Path('Свои модели')
    entries=sections()
    custom=[]
    seen=set()
    while parent in entries:
        f.require(parent not in seen,'В дереве разделов обнаружен цикл.')
        seen.add(parent)
        custom.append(folder_label(entries[parent]['name']))
        parent=entries[parent]['parent']
    if not parent and custom:
        return Path(*reversed(custom))
    prefix=['Свои модели'] if not parent or parent==DEFAULT_SECTION else [folder_label(x) for x in parent.split('/')]
    return Path(*prefix,*reversed(custom))


def make_model_directory(key,config):
    models=(f.ROOT/f.CFG['models']).resolve()
    parent=(models/section_directory(config.get('parent',DEFAULT_SECTION))).resolve()
    f.require(parent.is_relative_to(models),'Папка раздела находится вне библиотеки.')
    section=models
    for segment in parent.relative_to(models).parts:
        section=section/segment
        try:
            section.mkdir()
        except FileExistsError:
            f.require(section.is_dir(),'Путь раздела занят файлом.')
        else:
            (section/PERSONAL_MARKER).touch()
    base=folder_label(config['name'])
    folder=parent/base
    try:
        folder.mkdir(parents=True,exist_ok=False)
    except FileExistsError:
        folder=parent/f'{base} [{key[:8]}]'
        folder.mkdir(parents=True,exist_ok=False)
    (folder/PERSONAL_MARKER).touch()
    return folder.relative_to(models).as_posix()


def format_value(value):
    return str(value).removesuffix('.0').replace('.', ',')


def number(text):
    try:
        value = float(text.replace(',', '.'))
    except ValueError as exc:
        raise ValueError(f'«{text}» — не число. Разделяйте значения пробелами.') from exc
    if not math.isfinite(value):
        raise ValueError(f'«{text}» — недопустимое число.')
    return value


def parse_sizes(text, count):
    if not count:
        return []
    if count == 1:
        result = [[value] for value in sorted({number(token) for token in text.split()})]
    else:
        sizes = {}
        for row in text.splitlines():
            if not row.strip():
                continue
            left, separator, right = row.partition(':')
            if not separator or not left.strip() or not right.strip():
                raise ValueError('Укажите пары по строкам, например 3: 5 6 8')
            sizes.setdefault(number(left.strip()), set()).update(number(x) for x in right.split())
        result = [[first, second] for first, options in sorted(sizes.items()) for second in sorted(options)]
    if not result:
        raise ValueError('Укажите хотя бы один допустимый размер.')
    return result


@contextmanager
def open_copy(a, path, read_only, multiple=False):
    with f.quiet(a):
        doc = a.Documents.Open(str(path), False, read_only)
        f.require(doc, 'Не удалось открыть модель в КОМПАСе.')
        try:
            model = f.doc3(doc)
            part = model.TopPart
            f.require(multiple or f.manager(part).EmbodimentCount == 1,
                      'Для шаблона нужна деталь с одним исполнением.')
            yield doc, model, part
        finally:
            doc.Close(0)


def check_source(a, source):
    f.require(source.is_file() and source.suffix.lower() == '.m3d',
              'Выберите файл детали КОМПАСа (.m3d).')
    opened = f.getdoc(a, source)
    f.require(not opened or not opened.Changed, 'Сначала сохраните исходную модель в КОМПАСе.')


def execution_labels(config):
    marks=config.get('executionMarks',[])
    return [f"Исп. {i:02d}  ·  "+'  ·  '.join(x for x in (marks[i] if i<len(marks) else '',name or config['name']) if x)
            for i,name in enumerate(config['executions'])]

def execution_row(config,values):
    i=values[0]
    f.require(isinstance(i,int) and 0<=i<len(config['executions']),'Выберите исполнение.')
    return dict(i=i,name=config['executions'][i])

def inspect(source,include_executions=False):
    a = f.app()
    check_source(a, source)
    # Inspect a copy so the file can also be inspected when open in the user's session.
    STORE.mkdir(parents=True, exist_ok=True)
    copy = STORE / f'temp-{uuid.uuid4().hex}.m3d'
    try:
        shutil.copyfile(source, copy)
        with open_copy(a, copy, True, include_executions) as (_, _, part):
            m=f.manager(part)
            if include_executions and m.EmbodimentCount>1:
                marks=[]
                for i in range(m.EmbodimentCount):
                    mark=''
                    with suppress(Exception):mark=m.GetEmbodimentMarking(i,1,False) or ''
                    marks.append(mark)
                return marks,[m.Embodiment(i).Name or '' for i in range(m.EmbodimentCount)]
            result={
                name: float(var.Value)
                for name, var in f.variables(part).items()
                if re.fullmatch(r'[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][+-]?\d+)?', (var.Expression or '').strip())
                and math.isfinite(var.Value)
            }
            return (result,[]) if include_executions else result
    finally:
        copy.unlink(missing_ok=True)


def parameter_card(card,index):
    base=execution_row(card,[index])
    options=card.get('parameterSets',{}).get(str(index),{})
    result=dict(card,fields=[],sizes=[],baseExecution=base)
    result.pop('executions')
    result.update(options)
    return result

def copy_execution(app,original,pending,execution):
    if not execution:
        shutil.copyfile(original,pending)
        return
    scratch=pending.with_name('temp-'+uuid.uuid4().hex+'.m3d')
    try:
        shutil.copyfile(original,scratch)
        with open_copy(app,scratch,True,True) as (_,model,part):
            m=f.manager(part)
            i=execution['i']
            f.require(i<m.EmbodimentCount and (m.Embodiment(i).Name or '')==execution['name'],
                      'Состав исполнений изменён. Обновите список через шестерёнку модели.')
            f.require(m.Embodiment(i).SaveAs(str(pending)),'Не удалось выделить исполнение.')
    finally:
        scratch.unlink(missing_ok=True)

def execution_variables(source,config):
    import tempfile
    app=f.app()
    check_source(app,source)
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/'base.m3d'
        copy_execution(app,source,path,config['baseExecution'])
        return inspect(path)

def save(source, config, key=None):
    a = f.app()
    check_source(a, source)
    new = key is None
    key = key or uuid.uuid4().hex
    folder = STORE / key
    folder.mkdir(parents=True, exist_ok=not new)
    config=dict(config)
    previous=template_path(key)
    # Keep old instances in place for assemblies. New templates and new sizes
    # are saved in the selected section of the library.
    recorded_folder=bool(config.get('modelFolder'))
    copying_template=not recorded_folder or not previous.exists()
    if not recorded_folder:
        config['modelFolder']=make_model_directory(key,config)
    original=template_path(key,config)
    pending = folder / f'.{uuid.uuid4().hex}.tmp'
    try:
        if copying_template:
            original.parent.mkdir(parents=True,exist_ok=True)
            (original.parent/PERSONAL_MARKER).touch(exist_ok=True)
            shutil.copyfile(source, original)
        # Check the template and first available selection before publishing the card.
        first=None if config.get('executions') else variant(a,key,config,config['sizes'][0] if config['sizes'] else [])
        # Existing cached variants may have been produced before feature validation.
        if first and not new and not f.getdoc(a,first):
            with open_copy(a,first,True) as (_,__,part):validate_features(part)
        if config.get('baseExecution'):
            index=config['baseExecution']['i']
            parent=load()[key]
            f.require(execution_row(parent,[index])==config['baseExecution'],'Исполнение изменилось.')
            parent.setdefault('parameterSets',{})[str(index)]={k:config[k] for k in ('fields','sizes','material','assemblyName') if k in config}
            parent['name']=config['name']
            config=parent
        pending.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding='utf-8')
        pending.replace(folder / MANIFEST)
    except Exception:
        if copying_template:
            with suppress(OSError):
                original.unlink(missing_ok=True)
            if not recorded_folder:
                with suppress(OSError):
                    (original.parent/PERSONAL_MARKER).unlink()
                    original.parent.rmdir()
        raise
    finally:
        pending.unlink(missing_ok=True)
    return key


def assignments_for(config,values):
    fields = config['fields']
    if fields:
        f.require(list(values) in config['sizes'], 'Такой комбинации размеров нет.')
    return list(zip((field['variable'] for field in fields), values))


def validate_features(part):
    container=f.cast(part,'IModelContainer')
    for collection in (container.Rotateds,container.Extrusions,container.Chamfers):
        for i in range(collection.Count):
            feature=f.cast(collection.Item(i),'IFeature7')
            if not feature.Excluded and (not feature.Valid or feature.ObjectError):
                raise ValueError(f'Не перестроена операция «{feature.Name}». Проверьте сочетание размеров в шаблоне.')

def rebuild(model,assignments):
    variables=f.variables(model.TopPart)
    for name,value in assignments:
        f.require(name in variables,f'В шаблоне нет переменной «{name}».')
        variables[name].Value=value
    f.require(model.RebuildDocument(),'КОМПАС не смог перестроить модель для этих значений.')
    part=model.TopPart
    variables=f.variables(part)
    for name,value in assignments:
        f.require(math.isclose(variables[name].Value,value,rel_tol=1e-8,abs_tol=1e-8),
                  f'Переменная «{name}» не приняла значение {format_value(value)}.')
    validate_features(part)
    f.require(part.GetGabarit(True,True)[0],'После перестроения модель не имеет габаритов.')
    return part


def variant(a, key, config, values):
    assignments=assignments_for(config,values)
    material = config.get('material')
    assembly_name=config.get('assemblyName')
    identity = json.dumps([config['name'],assignments,material,assembly_name] if material or assembly_name
                          else [config['name'],assignments],ensure_ascii=False)
    if config.get('baseExecution'):identity+=json.dumps(config['baseExecution'],sort_keys=True)
    token = hashlib.sha256(identity.encode('utf-8')).hexdigest()[:20]
    original = template_path(key,config)
    # Keep old assembly references intact when the master changes.
    info=original.stat()
    token=hashlib.sha256(f'{token}:{info.st_size}:{info.st_mtime_ns}'.encode()).hexdigest()[:20]
    target = original.parent / f'Исполнение-{token}.m3d'
    if target.is_file():
        return target
    pending = original.parent / f'temp-{uuid.uuid4().hex}.m3d'
    try:
        copy_execution(a,original,pending,config.get("baseExecution"))
        with open_copy(a, pending, False) as (doc, model, part):
            part=rebuild(model,assignments)
            embodiment = f.manager(part).CurrentEmbodiment
            suffix = ' × '.join(map(format_value, values))
            name=(assembly_name.replace('{размер}',suffix).strip() if assembly_name else
                  f"{config['name']} {suffix}".strip())
            if material:
                import materials
                pair=tuple(material)
                if pair in materials.PERSONAL and pair[0]!=materials.FROM_MODEL:
                    embodiment.SetMaterial(*materials.DESIGNATIONS[pair[0]])
                    name+=' '+materials.label(pair)
            embodiment.Name=name
            embodiment.Update()
            doc.Save()
        try:
            pending.rename(target)
        except FileExistsError:
            pass  # Another client saved the same variant.
    finally:
        pending.unlink(missing_ok=True)
    return target


def preview(key,config,values,views=None,cached_only=False):
    original=template_path(key,config)
    execution=execution_row(config,values) if config.get('executions') else config.get('baseExecution')
    assignments=assignments_for(config,values)
    if views is not None:
        import preview_cache
        order=tuple(sorted(set(views)))
        identity=[execution,assignments] if execution else assignments
        material=None if config.get('executions') else config.get('material')
        def build():
            previous=preview_cache.get(original,identity,order,None)
            return build_preview(original,assignments,order,execution,material,previous)
        try:
            geometries=preview_cache.get(original,['mass-v1',identity,material],order,None if cached_only else build)
        except Exception:
            # Keep older geometry available even when KOMPAS is offline.
            geometries=preview_cache.get(original,identity,order,None)
            if geometries is None:raise
        if geometries is None:return None
        by_view=dict(zip(order,geometries))
        return [by_view[view] for view in views]
    return build_preview(original,assignments,views,execution)


def build_preview(original,assignments,views,execution=None,material=None,previous=None):
    app=f.app()
    pending=original.with_name(f'temp-{uuid.uuid4().hex}.m3d')
    raster=pending.with_suffix('.png')
    try:
        copy_execution(app,original,pending,execution)
        with open_copy(app,pending,False) as (doc,model,part):
            if execution and not assignments:
                f.require(model.RebuildDocument(),'Не удалось перестроить исполнение.')
                part=model.TopPart
            else:
                part=rebuild(model,assignments)
            if views is not None:
                from part_views import collect
                if material:
                    import materials
                    pair=tuple(material)
                    if pair in materials.PERSONAL and pair[0]!=materials.FROM_MODEL:
                        embodiment=f.manager(part).CurrentEmbodiment
                        embodiment.SetMaterial(*materials.DESIGNATIONS[pair[0]])
                        embodiment.Update()
                doc.Save()
                grams=None
                with suppress(Exception):
                    value=float(f.manager(model.TopPart).CurrentEmbodiment.Mass)
                    if math.isfinite(value) and value>0:grams=value
                layers=previous or collect(app,pending,model,part,views)
                return [dict(layer,massGrams=grams) for layer in layers]
            for flag in ('HideAllAxis','HideAllPlaces','HideAllPlanes','HideAllSketches','HideAllControlPoints'):
                setattr(model,flag,True)
            exporter=f.cast(doc,'IKompasDocument1')
            params=f.cast(exporter.GetInterface(10130),'IRasterConvertParameters')
            params.RasterFormat=3
            params.Resolution=144
            _,x,y,z,X,Y,Z=part.GetGabarit(True,True)
            params.Scale=min(8.,140/max(X-x,Y-y,Z-z,.01))
            params.SaveWorkArea=False
            f.require(exporter.SaveAsToRasterFormat(str(raster),params) and raster.is_file(),
                      'КОМПАС не сформировал изображение модели.')
            return raster.read_bytes()
    finally:
        raster.unlink(missing_ok=True)
        pending.unlink(missing_ok=True)


def use(key, config, values, insert):
    a = f.app()
    original=template_path(key,config)
    f.require(original.is_file(),'Исходный файл модели не найден.')
    opened=f.getdoc(a,original)
    if not insert:
        doc=opened or a.Documents.Open(str(original),True,False)
        f.require(doc,'Не удалось открыть оригинал модели.')
        doc.Active=True
        return f'Открыт оригинал · {original.parent.name} / {original.name}'
    f.require(not opened or not opened.Changed,'Сохраните изменения оригинала перед вставкой.')
    assembly=a.ActiveDocument
    f.require(assembly and assembly.DocumentType==5,'Сделайте сборку активной в КОМПАСе.')
    if config.get('executions'):
        return lib.use_file(original,execution_row(config,values),True,read_only=True)
    target=variant(a,key,config,values)
    assembly.Active=True
    return lib.use_file(target,{'i':None},True,read_only=True,validate=validate_features)
