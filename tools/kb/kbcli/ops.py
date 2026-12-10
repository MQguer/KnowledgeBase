# -*- coding: utf-8 -*-
"""kb 运维操作：状态迁移、重命名、拆分、融合、使用埋点。"""
import datetime
import json
import os
import shutil

from . import events as ev
from . import index as kb_index
from . import loader
from . import overlay as kb_overlay

TRANSITIONS = {
    ('draft', 'active'), ('draft', 'archived'), ('draft', 'draft'),
    ('active', 'stale'), ('active', 'deprecated'), ('active', 'draft'),
    ('stale', 'active'), ('stale', 'deprecated'), ('stale', 'draft'),
    ('deprecated', 'archived'), ('archived', 'deprecated'),
}


def validate_transition(before, to):
    if (before, to) not in TRANSITIONS:
        raise SystemExit('非法状态迁移: %s -> %s' % (before, to))


def _load_one(root, card_id):
    cards, errors = loader.load_cards(root)
    if errors or len({c.id for c in cards}) != len(cards):
        raise SystemExit('卡片解析失败或 ID 重复，请先 lint')
    for c in cards:
        if c.id == card_id:
            return c
    for c in cards:
        if card_id in (c.fm.get('aliases') or []):
            return c
    raise SystemExit('卡片不存在: %s' % card_id)


def _write(root, card, fm, body):
    fm['revision'] = card.fm.get('revision', 1) + 1
    with open(card.path, 'w', encoding='utf-8') as f:
        f.write(loader.dump_card(fm, body))
    new_fm, new_body, _ = loader.parse_card(card.path)
    return loader.canonical_hash(new_fm, new_body)


def _rebuild(root):
    cards, _ = loader.load_cards(root)
    resolved, meta = kb_overlay.resolve_cards(root, cards)
    kb_index.build_index(root, resolved, overlay_meta=meta)


def transition(root, card_id, to, by, reason, human=False, replacement=None):
    card = _load_one(root, card_id)
    before = card.status
    if to == 'draft' and card.type == 'requirement' and card.fm.get('workStatus') == 'closed':
        raise SystemExit('已关闭需求请使用 reopen')
    validate_transition(before, to)
    if to == 'active':
        raise SystemExit('激活请使用 review build/apply；--by-human 为保留的兼容参数')
    fm = dict(card.fm)
    today = datetime.date.today().isoformat()
    if to == 'active':
        fm['lastReviewedAt'] = today
        fm['lastReviewedBy'] = by
    if to == 'deprecated':
        fm['deprecatedAt'] = today
        if replacement:
            fm['replacedBy'] = replacement
    if to == 'archived':
        fm['deletedAt'] = fm.get('deletedAt') or today
    fm['status'] = to
    new_hash = _write(root, card, fm, card.body)
    ev.append_event(root, ev.make_event(root, card, 'transition', before, to, by, reason, 'manual',
                                        before_hash=card.content_hash, after_hash=new_hash))
    _rebuild(root)
    return {'cardId': card.id, 'from': before, 'to': to}


def _no_pending_revision(root,card):
    from . import revisions
    if revisions.directory(root,card.id).exists():
        raise SystemExit('存在独立修订稿，请先完成评审或 revise --discard 后继续')


def rename(root, card_id, new_id):
    card = _load_one(root, card_id)
    _no_pending_revision(root,card)
    if card.id == new_id:
        return {'cardId': card.id, 'note': 'id 未变化'}
    cards, _ = loader.load_cards(root)
    if new_id in loader.card_lookup(cards):
        raise SystemExit('目标 id 已存在: %s' % new_id)
    new_slug = new_id.split('/')[-1]
    if new_id.rsplit('/', 1)[0] != card.id.rsplit('/', 1)[0]:
        raise SystemExit('rename 只允许改最后一段（跨域迁移请按 README 的人工迁移流程操作）')
    fm = dict(card.fm)
    fm['aliases'] = sorted(set((fm.get('aliases') or []) + [card.id]))
    fm['id'] = new_id
    new_path = os.path.join(os.path.dirname(card.path), new_slug + '.md')
    if os.path.exists(new_path):
        raise SystemExit('目标文件已存在: %s' % new_path)
    new_hash = _write(root, card, fm, card.body)
    shutil.move(card.path, new_path)
    ev.append_event(root, ev.make_event(root, card, 'rename', card.status, card.status,
                                        fm.get('owner') or 'unknown', '重命名 id', 'manual',
                                        before_hash=card.content_hash, after_hash=new_hash))
    old_events, new_events = ev.event_path(root, card.id), ev.event_path(root, new_id)
    if os.path.exists(old_events):
        shutil.move(old_events, new_events)
    _rebuild(root)
    return {'cardId': card.id, 'newId': new_id, 'aliases': fm['aliases']}


