"""Окно, когда базы крепежа нет: сказать об этом и дать выбрать папку."""
from pathlib import Path

import local_settings
from web_host import Host, recent


def problem():
    """Пустая строка, если база на месте."""
    chosen=local_settings.selected_root()
    try:
        local_settings.root()
        return ''
    except (ValueError,OSError):pass
    if not chosen:return 'Папка базы ещё не выбрана.'
    return 'Папка базы недоступна.' if not Path(chosen).is_dir() else 'В этой папке нет базы крепежа: не найден каталог или папка «Модели».'


class Offline(Host):
    page='offline.html'

    def __init__(self):
        super().__init__()
        self.direct={'/start':self.start,'/retry':self.retry,'/settings/browse':self.browse,'/settings/library':self.choose}

    def paths(self):
        return self.direct

    def answer(self,path,data):
        return self.direct[path](data)

    @staticmethod
    def ready(path):
        try:return bool(local_settings.library_root(path))
        except (ValueError,OSError):return False

    def start(self,_):
        chosen=local_settings.selected_root()
        return dict(self.look(),problem=problem(),library=chosen,
                    recent=[path for path in recent() if path.casefold()!=chosen.casefold() and self.ready(path)])

    def retry(self,_):
        text=problem()
        if text:return {'problem':text}
        self.restart({})
        return {'opened':True}

    def choose(self,data):
        if not data['path'].strip():raise ValueError('Укажите папку базы.')
        self.restart({'library':str(local_settings.library_root(data['path'].strip()))})
        return {'opened':True}
