# -*- coding: utf-8 -*-
"""kb lint：schema + 本地规则 + 符号解析 + 索引一致性。"""
import datetime
import json
import os
import re

import yaml

from . import loader
from . import events as ev
from . import overlay as kb_overlay
from . import index as kb_index

SECTIONS = {
    'todo': ['## 待澄清问题', '## 处理记录'],
    'rule': ['## 结论', '## 依据', '## 反例', '## 怎么校验'],
    'interface': ['## 契约', '## 内部执行逻辑', '## 边界与兼容'],
    'flow': ['## 链路步骤', '## 事务边界', '## 失败与回滚'],
    'concept': ['## 定义', '## 边界', '## 与相近概念的区别'],
    'pitfall': ['## 现象', '## 根因', '## 排查路径', '## 方案', '## 影响', '## 验证'],
    'module': ['## 模块说明', '## 模块边界'],
    'requirement': ['## 需求说明', '## 验收与完成总结'],
    'decision': ['## 背景', '## 备选方案', '## 取舍', '## 后续影响'],
}
STRONG = {'rule': {'method', 'config'}, 'interface': {'method', 'api'}, 'flow': {'method'},
          'concept': {'table', 'method'}, 'pitfall': {'method', 'log-key'}, 'decision': set()}
FORBIDDEN = [(r'\.java:\d+', 'java 行号'), (r'第\d+行', '行号'), (r'Change ID', 'Change ID'),
             (r'\.changes/', 'change 路径'), (r'/Users/', '绝对路径')]
# 卡片只介绍自身主题：跨模块路标与分析过程属于写作噪声，只提示不阻断
CROSS_MODULE = [(r'见子模块', '指向子模块的说明'),
                (r'详见[^。；\n]{0,8}模块', '指向其他模块的说明'),
                (r'参见[^。；\n]{0,8}模块卡', '指向其他模块卡片的说明'),
                (r'分析过程', '分析过程描述'),
                (r'见[^。；\n]{0,10}(规则卡|模块卡|卡片)', '指向其他卡片的说明')]
STATES = ['draft', 'active', 'stale', 'deprecated', 'archived']


class Issue(object):
    def __init__(self, rule, severity, card, message, fix=''):
        self.rule = rule
        self.severity = severity
        self.card = card
        self.message = message
        self.fix = fix

    def as_dict(self):
        return {'rule': self.rule, 'severity': self.severity, 'card': self.card,
                'message': self.message, 'fix': self.fix}


def _now():
    return datetime.date.today()


def _sections_ok(body, typ):
    out = []
    for sec in SECTIONS.get(typ, []):
        idx = body.find(sec)
        if idx < 0:
            out.append((sec, 'missing'))
            continue
        nxt = body.find('\n## ', idx + len(sec))
        content = body[idx + len(sec):nxt if nxt > 0 else len(body)].strip()
        if not content:
            out.append((sec, 'empty'))
    return out


def _schema_issues(fm, schema, cid, out):
    try:
        from jsonschema import Draft7Validator, FormatChecker
    except Exception:
        out.append(Issue('KB-SCHEMA', 'error', cid, '缺少必要依赖 jsonschema，无法校验', 'pip install jsonschema'))
        return
    v = Draft7Validator(schema, format_checker=FormatChecker())
    for e in sorted(v.iter_errors(json.loads(json.dumps(fm, default=str))), key=lambda x: list(x.path)):
        path = '/'.join(str(p) for p in e.path) or '<root>'
        rule = 'KB-SCHEMA'
        if e.validator == 'required':
            rule = 'KB-STR-001'
        elif e.validator == 'enum':
            rule = 'KB-STR-003'
        elif e.validator == 'pattern':
            if 'id' in path:
                rule = 'KB-STR-005'
            elif 'version' in path:
                rule = 'KB-STR-006'
        elif e.validator == 'maxLength':
            rule = 'KB-SIZE-001' if 'title' in path else ('KB-SIZE-002' if 'summary' in path else 'KB-SCHEMA')
        elif e.validator == 'additionalProperties':
            rule = 'KB-STR-002'
        out.append(Issue(rule, 'error', cid, '%s: %s' % (path, e.message)))


