"""Replay actual questions against live knowledge and isolated candidate revisions."""
import datetime
import hashlib
import json
from pathlib import Path
import uuid

from . import feedback, knowledge, loader, retrieval, revisions

FILTERS = {'product': 'product', 'module': 'module', 'periodType': 'period', 'environment': 'environment',
           'requirement': 'requirement', 'type': 'kind', 'workStatus': 'work_status', 'intent': 'intent'}


def timestamp():
    return datetime.datetime.now().astimezone().isoformat(timespec='seconds')


def canonical(lookup, ids):
    if any(cid not in lookup for cid in ids):
        raise ValueError('测试引用的卡片不存在或不可见')
    return list(dict.fromkeys(lookup[cid].id for cid in ids))


def records(root, cards, project=None, skipped=None, case_id=None):
    lookup = loader.card_lookup(cards)
    for path in sorted((Path(root) / 'cases').glob('*.json')):
        case = json.loads(path.read_text(encoding='utf-8'))
        if case.get('project') != project or case.get('retired') or (case_id and case_id != case['id']):
            continue
        scope = case['scope']
        refs = case['expect'] + case['avoid'] + case.get('sourceCards', [])
        refs += [scope[k] for k in ('module', 'requirement') if '/' in (scope.get(k) or '')]
        if any(cid not in lookup for cid in refs):
            if skipped is not None:
                skipped.append({'error': '复测问题引用的卡片已移除或不可见'})
            continue
        for field in ('expect', 'avoid'):
            case[field] = canonical(lookup, case[field])
        yield case


