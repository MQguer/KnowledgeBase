"""Explicit card aggregation; references retain their own lifecycle."""
from . import loader
AGGREGATE_TYPES = {'module', 'requirement'}
MEMBER_RELATIONS = {'contains', 'involves'}


def card_summary(card):
    """Shared presentation data; lifecycle fields belong to the referenced card."""
    return {'id':card.id, 'title':card.fm.get('title'), 'type':card.type,
            'status':card.status, 'workStatus':card.fm.get('workStatus'),
            'requirementStage':card.fm.get('requirementStage')}


def relation_index(by_id):
    lookup = loader.card_lookup(by_id.values())
    incoming = {}
    for source in by_id.values():
        for rel in loader.resolve_relations(source, lookup):
            if rel['type'] in MEMBER_RELATIONS:
                incoming.setdefault(rel['targetId'], []).append(dict(card_summary(source), relation=rel['type']))
    return lookup,incoming


def describe(card, by_id, recursive=False, index=None):
    """Describe visible members and incoming links; shared descendants appear once."""
    members, seen = [], {card.id}
    lookup, incoming = index if index is not None else relation_index(by_id)

    queue = [(card, 0)]
    for current, depth in queue:
        for rel in loader.resolve_relations(current, lookup):
            if rel.get('type') not in MEMBER_RELATIONS:
                continue
            cid = rel.get('targetId')
            target = by_id.get(cid)
            if cid in seen or target is None:
                continue
            seen.add(cid)
            members.append(dict(card_summary(target), relation=rel['type'], depth=depth))
            if recursive and rel['type'] == 'contains' and target.type in AGGREGATE_TYPES:
                queue.append((target, depth + 1))
    return {'members': members, 'incoming': incoming.get(card.id, []), 'tree': containment_tree(card, by_id, lookup)}


def member_hashes(card, by_id):
    lookup = loader.card_lookup(by_id.values())
    return {r['targetId']: lookup[r['targetId']].content_hash
            for r in loader.resolve_relations(card, lookup)
            if r.get('type') in MEMBER_RELATIONS and r.get('targetId') in lookup}


def open_children(card, by_id):
    lookup = loader.card_lookup(by_id.values())
    return [r['targetId'] for r in loader.resolve_relations(card, lookup) if r.get('type') == 'contains'
            and r.get('targetId') in lookup
            and lookup[r['targetId']].fm.get('workStatus') != 'closed']


def children_first(items, by_id):
    """Process explicitly reviewed subrequirements before parents, independent of UI order."""
    grouped = {it.get('cardId'): it for it in items}
    lookup = loader.card_lookup(by_id.values())
    ordered, seen = [], set()
    def visit(item):
        cid = item.get('cardId')
        if cid in seen:
            return
        seen.add(cid)
        card = by_id.get(cid)
        if card and card.type == 'requirement':
            for rel in loader.resolve_relations(card, lookup):
                if rel.get('type') == 'contains' and rel.get('targetId') in grouped:
                    visit(grouped[rel['targetId']])
        ordered.append(item)
    for item in items:
        visit(item)
    # Preserve duplicate entries so the existing apply validator can reject them.
    ordered.extend(it for n, it in enumerate(items) if any(prev.get('cardId') == it.get('cardId') for prev in items[:n]))
    return ordered


def containment_tree(card, by_id, lookup=None):
    """Presentation only: preserve each parent edge, stop cycles on the current path."""
    if lookup is None:lookup = loader.card_lookup(by_id.values())
    def children(current, path):
        result, seen = [], set()
        for rel in loader.resolve_relations(current, lookup):
            cid = rel.get('targetId')
            if rel.get('type') != 'contains' or cid in seen or cid not in by_id:
                continue
            seen.add(cid)
            target = by_id[cid]
            cycle = cid in path
            result.append(dict(card_summary(target), cycle=cycle,
                               children=[] if cycle else children(target, path | {cid})))
        return result
    return children(card, {card.id})
