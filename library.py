"""Read local KOMPAS models without writing changes to the source files."""
import hashlib
import json
import os
import re
import stat
import uuid
from pathlib import Path
import fasteners as f

MODELS = f.ROOT / f.CFG['models']
INDEX = f.ROOT / 'База данных' / 'Индекс.json'
BUILTIN = f.FAMILY['folder']
RESERVED = {row['path'] for family in f.FAMILIES.values() for row in family['files']}
HARDWARE = tuple(f.CFG.get('hardware',()))
RESERVED.update(row['path'] for row in HARDWARE)
LEGACY = f.CFG.get('legacy', {})
number = r'\d+(?:[.,]\d+)?'
times = r'\s*[xх×✕*]\s*'
pattern = re.compile(r'(?<![а-яa-z])[mм]\s*('+number+r')(?:'+times+'('+number+r')(?:'+times+'('+number+r'))?)?',re.I)
def size(text):
    match = pattern.search(text or '')
    if not match:
        return None, None
    d, second, third = match.groups()
    return tuple(float(x.replace(',', '.')) if x else None for x in (d,third or second))

def fmt(x):
    return f'{x:g}'.replace('.', ',') if x else '—'

def read_index():
    if not INDEX.exists():
        return dict(folders=[], files={}, warnings=[])
    return json.loads(INDEX.read_text('utf-8-sig'))

def is_link(p):
    return bool(p.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)

def fingerprint(p):
    info = p.stat()
    return [info.st_size, info.st_mtime_ns]

def catalog_stamps(records):
    # Windows provides size and last-write time in the directory listing.
    # Limit reuse to one refresh. Opening/inserting still checks the current file.
    folders={}
    for record in records:
        path=f.ROOT/record['path']
        folders.setdefault(path.parent,set()).add(path.name.casefold())
    stamps={}
    for folder,wanted in folders.items():
        try:
            with os.scandir(folder) as listing:
                for entry in listing:
                    if entry.name.casefold() not in wanted:continue
                    try:info=entry.stat()
                    except OSError:continue
                    if stat.S_ISREG(info.st_mode):
                        stamps[folder/entry.name]=[info.st_size,info.st_mtime_ns]
        except OSError:
            for name in wanted:
                path=folder/name
                if path.is_file():stamps[path]=fingerprint(path)
    return stamps

def copied_families(data):
    """Recognize renamed copies by their files, independent of the folder name."""
    if not data['files']:return {}
    candidates={}
    stamps=catalog_stamps(row for fam in f.FAMILIES.values() for row in fam["files"])
    for family in f.FAMILIES.values():
        for spec in family['files']:
            path=f.ROOT/spec['path']
            if path in stamps:
                candidates.setdefault(stamps[path][0],[]).append((path,family,spec))
    signature_index={}
    for fam in f.FAMILIES.values():
        for spec in fam['files']:
            signature=tuple(sorted(f.name(spec['d'],length,fam) for length in spec['lengthsMm']))
            signature_index.setdefault(signature,[]).append((fam,spec))
    folders={}
    for relative in data['files']:
        directory=Path(relative).relative_to(f.CFG['models']).parent.as_posix()
        if directory not in f.FAMILIES and directory!='.':
            folders.setdefault(directory,[]).append(relative)
    copies={}
    for directory,files in folders.items():
        source=None
        rows={}
        for relative in files:
            path=(f.ROOT/relative).resolve()
            if not path.is_relative_to(MODELS.resolve()) or not path.is_file():break
            record=data['files'][relative]
            indexed=record['rows']
            signature=tuple(sorted(row['name'] or '' for row in indexed))
            verified=signature_index.get(signature,()) if record.get('verified') else ()
            match=verified[0] if len(verified)==1 and tuple(row['name'] for row in indexed)==tuple(
                f.name(verified[0][1]['d'],length,verified[0][0]) for length in verified[0][1]['lengthsMm']) else None
            if match is None:
                possible=candidates.get(path.stat().st_size)
                if not possible:break
                content=path.read_bytes()
                match=next(((fam,spec) for original,fam,spec in possible if original.read_bytes()==content),None)
            if not match:break
            fam,spec=match
            if (source is not None and fam is not source) or spec['d'] in rows:break
            source=fam
            rows[spec['d']]=dict(spec,path=relative)
        else:
            if source:
                token=hashlib.sha256(directory.encode('utf8')).hexdigest()[:20]
                copies[directory]=dict(source,sourceFolder=source['folder'],folder=directory,
                                       name=Path(directory).name,notesPrefix='COPY-'+token+'-',
                                       files=[rows[d] for d in sorted(rows)])
    return copies

