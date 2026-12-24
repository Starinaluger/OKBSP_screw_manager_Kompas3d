"""Placement defaults stored with the shared fastener catalog."""
from contextvars import ContextVar
from dataclasses import dataclass
import json
import msvcrt
import os
from pathlib import Path
import tempfile
from xml.etree import ElementTree

import fasteners as f

FILE = f.ROOT / 'База данных' / 'Настройки вставки по папкам.json'
SECTIONS = (
    'Документация', 'Комплексы', 'Сборочные единицы', 'Детали',
    'Стандартные изделия', 'Прочие изделия', 'Материалы', 'Комплекты',
)
COLOR_BY_LAYER = 'По слою'
USE_COLOR_LAYER = 3  # ksUseColorEnum in the KOMPAS SDK
FIELDS = ('section', 'layer', 'color_mode')
CURRENT_INSERT = ContextVar('configured_insert', default=None)


def read():
    try:
        data = json.loads(FILE.read_text(encoding='utf-8-sig'))
    except FileNotFoundError:
        return {}
    if not isinstance(data, dict):
        raise ValueError('Некорректный файл настроек вставки.')
    return data


def write(folder, settings, expected):
    for value in settings.values():
        if isinstance(value, str) and (len(value) > 120 or any(ord(c) < 32 for c in value)):
            raise ValueError('Введите название в одну строку, до 120 символов.')
    with FILE.with_suffix('.lock').open('a+b') as handle:
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        data = read()
        if data.get(folder, {}) != expected:
            raise ValueError('Настройки этой папки уже изменены. Откройте их заново.')
        if settings:
            data[folder] = settings
        else:
            data.pop(folder, None)
        with tempfile.NamedTemporaryFile(dir=FILE.parent,delete=False) as output:
            pending = Path(output.name)
            try:
                output.write(json.dumps(data, ensure_ascii=False, indent=2).encode('utf-8'))
                output.flush()
                os.fsync(output.fileno())
                output.close()
                pending.replace(FILE)
            finally:
                output.close()
                pending.unlink(missing_ok=True)


def inherited(settings, folders):
    result = {}
    for folder in folders:
        record = settings.get(folder, {})
        for field in FIELDS:
            if field not in result and field in record:
                result[field] = record[field]
    return {field: value for field, value in result.items() if value}


def layer_collection(doc):
    return f.cast(doc, 'IKompasDocument3D1').Document3DManager.Layers3D


def existing_layers(doc):
    collection = layer_collection(doc)
    return [collection.Layer3D(i) for i in range(collection.Count)]


def apply_section(app, doc, part, section):
    descriptions = doc.SpecificationDescriptions
    description = descriptions.Active if descriptions else None
    if description is None:
        # Default GOST style used when a specification is created later.
        sections = list(zip(SECTIONS, range(5, 41, 5)))
    else:
        styles = description.SpecificationStyle.Sections
        sections = [(style.Name, style.Number)
                    for style in (styles.Item(i) for i in range(styles.Count))]
    matches = [(name, number) for name, number in sections if name.casefold() == section.casefold()]
    if len(matches) != 1:
        raise RuntimeError(f'В стиле спецификации нет однозначного раздела «{section}».')
    name, number = matches[0]
    prop = f.cast(app, 'IPropertyMng').GetProperty(doc, 20.0)
    if not prop:
        raise RuntimeError('Свойство раздела спецификации недоступно.')
    keeper = f.cast(part, 'IPropertyKeeper')
    value = ElementTree.Element('property', id='SPCSection', format='{$sectionName}')
    ElementTree.SubElement(value, 'property', id='sectionName', value=name, type='string')
    ElementTree.SubElement(value, 'property', id='sectionNumb', value=str(number), type='int')
    for field in ('subSectionNumb', 'addSectionNumb', 'addSecBlockNumb',
                  'nesSectionNumb', 'nesSecBlockNumb'):
        ElementTree.SubElement(value, 'property', id=field, value='0', type='int')
    if not keeper.SetComplexPropertyValue(prop, ElementTree.tostring(value, encoding='unicode')):
        raise RuntimeError('КОМПАС не принял раздел спецификации.')

    xml = ElementTree.fromstring(keeper.Properties)
    stored = xml.find("./property[@id='SPCSection']/property[@id='sectionNumb']")
    if stored is None or stored.get('value') != str(number):
        raise RuntimeError('КОМПАС не подтвердил раздел в свойствах компонента.')
    if description is not None:
        rows = description.GetSpecificationObjectsForGeom(part, 0, 0.0)
        if rows and not isinstance(rows, (tuple, list)):
            rows = (rows,)
        if not rows or any(row.Section != number for row in rows):
            raise RuntimeError(f'Строка компонента не появилась в разделе «{name}» спецификации сборки.')
    return name


