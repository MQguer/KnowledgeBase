"""Versioned, user-selected notes, documents and conversation excerpts."""
import copy
import datetime
import difflib
import hashlib
import os
from pathlib import Path
import re

from . import card_write, index, loader, prd, retrieval, revisions

LABELS = {'new': '新增', 'duplicate': '重复', 'supplement': '补充', 'revise': '修订',
          'coexist': '范围不同，可并存', 'conflict': '可能冲突'}


def folder(root, name):
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,47}', name):
        raise ValueError('资料名使用小写字母、数字或连字符，最多 48 个字符')
    return Path(root) / 'materials' / name / 'versions'


def versions(root, name):
    return [prd.read(p) for p in sorted(folder(root, name).glob('v*/manifest.json'))]


def get(root, name, version=None, include_restricted=False):
    rows = versions(root, name)
    row = next((v for v in reversed(rows) if not version or v['version'] == version), None)
    if not row or (row['acl'] == 'restricted' and not include_restricted):
        raise ValueError('资料版本不存在或不可见')
    return row


def sections(text):
    lines, start = text.splitlines(keepends=True), 0
    for entry in prd.sections(text):
        while start < len(lines) and not lines[start].strip():
            start += 1
        length = len(entry['text'].lstrip().splitlines())
        yield dict(entry, firstLine=start+1, lastLine=start+length)
        start += length


def content_of(part):
    return re.sub(r'^#{1,6}\s+[^\n]*\n?', '', part['text']).strip()


def ingest(root, name, raw, origin, kind='document', acl=None, *, collection=None, dry_run=False):
    rows = versions(root, name)
    previous = rows[-1] if rows else {}
    sha = hashlib.sha256(raw).hexdigest()
    acl = acl or previous.get('acl', 'internal')
    if previous and previous['acl'] != acl:
        raise ValueError('同一资料的可见范围保持一致，请使用新的资料名')
    if previous.get('sha256') == sha:
        return dict(previous, reused=True)
    source = raw.decode('utf-8-sig')
    if not source.strip():
        raise ValueError('资料为空，请提供 UTF-8 文本或 Markdown')
    ver = 'v%04d' % (len(rows)+1)
    target = folder(root, name) / ver
    snapshot = target / 'source.md'
    parts = [{k: v for k, v in row.items() if k != 'text'} for row in sections(source) if content_of(row)]
    if not parts:
        raise ValueError('资料只有标题，请先补充正文')
    old = {s['id']: s['hash'] for s in previous.get('sections', [])}
    now = {s['id']: s['hash'] for s in parts}
    changes = {'added': sorted(now.keys() - old.keys()), 'removed': sorted(old.keys() - now.keys()),
               'modified': [k for k, val in now.items() if k in old and old[k] != val]}
    row = {'name': name, 'kind': kind, 'origin': origin, 'acl': acl, 'version': ver,
           'sha256': sha, 'path': snapshot.relative_to(root).as_posix(), 'sections': parts,
           'importedAt': datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
           'changes': changes}
    if collection:
        row['collection'] = collection
    if dry_run:
        return row
    target.mkdir(parents=True)
    snapshot.write_bytes(raw)
    prd.write(target / 'manifest.json', row)
    return dict(row, reused=False)


def sync(root, name, directory, dry_run=False, acl=None, include_restricted=False):
    """Snapshot an explicitly selected text folder. Moves/removals never erase history."""
    base, library = Path(directory).expanduser().resolve(), Path(root).resolve()
    if not base.is_dir() or base == library:
        raise ValueError('请选择存放原始资料的目录，知识库根目录请另存')
    folder(root, name)  # use the same short-name convention as a single import
    prior = {row['origin']: row for row in inventory(root, [], include_restricted)
             if row.get('collection') == name}
    seen, files, errors = set(), [], []
    counts = dict(added=0, updated=0, unchanged=0)

    def problem(exc):
        errors.append({'file': Path(exc.filename).name if exc.filename else name,
                       'error': exc.strerror or '无法读取目录'})

    for current, directories, names in os.walk(base, onerror=problem):
        parent = Path(current)
        directories[:] = sorted(d for d in directories if not d.startswith('.') and
                                d != 'node_modules' and parent / d != library)
        for filename in sorted(names):
            path = parent / filename
            if filename.startswith('.') or path.suffix.lower() not in ('.md', '.markdown', '.txt') or path.is_symlink():
                continue
            rel = path.relative_to(base).as_posix()
            seen.add(rel)
            digest = hashlib.sha256((name+'\n'+rel).encode('utf-8')).hexdigest()[:16]
            key = name[:31] + '-' + digest
            old = prior.get(rel)
            if not old and folder(root, key).exists():
                errors.append({'file': rel, 'error': '存在不可见或同名来源，请核对资料范围与名称'})
                continue
            try:
                row = ingest(root, key, path.read_bytes(), rel, acl=acl, collection=name, dry_run=dry_run)
            except (ValueError, OSError) as exc:
                errors.append({'file': rel, 'error': str(exc)})
                continue
            status = 'unchanged' if row.get('reused') else ('updated' if old else 'added')
            counts[status] += 1
            if status != 'unchanged':
                files.append({'file': rel, 'name': key, 'version': row['version'],
                              'status': status, 'changes': row['changes']})
    missing = [{'file': rel, 'name': row['name']} for rel, row in prior.items() if rel not in seen]
    return {'collection': name, 'dryRun': dry_run, 'counts': counts, 'changes': files,
            'unseen': missing, 'errors': errors,
            'notice': '只比较选定目录的文本资料。未见的旧路径可能已改名、移除或不可读，历史仍在库中。未自动修改卡片。'}


