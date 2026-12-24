"""Диаметр и длина винта по отверстию, выделенному в КОМПАСе. Модель только читается."""
from dataclasses import dataclass
import math

import fasteners as f

FACE,EDGE=6,7
# ГОСТ 11284 / ISO 273: точный, средний и грубый ряды сквозных отверстий.
CLEARANCE={1.6:(1.7,1.8,2),2:(2.2,2.4,2.6),2.5:(2.7,2.9,3.1),3:(3.2,3.4,3.6),4:(4.3,4.5,4.8),
           5:(5.3,5.5,5.8),6:(6.4,6.6,7),8:(8.4,9,10),10:(10.5,11,12),12:(13,13.5,14.5),
           14:(15,15.5,16.5),16:(17,17.5,18.5),20:(21,22,24)}
TOLERANCE=.11


# Запас до дна глухого отверстия: недорез резьбы и стружка.
BOTTOM=3


@dataclass
class Hole:
    diameter: float
    depth: float
    blind: bool = False
    # Сколько диаметров резьбы нужно вкрутить: сталь 1, лёгкие сплавы 1,5.
    engagement: float = 1


@dataclass
class Suggestion:
    d: float
    length: float
    note: str
    warning: str = ''


def mismatch(hole,d,pitch):
    """(отличие от ближайшего отверстия под этот винт, резьбовое ли оно)."""
    thread=min(abs(hole-value) for value in (d-1.0825*pitch,d-pitch,d))
    clearance=min((abs(hole-value) for value in CLEARANCE.get(d,())),default=math.inf)
    return min(thread,clearance),thread<=clearance


def number(value,digits=2):
    return f'{value:.{digits}f}'.rstrip('0').rstrip('.').replace('.',',')


def suggest(holes,specs,more=()):
    """Размер винта по отверстиям или None.

    Для сквозного и резьбового отверстий под один винт глубины складываются.
    Одинаковые отверстия считаются за одно. До дна глухого остаётся BOTTOM мм.
    more — невыделенные ступени того же отверстия: добавляют глубину и дно.
    """
    if not holes:
        return None
    smallest=min(holes,key=lambda hole:hole.diameter)
    error,d=min((mismatch(smallest.diameter,d,row['pitchMm'])[0],d) for d,row in specs.items())
    # ⌀3,4 — и проход под М3, и резьба М4. Решает резьба на следующей ступени.
    pairs=[]
    for size,row in specs.items():
        gap,thread=mismatch(smallest.diameter,size,row['pitchMm'])
        for hole in more:
            rest,threaded=mismatch(hole.diameter,size,row['pitchMm'])
            if hole.diameter<smallest.diameter and max(gap,rest)<=TOLERANCE and threaded and not thread:
                pairs.append((gap+rest,size,gap))
    if pairs:
        _,d,error=min(pairs)
    if error>TOLERANCE:
        return None
    pitch=specs[d]['pitchMm']
    unique={}
    for hole in (*holes,*more):
        if mismatch(hole.diameter,d,pitch)[0]<=TOLERANCE:
            key=round(hole.diameter,2)
            if key not in unique or hole.depth>unique[key].depth:
                unique[key]=hole
    depth=sum(hole.depth for hole in unique.values())
    blind=any(hole.blind for hole in unique.values())
    room=depth-BOTTOM if blind else depth
    lengths=specs[d]['lengthsMm']
    length=max((value for value in lengths if value<=room+.05),default=min(lengths))
    note=f'По отверстию ⌀{number(smallest.diameter)}, глубина {number(depth,1)}'+(', глухое' if blind else '')
    warning=''
    if length>depth+.05:
        warning='Винт длиннее отверстия'
    elif length>room+.05:
        warning=f'До дна меньше {BOTTOM} мм'
    else:
        threads=[hole for hole in unique.values() if mismatch(hole.diameter,d,pitch)[1]]
        if threads:
            screwed=length-sum(hole.depth for hole in unique.values() if hole not in threads)
            needed=max(hole.engagement for hole in threads)*d
            if screwed<needed-.05:
                warning=(f'Вкрутится {max(0,int(screwed/pitch+.01))} витков, '
                         f'рекомендуется от {math.ceil(needed/pitch-.01)}')
    return Suggestion(d,length,note,warning)


