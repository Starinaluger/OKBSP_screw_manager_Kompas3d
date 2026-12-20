import ctypes
from ctypes import wintypes
from pathlib import Path

import win32con
import win32gui

WM_DROPFILES = 0x0233


def enable(window, consume):
    user = ctypes.windll.user32
    shell = ctypes.windll.shell32
    user.GetParent.argtypes = [wintypes.HWND]
    user.GetParent.restype = wintypes.HWND
    hwnd = user.GetParent(window.winfo_id()) or window.winfo_id()
    shell.DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]
    shell.DragQueryFileW.argtypes = [wintypes.HANDLE, wintypes.UINT, wintypes.LPWSTR, wintypes.UINT]
    shell.DragQueryFileW.restype = wintypes.UINT
    shell.DragFinish.argtypes = [wintypes.HANDLE]
    queue = []

    def receive(handle, message, wp, lp):
        try:
            count = shell.DragQueryFileW(wp, 0xFFFFFFFF, None, 0)
            for index in range(count):
                length = shell.DragQueryFileW(wp, index, None, 0)
                buffer = ctypes.create_unicode_buffer(length + 1)
                if shell.DragQueryFileW(wp, index, buffer, length + 1):
                    queue.append(Path(buffer.value))
        finally:
            shell.DragFinish(wp)
        return 0

    def poll():
        if queue:
            paths, queue[:] = queue[:], []
            consume(paths)
        if window.winfo_exists():
            window.after(100, poll)

    # Словарь, а не функция: остальные сообщения окна pywin32 передаёт дальше без вызова Python.
    # Иначе сообщение, пришедшее во время обращения к КОМПАСу, стирает текущую ошибку Python.
    window.file_drop_messages = {WM_DROPFILES: receive}
    win32gui.SetWindowLong(hwnd, win32con.GWL_WNDPROC, window.file_drop_messages)
    shell.DragAcceptFiles(hwnd, True)
    window.after(100, poll)