def split(root, card_id, into_ids, titles=None):
    card = _load_one(root, card_id)
    _no_pending_revision(root,card)
    titles = titles or []
    if len(titles) < len(into_ids):
        titles += [card.fm.get('title', '') + '（拆分子卡）'] * (len(into_ids) - len(titles))
    cards, _ = loader.load_cards(root)
    existing = {c.id for c in cards}
    if not into_ids or len(set(into_ids)) != len(into_ids):
        raise SystemExit('split 需要互不重复的目标 id')
    for nid in into_ids:
        if nid in existing or nid.rsplit('/', 1)[0] != card.id.rsplit('/', 1)[0] or os.path.exists(os.path.join(os.path.dirname(card.path), nid.split('/')[-1] + '.md')):
            raise SystemExit('split 目标冲突或不在同域同模块: %s' % nid)
    created = []
    for idx, nid in enumerate(into_ids):
        if nid in existing:
            raise SystemExit('目标 id 已存在: %s' % nid)
        if nid.rsplit('/', 1)[0] != card.id.rsplit('/', 1)[0]:
            raise SystemExit('split 目标需与原卡同域同模块: %s' % nid)
        fm = json.loads(json.dumps(card.fm, default=str))
        fm['id'] = nid
        fm['title'] = titles[idx] if idx < len(titles) else card.fm.get('title')
        fm['status'] = 'draft'
        if card.type == 'requirement':
            fm['workStatus'] = 'open'
            fm.pop('closedAt', None)
            fm['requirementStage']='proposal'
        fm['splitFrom'] = card.id
        fm['version'] = '1.0.0'
        fm['revision'] = 1
        fm.pop('reviewFeedback', None)
        fm.pop('reviewers', None)
        fm.pop('lastReviewedAt', None)
        fm.pop('lastReviewedBy', None)
        body = card.body
        new_path = os.path.join(os.path.dirname(card.path), nid.split('/')[-1] + '.md')
        if os.path.exists(new_path):
            raise SystemExit('目标文件已存在: %s' % new_path)
        with open(new_path, 'w', encoding='utf-8') as f:
            f.write(loader.dump_card(fm, body))
        nf, nb, _ = loader.parse_card(new_path)
        created.append({'cardId': nid, 'path': os.path.relpath(new_path, root)})
        ev.append_event(root, {
            'eventId': ev.next_event_id(root), 'cardId': nid, 'op': 'created',
            'afterHash': loader.canonical_hash(nf, nb), 'gitCommit': ev.git_commit(root),
            'by': fm.get('owner') or 'unknown',
            'at': datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
            'reason': '从 %s 拆分' % card.id, 'source': 'manual'})
    fm_old = dict(card.fm)
    fm_old['status'] = 'deprecated'
    fm_old['splitInto'] = into_ids
    fm_old['deprecatedAt'] = datetime.date.today().isoformat()
    new_hash = _write(root, card, fm_old, card.body)
    ev.append_event(root, ev.make_event(root, card, 'split', card.status, 'deprecated',
                                        card.fm.get('owner') or 'unknown',
                                        '拆分为 %s' % ','.join(into_ids), 'manual',
                                        before_hash=card.content_hash, after_hash=new_hash,
                                        extra={'splitInto': into_ids}))
    _rebuild(root)
    return {'cardId': card.id, 'splitInto': into_ids, 'created': created,
            'note': '内容拆分需人工编辑各子卡正文'}