def _check_alias(cards, out):
    ids = {c.id for c in cards}
    owner = {}
    for c in cards:
        for a in (c.fm.get('aliases') or []):
            if a in ids:
                out.append(Issue('KB-IDX-002', 'error', c.id, 'alias 与已存在卡片 id 冲突: %s' % a))
            if a in owner and owner[a] != c.id:
                out.append(Issue('KB-IDX-002', 'error', c.id, 'alias 被多张卡使用: %s' % a))
            owner[a] = c.id
    # 成环检测
    for start in owner:
        seen, cur = set(), start
        while cur in owner:
            if cur in seen:
                out.append(Issue('KB-IDX-002', 'error', owner[start], 'alias 成环: %s' % start))
                break
            seen.add(cur)
            cur = owner[cur]
    return owner


def _check_relations(cards, known, out):
    by_id = loader.card_lookup(cards)
    edges = {}
    contains_edges = {}
    for c in cards:
        seen = set()
        for rel in loader.resolve_relations(c, by_id):
            tid = rel.get('targetId')
            key = (rel.get('type'), tid)
            if rel.get('type') in ('contains', 'involves'):
                if key in seen:
                    out.append(Issue('KB-REL-005', 'error', c.id, '重复聚合关系: %s' % tid))
                seen.add(key)
                if tid == c.id:
                    out.append(Issue('KB-REL-005', 'error', c.id, '聚合不能自引用'))
                if c.type not in ('module', 'requirement') or (rel['type'] == 'involves' and c.type != 'requirement'):
                    out.append(Issue('KB-REL-005', 'error', c.id, '聚合关系来源类型不合法'))
            if tid not in known:
                out.append(Issue('KB-REL-001', 'error', c.id, '关系目标不存在: %s' % tid))
                continue
            typ = rel.get('type')
            if typ == 'contains':
                contains_edges.setdefault(c.id, set()).add(tid)
                if c.type == 'requirement' and by_id.get(tid) and by_id[tid].type != 'requirement':
                    out.append(Issue('KB-REL-005', 'error', c.id, 'contains 必须指向子需求；参考资料请用 involves'))
            if typ in ('dependsOn', 'refines', 'supersedes'):
                edges.setdefault(c.id, set()).add(tid)
            if typ == 'supersedes':
                t = by_id.get(tid)
                if t and t.status not in ('deprecated', 'archived'):
                    out.append(Issue('KB-REL-003', 'error', c.id, 'supersedes 目标状态非法: %s=%s' % (tid, t.status)))
            if typ == 'contradicts':
                t = by_id.get(tid)
                back = [r for r in (loader.resolve_relations(t, by_id) if t else []) if r.get('type') == 'contradicts' and r.get('targetId') == c.id]
                if not back:
                    out.append(Issue('KB-REL-004', 'error', c.id, 'contradicts 未双向: %s' % tid))
    color = {}

    def dfs(u, stack):
        color[u] = 1
        for v in edges.get(u, ()):
            if color.get(v) == 1:
                out.append(Issue('KB-REL-002', 'error', u, '关系成环: %s' % ' -> '.join(stack + [v])))
            elif color.get(v) is None:
                dfs(v, stack + [v])
        color[u] = 2

    for graph in (edges, contains_edges):
        edges = graph
        color.clear()
        for n in list(edges):
            if color.get(n) is None:
                dfs(n, [n])
    def check_depth(cid, chain):
        if cid in chain:return
        if len(chain)>=3:
            out.append(Issue('KB-REL-006', 'error', cid, 'PRD 需求包含层级不能超过三层'))
            return
        for child in contains_edges.get(cid, ()):
            if by_id.get(child) and by_id[child].type=='requirement':check_depth(child,chain|{cid})
    for c in cards:
        if c.type=='requirement' and c.fm.get('prdRef'):check_depth(c.id,set())
    from .aggregate import open_children
    for c in cards:
        if c.type == 'requirement' and c.fm.get('workStatus') == 'closed' and open_children(c, by_id):
            out.append(Issue('KB-STATE-004', 'error', c.id, '已关闭需求仍有未关闭子需求'))


