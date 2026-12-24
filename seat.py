"""Посадка винта по выделенным граням: соосность с отверстием и упор головки.

Установочный винт упирается концом: в плоскость или в вал.

Модель винта из каталога: ось Z, стержень вниз, опорная плоскость головки или
вершина конуса у потайного винта на нуле. Винт сначала ставится в расчётное место,
поэтому сопряжения только закрепляют его и не могут развернуть головкой внутрь.
"""
import contextvars
from contextlib import contextmanager
from dataclasses import dataclass,field
import math

import fasteners as f
import hole_size

COINCIDENCE,TANGENCY,CONCENTRIC,DISTANCE=0,3,4,5
TOLERANCE=1e-3

# Грани для посадки во время вставки из окна выбора размера.
CURRENT=contextvars.ContextVar('okbsp_seat',default=None)


@contextmanager
def seating(seat):
    token=CURRENT.set(seat)
    try:yield
    finally:CURRENT.reset(token)


def dot(a,b):return sum(x*y for x,y in zip(a,b))
def minus(a,b):return tuple(x-y for x,y in zip(a,b))
def shift(point,direction,amount):return tuple(x+y*amount for x,y in zip(point,direction))
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])


def unit(a):
    size=math.sqrt(dot(a,a))
    f.require(size>1e-9,'Не удалось определить направление грани.')
    return tuple(x/size for x in a)


def sample(surface,share,height=.5):
    u=surface.ParamUMin+(surface.ParamUMax-surface.ParamUMin)*share
    v=surface.ParamVMin+(surface.ParamVMax-surface.ParamVMin)*height
    return tuple(surface.GetPoint(u,v)[-3:]),tuple(surface.GetNormal(u,v)[-3:])


def turn(matrix,vector):
    return tuple(sum(vector[row]*matrix[4*row+column] for row in range(3)) for column in range(3))


def in_assembly(face,top):
    """Перевод точек и направлений из детали, которой принадлежит грань, в сборку."""
    matrix=top.GetSummMatrix(face.Part)
    f.require(matrix and len(matrix)==16,'КОМПАС не сообщил положение детали.')
    return (lambda point:shift(turn(matrix,point),matrix[12:15],1)),lambda vector:turn(matrix,vector)


def plane(face):
    """Точка плоскости и нормаль наружу из материала."""
    point,normal=sample(face.MathSurface,.5)
    return point,normal if face.NormalOrientation else shift((0,0,0),normal,-1)


@dataclass
class Revolved:
    """Цилиндр или конус: точка оси, ось и для конуса вершина. Ось конуса смотрит в сторону расширения."""
    center: tuple
    axis: tuple
    apex: tuple = None


def moved(shape,transform):
    point,vector=transform
    return Revolved(point(shape.center),vector(shape.axis),shape.apex and point(shape.apex))


def revolved(face):
    (p1,n1),(p2,n2),(p3,n3)=(sample(face.MathSurface,share) for share in (0,.3,.6))
    axis=unit(cross(minus(n2,n1),minus(n3,n2)))
    chord=minus(p1,p2)
    # Нормали сходятся на оси на одинаковом расстоянии от поверхности.
    distance=dot(chord,chord)/dot(chord,minus(n1,n2))
    center=shift(p1,n1,-distance)
    if not face.IsCone:
        return Revolved(center,axis)
    outward=n1 if distance>0 else shift((0,0,0),n1,-1)
    slope=dot(outward,axis)
    if slope>0:
        axis,slope=shift((0,0,0),axis,-1),-slope
    foot=shift(center,axis,dot(minus(p1,center),axis))
    radius=math.dist(p1,foot)
    return Revolved(center,axis,shift(foot,axis,-radius*math.sqrt(1-slope*slope)/-slope))


@dataclass
class Seat:
    document: int
    plane: object = None
    hole: object = None
    cone: object = None
    # Возможные упоры установочного винта: плоскости и наружные цилиндры.
    stops: list = field(default_factory=list)
    # Соосные отверстия под один винт: сквозное и резьбовое.
    holes: list = field(default_factory=list)
    # Посадки остальных винтов, если выделено несколько отверстий.
    others: list = field(default_factory=list)
    placed: int = 0
    done: bool = False
    error: str = ''

    @property
    def ready(self):
        return self.hole is not None and (self.plane is not None or self.cone is not None or bool(self.stops))

    @property
    def every(self):
        return [self,*self.others]

    @property
    def result(self):
        return 'Сел по сопряжениям' if self.placed==1 else f'Сели по сопряжениям: {self.placed}'


