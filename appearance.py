"""Client palettes, Windows integration and theme persistence."""
import ctypes
import weakref
import re
from pathlib import Path
from tkinter import PhotoImage, TclError, ttk
from tkinter.font import Font, families
import local_settings

PALETTES = {
    'light': {
        'window':'#f2f2f3', 'surface':'#fafafb', 'header':'#f2f2f3', 'line':'#dcdce0',
        'text':'#22242a', 'muted':'#535963', 'subtle':'#ededf0', 'hover':'#e5e6ea',
        'accent':'#087b70', 'accent_hover':'#06685e', 'on_accent':'#ffffff',
        'selected':'#daf0eb', 'selected_text':'#075c52', 'note':'#eef7f5',
        'focus':'#12887b', 'error':'#9e3627', 'disabled':'#647581', 'scroll':'#b8c5cc',
        'drawing':'#edf3f7', 'edge':'#243b4b', 'dim':'#076c62', 'axis':'#6a8597',
        'rim':'#bacbd6', 'face':'#dce7ee', 'head':'#b9ccd8', 'shaft':'#d7e5ed', 'socket':'#2d4556',
    },
    'dark': {
        'window':'#181819', 'surface':'#212122', 'header':'#181819', 'line':'#363638',
        'text':'#f0f0f1', 'muted':'#b8b8bf', 'subtle':'#2a2a2d', 'hover':'#343438',
        'accent':'#79cbbd', 'accent_hover':'#96d9ce', 'on_accent':'#172925',
        'selected':'#2e4541', 'selected_text':'#a7e1d7', 'note':'#292e2d',
        'focus':'#83cfc3', 'error':'#ffb39e', 'disabled':'#a6a6a6', 'scroll':'#606060',
        'drawing':'#292929', 'edge':'#cbd2d7', 'dim':'#91d8cc', 'axis':'#a2aab0',
        'rim':'#6d7981', 'face':'#4e5960', 'head':'#64717a', 'shaft':'#4a555d', 'socket':'#181b1e',
    },
}

PALETTES['dark_slate'] = dict(PALETTES['dark'],
    window='#1c2024',surface='#252a2f',header='#23282d',line='#3a444c',
    text='#edf3f5',muted='#afbdc5',subtle='#30383e',hover='#3a464d',
    accent='#70d6c3',accent_hover='#93e3d3',on_accent='#132d28',
    selected='#254a45',selected_text='#a0e9da',note='#273b3a',
    focus='#7cd6c7',error='#ffb39e',disabled='#a7b3bb',scroll='#5b6b75',
    drawing='#20282e',edge='#c3d6e1',dim='#83dfcf',axis='#90a8b7',
    rim='#647b8a',face='#4b626f',head='#607989',shaft='#465e6c',socket='#151f26')
PALETTES['dark_blue'] = dict(PALETTES['dark_slate'],
    window='#161c26',surface='#202938',header='#1a2331',line='#3c495e',
    subtle='#2c384b',hover='#3c4a60',drawing='#192333',note='#263748',
    accent='#a1c8ff',accent_hover='#c1dcff',on_accent='#162940',
    selected='#30496a',selected_text='#d4e7ff',focus='#a1c8ff',dim='#acccfd')
PALETTES['light_sand'] = dict(PALETTES['light'],
    window='#eeeae3',surface='#fffdf8',header='#f7f3eb',line='#ded4c5',
    subtle='#f4eee4',hover='#e9dfd0',text='#342b21',muted='#685c4d',
    accent='#89592e',accent_hover='#714721',selected='#f1e0c8',
    selected_text='#654019',note='#faf0df',focus='#9a6431',
    drawing='#f5efe5',dim='#79512b',scroll='#bfb2a0')
PALETTES['light_blue'] = dict(PALETTES['light'],
    window='#e9eff8',surface='#fbfdff',header='#f3f7fd',line='#cad8ea',
    subtle='#edf3fb',hover='#dbe8f9',text='#172f48',muted='#47617c',
    accent='#285c96',accent_hover='#204b7d',selected='#dceaff',
    selected_text='#234f80',note='#edf5ff',focus='#3c76b2',
    drawing='#e9f2fe',dim='#235c93')
