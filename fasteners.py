from pathlib import Path
import json, os, sys, shutil, uuid, math, re
import contextvars
from contextlib import contextmanager
from win32com.client import CastTo as cast, gencache, GetActiveObject

import local_settings

ROOT=local_settings.root()
CFG=json.loads((ROOT/'База данных'/'Каталог.json').read_text(encoding='utf-8-sig'))
FAMILY=CFG['families'][0]
P=FAMILY['prototype']
FILES={row['d']:row for row in FAMILY['files']}
SIZES={key:row['lengthsMm'] for key,row in FILES.items()}
FAMILIES={x['folder']:x for x in CFG['families']}
ROWS={key:{r['d']:r for r in fam['files']} for key,fam in FAMILIES.items()}
def specification(family,diameter):
    if 'sourceFolder' in family:
        return next(row for row in family['files'] if row['d']==diameter)
    return ROWS[family['folder']][diameter]

def name(d,l,family=FAMILY):
    return family.get('namePattern',P['namePattern']).format(d=f'{d:g}',L=f'{l:g}')
def path(d):
    return ROOT/FILES[d]['path']
def app():
    try:
        return gencache.EnsureDispatch(GetActiveObject('Kompas.Application.7'))
    except Exception as e:
        raise RuntimeError('Запустите КОМПАС-3D v23 и повторите действие.') from e
def require(ok,msg):
    if not ok: raise RuntimeError(msg)

# Папка, куда сохранить позицию вместо вставки в сборку (перетаскивание в Проводник).
EXPORT=contextvars.ContextVar('okbsp_export',default=None)

@contextmanager
def saving_to_folder(folder):
    token=EXPORT.set(Path(folder))
    try:yield
    finally:EXPORT.reset(token)

def active_assembly(a):
    """Сборка для вставки. При сохранении в папку сборка не нужна: None."""
    if EXPORT.get() is not None:return None
    assembly=a.ActiveDocument
    require(assembly and assembly.DocumentType==5,'Сделайте сборку активной в КОМПАСе.')
    return assembly

def free_name(folder,stem,suffix):
    stem=re.sub(r'[<>:"/\\|?*\x00-\x1f]',' ',stem)
    stem=' '.join(stem.split()).strip(' .')[:120].rstrip(' .') or 'Модель'
    target=folder/(stem+suffix)
    number=2
    while target.exists():
        target=folder/f'{stem} ({number}){suffix}'
        number+=1
    return target

def export_embodiment(doc,p,i):
    """Сохранить выбранное исполнение открытого файла отдельным файлом в папку EXPORT."""
    folder=EXPORT.get()
    require(p.suffix.lower()=='.m3d','Сборки из базы в папку не сохраняются: они ссылаются на другие файлы.')
    require(folder.is_dir(),'Папка не найдена: '+str(folder))
    part=doc3(doc).TopPart
    m=manager(part)
    target=free_name(folder,part.Name or p.stem,p.suffix)
    if m.EmbodimentCount==1:
        shutil.copyfile(p,target)
    else:
        require(m.Embodiment(i).SaveAs(str(target)) and target.is_file(),'КОМПАС не сохранил исполнение в папку.')
    return f'Сохранено: {target.name}  ·  {folder}'
def getdoc(a,p):
    for i in range(a.Documents.Count):
        x=a.Documents.Item(i)
        if x and x.PathName and Path(x.PathName)==p:return x
def doc3(doc):return cast(doc,'IKompasDocument3D')
def manager(pt):return cast(pt,'IEmbodimentsManager')
def variables(pt):
    result=cast(pt,'IFeature7').Variables(False,False)
    if result is None:
        return {}
    if not isinstance(result,(tuple,list)):
        result=(cast(result,'IVariable7'),)
    return {variable.Name:variable for variable in result}
def select(m,i):
    if m.CurrentEmbodimentIndex!=i:require(m.SetCurrentEmbodiment(i),'Не удалось сменить исполнение')
    require(m.CurrentEmbodimentIndex==i,'Проверьте номер исполнения')
def socket_depth(spec,length):
    drive=spec['drive']
    if length<spec.get('longFromMm',0):
        return drive['shortDepthMm']
    return drive['depthMm']

def point_angle(spec,length):
    return 120 if length<spec['longFromMm'] else 90

def verify(doc,d,l,family=FAMILY):
    spec=specification(family,d)
    part=doc3(doc).TopPart
    vs=variables(part)
    require(abs(vs['d'].Value-d)<1e-5 and abs(vs['L'].Value-l)<1e-5,'Несовпадение d или L')
    require(part.Name==name(d,l,family),'Проверьте имя исполнения '+part.Name)
    drive=spec['drive']
    require(abs(vs['tx'].Value-drive['diameterMm'])<1e-5 and
            abs(vs['t'].Value-socket_depth(spec,l))<1e-5,
            'Размеры шлица не совпадают с каталогом для М'+str(d))
    require(abs(vs['Pitch'].Value-spec['pitchMm'])<1e-5,'Ошибка шага резьбы')
    check_geom(part,d,l,spec,family.get("countersunk",False))
    ops=cast(part,'IModelContainer').Extrusions
    for j in range(ops.Count):
        op=cast(ops.Item(j),'IFeature7')
        require(op.Valid and not op.Excluded and not op.ObjectError,'Ошибка операции '+op.Name)
