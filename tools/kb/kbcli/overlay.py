# -*- coding: utf-8 -*-
"""overlay：整卡覆盖 + 字段级 patch 的解析与合并。"""
import glob
import os

import yaml

from . import loader

SEMVER = r'^[0-9]+\.[0-9]+\.[0-9]+$'


def _packs_cards(root):
    out = {}
    for p in glob.glob(os.path.join(root, 'packs', '*', 'cards', '**', '*.md'), recursive=True):
        fm, body, err = loader.parse_card(p)
        if fm and fm.get('id'):
            out[fm['id']] = (fm, body, os.path.relpath(p, root))
    return out


def load_overlays(root, project=None):
    """返回 {overrides: {id: card}, patches: {id: [patch]}, issues: []}"""
    overrides, patches, issues = {}, {}, []
    projects = [os.path.join(root, 'overlays', project)] if project else []
    for proj in projects:
        proj_name = os.path.basename(proj)
        for p in sorted(glob.glob(os.path.join(proj, 'cards', '**', '*.md'), recursive=True)):
            fm, body, err = loader.parse_card(p)
            rel = os.path.relpath(p, root)
            if err or not fm:
                issues.append({'rule': 'KB-OVL-001', 'card': rel, 'message': 'overlay 卡解析失败: %s' % err})
                continue
            base = fm.get('overrideOf')
            if base and fm.get('id') != base:
                issues.append({'rule': 'KB-OVL-001', 'card': rel, 'message': 'id 必须等于 overrideOf'})
                continue
            if not base:
                issues.append({'rule': 'KB-OVL-001', 'card': rel, 'message': '缺少 overrideOf'})
                continue
            if base in overrides:
                issues.append({'rule': 'KB-OVL-003', 'card': rel, 'message': '同一卡片存在多个整卡覆盖'})
            overrides[base] = {'project': proj_name, 'fm': fm, 'body': body, 'path': rel}
        for p in sorted(glob.glob(os.path.join(proj, 'patches', '*.yaml'))):
            rel = os.path.relpath(p, root)
            try:
                data = yaml.safe_load(loader.read_text(p)) or {}
            except Exception as e:
                issues.append({'rule': 'KB-OVL-002', 'card': rel, 'message': 'patch 解析失败: %s' % e})
                continue
            target = data.get('patchOf')
            if not target:
                issues.append({'rule': 'KB-OVL-002', 'card': rel, 'message': '缺少 patchOf'})
                continue
            for k in list(data.get('set') or {}) + list(data.get('append') or {}) + list(data.get('unset') or []):
                if k.split('.')[0].split('[')[0] in ('id', 'type', 'version', 'schemaVersion', 'revision', 'contentHash'):
                    issues.append({'rule': 'KB-OVL-002', 'card': rel, 'message': 'patch 修改禁用字段: %s' % k})
            patches.setdefault(target, []).append({'project': proj_name, 'file': rel, 'data': data})
    return {'overrides': overrides, 'patches': patches, 'issues': issues}


def _deep_set(fm, path, value):
    parts = path.split('.')
    cur = fm
    for p in parts[:-1]:
        if p not in cur or not isinstance(cur[p], dict):
            cur[p] = {}
        cur = cur[p]
    cur[parts[-1]] = value


def _delete(fm, path):
    parts = path.split('.')
    cur = fm
    for p in parts[:-1]:
        if not isinstance(cur.get(p), dict):
            return
        cur = cur[p]
    cur.pop(parts[-1], None)


