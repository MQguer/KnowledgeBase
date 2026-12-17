"""File-level provenance and explicit freshness follow-up; no network access."""
import datetime
import json
from pathlib import Path

from . import loader, events, feedback


def document_snapshot(card,symbols):
    files,unresolved=[],[]
    repos=symbols.repos if symbols else {}
    for item in card.evidence_items:
        if item.get('kind')!='doc':continue
        ref=item.get('ref','');repo,sep,rel=ref.partition(':')
        if sep and repo in repos:
            base=Path(repos[repo]);candidate=base/rel
            metadata={'repo':repo,'path':rel}
        elif not sep:
            base=Path(card.root);candidate=base/ref
            metadata={'base':'knowledge','path':ref}
        else:
            unresolved.append({'ref':ref,'reason':'外部文档需人工核对；本工具不联网读取'});continue
        if candidate.is_file() and candidate.resolve().is_relative_to(base.resolve()):
            files.append(dict(metadata,sha256=loader.source_hash(str(candidate))))
        else:unresolved.append({'ref':ref,'reason':'文档未定位到本地可迁移文件'})
    return {'files':files,'unresolved':unresolved}


def snapshot(card, symbols):
    files, unresolved = {}, []
    if symbols is None:
        docs=document_snapshot(card,None)
        return {'files':docs['files'],'unresolved':[dict(r,reason='仓库未映射') for r in card.code_refs]+docs['unresolved']}
    for r in card.code_refs:
        matches=[]
        repos=[r.get('repo')] if r.get('repo') else list(symbols.repos)
        for repo in repos:
            if repo not in symbols.repos:
                continue
            kind, ref = r.get('kind'), r.get('ref','')
            if kind in ('method','class'):
                cls=ref.split('#')[0].split('.')[-1]
                fp=symbols.class_files.get((repo,cls))
                if fp and symbols.resolve(repo,kind,ref)[0] is True:
                    matches.append((repo,Path(fp)))
            elif kind=='component':
                for rel in symbols.source_files.get(repo,[]):
                    if rel.endswith('/src/'+ref) or rel.endswith('/'+ref) or str(Path(rel).with_suffix('')).endswith('/'+ref):
                        matches.append((repo,Path(symbols.repos[repo])/rel))
            elif kind=='api':
                matches.extend((repo,Path(fp)) for fp in symbols.api_files.get((repo,ref),[]))
        if not matches:
            unresolved.append(dict(r,reason='未定位到唯一符号来源或暂不支持此类型'))
        for repo,fp in matches:
            rel=str(fp.relative_to(symbols.repos[repo]))
            files[(repo,rel)]={'repo':repo,'path':rel,'sha256':loader.source_hash(str(fp))}
    docs=document_snapshot(card,symbols)
    return {'files':list(files.values())+docs['files'],'unresolved':unresolved+docs['unresolved']}


def path(root,cid,project=None):return Path(root)/'sources'/(((project+'__') if project else '')+cid.replace('/','__')+'.json')


def save(root,card,state,confirmed=False,note='',by='unknown'):
    record=dict(state,cardId=card.id,project=card.project,cardHash=card.content_hash,confirmed=confirmed,note=note,by=by,
                capturedAt=datetime.datetime.now().astimezone().isoformat(timespec='seconds'))
    dest=path(root,card.id,card.project);dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return record


def compare(state,repos,root=None):
    changes, unavailable=[],[]
    for f in state.get('files',[]):
        if f.get('base')=='knowledge' and root:
            fp=Path(root)/f['path']
        elif f.get('repo') in repos:
            fp=Path(repos[f['repo']])/f['path']
        else:
            unavailable.append(dict(f,reason='仓库或知识目录未映射'));continue
        if not fp.is_file():
            changes.append(dict(f,reason='来源文件已删除'));continue
        if loader.source_hash(str(fp))!=f['sha256']:
            changes.append(dict(f,reason='来源内容已变化'))
    return changes,unavailable


def scan(root,cards,repos,project=None):
    from . import revisions
    out=[];pending={c.id for c in revisions.pending(root)[0]}
    for card in cards:
        def issue(reason,detail):
            out.append({'cardId':card.id,'owner':card.fm.get('owner'),'reason':reason,'detail':detail,
                        'next':'revise 或核对后 health confirm'})
        record=path(root,card.id,card.project)
        if record.exists():
            state=json.loads(record.read_text(encoding='utf-8'))
            changes,unavailable=compare(state,repos,root)
            if changes:issue('sourceChanged',changes)
            if unavailable:issue('sourceUnavailable',unavailable)
            if state.get('unresolved'):issue('sourceUnresolved',state['unresolved'])
            if state.get('cardHash')!=card.content_hash:issue('cardChanged','来源基线对应其他卡片内容，请复核')
        elif card.code_refs or any(e.get('kind')=='doc' for e in card.evidence_items):
            issue('sourceUntracked','尚无来源指纹；capture 可建立比较基线，不等于人工确认有效')
        if card.id in pending:issue('pendingRevision','存在独立修订稿，正式版仍在使用')
        until=card.fm.get('validUntil');last=card.fm.get('lastReviewedAt')
        today=datetime.date.today()
        if until and str(until)<str(today):issue('expired',str(until))
        if last and datetime.date.fromisoformat(str(last))+datetime.timedelta(days=card.fm.get('reviewIntervalDays',180))<today:
            issue('reviewDue',str(last))
        if card.status=='stale':issue('stale','卡片已标记待复核')
    from . import materials
    known={c.id:c for c in cards}
    for material in materials.inventory(root, cards, any(c.fm['acl']=='restricted' for c in cards)):
        for link in material['references']:
            if link['changed']:
                cid = link['cardId']
                out.append({'cardId':cid, 'owner':known[cid].fm.get('owner'), 'reason':'materialChanged',
                            'detail':dict(link, name=material['name'], latest=material['version']),
                            'next':'核对新版章节，修订正文或更新卡片依据'})
    for f in feedback.visible_items(root,cards,project):
        if f.get('resolved') or f['kind']!='error':continue
        for cid in f.get('cards',[]):
            if cid in known:
                out.append({'cardId':cid,'owner':known[cid].fm.get('owner'),'reason':'reportedError','detail':f['note'],'feedbackId':f['id'],'next':'核实反馈并修订，完成后 feedback resolve'})
    return {'items':out,'coverage':'文件级保守检测；未变化不等于业务语义已验证，无法映射的来源单独列出'}


def capture(root,card,symbols,confirm=False,note='',by='unknown'):
    state=snapshot(card,symbols)
    if confirm and (not note.strip() or ((card.code_refs or card.evidence_items) and (not state['files'] or state['unresolved']))):
        raise SystemExit('确认需填写核对说明，并完整定位已声明代码来源；不能把无法检查当作有效')
    result=save(root,card,state,confirm,note,by)
    events.append_event(root,events.make_event(root,card,'source-confirmed' if confirm else 'source-captured',
        card.status,card.status,by,note or '记录来源比较基线','health'))
    return result
