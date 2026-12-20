def family_drive(fam):
    if fam.get('crossSocket'):return 'Крест'
    return 'HEX' if fam.get('hexSocket') else 'TORX'

def draw(d,l,cv=cv,spec=None,drive_type=None,head_type=None,set_point=None):
    if spec is None:
        spec=ROWS[family['folder']][d]
        set_point=family.get('setPoint')
    drive_type=drive_type or family_drive(family)
    head_type=head_type or ('Без головки' if set_point else 'Потайная' if family.get('countersunk') else 'Полукруглая' if spec.get('radiusMm') else 'Цилиндр')
    coords,size_px,drawing_font=viewport.layout(
        cv,px,font,lambda:draw(d,l,cv,spec,drive_type,head_type,set_point))
    mini=getattr(cv,'thumbnail',False)
    def line(*a,c=gray,**kw):
        if not (mini and c=='dim'):cv.create_line(*coords(a),fill=colors[c],**kw)
    def poly(a,c):cv.create_polygon(*coords(a),outline=colors['edge'],fill=colors[c],width=size_px(1))
    def txt(x,y,t):
        if not mini:cv.create_text(*coords((x,y)),text=t,font=drawing_font(13,True),fill=colors['dim'])
    def ring(r,col):cv.create_oval(*coords([62-r,85-r,62+r,85+r]),fill=colors[col],outline=colors['edge'])
    headless=head_type=='Без головки'
    dk=spec['headMm']
    head=spec.get('heightMm',d)
    rounded=spec.get('radiusMm')
    countersunk=head_type=='Потайная'
    def outside(x1,y1,x2,y2,tag):
        line(x1,y1,x2,y2,c='dim',tags=(tag,))
        for a,b,sign in ((x1,y1,-1),(x2,y2,1)):
            line(a+sign*14,b,a,b,c='dim',arrow='last',arrowshape=tuple(size_px(n) for n in (8,9,3)),tags=(tag+'_arrow',))
    ring(50,'face' if headless else 'rim')
    if not headless:
        flat=50*spec['flatMm']/dk if 'domeMm' in spec else 50-100*rounded/dk if rounded else 46
        ring(flat,'face')
    drive=spec['drive']
    if drive_type=='HEX':
        radius=100*drive['diameterMm']/(dk*math.sqrt(3))
        points=[]
        for j in range(6):
            angle=j*math.pi/3
            points.extend((62+radius*math.cos(angle),85+radius*math.sin(angle)))
    elif drive_type=='TORX':
        # Radii and centre distances in units of the model's tx variable.
        tip,root=.05,.3074074077382
        a=.5-tip
        b=a*math.cos(math.pi/6)+math.sqrt((tip+root)**2-(a/2)**2)
        def center(i):return (a if i%2==0 else b)*complex(math.cos(math.radians(i*30+15)),math.sin(math.radians(i*30+15)))
        points=[]
        for j in range(12):
            u=center(j)
            def ang(k):
                v=center(k)-u
                return math.atan2(v.imag,v.real)
            start=ang(j-1);span=(ang(j+1)-start)%(2*math.pi)
            if j%2:span-=2*math.pi
            for n in range(18):
                q=start+span*n/18
                z=(u+(tip if j%2==0 else root)*complex(math.cos(q),math.sin(q)))*100*drive['diameterMm']/dk
                points.extend([62+z.real,85+z.imag])
    if drive_type in ('HEX','TORX'):
        poly(points,'socket')
    elif drive_type=='Крест' and 'wingMm' in drive:
        half=drive['wingMm']/2
        end=math.sqrt((drive['diameterMm']/2)**2-half**2)
        land=min(half*1.35,(end+half)/2)
        points=[]
        for i in range(4):
            for a,b in ((end,-half),(end,half),(land,half),(half,land)):
                point=complex(a,b)*1j**i*100/dk
                points.extend((62+point.real,85+point.imag))
        poly(points,'socket')
    elif drive_type in ('Прямой','Крест'):
        line(35,85,89,85,c='socket',width=size_px(8))
        if drive_type=='Крест':line(62,58,62,112,c='socket',width=size_px(8))
    drive_label=drive_type
    if drive_type=='HEX':drive_label='HEX '+lib.fmt(drive['keyMm'])
    elif drive_type=='TORX':drive_label='TORX '+drive['name']
    elif drive_type=='Крест' and 'wingMm' in drive:drive_label=drive['name']
    txt(62,149,drive_label)
    cv.addtag_withtag('pick_drive','all')
    centerlines(cv,62,85,50,colors['axis'],size_px,coords)
    if not headless and not mini:
        diameter_span(cv,(62,85),50,(121,26),40,colors['dim'],size_px,
                      ('head_diameter','diameter_arrow','pick_head'),coords)
        txt(141,13,'Ø'+lib.fmt(dk))
    if headless:
        scale_mm=min(22,268/l,75/d)
        radius=d*scale_mm/2
        x=313-l*scale_mm/2
        end=626-x
        y=82
        tip=spec.get('pointMm',d*.67)*scale_mm/2
        angle=point_angle(spec,l) if set_point=='cone' else 90
        shoulder=end-(radius-tip)/math.tan(math.radians(angle/2))
        upper=[x,y-radius,shoulder,y-radius,end,y-tip]
        if set_point=='dog':
            step=end-spec['dogLength']*scale_mm
            shoulder=step-.12*scale_mm
            upper=[x,y-radius,shoulder,y-radius,step,y-radius+.12*scale_mm,step,y-tip,end,y-tip]
        lower=[v for i in range(len(upper)-2,-1,-2) for v in (upper[i],2*y-upper[i+1])]
        cv.create_polygon(*coords(upper+lower),outline=colors['edge'],
                          fill=colors['shaft'],tags=('pick_diameter',))
        if set_point=='dog':
            line(step,y-tip,step,y+tip,tags=('dog_point',))
            line(step,y-radius,step,31,c='dim')
            line(end,y-tip,end,31,c='dim')
            outside(step,34,end,34,'dog_length')
            txt((step+end)/2,22,lib.fmt(spec['dogLength']))
        elif set_point=='cup':
            r=spec['cupMm']*scale_mm/2
            line(end,y-r,end-r/math.sqrt(3),y,end,y+r,dash=(4,2),tags=('cup_point',))
            line(end-r/math.sqrt(3),y,end-16,31,end-48,31,c='dim',arrow='first',
                 arrowshape=tuple(size_px(n) for n in (7,8,3)),tags=('cup_angle',))
            txt(end-32,20,'120°')
        thread=min(radius*.2,3)
        for sign in (-1,1):
            line(x,y+sign*(radius-thread),shoulder,y+sign*(radius-thread),tags=('pick_diameter',))
        line(x-8,y,end+8,y,c='axis',dash=(7,3,2,3),tags=('pick_diameter',))
        if not mini:cv.create_text(*coords((223,20)),text='Без головки',font=drawing_font(12,True),
                       fill=colors['dim'],tags=('pick_head',))
        inner=50*(1-thread/radius)
        cv.create_arc(*coords((62-inner,85-inner,62+inner,85+inner)),start=85,extent=270,
                      style='arc',outline=colors['edge'],tags=('thread_arc','pick_diameter'))
        if mini:return
        diameter_span(cv,(62,85),50,(121,26),40,colors['dim'],size_px,
                      ('thread_diameter','pick_diameter'),coords)
        cv.create_text(*coords((141,13)),text='М'+lib.fmt(d),font=drawing_font(13,True),
                       fill=colors['dim'],tags=('thread_label','pick_diameter'))
        line(x,y+radius+2,x,141,c='dim')
        line(end,y+tip+2,end,141,c='dim')
        outside(x,136,end,136,'length_line')
        txt(313,149,f'{l} мм')
        return
    shank=max(.3,l-head) if countersunk else l
    total=head+shank
    k=min(13,268/total,90/dk);h=dk*k/2;r=d*k/2
    x=313-total*k/2;y=82;u=x+head*k;v=u+shank*k
    old_items=set(cv.find_all())
    if countersunk:
        rim=u-(h-r)
        poly([x,y-h,rim,y-h,u,y-r,u,y+r,rim,y+h,x,y+h],'head')
    elif 'domeMm' in spec:
        radius=spec['domeMm']*k
        flat=spec['flatMm']*k/2
        center=x+math.sqrt(radius**2-flat**2)
        contour=[u,y-h]
        for sign in (-1,1):
            for i in range(16):
                position=i if sign<0 else 15-i
                z=h+(flat-h)*position/15
                contour.extend([center-math.sqrt(radius**2-z**2),y+sign*z])
        poly(contour+[u,y+h],'head')
    elif rounded:
        radius=rounded*k
        contour=[u,y-h]
        for sign in (-1,1):
            for i in range(13):
                angle=math.pi/2*(i if sign<0 else 12-i)/12
                contour.extend([x+radius*(1-math.sin(angle)),y+sign*(h-radius+radius*math.cos(angle))])
        poly(contour+[u,y+h],'head')
    else:
        poly([x,y-h+3,x+3,y-h,u,y-h,u,y+h,x+3,y+h,x,y+h-3],'head')
    for item in set(cv.find_all())-old_items:
        cv.addtag_withtag('pick_head',item)
    old_items=set(cv.find_all())
    bevel=min(3,r,(v-u)/3)
    poly([u,y-r,v-bevel,y-r,v,y-r+bevel,v,y+r-bevel,v-bevel,y+r,u,y+r],'shaft')
    line(u,y-r+bevel,v,y-r+bevel);line(u,y+r-bevel,v,y+r-bevel)
    tx=u+(v-bevel-u)*.65
    knee=max(u+24,tx+15)
    line(tx,y-r,knee,30,knee+36,30,c='dim',arrow='first',
         arrowshape=tuple(size_px(n) for n in (7,8,3)),tags=('thread_diameter',))
    txt(knee+18,18,'М'+lib.fmt(d))
    for item in set(cv.find_all())-old_items:
        cv.addtag_withtag('pick_diameter',item)
    line(x-9,y,v+10,y,c='axis',dash=(7,3,2,3))
    if mini:return
    datum=x if countersunk else u
    line(datum,y+h+2,datum,141);line(v,y+r+4,v,141);outside(datum,136,v,136,'length_line')
    txt((datum+v)/2,149,f'{l} мм')
    # Head diameter and height, shown on the side view.
    dimy=26
    cap_radius=flat if 'domeMm' in spec else h-(rounded*k if rounded else 0)
    line(x,y-cap_radius-2,x,dimy-3,c='dim')
    line(u,y-r if countersunk else y-h-2,u,dimy-3,c='dim',tags=('height_extension_at_shank',))
    outside(x,dimy,u,dimy,'height_line')
    cv.create_text(*coords(((x+u)/2,dimy-14)),text=lib.fmt(head),font=drawing_font(13,True),
                   fill=colors['dim'],tags=('height_label',))
