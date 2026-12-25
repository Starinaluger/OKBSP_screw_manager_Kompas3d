"""Resolve the KOMPAS document and model under a Windows drag point."""
from contextlib import contextmanager, suppress
from dataclasses import dataclass
import math
import os
from pathlib import Path
import time

import pythoncom
from win32com.client import VARIANT
import win32gui
import win32process

import fasteners as f
from project_files import FOLDER, is_copy


def window_process(hwnd):
    return win32process.GetWindowThreadProcessId(hwnd)[1]


def document_at(point, application=None):
    hit = win32gui.WindowFromPoint(point)
    if not hit:
        return None
    application = application or f.app()
    if window_process(hit)!=window_process(int(application.MainWindowHandle)):
        return None
    docs=application.Documents
    active=application.ActiveDocument
    candidates=[active]
    candidates.extend(docs.Item(i) for i in range(docs.Count))
    seen=set()
    for doc in candidates:
        if not doc or doc.DocumentType not in (4,5) or doc.Reference in seen:
            continue
        seen.add(doc.Reference)
        frames=doc.DocumentFrames
        if not frames:
            continue
        for i in range(frames.Count):
            frame=frames.Item(i)
            view=int(frame.GetHWND())
            if view==hit or win32gui.IsChild(view,hit):
                return doc,frame,win32gui.GetAncestor(hit,2)
    return None


def component_at(doc,frame,point):
    x,y=win32gui.ScreenToClient(int(frame.GetHWND()),point)
    ok,*ray=frame.GetPickRay(x,y)
    if not ok:
        return None
    vector=VARIANT(pythoncom.VT_ARRAY|pythoncom.VT_R8,ray)
    hit=f.cast(doc,'IKompasDocument3D1').FindNearestObject(vector,None)
    if hit:
        return f.cast(f.cast(hit,'IModelObject').Part,'IPart7')
    return None


@dataclass
class MaterialTarget:
    """Деталь сборки, на которую сбросили материал."""
    assembly: int
    path: Path
    name: str
    material: str
    embodiment: int
    embodiments: int
    marking: str
    component: object = None


class ChangedSince(RuntimeError):
    """Свойства изменили после нашего действия, отмена затрёт эту правку."""


# ksUseColorEnum
COLOR_OWN,COLOR_OWNER,COLOR_SOURCE=0,1,2
FACES=6
OPTICS=('Ambient','Diffuse','Specularity','Shininess','Emission')


def sequence(value):
    if value is None:
        return ()
    return value if isinstance(value,(tuple,list)) else (value,)


def color_state(item):
    color=f.cast(item,'IColorParam7')
    return dict(mode=color.UseColor,Color=color.Color,Transparency=color.Transparency,
                **{name:getattr(color,name) for name in OPTICS})


def put_color(item,state):
    """Вернуть режим цвета, а для собственного цвета и сами значения."""
    color=f.cast(item,'IColorParam7')
    color.UseColor=state['mode']
    if state['mode'] in (COLOR_OWN,-1):
        for name in ('Color',*OPTICS,'Transparency'):
            setattr(color,name,state[name])


def same_color(item,state):
    color=f.cast(item,'IColorParam7')
    return color.Color==state['Color'] and math.isclose(color.Transparency,state['Transparency'],abs_tol=1e-3)


def painted_objects(part,deadline=math.inf):
    """Тела и грани: (номер, объект, есть ли свой цвет). Свой цвет перекрывает цвет детали."""
    feature=f.cast(part,'IFeature7')
    index=0
    for group in (lambda:feature.ResultBodies,lambda:feature.ModelObjects(FACES)):
        for item in sequence(group()):
            if time.monotonic()>deadline:
                raise TimeoutError
            yield index,item,f.cast(item,'IColorParam7').UseColor!=COLOR_OWNER
            index+=1


def may_be_painted(part,seconds=1.5):
    """Есть ли свои цвета у тел и граней. На сложных моделях ответ «возможно» тоже True."""
    try:
        return any(own for _,_,own in painted_objects(part,time.monotonic()+seconds))
    except TimeoutError:
        return True


def clear_painting(part):
    """Вернуть телам и граням цвет детали. Возвращает (число ошибок, прежние цвета для отмены)."""
    failed=0
    items=list(painted_objects(part))
    previous=[]
    for index,item,own in items:
        if not own:
            continue
        try:
            state=color_state(item)
            color=f.cast(item,'IColorParam7')
            color.UseColor=COLOR_OWNER
            f.cast(item,'IModelObject').Update()
            failed+=color.UseColor!=COLOR_OWNER
            previous.append((index,state))
        except Exception:
            failed+=1
    return failed,(len(items),previous)