def _check_refs(card, symbols, out):
    kinds = {(r or {}).get('kind') for r in card.code_refs}
    t = card.type
    # A documented policy or process may have no implementation at all.
    documented = not kinds and t != 'interface' and any(
        e.get('kind') == 'doc' and e.get('status') == 'valid' and e.get('ref', '').strip()
        for e in card.evidence_items)
    if STRONG.get(t) and not documented and not kinds & STRONG[t]:
        out.append(Issue('KB-REF-003', 'error', card.id,
                         '缺少强引用（需要 %s）' % sorted(STRONG[t]),
                         '补实际代码引用' if t == 'interface' or kinds else '补实际代码引用或有效的文档依据'))
    if len(card.code_refs) > 12:
        out.append(Issue('KB-SIZE-003', 'warn', card.id, 'codeRefs 超过 12 个，考虑拆分'))
    for test in card.tests:
        if not re.match(r'^[A-Za-z0-9_$]+#[A-Za-z0-9_$]+$', test):
            out.append(Issue('KB-REF-005', 'error', card.id, 'tests 格式非法: %s' % test))
    if symbols is None:
        return
    for r in card.code_refs:
        repo, kind, ref = (r or {}).get('repo'), (r or {}).get('kind'), (r or {}).get('ref')
        if not kind or not ref:
            out.append(Issue('KB-REF-002', 'error', card.id, '引用缺少 kind/ref'))
            continue
        ok, reason = symbols.resolve(repo, kind, ref)
        if ok is False:
            out.append(Issue('KB-REF-004', 'error', card.id, '引用无法解析: %s（%s）' % (ref, reason)))
        elif ok is None:
            out.append(Issue('KB-REF-004', 'warn', card.id, '引用未校验: %s（%s）' % (ref, reason)))
    for test in card.tests:
        if '#' not in test:
            continue
        cls, meth = test.split('#', 1)
        ok, reason = symbols.resolve(None, 'method', '%s#%s' % (cls, meth))
        if ok is False:
            out.append(Issue('KB-REF-006', 'error', card.id, '测试不存在: %s（%s）' % (test, reason)))


def _check_evidence(card, out):
    items = card.evidence_items
    if not items:
        out.append(Issue('KB-EVD-001', 'error' if card.status == 'active' else 'warn', card.id, 'evidence.items 为空'))
    base = loader.derive_confidence(card.fm)
    declared = card.fm.get('confidence')
    if declared and declared != base:
        out.append(Issue('KB-EVD-003', 'error', card.id,
                         'confidence 声明 %s，期望 %s' % (declared, base)))
    over = card.fm.get('confidenceOverride')
    order = {'high': 0, 'medium': 1, 'low': 2}
    unmodified = dict(card.fm); unmodified.pop('confidenceOverride', None)
    if over in order and order[over] < order[loader.derive_confidence(unmodified)]:
        out.append(Issue('KB-EVD-004', 'error', card.id, 'confidenceOverride 不能高于推导值'))


def _check_state(card, out):
    st = card.status
    if st == 'active' and not (card.fm.get('reviewers') or []):
        out.append(Issue('KB-STATE-001', 'error', card.id, 'active 缺少 reviewers'))
    if st == 'deprecated' and not (card.fm.get('supersedes') or card.fm.get('mergedInto') or card.fm.get('splitInto') or card.fm.get('replacedBy')):
        out.append(Issue('KB-STATE-003', 'error', card.id, 'deprecated 缺少替代目标'))
    if st == 'active':
        evs = ev.read_events(card.root, card.id, card.project)
        if not any(e.get('op') == 'reviewed' and e.get('result') == 'approve' for e in evs):
            out.append(Issue('KB-STATE-002', 'error', card.id, 'active 缺少人工评审事件（reviewed/approve）'))


def _check_time(card, out):
    vf, vu = card.fm.get('validFrom'), card.fm.get('validUntil')
    if vf and vu and str(vu) < str(vf):
        out.append(Issue('KB-TIME-002', 'error', card.id, 'validUntil 早于 validFrom'))
    last = card.fm.get('lastReviewedAt')
    days = card.fm.get('reviewIntervalDays') or 180
    if last:
        try:
            due = datetime.date.fromisoformat(str(last)) + datetime.timedelta(days=int(days))
            if due < _now() and card.status in ('active', 'stale'):
                out.append(Issue('KB-TIME-001', 'warn', card.id, '复审逾期: %s' % due))
        except Exception:
            pass


