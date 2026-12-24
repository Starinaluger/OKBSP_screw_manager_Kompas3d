"""Холст, который вместо окна пишет SVG.

Чертежи программы рисуются прежним кодом (screw_preview, hardware_preview, part_view_canvas),
поэтому размеры, штриховка и выноски одинаковы в обоих окнах.
"""
from html import escape
import math


class Colors(dict):
    """Имя цвета темы → переменная страницы: смена темы не требует перерисовки."""

    def __missing__(self,name):
        return f'var(--{name})'


class Face:
    def __init__(self,size,bold=False):
        self.size,self.bold=size,bold

    def cget(self,name):
        return {'family':'','size':-self.size,'weight':'bold' if self.bold else 'normal','slant':'roman'}[name]

    def measure(self,text):
        return round(len(text)*self.size*(.6 if self.bold else .55))

    def metrics(self,name):
        return round(self.size*1.33)


def number(value):
    return f'{value:.2f}'.rstrip('0').rstrip('.')


class SvgCanvas:
    def __init__(self,width,height,thumbnail=False):
        self.width,self.height,self.thumbnail=round(width),round(height),thumbnail
        self.items={}
        self.last=0

    def winfo_width(self):return self.width
    def winfo_height(self):return self.height
    winfo_reqwidth,winfo_reqheight=winfo_width,winfo_height

    def bind(self,*args,**kwargs):pass

    def delete(self,*tags):
        if 'all' in tags:self.items.clear()

    def add(self,kind,coords,options):
        flat=[]
        for value in coords:
            flat.extend(value) if isinstance(value,(tuple,list)) else flat.append(value)
        tags=options.pop('tags',())
        self.last+=1
        self.items[self.last]=(kind,flat,options,{tags} if isinstance(tags,str) else set(tags))
        return self.last

    def create_line(self,*coords,**options):return self.add('line',coords,options)
    def create_polygon(self,*coords,**options):return self.add('polygon',coords,options)
    def create_oval(self,*coords,**options):return self.add('oval',coords,options)
    def create_rectangle(self,*coords,**options):return self.add('rect',coords,options)
    def create_arc(self,*coords,**options):return self.add('arc',coords,options)
    def create_text(self,*coords,**options):return self.add('text',coords,options)

    def find_all(self):return tuple(self.items)

    def find_withtag(self,tag):
        if tag=='all':return tuple(self.items)
        return tuple(key for key,item in self.items.items() if key==tag or tag in item[3])

    def addtag_withtag(self,tag,target):
        for key in self.find_withtag(target):self.items[key][3].add(tag)

    def svg(self):
        body=''.join(self.element(*item) for item in self.items.values())
        return f'<svg viewBox="0 0 {self.width} {self.height}" width="100%" height="100%">{body}</svg>'

    def element(self,kind,xy,options,tags):
        mark=f' class="{escape(" ".join(sorted(tag.replace(":","-") for tag in tags)))}"' if tags else ''
        pairs=[f'{number(x)},{number(y)}' for x,y in zip(xy[::2],xy[1::2])]
        dash=options.get('dash')
        stroke=f' stroke-dasharray="{" ".join(map(str,dash))}"' if dash else ''
        width=number(options.get('width',1))
        if kind=='line':
            color=options.get('fill','var(--edge)')
            text=f'<polyline{mark} points="{" ".join(pairs)}" fill="none" stroke="{color}" stroke-width="{width}"{stroke}/>'
            for end in {'first':(0,),'last':(-1,),'both':(0,-1)}.get(options.get('arrow'),()):
                text+=self.arrow(xy,end,options.get('arrowshape',(8,10,3)),color,mark)
            return text
        if kind=='text':
            return self.caption(xy,options,mark)
        fill=options.get('fill') or 'none'
        edge=options.get('outline') or 'none'
        paint=f'{mark} fill="{fill}" stroke="{edge}" stroke-width="{width}"{stroke}'
        if kind=='polygon':
            return f'<polygon{paint} stroke-linejoin="round" points="{" ".join(pairs)}"/>'
        x,y,X,Y=xy
        if kind=='rect':
            return f'<rect{paint} x="{number(min(x,X))}" y="{number(min(y,Y))}" width="{number(abs(X-x))}" height="{number(abs(Y-y))}"/>'
        cx,cy,rx,ry=(x+X)/2,(y+Y)/2,abs(X-x)/2,abs(Y-y)/2
        if kind=='oval':
            return f'<ellipse{paint} cx="{number(cx)}" cy="{number(cy)}" rx="{number(rx)}" ry="{number(ry)}"/>'
        start,extent=math.radians(options['start']),math.radians(options['extent'])
        points=[(cx+rx*math.cos(a),cy-ry*math.sin(a)) for a in (start,start+extent)]
        large,sweep=int(abs(extent)>math.pi),int(extent<0)
        path=f'M{number(points[0][0])} {number(points[0][1])}A{number(rx)} {number(ry)} 0 {large} {sweep} {number(points[1][0])} {number(points[1][1])}'
        return f'<path{mark} d="{path}" fill="none" stroke="{edge}" stroke-width="{width}"/>'

    @staticmethod
    def arrow(xy,end,shape,color,mark):
        neck,back,side=shape
        points=list(zip(xy[::2],xy[1::2]))
        if end==-1:points.reverse()
        tip=points[0]
        other=next((point for point in points[1:] if math.dist(point,tip)>.01),None)
        if other is None:return ''
        length=math.dist(tip,other)
        u=((other[0]-tip[0])/length,(other[1]-tip[1])/length)
        side+=.5
        corners=[tip,(tip[0]+u[0]*back-u[1]*side,tip[1]+u[1]*back+u[0]*side),
                 (tip[0]+u[0]*neck,tip[1]+u[1]*neck),
                 (tip[0]+u[0]*back+u[1]*side,tip[1]+u[1]*back-u[0]*side)]
        return f'<polygon{mark} fill="{color}" points="{" ".join(number(x)+","+number(y) for x,y in corners)}"/>'

    @staticmethod
    def caption(xy,options,mark):
        x,y=xy
        font=options.get('font')
        size,bold=(font.size,font.bold) if isinstance(font,Face) else (abs(font[1]),font[2]=='bold')
        side=options.get('anchor','center')
        horizontal='start' if 'w' in side else 'end' if side in ('e','ne','se') else 'middle'
        # Базовая линия: у tkinter точка привязки задаёт край или середину строки.
        shift=1.06 if side.startswith('n') else -.27 if side.startswith('s') else .36
        turn=f' transform="rotate({-options["angle"]} {number(x)} {number(y)})"' if options.get('angle') else ''
        return (f'<text{mark} x="{number(x)}" y="{number(y+size*shift)}" text-anchor="{horizontal}" font-size="{size}"'
                f' font-weight="{650 if bold else 400}" fill="{options.get("fill","var(--text)")}"{turn}>{escape(str(options.get("text","")))}</text>')


def drawing(width,height,zoom,paint,thumbnail=False):
    """paint(canvas,colors,px,font) рисует на холсте; возвращает текст SVG."""
    canvas=SvgCanvas(max(40,width),max(40,height),thumbnail)
    paint(canvas,Colors(),lambda value:round(value*zoom),lambda size,bold=False,role='ui':Face(round(size*zoom),bold))
    return canvas.svg()
