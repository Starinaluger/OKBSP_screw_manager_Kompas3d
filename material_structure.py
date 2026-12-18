"""Edits to the material hierarchy, preserving existing records and identifiers."""
from collections import defaultdict


def descendants(rows, uid):
    children = defaultdict(list)
    for row in rows.values():
        children[row['parent']].append(row['id'])
    pending = [uid]
    while pending:
        current = pending.pop()
        yield current
        pending.extend(reversed(children.get(current, ())))


def check_name(rows, record):
    if any(other['id'] != record['id'] and
           other['parent'] == record['parent'] and
           other['name'].casefold() == record['name'].casefold()
           for other in rows.values()):
        raise ValueError('Такое название уже есть в папке.')


def move(rows, uid, parent, before=None):
    if parent and (parent not in rows or 'density' in rows[parent]):
        raise ValueError('Выберите папку назначения.')
    if parent == uid or parent in descendants(rows, uid):
        raise ValueError('Папку нельзя переместить в себя или в её вложенную папку.')
    row = dict(rows[uid], parent=parent)
    if row['parent'] != rows[uid]['parent']:
        check_name(rows, row)
    if before == uid:
        return list(rows.values())
    if before is not None and (before not in rows or rows[before]['parent'] != parent):
        raise ValueError('Позиция назначения должна быть в той же папке.')
    items = [item for key, item in rows.items() if key != uid]
    index = next((i for i, item in enumerate(items) if item['id'] == before), len(items))
    items.insert(index, row)
    return items


def shift(rows, uid, direction):
    parent = rows[uid]['parent']
    siblings = [key for key, row in rows.items() if row['parent'] == parent]
    index = siblings.index(uid)
    target = index + direction
    if not 0 <= target < len(siblings):
        return list(rows.values())
    order = list(rows)
    first, second = order.index(uid), order.index(siblings[target])
    order[first], order[second] = order[second], order[first]
    return [rows[key] for key in order]
