import tkinter as tk
from tkinter import messagebox, ttk
import ctypes
import local_settings
local_settings.start()
import library as lib
import notes
from appearance import Appearance

def main():
    try: ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception: pass
    w=tk.Tk()
    local_settings.apply_icon(w)
    w.title('Актуализация библиотеки ОКБСП')
    appearance=Appearance(w,local_settings.local_file('Тема.json'))
    appearance.paint(w,bg='surface')
    w.bind('<Map>',lambda event:appearance.apply_title_bar() if event.widget is w else None)
    w.resizable(False,False)
    w.protocol('WM_DELETE_WINDOW',lambda:None)
    label=ttk.Label(w,text='Проверяю папку «Модели»…',width=52,anchor='w',padding=18)
    label.pack()
    bar=ttk.Progressbar(w,mode='indeterminate')
    bar.pack(fill='x',padx=18,pady=(0,18))
    def progress(text):
        label.configure(text=text)
        bar.step()
        w.update()
    def update():
        try:
            data=lib.scan(progress)
            try:
                notes.sync(data)
            except Exception as exc:
                data['warnings'].append('Не удалось дополнить таблицу подсказок. '+str(exc))
            records=data['files'].values()
            count=sum(len(r['rows']) for r in records)
            base=sum(len(r['lengthsMm']) for family in lib.f.FAMILIES.values() for r in family['files'])
            msg=(f'Встроенные винты  ·  {base} типоразмеров\n'
                 f'Добавленных файлов в базе  ·  {len(records)}\n'
                 f'Позиций в этих файлах  ·  {count}\n\n'
                 'Открытый клиент обновит дерево автоматически.')
            warnings=data['warnings']
            if warnings:
                msg+='\n\n'+'\n'.join(warnings[:5])
                if len(warnings)>5:msg+=f'\nЕщё сообщений — {len(warnings)-5}'
            (messagebox.showwarning if warnings else messagebox.showinfo)('Библиотека обновлена',msg,parent=w)
        except Exception as exc:
            messagebox.showerror('Не удалось обновить библиотеку',str(exc),parent=w)
        finally:
            w.destroy()
    w.after(120,update)
    w.mainloop()

if __name__=='__main__':main()
