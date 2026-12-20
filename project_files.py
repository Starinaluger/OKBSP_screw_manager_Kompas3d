"""Копии крепежа рядом со сборкой, чтобы папка проекта не зависела от общей базы."""
import filecmp
import hashlib
from pathlib import Path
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


def relative_path(source):
    """Путь внутри базы без общей папки: в разных сериях есть файлы с одинаковыми именами."""
    source=source.resolve()
    for base in (f.ROOT/f.CFG['models'],f.ROOT/'Шаблоны',f.ROOT):
        base=base.resolve()
        if source.is_relative_to(base):
            return source.relative_to(base)
    return Path(source.name)


def place(app,assembly,source):
    """Файл для вставки: копия в папке сборки или сам файл базы, если копирование выключено."""
    source=Path(source)
    # У сборок из базы есть ссылки на другие файлы, одной копии для них мало.
    if not enabled() or source.suffix.lower()!='.m3d':
        return source
    f.require(assembly.PathName,'Сначала сохраните сборку: крепёж копируется в её папку. '
              'Копирование можно отключить в настройках, вкладка «Библиотека».')
    opened=f.getdoc(app,source)
    f.require(not opened or not opened.Changed,'Сохраните изменения в файле крепежа перед вставкой.')
    target=Path(assembly.PathName).parent/FOLDER/relative_path(source)
    if target.is_file() and not filecmp.cmp(source,target,shallow=False):
        # Прежнюю копию используют другие сборки проекта, её не трогаем.
        token=hashlib.sha256(source.read_bytes()).hexdigest()[:8]
        target=target.with_name(f'{target.stem} {token}{target.suffix}')
    f.require(len(str(target))<=MAX_PATH,'Слишком длинный путь для копии крепежа. Сократите путь к папке проекта.')
    if target.is_file() and filecmp.cmp(source,target,shallow=False):
        return target
    f.require(not target.exists(),f'Копию крепежа изменили: {target.name}. Переименуйте этот файл и повторите вставку.')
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
