"""Draw KOMPAS orthographic views in the library palette."""
import math

import library as lib
from dimension_layout import diameter_leader, diameter_span


def closed_faces(curves):
    # Trace the bounded faces of the projected edges. Snap endpoints in model coordinates.
    links={}
    # A continuous shoulder edge can also close the adjacent shank.
    ends={tuple(round(n,5) for n in point) for c in curves if len(c)>1 for point in (c[0],c[-1])}
    for curve in curves:
        if len(curve)==2:
            (a,b),(x,y)=curve
            dx,dy=x-a,y-b
            norm=math.hypot(dx,dy)
            if norm<1e-8:continue
            interior=sorted((t,pt) for pt in ends
                            if abs((pt[0]-a)*dy-(pt[1]-b)*dx)<1e-5*norm
                            and 0<(t:=(pt[0]-a)*dx+(pt[1]-b)*dy)<norm*norm)
            curve=[curve[0],*(pt for t,pt in interior),curve[-1]]
        last=None
        for point in curve:
            node=tuple(round(n,5) for n in point)
            if last is not None and node!=last:
                links.setdefault(last,set()).add(node)
                links.setdefault(node,set()).add(last)
            last=node
    order={p:sorted(neighbors,key=lambda z:math.atan2(z[1]-p[1],z[0]-p[0])) for p,neighbors in links.items()}
    seen=set()
    faces=[]
    for a,neighbors in order.items():
        for b in neighbors:
            if (a,b) in seen:continue
            u,v=a,b
            points=[]
            while (u,v) not in seen:
                seen.add((u,v))
                points.append(u)
                around=order[v]
                u,v=v,around[around.index(u)-1]
            if len(points)<3 or (u,v)!=(a,b):continue
            area=sum(x*Y-X*y for (x,y),(X,Y) in zip(points,points[1:]+points[:1]))
            if area>1e-8:faces.append((area,points))
    return sorted(faces,key=lambda item:-item[0])

def contains(polygon,point):
    x,y=point
    return sum(1 for (a,b),(c,d) in zip(polygon,polygon[1:]+polygon[:1])
               if (b>y)!=(d>y) and x<a+(c-a)*(y-b)/(d-b))%2

