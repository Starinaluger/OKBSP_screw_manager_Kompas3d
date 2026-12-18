"""Экспорт крепежа из активной сборки и её подсборок."""
from collections import Counter
from pathlib import Path
from math import ceil
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZIP_DEFLATED
import os, re, uuid
import fasteners as f

FASTENER = re.compile(r'\b(винт|болт|гайка|шайба|штифт|шпилька|шуруп|закл[её]пка|гровер)\b', re.I)
STANDARD = re.compile(
    r'\b(ГОСТ(?:\s*Р(?=\s|ИСО|ISO|\d))?(?:\s*(?:ИСО|ISO|EN|МЭК))?|DIN(?:\s*EN)?(?:\s*ISO)?|ISO|ИСО|EN)\s*(\d+(?:[.-]\d+)*)', re.I
)
SIZE = re.compile(r'\b[МM]\s*(\d+(?:[,.]\d+)?)(?:\s*[xх×]\s*(\d+(?:[,.]\d+)?))?', re.I)

def sort_key(name, marking, path):
    standard = STANDARD.search(name) or STANDARD.search(marking)
    if not standard:
        standard = STANDARD.search(Path(path).stem.replace('_',' '))
    category, prefix, number = 5, '', ()
    if standard:
        prefix = ' '.join(standard[1].upper().replace('ИСО','ISO').split())
        category = 2 if prefix.startswith('ГОСТ Р') else 1 if prefix.startswith('ГОСТ') else 0
        number = tuple(int(value) for value in re.split(r'[.-]',standard[2]))
    part = FASTENER.search(name)
    size = SIZE.search(name) or SIZE.search(marking)
    dimensions = tuple(float(value.replace(',','.')) for value in size.groups() if value) if size else ()
    natural = tuple(int(word) if i%2 else word for i,word in enumerate(re.split(r'(\d+)',name.casefold())))
    return category, part[1].casefold() if part else '', prefix, number, dimensions, natural

def display_rows(rows):
    counts = Counter()
    labels = {}
    for name, marking, material, qty, path in rows:
        name = ' '.join((name or Path(path).stem or marking).split())
        marking = ' '.join(marking.split())
        if marking and marking.casefold() not in name.casefold() and not STANDARD.search(name):
            name = f'{name} {marking}'
        normalized = re.sub(r'\b[мm]\s*(?=\d)','м',name.casefold())
        standard = sort_key(name,marking,path)[:4]
        key = (normalized, material.strip(), standard)
        counts[key] += qty
        labels.setdefault(key,(name,marking,path))
    repeated = Counter(key[0] for key in counts)
    result = []
    for key,qty in counts.items():
        name,marking,path = labels[key]
        caption = f'{name} · {key[1]}' if repeated[key[0]]>1 and key[1] else name
        result.append((sort_key(name,marking,path),caption,qty))
    return [(name,qty) for _,name,qty in sorted(result)]

def collect(doc):
    f.require(doc and doc.DocumentType == 5, 'Сделайте сборку активной в КОМПАСе.')
    counts = Counter()
    def walk(parts):
        for i in range(parts.Count):
            part = f.cast(parts.Part(i), 'IPart7')
            name, marking, path = part.Name or '', part.Marking or '', part.FileName or ''
            if FASTENER.search(' '.join((name, marking, Path(path).stem))):
                counts[(name, marking, part.Material or '', path)] += 1
            elif not part.Detail:
                walk(part.Parts)
    walk(f.doc3(doc).TopPart.Parts)
    return sorted(((name, marking, material, qty, path) for (name,marking,material,path),qty in counts.items()), key=lambda r:(r[0].casefold(),r[1],r[4]))

MAIN = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
DOC_REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PKG_REL = 'http://schemas.openxmlformats.org/package/2006/relationships'
TYPES = 'http://schemas.openxmlformats.org/package/2006/content-types'
XML = '<?xml version="1.0" encoding="UTF-8"?>'

def relationships(*entries):
    parts = ''.join(f'<Relationship Id="rId{i}" Type="{DOC_REL}/{kind}" Target="{target}"/>'
                    for i,(kind,target) in enumerate(entries,1))
    return f'{XML}<Relationships xmlns="{PKG_REL}">{parts}</Relationships>'

def sheet_cell(ref,value,style):
    if isinstance(value,int):
        return f'<c r="{ref}" s="{style}"><v>{value}</v></c>'
    safe = escape(re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]','',value))
    return f'<c r="{ref}" s="{style}" t="inlineStr"><is><t xml:space="preserve">{safe}</t></is></c>'

def sheet_row(n,height,name,qty,left=0,right=0):
    return (f'<row r="{n}" ht="{height}" customHeight="1">'
            +sheet_cell(f'A{n}',name,left)+sheet_cell(f'B{n}',qty,right)+'</row>')

