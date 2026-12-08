"""Portable analysis evidence and human findings, reusing requirement review sessions."""
import copy
import datetime
import json
import re
import subprocess
import zipfile
from pathlib import Path
from . import prd, anchors, loader


def _git(repo,*args):
    try:
        p=subprocess.run(['git','-C',str(repo),*args],capture_output=True,timeout=10)
        return p.stdout.decode('utf-8',errors='replace').rstrip('\n') if p.returncode==0 else None
    except (OSError,subprocess.TimeoutExpired):return None


def repositories(mapping):
    result={}
    for alias,path in sorted(mapping.items()):
        dirty=_git(path,'ls-files','--modified','--deleted','--others','--exclude-standard','-z')
        staged=_git(path,'diff','--cached','--name-only','--no-renames','-z')
        files={}
        for rel in sorted((set((dirty or '').split('\0'))|set((staged or '').split('\0')))- {''}):
            p=Path(path)/rel
            files[rel]=loader.source_hash(str(p)) if p.is_file() and p.resolve().is_relative_to(Path(path).resolve()) else None
        result[alias]={'commit':_git(path,'rev-parse','HEAD'),'dirty':bool(files),'workingFiles':files}
    return result


def _file(base,rel):
    p=Path(base)/rel
    if not p.is_file() or not p.resolve().is_relative_to(Path(base).resolve()):raise ValueError('证据文件不存在或越界: '+rel)
    return p


def _evidence(root,doc,row,mapping,d):
    e=copy.deepcopy(row);kind=e.get('kind')
    if kind=='prd':
        if e.get('anchor'):
            found=next((a for a in anchors.current(root,doc) if a['id']==e['anchor']),None)
            if not found:raise ValueError('证据锚点不存在')
            e.update(hash=found['intentHash'],text=found['text'])
        else:
            found=next((s for s in d['sections'] if s['id']==e.get('section')),None)
            if not found:raise ValueError('证据章节不存在')
            e.update(hash=found['intentHash'],text=found['text'])
    elif kind=='card':
        c=prd.cards(root).get(e.get('cardId'))
        if not c:raise ValueError('证据卡片不存在')
        if c.fm.get('acl')=='restricted':raise ValueError('预分析不导入受限卡片；请使用非受限依据或单独核对')
        e.update(hash=c.content_hash,revision=c.fm['revision'],text=loader.dump_card(c.fm,c.body))
    elif kind=='code':
        if e.get('repo') not in mapping:raise ValueError('证据仓库未映射')
        p=_file(mapping[e['repo']],e.get('path',''));lines=p.read_text(encoding='utf-8',errors='replace').splitlines()
        start=e.get('start',1);end=e.get('end',min(start+39,len(lines)))
        if not isinstance(start,int) or not isinstance(end,int) or start<1 or end<start or end>len(lines):raise ValueError('证据行号无效')
        e.update(hash=loader.source_hash(str(p)),start=start,end=end,sourceCommit=_git(mapping[e['repo']],'rev-parse','HEAD'),text='\n'.join(lines[start-1:end]))
    else:raise ValueError('证据 kind 仅支持 prd/card/code')
    return e


def _basis(root,doc,sections,ids):
    if ids:
        known={a['id']:a for a in anchors.current(root,doc)}
        if set(ids)-known.keys() or any(known[x]['section'] not in sections for x in ids):raise ValueError('线索锚点不存在或不属于关联章节')
        return {x:known[x]['intentHash'] for x in ids}
    d=prd.show(root,doc);known={s['id']:s for s in d['sections']}
    if not sections or set(sections)-known.keys():raise ValueError('线索需关联有效章节或锚点')
    return {s:known[s]['intentHash'] for s in sections}


def _retrieval_repositories(row):
    return set(row['scope'].get('repositories',[]))|{e['repo'] for e in row.get('evidence',[]) if e['kind']=='code'}


