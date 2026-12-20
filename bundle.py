from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent


def blocks():
    files = sorted((ROOT / 'src/py').glob('[0-9][0-9]-*.py'))
    if not files or [int(p.name[:2]) for p in files] != list(range(1, len(files)+1)):
        raise ValueError('Проверьте нумерацию блоков src/py')
    return files


def assemble():
    code = b''.join(path.read_bytes().rstrip(b'\r\n') + b'\n\n' for path in blocks())
    compile(code, 'okbsp_desktop.py', 'exec')
    return code


def launch(namespace):
    for path in blocks():
        exec(compile(path.read_bytes(), str(path), 'exec'), namespace)


if __name__ == '__main__':
    source = assemble()
    if len(sys.argv) > 1:
        target = Path(sys.argv[1])
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source)
    print(f'Блоков проверено: {len(blocks())}')