def section(t):
    label(main,t,13,True).pack(anchor='w',padx=px(16),pady=(px(6),px(5)))
    f=frame(main);f.pack(fill='x',padx=px(14))
    return f
d,l=3,10
def family_caption(family,spec):
    point=family.get('setPoint')
    return ({'flat':'Плоский конец','cone':'Конический конец','dog':'Цилиндрический конец','cup':'Засверленный конец'}[point] if point else
             (family.get('headType') or ('Потайная' if family.get('countersunk') else 'Полукруглая'
                                        if spec.get('radiusMm') else 'Цилиндрическая'))+' головка')

def original_caption(key):
    if key in FAMILIES:
        fam=FAMILIES[key]
        return family_caption(fam,fam['files'][0])
    spec=next((r['hardware'] for r in groups.get(key,()) if r.get('hardware')),None)
    if not spec:return ''
    return {'ГОСТ 10450-78':'Уменьшенная шайба','ГОСТ 11371-78':'Плоская шайба',
            'ГОСТ 6958-78':'Увеличенная шайба','ГОСТ 6402-70':'Пружинная шайба',
            'ГОСТ 3128-70':'Цилиндрический штифт','DIN 934':'Шестигранная гайка',
            'DIN 439':'Низкая гайка','DIN 985':'Самоконтрящаяся гайка',
            'ГОСТ Р ИСО 4014-2013':'Неполная резьба','ГОСТ Р ИСО 4017-2013':'Полная резьба'}.get(spec['standard'],'')

import standard_captions as captions
try:
    caption_stamp=captions.stamp()
    shared_captions=captions.read()
except (OSError,ValueError):
    caption_stamp,shared_captions=False,{}

def caption_id(key):
    if key.startswith('user:standard:'):return key
    if key in FAMILIES:
        fam=FAMILIES[key]
        return 'Копия/'+key if fam.get('sourceFolder') else fam['name']
    return next((r['hardware']['standard'] for r in groups.get(key,()) if r.get('hardware')),None)

def card_detail(key):
    return shared_captions.get(caption_id(key)) or original_caption(key)

def visible_caption(key):
    return card_detail(key) or ('Добавить описание' if key.startswith('user:standard:') else '')

def mass_standard(fam):
    return FAMILIES.get(fam.get('sourceFolder'),fam)['name']

