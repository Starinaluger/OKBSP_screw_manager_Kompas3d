"""Geometry shared by diameter leaders in the catalogue previews."""
import math


def diameter_leader(center,radius,knee,shelf):
    """Return a contour tip, diagonal leg end and horizontal shelf end."""
    dx,dy=knee[0]-center[0],knee[1]-center[1]
    ratio=radius/math.hypot(dx,dy)
    tip=center[0]+dx*ratio,center[1]+dy*ratio
    return tip,knee,(knee[0]+shelf,knee[1])


def diameter_span(canvas,center,radius,knee,shelf,color,px,tags,coords=lambda points:points):
    tip,knee,end=diameter_leader(center,radius,knee,shelf)
    far=tuple(2*c-t for c,t in zip(center,tip))
    tail=tuple(f+(f-c)*10*px(1)/radius for f,c in zip(far,center)) if radius>0 else far
    opts=dict(fill=color,tags=(*tags,'diameter_span'))
    shape=tuple(px(n) for n in (7,8,3))
    canvas.create_line(*coords((*far,*tip)),**opts)
    canvas.create_line(*coords((*tail,*far)),arrow='last',arrowshape=shape,**opts)
    canvas.create_line(*coords((*tip,*knee,*end)),arrow='first',arrowshape=shape,**opts)

def centerlines(canvas,x,y,radius,color,px,coords=lambda points:points,vertical=True):
    reach=radius+px(6)
    opts=dict(fill=color,dash=tuple(max(1,px(n)) for n in (10,3,2,3)),tags=('centerline',))
    canvas.create_line(*coords((x-reach,y,x+reach,y)),**opts)
    if vertical:canvas.create_line(*coords((x,y-reach,x,y+reach)),**opts)
