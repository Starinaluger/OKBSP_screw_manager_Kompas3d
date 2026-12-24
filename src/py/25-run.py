def insert_on_enter(event):
    if mat_page is not None and mat_page.winfo_manager():return
    if isinstance(event.widget,FilterWheel) or event.widget.winfo_class() in ('Entry','TEntry','Text','TCombobox','Button','TButton'):return
    if w.grab_current() is not None:return
    if (selection_active and (pick_result or pick_hardware_result or can_pick_by_head())) or any(
            page.winfo_manager() for page in (main,hardware_panel,own_panel,custom)):
        if own_panel.winfo_manager() and own_insert['state']=='disabled':return
        insert_picked() if selection_active else run(True)
        return 'break'

def import_dropped(paths):
    if mat_page is not None and mat_page.winfo_manager():return
    if w.grab_current() is not None:return
    for path in paths:
        if path.suffix.casefold()=='.m3d' and path.is_file():
            configure_own(personal.DEFAULT_SECTION,source=path)

if sys.platform=='win32':
    import file_drop
    w.after_idle(lambda:file_drop.enable(w,import_dropped))
w.bind('<Return>',insert_on_enter,add='+')
w.bind('<Control-t>',lambda e: 'break' if mat_page is not None and mat_page.winfo_manager() else new_browser_tab(e))
w.bind('<Control-w>',lambda e: 'break' if mat_page is not None and mat_page.winfo_manager() else close_active_browser_tab(e))
w.bind('<Control-f>',lambda e: focus_search(mat_page.browser.entry,select=True) if mat_page is not None and mat_page.winfo_manager() else focus_tab_search(e))
reload_tree()
restore_tabs()
watch()
w.update_idletasks()
content.bind('<Configure>',resize_content)
w.minsize(*minimum_window())
if 'width' in window_size and 'height' in window_size:
    min_width,min_height=minimum_window()
    width=max(min_width,min(px(window_size['width']),screen_width-px(20)))
    height=max(min_height,min(px(window_size['height']),screen_height-px(40)))
    local_settings.place_window(w,width,height)
else:
    local_settings.place_window(w,max(minimum_window()[0],min(px(850),screen_width-18)),max(minimum_window()[1],min(px(800),screen_height-40)))
w.bind('<Configure>',lambda event:fit_tree_width() if event.widget is w else None,add='+')
w.protocol('WM_DELETE_WINDOW',lambda:(save_tabs(),save_window_size(),w.destroy()))
if __name__=='__main__':w.mainloop()
