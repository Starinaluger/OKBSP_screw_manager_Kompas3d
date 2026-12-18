"""Shared presentation labels, independent from geometry and assembly names."""
import json
import uuid
import msvcrt
from fasteners import ROOT

FILE=ROOT/'База данных'/'Описания стандартов.json'

def stamp():
    try:
        s=FILE.stat()
        return s.st_mtime_ns,s.st_size,s.st_ino
    except FileNotFoundError:
        return None

def read():
    try:
        data=json.loads(FILE.read_text(encoding='utf-8-sig'))
    except FileNotFoundError:
        return {}
    if not isinstance(data,dict) or not all(isinstance(v,str) for v in data.values()):
        raise ValueError('Проверьте файл описаний стандартов в общей базе.')
    return data

def save(key,value,expected):
    value=value.strip()
    if len(value)>80 or any(c in value for c in '\r\n\t'):
        raise ValueError('Введите одну строку до 80 символов.')
    # Lock on the shared volume. Closing the handle releases it even on failure.
    with FILE.with_suffix('.lock').open('a+b') as handle:
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
        except OSError as exc:
            raise ValueError('Другой пользователь сохраняет описание. Повторите сохранение.') from exc
        data=read()
        if data.get(key)!=expected:
            raise ValueError('Описание уже изменено на другом ПК. Откройте редактор заново.')
        if value:data[key]=value
        else:data.pop(key,None)
        temp=FILE.with_name('.caption-'+uuid.uuid4().hex+'.tmp')
        try:
            temp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
            temp.replace(FILE)
        finally:
            temp.unlink(missing_ok=True)
        return data
