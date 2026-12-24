def switch_workspace(target,tab=None,*,destination=None):
    global workspace,workspace_switching,selection_active,d,l,hardware_last,active_tab,search_job
    global sort_field,sort_descending
    tab=active_tab if tab is None else tab
    if tab==active_tab and workspace==target and selection_active==(target=='pick'):return
    cancel_pick()
    if search_job is not None:
        w.after_cancel(search_job)
        search_job=None
    capture_tab()
    active_tab=tab
    workspace=target
    browser_tabs[tab]=target
    state=workspace_states.get((tab,target),{})
    if destination:
        # A previous catalog query or scroll position could hide the picked row.
        state=dict(state,search='',**destination)
    workspace_switching=True
    try:
        selection_active=target=='pick'
        tab_search.set(state.get('search',''))
        mark_navigation(selection_active)
        tree_preferences.branch_state=dict(state.get('branches',{}))
        d,l=state.get('size',(3,10))
        sort_field,sort_descending=state.get('sort',('d',False))
        hardware_last=dict(state.get('hardware',{}))
        tree.selection_remove(*tree.selection())
        if selection_active:
            set_pick_kind(state.get('kind','screw'))
            if not state:reset_selection()
            for var,value in zip(pick_filter_state,state.get('filters',())):
                var.set(value)
            update_pick_grades()
            for page in (custom,empty,main,own_panel,hardware_panel,gallery):page.grid_remove()
            selection_panel.grid(row=0,column=0,sticky='nsew')
            for key,tab in pick_tabs.items():button_style(tab,'selected' if key==pick_kind else 'normal')
            report(pick_tip())
        else:
            selection_panel.grid_remove()
        reload_tree(state.get('node'))
        if selection_active:
            refresh_pick_preview()
        else:
            show_category()
            if main.winfo_manager():
                if catalog_material.get()!=state.get('material','A4'):catalog_material.set(state.get('material','A4'))
                if catalog_grade.get()!=state.get('grade',materials.NO_CLASS):catalog_grade.set(state.get('grade',materials.NO_CLASS))
            if custom.winfo_manager():
                query.set(state.get('query',''))
        if destination:
            tree.see(destination['node'])
        elif state:tree.yview_moveto(state['scroll'])
    finally:
        workspace_switching=False


def open_picked_standard(event):
    if not selection_active or tree.identify_column(event.x)!='#0':return
    if 'indicator' in tree.identify_element(event.x,event.y).casefold():return
    item=tree.identify_row(event.y)
    if not item or tree.get_children(item):return
    # Finish any pending wheel/search update before using the displayed result.
    if search_job is not None:
        w.after_cancel(search_job)
        apply_tab_search()
    elif pick_job is not None:
        cancel_pick()
        finish_pick()
    if not tree.exists(item) or tree.selection()!=(item,):return 'break'
    if last_pick_node!=item:refresh_pick_preview()
    destination={'node':item}
    if pick_result and pick_result[2]['folder']==item:
        destination.update(size=pick_result[:2],material=pick_pair[0],grade=pick_pair[1])
    elif pick_hardware_result and pick_hardware_result['hardware']['folder']==item:
        sizes=dict(workspace_states.get((active_tab,'catalog'),{}).get('hardware',{}))
        sizes[item]=(pick_hardware_result['d'],pick_hardware_result['length'])
        destination['hardware']=sizes
    else:
        return 'break'
    switch_workspace('catalog',destination=destination)
    return 'break'


def activate_browser_tab(tab):
    switch_workspace(browser_tabs[tab],tab)


def new_browser_tab(event=None):
    global next_tab
    if len(browser_tabs)<MAX_TABS:
        tab=next_tab
        next_tab+=1
        browser_tabs[tab]='catalog'
        activate_browser_tab(tab)
        focus_search_after_show(tab_search_entry)
    return 'break'


def close_browser_tab(tab):
    if tab in locked_tabs or len(browser_tabs)<=1:return
    ordered=list(browser_tabs)
    if tab==active_tab:
        position=ordered.index(tab)
        next_tab_key=ordered[position-1] if position else ordered[1]
        activate_browser_tab(next_tab_key)
    browser_tabs.pop(tab)
    tab_colors.pop(tab,None)
    for mode in workspace_titles:tab_nodes.pop((tab,mode),None)
    for key in list(workspace_states):
        if key[0]==tab:del workspace_states[key]
    draw_browser_tabs()


def close_active_browser_tab(event=None):
    close_browser_tab(active_tab)
    return 'break'


def search_placeholder():
    search_clear.configure(state='normal' if tab_search.get() else 'disabled')
    if tab_search.get() or w.focus_get() is tab_search_entry:
        search_hint.place_forget()
    else:
        search_hint.place(in_=tab_search_entry,relx=0,rely=.5,x=px(30),anchor='w')


def schedule_tab_search():
    global search_job
    search_placeholder()
    if workspace_switching:return
    if selection_active:
        cancel_pick()
        invalidate_pick()
    if search_job is not None:w.after_cancel(search_job)
    search_job=w.after(55,apply_tab_search)


def apply_tab_search():
    global search_job
    search_job=None
    cancel_pick()
    selected_folder=next(iter(tree.selection()),None) if not tab_search.get().strip() else None
    anchor=visible_row_y(tree,selected_folder)
    reload_tree()
    if selected_folder and tree.exists(selected_folder):
        if tree.get_children(selected_folder):
            tree.item(selected_folder,open=True)
        restore_row_y(tree,selected_folder,anchor)
        kit.schedule()
    if selection_active or not tree.selection() or tree.selection()[0]!=last_catalog_node:
        show_category()


def focus_tab_search(event=None):
    return focus_search(tab_search_entry,select=True)

def screw_folder(fam):
    if 'sourceFolder' in fam:return fam['folder'].rpartition('/')[0]
    if fam.get('setPoint'):return 'Установочные винты'
    if fam.get('crossSocket'):return 'Винты/Винты PH'
    return 'Винты/Винты Hex' if fam.get('hexSocket') else 'Винты/Винты Torx'

stock_families=FAMILIES
stock_rows=ROWS
copies={}
catalog_ready=False
own_section_data={}
own_standard_data={}
own_fields=[]
own_boxes=[]
own_active=None
own_source=None
own_setting=False
