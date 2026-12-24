"""Обновление карты исходников клиента."""
import ast
from bundle import ROOT, blocks

lines = [
    '# Менеджер крепежа и материалов ОКБСП', '',
    'Точки входа — ' + chr(96) + 'client.pyw' + chr(96) + ' и ' + chr(96) + 'okbsp_desktop.py' + chr(96) + '. Оба запускают одни и те же блоки по порядку номеров в общем пространстве имён.',
    '', 'Проверка — `python bundle.py`. Сборка — `python -m PyInstaller OKBSP.spec` (прежнее окно) или `OKBSP-HTML.spec` (окно на HTML). Обновление карты — `python codemap.py`.',
    '', '## Блоки клиента', ''
]
for path in blocks():
    code = ast.parse(path.read_bytes())
    relative = path.relative_to(ROOT).as_posix()
    lines.append(f'### [{path.stem}]({relative})')
    lines.append('')
    for node in code.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            lines.append(f'- [{node.name}]({relative}#L{node.lineno})')
    lines.append('')
lines.extend(['## Сопутствующие модули', ''])
for path in sorted(ROOT.glob('*.py')):
    if path.stem in ('bundle','codemap','okbsp_desktop'):
        continue
    lines.append(f'- [{path.name}]({path.name})')
lines.extend(['', '## Окно на HTML', '', 'Точка входа — `web/web_app.py` (`run-html.cmd`). Что перенесено — [ПЕРЕНОС.md](web/ПЕРЕНОС.md).', ''])
for path in [*sorted((ROOT / 'web').glob('*.py')), *sorted((ROOT / 'web' / 'page').glob('*.*'))]:
    relative = path.relative_to(ROOT).as_posix()
    text = path.read_text(encoding='utf-8')
    about = (ast.get_docstring(ast.parse(text)) or '').split('\n')[0] if path.suffix == '.py' else ''
    if path.suffix == '.js' and '/*' in text:
        about = text.split('/*', 1)[1].split('*/')[0].split('\n')[0].strip(' -')
    lines.append(f'- [{path.name}]({relative})' + (f' — {about}' if about else ''))
(ROOT / 'CODEMAP.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