def apply_patch(fm, patch):
    """返回 (new_fm, applied_keys, errors)。只处理 front-matter 字段。"""
    import copy
    fm = copy.deepcopy(fm)
    errors, applied = [], []
    for path, val in (patch.get('set') or {}).items():
        _deep_set(fm, path, val)
        applied.append('set:' + path)
    for path, val in (patch.get('append') or {}).items():
        parts = path.split('.')
        cur = fm
        ok = True
        for p in parts[:-1]:
            if not isinstance(cur.get(p), dict):
                cur[p] = {}
            cur = cur[p]
        key = parts[-1]
        if not isinstance(cur.get(key), list):
            errors.append('append 目标不是数组: %s' % path)
            ok = False
        else:
            cur[key] = list(cur[key]) + (val if isinstance(val, list) else [val])
        if ok:
            applied.append('append:' + path)
    for path in (patch.get('unset') or []):
        _delete(fm, path)
        applied.append('unset:' + path)
    return fm, applied, errors


def resolve_cards(root, cards, project=None, legacy_patches=False):
    """把 overlay 覆盖/补丁合入卡片，返回 (resolved_cards, meta)。

    resolved_cards: 仍为 Card 列表，但 fm/body 是合并后的视图（path 指向 pack 原文件）。
    meta: {overrides: {id: project}, patchedBy: {id: [files]}, issues: []}
    """
    ov = load_overlays(root, project)
    resolved, meta = [], {'overrides': {}, 'patchedBy': {}, 'issues': list(ov['issues'])}
    known = {c.id for c in cards}
    for target in set(ov['overrides']) | set(ov['patches']):
        if target not in known:
            meta['issues'].append({'rule': 'KB-OVL-001', 'card': target, 'message': 'overlay 目标不存在'})
    for c in cards:
        fm, body = c.fm, c.body
        if c.id in ov['overrides']:
            o = ov['overrides'][c.id]
            if o['fm'].get('type') != fm.get('type'):
                meta['issues'].append({'rule': 'KB-OVL-001', 'card': c.id, 'message': 'overrideOf 类型不一致'})
            else:
                fm, body = loader.with_defaults(o['fm']), o['body']
                meta['overrides'][c.id] = o['project']
        patches = ov['patches'].get(c.id, [])
        if patches and (not legacy_patches or c.id in meta['overrides']):
            meta['issues'].append({'rule': 'KB-OVL-LEGACY', 'severity': 'warn', 'card': c.id,
                                   'message': '字段 patch 未应用（需 --legacy-patches，且不得同时存在整卡覆盖）'})
            patches = []
        for p in patches:
            data = p['data']
            if data.get('baseVersion') and fm.get('version') and str(data['baseVersion']) != str(fm.get('version')):
                meta['issues'].append({'rule': 'KB-OVL-004', 'card': c.id,
                                       'message': 'patch baseVersion=%s 与卡片 version=%s 不一致（%s）'
                                                  % (data.get('baseVersion'), fm.get('version'), p['file'])})
                continue
            blocked = ('id', 'type', 'version', 'schemaVersion', 'revision', 'contentHash')
            paths = list(data.get('set') or {}) + list(data.get('append') or {}) + list(data.get('unset') or [])
            if any(k.split('.')[0].split('[')[0] in blocked or '[' in k for k in paths):
                meta['issues'].append({'rule': 'KB-OVL-002', 'card': c.id, 'message': 'patch 修改禁用字段或使用不支持的数组下标'})
                continue
            candidate, applied, errors = apply_patch(fm, data)
            schema = loader.load_schema(root)
            if schema:
                from jsonschema import Draft7Validator
                errors.extend(e.message for e in Draft7Validator(schema).iter_errors(candidate))
            for e in errors:
                meta['issues'].append({'rule': 'KB-OVL-002', 'card': c.id, 'message': e})
            if errors:
                continue
            fm = candidate
            meta['patchedBy'].setdefault(c.id, []).append(p['file'])
        if fm is c.fm and body is c.body:
            resolved.append(c)
            continue
        path = os.path.join(root, ov['overrides'][c.id]['path']) if c.id in meta['overrides'] else c.path
        tc = loader.Card(c.root, path, fm, body)
        tc.project = project
        tc.content_hash = loader.canonical_hash(fm, body)
        resolved.append(tc)
    return resolved, meta