PALETTES['light_steel']=dict(PALETTES['light_blue'],
    window='#bfcbd5',header='#ccd6df',surface='#e0e7ed',subtle='#cdd9e2',line='#a2b3c2',
    hover='#bccfdf',muted='#384e62',selected='#a9c8e5',selected_text='#143854',
    note='#c6d9e8',drawing='#d4dee6',scroll='#8298ab',dim='#174f79',disabled='#495e70')
PALETTES['light_linen']=dict(PALETTES['light_sand'],
    window='#c6beb2',header='#d4cdc2',surface='#e9e3da',subtle='#dad2c5',line='#b4a896',
    hover='#cfc3b1',muted='#584a3d',selected='#e4c59f',selected_text='#512e14',
    note='#e1d4be',drawing='#dcd6cb',scroll='#9e8c78',dim='#653e1c',disabled='#685746')
PALETTES['light_sage']=dict(PALETTES['light'],
    window='#b7c8c0',header='#c5d5ce',surface='#dce7e1',subtle='#cbdad2',line='#96afa4',
    hover='#b9cec3',muted='#38574d',selected='#a4cebc',selected_text='#113f33',
    note='#bfd8cd',drawing='#d2dfd9',scroll='#729889',dim='#145447',disabled='#4c665c',
    accent='#206953',accent_hover='#175441')
PALETTES['dark_titan']=dict(PALETTES['dark_slate'],
    window='#30363b',surface='#40484e',header='#373f45',subtle='#505a61',line='#66727a',
    hover='#5b676e',muted='#d6dfe4',selected='#2d5a56',selected_text='#c0fff3',
    note='#384e50',drawing='#343e45',scroll='#8798a1',disabled='#cad3da')
PALETTES['dark_dusk']=dict(PALETTES['dark_blue'],
    window='#303647',surface='#414a60',header='#383f53',subtle='#4d5871',line='#66728c',
    hover='#596782',muted='#d9e1f3',selected='#365984',selected_text='#eef6ff',
    note='#374e68',drawing='#343e54',scroll='#8596b2',disabled='#cad3e2')
PALETTES['dark_coffee']=dict(PALETTES['dark'],
    window='#373330',surface='#494440',header='#403b37',subtle='#58504a',line='#726860',
    hover='#685d54',muted='#e0d5c9',selected='#684d38',selected_text='#ffe2bd',
    note='#52483e',drawing='#3d3936',scroll='#98897b',disabled='#d9cbbf',
    text='#fff8f1',accent='#efbf91',accent_hover='#ffd4aa',focus='#efbf91',
    on_accent='#352518',dim='#ffd6a8')
THEME_NAMES = {
    'light':'Светлая', 'light_sand':'Тёплая светлая', 'light_blue':'Голубая светлая',
    'light_steel':'Сталь','light_linen':'Лён','light_sage':'Шалфей',
    'dark_titan':'Титан','dark_dusk':'Сумерки','dark_coffee':'Кофе',
    'dark':'Графитовая', 'dark_slate':'Тёмная ОКБСП (1.6)', 'dark_blue':'Тёмно-синяя',
}
FONT_SIZES=tuple(range(8,13))
DEFAULT_FONT_SIZE=10
FONT_ROLES={'ui':'Общий шрифт','tree':'Дерево','heading':'Название сверху',
            'description':'Описание и подсказки','button':'Кнопки'}