def save(root,doc,plan):
    d=prd.show(root,doc)
    if plan.get('version')!=d['version']:raise ValueError('分析版本过期')
    mapping=loader.repo_mapping(root);old=prd.read(prd.folder(root,doc)/'analysis.json',{})
    findings={f['id']:f for f in old.get('findings',[])} if plan.get('partial') else {}
    seen=set()
    for row in plan.get('findings',[]):
        fid=row.get('id','')
        if not re.fullmatch('[a-z0-9][a-z0-9-]{0,63}',fid) or fid in seen:raise ValueError('线索 ID 无效或重复')
        seen.add(fid)
        if not str(row.get('text','')).strip():raise ValueError('线索需说明')
        verification=row.get('verification','pending')
        if verification not in ('verified','pending','excluded'):raise ValueError('线索技术核查状态无效')
        if verification=='excluded' and not row.get('reason','').strip():raise ValueError('排除线索需说明原因')
        section_ids=row.get('sections',[]);ids=row.get('anchors',[])
        basis=_basis(root,doc,section_ids,ids)
        evidence=[_evidence(root,doc,e,mapping,d) for e in row.get('evidence',[])]
        if not evidence:raise ValueError('线索需来源证据；材料不足请引用问题对应的 PRD 并标 pending')
        f={k:copy.deepcopy(row[k]) for k in ('id','text','sections','anchors','reason','impact') if k in row}
        f.update(verification=verification,blocking=row.get('blocking',True),basis=basis,evidence=evidence)
        f['fingerprint']=prd.digest(f);findings[fid]=f
    retrieval=copy.deepcopy(plan.get('retrieval',old.get('retrieval',[]) if plan.get('partial') else []))
    refreshed='retrieval' in plan or not plan.get('partial')
    for row in (retrieval if refreshed else []):
        if not row.get('query','').strip() or not isinstance(row.get('scope'),dict) or not row['scope']:raise ValueError('检索记录需关键词与实际范围')
        if row.get('outcome') not in ('found','unknown','not-implemented'):raise ValueError('未命中必须标 unknown；确认未实现需单独依据')
        if row['outcome']=='not-implemented' and not any(e.get('kind') in ('code','card') for e in row.get('evidence',[])):raise ValueError('确认未实现需提供限定范围的实现核查证据，不能仅用 PRD 目标证明')
        if row.get('evidence'):row['evidence']=[_evidence(root,doc,e,mapping,d) for e in row['evidence']]
        if row.get('matches'):
            row['matchedCards']=[_evidence(root,doc,{'kind':'card','cardId':m['cardId']},mapping,d) for m in row['matches']]
            for original,captured in zip(row['matches'],row['matchedCards']):
                if original.get('contentHash',captured['hash'])!=captured['hash'] or original.get('revision',captured['revision'])!=captured['revision']:raise ValueError('检索引用已变化，请重新核对：'+original['cardId'])
    involved=set(plan.get('repositories',[]))
    for f in findings.values():involved.update(e['repo'] for e in f['evidence'] if e['kind']=='code')
    for r in retrieval:
        involved.update(_retrieval_repositories(r))
    repo_state=repositories({k:mapping[k] for k in involved if k in mapping})
    for row in retrieval:
        baseline=repo_state if refreshed else old.get('repositories',{})
        if refreshed or 'repositories' not in row:row['repositories']={k:baseline[k] for k in _retrieval_repositories(row) if k in baseline}
    data={'document':doc,'version':d['version'],'findings':list(findings.values()),'retrieval':retrieval,'repositories':repo_state,'unavailableRepositories':sorted(involved-mapping.keys())}
    signature=prd.digest(data);data['signature']=signature
    prd.write(prd.folder(root,doc)/'analysis.json',data);prd.write(prd.folder(root,doc)/'analyses'/('analysis-'+signature+'.json'),data)
    return view(root,doc)


def _evidence_stale(root,doc,refs,mapping):
    try:
        for e in refs:
            now=_evidence(root,doc,e,mapping,prd.show(root,doc))
            if now['hash']!=e['hash']:return True
    except (ValueError,OSError):return True
    return False


def _stale(root,doc,f,mapping):
    try:
        if f['basis']!=_basis(root,doc,f.get('sections',[]),f.get('anchors',[])):return True
    except (ValueError,OSError):return True
    return _evidence_stale(root,doc,f['evidence'],mapping)