def same_line(first,second):
    offset=minus(second.center,first.center)
    aside=minus(offset,shift((0,0,0),first.axis,dot(offset,first.axis)))
    return abs(dot(first.axis,second.axis))>.9999 and math.sqrt(dot(aside,aside))<.01


def selected(document,pointed=False):
    """Грани под винты из выделения в сборке: по одной посадке на ось отверстия.

    pointed — установочный винт: резьба на другой стороне вала получает свой винт.
    """
    top=f.doc3(document).TopPart
    planes,cones,holes,stops=[],[],[],[]
    for face in hole_size.selected_faces(document):
        if face.IsPlanar:
            planes.append(face)
            stops.append(face)
        elif face.IsCylinder and face.NormalOrientation:
            # Вал точнее плоскости: при выделении его кромки приходят обе грани.
            stops.insert(0,face)
        elif face.IsCone and not face.NormalOrientation:
            cones.append(face)
        elif face.IsCylinder:
            holes.append(face)
    where=lambda face:moved(revolved(face),in_assembly(face,top))
    cones=[(face,where(face)) for face in cones]
    lines=[(face,where(face)) for face in holes]
    for cone,shape in cones:
        if not any(same_line(shape,other) for _,other in lines):
            face=neighbour(cone,lambda face:face.IsCylinder and not face.NormalOrientation)
            if face is not None:
                lines.append((face,where(face)))
    groups=[]
    for face,shape in lines:
        side=None
        if pointed:
            rest=stop(Seat(document.Reference,hole=face,stops=stops),top)
            side=rest and rest.axis
        for group in groups:
            if same_line(shape,group[1]) and (not side or not group[2] or dot(side,group[2])>0):
                group[0].append(face)
                break
        else:
            groups.append(([face],shape,side))
    if pointed and any(side for _,_,side in groups):
        groups=[group for group in groups if group[2]]
    seats=[]
    for faces,shape,_ in groups:
        # Из сквозного и резьбового отверстий винт центруется по сквозному.
        hole=(min if pointed else max)(faces,key=lambda face:face.Radius)
        cone=next((face for face,other in cones if same_line(shape,other)),None)
        if cone is None:
            cone=neighbour(hole,lambda face:face.IsCone and not face.NormalOrientation)
        seats.append(Seat(document.Reference,mouth_plane(planes,where(hole),hole,top),hole,cone,stops,faces))
    if not seats:
        return Seat(document.Reference,planes[0] if planes else None,stops=stops)
    seats[0].others=seats[1:]
    return seats[0]


def suggested(document,family,specs):
    """(размер по выделенному отверстию, грани для посадки). None — не выделено или не подобрано."""
    hole=faces=None
    try:
        pointed=bool(family.get('setPoint'))
        faces=selected(document,pointed)
        found=[]
        if pointed:
            # Установочный винт: длина от упора до края отверстия.
            for one in faces.every:
                room=stop_room(document,one) if one.hole is not None else None
                if room is not None:found.append(hole_size.suggest_set(hole_size.measure(one.hole),*room,specs))
            if not found:faces=None
        else:
            for one in faces.every:
                holes=[hole_size.measure(face) for face in one.holes]
                more=[hole_size.measure(face) for face in steps(one.holes)]
                if family.get('countersunk') and one.cone is not None and holes:
                    # Длина потайного винта считается вместе с головкой.
                    largest=max([*holes,*more],key=lambda item:item.diameter)
                    largest.depth+=one.cone.GetConeParam()[1]
                found.append(hole_size.suggest(holes,specs,more))
        # Для разных отверстий: меньший диаметр и длина, которая подходит всем.
        hole=min(filter(None,found),key=lambda item:(item.d,item.length),default=None)
    except Exception:
        # Подсказка необязательна: без неё размеры вводят вручную.
        pass
    return hole,faces if faces is not None and faces.ready else None