PROJECT_COLORS={'mint': ['Мята', 0, '#e5f2eb', '#fbfffc', '#edf8ef', '#bfd9cd', '#16372d', '#46695a', '#147349', '#195d42', '#caead7', '#e0f2db', '#b6e4cc'], 'lilac': ['Сирень', 0, '#efebf7', '#fffdff', '#f5effb', '#d9cce9', '#312443', '#66537b', '#7341a7', '#60368c', '#e4d6fa', '#f1e3f6', '#d9c3f6'], 'peach': ['Персик', 0, '#f9eee9', '#fffcfa', '#fff2eb', '#e9cfc5', '#402927', '#77574d', '#a5402d', '#883e35', '#f8dbd0', '#f6e8d7', '#facdbd'], 'pine': ['Хвоя', 1, '#0e1c19', '#162722', '#20372e', '#345047', '#e2f5ea', '#aacabd', '#7ae7a5', '#196141', '#214938', '#283f39', '#325943'], 'copper': ['Медь', 1, '#211b18', '#2a2320', '#392f29', '#554337', '#f7ece4', '#d4b8a8', '#ffa772', '#804528', '#553929', '#483631', '#634331'], 'ocean': ['Океан', 1, '#081921', '#10252e', '#183440', '#2c4b5a', '#def6fa', '#a2c6d3', '#59dbef', '#106379', '#174559', '#1c394b', '#21576a'], 'graphite': ['Графит', 1, '#191919', '#222222', '#2d2d2d', '#3b3b3b', '#ececec', '#bababa', '#79cbbd', '#195e55', '#2b4946', '#303f49', '#2e4541'], 'midnight': ['Полночь', 1, '#0e1625', '#152237', '#1f314a', '#31455e', '#e3edf8', '#a7bbd0', '#86c4ff', '#185481', '#213f62', '#243d4c', '#274867'], 'plum': ['Слива', 1, '#1d1924', '#27212f', '#342c41', '#493c59', '#eee8fa', '#c8b9d6', '#ccadff', '#674090', '#45345f', '#38344f', '#513b65'], 'paper': ['Бумага', 0, '#edf1f4', '#ffffff', '#f1f5f7', '#d7e0e6', '#172733', '#4c6270', '#087b70', '#126358', '#d6ede9', '#e2f2ef', '#caebe5'], 'sky': ['Небо', 0, '#eaf0f9', '#ffffff', '#eff5fd', '#cad9eb', '#1b334d', '#526985', '#1369bd', '#154b78', '#d3e8fc', '#d8f1ef', '#c6dffc'], 'sand': ['Песок', 0, '#f3efe5', '#fffdf8', '#f7f2e7', '#e2d9c6', '#342e27', '#6b6052', '#936029', '#76502b', '#ebdfc6', '#eae7d7', '#f0dfc0']}
PROJECT_THEMES={}
for slug,(caption,night,base,panel,shade,border,ink,muted,accent,root,branch,deep,selection) in PROJECT_COLORS.items():
    mode='dark' if night else 'light'
    key=mode+'_pm_'+slug
    PROJECT_THEMES[key]=caption
    PALETTES[key]=dict(PALETTES[mode],window=base,surface=panel,header=shade,
        line=border,text=ink,muted=muted,subtle=shade,hover=branch,accent=accent,
        accent_hover=root if not night else ink,on_accent=base if night else '#ffffff',
        selected=selection,selected_text=ink,note=PALETTES['dark']['note'] if key=='dark_pm_graphite' else deep,focus=accent,scroll=border,
        drawing=panel,dim=accent,axis=muted,edge=ink,disabled=muted)
