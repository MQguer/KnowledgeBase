# -*- coding: utf-8 -*-
"""kb index / kb audit：正向/反向/别名/队列/指标 + 变更影响分析。"""
import datetime
import json
import os
import re
import subprocess

import yaml

from . import events as ev
from . import loader

def _norm_ref(kind, ref):
    ref = (ref or '').strip()
    if kind == 'method':
        ref = re.sub(r'\(.*\)$', '', ref)
    elif kind == 'table':
        ref = ref.lower()
    elif kind == 'api':
        parts = ref.split()
        if len(parts) == 2:
            ref = parts[0].upper() + ' ' + parts[1]
    elif kind in ('component', 'sql'):
        ref = re.sub(r'\.(tsx?|jsx?|java)$', '', ref)
    return ref


def reverse_key(repo, kind, ref):
    return '%s#%s#%s' % (repo or '', kind, _norm_ref(kind, ref))


def _packs(root):
    import glob
    out = {}
    for p in glob.glob(os.path.join(root, 'packs', '*')):
        if not os.path.isdir(p):
            continue
        name = os.path.basename(p)
        prefix = name
        cfg = os.path.join(p, 'pack.yaml')
        if os.path.exists(cfg):
            try:
                meta = yaml.safe_load(loader.read_text(cfg)) or {}
                prefix = meta.get('idPrefix') or meta.get('name') or name
                name = meta.get('name') or name
            except Exception:
                pass
        out[prefix] = {'dir': p, 'name': name}
    return out


def _pack_of(card):
    return (card.id or '').split('/')[0]


def _usage_events(root):
    import glob as _glob
    out = []
    for p in _glob.glob(os.path.join(root, 'events', 'usage', '*.jsonl')):
        try:
            with open(p, encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            out.append(json.loads(line))
                        except Exception:
                            pass
        except Exception:
            pass
    return out


def build_index(root, cards, symbols=None, overlay_meta=None):
    packs = _packs(root)
    now = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
    commit = ev.git_commit(root)
    by_pack = {}
    for c in cards:
        by_pack.setdefault(_pack_of(c), []).append(c)
    all_metrics = _build_metrics(cards, {}, root, symbols)
    results = {}
    for pack in packs:
        items = by_pack.get(pack, [])
        pack_dir = packs[pack]['dir']
        out_dir = os.path.join(pack_dir, 'generated')
        os.makedirs(out_dir, exist_ok=True)
        forward, reverse, aliases = card_indexes(items, overlay_meta or {})
        queue = _build_queue(items)
        metrics = {c.id: all_metrics[c.id] for c in items}
        manifest = {
            'indexVersion': 1,
            'schemaVersion': '1.0.0',
            'pack': pack,
            'packVersion': _pack_version(pack_dir),
            'generatedAt': now,
            'sourceCommit': commit,
            'parseWarnings': [],
        }
        _dump(os.path.join(out_dir, 'index.yaml'),
              {'manifest': manifest, 'forward': forward, 'counts': {'cards': len(items)}})
        _dump(os.path.join(out_dir, 'reverse.yaml'), {'reverse': reverse})
        _dump(os.path.join(out_dir, 'alias.yaml'), {'aliases': aliases})
        _dump(os.path.join(out_dir, 'queue.yaml'), {'queue': queue})
        _dump(os.path.join(out_dir, 'metrics.yaml'), {'metrics': metrics})
        results[pack] = {'cards': len(items), 'refs': len(reverse), 'queue': len(queue)}
    return results


def _pack_version(pack_dir):
    p = os.path.join(pack_dir, 'pack.yaml')
    if os.path.exists(p):
        try:
            return (yaml.safe_load(loader.read_text(p)) or {}).get('version')
        except Exception:
            return None
    return None


def _dump(path, data):
    with open(path, 'w', encoding='utf-8') as f:
        yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False)


