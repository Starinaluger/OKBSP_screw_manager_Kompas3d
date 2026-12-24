def family_drive(fam):
    if fam.get('crossSocket'):return 'Крест'
    return 'HEX' if fam.get('hexSocket') else 'TORX'

def draw(d,l,cv=cv,spec=None,drive_type=None,head_type=None,set_point=None):
    if spec is None:
        spec=ROWS[family['folder']][d]
        set_point=family.get('setPoint')
    drive_type=drive_type or family_drive(family)
    head_type=head_type or ('Без головки' if set_point else 'Потайная' if family.get('countersunk') else 'Полукруглая' if spec.get('radiusMm') else 'Цилиндр')
    screw_preview.draw(d,l,cv,spec,drive_type,head_type,set_point,colors,px,font)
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