# Полные палитры: у каждой свои цвета чертежа. Порядок цветов — в FULL_KEYS.
FULL_KEYS='window surface header line text muted subtle hover accent accent_hover on_accent selected selected_text note focus error disabled scroll drawing edge dim axis rim face head shaft socket'.split()
FULL_THEMES={
    'dark_pm_blueprint':('Синька','151f2b 1e2835 1a2430 404b5a dee7f4 a9b9cd 293441 353f4d a1c2df b8d1e8 091b31 2e4358 deedfe 233144 a1c2df eeb59c a9b9cd 5c6776 1a2430 c7d2df a1c2df a9b9cd 7b8895 596571 6a7683 505c69 18232d'),
    'dark_pm_bluing':('Воронёная сталь','16171a 1e2023 191b1e 3f4145 e4e6eb aeb1b7 282a2e 343539 d2ba91 ddcbac 251801 40382a f4ead8 26282e d2ba91 eaaca1 aeb1b7 5a5c60 1a1b1f cdd1d9 d2ba91 aeb1b7 7c8088 575b62 6e7279 4f5359 111419'),
    'dark_pm_moss':('Мох','161815 1f211d 1a1c19 3f423e e4e7e3 afb2ad 292b27 343633 aec39a c1d1b2 131f04 343c2d e4efdc 262a24 aec39a e9ae9b afb2ad 5a5d59 1a1c19 ced2cc aec39a afb2ad 7e827c 585c57 6f736d 50544e 121510'),
    'dark_pm_heather':('Вереск','1b1719 241f22 201b1d 464043 ebe4e7 b6aeb3 2f2a2c 3a3538 d5aebf dfc1ce 2b101e 46353d fbe4ee 2f272b d5aebf ebb896 b6aeb3 625c5f 201b1d d6ced3 d5aebf b6aeb3 857e82 5f595d 766f73 575054 171215'),
    'light_pm_ink':('Тушь','dfdfdf f0f0f0 e6e6e6 c4c4c4 292929 555555 e3e3e3 d6d6d6 3d3d3d 292929 ffffff cccccc 262626 e6e6e6 3d3d3d 8e3f34 555555 9e9e9e f0f0f0 2e2e2e 3d3d3d 555555 bebebe dedede c4c4c4 d7d7d7 3d3d3d'),
    'light_pm_olive':('Олива','dbdbd4 edeee6 e2e3db bfc0b9 292924 45463e dfe0d8 d1d2cb 53593a 3d4325 ffffff cbcfb9 262817 e3e4d9 53593a 874033 45463e 9a9a94 edeee6 2d2e29 53593a 45463e bdbfb7 dddfd7 c4c5be d7d8d1 3d3e38'),
    'light_pm_aluminium':('Алюминий','c6c9cd d7dbde ced1d5 a8abae 26292c 424549 cbced1 bbbec1 3b5367 263d51 ffffff aebfcd 1b2833 ccd2d7 3b5367 81332c 424549 83878a d7dbde 292f33 3b5367 424549 9ea6ab b7bfc5 a4acb2 b4bcc2 383e43'),
    'light_pm_cranberry':('Брусника','e3dcdc f3eded e9e3e3 c7c1c1 2c2828 494343 e6dfe0 d9d2d3 73474c 5c3137 ffffff dec7c9 322123 ece2e2 73474c 7e4921 494343 a19b9b f3eded 322c2d 73474c 494343 c3bcbc e3dcdd c9c2c3 ddd5d6 413b3c'),
}
for key,(caption,colors) in FULL_THEMES.items():
    PROJECT_THEMES[key]=caption
    PALETTES[key]=dict(zip(FULL_KEYS,('#'+color for color in colors.split())))
THEME_NAMES={**PROJECT_THEMES,**THEME_NAMES}

def mix_color(base, overlay, opacity):
    a=bytes.fromhex(base[1:])
    b=bytes.fromhex(overlay[1:])
    return '#'+bytes(round(x+(y-x)*opacity) for x,y in zip(a,b)).hex()

def windows_mode():
    try:
        import winreg
        path=r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize'
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,path) as key:
            return 'light' if winreg.QueryValueEx(key,'AppsUseLightTheme')[0] else 'dark'
    except (ImportError,OSError):
        return 'light'