def read(root, row):
    raw = (Path(root) / row['path']).read_bytes()
    if hashlib.sha256(raw).hexdigest() != row['sha256']:
        raise ValueError('原件与入库指纹不一致，请恢复原件或重新导入新版本')
    return [p for p in sections(raw.decode('utf-8-sig')) if content_of(p)]


def part_for(parts, key):
    if not key and len(parts) == 1:
        return parts[0]
    matches = [p for p in parts if key and key in (p['id'], p['title'], p['path'])]
    if len(matches) != 1:
        raise ValueError('请用 --section 指定唯一标题路径或章节 ID，可用 material show 查看')
    return matches[0]


def evidence(row, part):
    location = f"{part['id']} · {part['path']} · L{part['firstLine']}-L{part['lastLine']}"
    return {'kind': 'doc', 'ref': row['path'], 'scope': location, 'verification': 'source', 'status': 'valid'}


def origin_of(item):
    match = re.fullmatch(r'materials/([a-z0-9-]+)/versions/(v\d+)/source\.md', item.get('ref', ''))
    if not match:
        return None
    return (*match.groups(), item.get('scope', '').split(' · ')[0])


def difference(root, row, before=None, include_restricted=False):
    """Compare any two saved editions. Headers and line ranges refer to the unedited files."""
    name = row['name']
    if before:
        previous = get(root, name, before, include_restricted)
    else:
        previous = next((r for r in reversed(versions(root, name)) if r['version'] < row['version']), None)
    def lines(record):
        if not record:
            return []
        read(root, record)
        return (Path(root) / record['path']).read_text(encoding='utf-8-sig').splitlines()
    diff = difflib.unified_diff(lines(previous), lines(row), fromfile=previous['path'] if previous else '/dev/null',
                                tofile=row['path'], lineterm='')
    return {'name': name, 'before': previous and previous['version'], 'version': row['version'],
            'diff': '\n'.join(diff)}


def reader(root, visible):
    """Store unchanged sections once in the self-contained viewer. Missing sources stay actionable."""
    result = {}
    for item in visible:
        history, texts = [], {}
        for row in versions(root, item['name']):
            if row['acl'] != item['acl']:
                continue
            try:
                for part in read(root, row):
                    texts[part['hash']] = part['text'].rstrip()
                history.append(row)
            except (OSError, ValueError):
                history.append(dict(row, error='原件缺失或与入库指纹不符，请核对原件。'))
        result[item['name']] = {'history': history, 'texts': texts}
    return result


def review_sources(root, card, include_restricted=False):
    """Quote only the sections cited by this card, even for a standalone offline review."""
    result = []
    for item in card.evidence_items:
        origin = origin_of(item)
        if not origin:
            continue
        name, version, section = origin
        try:
            row = get(root, name, version, include_restricted)
            part = part_for(read(root, row), section)
            latest = get(root, name, include_restricted=include_restricted)
            newest = next((p for p in latest['sections'] if p['id'] == section), {})
            result.append({'title': part['path'], 'version': version, 'origin': row['origin'],
                           'location': f"L{part['firstLine']}-L{part['lastLine']}", 'text': part['text'].strip(),
                           'changed': part['hash'] != newest.get('hash'), 'latest': latest['version']})
        except (OSError, ValueError):
            result.append({'title': name, 'version': version, 'error': '原件不可见、已变更或定位失效，请核对。'})
    return result