def _check_body(card, out):
    excerpt = card.type == 'concept' and not card.code_refs and any(
        e.get('kind') == 'doc' and e.get('ref', '').startswith('materials/') for e in card.evidence_items)
    for sec, why in ([] if excerpt and card.body.strip() else _sections_ok(card.body, card.type)):
        out.append(Issue('KB-BODY-001', 'warn', card.id, '%s %s' % (sec, '缺失' if why == 'missing' else '为空')))
    for pat, label in FORBIDDEN:
        if re.search(pat, card.body):
            out.append(Issue('KB-BODY-002', 'error', card.id, '正文含%s' % label))
    for pat, label in CROSS_MODULE:
        if re.search(pat, card.body):
            out.append(Issue('KB-BODY-003', 'warn', card.id, '正文含%s；卡片应只介绍本主题' % label))
    for m in re.finditer(r'```[^\n]*\n(.*?)```', card.body, re.S):
        if len([l for l in m.group(1).splitlines() if l.strip()]) > 20:
            out.append(Issue('KB-BODY-002', 'error', card.id, '代码块超过 20 行'))


def _check_vocab(card, vocab, out):
    if vocab['domains'] and card.fm.get('domain') not in vocab['domains']:
        out.append(Issue('KB-VOC-001', 'error', card.id, 'domain 未登记: %s' % card.fm.get('domain')))
    if vocab['modules'] and card.fm.get('module') not in vocab['modules']:
        out.append(Issue('KB-VOC-002', 'error', card.id, 'module 未登记: %s' % card.fm.get('module')))
    for tag in (card.fm.get('tags') or []):
        if tag not in vocab['tags']:
            out.append(Issue('KB-VOC-003', 'warn', card.id, 'tag 未登记: %s' % tag))


def _check_index(root, cards, meta, out):
    packs = kb_index._packs(root)
    for prefix, pack in packs.items():
        items = [c for c in cards if c.id.split('/')[0] == prefix]
        base = os.path.join(pack['dir'], 'generated')
        try:
            forward = yaml.safe_load(loader.read_text(os.path.join(base, 'index.yaml')))['forward']
            reverse = yaml.safe_load(loader.read_text(os.path.join(base, 'reverse.yaml')))['reverse']
            aliases = yaml.safe_load(loader.read_text(os.path.join(base, 'alias.yaml')))['aliases']
        except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError):
            out.append(Issue('KB-IDX-001', 'error', prefix, '索引缺失/损坏，请执行 kb index'))
            continue
        expected, rev, als = kb_index.card_indexes(items, meta)
        if forward != expected or reverse != rev or aliases != als:
            out.append(Issue('KB-IDX-001', 'error', prefix, 'forward/hash/reverse/alias 不一致，请执行 kb index'))
    for c in cards:
        evs = ev.read_events(root, c.id, c.project)
        if evs and evs[-1].get('afterHash') and evs[-1]['afterHash'] != c.content_hash:
            out.append(Issue('KB-IDX-003', 'error', c.id, '内容与最近事件不一致，请重新评审'))


def run_lint(root, cards, symbols=None, check_index=False, project=None, legacy_patches=False):
    schema = loader.load_schema(root)
    if not schema:
        return [Issue('KB-SCHEMA', 'error', '-', '缺少 card.schema.yaml，请修复安装目录')]
    cards, meta = kb_overlay.resolve_cards(root, cards, project, legacy_patches)
    out, seen = [], set()
    for iss in meta['issues']:
        out.append(Issue(iss['rule'], iss.get('severity', 'error'), iss['card'], iss['message']))
    for c in cards:
        if c.id in seen:
            out.append(Issue('KB-IDX-002', 'error', c.id, '重复 id：%s' % c.rel))
        seen.add(c.id)
        if schema:
            _schema_issues(c.fm, schema, c.id, out)
    if any(i.severity == 'error' for i in out):
        return out
    alias_owner = _check_alias(cards, out)
    vocabularies = {}
    known = {c.id for c in cards} | set(alias_owner)
    for c in cards:
        if c.type in (c.fm.get('facets') or []):
            out.append(Issue('KB-STR-004', 'error', c.id, 'facets 含 type 自身'))
        pack = c.rel.split(os.sep)[1] if c.rel.startswith('packs' + os.sep) else None
        if pack not in vocabularies:
            vocabularies[pack] = loader.load_vocab(root, pack)
        _check_vocab(c, vocabularies[pack], out)
        _check_body(c, out)
        _check_refs(c, symbols, out)
        _check_evidence(c, out)
        _check_state(c, out)
        _check_time(c, out)
    _check_relations(cards, known, out)
    if check_index:
        _check_index(root, cards, meta, out)
    return out


def summarize(issues):
    return {
        'errors': sum(1 for i in issues if i.severity == 'error'),
        'warnings': sum(1 for i in issues if i.severity == 'warn'),
    }