def check_geom(pt,d,l,spec,countersunk=False):
    ok,x,y,z,X,Y,Z=pt.GetGabarit(True,True)
    require(ok and abs(Z-z-l-(0 if countersunk else spec.get("heightMm",d)))<.001 and abs(X-x-spec['headMm'])<.001
            and abs(Y-y-spec['headMm'])<.001,'Габариты отличаются от выбранных')
@contextmanager
def quiet(a):
    prev=a.HideMessage
    try:
        a.HideMessage=1
        yield
    finally:a.HideMessage=prev
def generate(a,d):
    target=path(d)
    if target.exists():return target
    target.parent.mkdir(parents=True,exist_ok=True)
    temp=target.with_name('temp-'+uuid.uuid4().hex+'.m3d')
    shutil.copyfile(ROOT/P['template'],temp)
    with quiet(a):
        doc=a.Documents.Open(str(temp),False,False)
        require(doc,'Не удалось открыть копию шаблона')
        try:
            model=doc3(doc)
            m=manager(model.TopPart)
            require(m.EmbodimentCount==1,'В шаблоне должно быть одно исполнение')
            vs=variables(model.TopPart)
            # Update the working copy only. Dimensions in ISO 14579, table 1.
            for var,key in [('tx','diameterMm'),('t','depthMm')]:
                values=[(diam,row['drive'][key]) for diam,row in sorted(FILES.items())]
                vs[var].Expression=''.join(f'(d=={diam})?{val}:' for diam,val in values[:-1])+str(values[-1][1])
            for i,l in enumerate(SIZES[d]):
                if i:
                    select(m,0)
                    require(m.AddEmbodiment(0,False,'TX'+str(d),str(i).zfill(2),''),'Не создано исполнение')
                    select(m,i)
                vs=variables(model.TopPart)
                if abs(vs['d'].Value-d)>1e-5:
                    vs['d'].Value=d
                vs['L'].Value=l
                require(model.RebuildDocument(),'Ошибка перестроения')
                e=m.CurrentEmbodiment
                e.Name=name(d,l)
                e.Update()
                for marking_type in (1,2):
                    require(m.SetEmbodimentMarking(i,marking_type,''),'Не удалось очистить обозначение')
                verify(doc,d,l)
            select(m,0)
            doc.Save()
        finally:doc.Close(0)
        doc=a.Documents.Open(str(temp),False,True)
        try:
            m=manager(doc3(doc).TopPart)
            for i,l in enumerate(SIZES[d]):
                select(m,i)
                verify(doc,d,l)
        finally:doc.Close(0)
    temp.rename(target)
    return target
def action(d,l,insert=False,family=FAMILY):
    a=app()
    assembly=active_assembly(a) if insert else None
    row=specification(family,d)
    lengths=row['lengthsMm']
    p=generate(a,d) if family is FAMILY else ROOT/row['path']
    require(p.is_file(),'Не найден файл '+str(p))
    i=lengths.index(l)
    if assembly is not None:
        from project_files import place
        p=place(a,assembly,p)
    opened=getdoc(a,p)
    if not insert:
        doc=opened or a.Documents.Open(str(p),True,False)
        doc.Active=True
        m=manager(doc3(doc).TopPart)
        if opened and doc.Changed and i!=m.CurrentEmbodimentIndex:
            raise RuntimeError('Сохраните изменения в открытом винте перед сменой исполнения.')
        select(m,i)
        verify(doc,d,l,family)
        return 'Открыт '+name(d,l,family)
    # KOMPAS v23 takes the active embodiment when it starts prAddPartFromFile.
    doc=opened or a.Documents.Open(str(p),False,True)
    require(doc,'Не удалось открыть винт.')
    try:
        m=manager(doc3(doc).TopPart)
        require(m.EmbodimentCount==len(lengths) and m.Embodiment(i).Name==name(d,l,family),'Исполнения файла отличаются от каталога')
        prev=m.CurrentEmbodimentIndex
        if opened and doc.Changed and prev!=i:
            raise RuntimeError('Сохраните изменения винта перед сменой исполнения.')
        select(m,i)
        verify(doc,d,l,family)
        if assembly is None:
            return export_embodiment(doc,p,i)
        assembly.Active=True
        require(a.ActiveDocument.Reference==assembly.Reference,'Не удалось активировать сборку.')
        process=cast(assembly,'IKompasDocument3D1')
        from folder_placement import capture
        capture(assembly,p)
        import seat
        if seat.attempt(assembly,p,i):
            return f'{name(d,l,family)}  ·  {seat.CURRENT.get().result}'
        require(process.ExecuteProcessOfInsertComponentFromFile(str(p),20071),
                'КОМПАС не начал размещение. Завершите текущую команду и повторите.')
    finally:
        if not opened:doc.Close(0)
    return f'М{d}×{l}  ·  Щелчок — разместить, Esc — отменить'

