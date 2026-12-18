"""Orthographic contours and dimensions of a rebuilt KOMPAS model."""
import math
from bisect import bisect_right

import fasteners as f


VIEWS=('Сверху','Спереди','Справа','Снизу','Сзади','Слева')
DEFAULT=VIEWS[:2]
SECTIONS={
    'Сечение XY':('Спереди',(0.,1.,0.)),
    'Сечение XZ':('Сверху',(1.,0.,0.)),
    'Сечение YZ':('Сверху',(0.,1.,0.)),
}


def standard_view(views,path,name):
    existing={views.View(i).Reference for i in range(views.Count)}
    f.require(views.AddStandartViews(str(path),'#'+name,[1],50.,50.,1.,0.,0.),
              'КОМПАС не построил вид '+name.lower()+'.')
    view=next(views.View(i) for i in range(views.Count) if views.View(i).Reference not in existing)
    projection=f.cast(view,'IAssociationView')
    projection.CenterLinesVisible=True
    elements=f.cast(view,'IAssociationViewElements')
    elements.CreateAxis=True
    elements.CreateCentresMarkers=True
    projection.Update()
    return view


def section_view(views,path,name,part):
    base_name,axis=SECTIONS[name]
    base=standard_view(views,path,base_name)
    projection=f.cast(base,'IAssociationView')
    _,x,y=projection.GetProjectionPoint(0.,0.,0.)
    _,X,Y=projection.GetProjectionPoint(*axis)
    reach=2*max(abs(value) for value in part.GetGabarit(True,True)[1:])+10.
    dx,dy=(X-x)*reach,(Y-y)*reach
    cut=f.cast(base,'ISymbols2DContainer').CutLines.Add()
    cut.Points=[x-dx,y-dy,x+dx,y+dy]
    f.require(f.cast(cut,'IDrawingObject').Update(),'КОМПАС не построил секущую плоскость.')
    view=views.Add(7)
    section=f.cast(view,'IAssociationView')
    section.BaseObject=f.cast(cut,'IDrawingObject')
    section.X,section.Y=120.,120.
    section.Scale=1.
    section.Section=False
    section.HiddenLines=True
    section.HiddenLinesStyle=4
    section.HiddenLinesVisible=True
    section.CenterLinesVisible=True
    elements=f.cast(view,'IAssociationViewElements')
    elements.CreateAxis=True
    elements.CreateCentresMarkers=True
    f.require(section.Update(),'КОМПАС не построил сечение.')
    return view


def spline_points(curve):
    ok,coords,weights,knots=curve.GetNurbsParams()
    if not ok:return []
    count=len(coords)//2
    degree=len(knots)-count-1
    if not 1<=degree<count:return []
    weights=weights or (1.,)*count
    points=[(x*w,y*w,w) for x,y,w in zip(coords[::2],coords[1::2],weights)]
    start,end=knots[degree],knots[count]
    samples=max(24,min(300,count*4))
    result=[]
    for step in range(samples+1):
        t=start+(end-start)*step/samples
        span=min(count-1,bisect_right(knots,t)-1)
        work=list(points[span-degree:span+1])
        for level in range(1,degree+1):
            for j in range(degree,level-1,-1):
                i=span-degree+j
                interval=knots[i+degree+1-level]-knots[i]
                weight=(t-knots[i])/interval if interval else 0
                work[j]=tuple(a+(b-a)*weight for a,b in zip(work[j-1],work[j]))
        x,y,w=work[-1]
        if w:result.append((x/w,y/w))
    return result


def section_boundaries(drawing,orient):
    boundaries=[]
    for i in range(drawing.Hatches.Count):
        hatch=drawing.Hatches.Hatch(i)
        segments=[]
        for boundary in f.cast(hatch,'IBoundariesObject').Boundaries or ():
            contour=f.cast(boundary,'IContour')
            for j in range(contour.Count):
                curve=f.cast(contour.Segment(j),'IContourSegment').Curve2D
                coords=curve.CalculatePolygonByStep(.01)
                if coords:
                    segments.append([orient(x,y) for x,y in zip(coords[::2],coords[1::2])])
        if segments:boundaries.append(segments)
    return boundaries


