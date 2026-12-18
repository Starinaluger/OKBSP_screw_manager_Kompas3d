"""Orthographic thumbnails with dimensions in millimetres."""
import math
import library as lib
import viewport
from dimension_layout import diameter_leader, diameter_span, centerlines


def detail(spec):
    kind=spec['kind']
    if kind in ('washer','spring'):
        values=f'Ø{lib.fmt(spec["bore"])} × Ø{lib.fmt(spec["outer"])} × {lib.fmt(spec["height"])} мм'
        return values+'  ·  Сжатое положение' if kind=='spring' else values
    if kind=='pin':
        return f'Ø{lib.fmt(spec["d"])} × {lib.fmt(spec["length"])} мм  ·  Фаски {lib.fmt(spec["chamfer"])} мм'
    if kind=='bolt':
        return f'Под ключ {lib.fmt(spec["width"])} мм  ·  Длина резьбы {lib.fmt(spec["thread"])} мм'
    return f'Под ключ {lib.fmt(spec["width"])} мм  ·  Высота {lib.fmt(spec["height"])} мм'


def draw(canvas,spec,colors,px,font,interactive=False):
    coords,size_px,drawing_font=viewport.layout(
        canvas,px,font,lambda:draw(canvas,spec,colors,px,font,interactive))
    draw_dimensions(canvas,spec,colors,coords,size_px,drawing_font)
    if interactive:canvas.addtag_withtag('pick_diameter','dimension')