def mouth_plane(planes,shape,hole,top):
    """Из выделенных плоскостей та, на которую выходит отверстие."""
    size=hole_size.cylinder(hole)
    half=size[1]/2 if size else 0
    best=None
    for face in planes:
        point,normal=(change(value) for change,value in zip(in_assembly(face,top),plane(face)))
        if abs(dot(shape.axis,normal))<.9999:
            continue
        distance=abs(abs(dot(minus(point,shape.center),normal))-half)
        if best is None or distance<best[0]-TOLERANCE:
            best=distance,face
    # Неподходящую плоскость тоже отдаём: place() объяснит, что с ней не так.
    return best[1] if best else planes[0] if planes else None


def neighbour(face,accept):
    for item in hole_size.sequence(face.ConnectedFaces):
        other=f.cast(item,'IFace')
        if accept(other):
            return other
    return None


def steps(holes):
    """Ступени тех же отверстий: соосные цилиндры за уступами и фасками той же детали."""
    result=[]
    for start in holes:
        line=revolved(start)
        # Большая плоскость — наружная: за ней чужие отверстия, их не перебираем.
        limit=math.pi*(3*start.Radius)**2
        seen={face_key(start)}
        queue=[start]
        while queue:
            for item in hole_size.sequence(queue.pop().ConnectedFaces):
                face=f.cast(item,'IFace')
                inner=(face.IsCylinder or face.IsCone) and not face.NormalOrientation
                if not (inner or face.IsPlanar) or face.IsPlanar and face.GetArea(1)>limit:
                    continue
                key=face_key(face)
                if key in seen:
                    continue
                seen.add(key)
                if inner and not same_line(line,revolved(face)):
                    continue
                if face.IsPlanar and abs(dot(plane(face)[1],line.axis))<.9999:
                    continue
                queue.append(face)
                if face.IsCylinder:
                    result.append(face)
    return result


def face_key(face):
    """КОМПАС отдаёт одну грань разными объектами: узнаём её по габариту."""
    return bool(face.IsCylinder),bool(face.IsCone),*(round(value,4) for value in face.MathSurface.GetGabarit()[1:])


def face_plane(seat,top,axis):
    """Плоскость поперёк оси: соседняя с зенковкой, иначе выделенная."""
    faces=[f.cast(item,'IFace') for item in hole_size.sequence(seat.cone.ConnectedFaces)]
    if seat.plane is not None:
        faces.append(seat.plane)
    for face in faces:
        if face.IsPlanar and abs(dot(in_assembly(face,top)[1](plane(face)[1]),axis))>.9999:
            return face
    return None


@dataclass
class Stop:
    """Упор установочного винта в координатах сборки."""
    face: object
    kind: int
    point: tuple
    # Направление от упора к отверстию: туда смотрит шлиц.
    axis: tuple
    # На сколько ось отверстия проходит мимо оси вала.
    offset: float
    # От упора до середины отверстия.
    distance: float


def stop(seat,top):
    """Выделенная поверхность, в которую упрётся установочный винт."""
    hole=moved(revolved(seat.hole),in_assembly(seat.hole,top))
    for face in seat.stops:
        change=in_assembly(face,top)
        if face.IsPlanar:
            point,normal=(convert(value) for convert,value in zip(change,plane(face)))
            distance=dot(minus(hole.center,point),normal)
            # Отверстие лежит перед упором; у плоскости, на которую оно выходит, — за ней.
            if abs(dot(hole.axis,normal))<.9999 or distance<=0:
                continue
            return Stop(face,COINCIDENCE,shift(hole.center,normal,-distance),normal,0,distance)
        shaft=moved(revolved(face),change)
        if abs(dot(hole.axis,shaft.axis))>1e-3:
            continue
        offset=minus(hole.center,shaft.center)
        offset=shift(offset,shaft.axis,-dot(offset,shaft.axis))
        height=dot(offset,hole.axis)
        axis=hole.axis if height>0 else shift((0,0,0),hole.axis,-1)
        distance=abs(height)-face.Radius
        if distance<=0:
            continue
        side=math.dist(offset,shift((0,0,0),hole.axis,height))
        return Stop(face,TANGENCY,shift(hole.center,axis,-distance),axis,side,distance)
    return None


def stop_room(document,seat):
    """(от упора до наружного края отверстия, от упора до начала резьбы)."""
    place_for=stop(seat,f.doc3(document).TopPart)
    if place_for is None:
        return None
    half=hole_size.cylinder(seat.hole)[1]/2
    return place_for.distance+half,max(0,place_for.distance-half)