def view(root,doc):
    data=prd.read(prd.folder(root,doc)/'analysis.json',{'document':doc,'findings':[],'retrieval':[],'repositories':{}})
    records=[]
    for p in sorted((prd.folder(root,doc)/'decisions').glob('*.json')):records.extend(prd.read(p,[]))
    mapping=loader.repo_mapping(root);known=prd.cards(root)
    for f in data['findings']:
        f['stale']=_stale(root,doc,f,mapping)
        history=sorted([r for r in records if r['findingId']==f['id']],key=lambda r:r['at'])
        f['history']=history
        valid=[r for r in history if r['fingerprint']==f['fingerprint']]
        f['decision']=valid[-1] if valid and not f['stale'] else None
        restricted=any(e.get('kind')=='card' and known.get(e.get('cardId')) and known[e['cardId']].fm.get('acl')=='restricted' for e in f['evidence'])
        if restricted:
            f.update(text='线索涉及受限知识，请重新提供可用依据',evidence=[],history=[],decision=None,stale=True,restricted=True)
    data['affectedFindings']=[f['id'] for f in data['findings'] if f['stale']]
    scoped={k for row in data.get('retrieval',[]) if row['outcome']=='not-implemented' for k in _retrieval_repositories(row)}
    current_repos=repositories({k:mapping[k] for k in scoped if k in mapping})
    for i,row in enumerate(data.get('retrieval',[])):
        refs=row.get('evidence',[])+row.get('matchedCards',[])
        row['stale']=_evidence_stale(root,doc,refs,mapping)
        if row['outcome']=='not-implemented':
            baseline=row.get('repositories',data.get('repositories',{}))
            row['stale']=row['stale'] or any(k not in current_repos or baseline.get(k)!=current_repos[k] for k in _retrieval_repositories(row))
        row['currentOutcome']='unknown' if row['stale'] else row['outcome']
        if any(e.get('kind')=='card' and known.get(e.get('cardId')) and known[e['cardId']].fm.get('acl')=='restricted' for e in refs):
            data['retrieval'][i]={'query':'检索记录涉及受限知识','scope':{},'outcome':'unknown','restricted':True,'limitations':['请重新提供可用依据']}
    data['currentVersion']=prd.state(root,doc)['version']
    return data


def for_requirement(root,card):
    ref=card.fm.get('prdRef')
    if not ref:return {'findings':[],'hash':prd.digest([])}
    data=view(root,ref['document']);selected=[]
    for f in data['findings']:
        relevant=bool(set(f.get('sections',[]))&set(ref['sections']))
        if f.get('anchors') and ref.get('anchors'):relevant=bool(set(f['anchors'])&set(ref['anchors']))
        if relevant:
            basis=prd.digest([card.body,ref])
            same=[r for r in f['history'] if r['cardId']==card.id and r.get('requirementBasis')==basis and r['fingerprint']==f['fingerprint']]
            f['decision']=same[-1] if same and not f['stale'] else None
            selected.append(f)
    return {'findings':selected,'hash':prd.digest([{k:f[k] for k in ('id','fingerprint','stale','decision')} for f in selected])}


def validate_review(root,card,baseline,submitted,approving):
    current=for_requirement(root,card)
    if baseline.get('hash')!=current['hash']:raise ValueError('预分析线索或裁决已变化，请重新生成评审')
    if not isinstance(submitted,dict):raise ValueError('线索裁决需为对象')
    known={f['id']:f for f in current['findings']}
    if set(submitted)-known.keys():raise ValueError('未知线索裁决')
    for fid,row in submitted.items():
        if row.get('verdict') not in ('accept','reject','defer') or not row.get('reason','').strip():raise ValueError('线索需接受/驳回/待定及理由')
    if approving:
        from .delivery import source_blockers
        issues=source_blockers(root,card)
        if issues:raise ValueError('; '.join(issues))
        for f in current['findings']:
            decision=submitted.get(f['id']) or f.get('decision')
            if f['stale']:raise ValueError('线索依据已变化: '+f['id'])
            if not decision or (decision['verdict']=='defer' and f['blocking']):raise ValueError('线索尚未裁决或仍阻塞: '+f['id'])
    return current


def record_decisions(root,card,submitted,by,session):
    ref=card.fm.get('prdRef')
    if not ref or not submitted:return
    known={f['id']:f for f in for_requirement(root,card)['findings']}
    rows=[dict(findingId=fid,fingerprint=known[fid]['fingerprint'],cardId=card.id,requirementBasis=prd.digest([card.body,ref]),by=by,sessionId=session,at=datetime.datetime.now(datetime.timezone.utc).isoformat(),verdict=row['verdict'],reason=row['reason']) for fid,row in submitted.items()]
    prd.write(prd.folder(root,ref['document'])/'decisions'/(session+'-'+card.id.replace('/','__')+'.json'),rows)


