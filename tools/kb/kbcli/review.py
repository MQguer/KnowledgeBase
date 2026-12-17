# -*- coding: utf-8 -*-
"""kb review build / apply：生成静态评审页，应用 review.json。"""
import datetime
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

from . import events as ev
from . import index as kb_index
from . import lint as kb_lint
from . import loader, __version__
from . import aggregate
from . import revisions, sources, knowledge, rework, preanalysis, materials
from . import overlay as kb_overlay
from . import ops as kb_ops
from .markdown import render_md

SCHEMA_VERSION = '1.0.0'
CHECK_KEYS = ['evidence', 'sections', 'refs', 'scope', 'forbiddenPatterns']


def _session_id():
    now = datetime.datetime.now()
    h = hashlib.sha1(now.isoformat().encode()).hexdigest()[:8]
    return now.strftime('%Y%m%d%H%M%S') + '-' + h


def _snapshot_path(root, card_id, project=None):
    return os.path.join(root, 'generated', 'snapshots', ((project + '__') if project else '') + card_id.replace('/', '__') + '.md')


def _write_snapshot(root, card_id, text, project=None):
    p = _snapshot_path(root, card_id, project)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8') as f:
        f.write(text)


def git_root(root):
    try:
        result = subprocess.run(['git','-C',root,'rev-parse','--show-toplevel'],
                                capture_output=True,text=True,timeout=5)
        return result.stdout.strip() if result.returncode == 0 else None
    except (OSError,subprocess.TimeoutExpired):
        return None


def _card_diff(root, card_id, rel, project, has_git):
    cur = loader.read_text(os.path.join(root, rel))
    if has_git:
        try:
            r = subprocess.run(['git', '-C', root, 'show', 'HEAD:./' + rel], capture_output=True, text=True, timeout=8)
            if r.returncode == 0:
                text = '\n'.join(_simple_diff(r.stdout.splitlines(), cur.splitlines()))
                return {'mode': 'git', 'text': text or '（无文本差异）'}
        except (OSError,subprocess.TimeoutExpired):
            pass
    # 2) 上次评审快照
    snap = _snapshot_path(root, card_id, project)
    if os.path.exists(snap):
        old = loader.read_text(snap)
        text = '\n'.join(_simple_diff(old.splitlines(), cur.splitlines()))
        return {'mode': 'snapshot', 'text': text or '（与上次评审无差异）'}
    # 3) 无历史
    return {'mode': 'new', 'text': '（新增卡片，无历史版本）'}


def _simple_diff(a, b, limit=400):
    import difflib
    diff = list(difflib.unified_diff(a, b, fromfile='HEAD', tofile='working', lineterm=''))
    if len(diff) > limit:
        diff = diff[:limit] + ['...（已截断）']
    return diff


def _checks_for(issues):
    def has(prefixes):
        return any(i.rule.startswith(tuple(prefixes)) and i.severity == 'error' for i in issues)
    return {
        'evidence': not has(['KB-EVD']),
        'sections': not has(['KB-BODY-001']),
        'refs': not has(['KB-REF']),
        'scope': not has(['KB-VOC', 'KB-STR', 'KB-SIZE']),
        'forbiddenPatterns': not has(['KB-BODY-002']),
    }


def _select(cards, scope, root, changed=None, repos=None):
    if scope in ('draft', 'stale', 'active', 'deprecated', 'archived'):
        return [c for c in cards if c.status == scope]
    if scope == 'revisions':
        return revisions.pending(root)[0]
    if scope == 'all':
        return list(cards)
    if scope.startswith('card:'):
        cid = scope[5:]
        return [c for c in cards if c.id == cid]
    if scope == 'queue':
        import glob as _glob
        ids = set()
        for qp in _glob.glob(os.path.join(root, 'packs', '*', 'generated', 'queue.yaml')):
            try:
                import yaml as _yaml
                data = _yaml.safe_load(loader.read_text(qp)) or {}
                for item in (data.get('queue') or []):
                    ids.add(item.get('cardId'))
            except Exception:
                pass
        return [c for c in cards if c.id in ids]
    if scope == 'changed':
        hits = kb_index.audit_changed(root, cards, changed, repos=repos)
        if hits is None:
            return []
        ids = {h['cardId'] for h in hits}
        return [c for c in cards if c.id in ids]
    raise SystemExit('未知 scope: %s（draft/stale/active/all/changed/card:<id>）' % scope)


