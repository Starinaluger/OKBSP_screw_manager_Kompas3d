"""Перетаскивание материала в «Менеджер проекта ОКБСП».

Менеджер слушает 127.0.0.1:49288. Пока материал тащат вне нашего окна, ему шлётся
stage="hover" с экранными координатами в физических пикселях, при отпускании — "drop",
при отмене или возврате в своё окно — "leave". Запросы идут в отдельном потоке.
Если менеджер не запущен, перетаскивание работает как раньше (в КОМПАС).
"""
import ctypes
import ctypes.wintypes
import json
import queue
import threading
import time
import urllib.error
import urllib.request

ADDRESS = 'http://127.0.0.1:49288'
URL = ADDRESS + '/dropMaterial113'
HEADERS = {'Origin': ADDRESS, 'X-Manager': '1', 'Content-Type': 'application/json'}
TIMEOUT = 1.0
HOVER_PERIOD = 0.09
# Локальный адрес не должен уходить через прокси из настроек Windows.
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def physical_cursor():
    """Курсор в физических пикселях: так считает менеджер при любом масштабе мониторов."""
    point = ctypes.wintypes.POINT()
    if ctypes.windll.user32.GetPhysicalCursorPos(ctypes.byref(point)):
        return point.x, point.y
    return None


def post(stage, point, material):
    """Ответ менеджера: dict. None — менеджер не запущен или не ответил."""
    body = {'stage': stage, 'material': material}
    if point is not None:
        body['x'], body['y'] = point
    request = urllib.request.Request(URL, json.dumps(body, ensure_ascii=False).encode('utf-8'),
                                     HEADERS, method='POST')
    try:
        with OPENER.open(request, timeout=TIMEOUT) as response:
            return json.loads(response.read().decode('utf-8'))
    except urllib.error.HTTPError as error:
        try:
            text = error.read().decode('utf-8', 'replace').strip()
        except Exception:
            text = ''
        return {'over': True, 'ok': False, 'text': text or f'Менеджер проекта отклонил материал ({error.code}).'}
    except Exception:
        return None


class ManagerLink:
    """Связь перетаскивания материала с менеджером проекта.

    material(key) — описание материала для менеджера.
    hint(text, ok) — подсказка на значке у курсора (ok: True, False или None — обычный вид).
    notify(text, ok) — итог сброса для строки сообщений.
    """

    def __init__(self, widget, material, hint, notify):
        self.widget = widget
        self.material = material
        self.hint = hint
        self.notify = notify
        self.results = queue.Queue()
        self.polling = False
        self.reset()

    def reset(self):
        self.active = False
        self.busy = False
        self.sent = 0.0
        self.over = None  # None — ответа ещё не было
        self.cursor = None
        self.generation = getattr(self, 'generation', 0) + 1

    def send(self, stage, item, point, kind, extra=None):
        material = self.material(item) if item is not None else None
        generation = self.generation

        def work():
            self.results.put((kind, generation, post(stage, point, material), extra))
        threading.Thread(target=work, daemon=True).start()
        if not self.polling:
            self.polling = True
            self.widget.after(30, self.poll)

    def poll(self):
        while True:
            try:
                kind, generation, answer, extra = self.results.get_nowait()
            except queue.Empty:
                break
            self.receive(kind, generation, answer, extra)
        if self.busy or self.pending_drop or not self.results.empty():
            self.widget.after(30, self.poll)
        else:
            self.polling = False

    pending_drop = False

    def receive(self, kind, generation, answer, extra):
        if kind == 'hover':
            self.busy = False
            if generation != self.generation or not self.active:
                return
            self.over = bool(answer and answer.get('over'))
            if self.over:
                ok = bool(answer.get('ok', True))
                self.cursor = 'plus' if ok else 'no'
                self.hint(answer.get('text') or '', ok)
            else:
                self.cursor = None
                self.hint(None, None)
            # Пока кнопка зажата, Tk держит мышь, и курсор задаёт виджет, с которого тянут.
            self.widget.configure(cursor=self.cursor or 'fleur')
        elif kind == 'drop':
            self.pending_drop = False
            fallback = extra
            if answer and answer.get('over'):
                self.notify(answer.get('text') or ('Материал передан в менеджер проекта.'
                                                   if answer.get('ok') else 'Менеджер проекта не принял материал.'),
                            bool(answer.get('ok')))
            else:
                fallback()

    def hover(self, item):
        """Курсор вне нашего окна. Не чаще раза в HOVER_PERIOD."""
        now = time.monotonic()
        self.active = True
        if self.busy or now - self.sent < HOVER_PERIOD:
            return
        point = physical_cursor()
        if point is None:
            return
        self.busy = True
        self.sent = now
        self.send('hover', item, point, 'hover')

    def leave(self):
        if self.active:
            self.send('leave', None, None, 'leave')
            self.widget.configure(cursor='')
        self.reset()
        self.hint(None, None)

    def drop(self, item, fallback):
        """Отпустили вне нашего окна. fallback() — обычный сброс, если курсор не над менеджером."""
        was_active, over = self.active, self.over
        self.reset()
        if not was_active or over is False:
            if was_active:
                self.send('leave', None, None, 'leave')
            fallback()
            return
        self.pending_drop = True
        self.send('drop', item, physical_cursor(), 'drop', fallback)