def point_of(part):
    """(резьба, торец конца, его высота, его радиус) установочного винта без головки, иначе None."""
    thread=tip=None
    width=0
    for item in hole_size.sequence(f.cast(part,'IFeature7').ModelObjects(hole_size.FACE)):
        face=f.cast(item,'IFace')
        ok,x,y,z,X,Y,Z=face.MathSurface.GetGabarit()
        width=max(width,X,Y,-x,-y)
        if face.IsCylinder and face.NormalOrientation and (thread is None or face.Radius>thread.Radius):
            thread=face
        elif face.IsPlanar and plane(face)[1][2]<-.999 and (tip is None or z<tip[1]):
            tip=face,z,X
    if thread is None or tip is None or width>thread.Radius+.01:
        return None
    return (thread,*tip)


def support(part):
    """(стержень, опорная плоскость, конус головки, торец головки) винта. Координаты самого винта."""
    shank=bearing=cone=crown=None
    for item in hole_size.sequence(f.cast(part,'IFeature7').ModelObjects(hole_size.FACE)):
        face=f.cast(item,'IFace')
        ok,x,y,z,X,Y,Z=face.MathSurface.GetGabarit()
        if face.IsCylinder and face.NormalOrientation and abs(Z)<TOLERANCE and (shank is None or Z-z>shank[0]):
            shank=Z-z,face
        elif face.IsPlanar and abs(z)<TOLERANCE and abs(Z)<TOLERANCE and plane(face)[1][2]<-.999:
            bearing=face
        elif face.IsPlanar and Z>TOLERANCE and Z-z<TOLERANCE and (crown is None or Z>crown[0]):
            crown=Z,face
        elif face.IsCone and abs(z)<TOLERANCE and Z>TOLERANCE and revolved(face).axis[2]>.999:
            cone=face
    if shank is None or (bearing is None and (cone is None or crown is None)):
        return None
    return shank[1],bearing,cone,crown


def attempt(assembly,path,index):
    """Посадить винты по выделенным граням. False — ставить щелчком, причина в seat.error."""
    seat=CURRENT.get()
    if seat is None:
        return False
    from kompas_drop import undo_step
    seats=seat.every
    problems=[]
    seat.placed=0
    with undo_step(assembly):
        for one in seats:
            try:
                place(assembly,path,index,one,len(seats)>1)
                seat.placed+=1
            except Exception as error:
                if str(error) not in problems:
                    problems.append(str(error))
    seat.done=seat.placed>0
    seat.error=' '.join(problems)
    if seat.done and problems:
        seat.error=f'Вставлено винтов: {seat.placed} из {len(seats)}. {seat.error}'
    if not seat.done:
        assembly.Active=True
    return seat.done