def build(root, scope, symbols=None, use_index=False, out_dir=None, project=None, legacy_patches=False, include_restricted=False, purpose=None, snapshot=None, issues=None, replay=None):
    from . import delivery, prd, cases
    if snapshot is None:
        cards, errors = loader.load_cards(root)
        resolved, ov_meta = kb_overlay.resolve_cards(root, cards, project, legacy_patches)
    else:
        resolved, ov_meta, errors = snapshot
    revision_cards, revision_errors = revisions.pending(root) if scope == 'revisions' else ([], [])
    if revision_cards and project:
        raise SystemExit('修订稿当前针对基础卡；项目覆盖请维护对应覆盖卡')
    errors = errors + revision_errors
    revision_by_id = {c.id: c for c in revision_cards}
    review_cards = [revision_by_id.get(c.id, c) for c in resolved]
    if issues is None:issues = kb_lint.run_lint(root, review_cards, symbols=symbols, check_index=use_index and not revision_cards, project=project, legacy_patches=legacy_patches)
    by_card = {}
    for i in issues:
        by_card.setdefault(i.card, []).append(i.as_dict())
    selected = _select(resolved, scope, root, repos=(symbols.repos if symbols else loader.repo_mapping(root)))
    selected = [c for c in selected if c.type != 'todo' and (include_restricted or c.fm.get('acl') != 'restricted')]
    if purpose == 'knowledge':selected=[c for c in selected if c.type!='requirement']
    elif purpose == 'knowledge-review':selected=[c for c in selected if c.type!='requirement' and c.status in ('active','stale')]
    elif purpose == 'requirements':selected=[c for c in selected if c.type=='requirement' and c.fm.get('requirementStage')!='proposal' and c.fm.get('workStatus')!='closed' and c.status in ('draft','active','stale')]
    elif purpose == 'requirements-pre':selected=[c for c in selected if c.type=='requirement' and c.status=='draft' and c.fm.get('requirementStage')=='proposal' and c.fm.get('workStatus')!='closed']
    session = _session_id()
    base = out_dir or os.path.join(root, 'generated', 'review', session)
    os.makedirs(base, exist_ok=True)
    items = []
    by_id = {c.id: c for c in review_cards}
    visible = {k:v for k,v in by_id.items() if include_restricted or v.fm.get('acl')!='restricted'}
    if replay is None:
        replay = cases.review_evidence(root, knowledge._visible(resolved, include_restricted),
                                       project, include_restricted)
    relations = aggregate.relation_index(visible)
    all_refs = loader.card_lookup(visible.values())
    has_git = bool(git_root(root))
    for c in selected:
        phase='pre' if c.type=='requirement' and c.fm.get('requirementStage')=='proposal' else 'completion'
        analysis=preanalysis.for_requirement(root,c) if c.type=='requirement' and phase=='pre' else None
        items.append({
            'cardId': c.id,
            'type': c.type,
            'title': c.fm.get('title'),
            'domain': c.fm.get('domain'),
            'module': c.fm.get('module'),
            'status': c.status,
            'workStatus': c.fm.get('workStatus'),
            'requirementStage': c.fm.get('requirementStage'),
            'reviewPhase':phase,
            'analysis':analysis,
            'deliveryHash': prd.digest(delivery.record(root, c.id)) if c.type == 'requirement' else None,
            'aggregation': aggregate.describe(c,visible,index=relations),
            'memberHashes': aggregate.member_hashes(c, by_id) if c.type == 'requirement' else {},
            'revisionBase': revisions.baseline(root, c.id) if c.id in revision_by_id else None,
            'sourceState': sources.snapshot(c, symbols),
            'quality': knowledge.evidence_quality(c),
            'replay': replay.get(c.id, []),
            'closeout': knowledge.closeout(root, list(by_id.values()), c.id, include_restricted, symbols.repos if symbols else None, project) if c.type == 'requirement' and phase!='pre' else None,
            'reviewFeedback': c.fm.get('reviewFeedback',[]),
            'rework': rework.get(root,c.id,c.project,c.fm.get('aliases',[])),
            'owner': c.fm.get('owner'),
            'summary': c.fm.get('summary'),
            'aliases': c.fm.get('aliases') or [],
            'scope': c.fm.get('scope') or {},
            'path': c.rel,
            'revision': c.fm.get('revision'),
            'baseContentHash': c.content_hash,
            'baseRevision': c.fm.get('revision'),
            'sourceHash': loader.source_hash(c.path),
            'acl': c.fm.get('acl'),
            'bodyHtml': render_md(c.body),
            'searchTerms': knowledge.search_names(c),
            'issues': by_card.get(c.id, []),
            'checks': dict(_checks_for([i for i in issues if i.card == c.id]), **(({'intent':False,'findings':False} if phase=='pre' else {'acceptance': False, 'membership': False}) if c.type == 'requirement' else {})),
            'diff': {'mode': 'live', 'text': '\n'.join(_simple_diff(loader.read_text(os.path.join(root, revisions.baseline(root, c.id)['path'])).splitlines(), loader.read_text(c.path).splitlines()))} if c.id in revision_by_id else _card_diff(root, c.id, c.rel, c.project, has_git),
            'overrides': (ov_meta.get('overrides') or {}).get(c.id),
            'patchedBy': (ov_meta.get('patchedBy') or {}).get(c.id, []),
            'patchApplied': bool((ov_meta.get('patchedBy') or {}).get(c.id)),
            'refs': c.code_refs,
            'evidence': c.evidence_items,
            'sourceSections': materials.review_sources(root, c, include_restricted),
            'relations': loader.resolve_relations(c, all_refs),
        })
    export_dir = os.path.join(root, 'generated', 'review', 'exports')
    os.makedirs(export_dir, exist_ok=True)
    data = {
        'meta': {
            'sessionId': session,
            'exportHint': export_dir,
            'scope': scope,
            'purpose': purpose,
            'project': project,
            'generatedAt': datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
            'cards': len(items),
            'errors': len(errors),
            'lint': kb_lint.summarize(issues),
            'schemaVersion': SCHEMA_VERSION,
        },
        'items': items,
        'lintAll': [i.as_dict() for i in issues],
    }
    template = {
        'schemaVersion': SCHEMA_VERSION,
        'sessionId': session,
        'generator': {'name': 'kb', 'version': __version__},
        'reviewers': [{'erp': '', 'role': 'owner', 'at': ''}],
        'items': [{'cardId': it['cardId'], 'action': None,
                   'baseRevision': it['baseRevision'], 'baseContentHash': it['baseContentHash'],
                   'checks': it['checks'], 'comment': ''} for it in items],
    }
    manifest = {'sessionId': session, 'scope': scope, 'cards': len(items),
                'generatedAt': data['meta']['generatedAt'], 'lint': data['meta']['lint'],
                'parseErrors': errors, 'project': project, 'legacyPatches': legacy_patches,
                'sourceRepos': symbols.repos if symbols else {},
                'items': [{k: it[k] for k in ('cardId', 'baseRevision', 'baseContentHash', 'sourceHash', 'path', 'patchApplied', 'memberHashes', 'revisionBase', 'sourceState', 'deliveryHash','reviewPhase','analysis')} for it in items]}
    with open(os.path.join(base, 'data.json'), 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1, default=str)
    with open(os.path.join(base, 'review.template.json'), 'w', encoding='utf-8') as f:
        json.dump(template, f, ensure_ascii=False, indent=1)
    with open(os.path.join(base, 'manifest.json'), 'w', encoding='utf-8') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)
    html_doc = PAGE.replace('__DATA__', json.dumps(data, ensure_ascii=False, default=str).replace('<', chr(92) + 'u003c'))
    html_path = os.path.join(base, 'index.html')
    with open(html_path, 'w', encoding='utf-8') as f:
        f.write(html_doc)
    return html_path, base, data


