"""Mouse tracking and feedback for dragging a catalog row to another app."""
import tkinter as tk

import win32api
import win32con
import win32gui


class CatalogDrag:
    def __init__(self, widget, appearance, text, drop, threshold=5):
        self.widget = widget
        self.appearance = appearance
        self.text = text
        self.drop = drop
        self.threshold = threshold
        self.job = None
        self.badge = None
        self.origin = None

    def start(self, item, event):
        self.stop()
        self.origin = item, event.x_root, event.y_root
        self.job = self.widget.after(18, self.track)

    def stop(self):
        if self.job is not None:
            self.widget.after_cancel(self.job)
            self.job = None
        self.origin = None
        self.hide_badge()

    def hide_badge(self):
        if self.badge is not None:
            self.badge.destroy()
            self.badge = None

    def outside(self, point):
        x,y = self.widget.winfo_rootx(),self.widget.winfo_rooty()
        return not (x<=point[0]<x+self.widget.winfo_width() and y<=point[1]<y+self.widget.winfo_height())

    def moved(self, point):
        return self.origin is not None and max(abs(point[0]-self.origin[1]),abs(point[1]-self.origin[2]))>=self.threshold

    def release(self, point):
        origin = self.origin
        outside = self.moved(point) and self.outside(point)
        self.stop()
        if outside:
            self.drop(origin[0], *point)
        return outside

    def show(self, item, point):
        if self.badge is None:
            colors = self.appearance.colors
            badge = self.badge = tk.Toplevel(self.widget)
            badge.withdraw()
            badge.overrideredirect(True)
            badge.attributes('-topmost', True)
            badge.attributes('-disabled', True)
            badge.configure(bg=colors['focus'])
            tk.Label(badge, text=self.text(item), bg=colors['surface'],
                     fg=colors['text'], font=self.appearance.font(10, True),
                     padx=10, pady=5).pack(padx=1, pady=1)
            badge.update_idletasks()
            handle = win32gui.GetAncestor(badge.winfo_id(), win32con.GA_ROOT)
            style = win32gui.GetWindowLong(handle, win32con.GWL_EXSTYLE)
            win32gui.SetWindowLong(handle, win32con.GWL_EXSTYLE,
                                   style | win32con.WS_EX_NOACTIVATE | win32con.WS_EX_TRANSPARENT)
            badge.deiconify()
            self.handle = handle
        win32gui.SetWindowPos(self.handle, win32con.HWND_TOPMOST, point[0]+15, point[1]+16,
                              0, 0, win32con.SWP_NOSIZE | win32con.SWP_NOACTIVATE)

    def track(self):
        self.job = None
        if self.origin is None:
            return
        if win32api.GetAsyncKeyState(win32con.VK_ESCAPE) & 0x8000:
            self.stop()
            return
        point = win32gui.GetCursorPos()
        primary = win32con.VK_RBUTTON if win32api.GetSystemMetrics(23) else win32con.VK_LBUTTON
        if not win32api.GetAsyncKeyState(primary) & 0x8000:
            # The pointer can leave Tk's capture before it delivers ButtonRelease.
            if self.outside(point):
                self.release(point)
            else:
                self.hide_badge()
            return
        self.motion(point)
        self.job = self.widget.after(18, self.track)

    def motion(self, point):
        if self.moved(point):
            self.show(self.origin[0], point)
        else:
            self.hide_badge()