def place(assembly,path,index,seat=None,several=False):
    """Вставить винт по выделенным граням. Возвращает вставку. При ошибке сборка остаётся прежней."""
    seat=seat or CURRENT.get()
    f.require(assembly.Reference==seat.document,'Активная сборка изменилась. Перетащите позицию заново.')
    top=f.doc3(assembly).TopPart
    part=top.Parts.AddFromFile(str(path),True,False)
    f.require(part,'КОМПАС не добавил винт в сборку.')
    mates=[]
    touch=COINCIDENCE
    try:
        headed,pointed=support(part),None
        if headed is None:
            pointed=point_of(part)
            f.require(pointed is not None,'В модели винта не найдены стержень и опора головки.')
            shank,tip,low,radius=pointed
            bearing=None
        else:
            shank,bearing,cone,crown=headed
        f.require(seat.hole.Radius>.77*shank.Radius,'Винт не проходит в отверстие.')
        if several:
            # Среди выделенных могут быть отверстия под другой диаметр.
            size=2*shank.Radius
            largest=hole_size.CLEARANCE.get(round(size,1),(1.3*size,))[-1]+hole_size.TOLERANCE
            f.require(2*seat.hole.Radius<=largest,'Отверстие под винт большего диаметра.')
        hole=moved(revolved(seat.hole),in_assembly(seat.hole,top))
        if pointed is not None:
            f.require(seat.hole.Radius<1.03*shank.Radius,'Отверстие больше резьбы винта.')
            rest=stop(seat,top)
            f.require(rest is not None,'Выделите поверхность, в которую упрётся винт: плоскость или вал.')
            f.require(rest.offset<=radius+.01,'Отверстие проходит мимо оси вала.')
            axis,origin,gap=rest.axis,shift(rest.point,rest.axis,-low),0
            contact,touch=(tip,rest.face),rest.kind
        elif bearing is not None:
            f.require(seat.plane is not None,'Для этого винта выделите ещё плоскость под головку.')
            point,normal=(change(value) for change,value in
                          zip(in_assembly(seat.plane,top),plane(seat.plane)))
            share=dot(hole.axis,normal)
            f.require(abs(share)>.9999,'Плоскость не перпендикулярна отверстию.')
            origin=shift(hole.center,hole.axis,dot(minus(point,hole.center),normal)/share)
            axis,contact,gap=normal,(bearing,seat.plane),0
        else:
            f.require(seat.cone is not None,'Для потайного винта нужна зенковка у отверстия.')
            sink=moved(revolved(seat.cone),in_assembly(seat.cone,top))
            f.require(abs(dot(hole.axis,sink.axis))>.9999,'Зенковка не соосна отверстию.')
            origin=shift(sink.apex,sink.axis,-revolved(cone).apex[2])
            axis=sink.axis
            # Сопряжение конусов КОМПАС теряет при смене длины винта, поэтому глубину
            # посадки держит торец головки относительно плоскости у зенковки.
            level=face_plane(seat,top,axis)
            f.require(level is not None,'Выделите ещё плоскость рядом с зенковкой.')
            point=in_assembly(level,top)[0](plane(level)[0])
            # Знак важен: головка бывает и ниже плоскости, и выступает над ней.
            contact,gap=(crown[1],level),dot(minus(point,shift(origin,axis,crown[0])),axis)
        move(part,origin,axis)
        def join(kind,own,other):
            # После перестроения прежняя ссылка на сборку может устареть.
            mate=f.doc3(assembly).TopPart.MateConstraints.Add(kind)
            mates.append(mate)
            mate.BaseObject1=own
            mate.BaseObject2=other
            if kind==DISTANCE:
                mate.ParamValue=gap
            f.require(mate.Update() and mate.Valid,'КОМПАС не создал сопряжение.')
        join(CONCENTRIC,shank,seat.hole)
        if touch!=TANGENCY:
            join(DISTANCE if abs(gap)>TOLERANCE else touch,*contact)
        # Длина меняется после сопряжений: на только что сменённом исполнении КОМПАС их не принимает.
        manager=f.manager(part)
        if manager.CurrentEmbodimentIndex!=index:
            f.require(manager.SetCurrentEmbodiment(index) and part.Update(),'Не удалось выбрать исполнение винта.')
        f.require(manager.CurrentEmbodimentIndex==index,'Не удалось выбрать исполнение винта.')
        if pointed is not None:
            # С длиной сдвигается конец винта.
            pointed=point_of(part)
            f.require(pointed is not None,'В модели винта не найден конец.')
            origin=shift(rest.point,axis,-pointed[2])
            move(part,origin,axis)
            if touch==TANGENCY:
                # Касание, заданное до смены длины, переходит на дальнюю сторону вала,
                # а без перестроения КОМПАС не принимает новую грань конца.
                f.doc3(assembly).RebuildDocument()
                join(TANGENCY,point_of(part)[1],rest.face)
        f.doc3(assembly).RebuildDocument()
        place_now=part.Placement
        actual=place_now.GetOrigin()[-3:]
        f.require(all(mate.Valid for mate in mates) and math.dist(actual,origin)<.01 and
                  dot(place_now.GetVector(2)[-3:],axis)>.9999,'Винт сел не на место.')
    except Exception:
        for mate in reversed(mates):
            f.cast(mate,'IFeature7').Delete()
        f.cast(part,'IFeature7').Delete()
        f.doc3(assembly).RebuildDocument()
        raise
    return part


def move(part,origin,axis):
    helper=min(((1,0,0),(0,1,0),(0,0,1)),key=lambda vector:abs(dot(vector,axis)))
    x=unit(minus(helper,shift((0,0,0),axis,dot(helper,axis))))
    # Первую деталь сборки КОМПАС фиксирует сам.
    if part.Fixed:
        part.Fixed=False
        part.Update()
    y=cross(axis,x)
    part.Placement.InitByMatrix3D([*x,0.,*y,0.,*axis,0.,*map(float,origin),1.])
    # UpdatePlacement возвращает False и при успешном перемещении: положение проверяет place().
    part.UpdatePlacement(False)