def inspect_model(a, p):
    opened = f.getdoc(a, p)
    if opened and opened.Changed:
        raise RuntimeError('есть несохранённые изменения')
    with f.quiet(a):
        doc = opened or a.Documents.Open(str(p),False,True)
        f.require(doc, 'не удалось открыть модель')
        try:
            part = f.doc3(doc).TopPart
            m = f.manager(part)
            count = m.EmbodimentCount
            f.require(count > 0,'нет доступных исполнений')
            rows = []
            for i in range(count):
                label = m.Embodiment(i).Name or ''
                d, length = size(label)
                if (d is None or length is None) and (not opened or i == m.CurrentEmbodimentIndex):
                    if not opened:
                        f.select(m, i)
                    try:
                        vs = f.variables(f.doc3(doc).TopPart)
                        if 'd' in vs and 'L' in vs:
                            dv, lv = vs['d'].Value, vs['L'].Value
                            if dv > 0 and lv > 0:
                                d, length = dv, lv
                    except Exception:
                        pass  # Some imported models have no variables.
                fd, fl = size(p.stem)
                rows.append(dict(i=i, name=label, d=d or fd,
                                 length=length or (fl if count==1 and (not d or d==fd) else None)))
            return rows
        finally:
            if not opened:
                doc.Close(0)

def scan(progress=lambda name: None):
    if not MODELS.is_dir():
        raise FileNotFoundError('Не найдена папка «Модели». Предыдущий индекс сохранён.')
    try:
        old = read_index()['files']
    except (ValueError, KeyError):
        old = {}
    try:
        a = f.app()
    except RuntimeError:
        a = None
    files, folders, warnings = {}, set(), []
    def fail(err):
        raise err
    for directory, dirs, filenames in os.walk(MODELS, onerror=fail):
        base = Path(directory)
        dirs[:] = sorted(n for n in dirs if not n.startswith(('.', '~')) and not is_link(base/n)
                         and not (base/n/'.okbsp-personal').is_file())
        here = base.relative_to(MODELS).as_posix()
        if here != '.':
            folders.add(here)
        for filename in sorted(filenames):
            p = base/filename
            if (p.suffix.lower() not in ('.m3d','.a3d') or
                    filename.lower().startswith(('~','.', 'temp-')) or is_link(p)):
                continue
            key = p.relative_to(f.ROOT).as_posix()
            if key in RESERVED:
                continue
            if key in LEGACY and hashlib.sha256(p.read_bytes()).hexdigest()==LEGACY[key]:
                continue
            progress(filename)
            stamp = fingerprint(p)
            cached = old.get(key,{})
            if stamp == cached.get('stamp') and cached.get('verified'):
                files[key] = cached
                continue
            rows = None
            if a is not None:
                try:
                    rows = inspect_model(a,p)
                except Exception as exc:
                    warnings.append(f'{filename} — {str(exc)[:155]}')
            verified = bool(rows)
            if not rows:
                d, length = size(p.stem)
                rows = [dict(i=None, name='', d=d, length=length)]
            files[key] = dict(stamp=stamp, verified=verified, rows=rows)
    if a is None and any(not item['verified'] for item in files.values()):
        warnings.append('КОМПАС не запущен. Для чтения исполнений запустите его и повторите обновление.')
    # Hide the old TORX-only folder while it contains only archived versions.
    old_folder = BUILTIN+'/TORX'
    if not any(k.startswith(f.CFG['models']+'/'+old_folder+'/') for k in files) and not any(
            x.startswith(old_folder+'/') for x in folders):
        folders.discard(old_folder)
    data = dict(folders=sorted(folders,key=str.casefold),files=files,warnings=warnings)
    tmp = INDEX.with_suffix('.'+uuid.uuid4().hex+'.tmp')
    try:
        tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
        os.replace(tmp, INDEX)
    finally:
        tmp.unlink(missing_ok=True)
    return data