def inventory(root, cards, include_restricted=False):
    attached = {}
    for card in cards:
        for e in card.evidence_items:
            loc = origin_of(e)
            if loc:
                name, ver, sid = loc
                attached.setdefault(name, []).append({'cardId': card.id, 'version': ver, 'section': sid})
    result = []
    for directory in sorted((Path(root) / 'materials').glob('*/versions')):
        name = directory.parent.name
        if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,47}', name):
            continue
        history = versions(root, name)
        if not history or (history[-1]['acl'] == 'restricted' and not include_restricted):
            continue
        current = history[-1]
        hashes = {(v['version'], p['id']): p['hash'] for v in history for p in v['sections']}
        references = []
        for link in attached.get(name, []):
            sid = link['section']
            old = hashes.get((link['version'], sid))
            references.append(dict(link, changed=not old or old != hashes.get((current['version'], sid))))
        result.append(dict(current, versions=len(history), references=references))
    return result


def search_latest(root, query, limit, include_restricted=False):
    """Return leads from the latest visible materials separately from reviewed results."""
    sections_by_id, documents, unavailable = {}, [], []
    for row in inventory(root, [], include_restricted):
        try:
            parts = read(root, row)
        except (OSError, ValueError):
            unavailable.append(row['name'])
            continue
        for part in parts:
            key = row['name'] + '/' + part['id']
            sections_by_id[key] = row, part
            fields = {'id': key, 'title': part['path'], 'summary': row['origin']}
            documents.append(loader.Card(str(root), Path(root) / row['path'], fields, part['text']))
    matches = retrieval.SearchIndex(documents).rank(query)
    items = []
    for doc, _, terms in matches[:limit]:
        row, part = sections_by_id[doc.id]
        excerpt, line = retrieval.excerpt(part['text'], set(terms), 360)
        items.append({'name': row['name'], 'origin': row['origin'], 'version': row['version'],
                      'section': part['id'], 'title': part['path'], 'path': row['path'],
                      'firstLine': part['firstLine'], 'lastLine': part['lastLine'],
                      'excerpt': excerpt, 'excerptLine': part['firstLine'] + line - 1,
                      'matchedKeywords': terms, 'sha256': row['sha256']})
    return {'notice': '原文线索来自可见普通资料最新版，未按卡片范围筛选，需核对适用条件与评审状态。',
            'items': items, 'unavailable': unavailable, 'truncated': len(matches) > limit}


def classify(card, part, row, products=()):
    raw = content_of(part)
    target = card.body.strip()
    same = any(origin_of(item) == (row['name'], row['version'], part['id']) for item in card.evidence_items)
    prior = any(loc and loc[0] == row['name'] and loc[2] == part['id']
                for loc in map(origin_of, card.evidence_items))
    scoped = set(card.fm['scope'].get('products', []))
    if scoped and products and 'all' not in scoped and 'all' not in products and not scoped.intersection(products):
        return 'coexist', '产品范围不相交'
    if same or (raw and raw == target):
        return 'duplicate', '已引用同一版章节或正文一致'
    negative = lambda s: bool(re.search(r'禁止|不得|不能|不允许|无需|\b(never|must not)\b', s, re.I))
    positive = lambda s: bool(re.search(r'允许|可以|必须|应当|\b(may|must|allowed)\b', s, re.I))
    if (negative(raw) and positive(target) and not negative(target)) or (
            negative(target) and positive(raw) and not negative(raw)):
        return 'conflict', '同一主题出现相反约束词，请核对条件和时效'
    if prior or card.fm.get('title') == part['title']:
        return 'revise', '已有旧版章节引用或同名主题'
    return 'supplement', '有相关主题，核对是否需要追加事实或依据'


def compare(root, cards, row, products=(), changed_only=False):
    from . import knowledge
    candidates = [c for c in cards if c.status in ('active', 'stale', 'draft') and c.type not in ('requirement', 'todo')]
    idx = retrieval.SearchIndex(candidates)
    by_source = {}
    for card in candidates:
        for item in card.evidence_items:
            loc = origin_of(item)
            if loc and loc[0] == row['name']:
                by_source.setdefault(loc[2], {})[card.id] = card
    affected = row['changes']['added'] + row['changes']['modified']
    output = []
    for part in read(root, row):
        if changed_only and part['id'] not in affected:
            continue
        text = part['text'].strip()
        q = retrieval.keywords(text)
        ranked = idx.rank(text)
        matches = dict(by_source.get(part['id'], {}))
        for card, _, hits in ranked:
            if len(hits) >= min(3, len(q)) or card.fm['title'] == part['title']:
                matches.setdefault(card.id, card)
        suggestions = []
        for card in list(matches.values())[:5]:
            action, why = classify(card, part, row, products)
            suggestions.append({'cardId': card.id, 'title': card.fm['title'], 'relation': action,
                                'label': LABELS[action], 'reason': why, 'citation': knowledge.citation(card)})
        action = suggestions[0]['relation'] if suggestions else 'new'
        output.append({'section': part['id'], 'title': part['path'], 'relation': action, 'label': LABELS[action],
                       'evidence': evidence(row, part), 'candidates': suggestions})
    return {'name': row['name'], 'version': row['version'], 'items': output,
            'removed': row['changes']['removed'],
            'removedReferences': [{'section': sid, 'cardIds': list(by_source.get(sid, {}))}
                                  for sid in row['changes']['removed']], 'notice': '词项、来源与约束词提供核查线索，按原文判断后再暂存。'}


