"""Общая база материалов для страницы: дерево, поиск и правка записей."""
from decimal import Decimal, InvalidOperation
import math
import re
import uuid

import local_settings
import material_catalog as base
import material_structure as structure
import materials
from web_data import LIBRARY_ID

FAVORITES=local_settings.PROFILE/('Материалы-избранное-'+LIBRARY_ID+'.json')


def normalize(text):
    return text.casefold().replace('ё','е').replace('х','x')


def text_number(value):
    return '' if value is None else str(value).replace('.',',')


class Materials:
    def __init__(self):
        self.stamp=None
        self.raw,self.rows,self.index={},{},{}

    def load(self,force=False):
        info=base.FILE.stat() if base.FILE.exists() else None
        stamp=(info.st_mtime_ns,info.st_size) if info else None
        if force or stamp is None or stamp!=self.stamp:
            self.raw,items=base.read()
            self.rows={row['id']:row for row in items}
            self.index={key:normalize(materials.material_search_text(row,row.get('comment','')[:500])) for key,row in self.rows.items()}
            info=base.FILE.stat()
            self.stamp=info.st_mtime_ns,info.st_size
        return self.rows

    @staticmethod
    def favorites():
        value=local_settings.read(FAVORITES,[])
        return set(value) if isinstance(value,list) else set()

    def tree(self,data=None):
        rows=self.load((data or {}).get('force',False))
        # Папка — null, материал — его цвет: 20 тысяч строк должны прийти быстро.
        return {'rows':[[key,row['name'],row['parent'],row.get('color') if 'density' in row else None] for key,row in rows.items()],
                'favorites':sorted(self.favorites()&set(rows)),'colors':base.COLORS,
                'optics':[[key,caption] for key,(caption,_) in base.OPT.items()]}

    def toggle(self,data):
        value=self.favorites()^{data['id']}
        local_settings.write(FAVORITES,sorted(value))
        return {'favorites':sorted(value&set(self.rows))}

    def search(self,data):
        words=normalize(data['query']).split()
        source=self.favorites() if data.get('only') else self.load()
        return {'found':[key for key in source if key in self.index and materials.matches_material(self.index[key],words)]}

    def details(self,data):
        row=self.rows.get(data.get('id')) or {}
        optics={key:text_number(Decimal(1)-Decimal(str(value)) if key=='Transparency' else value) for key,value in base.optical(row).items()}
        color=row.get('color') or base.COLORS[sum('density' in x for x in self.rows.values())%len(base.COLORS)]
        return {'name':row.get('name',''),'grade':row.get('grade',''),'standard':row.get('standard',''),
                'density':text_number(row.get('density')),'color':color,'optics':optics,'comment':base.comment_text(row),
                'children':sum(x['parent']==data.get('id') for x in self.rows.values()) if row and 'density' not in row else 0}

    def record(self,data):
        """Запись из полей страницы; прочие поля базы сохраняются как были."""
        key,name=data.get('id'),data['name'].strip()
        if not name:raise ValueError('Введите название.')
        old=self.rows.get(key,{})
        row=dict(old,id=key or uuid.uuid4().hex,name=name,parent=data['parent'])
        if not key or name!=old['name']:structure.check_name(self.rows,row)
        if data['folder']:return row
        try:
            text=data['density'].strip().replace(',','.')
            density=float(text) if text else None
        except ValueError:raise ValueError('Введите плотность в г/см³.')
        if density is not None and (not math.isfinite(density) or density<=0):
            raise ValueError('Плотность должна быть положительным конечным числом.')
        for field in ('grade','standard'):
            value=data[field].strip()
            if value or field in row:row[field]=value
        if not re.fullmatch('#[A-Fa-f0-9]{6}',data['color']):raise ValueError('Введите цвет #RRGGBB.')
        try:
            values={field:value.replace(',','.') for field,value in data['optics'].items()}
            values['Transparency']=Decimal(1)-Decimal(values['Transparency'])
            optics=base.optical({'optics':values})
            if optics!=base.optical(row):row['optics']=dict(row.get('optics',{}),**optics)
        except (ValueError,InvalidOperation):raise ValueError('Введите оптические параметры от 0 до 1.')
        comment=data['comment'].strip()
        if comment!=base.comment_text(row).strip() or 'comment' not in row:row['comment']=comment
        row.update(density=density,color=data['color'].upper())
        return row

    def persist(self,items,selected,used=()):
        """Записать базу. used — материалы, выбранные в карточках: их подписи могли измениться."""
        before={choice:row['id'] for choice,row in materials.shared_choices().items()} if used else {}
        if items!=list(self.rows.values()):
            base.save(self.raw,items)
            self.load(True)
        after={row['id']:choice for choice,row in materials.shared_choices().items()} if used else {}
        renamed={choice:after.get(before[choice]) for choice in used if choice in before and after.get(before[choice])!=choice}
        return dict(self.tree(),selected=selected,renamed=renamed)

    def save(self,data):
        row=self.record(data)
        return self.persist(list({**self.rows,row['id']:row}.values()),row['id'],data.get('used',()))

    def move(self,data):
        return self.persist(structure.move(self.rows,data['id'],data['parent'],data.get('before')),data['id'],data.get('used',()))

    def shift(self,data):
        return self.persist(structure.shift(self.rows,data['id'],data['direction']),data['id'])

    def duplicate(self,data):
        original=self.rows[data['id']]
        taken={row['name'].casefold() for row in self.rows.values() if row['parent']==original['parent']}
        title=name=original['name']+' — копия'
        number=2
        while name.casefold() in taken:name,number=f'{title} {number}',number+1
        row=dict(original,id=uuid.uuid4().hex,name=name)
        items=list(self.rows.values())
        items.insert(list(self.rows).index(data['id'])+1,row)
        return self.persist(items,row['id'])

    def doomed(self,data):
        """Что исчезнет вместе с позицией: список с вложенностью для подтверждения."""
        depth={self.rows[data['id']]['parent']:-1}
        lines=[]
        for key in structure.descendants(self.rows,data['id']):
            row=self.rows[key]
            depth[key]=depth[row['parent']]+1
            lines.append([depth[key],'density' in row,row['name']])
        return {'lines':lines}

    def remove(self,data):
        gone=set(structure.descendants(self.rows,data['id']))
        parent=self.rows[data['id']]['parent']
        return self.persist([row for key,row in self.rows.items() if key not in gone],parent or None,data.get('used',()))

    def ready(self,data):
        """Материал для назначения детали: на странице не должно быть несохранённых правок."""
        self.load()
        saved=self.rows.get(data['id'])
        if not saved:raise ValueError('Материал изменился. Обновите список.')
        if data.get('fields'):
            row=self.record(dict(data['fields'],id=data['id']))
            if row!=dict(saved,color=saved['color'].upper()):raise ValueError('Сохраните изменения материала.')
        return saved

    def manager(self,key):
        row=self.load()[key]
        try:density=float(row.get('density') or 0)
        except (TypeError,ValueError):density=0
        return {'name':row['name'],'color':row['color'],'finish':row.get('optics') or None,'rho':density}

    def choices(self,data):
        """Окно «Материал из общей базы» в карточке крепежа."""
        words=data['query'].casefold().split()
        favorites=self.favorites()
        found=[]
        for name,row in sorted(materials.shared_choices().items()):
            if (row['id'] in favorites or not data.get('only')) and materials.matches_material(
                    materials.material_search_text(row,name).casefold(),words):found.append(name)
        return {'total':len(found),'names':found[:250]}
