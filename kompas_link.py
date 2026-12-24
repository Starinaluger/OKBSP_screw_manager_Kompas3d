"""Связь с запущенным КОМПАСом.

pywin32 хранит описания команд КОМПАСа в кэше. По умолчанию это временная папка Windows,
и очистка диска оставляет кэш наполовину удалённым. Поэтому у программы своя папка,
а испорченный кэш собирается заново.
"""
import pickle
import shutil
import sys
import threading

import pythoncom
import win32com

import local_settings

CACHE=local_settings.PROFILE/'gen_py'/f'{sys.version_info.major}.{sys.version_info.minor}'


def use_own_cache():
    """Вызвать до первого импорта win32com.client: он сразу читает кэш."""
    try:CACHE.mkdir(parents=True,exist_ok=True)
    except OSError:return
    index=CACHE/'dicts.dat'
    try:
        with index.open('rb') as handle:
            for _ in range(2):pickle.load(handle)
    except FileNotFoundError:pass
    except Exception:index.unlink(missing_ok=True)   # с повреждённым указателем не запустится сама программа
    win32com.__gen_path__=str(CACHE)
    sys.modules['win32com.gen_py'].__path__=[str(CACHE)]


use_own_cache()
from win32com.client import Dispatch, gencache  # noqa: E402

LOCK=threading.RLock()
OFFLINE='Запустите КОМПАС-3D v23 и повторите действие.'
BUSY='КОМПАС сейчас занят. Завершите в нём команду или закройте открытое окно и повторите действие.'
BROKEN='КОМПАС запущен, но связаться с ним не удалось. Перезапустите эту программу.'


def rebuild_cache():
    """Забыть загруженные описания и удалить их файлы: они соберутся при следующем обращении."""
    for name in [name for name in sys.modules if name.startswith('win32com.gen_py.')]:
        del sys.modules[name]
    for known in (gencache.clsidToTypelib,gencache.versionRedirectMap,gencache.demandGeneratedTypeLibraries):
        known.clear()
    if win32com.__gen_path__==str(CACHE):
        shutil.rmtree(CACHE,ignore_errors=True)
        CACHE.mkdir(parents=True,exist_ok=True)


def connect(program='Kompas.Application.7'):
    try:
        running=pythoncom.GetActiveObject(program).QueryInterface(pythoncom.IID_IDispatch)
    except pythoncom.com_error as error:
        raise RuntimeError(OFFLINE) from error
    with LOCK:
        for attempt in (1,2):
            try:
                return gencache.EnsureDispatch(Dispatch(running))
            except pythoncom.com_error as error:
                raise RuntimeError(BUSY) from error
            except Exception as error:
                if attempt==2:raise RuntimeError(BROKEN) from error
                rebuild_cache()