def suggest_set(hole,room,gap,specs):
    """Размер установочного винта: от упора до края отверстия, чтобы винт не выступал."""
    error,d=min((min(abs(hole.diameter-value) for value in
                     (d-1.0825*row['pitchMm'],d-row['pitchMm'],d)),d) for d,row in specs.items())
    if error>TOLERANCE:
        return None
    pitch,lengths=specs[d]['pitchMm'],specs[d]['lengthsMm']
    length=max((value for value in lengths if value<=room+.05),default=min(lengths))
    note=f'По отверстию ⌀{number(hole.diameter)}, от упора до края {number(room,1)}'
    warning=''
    screwed=min(length-gap,hole.depth)
    needed=hole.engagement*d
    if length>room+.05:
        warning=f'Винт выступит на {number(length-room,1)} мм'
    elif screwed<needed-.05:
        warning=(f'Вкрутится {max(0,int(screwed/pitch+.01))} витков, '
                 f'рекомендуется от {math.ceil(needed/pitch-.01)}')
    return Suggestion(d,length,note,warning)


def axis_of(surface):
    """Ось цилиндра перпендикулярна его нормалям в двух разных точках."""
    low,high=surface.ParamUMin,surface.ParamUMax
    middle=(surface.ParamVMin+surface.ParamVMax)/2
    first=surface.GetNormal(low,middle)[-3:]
    second=surface.GetNormal(low+(high-low)/4,middle)[-3:]
    axis=(first[1]*second[2]-first[2]*second[1],first[2]*second[0]-first[0]*second[2],
          first[0]*second[1]-first[1]*second[0])
    size=math.sqrt(sum(value*value for value in axis))
    f.require(size>1e-6,'Не удалось определить ось отверстия.')
    return tuple(value/size for value in axis)


def cylinder(face):
    """(диаметр, глубина) цилиндрической грани отверстия; для вала и других граней None."""
    if not face.IsCylinder or face.NormalOrientation:
        return None
    diameter=2*face.Radius
    surface=face.MathSurface
    ok,x,y,z,X,Y,Z=surface.GetGabarit()
    if not ok:
        return None
    axis=axis_of(surface)
    share,extent=max((abs(value),length) for value,length in zip(axis,(X-x,Y-y,Z-z)))
    # Габарит наклонного цилиндра: L·cos + D·sin.
    depth=(extent-diameter*math.sqrt(max(0,1-share*share)))/share
    return (diameter,depth) if depth>0 else None


def faces(item):
    """Выделенная грань или грани, которые сходятся на выделенной кромке."""
    kind=f.cast(item,'IModelObject').ModelObjectType
    if kind==FACE:
        yield f.cast(item,'IFace')
    elif kind==EDGE:
        edge=f.cast(item,'IEdge')
        for side in (True,False):
            face=edge.AdjacentFace(side)
            if face:
                yield f.cast(face,'IFace')


def sequence(value):
    if value is None:
        return ()
    return value if isinstance(value,(tuple,list)) else (value,)


def selected_faces(document):
    selected=f.cast(f.doc3(document).SelectionManager,'ISelectionManager').SelectedObjects
    result=[]
    for item in sequence(selected):
        try:
            result.extend(faces(item))
        except Exception:
            # Выделены не только грани: эскизы, компоненты, размеры.
            continue
    return result


def closed(face):
    """Есть ли у отверстия дно: соседняя плоскость или конус перекрывает всё сечение."""
    disk=math.pi*face.Radius**2
    axis=axis_of(face.MathSurface)
    for item in sequence(face.ConnectedFaces):
        other=f.cast(item,'IFace')
        if not (other.IsPlanar or other.IsCone):
            continue
        surface=other.MathSurface
        normal=surface.GetNormal((surface.ParamUMin+surface.ParamUMax)/2,(surface.ParamVMin+surface.ParamVMax)/2)[-3:]
        # Площадь проекции на сечение. Единица 1 — миллиметры.
        if math.isclose(other.GetArea(1)*abs(sum(x*y for x,y in zip(normal,axis))),disk,rel_tol=.02):
            return True
    return False


def measure(face):
    size=cylinder(face)
    if size is None:
        return None
    density=face.Part.Density
    return Hole(*size,closed(face),1.5 if density and density<4 else 1)


def selected_holes(document):
    return [hole for hole in map(measure,selected_faces(document)) if hole]