def _build_queue(cards):
    out = []
    today = datetime.date.today()
    for c in cards:
        if c.status == 'active':
            evs = ev.read_events(c.root, c.id, c.project)
            if not any(e.get('op') == 'reviewed' and e.get('result') == 'approve' for e in evs):
                out.append({'cardId': c.id, 'reason': 'activeNoReview', 'since': str(today),
                            'assignee': c.fm.get('owner'), 'detail': 'active 但缺少人工评审事件'})
        until = c.fm.get('validUntil')
        if until and str(until) < today.isoformat() and c.status in ('active', 'stale'):
            out.append({'cardId': c.id, 'reason': 'validityExpired', 'since': str(until), 'assignee': c.fm.get('owner')})
        last = c.fm.get('lastReviewedAt')
        if last and c.status in ('active', 'stale'):
            try:
                due = datetime.date.fromisoformat(str(last)) + datetime.timedelta(
                    days=int(c.fm.get('reviewIntervalDays') or 180))
                if due < today:
                    out.append({'cardId': c.id, 'reason': 'reviewOverdue', 'since': str(due),
                                'assignee': c.fm.get('owner'), 'detail': 'nextReviewAt 已过期'})
            except Exception:
                pass
        for rel in c.relations:
            if rel.get('type') == 'contradicts':
                out.append({'cardId': c.id, 'reason': 'conflict', 'since': str(today),
                            'assignee': c.fm.get('owner'), 'detail': '与 %s 冲突' % rel.get('targetId')})
        evs = ev.read_events(c.root, c.id, c.project)
        if evs and evs[-1].get('afterHash') and evs[-1]['afterHash'] != c.content_hash:
            out.append({'cardId': c.id, 'reason': 'untracedChange', 'since': str(today),
                        'assignee': c.fm.get('owner'), 'detail': '内容哈希与最近事件不一致'})
    return out


def _build_metrics(cards, reverse, root=None, symbols=None):
    usage = _usage_events(root) if root else []
    cutoff = datetime.datetime.now().astimezone() - datetime.timedelta(days=30)
    lookup = loader.card_lookup(cards)
    uses = {}
    for e in usage:
        try:
            at = datetime.datetime.fromisoformat(str(e.get('at')).replace('Z', '+00:00'))
            if at >= cutoff and e['cardId'] in lookup:
                cid = lookup[e['cardId']].id
                uses[cid] = uses.get(cid, 0) + (2 if e.get('kind') == 'cite' else 1)
        except (ValueError, TypeError, KeyError):
            continue
    inbound = {}
    for c in cards:
        for target in {r.get('targetId') for r in loader.resolve_relations(c,lookup)}:
            inbound[target] = inbound.get(target, 0) + 1
    return {c.id: {'usage30Days': uses.get(c.id, 0), 'inboundLinks': inbound.get(c.id, 0),
                   'codeRefs': len(c.code_refs), 'confidence': loader.derive_confidence(c.fm),
                   'status': c.status, 'signals': {'U': uses.get(c.id, 0)}} for c in cards}


def card_indexes(cards, meta=None):
    meta = meta or {}
    forward, reverse, aliases = {}, {}, {}
    for c in cards:
        forward[c.id] = {'type': c.type, 'status': c.status, 'contentHash': c.content_hash,
                         'refs': c.code_refs, 'relations': c.relations, 'path': c.rel,
                         'overrides': (meta.get('overrides') or {}).get(c.id),
                         'patchedBy': (meta.get('patchedBy') or {}).get(c.id, [])}
        if c.fm.get('prdRef'):
            forward[c.id]['prdRef']=c.fm['prdRef']
        if c.type == 'todo':
            forward[c.id]['todoStatus']=c.fm.get('todoStatus')
        if c.type == 'requirement':
            forward[c.id].update(workStatus=c.fm.get('workStatus'), closedAt=c.fm.get('closedAt'))
        for r in c.code_refs:
            k = reverse_key(r.get('repo'), r.get('kind'), r.get('ref'))
            ids = reverse.setdefault(k, {'cardsByType': {}})['cardsByType'].setdefault(c.type, [])
            if c.id not in ids:
                ids.append(c.id)
        for alias in c.fm.get('aliases') or []:
            aliases[alias] = c.id
    return forward, reverse, aliases