def add(root, cards, query='', expect=(), avoid=(), abstain=False, top=3, answer='', fid=None,
        scope=None, project=None, by='unknown'):
    lookup = loader.card_lookup(cards)
    positive, negative = canonical(lookup, expect), canonical(lookup, avoid)
    if top < 1 or len(positive) > top or set(positive) & set(negative):
        raise ValueError('检查前 N 条和预期卡片数量，必含和排除项不能重复')
    if abstain == bool(positive or negative):
        raise ValueError('请指定应命中或排除的卡片，或单独选择 --abstain 表示应无结果')
    related = []
    filters = {}
    if fid:
        item = next((f for f in feedback.visible_items(root, cards, project) if f['id'] == fid), None)
        if not item or item.get('project') != project:
            raise ValueError('反馈不存在或不属于当前项目')
        query = query or item['query']
        answer = answer or item.get('correction', '')
        related = item['cards'] + [m['cardId'] for m in item.get('trace', {}).get('matches', [])]
        filters.update(item.get('trace', {}).get('scope', {}))
        if item.get('module'):
            filters['module'] = item['module']
    filters.update({k: v for k, v in (scope or {}).items() if v})
    filters = {k: filters[k] for k in FILTERS if filters.get(k)}
    if not query.strip():
        raise ValueError('请指定要复测的原问题或变体')
    # Validate scope before persisting so a typo cannot break a future batch.
    list(knowledge.eligible(cards, **{FILTERS[k]: v for k, v in filters.items()}))
    row = {'id': 'case-' + uuid.uuid4().hex[:12], 'query': query.strip(), 'expect': positive,
           'avoid': negative, 'abstain': abstain, 'top': top, 'expectedAnswer': answer,
           'feedbackId': fid, 'sourceCards': related, 'scope': filters, 'project': project,
           'by': by, 'at': timestamp()}
    path = Path(root) / 'cases' / (row['id'] + '.json')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(row, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    return row


def candidates(root, cards, only=(), include_restricted=False):
    """Model a promotion in memory. Do not apply, approve, emit or mutate cards."""
    pending, errors = revisions.pending(root)
    selected = set(only)
    lookup = {c.id: c for c in cards}
    proposed = {c.id: c for c in cards if c.status == 'draft' and c.type != 'todo'}
    for card in pending:
        live = lookup.get(card.id)
        if not live or live.project or (not include_restricted and card.fm['acl'] == 'restricted'):
            continue
        if loader.source_hash(live.path) != revisions.baseline(root, card.id).get('sourceHash'):
            errors.append({'id': card.id, 'error': '正式卡已变更，已跳过过期修订'})
            continue
        proposed[card.id] = card
    if selected - proposed.keys():
        raise ValueError('所选草稿或修订不存在、已过期或不可见')
    promoted = []
    for cid, card in proposed.items():
        if selected and cid not in selected:
            continue
        if card.type == 'todo':
            continue
        fm = dict(card.fm, status='active')
        if card.type == 'requirement' and fm.get('requirementStage') == 'proposal':
            fm['requirementStage'] = 'development'
        lookup[cid] = loader.Card(card.root, card.path, fm, card.body)
        promoted.append(cid)
    return list(lookup.values()), sorted(promoted), errors


def evaluate(case, index, cards):
    scope = {FILTERS[k]: v for k, v in case['scope'].items()}
    allowed = {c.id for c in knowledge.eligible(cards, **scope)} if scope else None
    ranked = index.rank(case['query'], allowed)[:case['top']]
    matches = [knowledge.citation(c) for c, _, _ in ranked]
    ids = [r['cardId'] for r in matches]
    missing = [cid for cid in case['expect'] if cid not in ids]
    unexpected = ids if case['abstain'] else [cid for cid in ids if cid in case['avoid']]
    proof = json.dumps([case, matches], default=str, ensure_ascii=False, sort_keys=True)
    return {'passed': not (missing or unexpected), 'matches': matches,
            'missing': missing, 'unexpected': unexpected,
            'fingerprint': hashlib.sha256(proof.encode('utf-8')).hexdigest()}


def judgments_path(root, cid):
    return Path(root) / 'events/cases' / (cid + '.jsonl')


def expectation(case, titles):
    """Describe a test independently of a model answer or any actual matches."""
    if case['abstain']:
        return '应无命中'
    goal = []
    for field, label in (('expect', '应包含'), ('avoid', '应排除')):
        if case[field]:
            goal.append(label + ' ' + '、'.join(titles.get(cid) or cid for cid in case[field]))
    return '前 %s 条' % case['top'] + '，'.join(goal)


def run(root, cards, preview=False, only=(), project=None, include_restricted=False, case_id=None):
    skipped = []
    cases = list(records(root, cards, project, skipped, case_id))
    if case_id and not cases:
        raise ValueError('没有可见的复测问题')
    if only and not preview:
        raise ValueError('指定候选卡时请加 --preview')
    active = lambda items: [c for c in items if c.status in ('active', 'stale')]
    live_index = retrieval.SearchIndex(active(cards)) if cases else None
    changed = []
    if preview:
        prospective, changed, errors = candidates(root, cards, only, include_restricted)
        skipped.extend(errors)
        new_index = retrieval.SearchIndex(active(prospective)) if cases else None
    results = []
    titles = {c.id: c.fm.get('title') for c in cards}
    for case in cases:
        now = evaluate(case, live_index, cards)
        path = judgments_path(root, case['id'])
        last = json.loads(path.read_text(encoding='utf-8').splitlines()[-1]) if path.exists() else None
        verdict = ('unchecked' if not last else last['verdict'] if
                   last['fingerprint'] == now['fingerprint'] else 'outdated')
        row = dict(case, goal=expectation(case, titles), live=now, answerStatus=verdict, lastJudgment=last)
        if preview:
            after = evaluate(case, new_index, prospective)
            row.update(preview=after, change='improved' if after['passed'] and not now['passed']
                       else 'regressed' if now['passed'] and not after['passed'] else 'unchanged')
        results.append(row)
    counts = {'total': len(results), 'passed': sum(r['live']['passed'] for r in results),
              'answerPassed': sum(r['answerStatus'] == 'pass' for r in results),
              'answerFailed': sum(r['answerStatus'] == 'fail' for r in results),
              'answerOutdated': sum(r['answerStatus'] == 'outdated' for r in results)}
    if preview:
        counts.update(previewPassed=sum(r['preview']['passed'] for r in results),
                      improved=sum(r['change'] == 'improved' for r in results),
                      regressed=sum(r['change'] == 'regressed' for r in results))
    return {'summary': counts, 'items': results, 'candidates': changed, 'skipped': skipped,
            'notice': '检索通过只表示排名符合预期。答案需另行核对。预演只替换内存中的候选版本。'}


def review_evidence(root, cards, project=None, include_restricted=False, report=None):
    """Compute once for all sessions, attaching only evidence relevant to each card."""
    from collections import defaultdict
    evidence = defaultdict(list)
    results = report['cases'] if report is not None else run(
        root, cards, True, project=project, include_restricted=include_restricted)
    pending = report['unresolvedFeedback'] if report is not None else [
        f for f in feedback.visible_items(root, cards, project) if not f['resolved']]
    associated = set()
    for row in results['items']:
        ids = set(row['expect'] + row['avoid'] + row.get('sourceCards', []))
        ids.update(x['cardId'] for key in ('live', 'preview') for x in row[key]['matches'])
        for cid in ids:
            evidence[cid].append({'query': row['query'], 'goal': row['goal'], 'expected': row.get('expectedAnswer'),
                                  'live': row['live']['passed'], 'preview': row['preview']['passed'],
                                  'change': row['change']})
            associated.add((cid, row.get('feedbackId')))
    for f in pending:
        for cid in f['cards']:
            if (cid, f['id']) not in associated:
                evidence[cid].append({'query': f['query'] or f['note'], 'note': f['note'],
                                      'expected': f.get('correction')})
    return evidence


def import_file(root, cards, path, project=None):
    record = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    if not isinstance(record, dict) or record.get('kind') != 'knowledge-judgment' or record.get('version') != 1:
        raise ValueError('请选择工作台导出的答案核对文件')
    if record.get('project') != project:
        raise ValueError('请在原复测项目中导入')
    if not all(isinstance(record.get(k), str) and record[k].strip()
               for k in ('caseId', 'answer', 'verdict', 'by', 'fingerprint', 'exportedAt')):
        raise ValueError('请在工作台填写实际回答、核对人及结论后再导出')
    key = hashlib.sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()
    return judge(root, cards, record['caseId'], record['answer'], record['verdict'], record['by'],
                 record.get('note', ''), project, record['fingerprint'], key)


def judge(root, cards, cid, answer, verdict, by, note='', project=None, fingerprint=None, import_key=None):
    row = run(root, cards, project=project, case_id=cid)['items'][0]
    if not answer.strip() or verdict not in ('pass', 'fail'):
        raise ValueError('请提供实际回答和人工核对结果')
    path = judgments_path(root, cid)
    if import_key and path.exists():
        for line in path.read_text(encoding='utf-8').splitlines():
            saved = json.loads(line)
            if saved.get('importKey') == import_key:
                return dict(saved, duplicate=True)
    if fingerprint and fingerprint != row['live']['fingerprint']:
        raise ValueError('引用版本或排名已变化，请对照当前结果重新核对')
    result = {'caseId': cid, 'answer': answer, 'verdict': verdict, 'by': by, 'note': note,
              'at': timestamp(), 'fingerprint': row['live']['fingerprint'], 'matches': row['live']['matches']}
    if import_key:
        result['importKey'] = import_key
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a', encoding='utf-8') as out:
        out.write(json.dumps(result, ensure_ascii=False) + '\n')
    return result
