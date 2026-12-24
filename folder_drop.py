"""Папка Проводника или рабочий стол под курсором при перетаскивании позиции каталога."""
import os
from pathlib import Path

import pythoncom
import kompas_link   # раньше win32com.client: задаёт папку его кэша
import win32com.client
import win32gui
from win32com.shell import shell, shellcon

DESKTOP_CLASSES = ('Progman', 'WorkerW')


def desktop():
    return Path(shell.SHGetFolderPath(0, shellcon.CSIDL_DESKTOPDIRECTORY, None, 0))


def explorer_tabs(root):
    """Вкладки окна Проводника: (окно вкладки, путь папки)."""
    tabs = []
    for window in win32com.client.Dispatch('Shell.Application').Windows():
        try:
            if int(window.HWND) != root:
                continue
            path = window.Document.Folder.Self.Path
            provider = window._oleobj_.QueryInterface(pythoncom.IID_IServiceProvider)
            browser = provider.QueryService(shell.SID_STopLevelBrowser, shell.IID_IShellBrowser)
            tabs.append((int(browser.GetWindow()), path))
        except Exception:
            # Окна Internet Explorer и закрывающиеся вкладки пропускаем.
            continue
    return tabs


def folder_at(point):
    """Папка под курсором. None — под курсором не Проводник и не рабочий стол."""
    hit = win32gui.WindowFromPoint(point)
    if not hit:
        return None
    root = win32gui.GetAncestor(hit, 2)
    kind = win32gui.GetClassName(root)
    if kind in DESKTOP_CLASSES:
        return desktop()
    if kind != 'CabinetWClass':
        return None
    tabs = explorer_tabs(root)
    # В Windows 11 у всех вкладок одно окно: берём вкладку под курсором, иначе видимую.
    chosen = next((path for tab, path in tabs if tab == hit or win32gui.IsChild(tab, hit)), None)
    if chosen is None:
        chosen = next((path for tab, path in tabs if win32gui.IsWindowVisible(tab)), None)
    if chosen is None and len(tabs) == 1:
        chosen = tabs[0][1]
    if not chosen or not os.path.isdir(chosen):
        raise RuntimeError('Эта папка Проводника не на диске. Откройте обычную папку и перетащите позицию снова.')
    return Path(chosen)
