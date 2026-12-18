"""Local, bounded cache for projected model geometry."""
import hashlib
from functools import lru_cache
import json
import os

import local_settings


VERSION=3
MAX_ENTRIES=192


def fingerprint(path):
    stat=path.stat()
    return stat.st_size,stat.st_mtime_ns,stat.st_ctime_ns


@lru_cache(maxsize=24)
def read_geometry(path):
    value=local_settings.read(path)
    if value is None:raise FileNotFoundError
    return value

def get(source,assignments,views,build):
    before=fingerprint(source)
    identity=(VERSION,str(source),before,assignments,views)
    key=hashlib.sha256(json.dumps(identity,ensure_ascii=False).encode('utf-8')).hexdigest()
    folder=local_settings.PROFILE/'Кэш предпросмотра'
    path=folder/(key+'.json')
    try:cached=read_geometry(path)
    except FileNotFoundError:cached=None
    if isinstance(cached,list) and len(cached)==len(views) and all(
            isinstance(view,dict) and {'name','curves','dimensions'}<=view.keys() for view in cached):
        return cached
    if cached is not None:read_geometry.cache_clear()
    if build is None:return None
    result=build()
    if any(view.get("massGrams",1) is None for view in result):return result
    try:
        if fingerprint(source)==before:
            local_settings.write(path,result)
            files=sorted(folder.glob('*.json'),key=lambda item:item.stat().st_mtime_ns,reverse=True)
            for old in files[MAX_ENTRIES:]:
                old.unlink(missing_ok=True)
    except OSError:
        pass
    return result