def _normalize_dates(obj):
    if isinstance(obj, dict):
        return {k: _normalize_dates(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_normalize_dates(v) for v in obj]
    if isinstance(obj, (datetime.date, datetime.datetime)):
        return obj.isoformat()
    return obj


def _authorized(card, erp):
    return erp and (erp == card.fm.get('owner') or erp in (card.fm.get('reviewers') or []))


def latest_export(root, from_dir=None):
    """Locate the newest exported review file whose session still exists on disk.

    Search order: <root>/generated/review/exports, every session's exports/,
    an explicit --from directory, then ~/Downloads. Only files carrying a
    session id with a matching manifest are accepted.
    """
    import glob
    candidates = []
    candidates += glob.glob(os.path.join(root, 'generated', 'review', 'exports', '*.json'))
    candidates += glob.glob(os.path.join(root, 'generated', 'review', '*', 'exports', '*.json'))
    if from_dir:
        candidates += glob.glob(os.path.join(os.path.expanduser(from_dir), '*.json'))
    downloads = os.path.expanduser('~/Downloads')
    if os.path.isdir(downloads):
        candidates += glob.glob(os.path.join(downloads, 'review*.json'))
    best = None
    for path in candidates:
        try:
            with open(path, encoding='utf-8') as f:
                data = json.load(f)
        except Exception:
            continue
        if not isinstance(data, dict) or data.get('kind') in ('review-draft', 'review-autosave'):
            continue
        reviewers, items = data.get('reviewers'), data.get('items')
        if str(data.get('schemaVersion')) != SCHEMA_VERSION or not isinstance(reviewers, list) or not reviewers:
            continue
        if not isinstance(reviewers[0], dict) or not str(reviewers[0].get('erp') or '').strip():
            continue
        if not isinstance(items, list) or not items or any(not isinstance(item, dict) or item.get('action') not in ('approve', 'needsChange', 'reject') for item in items):
            continue
        session = str(data.get('sessionId') or '')
        if not re.fullmatch(r'[0-9]{14}-[a-f0-9]{8}', session):
            continue
        if not os.path.exists(os.path.join(root, 'generated', 'review', session, 'manifest.json')):
            continue
        mtime = os.path.getmtime(path)
        if best is None or mtime > best[0]:
            best = (mtime, path)
    return best[1] if best else None


def apply(root, review_path, dry_run=False):
    try:
        with open(review_path, encoding='utf-8') as f:
            data = json.load(f)
    except FileNotFoundError:
        raise SystemExit('review.json 不存在: %s' % review_path)
    except Exception as e:
        raise SystemExit('review.json 解析失败: %s' % e)
    if str(data.get('schemaVersion')) != SCHEMA_VERSION:
        raise SystemExit('review.json schemaVersion 不匹配: %s' % data.get('schemaVersion'))
    session = data.get('sessionId', '')
    if not re.fullmatch(r'[0-9]{14}-[a-f0-9]{8}', str(session)):
        raise SystemExit('评审会话不存在，请重新 review build')
    manifest_path = os.path.join(root, 'generated', 'review', session, 'manifest.json')
    if not os.path.exists(manifest_path):
        raise SystemExit('评审会话不存在，请重新 review build')
    with open(manifest_path, encoding='utf-8') as f:
        manifest = json.load(f)
    if manifest.get('sessionId') != session or 'items' not in manifest:
        raise SystemExit('评审基线不完整，请重新 review build')
    baselines = {i['cardId']: i for i in manifest['items']}
    reviewers = data.get('reviewers') or []
    erp = (reviewers[0] or {}).get('erp') if reviewers else ''
    cards, parse_errors = loader.load_cards(root)
    if parse_errors:
        raise SystemExit('卡片解析失败，请先 lint')
    cards, ov_meta = kb_overlay.resolve_cards(root, cards, manifest.get('project'), manifest.get('legacyPatches', False))
    if any(i.get('severity', 'error') == 'error' for i in ov_meta['issues']):
        raise SystemExit('项目覆盖存在冲突，请先 lint --project 并修复')
    if len({c.id for c in cards}) != len(cards):
        raise SystemExit('存在重复卡片 id，请先 lint')
    live_by_id = {c.id: c for c in cards}
    pending_by_id = {c.id: c for c in revisions.pending(root)[0]}
    cards = [pending_by_id[c.id] if baselines.get(c.id, {}).get('revisionBase') and c.id in pending_by_id else c for c in cards]
    current_issues = kb_lint.run_lint(root, cards)
    by_id = {c.id: c for c in cards}
    aliases = {}
    for c in cards:
        for a in (c.fm.get('aliases') or []):
            aliases[a] = c.id
    report = {'applied': 0, 'conflict': 0, 'invalid': 0, 'unauthorized': 0, 'notFound': 0, 'details': []}
    source_repos = None
    touched, seen = False, set()
    initial_hashes = {c.id: c.content_hash for c in cards}
    for item in aggregate.children_first(data.get('items') or [], by_id):
        cid = item.get('cardId')
        real = by_id.get(cid) or by_id.get(aliases.get(cid))
        action = item.get('action')
        if cid in seen:
            report['invalid'] += 1
            report['details'].append({'cardId': cid, 'result': 'invalid', 'reason': '重复评审条目'})
            continue
        seen.add(cid)
        if not real:
            report['notFound'] += 1
            report['details'].append({'cardId': cid, 'result': 'notFound'})
            continue
        authority = live_by_id.get(cid) if baselines.get(cid, {}).get('revisionBase') else real
        if not erp or not _authorized(authority, erp):
            report['unauthorized'] += 1
            report['details'].append({'cardId': cid, 'result': 'unauthorized', 'reviewer': erp})
            continue
        baseline = baselines.get(cid)
        revision_base = baseline.get('revisionBase') if baseline else None
        live = live_by_id.get(cid) if revision_base else None
        if revision_base and (not live or live.content_hash != revision_base['contentHash']
                or live.fm['revision'] != revision_base['revision']
                or loader.source_hash(live.path) != revision_base['sourceHash']
                or real.type != live.type or real.path == live.path):
            report['conflict'] += 1
            report['details'].append({'cardId': cid, 'result': 'conflict', 'reason': '正式版本或修订基线已变化，请重新创建修订'})
            continue
        current_baseline = (real.fm.get('revision'), real.content_hash)
        submitted = (item.get('baseRevision'), item.get('baseContentHash'))
        expected = (baseline.get('baseRevision'), baseline.get('baseContentHash')) if baseline else None
        if not baseline or submitted != current_baseline or submitted != expected or baseline.get('sourceHash') != loader.source_hash(real.path):
            report['conflict'] += 1
            report['details'].append({'cardId': cid, 'result': 'conflict', 'reason': 'revision/内容/会话基线不一致，请重新生成评审页'})
            continue
        if action not in ('approve', 'needsChange', 'reject'):
            report['invalid'] += 1
            report['details'].append({'cardId': cid, 'result': 'invalid', 'reason': 'action 非法或为空'})
            continue
        disposition=item.get('disposition')
        if disposition not in (None,'retain','delete') or (action=='approve' and disposition is not None) or (data.get('dispositionRequired') and action!='approve' and disposition is None):
            report['invalid']+=1
            report['details'].append({'cardId':cid,'result':'invalid','reason':'不通过的卡片需选择保留或删除；通过不使用处置选项'})
            continue
        if real.type == 'todo' or real.status not in ('draft', 'stale', 'active') or baseline.get('patchApplied'):
            report['invalid'] += 1
            report['details'].append({'cardId': cid, 'result': 'invalid', 'reason': '当前状态或旧 patch 预览不支持评审回写'})
            continue
        if action == 'approve' and baseline.get('sourceState', {}).get('files'):
            if source_repos is None:
                saved = {name:path for name,path in manifest.get('sourceRepos',{}).items() if os.path.isdir(path)}
                current = loader.repo_mapping(root)
                source_repos = {**saved, **current} if (Path(root)/'repos.local.yaml').is_file() else {**current, **saved}
            changed_sources, unavailable = sources.compare(baseline['sourceState'], source_repos, root)
            if changed_sources or unavailable:
                report['conflict'] += 1
                report['details'].append({'cardId': cid, 'result': 'conflict', 'reason': '来源文件已变化或无法核对，请重新生成评审'})
                continue
        pre=real.type=='requirement' and real.fm.get('requirementStage')=='proposal'
        if pre:
            try:preanalysis.validate_review(root,real,baseline.get('analysis') or {},item.get('findings',{}),action=='approve')
            except ValueError as e:
                report['invalid']+=1;report['details'].append({'cardId':cid,'result':'invalid','reason':str(e)});continue
        if action == 'approve' and real.type == 'requirement' and not pre:
            from . import delivery, prd
            if (real.fm.get('prdRef') or real.fm.get('requirementStage')) and baseline.get('deliveryHash') != prd.digest(delivery.record(root, real.id)):
                report['conflict'] += 1
                report['details'].append({'cardId': real.id, 'result': 'conflict', 'reason': '知识融合记录变化，请重新生成评审'})
                continue
            blockers = delivery.closure_blockers(root, real)
            if blockers:
                report['invalid'] += 1
                report['details'].append({'cardId': real.id, 'result': 'invalid', 'reason': '; '.join(blockers)})
                continue
            changed = any(initial_hashes.get(cid) != h for cid, h in baseline.get('memberHashes', {}).items())
            if changed:
                report['conflict'] += 1
                report['details'].append({'cardId': real.id, 'result': 'conflict', 'reason': '关联卡片已变化，请重新生成需求完成评审'})
                continue
            pending = aggregate.open_children(real, by_id)
            if pending:
                report['invalid'] += 1
                report['details'].append({'cardId': real.id, 'result': 'invalid', 'reason': '子需求未关闭: ' + ', '.join(pending)})
                continue
        blocked = any(i.severity == 'error' and i.card == real.id for i in current_issues)
        keys = CHECK_KEYS + ((['intent','findings'] if pre else ['acceptance', 'membership']) if real.type == 'requirement' else [])
        checks_ok = all((item.get('checks') or {}).get(k) is True for k in keys)
        if action == 'approve' and (blocked or not checks_ok):
            report['invalid'] += 1
            report['details'].append({'cardId': cid, 'result': 'invalid', 'reason': 'approve 需要本地校验及人工 checks 全部通过'})
            continue
        if action in ('needsChange', 'reject') and not (item.get('comment') or '').strip():
            report['invalid'] += 1
            report['details'].append({'cardId': cid, 'result': 'invalid', 'reason': '%s 必须填写 comment' % action})
            continue
        fm = _normalize_dates(json.loads(json.dumps(real.fm, default=str)))
        body = real.body
        before_status = real.status
        today = datetime.date.today().isoformat()
        fb = {'at': datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
              'by': erp, 'action': action, 'comment': (item.get('comment') or '').strip(),
              'sessionId': data.get('sessionId')}
        if disposition is not None:fb['disposition']=disposition
        fm.setdefault('reviewFeedback', []).append(fb)
        if action == 'approve':
            if before_status != 'active':
                kb_ops.validate_transition(before_status, 'active')
            fm['status'] = 'active'
            if real.type == 'requirement':
                if pre:fm.update(requirementStage='development',workStatus='open');fm.pop('closedAt',None)
                else:fm['workStatus']='closed';fm.setdefault('closedAt',today)
            fm['lastReviewedAt'] = today
            fm['lastReviewedBy'] = erp
            fm['reviewers'] = sorted(set((fm.get('reviewers') or []) + [erp]))
        elif disposition=='delete' or (disposition is None and action=='reject' and before_status=='draft'):
            fm['status']='archived';fm['deletedAt']=today
        elif disposition=='retain' and before_status=='active' and not live:
            fm['status']='stale'
        elif action=='reject' and disposition is None and before_status!='draft':
            report['details'].append({'cardId':cid,'result':'needsManualAction','reason':'旧版结果保留原行为；需显式选择保留或删除'})
        if dry_run:
            by_id[real.id] = live if live and fm['status']=='archived' else loader.Card(root, real.path, fm, body)
            report['applied'] += 1
            report['details'].append({'cardId': cid, 'result': 'dry-run', 'action': action})
            continue
        if live and action != 'approve':
            if fm['status']=='archived':
                Path(real.path).write_text(loader.dump_card(fm,body),encoding='utf-8')
                revisions.archive(root, real)
                by_id[real.id] = live
            else:
                fm['status'] = 'draft'
                fm['revision'] = real.fm['revision'] + 1
                with open(real.path, 'w', encoding='utf-8') as f:
                    f.write(loader.dump_card(fm, body))
            ev.append_event(root, ev.make_event(root, live, 'revision-feedback', live.status, live.status, erp,
                                               item.get('comment') or action, 'review:' + session, result=action))
            rework.feedback(root,real,fb,'deleted' if fm['status']=='archived' else 'pending')
            report['applied'] += 1
            report['details'].append({'cardId': cid, 'result': 'applied', 'action': action})
            if pre:preanalysis.record_decisions(root,real,item.get('findings',{}),erp,session)
            continue
        target_path = live.path if live else real.path
        if live:
            revisions.archive(root, real, live, keep_pending=True)
        fm['revision'] = real.fm.get('revision', 1) + 1
        new_text = loader.dump_card(fm, body)
        fd, staged = tempfile.mkstemp(prefix='.review-', dir=os.path.dirname(target_path))
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                f.write(new_text)
            os.chmod(staged, os.stat(target_path).st_mode & 0o777)
            os.replace(staged, target_path)
        finally:
            if os.path.exists(staged):
                os.unlink(staged)
        if live:
            revisions.finish(root, real.id)
        if not live and real.project is None and fm['status']=='archived' and real.id in pending_by_id:
            revisions.archive(root,pending_by_id[real.id])
        _write_snapshot(root, real.id, new_text, real.project)
        new_fm, new_body, _ = loader.parse_card(target_path)
        new_hash = loader.canonical_hash(new_fm, new_body)
        by_id[real.id] = loader.Card(root, target_path, new_fm, new_body)
        touched = True
        if pre:preanalysis.record_decisions(root,real,item.get('findings',{}),erp,session)
        if action == 'approve':
            if baseline.get('sourceState', {}).get('files'):
                sources.save(root, by_id[real.id], baseline['sourceState'], confirmed=True, note='人工评审通过时的来源基线', by=erp)
            if live:
                ev.append_event(root, ev.make_event(root, live, 'revision-applied', live.status, 'active', erp,
                    '修订评审通过并替换正式版本', 'review:' + session, before_hash=live.content_hash, after_hash=new_hash))
            if real.type == 'requirement' and real.fm.get('workStatus') != 'closed' and not pre:
                ev.append_event(root, ev.make_event(root, real, 'closed', before_status, 'active', erp,
                    '需求完成评审通过', 'review:' + session, before_hash=real.content_hash, after_hash=new_hash,
                    extra={'members': aggregate.member_hashes(real, by_id)}))
            ev.append_event(root, ev.make_event(root, real, 'transition', before_status, 'active', erp,
                                                '评审通过', 'review:' + str(data.get('sessionId')),
                                                before_hash=real.content_hash, after_hash=new_hash))
            ev.append_event(root, ev.make_event(root, real, 'reviewed', 'active', 'active', erp,
                                                '评审通过', 'review:' + str(data.get('sessionId')),
                                                before_hash=new_hash, after_hash=new_hash, result='approve'))
        elif action == 'needsChange':
            ev.append_event(root, ev.make_event(root, real, 'reviewed', before_status, fm.get('status'), erp,
                                                '评审要求修改', 'review:' + str(data.get('sessionId')),
                                                before_hash=real.content_hash, after_hash=new_hash, result='needsChange'))
        else:
            aft = fm.get('status')
            ev.append_event(root, ev.make_event(root, real, 'reviewed', before_status, aft, erp,
                                                '评审拒绝', 'review:' + str(data.get('sessionId')),
                                                before_hash=real.content_hash, after_hash=new_hash, result='reject'))
        rework.feedback(root,real,fb,'resolved' if action=='approve' else 'deleted' if fm['status']=='archived' else 'pending')
        report['applied'] += 1
        report['details'].append({'cardId': cid, 'result': 'applied', 'action': action})
    if touched and not dry_run:
        cards2, _ = loader.load_cards(root)
        resolved, meta = kb_overlay.resolve_cards(root, cards2)
        kb_index.build_index(root, resolved, overlay_meta=meta)
    return report


PAGE = r'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:">
<title>知识基座 · 评审</title>
<style>
:root{--bg:#f7f8fa;--panel:#fff;--line:#e5e7eb;--text:#1f2328;--muted:#6b7280;--brand:#2563eb;--ok:#16a34a;--warn:#d97706;--bad:#dc2626;--chip:#eef2ff}
@media (prefers-color-scheme:dark){:root{--bg:#0f1115;--panel:#161a21;--line:#2a2f3a;--text:#e6e8eb;--muted:#9aa4b2;--brand:#60a5fa;--chip:#1e2a44}}
*{box-sizing:border-box}body{margin:0;font:14px/1.6 -apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif;background:var(--bg);color:var(--text)}
header{position:sticky;top:0;z-index:9;background:var(--panel);border-bottom:1px solid var(--line);padding:10px 16px;display:flex;gap:12px;align-items:center;flex-wrap:wrap}
h1{font-size:16px;margin:0}
.stats{display:flex;gap:10px;font-size:12px;color:var(--muted);flex-wrap:wrap}
.stats b{color:var(--text)}
input,textarea,select{font:inherit;color:var(--text);background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:6px 9px}
.layout{display:grid;grid-template-columns:280px 340px 1fr;height:calc(100vh - 56px)}
aside{padding:10px;overflow:auto;border-right:1px solid var(--line);background:var(--panel)}
.list{overflow:auto;border-right:1px solid var(--line);background:var(--panel)}
main{overflow:auto;padding:16px}
.chips{display:flex;flex-wrap:wrap;gap:6px}.chip{border:1px solid var(--line);background:var(--chip);border-radius:999px;padding:3px 9px;font-size:12px;cursor:pointer}
.chip.on{background:var(--brand);border-color:var(--brand);color:#fff}
.card{padding:9px 11px;border-bottom:1px solid var(--line);cursor:pointer}.card.sel{background:color-mix(in srgb,var(--brand) 12%,transparent)}
.card .t{font-weight:600}.card .id{font-size:11px;color:var(--muted);word-break:break-all}
.badge{display:inline-block;font-size:11px;border:1px solid var(--line);border-radius:6px;padding:1px 6px;margin-right:4px;color:var(--muted)}
.badge.err{color:var(--bad);border-color:var(--bad)}.badge.warn{color:var(--warn);border-color:var(--warn)}
h2{margin:0 0 2px;font-size:19px}.sub{color:var(--muted);font-size:12px;word-break:break-all}
table{width:100%;border-collapse:collapse;margin:8px 0;font-size:13px}th,td{border:1px solid var(--line);padding:5px 7px;text-align:left;vertical-align:top}
th{background:color-mix(in srgb,var(--brand) 5%,transparent)}
pre.code{background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:9px;overflow:auto;font-size:12px}
pre.diff{background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:9px;overflow:auto;font-size:12px;max-height:320px}
.reviewbox{border:1px solid var(--line);border-radius:10px;padding:10px 12px;background:var(--panel);margin-top:12px}
.reviewbox label{display:block;margin:4px 0}.reviewbox .row{display:flex;gap:14px;flex-wrap:wrap}
.checks{display:flex;gap:12px;flex-wrap:wrap;margin:6px 0}
.actions{display:flex;gap:8px;margin-top:8px;flex-wrap:wrap}
button{border:1px solid var(--line);background:var(--panel);border-radius:8px;padding:6px 10px;cursor:pointer}
button.primary{background:var(--brand);border-color:var(--brand);color:#fff}
button:disabled{opacity:.45;cursor:not-allowed}
.muted{color:var(--muted);font-size:12px}
#toast{position:fixed;right:16px;bottom:16px;background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:8px 12px;display:none}
</style></head><body>
<header>
  <div class="review-heading"><h1>知识基座 · 评审</h1><span id="export-state" class="export-state" role="status" aria-live="polite"></span><details class="review-overview"><summary>概览</summary><div class="stats" id="stats"></div></details></div>
  <div class="review-toolbar">
    <label class="muted" for="reviewer">评审人</label><input id="reviewer" placeholder="姓名或账号（必填）" size="16">
    <button class="primary" id="export">导出到知识库</button>
    <button id="download">下载一份</button>
    <details class="review-more"><summary>更多操作</summary><div class="review-more-menu"><button id="save-draft">保存填写</button><button id="load-draft">继续填写</button><button id="copy">复制评审摘要</button></div></details>
  </div>
</header>
<div class="layout">
  <aside id="filters"></aside>
  <div class="list" id="list"></div>
  <main id="detail"></main>
</div>
<div id="toast"></div>
<script id="kb-data" type="application/json">__DATA__</script>
<script>
const DATA=JSON.parse(document.getElementById('kb-data').textContent);
const CHECKS=['evidence','sections','refs','scope','forbiddenPatterns'];
function checksFor(it){return it.type==='requirement'?[...CHECKS,...(it.reviewPhase==='pre'?['intent','findings']:['acceptance','membership'])]:CHECKS}
const state={sel:null,f:{type:new Set(),status:new Set(),err:new Set()},form:{}};
function el(t,a,...k){const e=document.createElement(t);for(const [x,v] of Object.entries(a||{})){if(x==='class')e.className=v;else if(x==='html')e.innerHTML=v;else if(x==='checked'||x==='disabled')e[x]=!!v;else if(x.startsWith('on'))e.addEventListener(x.slice(2),v);else e.setAttribute(x,v)}for(const c of k){if(c==null)continue;e.appendChild(typeof c==='string'?document.createTextNode(c):c)}return e}
function append(parent,...nodes){for(const node of nodes)if(node!=null)parent.appendChild(node);}
function badge(t,c){return el('span',{class:'badge '+(c||'')},humanLabel(t))}
function hasContent(node){
  if(node==null) return false;
  if(typeof node==='string') return /\S/.test(node);
  if(node.nodeType===3) return /\S/.test(node.data||'');
  const tag=String(node.tagName||node.tag||'').toUpperCase();
  if(['INPUT','SELECT','TEXTAREA','IMG','SVG','VIDEO','AUDIO','IFRAME','CANVAS'].includes(tag)) return true;
  if(node.textContent && /\S/.test(node.textContent)) return true;
  const html=node.innerHTML;
  if(typeof html==='string' && /\S/.test(html.replace(/<[^>]*>/g,''))) return true;
  const kids=node.childNodes||node.children||[];
  for(const kid of kids) if(hasContent(kid)) return true;
  return false;
}
function reviewSection(title,...nodes){const empty=!nodes.some(hasContent);return el('details',{class:'review-section',open:'open'},el('summary',{},title),el('div',{class:'review-section-body'+(empty?' empty':'')},...nodes))}
function reviewSectionPlain(title,...nodes){const empty=!nodes.some(hasContent);return el('details',{class:'review-section',open:'open'},el('summary',{},title),el('div',{class:'review-section-body plain'+(empty?' empty':'')},...nodes))}
function reviewFold(title,...nodes){const empty=!nodes.some(hasContent);return el('details',{class:'review-section review-fold'},el('summary',{},title),el('div',{class:'review-section-body'+(empty?' empty':'')},...nodes))}
function initForm(){for(const it of DATA.items){state.form[it.cardId]={action:null,disposition:null,checks:{...it.checks},comment:'',findings:{}}}}
function renderStats(){const m=DATA.meta,s=document.getElementById('stats');s.innerHTML='';
  for(const [k,v] of [['待评审',m.cards],['已填写',Object.values(state.form).filter(f=>f.action).length],['检查错误',m.lint.errors],['检查提醒',m.lint.warnings],['生成',m.generatedAt.replace('T',' ')]]) s.appendChild(el('span',{},k+' ',el('b',{},String(v))));
}
function renderFilters(){const f=document.getElementById('filters');f.innerHTML='';
  const total=state.f.type.size+state.f.status.size+state.f.err.size+Number(!!state.progress&&state.progress!=='all');
  const toggle=el('button',{type:'button',class:'review-filter-toggle','aria-expanded':String(!!state.expanded),
    onclick:()=>{state.expanded=!state.expanded;renderFilters();document.getElementById('review-filter-toggle')?.focus();},
    id:'review-filter-toggle'},state.expanded?'收起筛选':'筛选'+(total?' · '+total:''));
  f.className=state.expanded?'expanded':'';
  f.appendChild(toggle);
  const mk=(title,vals,set)=>{const box=el('div',{class:'facet'},el('h3',{},title));const cs=el('div',{class:'chips'});
    for(const v of vals){const on=set.has(v);cs.appendChild(el('button',{class:'chip'+(on?' on':''),onclick:()=>{on?set.delete(v):set.add(v);renderFilters();renderList(true)}},humanLabel(v)))}box.appendChild(cs);f.appendChild(box)};
  const types=[...new Set(DATA.items.map(i=>i.type))],st=[...new Set(DATA.items.map(i=>i.status))];
  mk('类型',types,state.f.type);mk('状态',st,state.f.status);
  f.appendChild(el('div',{class:'facet select-facet'},el('h3',{},'填写进度'),choicePicker([['all','全部进度'],['pending','未填写'],['filled','已填写']],state.progress||'all',value=>{state.progress=value;renderList(true);},'评审填写进度')));
  const search=el('input',{placeholder:'搜索标题、正文或标识',value:state.query||'', 'aria-label':'搜索评审卡片'});search.addEventListener('input',()=>{state.query=search.value;renderList(true);});f.appendChild(el('div',{class:'facet search-facet'},el('h3',{},'搜索'),search));
  const er=el('div',{class:'chips'});['有错误','无错误'].forEach((lab,idx)=>{const on=state.f.err.has(idx);er.appendChild(el('button',{class:'chip'+(on?' on':''),onclick:()=>{on?state.f.err.delete(idx):state.f.err.add(idx);renderFilters();renderList(true)}},lab))});
  f.appendChild(el('div',{class:'facet'},el('h3',{},'质量检查'),er));
}
function match(i){if(state.query&&!searchableText(state.query,[i.title,i.cardId,i.summary,i.searchTerms,(i.bodyHtml||'').replace(/<[^>]*>/g,' ')]))return false;if(state.progress==='pending'&&state.form[i.cardId]?.action)return false;if(state.progress==='filled'&&!state.form[i.cardId]?.action)return false;if(state.f.type.size&&!state.f.type.has(i.type))return false;if(state.f.status.size&&!state.f.status.has(i.status))return false;
  if(state.f.err.size){const has=i.issues.some(x=>x.severity==='error');if(state.f.err.size===1&&state.f.err.has(0)&&!has)return false;if(state.f.err.size===1&&state.f.err.has(1)&&has)return false}return true}
function renderList(sync=false){const list=document.getElementById('list');list.innerHTML='';
  const items=DATA.items.filter(match);
  if(sync&&!items.some(i=>i.cardId===state.sel)){
    if(items.length){select(items[0].cardId);return;}
    state.sel=null;renderDetail();
  }
  const makeCard=i=>{const errs=i.issues.filter(x=>x.severity==='error').length;const act=(state.form[i.cardId]&&state.form[i.cardId].action)||'';
    const meta=el('div',{class:'meta'},
      badge(i.type,'type ty-'+i.type),
      badge(i.status,'status st-'+i.status),
      i.workStatus?badge(cardProgressLabel(i),'work w-'+i.workStatus):null,
      errs?badge('错误 '+errs,'err'):null,
      el('span',{class:'fill-dot'+(act?' on '+act:''),title:act?({approve:'已通过',needsChange:'需修改',reject:'已拒绝'}[act]||'已填写'):'尚未填写评审结论','aria-label':act?'已填写':'未填写'}));
    return el('div',{class:'card'+(state.sel===i.cardId?' sel':''),onclick:()=>select(i.cardId)},
      el('div',{class:'t'},i.title),el('div',{class:'id'},i.cardId),meta);};
  list.appendChild(cardNavigation(items,'cardId',makeCard));
  if(!items.length)list.appendChild(el('p',{class:'muted',style:'padding:12px'},'无匹配项'));
}
function select(id){state.sel=id;renderList();renderDetail();document.getElementById('detail').scrollTop=0}
function renderDetail(){const d=document.getElementById('detail');const it=DATA.items.find(x=>x.cardId===state.sel);
  if(!it){d.innerHTML='<p class="muted">当前没有匹配的评审项</p>';return}
  const form=state.form[it.cardId];d.innerHTML='';
  d.appendChild(el('h2',{},it.title));d.appendChild(el('div',{class:'sub'},it.cardId+'　'+it.path));
  d.appendChild(el('div',{},badge(it.type),badge(it.status),badge('revision '+it.revision),it.workStatus?badge(cardProgressLabel(it)):null));
  const meta=el('dl',{class:'review-card-meta'});
  const fields=[['域 / 模块',[it.domain,it.module].filter(Boolean).join(' / ')],['负责人',it.owner]];
  if((it.scope?.products||[]).length)fields.splice(1,0,['产品',it.scope.products.join('、')]);
  if((it.aliases||[]).length)fields.push(['别名',it.aliases.join('、')]);
  for(const [label,value] of fields)
    meta.appendChild(el('div',{class:'review-meta-item'},el('dt',{},label),el('dd',{},value||'—')));
  meta.appendChild(el('div',{class:'review-meta-item review-meta-summary'},el('dt',{},'摘要'),el('dd',{},it.summary||'—')));
  d.appendChild(meta);
  if(it.type==='requirement')d.appendChild(el('p',{class:'muted requirement-hint'},it.reviewPhase==='pre'?'这是需求预评审：人工通过并应用后，需求成立并进入开发；不会关闭需求。请逐项裁决预分析线索。':'这是需求提测：通过并应用后关闭需求。请确认验收结果、最终关联清单与子需求完成情况；关联卡片不会自动获批。开发前的需求不宜通过。'));
  const members=(it.aggregation||{}).members||[];
  const tree=(it.aggregation||{}).tree||[];
  if(tree.length)d.appendChild(reviewSection('包含关系',containmentTree(tree)));
  const related=members.filter(m=>m.relation!=='contains');
  if(related.length)d.appendChild(reviewSection('关联成员',relatedCards(related)));
  if(it.revisionBase)d.appendChild(el('p',{class:'muted'},'独立修订评审：通过后替换正式版；需修改或拒绝均保留当前正式版。'));
  if(it.replay?.length){
    const test=el('div',{class:'review-evidence'});
    for(const q of it.replay){
      const stateText=q.live===undefined?'反馈待核对':(q.goal?q.goal+' · ':'')+'正式版'+(q.live?'符合预期':'未达预期')+' → 候选预演'+(q.preview?'符合预期':'未达预期');
      test.appendChild(el('div',{class:'review-question'},el('strong',{},q.query),
        el('span',{class:q.change==='regressed'?'regressed':'muted'},stateText),
        q.note&&q.note!==q.query?el('p',{},q.note):null,q.expected?el('p',{},'参考意见 · '+q.expected):null));
    }
    d.appendChild(reviewSection('关联问题与反馈 · '+it.replay.length,test,
      el('p',{class:'muted'},'预演同时代入可见的候选稿。排名符合预期后，还需核对实际回答。')));
  }
  if(it.closeout){const blockers=it.closeout.deliveryBlockers||[];d.appendChild(reviewSection('需求收尾与知识整理',el('p',{class:'muted'},blockers.length?'需先处理以下事项，再刷新完成评审：':'请人工确认实际验收、关联知识与交付范围。'),el('ul',{},...blockers.map(x=>el('li',{},x))),reviewFold('查看完整收尾记录',el('pre',{class:'code'},JSON.stringify(it.closeout,null,2)))));}
  if((it.quality||{}).warnings?.length)d.appendChild(reviewSection('证据验证边界',el('ul',{},...it.quality.warnings.map(x=>el('li',{},x)))));
  if(it.acl==='restricted')d.appendChild(el('p',{style:'color:var(--bad)'},'受限内容：仅在本地评审，请勿分发页面'));
  if(it.issues.length){const t=el('table',{},el('thead',{},el('tr',{},el('th',{},'级别'),el('th',{},'规则'),el('th',{},'说明'))),el('tbody',{},...it.issues.map(x=>el('tr',{},el('td',{},({error:'错误',warning:'提醒',info:'提示'}[x.severity]||x.severity)),el('td',{},x.rule),el('td',{},x.message)))));
    d.appendChild(reviewSection('知识质量检查',el('p',{class:'muted'},'检查卡片结构、引用和适用范围等规范。'),t))} else d.appendChild(reviewSection('知识质量检查',el('p',{class:'muted'},'检查卡片结构、引用和适用范围等规范。'),el('p',{},'未发现问题')));
  d.appendChild(reviewSectionPlain('正文',el('div',{html:it.bodyHtml})));
  for(const src of it.sourceSections||[]){
    const title='对照原文 · '+src.title+' · '+src.version;
    if(src.error)d.appendChild(reviewSection(title,el('p',{class:'muted'},src.error)));
    else{
      const section=(src.text.length>650&&!src.changed)?reviewFold:reviewSection;
      d.appendChild(section(title,el('p',{class:'muted'},src.origin+' · '+src.location),
        src.changed?el('p',{style:'color:var(--warn)'},'资料已更新到 '+src.latest+'，本节已修改或移除，请核对后再评审。'):null,
        el('pre',{class:'source-reading'},src.text)));
    }
  }
  d.appendChild(reviewSection('变更对比',el('pre',{class:'diff'},it.diff.text)));
  if(it.reviewFeedback?.length)d.appendChild(reviewSection('历次评审记录与意见',el('ul',{},...it.reviewFeedback.map(f=>el('li',{},f.by+' · '+f.at+' · '+({approve:'通过',needsChange:'需修改',reject:'不通过'}[f.action]||f.action)+(f.disposition?' · '+(f.disposition==='retain'?'保留':'删除'):'')+' · '+(f.comment||''))))));
  if(it.rework?.response)d.appendChild(reviewSection('本轮修订对意见的处理说明',el('p',{},it.rework.response)));
  if((it.sourceState||{}).unresolved?.length)d.appendChild(reviewFold('尚未定位的来源 · '+it.sourceState.unresolved.length,el('pre',{class:'code'},JSON.stringify(it.sourceState.unresolved,null,2))));
  d.appendChild(reviewFold('查看适用范围、引用与证据',el('pre',{class:'code'},JSON.stringify({scope:it.scope,refs:it.refs,evidence:it.evidence,relations:it.relations},null,2))));
  if(it.reviewPhase==='pre')renderFindings(d,it,form);
  const box=el('div',{class:'reviewbox'});
  const seg=el('div',{class:'segmented',role:'group','aria-label':'评审结论'});
  for(const [value,label,cls,icon] of [['approve','通过','ok','✓'],['needsChange','需修改','warn','✎'],['reject','拒绝','bad','✕']]){
    const on=form.action===value;
    seg.appendChild(el('button',{type:'button',class:'seg '+cls+(on?' on':''),'aria-pressed':on?'true':'false',
      title:(on?'再次点击取消本项结论':(value==='approve'?(it.type==='requirement'?(it.reviewPhase==='pre'?'需求成立并进入开发':'通过提测并关闭这份需求'):'通过：转为正式知识'):(value==='needsChange'?'按意见修订后再审':'拒绝并归档'))),
      onclick:()=>{setAction(form,value);markChanged();renderDetail();}},
      el('span',{class:'seg-icon','aria-hidden':'true'},icon),el('span',{},label)));
  }
  box.appendChild(el('div',{class:'review-form-section'},el('div',{class:'review-form-title'},'评审结论'),seg));
  if(form.action&&form.action!=='approve'){
    const choice=choicePicker([['','请选择：保留或删除'],['retain','保留，按意见修订后再次审核'],['delete','删除（归档，保留历史）']],form.disposition||'',value=>{form.disposition=value||null;markChanged();renderDetail();},'不通过卡片的处置');
    append(box,el('div',{class:'field-row'},el('span',{class:'field-label'},'后续处置'),choice),
      el('p',{class:'muted'},it.revisionBase?'删除只撤下这份修订稿，原正式版保持不变。':'保留后可批量修订再审；删除从有效知识移除，历史仍可追溯。'));
  }
  const cks=el('div',{class:'checks'});
  for(const k of checksFor(it)){const cb=el('input',{type:'checkbox'});cb.checked=!!form.checks[k];cb.addEventListener('change',()=>{form.checks[k]=cb.checked;markChanged();renderDetail()});
    cks.appendChild(el('label',{},cb,' '+({evidence:'来源与证据已核对',sections:'正文结构与结论已核对',refs:'引用已核对',scope:'适用范围已核对',forbiddenPatterns:'内容表达已检查',intent:'需求目标、范围与验收标准已确认',findings:'预分析线索已裁决，阻塞问题已明确',acceptance:'验收结果与完成总结已核对',membership:'最终关联清单已梳理、子需求已完成'}[k]||k)))}
  box.appendChild(el('div',{class:'review-form-section'},el('div',{class:'review-form-title'},'检查项',el('span',{},'通过前逐项确认')),cks));
  const ta=el('textarea',{id:'review-comment',rows:'3',placeholder:'需修改或拒绝时，请填写具体意见'},form.comment);ta.addEventListener('input',()=>{form.comment=ta.value;markChanged()});
  box.appendChild(el('div',{class:'review-form-section'},el('label',{class:'review-form-title',for:'review-comment'},'评审意见'),ta));
  const allOk=checksFor(it).every(k=>form.checks[k])&&findingsReady(it,form);const can=form.action==='approve'?allOk:!!form.action&&!!(form.comment||'').trim()&&['retain','delete'].includes(form.disposition);
  const missing=[];
  if(!form.action)missing.push('选择结论');
  else if(form.action==='approve'){if(!allOk)missing.push('勾选检查项');}
  else{if(!['retain','delete'].includes(form.disposition))missing.push('选择保留或删除');if(!(form.comment||'').trim())missing.push('填写评审意见');}
  const actions=el('div',{class:'actions'},
    el('button',{class:'ghost',onclick:()=>{state.form[it.cardId]={action:null,disposition:null,checks:{...it.checks},comment:'',findings:{}};markChanged();renderDetail();}},'清除本项结论'),
    el('span',{id:'review-action-hint',class:'action-hint '+(can?'ok':'muted')},can?'本项已就绪':'待补齐：'+missing.join(' / ')),
    el('button',{id:'complete-review-item',class:'primary',disabled:!can,title:can?'记录本项结论到页面（点右侧导出才会落盘）':'完成以上待补齐项后再继续',
      onclick:()=>{toast('本项已记录在页面内；点「导出到知识库」才会写入磁盘');}},'完成本项'),
    el('button',{onclick:()=>{submitExport();}},'导出到知识库'));
  box.appendChild(actions);
  d.appendChild(box);
}
function collect(){const erp=document.getElementById('reviewer').value.trim();
  const items=DATA.items.filter(it=>state.form[it.cardId].action).map(it=>{const f=state.form[it.cardId];return {cardId:it.cardId,action:f.action,baseRevision:it.baseRevision,baseContentHash:it.baseContentHash,checks:f.checks,comment:f.comment,findings:f.findings||{},...(f.action==='approve'?{}:{disposition:f.disposition})}});
  return {dispositionRequired:true,schemaVersion:'__SV__',sessionId:DATA.meta.sessionId,generator:{name:'kb',version:'__KB_VERSION__'},reviewers:[{erp:erp,role:'owner',at:new Date().toISOString()}],items:items}}
function toast(m){const t=document.getElementById('toast');t.textContent=m;t.style.display='block';setTimeout(()=>t.style.display='none',2600)}
document.getElementById('export').addEventListener('click',submitExport);
document.getElementById('download').addEventListener('click',download);
document.getElementById('copy').addEventListener('click',async()=>{const erp=document.getElementById('reviewer').value.trim();
  const lines=DATA.items.filter(it=>state.form[it.cardId].action).map(it=>{const f=state.form[it.cardId];return it.cardId+' '+f.action+(f.disposition?' · '+(f.disposition==='retain'?'保留':'删除'):'')+(f.comment?'（'+f.comment+'）':'')});
  const txt='评审人 '+erp+'\n'+lines.join('\n');try{await navigator.clipboard.writeText(txt);toast('已复制')}catch(e){alert(txt)}});
initForm();renderStats();renderFilters();renderList();
</script></body></html>
'''.replace('__SV__', SCHEMA_VERSION).replace('__KB_VERSION__', __version__)

from . import review_ui
PAGE=PAGE.replace('</style>',review_ui.CSS+'\n</style>',1)
PAGE=PAGE.replace('initForm();renderStats();renderFilters();renderList();',review_ui.JS+'\ninitForm();renderStats();renderFilters();renderList();\nif(DATA.initialDraft)restoreReviewDraft(DATA.initialDraft);if(!DATA.initialDraft)restoreAutosave();updateExportState();showPurposeNotice();')

PAGE=PAGE.replace('</header>','<div id="review-notice" role="alert" style="width:100%;color:var(--warn)"></div></header><div id="purpose-notice" class="purpose-notice" role="note" hidden></div><div id="export-result" class="export-result" role="status" hidden></div>',1).replace('alert(', 'reviewAlert(')

PAGE=PAGE.replace('if(DATA.initialDraft)restoreReviewDraft(DATA.initialDraft);','if(DATA.initialDraft)restoreReviewDraft(DATA.initialDraft);if(DATA.initialCard&&DATA.items.some(it=>it.cardId===DATA.initialCard))select(DATA.initialCard);else renderList(true);')

from . import relation_tree
PAGE=PAGE.replace('</style>',relation_tree.CSS+'\n</style>',1)
PAGE=PAGE.replace('const DATA=',relation_tree.JS+'\nconst DATA=',1)
