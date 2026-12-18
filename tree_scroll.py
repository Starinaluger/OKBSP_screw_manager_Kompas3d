"""Keep a selected tree row at its visual position after rebuilding a tree."""


def visible_row_y(tree, key):
    if not key or not tree.exists(key):
        return None
    box = tree.bbox(key)
    return box[1] if box else None


def restore_row_y(tree, key, previous_y):
    if not key or not tree.exists(key):
        return
    tree.see(key)
    if previous_y is None:
        return
    def adjust():
        if not tree.winfo_ismapped() or tree.selection() != (key,):
            return
        tree.see(key)
        box = tree.bbox(key)
        if box and box[3]:
            offset = round((box[1] - previous_y) / box[3])
            if offset:
                tree.yview_scroll(offset, 'units')
    tree.after_idle(adjust)
