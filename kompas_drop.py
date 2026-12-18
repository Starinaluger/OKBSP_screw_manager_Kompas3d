"""Resolve the KOMPAS document and model under a Windows drag point."""
import math
import os

import pythoncom
from win32com.client import VARIANT
import win32gui
import win32process

import fasteners as f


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


def set_transparency(doc,part,percent):
    f.require(not doc.ReadOnly,'Документ КОМПАСа открыт только для чтения.')
    f.require(0<=percent<=100,'Допустимая прозрачность от 0 до 100%.')
    color=f.cast(part,'IColorParam7')
    original=(color.UseColor,color.Color,color.Transparency)
    target=(100-percent)/100
    try:
        color.UseColor=0
        color.Color=original[1]
        color.Transparency=target
        f.require(part.Update() and math.isclose(color.Transparency,target,abs_tol=1e-6),
                  'КОМПАС не сохранил прозрачность компонента.')
    except Exception:
        color.UseColor,color.Color,color.Transparency=original
        part.Update()
        raise


def open_component(part):
    f.require(part.Detail and not part.IsLocal and part.FileName and os.path.isfile(part.FileName),
              'У компонента нет отдельного доступного файла детали.')
    param=part.GetOpenDocumentParam()
    param.Visible=True
    param.ReadOnly=False
    doc=part.OpenSourceDocument(param)
    f.require(doc and doc.DocumentType==4 and not doc.ReadOnly,'Деталь недоступна для редактирования.')
    return doc