def stage(root, cards, row, section=None, cid=None, into=None, body=None, title=None, summary=None,
          products=(), keywords=(), kind='concept', replace=False, by='unknown'):
    part = part_for(read(root, row), section)
    content = body if body is not None else content_of(part)
    if not content.strip():
        raise ValueError('该标题下没有正文，请选择具体章节或指定 --body 文件')
    old = loader.card_lookup(cards).get(into) if into else None
    if into and not old:
        raise ValueError('修订目标不存在或不可见')
    if old and old.type in ('requirement', 'todo'):
        raise ValueError('请用需求或待办流程处理该卡片')
    ref = evidence(row, part)
    def unchanged(card):
        if ref not in card.evidence_items:
            return False
        if (title and title != card.fm['title']) or (summary and summary != card.fm['summary']):
            return False
        if products and list(products) != card.fm.get('scope', {}).get('products'):
            return False
        if set(keywords) - set(card.fm.get('triggerKeywords') or []):
            return False
        if replace:
            return card.body.strip() == content.strip()
        return body is None or card.body.strip().endswith(content.strip())

    def reuse(card, command):
        return {'cardId': card.id, 'path': card.path, 'status': card.status, 'reused': True,
                'evidence': ref, 'next': command}
    if old:
        if old.status in ('active', 'stale') and revisions.directory(root, old.id).exists():
            pending = next((c for c in revisions.pending(root)[0] if c.id == old.id), None)
            if pending and unchanged(pending):
                return reuse(pending, 'review build --scope revisions')
            raise ValueError('此卡已有待审修订，请合并到该修订稿：' + old.id)
        payload = copy.deepcopy(old.fm)
        if row['acl'] == 'restricted' and payload['acl'] != 'restricted':
            raise ValueError('请将受限资料放入独立的受限卡片')
        if unchanged(old):
            return reuse(old, 'review build --scope draft' if old.status == 'draft' else 'view')
        payload['status'] = 'draft'
        for k in ('lastReviewedBy', 'lastReviewedAt', 'contentHash'):
            payload.pop(k, None)
        if replace:
            def superseded(item):
                loc = origin_of(item)
                return loc and loc[0] == row['name'] and loc[2] == part['id']
            payload['evidence']['items'] = [e for e in payload['evidence']['items'] if not superseded(e)]
        if ref not in payload['evidence']['items']:
            payload['evidence']['items'].append(ref)
        if not replace:
            same_text = body is None and ref in old.evidence_items
            if same_text or old.body.strip().endswith(content.strip()):
                content = old.body
            else:
                content = old.body.rstrip() + '\n\n' + content
        elif not summary:
            payload['summary'] = ' '.join(content.split())[:200]
    else:
        if not cid:
            packs = index._packs(str(root))
            if len(packs) != 1:
                raise ValueError('多个内容包时请用 --id 指定新卡片 ID')
            cid = f"{next(iter(packs))}/library/{row['name']}/{part['id']}"
        existing = loader.card_lookup(cards).get(cid)
        if existing:
            if unchanged(existing):
                return reuse(existing, 'review build --scope draft' if existing.status == 'draft' else 'view')
            raise ValueError('已有同名卡片。若资料有变化，用 material stage --into ' + cid + ' 准备修订')
        payload = {'id': cid, 'type': kind, 'owner': by, 'acl': row['acl'],
                   'title': (part['title'] if part['id'] != 's-intro' else content.strip().splitlines()[0])[:60],
                   'summary': ' '.join(content.split())[:200], 'evidence': {'items': [ref]}}
    if title:
        payload['title'] = title
    if summary:
        payload['summary'] = summary
    if products:
        payload.setdefault('scope', {'environments':['all'], 'periodTypes':[]})['products'] = list(products)
    if keywords:
        payload['triggerKeywords'] = list(dict.fromkeys((payload.get('triggerKeywords') or []) + list(keywords)))
    payload['body'] = content.strip() + '\n'
    card = card_write.prepare(root, payload)
    card_write.stage(root, card, by, '从资料暂存 ' + ref['ref'], update=bool(old), source='material')
    return {'cardId': card.id, 'path': card.path, 'evidence': ref, 'status': 'draft',
            'next': 'review build --scope ' + ('revisions' if old and old.status != 'draft' else 'draft')}