def merge(root, ids, into_id, title=None):
    if len(ids) < 2:
        raise SystemExit('merge 至少需要两张卡')
    cards = [_load_one(root, i) for i in ids]
    for card in cards:
        _no_pending_revision(root,card)
    types = {c.type for c in cards}
    if len(types) != 1:
        raise SystemExit('仅支持同类型卡片融合，当前类型: %s' % sorted(types))
    if into_id.rsplit('/', 1)[0] != cards[0].id.rsplit('/', 1)[0]:
        raise SystemExit('merge 目标需与原卡同域同模块: %s' % into_id)
    fm = json.loads(json.dumps(cards[0].fm, default=str))
    fm['id'] = into_id
    fm['title'] = title or (cards[0].fm.get('title', '') + '（合并）')
    fm['status'] = 'draft'
    if cards[0].type == 'requirement':
        fm['workStatus'] = 'open'
        fm.pop('closedAt', None)
        fm['requirementStage']='proposal'
    fm['mergedFrom'] = ids
    fm['version'] = '1.0.0'
    fm['revision'] = 1
    fm.pop('reviewFeedback', None)
    refs = {}
    for c in cards:
        r = c.fm.get('refs') or {}
        for k in ('codeRefs', 'tests', 'changeRefs'):
            refs.setdefault(k, [])
            for item in (r.get(k) or []):
                if item not in refs[k]:
                    refs[k].append(item)
    fm['refs'] = refs
    rels, seen = [], set()
    for c in cards:
        for rel in (c.fm.get('relations') or []):
            key = (rel.get('type'), rel.get('targetId'))
            if key not in seen:
                seen.add(key); rels.append(rel)
    fm['relations'] = rels
    body = '\n\n'.join('<!-- 合并自 %s -->\n%s' % (c.id, c.body.strip()) for c in cards)
    new_path = os.path.join(os.path.dirname(cards[0].path), into_id.split('/')[-1] + '.md')
    if os.path.exists(new_path):
        raise SystemExit('目标文件已存在: %s' % new_path)
    with open(new_path, 'w', encoding='utf-8') as f:
        f.write(loader.dump_card(fm, body))
    nf, nb, _ = loader.parse_card(new_path)
    ev.append_event(root, {'eventId': ev.next_event_id(root), 'cardId': into_id, 'op': 'created',
                           'afterHash': loader.canonical_hash(nf, nb), 'gitCommit': ev.git_commit(root),
                           'by': fm.get('owner') or 'unknown',
                           'at': datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
                           'reason': '融合 %s' % ','.join(ids), 'source': 'manual'})
    for c in cards:
        fmo = dict(c.fm)
        fmo['status'] = 'deprecated'
        fmo['mergedInto'] = into_id
        fmo['deprecatedAt'] = datetime.date.today().isoformat()
        h = _write(root, c, fmo, c.body)
        ev.append_event(root, ev.make_event(root, c, 'merge', c.status, 'deprecated',
                                            c.fm.get('owner') or 'unknown', '融合为 %s' % into_id,
                                            'manual', before_hash=c.content_hash, after_hash=h))
    _rebuild(root)
    return {'into': into_id, 'mergedFrom': ids, 'note': '合并正文需人工整理'}


def record_usage(root, card_id, kind, source='cli'):
    card_id = _load_one(root, card_id).id
    d = os.path.join(root, 'events', 'usage')
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, datetime.date.today().strftime('%Y-%m') + '.jsonl')
    evt = {'cardId': card_id, 'kind': kind, 'at': datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
           'source': source}
    with open(p, 'a', encoding='utf-8') as f:
        f.write(json.dumps(evt, ensure_ascii=False) + '\n')
    return evt


def reopen(root, card_id, by, reason):
    card = _load_one(root, card_id)
    _no_pending_revision(root,card)
    if card.type != 'requirement' or card.fm.get('workStatus') != 'closed':
        raise SystemExit('reopen 仅适用于已关闭需求')
    if card.status not in ('active', 'stale'):
        raise SystemExit('请先恢复已归档或废弃的卡片，再重新打开需求')
    cards, _ = loader.load_cards(root)
    lookup = loader.card_lookup(cards)
    parents = [c.id for c in cards if c.type == 'requirement' and c.fm.get('workStatus') == 'closed'
               and any(r.get('type') == 'contains' and r.get('targetId') == card.id for r in loader.resolve_relations(c, lookup))]
    if parents:
        raise SystemExit('请先重新打开已关闭父需求: ' + ', '.join(parents))
    fm = dict(card.fm)
    fm.update(status='draft', workStatus='open')
    fm.pop('closedAt', None)
    if 'requirementStage' in fm:fm['requirementStage']='proposal'
    new_hash = _write(root, card, fm, card.body)
    ev.append_event(root, ev.make_event(root, card, 'reopened', card.status, 'draft', by, reason, 'manual',
                                      before_hash=card.content_hash, after_hash=new_hash))
    _rebuild(root)
    return {'cardId': card.id, 'status': 'draft', 'workStatus': 'open'}
