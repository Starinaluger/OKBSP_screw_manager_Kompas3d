"""Копии крепежа рядом со сборкой, чтобы папка проекта не зависела от общей базы."""
from pathlib import Path
import hashlib
import os
import re
import shutil
import uuid

import fasteners as f
import local_settings

FOLDER='Крепёж ОКБСП'
OPTION='copyToProject'
# КОМПАС и Проводник ненадёжно работают с более длинными путями.
MAX_PATH=250


def enabled():
    return local_settings.read(local_settings.PREFERENCES,{}).get(OPTION,True) is not False


def relative_parts(path,root):
    """Путь внутри базы без общей папки: в разных сериях есть файлы с одинаковыми именами."""
    parts=path.relative_to(root).parts
    return parts[1:] if len(parts)>1 and parts[0] in (f.CFG['models'],'Шаблоны') else parts


def clean(text,limit=80):
    """Текст, пригодный для имени файла."""
    text=re.sub(r'[<>:"/\\|?*\x00-\x1f]',' ',text)
    return ' '.join(text.split())[:limit].strip(' .') or 'Модель'


def variant_file(folder,text,identity,version,suffix='.m3d',prefix=''):
    """Файл варианта в базе: понятное имя, код варианта и код состояния исходной модели."""
    code=lambda value,size:hashlib.sha256(repr(value).encode()).hexdigest()[:size]
    limit=max(20,min(80,235-len(str(folder))-len(prefix)-len(suffix)-22))
    return folder/f'{prefix}{clean(text,limit)} {code(identity,8)}-{code((identity,version),12)}{suffix}'


VARIANT=re.compile(r'(?:Исполнение )?(.+) ([0-9a-f]{8})-[0-9a-f]{12}')


def plain_names(paths,root):
    """Имена без материала. В разных сериях есть «6×30.m3d»: таким добавляем название папки."""
    groups={}
    for path in paths:groups.setdefault(path.name.casefold(),[]).append(path)
    names={}
    for group in groups.values():
        parts={path:relative_parts(path,root) for path in group}
        for path,own in parts.items():
            for count in range(1,len(own)+1):
                tail=[part.casefold() for part in own[-count:]]
                if not any(other!=path and [part.casefold() for part in twin[-count:]]==tail for other,twin in parts.items()):break
            names[path]=' '.join(own[-count:])
    return names


def copy_names():
    """Имена копий для всех моделей базы: (с материалом, без материала). Разным моделям — разные имена."""
    root=f.ROOT.resolve()
    originals,variants=[],[]
    for path in (Path(folder)/name for folder,_,found in os.walk(root) for name in found if name.lower().endswith('.m3d')):
        found=VARIANT.fullmatch(path.stem)
        if found:variants.append((path,found[1]+path.suffix,found[2]))
        else:originals.append(path)
    plain=plain_names(originals,root)
    import library   # каталог знает и крепёж, который перенесли в другую папку
    made_of={root/row['path']:row['hardware'].get('material','') for rows in library.entries(library.read_index()).values()
             for row in rows if row.get('hardware')}
    names={}
    for path,name in plain.items():
        material=made_of.get(path,'').replace('Сталь ','')
        names[path]=f'{name[:-len(path.suffix)]} {material}{path.suffix}' if material else name
    taken={name.casefold():'' for name in [*plain.values(),*names.values()]}
    clash=set()
    for _,name,code in variants:
        if taken.setdefault(name.casefold(),code)!=code:clash.add(name.casefold())
    for path,name,code in variants:
        names[path]=f'{name[:-len(path.suffix)]} ({code}){path.suffix}' if name.casefold() in clash else name
    return names,plain


def is_copy(path):
    """Файл назван как копия крепежа из базы."""
    return path.name.casefold() in {name.casefold() for names in copy_names() for name in names.values()}


def place(app,assembly,source):
    """Файл для вставки: копия в папке сборки или сам файл базы, если копирование выключено."""
    source=Path(source)
    # У сборок из базы есть ссылки на другие файлы, одной копии для них мало.
    if not enabled() or source.suffix.lower()!='.m3d':
        return source
    f.require(assembly.PathName,'Сначала сохраните сборку: крепёж копируется в её папку. '
              'Копирование можно отключить в настройках, вкладка «Библиотека».')
    source=source.resolve()
    names,plain=copy_names()
    folder=Path(assembly.PathName).parent
    target=folder/names.get(source,source.name)
    # Копия, вставленная до того, как в имени появился материал.
    if not target.is_file() and source in plain and (folder/plain[source]).is_file():
        target=folder/plain[source]
    # Крепёж проекта с базой не сравниваем: КОМПАС пересохраняет копии вместе со сборками.
    if target.is_file():
        return target
    f.require(len(str(target))<=MAX_PATH,'Слишком длинный путь для копии крепежа. Сократите путь к папке проекта.')
    opened=f.getdoc(app,source)
    f.require(not opened or not opened.Changed,'Сохраните изменения в файле крепежа перед вставкой.')
    pending=target.with_name('.'+uuid.uuid4().hex[:8]+'.tmp')
    try:
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,pending)
        pending.replace(target)
    except OSError as error:
        raise RuntimeError(f'Не удалось скопировать крепёж в папку проекта. {error}') from error
    finally:
        pending.unlink(missing_ok=True)
    return target