def title_bar(window,mode,palette):
    """Keep the Windows caption consistent with the chosen Tk palette."""
    try:
        user=ctypes.windll.user32
        root_handle=user.GetAncestor
        root_handle.argtypes=(ctypes.c_void_p,ctypes.c_uint)
        root_handle.restype=ctypes.c_void_p
        hwnd=root_handle(window.winfo_id(),2) or window.winfo_id()
        set_attr=ctypes.windll.dwmapi.DwmSetWindowAttribute
        def set_value(attr,value):
            number=ctypes.c_int(value)
            return set_attr(ctypes.c_void_p(hwnd),attr,ctypes.byref(number),ctypes.sizeof(number))
        dark=int(mode=='dark')
        if set_value(20,dark)!=0:
            set_value(19,dark)
        for attr,key in ((34,'line'),(35,'header'),(36,'text')):
            rgb=bytes.fromhex(palette[key][1:])
            set_value(attr,int.from_bytes(rgb,'little'))
    except (AttributeError,OSError,TclError):
        pass

class Appearance:
    def __init__(self,window,path=None):
        self.window=window
        self.path=Path(path) if path is not None else None
        self.choice='system'
        self.family='Segoe UI'
        self.font_size=DEFAULT_FONT_SIZE
        self.bold=False
        self.italic=False
        self.custom={}
        self.fonts={}
        self.font_roles={}
        self.system_fonts={
            name:(int(window.tk.call('font','configure',name,'-size')),
                  str(window.tk.call('font','configure',name,'-weight'))=='bold')
            for name in ('TkDefaultFont','TkTextFont','TkHeadingFont','TkMenuFont')
        }
        self.mode=windows_mode()
        if self.path is not None:
            saved=local_settings.read(self.path,{})
            saved={'theme':saved} if isinstance(saved,str) else saved
            if isinstance(saved,dict):
                choice=saved.get('theme')
                if choice in PALETTES:self.choice=choice
                available={name.casefold():name for name in families(window)}
                name=saved.get('font','Segoe UI')
                if isinstance(name,str):self.family=available.get(name.casefold(),'Segoe UI')
                size=saved.get('fontSize')
                if type(size) is int and size in FONT_SIZES:self.font_size=size
                self.bold=saved.get('fontBold') is True
                self.italic=saved.get('fontItalic') is True
                roles=saved.get('fontRoles',{})
                if isinstance(roles,dict):
                    for role,prefs in roles.items():
                        if role in FONT_ROLES and role!='ui' and isinstance(prefs,dict):
                            name=prefs.get('family')
                            size=prefs.get('size')
                            if isinstance(name,str) and type(size) is int and size in FONT_SIZES:
                                self.font_roles[role]={'family':available.get(name.casefold(),self.family),
                                                       'size':size,'bold':prefs.get('bold') is True,
                                                       'italic':prefs.get('italic') is True}
                custom=saved.get('colors',{})
                if isinstance(custom,dict):
                    self.custom={name:self.valid_colors(colors) for name,colors in custom.items() if name in PALETTES}
        self.mode='dark' if self.palette_id().startswith('dark') else 'light'
        self.colors=self.palette()
        self.last={'light':'light','dark':'dark'}
        if self.choice!='system':
            self.last[self.mode]=self.choice
        self.widgets=weakref.WeakKeyDictionary()
        self.style=ttk.Style(window)
        self.style.theme_use('clam')
        self.scroll_images={}
        self.configure_styles()

    @staticmethod
    def valid_colors(colors):
        if not isinstance(colors,dict):return {}
        return {key:value for key,value in colors.items() if key in PALETTES['dark']
                and isinstance(value,str) and re.fullmatch(r'#[\da-fA-F]{6}',value)}

    def palette_id(self):
        return windows_mode() if self.choice=='system' else self.choice

    def palette(self,key=None):
        key=key or self.palette_id()
        return {**PALETTES[key],**self.custom.get(key,{})}

    def font(self,size,bold=False,role='ui'):
        key=(size,bold,role)
        if key not in self.fonts:
            self.fonts[key]=Font(self.window,**self.font_options(size,bold,role))
        return self.fonts[key]

    def typography(self,role='ui'):
        return self.font_roles.get(role,{'family':self.family,'size':self.font_size,
                                         'bold':self.bold,'italic':self.italic})

    def font_options(self,size,bold=False,role='ui'):
        prefs=self.typography(role)
        return {'family':prefs['family'],'size':round(size*prefs['size']/DEFAULT_FONT_SIZE),
                'weight':'bold' if bold or prefs['bold'] else 'normal',
                'slant':'italic' if prefs['italic'] else 'roman'}

    def edit(self,choice,family,colors,*,size,bold,italic,font_roles=None):
        self.custom[choice]=self.valid_colors(colors)
        self.family=family
        self.font_size=size
        self.bold=bold
        self.italic=italic
        if font_roles is not None:self.font_roles=font_roles
        return self.select(choice)

    def paint(self,widget,**roles):
        self.widgets.setdefault(widget,{}).update(roles)
        widget.configure(**{option:self.colors[role] for option,role in roles.items()})
        return widget

    def toggle(self):
        return self.select(self.last['light' if self.mode=='dark' else 'dark'])

    def select(self,choice):
        palette=windows_mode() if choice=='system' else choice
        self.choice=choice
        self.mode='dark' if palette.startswith('dark') else 'light'
        self.last[self.mode]=palette
        self.colors.update(self.palette(palette))
        self.configure_styles()
        for widget,roles in list(self.widgets.items()):
            if widget.winfo_exists():
                widget.configure(**{option:self.colors[role] for option,role in roles.items()})
        self.apply_title_bar()
        if self.path is None:
            return True
        try:
            local_settings.write(self.path,{'theme':self.choice,'font':self.family,'colors':self.custom,
                                             'fontSize':self.font_size,'fontBold':self.bold,'fontItalic':self.italic,
                                             'fontRoles':self.font_roles})
            return True
        except OSError:
            return False

    def apply_title_bar(self,window=None):
        target=window or self.window
        title_bar(target,self.mode,self.colors)

    def configure_styles(self):
        for (size,bold,role),font in self.fonts.items():
            font.configure(**self.font_options(size,bold,role))
        for name,(size,bold) in self.system_fonts.items():
            options=self.font_options(size,bold)
            self.window.tk.call('font','configure',name,'-family',options['family'],
                                '-size',options['size'],'-weight',options['weight'],'-slant',options['slant'])
        p=self.colors
        for suffix,fill,ink in (('near',.86,.94),('far',.40,.73)):
            p['size_'+suffix]=mix_color(p['surface'],p['subtle'],fill)
            p['ink_'+suffix]=mix_color(p['surface'],p['muted'],ink)
        style=self.style
        style.configure('.',background=p['surface'],foreground=p['text'],
                        bordercolor=p['line'],lightcolor=p['line'],darkcolor=p['line'],
                        troughcolor=p['surface'],selectbackground=p['selected'],selectforeground=p['selected_text'])
        row_height=self.font(10).metrics('linespace')+7
        style.configure('Treeview',background=p['surface'],fieldbackground=p['surface'],rowheight=row_height,
                        foreground=p['text'],borderwidth=1,bordercolor=p['line'])
        for name in ('Treeview','Catalog.Treeview','Notes.Treeview'):
            style.map(name,background=[('selected',p['selected'])],foreground=[('selected',p['selected_text'])])
        style.configure('Treeview.Heading',background=p['subtle'],foreground=p['text'],padding=5)
        style.map('Treeview.Heading',background=[('pressed',p['selected']),('active',p['hover'])],
                  foreground=[('pressed',p['selected_text']),('active',p['text'])],
                  lightcolor=[('active',p['line'])],darkcolor=[('active',p['line'])])
        style.configure('TNotebook',background=p['window'],bordercolor=p['line'])
        style.configure('TNotebook.Tab',background=p['subtle'],foreground=p['text'],padding=(12,6))
        style.map('TNotebook.Tab',padding=[('selected',(12,9))],background=[('selected',p['selected']),('active',p['hover'])],
                  foreground=[('selected',p['selected_text'])],lightcolor=[('selected',p['line'])])
        for name in ('TCheckbutton','TRadiobutton'):
            style.configure(name,background=p['surface'],foreground=p['text'],
                            indicatorbackground=p['subtle'],indicatorforeground=p['text'])
            style.map(name,background=[('disabled',p['surface']),('active',p['hover'])],
                      foreground=[('disabled',p['disabled']),('active',p['text'])],
                      indicatorbackground=[('selected',p['accent']),('active',p['subtle'])],
                      indicatorforeground=[('selected',p['on_accent'])])
        for name in ('TCombobox','TEntry'):
            style.configure(name,fieldbackground=p['subtle'],background=p['subtle'],
                            foreground=p['text'],arrowcolor=p['muted'],insertcolor=p['text'],padding=5)
            style.map(name,fieldbackground=[('readonly',p['subtle']),('disabled',p['window'])],
                      foreground=[('readonly',p['text']),('disabled',p['disabled'])],
                      selectbackground=[('readonly',p['subtle'])],selectforeground=[('readonly',p['text'])],
                      bordercolor=[('focus',p['focus']),('!focus',p['line'])])
        self.window.option_add('*TCombobox*Listbox.background',p['surface'])
        self.window.option_add('*TCombobox*Listbox.foreground',p['text'])
        self.window.option_add('*TCombobox*Listbox.selectBackground',p['selected'])
        self.window.option_add('*TCombobox*Listbox.selectForeground',p['selected_text'])
        self.window.option_add('*TCombobox*Listbox.font',str(self.font(10)))
        self.configure_popdowns()
        self.configure_scrollbars()
        style.configure('TProgressbar',background=p['accent'])
        style.configure('TButton',font=self.font(10,role='button'),background=p['subtle'],foreground=p['text'],
                        bordercolor=p['line'],lightcolor=p['subtle'],darkcolor=p['subtle'],padding=(9,5))
        style.map('TButton',background=[('pressed',p['selected']),('active',p['hover'])],
                  foreground=[('disabled',p['disabled']),('pressed',p['selected_text']),('active',p['text'])],
                  bordercolor=[('active',p['accent'])])

    def configure_scrollbars(self):
        p=self.colors
        style=self.style
        for orient,axis in (('Vertical','ns'),('Horizontal','we')):
            name=orient+'.TScrollbar'
            element='Quiet'+orient+'.thumb'
            if orient not in self.scroll_images:
                w,h=(9,14) if orient=='Vertical' else (14,9)
                idle,active,hidden=(PhotoImage(master=self.window,width=w,height=h) for _ in range(3))
                self.scroll_images[orient]=(idle,active,hidden)
                border=(0,4,0,4) if orient=='Vertical' else (4,0,4,0)
                style.element_create(element,'image',idle,('pressed',active),('active',active),
                                     ('alternate',hidden),border=border,sticky=axis)
                style.layout(name,[(orient+'Scrollbar.trough',
                                     {'sticky':'nswe','children':[(element,{'sticky':axis,'expand':1})]})])
            idle,active,_=self.scroll_images[orient]
            for image,color in ((idle,p['scroll']),(active,p['muted'])):
                image.blank()
                for start,end,margin in ((1,2,4),(2,3,3),(3,11,2),(11,12,3),(12,13,4)):
                    box=(margin,start,9-margin,end) if orient=='Vertical' else (start,margin,end,9-margin)
                    image.put(color,to=box)
            style.configure(name,troughcolor=p['surface'],bordercolor=p['surface'],
                            lightcolor=p['surface'],darkcolor=p['surface'],borderwidth=0)

    def configure_popdowns(self):
        # A combobox can keep its Tk listbox after the popup has been closed.
        # Window options cover new popups, so only recolor existing ones here.
        tk=self.window.tk
        p=self.colors
        pending=[str(self.window)]
        while pending:
            path=pending.pop()
            pending.extend(tk.splitlist(tk.call('winfo','children',path)))
            if '.popdown.' in path and tk.call('winfo','class',path)=='Listbox':
                tk.call(path,'configure','-background',p['surface'],'-foreground',p['text'],
                        '-selectbackground',p['selected'],'-selectforeground',p['selected_text'],
                        '-font',str(self.font(10)))
