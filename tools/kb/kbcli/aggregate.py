"""Explicit card aggregation; references retain their own lifecycle."""
AGGREGATE_TYPES = {'module', 'requirement'}
MEMBER_RELATIONS = {'contains', 'involves'}


def describe(card, by_id, recursive=False):
    """Describe visible members and incoming links; shared descendants appear once."""
    members, seen = [], {card.id}

    queue = [(card, 0)]
    for current, depth in queue:
        for rel in current.relations:
            if rel.get('type') not in MEMBER_RELATIONS:
                continue
            cid = rel.get('targetId')
            target = by_id.get(cid)
            if cid in seen or target is None:
                continue
            seen.add(cid)
            members.append({'id': cid, 'title': target.fm.get('title'), 'type': target.type,
                            'status': target.status, 'workStatus': target.fm.get('workStatus'),
                            'relation': rel['type'], 'depth': depth})
            if recursive and rel['type'] == 'contains' and target.type in AGGREGATE_TYPES:
                queue.append((target, depth + 1))
    incoming = []
    for source in by_id.values():
        for rel in source.relations:
            if rel.get('targetId') == card.id and rel.get('type') in MEMBER_RELATIONS:
                incoming.append({'id': source.id, 'title': source.fm.get('title'),
                                 'type': source.type, 'relation': rel['type']})
    return {'members': members, 'incoming': incoming}


def member_hashes(card, by_id):
    return {r['targetId']: by_id[r['targetId']].content_hash for r in card.relations
            if r.get('type') in MEMBER_RELATIONS and r.get('targetId') in by_id}


def open_children(card, by_id):
    return [r['targetId'] for r in card.relations if r.get('type') == 'contains'
            and r.get('targetId') in by_id
            and by_id[r['targetId']].fm.get('workStatus') != 'closed']


def children_first(items, by_id):
    """Process explicitly reviewed subrequirements before parents, independent of UI order."""
    grouped = {it.get('cardId'): it for it in items}
    ordered, seen = [], set()
    def visit(item):
        cid = item.get('cardId')
        if cid in seen:
            return
        seen.add(cid)
        card = by_id.get(cid)
        if card and card.type == 'requirement':
            for rel in card.relations:
                if rel.get('type') == 'contains' and rel.get('targetId') in grouped:
                    visit(grouped[rel['targetId']])
        ordered.append(item)
    for item in items:
        visit(item)
    # Preserve duplicate entries so the existing apply validator can reject them.
    ordered.extend(it for n, it in enumerate(items) if any(prev.get('cardId') == it.get('cardId') for prev in items[:n]))
    return ordered
