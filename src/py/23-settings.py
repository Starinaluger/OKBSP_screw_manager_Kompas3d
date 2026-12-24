def update_theme_icon():
    theme_button.configure(text='☀' if appearance.mode=='dark' else '☾')

def toggle_theme(choice=None):
    persisted=appearance.toggle() if choice is None else appearance.select(choice)
    refresh_appearance()
    if not persisted:report('Тема изменена для этого сеанса','error')

def refresh_appearance():
    manager_styles()
    if mat_page is not None:mat_page.browser.refresh_style()
    kit.refresh()
    kit.schedule()
    update_theme_icon()
    paint_modes()
    draw_browser_tabs()
    tree_preferences.inherit_colors=local_settings.read(local_settings.PREFERENCES,{}).get('inheritTreeColors',False)
    style.configure('Catalog.Treeview',rowheight=max(px(30),font(14,True,'tree').metrics('linespace')+px(8)))
    label_width.cache_clear()
    for key in browser_tabs:fit_tab_title(key)
    tree_preferences.refresh_colors()
    fit_tree_columns()
    table.tag_configure('alt',background=colors['subtle'])
    if gallery.winfo_manager():gallery.populate(gallery.heading['text'],gallery.rows,False)
    if main.winfo_manager():draw(d,l)
    if selection_active:refresh_pick_preview()
    if custom.winfo_manager():show_details()
    if hardware_panel.winfo_manager():refresh_hardware()
    if own_panel.winfo_manager():paint_own_preview()
    for bar in (builtin_note,hardware_note,pick_note,custom_note):
        bar.holder.configure(height=bar.required_height())
    w.minsize(*minimum_window())
    resize_content()

def open_settings():
    settings_dialog.show(w,appearance,ROOT,restart_with_library,refresh_appearance,restart_scale)

def restart_scale(values):
    import uuid
    token=uuid.uuid4().hex
    target=local_settings.PROFILE/('zoom-'+token+'.json')
    save_tabs()
    save_window_size()
    tabs=[dict(mode=mode,color=tab_colors.get(key),locked=key in locked_tabs,active=key==active_tab,
               state=workspace_states.get((key,mode),{}),
               other={m:v for (k,m),v in workspace_states.items() if k==key and m!=mode})
          for key,mode in browser_tabs.items()]
    local_settings.write(target,dict(tabs=tabs,display=local_settings.current_monitor(w)['Device']))
    try:
        local_settings.set_option('displayScale',values)
        cmd=[sys.executable] if getattr(sys,'frozen',False) else [sys.executable,str(Path(__file__).resolve())]
        subprocess.Popen(cmd+['--restore-scale',token])
    except OSError:
        target.unlink(missing_ok=True)
        raise
    w.destroy()

def restart_with_library(chosen):
    previous=local_settings.selected_root()
    save_window_size()
    local_settings.set_library(chosen)
    try:
        subprocess.Popen([sys.executable] if getattr(sys,'frozen',False) else [sys.executable,str(Path(__file__).with_name('client.pyw'))])
    except OSError:
        local_settings.set_library(previous)
        raise
    w.destroy()

def theme_menu(x,y):
    return kit.themes(theme_button,toggle_theme)

def minimum_window():
    extra=max(0,max(appearance.typography(role)['size'] for role in ('ui','heading','description','button'))-10)
    return (min(px(740+30*extra),screen_width-px(20)),
            min(px(685+38*extra),screen_height-px(40)))

def resize_content(event=None):
    if event is not None and event.widget is not content:return
    inner_width=max(px(200),content.winfo_width()-2*inset)
    font_space=px(39*(max(appearance.typography(role)['size']
                         for role in ('ui','heading','description','button'))-card_font_size))
    remaining_height=content.winfo_height()-card_height-font_space
    compact=remaining_height < -px(25)
    for strip in (diameter_strip,length_strip,hardware_d_strip,hardware_l_strip):
        strip.set_compact(compact)
    for picker in (selectors,hardware_controls):
        picker.pack_configure(pady=px(3 if compact else 6))
    for actions in (catalog_actions,hardware_actions,pick_actions,own_actions):
        actions.pack_configure(pady=(0,px(8) if compact else inset))
    for name in (title,hardware_title,pick_title):
        name.pack_configure(pady=(px(4),px(3)) if compact else (px(9),px(6)))
    preview_adjustment=remaining_height+px(48) if compact else remaining_height if remaining_height<0 else remaining_height//2
    bonus=max(0,min(px(18),content.winfo_height()-px(575)-max(0,font_space)//3))
    preview_height=min(px(264),max(px(125),px(164)+preview_adjustment)+bonus)
    for canvas in (cv,custom_canvas):
        canvas.configure(height=preview_height)
    hardware_canvas.configure(height=max(px(154)+bonus,preview_height)+max(0,min(px(32),remaining_height+px(20))))
    for _,_,strip in own_boxes:
        strip.set_compact(content.winfo_height()<px(635+30*max(0,appearance.typography('ui')['size']-10)))
    wheel_height=max(px(92),min(px(148),content.winfo_height()-px(502)))
    for caption,wheel in pick_filter_widgets:
        if wheel.winfo_reqheight()!=wheel_height:wheel.configure(height=wheel_height)
        if event is None:wheel.redraw()
    pick_canvas.configure(height=max(px(94),min(px(226),content.winfo_height()-wheel_height-px(353)+bonus)))
    narrow=inner_width<px(425)
    for bar in (builtin_note,hardware_note,pick_note,custom_note):
        bar.edit.configure(wraplength=px(126) if narrow else 0,padx=px(10 if narrow else 14))
    for widget in (pick_summary,heading,details,own_heading,own_info,empty_title,hint):
        widget.configure(wraplength=inner_width)
    own_heading.configure(wraplength=inner_width-px(46))

update_theme_icon()
paint_modes()
draw_browser_tabs()
search_placeholder()
tree.bindtags(('PickNavigation',*tree.bindtags()))
tree.bind_class('PickNavigation','<Double-Button-1>',open_picked_standard)
# Coalesce keyboard repeats without delaying the selection highlight.
tree_job=None
def commit_selection():
    global tree_job
    tree_job=None
    sync_tab_title()
    show_category(True)

def queue_selection(event):
    global tree_job
    if tree_job is None:tree_job=w.after_idle(commit_selection)

tree.bind('<<TreeviewSelect>>',queue_selection,add='+')
tree.bind('<<TreeLabelsChanged>>',sync_tab_title,add='+')
tree.bind('<<TreeLabelsChanged>>',lambda e:show_category() if gallery.winfo_manager() else None,add='+')
tree.bind('<<FavoritesChanged>>',refresh_favorites)


