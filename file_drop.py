import ctypes
from ctypes import wintypes
from pathlib import Path

WM_DROPFILES = 0x0233
WM_NCDESTROY = 0x0082


def enable(window, consume):
    user = ctypes.windll.user32
    shell = ctypes.windll.shell32
    controls = ctypes.windll.comctl32
    user.GetParent.argtypes = [wintypes.HWND]
    user.GetParent.restype = wintypes.HWND
    hwnd = user.GetParent(window.winfo_id()) or window.winfo_id()
    shell.DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]
    shell.DragQueryFileW.argtypes = [wintypes.HANDLE, wintypes.UINT, wintypes.LPWSTR, wintypes.UINT]
    shell.DragQueryFileW.restype = wintypes.UINT
    shell.DragFinish.argtypes = [wintypes.HANDLE]
    word = ctypes.c_size_t
    signed_word = ctypes.c_ssize_t
    subclass = ctypes.WINFUNCTYPE(signed_word, wintypes.HWND, wintypes.UINT, word, signed_word, word, word)
    controls.SetWindowSubclass.argtypes = [wintypes.HWND, subclass, word, word]
    controls.RemoveWindowSubclass.argtypes = [wintypes.HWND, subclass, word]
    controls.DefSubclassProc.argtypes = [wintypes.HWND, wintypes.UINT, word, signed_word]
    controls.DefSubclassProc.restype = signed_word
    queue = []

    @subclass
    def receive(handle, message, wp, lp, ident, data):
        if message == WM_DROPFILES:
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
        if message == WM_NCDESTROY:
            controls.RemoveWindowSubclass(handle, receive, ident)
        return controls.DefSubclassProc(handle, message, wp, lp)

    def poll():
        if queue:
            paths, queue[:] = queue[:], []
            consume(paths)
        if window.winfo_exists():
            window.after(100, poll)

    if controls.SetWindowSubclass(hwnd, receive, 1, 0):
        window.file_drop_callback = receive
        shell.DragAcceptFiles(hwnd, True)
        window.after(100, poll)