def draw_dimensions(canvas,spec,colors,coords,size_px,drawing_font):
    kind=spec['kind']
    value=lib.fmt
    size=tuple(size_px(n) for n in (7,8,3))

    def line(*points,tone='edge',**kwargs):
        if tone!='dim' or not getattr(canvas,'thumbnail',False):canvas.create_line(*coords(points),fill=colors[tone],**kwargs)
    def text(x,y,caption,tag):
        if not getattr(canvas,'thumbnail',False):canvas.create_text(*coords((x,y)),text=caption,font=drawing_font(13,True),
                           fill=colors['dim'],tags=('dimension',tag))
    def polygon(points,body):
        canvas.create_polygon(*coords(points),outline=colors['edge'],fill=colors[body])
    def circle(x,y,r,body):
        canvas.create_oval(*coords((x-r,y-r,x+r,y+r)),outline=colors['edge'],fill=colors[body])
    def rect(x,y,X,Y,body):
        canvas.create_rectangle(*coords((x,y,X,Y)),outline=colors['edge'],fill=colors[body])

    def horizontal(x1,x2,from_y1,from_y2,y,caption,tag,below=False):
        direction=1 if below else -1
        line(x1,from_y1,x1,y+direction*4,tone='dim')
        line(x2,from_y2,x2,y+direction*4,tone='dim')
        line(x1-11,y,x1,y,tone='dim',arrow='last',arrowshape=size,tags=('dimension',tag))
        line(x2+11,y,x2,y,tone='dim',arrow='last',arrowshape=size,tags=('dimension',tag))
        line(x1,y,x2,y,tone='dim',tags=('dimension',tag))
        text((x1+x2)/2,y+direction*12,caption,tag)

    def vertical(y1,y2,from_x,x,caption,tag,right=True):
        direction=1 if right else -1
        line(from_x,y1,x+direction*4,y1,tone='dim')
        line(from_x,y2,x+direction*4,y2,tone='dim')
        line(x,y1-10,x,y1,tone='dim',arrow='last',arrowshape=size,tags=('dimension',tag))
        line(x,y2+10,x,y2,tone='dim',arrow='last',arrowshape=size,tags=('dimension',tag))
        line(x,y1,x,y2,tone='dim',tags=('dimension',tag))
        text(x+direction*26,(y1+y2)/2,caption,tag)

    def bore(x,y,r,caption):
        leader(x,y,r,x+51,y-48,caption,'bore')

    def outer_diameter(x,y,r,caption):
        leader(x,y,r,x+51,y+48,caption,'outer')

    def leader(x,y,r,X,Y,caption,tag):
        if getattr(canvas,'thumbnail',False):return
        tip,knee,end=diameter_leader((x,y),r,(X,Y),52)
        diameter_span(canvas,(x,y),r,knee,52,colors['dim'],size_px,('dimension',tag),coords)
        text((knee[0]+end[0])/2,Y-11,caption,tag)

    left,y=94,82
    if kind in ('washer','spring'):
        outer=43
        inside=outer*spec['bore']/spec['outer']
        circle(left,y,outer,'head')
        circle(left,y,inside,'drawing')
        if kind=='spring':
            polygon([left+inside-1,y-2,left+outer+2,y-5,left+outer+2,y+5,left+inside-1,y+2],'drawing')
        thick=2*outer*spec['height']/spec['outer']
        mid=306
        rect(mid-outer,y-thick/2,mid+outer,y+thick/2,'shaft')
        centerlines(canvas,left,y,outer,colors['axis'],size_px,coords)
        line(mid-outer-7,y,mid+outer+7,y,tone='axis',dash=(7,3,2,3))
        bore(left,y,inside,'Ø'+value(spec['bore']))
        outer_diameter(left,y,outer,'Ø'+value(spec['outer']))
        vertical(y-thick/2,y+thick/2,mid+outer,mid+outer+29,value(spec['height']),'thickness')
        if kind=='spring':text(mid,132,'Сжатое положение','state')
        return

    if kind=='pin':
        ratio=min(7,208/spec['length'],53/spec['d'])
        radius=spec['d']*ratio/2
        cut=spec['chamfer']*ratio
        x=299-spec['length']*ratio/2
        end=299+spec['length']*ratio/2
        circle(left,y,33,'head')
        circle(left,y,33*(1-2*spec['chamfer']/spec['d']),'face')
        polygon([x,y-radius+cut,x+cut,y-radius,end-cut,y-radius,end,y-radius+cut,
                 end,y+radius-cut,end-cut,y+radius,x+cut,y+radius,x,y+radius-cut],'shaft')
        line(x-10,y,end+10,y,tone='axis',dash=(7,3,2,3))
        horizontal(x,end,y+radius-cut,y+radius-cut,137,value(spec['length']),'length',True)
        centerlines(canvas,left,y,33,colors['axis'],size_px,coords)
        bore(left,y,33,'Ø'+value(spec['d']))
        for item in canvas.find_withtag('bore'):canvas.addtag_withtag('shaft_diameter',item)
        line(end-cut/2,y-radius+cut/2,end+17,28,end-35,28,tone='dim',arrow='first',arrowshape=size,tags=('dimension','chamfer'))
        text(end-10,15,'2×'+value(spec['chamfer'])+'×45°','chamfer')
        return

    radius=43
    half_flat=radius*math.sqrt(3)/2
    corners=[]
    for i in range(6):
        angle=i*math.pi/3
        corners.extend((left+radius*math.cos(angle),y+radius*math.sin(angle)))
    polygon(corners,'head')
    if kind!='locknut':circle(left,y,half_flat*.96,'face')
    vertical(y-half_flat,y+half_flat,left-radius/2,46,'S'+value(spec['width']),'wrench',False)
    if kind=='bolt':
        centerlines(canvas,left,y,radius,colors['axis'],size_px,coords)
        ratio=min(14,230/(spec['length']+spec['height']),79/spec['width'])
        head=spec['width']*ratio/2
        shank=spec['d']*ratio/2
        x=204
        u=x+spec['height']*ratio
        end=u+spec['length']*ratio
        head_bevel=head*(2/math.sqrt(3)-.96)*math.tan(math.pi/6)
        tip_bevel=spec['pitch']*.45*ratio
        polygon([x,y-head+head_bevel,x+head_bevel,y-head,u,y-head,u,y+head,
                 x+head_bevel,y+head,x,y+head-head_bevel],'head')
        polygon([u,y-shank,end-tip_bevel,y-shank,end,y-shank+tip_bevel,
                 end,y+shank-tip_bevel,end-tip_bevel,y+shank,u,y+shank],'shaft')
        thread=end-spec['thread']*ratio
        for offset in (-shank*.68,shank*.68):line(thread,y+offset,end,y+offset)
        if thread>u+.5:line(thread,y-shank,thread,y+shank)
        line(x-12,y,end+12,y,tone='axis',dash=(7,3,2,3))
        horizontal(x,u,y-head,y-head,25,value(spec['height']),'height')
        tip=end-8
        line(tip,y-shank,tip-19,32,tip-53,32,tone='dim',arrow='first',
             arrowshape=size,tags=('dimension','thread_diameter'))
        text(tip-36,20,'М'+value(spec['d']),'thread_diameter')
        horizontal(u,end,y+shank,y+shank,143,value(spec['length']),'length',True)
        if thread>u+.5:
            horizontal(thread,end,y+shank,y+shank,112,value(spec['thread']),'thread_length',True)
    else:
        if kind=='locknut':circle(left,y,half_flat,'rim')
        inside=half_flat*spec['bore']/spec['width']
        circle(left,y,inside,'drawing')
        centerlines(canvas,left,y,radius,colors['axis'],size_px,coords)
        bore(left,y,inside,'М'+value(spec['d']))
        ratio=76/spec['width']
        body=spec['body']*ratio
        height=spec['height']*ratio
        x=300-height/2
        bevel=38*(2/math.sqrt(3)-.96)*math.tan(math.pi/6)
        top_bevel=bevel if kind=='nut' else 0
        polygon([x,y-38+bevel,x+bevel,y-38,x+body-top_bevel,y-38,
                 x+body,y-38+top_bevel,x+body,y+38-top_bevel,
                 x+body-top_bevel,y+38,x+bevel,y+38,x,y+38-bevel],'head')
        if kind=='locknut':
            collar=(spec['height']-spec['body'])*.22*ratio
            polygon([x+body,y-35,x+height-collar,y-35,x+height,y-35+collar,
                     x+height,y+35-collar,x+height-collar,y+35,x+body,y+35],'rim')
        line(x-8,y,x+height+8,y,tone='axis',dash=(7,3,2,3))
        horizontal(x,x+height,y-38,y-38,25,value(spec['height']),'height')
