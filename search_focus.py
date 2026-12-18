"""Keyboard focus for search fields on Windows."""
import tkinter as tk


def focus_search(entry, select=False):
    if not entry.winfo_ismapped():
        return 'break'
    grab = entry.grab_current()
    if grab is not None and grab.winfo_toplevel() != entry.winfo_toplevel():
        return 'break'
    entry.focus_force()
    if select:
        entry.selection_range(0, 'end')
    return 'break'


def wire_search(entry, *overlays):
    def click_field(event):
        focus_search(entry)
        # Keep Tk's usual caret positioning and mouse selection.
    entry.bind('<ButtonPress-1>', click_field, add='+')
    for overlay in overlays:
        overlay.bind('<ButtonPress-1>', lambda event: focus_search(entry))
    entry.winfo_toplevel().bind_class(
        str(entry), '<Control-f>', lambda event: focus_search(entry, select=True))


def focus_search_after_show(entry):
    def activate():
        try:
            if entry.winfo_exists():
                focus_search(entry)
        except tk.TclError:
            pass
    entry.after_idle(activate)
