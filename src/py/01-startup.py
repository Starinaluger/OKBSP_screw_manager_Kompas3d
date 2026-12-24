import tkinter as tk
from tkinter import messagebox, ttk
from tkinter.font import Font
import local_settings
local_settings.start()
from fasteners import *
import ctypes
import subprocess
import library as lib
import notes
from appearance import Appearance, THEME_NAMES, PROJECT_THEMES
from tree_preferences import TreePreferences
from popup import PopupMenu
import export_excel
import personal
import materials
import folder_placement
import component_names
import personal_dialog
import hardware_preview
import screw_preview
import viewport
from tkinter import filedialog, simpledialog
import threading
import time
import json
import re
import part_views
import part_view_canvas
import settings_dialog
from dimension_layout import diameter_leader, diameter_span, centerlines
try: ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception: pass
navy='text'
blue='accent'
pale='note'
gray='muted'
bg='window'
w=tk.Tk()
local_settings.apply_icon(w)
local_settings.watch_dialogs(w)
w.title('База крепежа ОКБСП')
appearance=Appearance(w,local_settings.local_file('Тема.json'))
colors=appearance.colors
appearance.paint(w,bg=bg)
w.bind('<Map>',lambda event:appearance.apply_title_bar() if event.widget is w else None)
w.resizable(True,True)
resume={}
if '--restore-scale' in sys.argv:
    token=sys.argv[-1]
    if re.fullmatch('[a-f0-9]{32}',token):
        resume_file=local_settings.PROFILE/('zoom-'+token+'.json')
        resume=local_settings.read(resume_file,{})
        resume_file.unlink(missing_ok=True)
display=next((m for m in local_settings.monitors(w) if m['Device']==resume.get('display')),None) or local_settings.current_monitor(w,True)
w.launch_work=display['Work']
screen_width=w.launch_work[2]-w.launch_work[0]
screen_height=w.launch_work[3]-w.launch_work[1]
scale=local_settings.interface_scale(display,w.winfo_fpixels('1i'),local_settings.read(local_settings.PREFERENCES,{}).get('displayScale',{}))
def px(n):return round(n*scale)
def font(n,b=False,role='ui'):return appearance.font(-px(n),b,role)
inset=px(16)
from gallery import round_controls, FolderGallery
round_tab=round_controls(w,px)
from manager_ui import Kit
kit=Kit(w,appearance,px)