def collect(app,path,model,part,names):
    dimensions=[]
    if not model.HideAllDimensions:
        symbols=f.cast(part,'ISymbols3DContainer')
        for kind,collection in (('linear',symbols.LineDimensions3D),('diameter',symbols.DiametralDimensions3D)):
            for i in range(collection.Count):
                obj=collection.Item(i)
                if obj.Hidden or not obj.Valid:continue
                dim=f.cast(obj,'IDimension3D')
                point_type=1 if kind=='linear' else 3
                points=[dim.GetDimensionPoint(point_type,j) for j in (0,1)]
                if all(point[0] for point in points):
                    nominal=f.cast(obj,'IDimensionText').NominalValue
                    dimensions.append((kind,nominal,points[0][1:],points[1][1:]))
    doc=app.Documents.Add(1,False)
    f.require(doc,'Не удалось создать временный чертёж.')
    try:
        views=f.cast(doc,'IKompasDocument2D').ViewsAndLayersManager.Views
        layers={}
        for name in dict.fromkeys(names):
            view=section_view(views,path,name,part) if name in SECTIONS else standard_view(views,path,name)
            layers[name]=read_view(view,name,dimensions)
        return [layers[name] for name in names]
    finally:
        doc.Close(0)


def read_view(view,name,dimensions):
    association=f.cast(view,'IAssociationView')
    drawing=f.cast(view,'IDrawingContainer')
    lateral=name not in ('Сверху','Снизу','Сечение XY','Сечение XZ','Сечение YZ')

    def orient(x,y):
        return (-y,x) if lateral else (x,y)

    def project(p):
        ok,x,y=association.GetProjectionPoint(*p)
        f.require(ok,'Не удалось спроецировать размер.')
        return orient(x,y)

    curves=[]
    lines=drawing.LineSegments
    for i in range(lines.Count):
        line=lines.LineSegment(i)
        if line.Style in (1,2,3,4):
            curves.append((line.Style,[orient(line.X1,line.Y1),orient(line.X2,line.Y2)]))
    for collection,access,closed,elliptic in (
            (drawing.Circles,'Circle',True,False),(drawing.Arcs,'Arc',False,False),
            (drawing.Ellipses,'Ellipse',True,True),(drawing.EllipseArcs,'EllipseArc',False,True)):
        for i in range(collection.Count):
            curve=getattr(collection,access)(i)
            if curve.Style not in (1,2,3,4):continue
            start,end=(0,360) if closed else ((curve.T1,curve.T2) if elliptic else (curve.Angle1,curve.Angle2))
            span=360 if closed else (end-start)%360
            if not closed and curve.Direction:span-=360
            a,b=(curve.SemiAxisA,curve.SemiAxisB) if elliptic else (curve.Radius,curve.Radius)
            rotation=math.radians(curve.Angle) if elliptic else 0
            c,s=math.cos(rotation),math.sin(rotation)
            parts=max(6,math.ceil(abs(span)/7))
            points=[]
            for j in range(parts+1):
                angle=math.radians(start+span*j/parts)
                x,y=a*math.cos(angle),b*math.sin(angle)
                points.append(orient(curve.Xc+x*c-y*s,curve.Yc+x*s+y*c))
            curves.append((curve.Style,points))
    splines=drawing.Nurbses
    for i in range(splines.Count):
        spline=f.cast(splines.Item(i),'INurbs')
        if spline.Style in (1,2,3,4):
            points=spline_points(spline)
            if len(points)>1:curves.append((spline.Style,[orient(x,y) for x,y in points]))
    hatch=section_boundaries(drawing,orient) if name in SECTIONS else []
    if curves or name in SECTIONS:
        symbols=f.cast(view,'ISymbols2DContainer')
        for i in range(symbols.AxisLines.Count):
            axis=f.cast(symbols.AxisLines.Item(i),'IAxisLine')
            curves.append((3,[orient(axis.X1,axis.Y1),orient(axis.X2,axis.Y2)]))
        if name in SECTIONS and not hatch:
            curves=[]
    projected=[]
    for kind,nominal,p1,p2 in dimensions:
        a,b=project(p1),project(p2)
        span=math.dist(p1,p2)
        if span>1e-6 and math.isclose(math.dist(a,b),span,rel_tol=.005):
            projected.append((kind,nominal,a,b))
    return {'name':name,'curves':curves,'dimensions':projected,'hatch':hatch}
