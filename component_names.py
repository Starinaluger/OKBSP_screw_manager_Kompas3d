"""Names shown in KOMPAS, independent of labels in the catalog tree."""
import json
import re
import uuid

import fasteners as f

FILE=f.ROOT/'База данных'/'Имена компонентов.json'
FIELDS=re.compile(r'\{(диаметр|длина|размер|материал)\}')

def read():
    if not FILE.exists():return {}
    return json.loads(FILE.read_text(encoding='utf8'))

def series(key):
    return key.rsplit(':',1)[0]

def adapt(template,nominal):
    if not template.strip() or '{диаметр}' in template or '{размер}' in template:
        return template
    if nominal and nominal!='—':
        digits=re.escape(nominal[1:]).replace(r'\.', '[.,]')
        prefix='[MmМм]' if nominal[0] in 'МM' else '[Ø⌀ø]'
        result,count=re.subn('('+prefix+r'\s*)'+digits+r'(?![\d.,]\d|\d)',r'\g<1>{диаметр}',template,count=1)
        if count:return result
    raise ValueError('Оставьте диаметр выбранной строки в названии или добавьте поле {размер}.')

def set_name(key,template):
    set_names([key],template)

def set_names(keys,template):
    template=' '.join(template.split())
    if '{' in FIELDS.sub('',template) or '}' in FIELDS.sub('',template):
        raise ValueError('Допустимые поля: {диаметр}, {длина}, {размер}, {материал}.')
    names=read()
    for key in keys:
        if template:names[key]=template
        else:names.pop(key,None)
    temp=FILE.with_name('.names-'+uuid.uuid4().hex+'.tmp')
    try:
        temp.write_text(json.dumps(names,ensure_ascii=False,indent=2),encoding='utf8')
        temp.replace(FILE)
    finally:temp.unlink(missing_ok=True)

def builtin(family,d):
    return f'catalog:{family["folder"]}:{d:g}'

def for_row(row):
    spec=row.get('hardware')
    category=spec['folder'] if spec else row['path']
    return f'model:{category}:{row["d"] or ""}'

def format_name(key,default,d=None,length=None,material='',prefix='М',names=None):
    template=(read() if names is None else names).get(key)
    if not template:return default
    dia=f'{d:g}' if d else ''
    length=f'{length:g}' if length else ''
    size=prefix+dia if dia else ''
    if length:size=f'{size}×{length}' if size else length
    fields={'диаметр':dia,'длина':length,'размер':size,'материал':material}
    return FIELDS.sub(lambda match:fields[match[1]],template).strip() or default