def save_xlsx(path, assembly, rows):
    positions = display_rows(rows)
    if not positions:
        raise ValueError('Крепёж в сборке не найден.')
    assembly_name = re.sub(r'\.a3d$','',Path(assembly).name,flags=re.I)
    title_height = max(22, 16*ceil(len(assembly_name)/87)+4)
    cells = [f'<row r="1" ht="{title_height}" customHeight="1">'+sheet_cell('A1',assembly_name,1)+'</row>',
             sheet_row(3,21,'Наименование','Кол-во',2,2)]
    cells.extend(sheet_row(n,max(19,15*ceil(len(name)/86)),name,qty,3,4)
                 for n,(name,qty) in enumerate(positions,4))
    ref = f'A3:B{3+len(positions)}'
    sheet = (f'{XML}<worksheet xmlns="{MAIN}" xmlns:r="{DOC_REL}">'
             '<sheetViews><sheetView workbookViewId="0" showGridLines="1">'
             '<pane ySplit="3" topLeftCell="A4" activePane="bottomLeft" state="frozen"/>'
             '<selection pane="bottomLeft" activeCell="A4" sqref="A4"/>'
             '</sheetView></sheetViews><cols><col min="1" max="1" width="93" customWidth="1"/>'
             '<col min="2" max="2" width="14" customWidth="1"/></cols>'
             '<sheetData>'+''.join(cells)+'</sheetData>'
             '<tableParts count="1"><tablePart r:id="rId1"/></tableParts></worksheet>')
    table = (f'{XML}<table xmlns="{MAIN}" id="1" name="Fasteners" displayName="Fasteners" ref="{ref}" totalsRowShown="0">'
             f'<autoFilter ref="{ref}"/><tableColumns count="2">'
             '<tableColumn id="1" name="Наименование"/><tableColumn id="2" name="Кол-во"/>'
             '</tableColumns><tableStyleInfo name="TableStyleLight15" showFirstColumn="0" '
             'showLastColumn="0" showRowStripes="1" showColumnStripes="0"/></table>')
    styles = f'''{XML}<styleSheet xmlns="{MAIN}">
      <fonts count="3">
        <font><i/><sz val="12"/><color rgb="FF323C3B"/><name val="GOST Common"/></font>
        <font><i/><sz val="14"/><color rgb="FF344B45"/><name val="GOST Common"/></font>
        <font><i/><sz val="12"/><color rgb="FF334946"/><name val="GOST Common"/></font>
      </fonts>
      <fills count="3"><fill><patternFill patternType="none"/></fill>
        <fill><patternFill patternType="gray125"/></fill>
        <fill><patternFill patternType="solid"><fgColor rgb="FFDDEBE5"/><bgColor indexed="64"/></patternFill></fill></fills>
      <borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>
      <cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
      <cellXfs count="5">
        <xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
        <xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1" applyAlignment="1"><alignment horizontal="left" vertical="center" wrapText="1"/></xf>
        <xf numFmtId="0" fontId="2" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1" applyAlignment="1"><alignment vertical="center" indent="1"/></xf>
        <xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>
        <xf numFmtId="1" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyAlignment="1"><alignment horizontal="right" vertical="center" indent="1"/></xf>
      </cellXfs>
      <cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
    </styleSheet>'''
    parts = {'/xl/workbook.xml':'spreadsheetml.sheet.main', '/xl/worksheets/sheet1.xml':'spreadsheetml.worksheet',
             '/xl/styles.xml':'spreadsheetml.styles', '/xl/tables/table1.xml':'spreadsheetml.table'}
    overrides = ''.join(f'<Override PartName="{part}" ContentType="application/vnd.openxmlformats-officedocument.{kind}+xml"/>'
                        for part,kind in parts.items())
    content_types = (f'{XML}<Types xmlns="{TYPES}"><Default Extension="rels" '
                     'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                     '<Default Extension="xml" ContentType="application/xml"/>'+overrides+'</Types>')
    workbook = (f'{XML}<workbook xmlns="{MAIN}" xmlns:r="{DOC_REL}">'
                '<sheets><sheet name="Крепёж" sheetId="1" r:id="rId1"/></sheets></workbook>')
    temp = Path(path).with_name('.export-'+uuid.uuid4().hex+'.xlsx')
    try:
        with ZipFile(temp,'w',ZIP_DEFLATED) as z:
            z.writestr('[Content_Types].xml',content_types)
            z.writestr('_rels/.rels',relationships(('officeDocument','xl/workbook.xml')))
            z.writestr('xl/workbook.xml',workbook)
            z.writestr('xl/_rels/workbook.xml.rels',relationships(('worksheet','worksheets/sheet1.xml'),('styles','styles.xml')))
            z.writestr('xl/worksheets/sheet1.xml',sheet)
            z.writestr('xl/worksheets/_rels/sheet1.xml.rels',relationships(('table','../tables/table1.xml')))
            z.writestr('xl/tables/table1.xml',table)
            z.writestr('xl/styles.xml',styles)
        os.replace(temp,path)
    finally:
        temp.unlink(missing_ok=True)
    return len(positions)
