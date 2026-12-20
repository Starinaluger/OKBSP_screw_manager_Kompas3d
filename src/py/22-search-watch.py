def index_note_search():
    global note_search
    note_search={}
    for key,fam in FAMILIES.items():
        note_search[key]=tuple(normalize(note_rows.get(notes.builtin_key(row['d'],length,fam),('','',''))[2])
                               for row in fam['files'] for length in row['lengthsMm'])
    for key,rows in groups.items():
        note_search[key]=note_search.get(key,())+tuple(normalize(note_rows.get(notes.model_key(row),('','',''))[2]) for row in rows)

def filter_catalog_tree(tokens):
    def prune(parent):
        for item in tree.get_children(parent):
            label=normalize(' '.join((tree.item(item,'text'),item,original_caption(item),shared_captions.get(caption_id(item),''))))
            if all(token in label for token in tokens):continue
            if any(all(token in record or token in label for token in tokens)
                   for record in (*search_names.get(item,()),*note_search.get(item,()),
                                  normalize(own_standard_data.get(item.rsplit(':',1)[-1],{}).get('description','')))):continue
            prune(item)
            if not tree.get_children(item):tree.delete(item)
    prune('')


def first_search_result(parent=''):
    for item in tree.get_children(parent):
        if item in FAMILIES or item.startswith('user:standard:') or groups.get(item):
            return item
        found=first_search_result(item)
        if found:return found
    return None


def retain_favorites():
    favorites=tree_preferences.favorites
    def prune(parent):
        for item in tree.get_children(parent):
            if item in favorites:continue
            prune(item)
            if not tree.get_children(item):
                tree.delete(item)
    prune('')


def refresh_favorites(event=None):
    if workspace=='favorites':
        reload_tree()
        show_category()
from concurrent.futures import ThreadPoolExecutor
watch_pool=ThreadPoolExecutor(max_workers=1)
pending_watch=None
def name_stamp():
    try:
        info=component_names.FILE.stat()
        return info.st_size,info.st_mtime_ns
    except FileNotFoundError:return None

last_names=name_stamp()
def caption_update():
    try:
        version=captions.stamp()
        if version!=caption_stamp:return version,captions.read()
    except (OSError,ValueError):pass

def check_files(source):
    try:
        info=source.stat() if source else None
        return stamp(),notes.stamp(),(info.st_size,info.st_mtime_ns) if info else None,name_stamp(),caption_update()
    except (OSError,ValueError):return None

watched_model=None
def watch():
    global pending_watch,watched_model,display_names,last_names
    source=own_source if own_panel.winfo_manager() else None
    if pending_watch is None:
        pending_watch=(source,watch_pool.submit(check_files,source))
    origin,job=pending_watch
    if not job.done():
        w.after(100,watch)
        return
    pending_watch=None
    w.after(1100,watch)
    result=job.result()
    if result is None:return
    global caption_stamp
    index_time,notes_time,signature,names,changed=result
    if changed:
        caption_stamp,data=changed
        sync_captions(data)
    if last_names!=names:
        try:display_names=component_names.read()
        except (OSError,ValueError):return
        last_names=names
        if selection_active:refresh_pick_preview()
        elif main.winfo_manager():update_catalog_material()
        elif hardware_panel.winfo_manager():refresh_hardware()
        elif custom.winfo_manager():show_details()
    if index_time!=last:
        load_catalog()
        reload_tree()
        show_category()
    if notes_time!=note_stamp:refresh_notes()
    if origin and origin==source and watched_model and watched_model[0]==source and watched_model[1]!=signature:
        update_own_size(len(own_fields))
    if origin==source:watched_model=(source,signature)