def package(root,doc,out=None):
    d=prd.show(root,doc);all_cards=prd.cards(root)
    if any(c.fm.get('acl')=='restricted' and c.fm.get('prdRef',{}).get('document')==doc for c in all_cards.values()):raise ValueError('文档关联受限内容，不能导出普通分析包')
    analysis=view(root,doc);linked={c.id:c for c in all_cards.values() if c.fm.get('prdRef',{}).get('document')==doc}
    if any(f.get('restricted') for f in analysis['findings']) or any(r.get('restricted') for r in analysis['retrieval']):raise ValueError('分析包涉及受限知识')
    for f in analysis['findings']:
        for e in f['evidence']:
            if e['kind']=='card' and e['cardId'] in all_cards:linked[e['cardId']]=all_cards[e['cardId']]
    for row in (d.get('mapping') or {}).get('items',[]):
        for cid in row.get('cards',[]):
            if cid in all_cards:linked[cid]=all_cards[cid]
    if any(c.fm.get('acl')=='restricted' for c in linked.values()):raise ValueError('分析包涉及受限知识')
    manifest={'document':doc,'version':d['version'],'sourceHash':loader.source_hash(str(Path(root)/d['sourcePath'])),'analysis':analysis,'mapping':d.get('mapping'),'corrections':d['corrections'],'todos':d['todos'],'cards':{cid:{'revision':c.fm['revision'],'hash':c.content_hash} for cid,c in linked.items()},'limits':'证据是当次快照；代码摘录不等于完整源码，AI 线索不等于人工裁决或测试通过。'}
    signature=prd.digest(manifest);target=Path(out) if out else Path(root)/'generated/analysis-packages'/doc/(d['version']+'-'+signature[:12]+'.zip')
    target.parent.mkdir(parents=True,exist_ok=True)
    report='# 需求分析包\n\n'+doc+' · '+d['version']+'\n\n'+manifest['limits']+'\n\n## 来源版本\n\n'
    for alias,repo in analysis['repositories'].items():report+='- '+alias+'：'+str(repo['commit'] or '未能确定 commit')+('；存在未提交文件，指纹见清单' if repo['dirty'] else '')+'\n'
    report+='\n## 预分析线索与人工裁决\n'
    for f in analysis['findings']:
        report+='\n### '+f['id']+' · '+f['text']+'\n\n核查：'+('需重新分析' if f['stale'] else {'verified':'已证实','pending':'待验证','excluded':'已排除'}[f['verification']])+'\n'
        decision=f.get('decision') or {}
        report+='\n裁决：'+{'accept':'接受','reject':'驳回','defer':'待定'}.get(decision.get('verdict'),'未裁决')+'；'+decision.get('reason','')+'\n'
        for e in f['evidence']:
            location=(e.get('repo','')+':'+e.get('path','')+':'+str(e.get('start',''))) if e['kind']=='code' else e.get('cardId') or e.get('anchor') or e.get('section')
            report+='\n依据：'+str(location)+' · '+e['hash']+'\n\n'+''.join('    '+line+'\n' for line in e['text'].splitlines())
        if f['history']:report+='\n历次意见见 manifest.json 中本线索的 history（'+str(len(f['history']))+' 条）。\n'
    report+='\n## 检索覆盖与缺口\n'
    for r in analysis['retrieval']:
        outcome='依据或检索范围已变化，需重新核对；历史结论：'+{'found':'找到候选','unknown':'未确定','not-implemented':'限定范围内未实现'}[r['outcome']] if r.get('stale') else {'found':'找到候选','unknown':'当前范围未发现，无法确认是否实现','not-implemented':'已核查限定范围内未实现'}[r['outcome']]
        report+='\n- '+r['query']+'：'+outcome+'\n  范围：'+json.dumps(r['scope'],ensure_ascii=False)+'\n  限制：'+'；'.join(r.get('limitations',[]))+'\n'
    report+='\n## 材料缺口\n\n'+('\n'.join('- '+w for w in d['warnings']) or '当前未记录缺失材料；仍需按实际分析范围判断覆盖。')+'\n\n## 相关知识\n\n'+'\n'.join('- ['+c.fm['title']+'](cards/'+cid+'.md)' for cid,c in linked.items())+'\n'
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('manifest.json',json.dumps(manifest,ensure_ascii=False,indent=2));z.writestr('report.md',report)
        base=prd.folder(root,doc)/'versions'/d['version']
        for p in sorted(base.rglob('*')):
            if p.is_file():z.write(p,'prd/'+str(p.relative_to(base)))
        for cid,c in sorted(linked.items()):z.writestr('cards/'+cid+'.md',loader.dump_card(c.fm,c.body))
    return {'path':str(target.resolve()),'signature':signature,'version':d['version'],'findings':len(analysis['findings'])}