def entries(data):
    by_identity={}
    by_model_name={}
    for path,record in data['files'].items():
        rel=Path(path)
        key=(rel.parent.name.casefold(),rel.name.casefold())
        by_identity.setdefault(key,[]).append(path)
        rows=record['rows']
        if record.get('verified') and len(rows)==1 and rows[0].get('name'):
            by_model_name.setdefault(rows[0]['name'].casefold(),[]).append(path)
    recognized={}
    input_specs=[]
    for spec in HARDWARE:
        path=Path(spec['path'])
        input_specs.append(dict(spec))
        if spec['kind']!='bolt':continue
        matches=by_model_name.get(spec['name'].casefold(),[])
        if not matches:
            matches=[candidate for candidate in by_identity.get((path.parent.name.casefold(),path.name.casefold()),[])
                     if not data['files'][candidate].get('verified')]
        for candidate in matches:
            if candidate==spec['path']:continue
            relocated=Path(candidate)
            if not relocated.is_absolute() and '..' not in relocated.parts and relocated.parts[0]==f.CFG['models']:
                input_specs.append(dict(spec,path=relocated.as_posix(),folder=relocated.parent.relative_to(f.CFG['models']).as_posix(),originalPath=spec['path']))
    stamps=catalog_stamps(input_specs)
    for spec in input_specs:
        if f.ROOT/spec['path'] not in stamps:continue
        recognized[spec['path']]=spec
    standards_by_folder={}
    for spec in recognized.values():
        standards_by_folder.setdefault(spec['folder'],set()).add(spec['standard'])
    for spec in recognized.values():
        if len(standards_by_folder[spec['folder']])>1 or spec['folder']=='.':
            spec['folder']=spec['standard'] if spec['folder']=='.' else spec['folder']+'/'+spec['standard']
    groups = {key:[] for key in data['folders']}
    for key, record in data['files'].items():
        if key in recognized:continue
        folder = Path(key).relative_to(f.CFG['models']).parent.as_posix()
        seen = {}
        for row in record['rows']:
            uid='file'
            if len(record['rows'])>1:
                label=row['name'] or str(row['i'])
                seen[label]=seen.get(label,0)+1
                uid=f"{label}#{seen[label]}"
            groups.setdefault(folder,[]).append(dict(row,path=key,stamp=record['stamp'],uid=uid))
    for spec in recognized.values():
        path=f.ROOT/spec['path']
        if path in stamps:
            groups.setdefault(spec['folder'],[]).append(
                dict(i=0, name=spec['name'], d=spec['d'], length=spec['length'], path=spec['path'],
                     stamp=stamps[path], uid='file', hardware=spec))
    for rows in groups.values():
        rows.sort(key=lambda row:(row['d'] or 1e6,row['length'] or 1e6,row['path'],row['i'] or 0))
    return groups

def use(row, insert):
    p = (f.ROOT / row['path']).resolve()
    f.require(p.is_relative_to(MODELS.resolve()) and p.suffix.lower() in ('.m3d','.a3d'),
              'Модель вне папки библиотеки.')
    f.require(p.is_file() and fingerprint(p)==row['stamp'], 'Файл изменился. Актуализируйте библиотеку.')
    return use_file(p, row, insert)

def use_file(p, row, insert, read_only=False, validate=None):
    a = f.app()
    assembly = f.active_assembly(a) if insert else None
    if assembly is not None:
        f.require(not assembly.PathName or Path(assembly.PathName)!=p,'Нельзя вставить сборку саму в себя.')
        from project_files import place
        p=place(a,assembly,p)
    opened = f.getdoc(a,p)
    if read_only and insert:
        f.require(not opened or not opened.Changed, 'Закройте изменённое исполнение перед вставкой.')
    doc = opened or a.Documents.Open(str(p),not insert,insert or read_only)
    f.require(doc,'Не удалось открыть '+p.name)
    try:
        part=f.doc3(doc).TopPart
        if validate:validate(part)
        m=f.manager(part)
        i = row['i']
        if i is None:
            f.require(m.EmbodimentCount==1 or not insert,
                      'У модели несколько исполнений. Актуализируйте библиотеку при запущенном КОМПАСе.')
        else:
            f.require(i<m.EmbodimentCount and (m.Embodiment(i).Name or '')==row['name'],
                      'Изменились исполнения. Актуализируйте библиотеку.')
            f.require(not (opened and doc.Changed and i!=m.CurrentEmbodimentIndex),
                      'Сохраните изменения перед сменой исполнения.')
            f.select(m,i)
        if not insert:
            doc.Active = True
            return 'Открыт файл '+p.name
        if assembly is None:
            return f.export_embodiment(doc,p,m.CurrentEmbodimentIndex)
        assembly.Active = True
        f.require(a.ActiveDocument.Reference==assembly.Reference,'Не удалось активировать сборку.')
        process = f.cast(assembly,'IKompasDocument3D1')
        from folder_placement import capture
        capture(assembly,p)
        import seat
        if seat.attempt(assembly,p,m.CurrentEmbodimentIndex):
            return (m.CurrentEmbodiment.Name or p.stem)+'  ·  '+seat.CURRENT.get().result
        f.require(process.ExecuteProcessOfInsertComponentFromFile(str(p),20071),
                  'Завершите текущую команду КОМПАСа и повторите.')
        return 'Щёлкните в сборке для размещения. Esc отменяет вставку.'
    finally:
        if insert and not opened:
            doc.Close(0)