def apply_to_part(app, doc, part, settings):
    applied = []
    errors = []
    if 'section' in settings:
        try:
            applied.append(apply_section(app, doc, part, settings['section']))
        except Exception as error:
            errors.append(f'Раздел спецификации — {error}')
    if 'layer' in settings:
        try:
            name = settings['layer']
            layers = layer_collection(doc)
            matches = [layer for layer in existing_layers(doc) if layer.Name.casefold() == name.casefold()]
            if len(matches) > 1:
                raise RuntimeError('В сборке несколько слоёв с таким именем.')
            if matches:
                layer = matches[0]
            else:
                layer = layers.Add()
                if not layer:
                    raise RuntimeError('КОМПАС не создал слой.')
                layer.Name = name
                if not layer.Update():
                    raise RuntimeError('КОМПАС не сохранил слой.')
            model = f.cast(part, 'IModelObject1')
            model.LayerNumber = layer.Number
            part.Update()
            if model.LayerNumber != layer.Number:
                raise RuntimeError('КОМПАС не подтвердил слой.')
            applied.append('слой «'+layer.Name+'»')
        except Exception as error:
            errors.append(f'Слой — {error}')
    if settings.get('color_mode') == COLOR_BY_LAYER:
        try:
            color = f.cast(part, 'IColorParam7')
            color.UseColor = USE_COLOR_LAYER
            part.Update()
            if color.UseColor != USE_COLOR_LAYER:
                raise RuntimeError('КОМПАС не подтвердил цвет по слою.')
            applied.append('цвет по слою')
        except Exception as error:
            errors.append(f'Цвет — {error}')
    return applied, errors


def parts(doc):
    collection = f.doc3(doc).TopPart.Parts
    return [f.cast(collection.Item(i), 'IPart7') for i in range(collection.Count)]


def file_key(path):
    return os.path.normcase(os.path.normpath(str(path)))


@dataclass
class Placement:
    settings: dict
    component_name: str = ''
    document: int = 0
    source: str = ''
    before: frozenset = frozenset()
    # Сколько винтов вставлено за раз по выделенным отверстиям.
    count: int = 1

    def capture(self, doc, path):
        self.document = doc.Reference
        self.source = file_key(path)
        self.before = frozenset(part.Reference for part in parts(doc))

    def candidates(self, doc):
        return [part for part in parts(doc) if part.Reference not in self.before
                and part.Valid and file_key(part.FileName) == self.source]

    def apply(self, app, doc, part):
        labels, errors = apply_to_part(app, doc, part, self.settings)
        if self.component_name:
            try:
                # The native command can create an empty local name for an embodiment.
                if not part.Name:
                    prop = f.cast(app, 'IPropertyMng').GetProperty(doc, 5.0)
                    keeper = f.cast(part, 'IPropertyKeeper')
                    if not prop or not keeper.SetPropertyValue(prop, self.component_name, False) or not part.Name:
                        raise RuntimeError('КОМПАС не сохранил наименование винта.')
            except Exception as error:
                errors.append(str(error))
        if errors and not part.Valid:
            # Винт удалили, пока применялись настройки: это не ошибка.
            return [], []
        return labels, errors


def capture(doc, path):
    placement = CURRENT_INSERT.get()
    if placement is not None:
        placement.capture(doc, path)