def _git_changed(root):
    try:
        result = subprocess.run(['git', '-C', root, 'status', '--porcelain', '-z', '--untracked-files=all'],
                                capture_output=True, text=True, timeout=8)
        if result.returncode:
            return None
        tokens, files, i = result.stdout.split('\0'), [], 0
        while i < len(tokens):
            token = tokens[i]; i += 1
            if not token:
                continue
            files.append(token[3:])
            if 'R' in token[:2] or 'C' in token[:2]:
                if i < len(tokens):
                    files.append(tokens[i]); i += 1
        return files
    except (OSError, subprocess.TimeoutExpired):
        return None


def _snapshot_path(root, card_id):
    return os.path.join(root, 'generated', 'snapshots', card_id.replace('/', '__') + '.md')


def changed_paths(repo, revision_range=None):
    if revision_range is None:
        return _git_changed(repo)
    result = subprocess.run(['git','-C',repo,'diff','--name-only','--no-renames','-z',
                             '--end-of-options',revision_range,'--'], capture_output=True)
    if result.returncode:
        raise ValueError(f'无法读取 {repo} 的提交范围 {revision_range}，请核对分支或提交')
    return [os.fsdecode(p) for p in result.stdout.split(b'\0') if p]


def audit_changed(root, cards, changed_files=None, repos=None, changes_by_repo=None):
    if repos:
        from .symbols import SymbolIndex
        symbols = SymbolIndex(repos).build()
        changes = changes_by_repo if changes_by_repo is not None else {name: _git_changed(path) for name, path in repos.items()}
        hits = []
        for c in cards:
            matched = set()
            refs = set()
            for ref in c.code_refs:
                for name in ([ref.get('repo')] if ref.get('repo') else repos):
                    if name not in repos:
                        continue
                    paths = symbols.ref_files(name, ref.get('kind'), ref.get('ref'))
                    for f in changes.get(name) or []:
                        deleted_java = ref.get('kind') in ('class', 'method') and os.path.basename(f) == str(ref.get('ref', '')).split('#')[0] + '.java'
                        if f in paths or deleted_java:
                            matched.add(name + ':' + f)
                            refs.add(name + ':' + ref.get('ref',''))
            if matched:
                hits.append({'cardId': c.id, 'title':c.fm.get('title'), 'files':sorted(matched),
                             'refs':sorted(refs),'conclusion':c.fm.get('summary','')})
        return hits
    files = changed_files
    if files is None:
        # 非 Git 环境：以“上次评审快照”为基线判断变化
        hits = []
        for c in cards:
            name = ((c.project + '__') if c.project else '') + c.id.replace('/', '__') + '.md'
            snap = os.path.join(root, 'generated', 'snapshots', name)
            if os.path.exists(snap):
                try:
                    old = loader.read_text(snap)
                    cur = loader.read_text(c.path)
                    if old != cur:
                        hits.append({'cardId': c.id, 'files': ['(与上次评审快照不同)']})
                except Exception:
                    pass
        return hits
    hits = []
    for c in cards:
        matched = []
        refs = set()
        for r in c.code_refs:
            ref = (r or {}).get('ref') or ''
            token = ref.split('#')[0]
            token = token.split('/')[-1]
            token = re.sub(r'\.(java|xml|tsx?|jsx?)$', '', token)
            for f in files:
                base = os.path.basename(f)
                if token and (token in base or token in f):
                    matched.append(f)
                    refs.add(ref)
        if matched:
            hits.append({'cardId': c.id, 'title': c.fm.get('title'), 'files': sorted(set(matched)),
                         'refs':sorted(refs), 'match':'filename', 'conclusion':c.fm.get('summary','')})
    return hits