def shade(canvas,data,place,colors):
    sections=data.get('hatch',[])
    regions=sections or [[curve for style,curve in data['curves'] if style==1]]
    for curves in regions:
        faces=closed_faces(curves)
        for i,(_,points) in enumerate(faces):
            parents=[poly for _,poly in faces[:i] if not set(points).intersection(poly)
                     and contains(poly,points[0]) and contains(poly,points[len(points)//2])]
            # Several nested rims represent counterbores. Keep the innermost opening clear.
            opening=len(parents)%2 if sections else parents and not any(contains(points,child[0]) for _,child in faces[i+1:])
            role='drawing' if opening else 'head' if sections else 'rim' if parents else 'face'
            if not parents and not sections:
                xs,ys=zip(*points)
                if max(xs)-min(xs)>1.6*(max(ys)-min(ys)):role='shaft'
            canvas.create_polygon(*[v for point in points for v in place(point)],fill=colors[role],outline='',tags=('body_fill',))

def paint(canvas,views,colors,px,font):
    canvas.delete('all')
    width,height=canvas.winfo_width(),canvas.winfo_height()
    half=width/2
    canvas.create_line(half,1,half,height-1,fill=colors['line'])
    if views is None:return
    frames=[]
    for data in views:
        points=[point for _,curve in data['curves'] for point in curve]
        if not points:
            frames.append(None)
            continue
        x,y=zip(*points)
        frames.append((min(x),min(y),max(x),max(y)))
    mini=getattr(canvas,'thumbnail',False)
    margin_x,margin_y=(px(40),px(26)) if mini else (px(110),px(96))
    scale=min((min((half-margin_x)/max(.01,X-x),(height-margin_y)/max(.01,Y-y))
               for frame in frames if frame for x,y,X,Y in (frame,)),default=1)
    if scale<=0:return
    for i,(data,frame) in enumerate(zip(views,frames)):
        middle=half*(i+.5)
        if frame is None:
            if data.get('hatch')==[] and data['name'].startswith('Сечение'):
                canvas.create_text(middle,height/2,text='Нет сечения в этой плоскости',
                                   fill=colors['muted'],font=font(12),width=half-px(16))
            continue
        x,y,X,Y=frame
        cx,cy=(x+X)/2,(y+Y)/2
        def place(point):
            return (middle+(point[0]-cx)*scale,height/2-(point[1]-cy)*scale)
        shade(canvas,data,place,colors)
        for boundary in data.get('hatch',()):
            hatch(canvas,boundary,place,colors['axis'],px(8))
        for style,curve in data['curves']:
            coords=[value for point in curve for value in place(point)]
            if style==3 and len(coords)==4:
                dx,dy=coords[2]-coords[0],coords[3]-coords[1]
                span=math.hypot(dx,dy)
                if span>px(10):
                    ex,ey=px(5)*dx/span,px(5)*dy/span
                    coords=[coords[0]-ex,coords[1]-ey,coords[2]+ex,coords[3]+ey]
            dash=(px(9),px(3),px(2),px(3)) if style==3 else (px(5),px(4)) if style==4 else ()
            canvas.create_line(*coords,fill=colors['edge'] if style==1 else colors['axis'],
                               dash=dash,tags=('geometry',f'curve:{style}'))
        left,top=place((x,Y))
        right,bottom=place((X,y))
        bounds=(left,top,right,bottom)
        diameters=[]
        lanes={}
        for kind,value,a,b in (() if mini else data['dimensions']):
            if kind=='diameter':
                diameters.append((value,place(a),place(b)))
            else:
                show_linear(canvas,value,place(a),place(b),bounds,lanes,colors,px,font)
        # Group concentric outlines. Retain the native axes when KOMPAS supplied them.
        circles={}
        for style,curve in data['curves']:
            if style not in (1,2,4) or len(curve)<9 or math.dist(curve[0],curve[-1])>1e-4:continue
            xs,ys=zip(*curve)
            center=((min(xs)+max(xs))/2,(min(ys)+max(ys))/2)
            r=(max(xs)-min(xs))/2
            if r<=0 or any(abs(math.dist(pt,center)-r)>.005*r for pt in curve):continue
            key=tuple(round(n,1) for n in place(center))
            circles[key]=max(circles.get(key,0),r*scale)
        for _,a,b in diameters:
            key=tuple(round((i+j)/2,1) for i,j in zip(a,b))
            circles[key]=max(circles.get(key,0),math.dist(a,b)/2)
        for (u,v),r in circles.items():
            for dx,dy in ((r+px(6),0),(0,r+px(6))):
                def covered(curve):
                    (ax,ay),(bx,by)=map(place,(curve[0],curve[-1]))
                    if dx:return abs(ay-v)<1 and abs(by-v)<1 and min(ax,bx)<=u-r+1 and max(ax,bx)>=u+r-1
                    return abs(ax-u)<1 and abs(bx-u)<1 and min(ay,by)<=v-r+1 and max(ay,by)>=v+r-1
                if any(covered(curve) for style,curve in data['curves'] if style==3):continue
                canvas.create_line(u-dx,v-dy,u+dx,v+dy,fill=colors['axis'],
                                   dash=(px(9),px(3),px(2),px(3)),tags=('centerline',))
        used=[]
        for index,(value,a,b) in enumerate(sorted(diameters,reverse=True)):
            show_diameter(canvas,value,a,b,bounds,index,used,colors,px,font)


def hatch(canvas,boundary,place,color,step):
    """Clip diagonal strokes against the section contour, preserving holes."""
    edges=[]
    for curve in boundary:
        points=list(map(place,curve))
        edges.extend(zip(points,points[1:]))
    if not edges:return
    bounds=[x+y for edge in edges for x,y in edge]
    for diagonal in range(int(min(bounds)),math.ceil(max(bounds)),max(1,step)):
        hits=[]
        for (x,y),(X,Y) in edges:
            low,high=sorted((x+y,X+Y))
            if low<=diagonal<high:
                ratio=(diagonal-x-y)/(X+Y-x-y)
                hits.append(x+(X-x)*ratio)
        hits.sort()
        for first,last in zip(hits[::2],hits[1::2]):
            canvas.create_line(first,diagonal-first,last,diagonal-last,fill=color,tags=('hatch',))


def crosses(first,second):
    def turn(a,b,p):
        return (b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])
    a,b=first
    c,d=second
    return turn(a,b,c)*turn(a,b,d)<0 and turn(c,d,a)*turn(c,d,b)<0


def overlaps(a,b):
    return a[0]<b[2] and b[0]<a[2] and a[1]<b[3] and b[1]<a[3]


def show_diameter(canvas,value,a,b,bounds,index,used,colors,px,font):
    left,top,right,bottom=bounds
    caption='Ø'+lib.fmt(value)
    letter=font(13,True)
    shelf=letter.measure(caption)+px(5)
    center=((a[0]+b[0])/2,(a[1]+b[1])/2)
    positions=((1,-1),(-1,-1),(1,1),(-1,1))
    radius=math.dist(a,b)/2
    for slot in range(index,index+8):
        side,vertical=positions[slot%4]
        tier=slot//4
        knee=((right if side>0 else left)+side*px(5),
              (bottom if vertical>0 else top)+vertical*px(9+tier*17))
        tip,knee,end=diameter_leader(center,radius,knee,side*shelf)
        label=(min(knee[0],end[0]),knee[1]-letter.metrics('linespace')-px(3),
               max(knee[0],end[0]),knee[1])
        segments=((tip,knee),(knee,end))
        if all(not overlaps(label,other) and
               not any(crosses(seg,old) for seg in segments for old in old_segments)
               for other,old_segments in used):
            break
    used.append((label,segments))
    opts={'fill':colors['dim'],'tags':('dimension','diameter',f'diameter:{index}')}
    diameter_span(canvas,center,radius,knee,side*shelf,colors['dim'],px,opts['tags'])
    canvas.create_text((knee[0]+end[0])/2,knee[1]-px(2),text=caption,
                       anchor='s',font=letter,**opts)


def show_linear(canvas,value,a,b,bounds,lanes,colors,px,font):
    arrowshape=(px(7),px(8),px(3))
    opts={'fill':colors['dim'],'tags':('dimension','linear')}
    dx,dy=b[0]-a[0],b[1]-a[1]
    span=math.hypot(dx,dy)
    if span<px(2):return
    u=(dx/span,dy/span)
    n=(-u[1],u[0])
    left,top,right,bottom=bounds
    center=((left+right)/2,(top+bottom)/2)
    if abs(u[0])>=abs(u[1]):
        if n[1]<0:n=(-n[0],-n[1])
        side='bottom'
    else:
        right_side=(a[0]+b[0])/2>=center[0]
        if (n[0]>0)!=right_side:n=(-n[0],-n[1])
        side='right' if right_side else 'left'
    outer=max(x*n[0]+y*n[1] for x in (left,right) for y in (top,bottom))
    tier=lanes.get(side,0)
    lanes[side]=tier+1
    offset=outer-a[0]*n[0]-a[1]*n[1]+px(18+tier*18)
    q=[(x+n[0]*offset,y+n[1]*offset) for x,y in (a,b)]
    for point,(x,y),sign in zip((a,b),q,(-1,1)):
        canvas.create_line(*point,x+n[0]*px(4),y+n[1]*px(4),**opts)
        canvas.create_line(x+sign*u[0]*px(11),y+sign*u[1]*px(11),x,y,arrow='last',arrowshape=arrowshape,**opts)
    canvas.create_line(*q[0],*q[1],**opts)
    vertical=side!='bottom'
    space=px(12 if vertical else 5)
    canvas.create_text((q[0][0]+q[1][0])/2+n[0]*space,(q[0][1]+q[1][1])/2+n[1]*space,
                       text=lib.fmt(value)+' мм',angle=90 if vertical else 0,
                       anchor='center' if vertical else 'n',font=font(13,True),**opts)