def restore_painting(part,record):
    """Вернуть цвета тел и граней. Возвращает, сколько вернуть не удалось."""
    if not record or not record[1]:
        return 0
    total,previous=record
    items=[item for _,item,_ in painted_objects(part)]
    if len(items)!=total:
        # Геометрию изменили: номера граней больше не соответствуют записанным.
        return len(previous)
    failed=0
    for index,state in previous:
        try:
            put_color(items[index],state)
            f.cast(items[index],'IModelObject').Update()
        except Exception:
            failed+=1
    return failed


def material_state(doc):
    part=f.doc3(doc).TopPart
    embodiment=f.manager(part).CurrentEmbodiment
    return dict(material=embodiment.Material or '',density=embodiment.Density,color=color_state(part))


def restore_material(doc,before,after,painting,force):
    part=f.doc3(doc).TopPart
    embodiment=f.manager(part).CurrentEmbodiment
    if not force and ((embodiment.Material or '')!=after['material'] or not same_color(part,after['color'])):
        raise ChangedSince('Материал или цвет детали с тех пор изменили.')
    embodiment.SetMaterial(before['material'],before['density'])
    embodiment.Update()
    put_color(part,before['color'])
    part.Update()
    part=f.doc3(doc).TopPart
    f.require((f.manager(part).CurrentEmbodiment.Material or '')==before['material'],'КОМПАС не вернул прежний материал.')
    return restore_painting(part,painting)


def open_document(reference):
    documents=f.app().Documents
    for i in range(documents.Count):
        doc=documents.Item(i)
        if doc and doc.Reference==reference:
            return doc
    return None


def refresh_windows(doc):
    frames=doc.DocumentFrames
    for i in range(frames.Count):
        frames.Item(i).RefreshWindow()


def show_source_color(assembly,target):
    """Показывать в сборке цвет из файла детали. Возвращает вставки с прежним режимом цвета."""
    components=[target.component] if target.component is not None else []
    parts=f.doc3(assembly).TopPart.Parts
    for i in range(parts.Count):
        part=f.cast(parts.Item(i),'IPart7')
        if (part.FileName and os.path.normcase(part.FileName)==os.path.normcase(str(target.path))
                and f.manager(part).CurrentEmbodimentIndex==target.embodiment):
            components.append(part)
    switched=[]
    for part in components:
        state=color_state(part)
        if state['mode']!=COLOR_SOURCE:
            f.cast(part,'IColorParam7').UseColor=COLOR_SOURCE
            part.Update()
            switched.append((part,state))
    return switched


def in_library(path):
    """Файл базы или его копия в проекте: одной копией пользуются все вставки."""
    path=Path(path).resolve()
    return path.is_relative_to(f.ROOT.resolve()) or FOLDER in path.parts or is_copy(path)


@contextmanager
def undo_step(doc):
    """Объединить изменения в один шаг отмены КОМПАСа, если документ это поддерживает."""
    model=f.doc3(doc)
    with suppress(Exception):
        model.UndoContainer=True
    try:
        yield
    finally:
        with suppress(Exception):
            model.UndoContainer=False


@contextmanager
def selected_embodiment(doc,index):
    m=f.manager(f.doc3(doc).TopPart)
    previous=m.CurrentEmbodimentIndex
    f.select(m,index)
    try:
        yield
    finally:
        f.select(m,previous)


@contextmanager
def editable_file(path,embodiment,embodiments,marking):
    """Файл детали с нужным исполнением. Сохраняется, только если блок завершился без ошибки."""
    application=f.app()
    f.require(not in_library(path),'Файл библиотеки менять нельзя.')
    f.require(path.is_file() and os.access(path,os.W_OK),'Файл детали доступен только для чтения.')
    opened=f.getdoc(application,path)
    f.require(not opened or not opened.Changed,
              'Деталь открыта и содержит несохранённые изменения. Сохраните её и повторите.')
    with f.quiet(application):
        doc=opened or application.Documents.Open(str(path),False,False)
        f.require(doc,'Не удалось открыть файл детали.')
        try:
            f.require(doc.DocumentType==4 and not doc.ReadOnly,'Деталь недоступна для редактирования.')
            m=f.manager(f.doc3(doc).TopPart)
            f.require(m.EmbodimentCount==embodiments and
                      (m.GetEmbodimentMarking(embodiment,1,False) or '')==marking,
                      'Исполнения в файле отличаются от сборки. Обновите сборку и повторите.')
            with selected_embodiment(doc,embodiment):
                yield doc
                # В скрытом окне новый цвет попадает в свойства, но не на модель, пока её не перестроить.
                f.doc3(doc).RebuildDocument()
            doc.Save()
            f.require(not doc.Changed,'КОМПАС не сохранил файл детали.')
        finally:
            if not opened:
                doc.Close(0)


