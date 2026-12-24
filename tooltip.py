"""Подсказки у значков без подписи."""
import time
import tkinter as tk

DELAY=450
# Соседний значок показывает подсказку сразу, если предыдущая только что закрылась.
CHAIN=.5


class Tooltip:
    closed=0.

    def __init__(self,widget,appearance,text):
        """text — строка или функция, которая возвращает строку в момент показа."""
        self.widget=widget
        self.appearance=appearance
        self.text=text
        self.job=None
        self.window=None
        widget.bind('<Enter>',self.enter,add='+')
        for event in ('<Leave>','<ButtonPress>','<Unmap>','<Destroy>'):
            widget.bind(event,self.hide,add='+')

    def enter(self,event=None):
        self.cancel()
        self.job=self.widget.after(1 if time.monotonic()-Tooltip.closed<CHAIN else DELAY,self.show)

    def cancel(self):
        if self.job is not None:
            self.widget.after_cancel(self.job)
            self.job=None

    def hide(self,event=None):
        self.cancel()
        if self.window is not None:
            self.window.destroy()
            self.window=None
            Tooltip.closed=time.monotonic()

    def show(self):
        self.job=None
        if self.window is not None or not self.widget.winfo_viewable():return
        colors=self.appearance.colors
        window=self.window=tk.Toplevel(self.widget)
        window.withdraw()
        window.overrideredirect(True)
        window.attributes('-topmost',True)
        # Подсказка не перехватывает щелчки.
        window.attributes('-disabled',True)
        window.configure(bg=colors['line'])
        tk.Label(window,text=self.text() if callable(self.text) else self.text,bg=colors['subtle'],fg=colors['text'],
                 font=self.appearance.font(9),padx=8,pady=4,justify='left').pack(padx=1,pady=1)
        window.update_idletasks()
        import local_settings
        left,top,right,bottom=local_settings.current_monitor(self.widget)['Work']
        width,height=window.winfo_reqwidth(),window.winfo_reqheight()
        x=self.widget.winfo_rootx()+(self.widget.winfo_width()-width)//2
        y=self.widget.winfo_rooty()+self.widget.winfo_height()+6
        if y+height>bottom:y=self.widget.winfo_rooty()-height-6
        window.geometry(f'+{max(left,min(x,right-width))}+{max(top,y)}')
        window.deiconify()
