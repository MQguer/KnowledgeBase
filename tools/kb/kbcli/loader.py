# -*- coding: utf-8 -*-
"""卡片/词表/schema/规则加载与内容指纹。"""
import hashlib
import json
import os
import re

import yaml


def read_text(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def find_root(explicit=None):
    if explicit:
        return os.path.abspath(explicit)
    cur = os.path.abspath(os.getcwd())
    for _ in range(6):
        if os.path.isdir(os.path.join(cur, 'packs')) and os.path.isdir(os.path.join(cur, 'core')):
            return cur
        cur = os.path.dirname(cur)
    return None


def parse_card(path):
    text = read_text(path)
    m = re.match(r'^---\n(.*?)\n---\n?(.*)$', text, re.S)
    if not m:
        return None, None, 'front-matter 缺失'
    try:
        fm = yaml.safe_load(m.group(1)) or {}
    except Exception as e:
        return None, None, 'front-matter 解析失败: %s' % e
    if not isinstance(fm, dict):
        return None, None, 'front-matter 必须是对象'
    return fm, m.group(2), None


def dump_card(fm, body):
    head = yaml.safe_dump(fm, allow_unicode=True, sort_keys=False, default_flow_style=False).strip()
    return '---\n%s\n---\n%s' % (head, body)


def canonical_hash(fm, body):
    payload = {
        'title': fm.get('title'),
        'type': fm.get('type'),
        'facets': fm.get('facets') or [],
        'summary': fm.get('summary'),
        'scope': fm.get('scope') or {},
        'refs': fm.get('refs') or {},
        'relations': fm.get('relations') or [],
        'body': body or '',
    }
    if fm.get('type') == 'requirement':
        payload.update(workStatus=fm.get('workStatus', 'open'), closedAt=str(fm['closedAt']) if fm.get('closedAt') else None)
    for key in ('prdRef', 'requirementStage', 'assignee', 'todoStatus', 'question', 'answer', 'answeredBy', 'resolutionNote', 'answerHistory'):
        if key in fm: payload[key] = fm[key]
    blob = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return 'sha256:' + hashlib.sha256(blob.encode('utf-8')).hexdigest()


def snapshot_hash(card):
    """Also cover evidence, aliases and search vocabulary without invalidating legacy approvals."""
    payload = json.dumps([card.fm, card.body], ensure_ascii=False, sort_keys=True, default=str)
    return 'sha256:' + hashlib.sha256(payload.encode('utf-8')).hexdigest()


def iter_card_paths(root):
    import glob
    base = os.path.join(root, 'packs')
    for p in sorted(glob.glob(os.path.join(base, '*', 'cards', '**', '*.md'), recursive=True)):
        yield p


class Card(object):
    def __init__(self, root, path, fm, body):
        self.project = None
        self.root = root
        self.path = path
        self.rel = os.path.relpath(path, root)
        fm = with_defaults(fm)
        self.fm = fm
        self.body = body
        self.id = fm.get('id')
        self.type = fm.get('type')
        self.status = fm.get('status')
        self.content_hash = canonical_hash(fm, body)

    @property
    def code_refs(self):
        return ((self.fm.get('refs') or {}).get('codeRefs') or [])

    @property
    def tests(self):
        return ((self.fm.get('refs') or {}).get('tests') or [])

    @property
    def relations(self):
        return self.fm.get('relations') or []

    @property
    def evidence_items(self):
        return ((self.fm.get('evidence') or {}).get('items') or [])


def load_cards(root):
    cards, errors = [], []
    for path in iter_card_paths(root):
        fm, body, err = parse_card(path)
        if err:
            errors.append({'path': os.path.relpath(path, root), 'error': err})
            continue
        if not isinstance(fm.get('id'), str) or not fm.get('id'):
            errors.append({'path': os.path.relpath(path, root), 'error': 'id 必须是非空字符串'})
            continue
        cards.append(Card(root, path, fm, body))
    return cards, errors


def card_lookup(cards):
    """Resolve current IDs and historical aliases without changing card contents."""
    by_id = {c.id: c for c in cards}
    lookup = dict(by_id)
    for c in by_id.values():
        for alias in c.fm.get('aliases') or []:
            lookup.setdefault(alias, c)
    return lookup


def resolve_relations(card, lookup):
    return [dict(r, targetId=lookup[r['targetId']].id) if r.get('targetId') in lookup else dict(r)
            for r in card.relations]


def load_vocab(root, pack=None):
    import glob
    out = {}
    for name in ('domains', 'modules', 'tags'):
        paths = glob.glob(os.path.join(root, 'packs', pack or '*', 'vocab', name + '.yaml'))
        if not paths:
            paths = [os.path.join(root, 'core', 'vocab', name + '.yaml')]
        vals = set()
        for p in paths:
            if os.path.exists(p):
                data = yaml.safe_load(read_text(p)) or {}
                vals.update(data.get('values') or [])
        out[name] = vals
    return out


def load_schema(root):
    p = os.path.join(root, 'core', 'schema', 'card.schema.yaml')
    return yaml.safe_load(read_text(p)) if os.path.exists(p) else None


def load_rules(root):
    p = os.path.join(root, 'core', 'lint', 'rules.yaml')
    if not os.path.exists(p):
        return []
    return (yaml.safe_load(read_text(p)) or {}).get('rules') or []


def load_pack(root):
    import glob
    packs = []
    for p in sorted(glob.glob(os.path.join(root, 'packs', '*', 'pack.yaml'))):
        try:
            packs.append((os.path.basename(os.path.dirname(p)), yaml.safe_load(read_text(p)) or {}))
        except Exception:
            pass
    return packs


def derive_confidence(fm):
    items = ((fm.get('evidence') or {}).get('items') or [])
    order = {'high': 0, 'medium': 1, 'low': 2}
    if any((i or {}).get('status') == 'stale' for i in items):
        base = 'low'
    else:
        kinds = {(i or {}).get('kind') for i in items if i.get('status') == 'valid'
                 and (i.get('kind') not in ('test', 'run') or not i.get('verification')
                      or (i.get('verification') == 'executed' and i.get('result') == 'passed' and i.get('verifiedAt')))}
        base = 'high' if {'test', 'code'} <= kinds else ('medium' if 'code' in kinds else 'low')
    over = fm.get('confidenceOverride')
    return max((base, over), key=lambda x: order[x]) if over in order else base


def with_defaults(fm):
    """工具补齐机械字段；不改写原卡片。"""
    import copy
    out = copy.deepcopy(fm)
    parts = str(out.get('id', '')).split('/')
    defaults = {'status': 'draft', 'revision': 1, 'version': '1.0.0',
                'schemaVersion': '1.0.0', 'acl': 'internal', 'reviewIntervalDays': 180,
                'scope': {'products': [], 'environments': ['all'], 'periodTypes': []}}
    if len(parts) == 4:
        defaults.update(domain=parts[1], module=parts[2])
    if out.get('type') == 'requirement':
        defaults['workStatus'] = 'open'
    if out.get('type') == 'todo':
        defaults['todoStatus'] = 'open'
    for k, v in defaults.items():
        out.setdefault(k, v)
    return out


def source_hash(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def repo_mapping(root, repo_root=None, explicit=None):
    """本地配置优先于自动发现；相对路径相对于知识基座。"""
    from .symbols import discover_repos
    mapping = discover_repos(repo_root or os.path.dirname(root), explicit)
    cfg = os.path.join(root, 'repos.local.yaml')
    if os.path.exists(cfg):
        data = yaml.safe_load(read_text(cfg)) or {}
        for name, path in (data.get('repos') or {}).items():
            mapping[name] = os.path.abspath(os.path.join(root, path))
    for item in explicit or []:
        name, path = item.split('=', 1)
        mapping[name] = os.path.abspath(path)
    return mapping