def part_document_at(point):
    """Открытая деталь под курсором, иначе None."""
    found=document_at(point,f.app())
    return found[0] if found and found[0].DocumentType==4 else None


def dropped_component(point):
    """Сборка и деталь под курсором. None — сброс не в КОМПАС."""
    application=f.app()
    hit=win32gui.WindowFromPoint(point)
    if not hit or window_process(hit)!=window_process(int(application.MainWindowHandle)):
        return None
    found=document_at(point,application)
    f.require(found and found[0].DocumentType==5,'Отпустите кнопку мыши над деталью в окне КОМПАСа.')
    doc,frame,_=found
    part=component_at(doc,frame,point)
    f.require(part,'Под курсором нет детали.')
    return doc,part


def display_target(point):
    """Открытая деталь целиком или деталь сборки под курсором."""
    doc=part_document_at(point)
    return (doc,f.doc3(doc).TopPart) if doc else dropped_component(point)


def material_target(point):
    """Проверить деталь для назначения материала. Ничего не меняет. None — сброс не в КОМПАС."""
    found=dropped_component(point)
    if found is None:
        return None
    doc,part=found
    f.require(part.Detail and not part.IsLocal and part.FileName and os.path.isfile(part.FileName),
              'У компонента нет отдельного доступного файла детали.')
    f.require(not part.Standard and not in_library(part.FileName),
              'Это крепёж из библиотеки, его файл общий. Выберите материал в карточке крепежа перед вставкой.')
    m=f.manager(part)
    index=m.CurrentEmbodimentIndex
    return MaterialTarget(doc.Reference,Path(part.FileName),part.Name or Path(part.FileName).stem,
                          part.Material or '',index,m.EmbodimentCount,
                          m.GetEmbodimentMarking(index,1,False) or '',part)


def rebuild_assembly(reference,change,component,color):
    """Изменить вставки и перестроить сборку. True, если деталь показывает нужный цвет."""
    assembly=open_document(reference)
    if assembly is None:
        return False
    try:
        with undo_step(assembly):
            change(assembly)
        rebuilt=f.doc3(assembly).RebuildDocument()
        refresh_windows(assembly)
        return bool(rebuilt and (color is None or same_color(component,color)))
    except Exception:
        # Файл детали уже сохранён, сборку можно обновить вручную.
        return False


def assign_material(target,row,assign,repaint=False):
    """Записать материал, цвет и прозрачность в файл детали и показать их в сборке.

    Возвращает (сборка показывает новый цвет, сколько тел и граней не перекрашено, отмена).
    """
    failed,painting=0,None
    place=target.path,target.embodiment,target.embodiments,target.marking
    with editable_file(*place) as doc:
        before=material_state(doc)
        assign(doc,row)
        if repaint:
            failed,painting=clear_painting(f.doc3(doc).TopPart)
        after=material_state(doc)
    switched=[]
    shown=rebuild_assembly(target.assembly,lambda doc:switched.extend(show_source_color(doc,target)),
                           target.component,after['color'])

    def undo(force=False):
        with editable_file(*place) as doc:
            lost=restore_material(doc,before,after,painting,force)

        def restore_modes(assembly):
            for part,state in switched:
                put_color(part,state)
                part.Update()
        shown=rebuild_assembly(target.assembly,restore_modes,target.component,None)
        return ('Файл детали сохранён.' if shown else 'Файл детали сохранён. Перестройте сборку в КОМПАСе.')+lost_colors(lost)
    return shown,failed,undo


def lost_colors(count):
    return f' Не возвращены цвета тел и граней: {count}.' if count else ''


def assign_to_document(doc,row,assign,repaint=False):
    """Назначить материал открытой детали без сохранения. Возвращает (сколько не перекрашено, отмена)."""
    f.require(not doc.ReadOnly,'Деталь открыта только для чтения.')
    failed,painting=0,None
    reference=doc.Reference
    m=f.manager(f.doc3(doc).TopPart)
    index=m.CurrentEmbodimentIndex
    place=Path(doc.PathName or ''),index,m.EmbodimentCount,m.GetEmbodimentMarking(index,1,False) or ''
    before=material_state(doc)
    with undo_step(doc):
        assign(doc,row)
        if repaint:
            failed,painting=clear_painting(f.doc3(doc).TopPart)
        # Цвет в свойствах мог уже совпадать, а модель остаться прежнего цвета.
        f.doc3(doc).RebuildDocument()
    after=material_state(doc)
    refresh_windows(doc)

    def undo(force=False):
        opened=open_document(reference)
        if opened is None:
            # Деталь закрыли. Если её сохранили, вернуть материал в файле.
            f.require(place[0].is_file(),'Деталь закрыта, отменять нечего.')
            with editable_file(*place) as file:
                lost=restore_material(file,before,after,painting,force)
            return 'Файл детали сохранён.'+lost_colors(lost)
        f.require(not opened.ReadOnly,'Деталь открыта только для чтения.')
        with undo_step(opened),selected_embodiment(opened,index):
            lost=restore_material(opened,before,after,painting,force)
            f.doc3(opened).RebuildDocument()
        refresh_windows(opened)
        return 'Сохраните деталь в КОМПАСе.'+lost_colors(lost)
    return failed,undo


