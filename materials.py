"""Material and property-class choices for library and custom fasteners."""
from pathlib import Path
from functools import lru_cache
import re
import shutil
import uuid

import fasteners as f
import library as lib
import project_files

NO_CLASS='Не указан'
DEFAULT=('A4',NO_CLASS)
FROM_MODEL='Из модели'
DESIGNATIONS={
    'A4':('Сталь A4',7.95),
    'A2':('Сталь A2',7.9),
    '12Х18Н10Т':('12Х18Н10Т',7.9),
    '30Х13':('30Х13',7.67),
}
PERSONAL=((FROM_MODEL,NO_CLASS),DEFAULT,('A2','70'),('A2','12H'),
          ('12Х18Н10Т',NO_CLASS),('30Х13',NO_CLASS))
GRADES={'A4':(NO_CLASS,'50','70','80','100'),'A2':(NO_CLASS,'50','70','80')}
HEADED=tuple((material,grade) for material,grades in GRADES.items() for grade in grades)

def material_search_text(row, caption=''):
    name=row['name']
    match=re.match(r'(?:сталь\s+|ст\s*)([0-9][0-9а-яa-z-]*)\b',name,re.IGNORECASE)
    shorthand='Ст'+match[1] if match else ''
    return ' '.join((name,row.get('grade',''),row.get('standard',''),shorthand,caption))

def matches_material(text, words):
    for word in words:
        if re.fullmatch(r'ст[0-9]{2}',word):
            if not re.search(r'(?<!\w)'+word+r'(?!\w)',text):
                return False
        elif word not in text:
            return False
    return True


def shared_choices():
    from material_catalog import FILE
    try:
        stat=FILE.stat()
        return _shared_choices(stat.st_mtime_ns,stat.st_size)
    except OSError:
        return {}

@lru_cache(maxsize=1)
def _shared_choices(mtime,size):
    from material_catalog import read
    try:
        _, rows = read()
    except (OSError, ValueError, KeyError):
        return {}
    indexed = {row['id']: row for row in rows}
    choices = {}
    for row in rows:
        if not row.get('density'):
            continue
        path = [row['name']]
        parent = row['parent']
        while parent:
            folder = indexed[parent]
            path.append(folder['name'])
            parent = folder['parent']
        title=' / '.join(reversed(path))
        choice=title+'  ·  База'
        if choice in choices:choice=title+' ['+row['id']+']  ·  База'
        choices[choice]=row
    return choices

def options(family):
    if family.get('setPoint'):
        stock = (DEFAULT,('A2','12H'))
    else:
        stock = HEADED
    return stock

def label(pair,family=None):
    material,grade=pair
    material=shared_choices().get(material,{}).get("name",material)
    if family and grade.isdigit() and (family.get('reducedLoad') or family.get('iso10642')):
        grade='0'+grade
    return material if grade==NO_CLASS else f'{material}-{grade}'

def designation(original,pair,family=None):
    if pair==DEFAULT:return original
    return original.replace('-A4','-'+label(pair,family),1)

def variant(app,diameter,length,family,pair,requested_name=None):
    shared=shared_choices().get(pair[0])
    f.require(pair in options(family) or (shared and pair[1]==NO_CLASS),'Такого материала и класса нет для этой серии.')
    row=f.specification(family,diameter)
    source=f.ROOT/row['path']
    index=row['lengthsMm'].index(length)
    name=requested_name or designation(f.name(diameter,length,family),pair,family)
    stat=source.stat()
    folder=f.ROOT/'Шаблоны'/'Исполнения по материалу'
    folder.mkdir(parents=True,exist_ok=True)
    target=project_files.variant_file(folder,f'Винт {family["name"]} М{diameter:g}×{length:g} {label(pair,family)}',
        (row['path'],length,pair,name,shared),(stat.st_size,stat.st_mtime_ns))
    if target.is_file():return target,index,name
    temp=folder/f'temp-{uuid.uuid4().hex}.m3d'
    try:
        shutil.copyfile(source,temp)
        with f.quiet(app):
            doc=app.Documents.Open(str(temp),False,False)
            f.require(doc,'Не удалось открыть копию модели.')
            try:
                part=f.doc3(doc).TopPart
                manager=f.manager(part)
                f.select(manager,index)
                f.verify(doc,diameter,length,family)
                embodiment=manager.CurrentEmbodiment
                if shared:
                    from material_catalog import assign
                    assign(doc,shared)
                elif pair!=DEFAULT:
                    embodiment.SetMaterial(*DESIGNATIONS[pair[0]])
                embodiment.Name=name
                embodiment.Update()
                f.require(f.doc3(doc).TopPart.Name==name,'КОМПАС не сохранил обозначение класса.')
                f.require(f.doc3(doc).TopPart.Material==(shared['name'] if shared else DESIGNATIONS[pair[0]][0]),
                          'КОМПАС не применил выбранный материал.')
                doc.Save()
            finally:
                doc.Close(0)
        try:temp.rename(target)
        except FileExistsError:pass
    finally:
        temp.unlink(missing_ok=True)
    return target,index,name

def use(diameter,length,insert,family,pair,requested_name=None):
    app=f.app()
    assembly=f.active_assembly(app) if insert else None
    target,index,name=variant(app,diameter,length,family,pair,requested_name)
    if assembly is not None:assembly.Active=True
    return lib.use_file(target,{'i':index,'name':name},insert,read_only=True)

def use_named_row(row,name,insert,shared=None):
    app=f.app()
    assembly=f.active_assembly(app) if insert else None
    source=(f.ROOT/row['path']).resolve()
    f.require(source.is_relative_to(lib.MODELS.resolve()) and source.is_file(),'Исходная модель не найдена.')
    f.require(lib.fingerprint(source)==row['stamp'],'Модель изменилась. Актуализируйте библиотеку.')
    index=row['i']
    folder=f.ROOT/'Шаблоны'/'Исполнения с именами'
    folder.mkdir(parents=True,exist_ok=True)
    text=Path(project_files.copy_names()[1].get(source,source.name)).stem
    if row.get('uid','file')!='file':text+=' '+row['name']
    material=shared['name'] if shared else row.get('hardware',{}).get('material','').replace('Сталь ','')
    target=project_files.variant_file(folder,f'{text} {material}',(row['path'],index,name,shared),row['stamp'],source.suffix)
    if not target.is_file():
        temp=folder/f'temp-{uuid.uuid4().hex}{source.suffix}'
        try:
            shutil.copyfile(source,temp)
            with f.quiet(app):
                doc=app.Documents.Open(str(temp),False,False)
                f.require(doc,'Не удалось открыть копию модели.')
                try:
                    manager=f.manager(f.doc3(doc).TopPart)
                    if index is None:
                        f.require(manager.EmbodimentCount==1,'Актуализируйте библиотеку для выбора исполнения.')
                        index=0
                    f.select(manager,index)
                    if shared:
                        from material_catalog import assign
                        assign(doc,shared)
                    emb=manager.CurrentEmbodiment
                    emb.Name=name
                    emb.Update()
                    f.require(f.doc3(doc).TopPart.Name==name,'КОМПАС не сохранил название.')
                    doc.Save()
                finally:doc.Close(0)
            try:temp.rename(target)
            except FileExistsError:pass
        finally:temp.unlink(missing_ok=True)
    if assembly is not None:assembly.Active=True
    return lib.use_file(target,{'i':index if index is not None else 0,'name':name},insert,read_only=True)