def set_transparency(doc,part,percent):
    """Прозрачность вставки в сборке или открытой детали. Материал не меняется. Возвращает отмену."""
    f.require(not doc.ReadOnly,'Документ КОМПАСа открыт только для чтения.')
    f.require(0<=percent<=100,'Допустимая прозрачность от 0 до 100%.')
    color=f.cast(part,'IColorParam7')
    before=color_state(part)
    wanted=dict(before,mode=COLOR_OWN if doc.DocumentType==5 else before['mode'],Transparency=(100-percent)/100)
    if same_color(part,wanted):
        return None
    with undo_step(doc):
        try:
            if doc.DocumentType==4:
                color.Transparency=wanted['Transparency']
            else:
                if before['mode']==COLOR_OWN:
                    # Если цвет из файла детали уже подходит, вернуть его вместо собственного.
                    color.UseColor=COLOR_SOURCE
                    part.Update()
                if not same_color(part,wanted):
                    put_color(part,wanted)
            part.Update()
            f.require(same_color(part,wanted),'КОМПАС не сохранил прозрачность детали.')
        except Exception:
            put_color(part,before)
            part.Update()
            raise
    refresh_windows(doc)
    return color_undo(doc,part,before,wanted)


def color_undo(doc,part,before,wanted):
    """Отмена изменения цвета вставки или открытой детали."""
    reference=doc.Reference

    def undo(force=False):
        opened=open_document(reference)
        f.require(opened,'Документ закрыт, отменить прозрачность нельзя.')
        item=f.doc3(opened).TopPart if opened.DocumentType==4 else part
        if not force and not same_color(item,wanted):
            raise ChangedSince('Цвет или прозрачность детали с тех пор изменили.')
        with undo_step(opened):
            put_color(item,before)
            item.Update()
        refresh_windows(opened)
        return ''
    return undo


def restore_transparency(doc,part,material_opacity):
    """Вернуть детали прозрачность её материала.

    В сборке вставка снова берёт цвет из файла детали; свой цвет вставки остаётся,
    меняется только прозрачность. В окне детали прозрачность берётся из базы материалов:
    material_opacity(название) возвращает Transparency КОМПАСа (1 — непрозрачная).
    Возвращает (отмена или None, итоговая Transparency).
    """
    f.require(not doc.ReadOnly,'Документ КОМПАСа открыт только для чтения.')
    color=f.cast(part,'IColorParam7')
    before=color_state(part)
    if doc.DocumentType==4:
        opacity=material_opacity(part.Material or '')
        wanted=dict(before,Transparency=opacity)
        if same_color(part,wanted):
            return None,opacity
        with undo_step(doc):
            try:
                color.Transparency=opacity
                part.Update()
                f.require(same_color(part,wanted),'КОМПАС не сохранил прозрачность детали.')
            except Exception:
                put_color(part,before)
                part.Update()
                raise
        refresh_windows(doc)
        return color_undo(doc,part,before,wanted),opacity
    with undo_step(doc):
        try:
            if before['mode']!=COLOR_SOURCE:
                color.UseColor=COLOR_SOURCE
                part.Update()
            source=color_state(part)
            if before['mode'] in (COLOR_OWN,-1) and before['Color']!=source['Color']:
                # Свой цвет вставки оставить, из файла детали взять только прозрачность.
                put_color(part,dict(before,Transparency=source['Transparency']))
                part.Update()
        except Exception:
            put_color(part,before)
            part.Update()
            raise
    after=color_state(part)
    if after['mode']==before['mode'] and same_color(part,before):
        return None,after['Transparency']
    refresh_windows(doc)
    return color_undo(doc,part,before,after),after['Transparency']


def open_component(part):
    f.require(part.Detail and not part.IsLocal and part.FileName and os.path.isfile(part.FileName),
              'У компонента нет отдельного доступного файла детали.')
    param=part.GetOpenDocumentParam()
    param.Visible=True
    param.ReadOnly=False
    doc=part.OpenSourceDocument(param)
    f.require(doc and doc.DocumentType==4 and not doc.ReadOnly,'Деталь недоступна для редактирования.')
    return doc
