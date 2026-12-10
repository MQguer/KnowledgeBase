"""Local PRD snapshots, scoped corrections and human clarifications.

Text transformation is deliberately conservative. Semantic analysis belongs to the
calling agent, with its decisions persisted by the planning commands.
"""
import copy
import datetime
import difflib
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from . import loader, events, card_write


def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,default=str).encode()).hexdigest()


def read(path, default=None):
    return json.loads(Path(path).read_text(encoding='utf-8')) if Path(path).exists() else copy.deepcopy(default)


def write(path, data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2,default=str)+'\n',encoding='utf-8');tmp.replace(path)


def folder(root, doc):
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,47}',doc):raise ValueError('文档标识仅用小写字母、数字、连字符，最多48字符')
    return Path(root)/'documents'/doc


def state(root, doc):
    out=read(folder(root,doc)/'state.json')
    if not out:raise ValueError('文档尚未导入: '+doc)
    return out


def cards(root):
    rows,errors=loader.load_cards(str(root))
    if errors:raise ValueError('卡片解析失败，请先 lint')
    return {c.id:c for c in rows}


def save_card(root, card, by, reason):
    card.fm['revision']+=1
    Path(card.path).write_text(loader.dump_card(card.fm,card.body),encoding='utf-8')
    events.append_event(str(root),events.make_event(str(root),card,'updated',card.status,card.status,by,reason,'prd',before_hash=card.content_hash,after_hash=loader.canonical_hash(card.fm,card.body)))


def sections(text):
    """Stable heading-path identities; fenced code headings are not structure."""
    result=[];stack=[];counts={};current=None;fence=None
    for line in text.splitlines(keepends=True):
        mark=re.match(r'^\s{0,3}(`{3,}|~{3,})',line)
        if mark:
            token=mark.group(1)[0]
            if fence==token:fence=None
            elif fence is None:fence=token
        m=re.match(r'^(#{1,6})\s+(.+?)\s*#*\s*$',line) if fence is None and not mark else None
        if m:
            level=len(m[1]);title=m[2]
            stack=[x for x in stack if x[0]<level]+[(level,title)]
            key='/'.join(x[1] for x in stack);counts[key]=counts.get(key,0)+1
            current={'id':'s-'+digest([key,counts[key]])[:12],'title':title,'path':key,'text':''}
            result.append(current)
        if current is None:
            current={'id':'s-intro','title':'前言','path':'前言','text':''};result.append(current)
        current['text']+=line
    return [dict(s,hash=digest(s['text'])) for s in result if s['text'].strip()]


def rules(root,doc):return read(folder(root,doc)/'corrections.json',[])


def todos(root,doc):return [c for c in cards(root).values() if c.type=='todo' and c.fm.get('prdRef',{}).get('document')==doc and c.status!='archived']


def intent_hash(root,doc,sid,source_hash,correction_report,current_todos=None):
    current_todos=todos(root,doc) if current_todos is None else current_todos
    relevant_rules=[r for r in correction_report if r['enabled'] and r['section']==sid]
    answers=[{'status':c.fm['todoStatus'],'answer':c.fm.get('answer'),'reason':c.fm.get('resolutionNote')} for c in current_todos if c.fm['todoStatus']!='open' and (sid in c.fm['prdRef']['sections'] or '*' in c.fm['prdRef']['sections'])]
    return digest([source_hash,relevant_rules,answers])


def version_mapping(directory, version):
    latest = read(directory/'mapping.json')
    if latest and latest.get('version') == version:
        return latest
    saved = read(directory/'analyses'/(version+'.json'))
    if saved is not None:
        return saved
    # Earlier releases saved a separate content-addressed analysis after each mapping.
    history = sorted((directory/'analyses').glob(version+'-*.json'),
                     key=lambda path: (path.stat().st_mtime_ns, path.name), reverse=True)
    return read(history[0]) if history else None


def show(root,doc,version=None):
    st=state(root,doc);version=version or st['version'];base=folder(root,doc)/'versions'/version
    result=read(base/'manifest.json')
    if result is None:raise ValueError('文档版本不存在')
    result['sections']=read(base/'sections.json')
    current_todos=todos(root,doc) if version==st['version'] else []
    blocked={s for c in current_todos if c.fm['todoStatus']=='open' for s in c.fm['prdRef']['sections']}
    for s in result['sections']:
        s['blocked']=s['id'] in blocked or '*' in blocked
        s['intentHash']=intent_hash(root,doc,s['id'],s['hash'],result['corrections'],current_todos)
    result['cleaned']=(base/'clean.md').read_text(encoding='utf-8')
    result['todos']=[{'cardId':c.id,'question':c.fm['question'],'status':c.fm['todoStatus'],'sections':c.fm['prdRef']['sections']} for c in current_todos]
    result['mapping']=version_mapping(folder(root,doc),version)
    if version != st['version']:
        result['mappingCurrent'] = False
        result['requirements'] = []
        return result
    known=cards(root)
    mapped={r['section']:r for r in (result['mapping'] or {}).get('items',[])}
    available=[s for s in result['sections'] if not s['blocked']]
    remaining=[]
    for section in available:
        item=mapped.get(section['id'])
        if (not item or item.get('basis')!=section['intentHash'] or
            any(cid not in known or known[cid].content_hash!=h for cid,h in item.get('cardBasis',{}).items())):
            remaining.append(section['id'])
    result['mappingCoverage']={'mapped':len(available)-len(remaining),'available':len(available),'remaining':remaining}
    result['mappingCurrent']=bool(result['mapping'] and not remaining and
                                  result['mapping'].get('clarifications')==clarification_hash(root,doc,current_todos))
    result['requirements']=[{'cardId':c.id,'title':c.fm['title'],'status':c.status,'workStatus':c.fm.get('workStatus'),'assignee':c.fm.get('assignee'),'prdRef':c.fm['prdRef'],'changedSections':[s for s,h in c.fm['prdRef'].get('sectionHashes',{}).items() if h!=next((x.get('intentHash',x['hash']) for x in result['sections'] if x['id']==s),None)]} for c in known.values() if c.type=='requirement' and c.fm.get('prdRef',{}).get('document')==doc]
    return result


def clarification_hash(root,doc,current_todos=None):
    current_todos=todos(root,doc) if current_todos is None else current_todos
    return digest([(c.id,c.fm['todoStatus'],c.fm.get('answer'),c.fm.get('resolutionNote')) for c in current_todos])


def read_source(path):
    path=Path(path)
    if path.suffix.lower()=='.pdf':
        tool=shutil.which('pdftotext')
        if not tool:raise ValueError('当前无 PDF 文本读取器，请使用已有 PDF 能力导出 Markdown 后导入；扫描件需先识别文字和图表')
        p=subprocess.run([tool,'-layout',str(path),'-'],capture_output=True,text=True,timeout=90)
        if p.returncode or not p.stdout.strip():raise ValueError('PDF 无法读取文本，请提供 Markdown 或经人工确认的识别稿')
        return p.stdout
    if path.suffix.lower() not in ('.md','.markdown','.txt'):raise ValueError('支持 Markdown、文本和可提取文本的 PDF；JoySpace 请先使用已有读取能力导出')
    text=path.read_text(encoding='utf-8-sig')
    if not text.strip():raise ValueError('文档为空')
    return text


def ingest(root,doc,file=None,card_prefix=None,owner=None,origin=None,source_version=None,original=None,alignment=None):
    base=folder(root,doc);old=read(base/'state.json',{})
    if not old and not (file and card_prefix and owner):raise ValueError('首次导入需提供文件、卡片前缀和知识负责人')
    prefix=card_prefix or old['cardPrefix'];parts=prefix.split('/')
    if len(parts)!=3 or not all(re.fullmatch(r'[a-z0-9][a-z0-9-]*',x) for x in parts):raise ValueError('card-prefix 应为 prefix/domain/module')
    from . import index
    if parts[0] not in index._packs(str(root)):raise ValueError('未知卡片内容包')
    owner=owner or old['owner']
    oldbase=base/'versions'/old.get('version','')
    source=Path(file) if file else oldbase/'source.md'
    raw=read_source(source);raw_sections=sections(raw)
    if not raw_sections:raise ValueError('文档没有可用正文')
    from . import anchors
    alignment=alignment or {};section_ids=dict(old.get('sectionIds',{}));prior=read(oldbase/'sections.json',[])
    requested=alignment.get('sections',{})
    history_sections=[s for p in sorted((base/'versions').glob('v[0-9]*/sections.json')) for s in read(p,[])]
    if set(requested)-{s['id'] for s in raw_sections} or set(requested.values())-{s['id'] for s in history_sections}:raise ValueError('章节对齐需引用本版候选 ID 与已有历史 ID')
    section_ids.update(requested)
    for s in raw_sections:s['id']=section_ids.get(s['id'],s['id'])
    if len({s['id'] for s in raw_sections})!=len(raw_sections):raise ValueError('章节对齐不是一对一关系')
    history_anchors=[a for p in sorted((base/'versions').glob('v[0-9]*/anchors.json')) for a in read(p,[])]
    anchor_items=anchors.build(raw_sections,history_anchors,alignment.get('anchors'))
    raw_hashes={s['id']:s['hash'] for s in raw_sections}
    current_todos=todos(root,doc);reopened=[]
    for todo in current_todos:
        ref=todo.fm['prdRef']
        if todo.fm['todoStatus']=='resolved' and any(raw_hashes.get(s)!=h for s,h in ref.get('sectionHashes',{}).items()):
            todo.fm['todoStatus']='open';todo.fm.pop('answer',None);todo.fm.pop('answeredBy',None)
            reopened.append(todo)
    correction_report=[];clean=copy.deepcopy(raw_sections)
    for rule in rules(root,doc):
        targets=[s for s in clean if s['id']==rule['section']]
        status='disabled' if not rule['enabled'] else 'not-matched'
        if rule['enabled'] and targets:
            target=targets[0]
            if rule['old'] in target['text']:
                target['text']=target['text'].replace(rule['old'],rule['new']);status='applied'
            elif rule['new'] and rule['new'] in target['text']:status='already-correct'
        correction_report.append(dict(rule,status=status))
    # Local attachment copies keep snapshots portable. Outside linked files are not read.
    assets={};warnings=[]
    previous_assets=read(oldbase/'manifest.json',{}).get('assetMap',{}) if old else {}
    for link in re.findall(r'!?\[[^\]]*\]\(([^)]+)\)',raw):
        if re.match(r'https?://',link):
            if '![' in raw:warnings.append('远程材料需单独读取核对: '+link)
            continue
        if link.startswith('#'):continue
        if not file and link in previous_assets:
            target=oldbase/previous_assets[link]
        else:
            target=(source.parent/link.split('#')[0]).resolve()
            if not target.is_relative_to(source.parent.resolve()):
                warnings.append('库外引用未复制: '+link);continue
        if target.is_file():assets[link]=target.read_bytes()
        else:warnings.append('缺失材料: '+link)
    organization=read(base/'organization.json')
    if organization:
        kept={}
        for number,rows in organization['blocks'].items():
            good=[row for row in rows if all(s in raw_hashes and organization['basis'].get(s)==intent_hash(root,doc,s,raw_hashes[s],correction_report,current_todos) for s in row['sections'])]
            if len(good)!=len(rows):warnings.append('来源、修正或答复已变化，语义整理待重新核对：'+number)
            if good:kept[number]=good
        organization=dict(organization,blocks=kept) if kept else None
    signature=digest([organization,raw,rules(root,doc),clarification_hash(root,doc,current_todos),{k:hashlib.sha256(v).hexdigest() for k,v in assets.items()},origin or old.get('origin'),source_version or old.get('sourceVersion'),'clean-template-2',section_ids,[a['id'] for a in anchor_items]])
    if old.get('signature')==signature:
        result=read(oldbase/'manifest.json');return dict(result,reused=True)
    version='v%04d'%(max([int(p.name[1:]) for p in (base/'versions').glob('v[0-9]*') if p.name[1:].isdigit()]+[0])+1);dest=base/'versions'/version
    prior=read(oldbase/'sections.json',[]);prev={s['id']:s for s in prior};now={s['id']:s for s in raw_sections}
    changes={'added':list(now.keys()-prev.keys()),'removed':list(prev.keys()-now.keys()),'modified':[k for k in now.keys() & prev.keys() if now[k]['hash']!=prev[k]['hash']], 'corrected':[s['id'] for s in clean if s['text']!=now[s['id']]['text']]}
    diff='\n'.join(difflib.unified_diff((oldbase/'source.md').read_text(encoding='utf-8').splitlines() if old else [],raw.splitlines(),fromfile=old.get('version','empty'),tofile=version))
    clean_text='# 需求清洗稿\n\n## 1. 来源与版本\n'+json.dumps({'document':doc,'version':version,'origin':origin or old.get('origin'),'sourceVersion':source_version or old.get('sourceVersion')},ensure_ascii=False)+'\n\n## 2. 范围与背景\n以下按原文保留；语义整理以分析记录为准。\n\n## 3. 需求条款\n'+ '\n\n'.join('<!-- section:'+s['id']+' -->\n'+s['text'].rstrip() for s in clean)+'\n\n## 4. 角色与流程\n参见上述原文条款，不推断未写明的流程。\n\n## 5. 数据与接口\n参见上述原文条款；实现事实在知识对照阶段核对。\n\n## 6. 验收与边界\n仅采用原文及用户明确补充。\n\n## 7. 固定修正\n'+json.dumps(correction_report,ensure_ascii=False,indent=2)+'\n\n## 8. 待澄清事项\n'+json.dumps([{'cardId':c.id,'question':c.fm['question'],'status':c.fm['todoStatus'],'answer':c.fm.get('answer')} for c in current_todos],ensure_ascii=False,indent=2)+'\n\n## 9. 材料与遗漏\n'+('\n'.join(warnings) or '未发现本地引用缺失；图片和附件仍需按需阅读。')+'\n\n## 10. 本次变化\n'+json.dumps(changes,ensure_ascii=False)+'\n'
    if organization:
        for number,rows in organization['blocks'].items():
            content='\n\n'.join(row['text']+'\n\n来源章节：'+', '.join(row['sections']) for row in rows)
            pattern=r'(## '+number+r'\. [^\n]+\n).*?(?=\n## [0-9]+\. |\Z)'
            clean_text=re.sub(pattern,lambda m:m[1]+content+'\n',clean_text,flags=re.S)
    published=dest
    published.parent.mkdir(parents=True,exist_ok=True)
    # Prepare every file before changing the current version or reopening clarifications.
    with tempfile.TemporaryDirectory(prefix='.ingest-',dir=published.parent) as work:
        dest=Path(work)/version;dest.mkdir()
        (dest/'source.md').write_text(raw,encoding='utf-8');(dest/'clean.md').write_text(clean_text,encoding='utf-8');(dest/'diff.patch').write_text(diff,encoding='utf-8')
        # Never allow attachment names to overwrite snapshot metadata.
        asset_map={}
        for link,content in assets.items():
            target=dest/'assets'/digest(link)[:12]/Path(link).name
            target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(content)
            asset_map[link]=str(target.relative_to(dest))
            clean_text=clean_text.replace('('+link+')','('+str(target.relative_to(dest))+')')
        (dest/'clean.md').write_text(clean_text,encoding='utf-8')
        if file and source.suffix.lower()=='.pdf':shutil.copy2(source,dest/'original.pdf')
        if original:shutil.copy2(original,dest/('original'+Path(original).suffix.lower()))
        write(dest/'sections.json',raw_sections)
        write(dest/'anchors.json',anchor_items)
        result={'document':doc,'version':version,'sourcePath':str((published/'source.md').relative_to(root)),'cleanedPath':str((published/'clean.md').relative_to(root)),'corrections':correction_report,'changes':changes,'warnings':warnings,'assetMap':asset_map,'assets':[str(p.relative_to(dest)) for p in (dest/'assets').rglob('*') if p.is_file()],'createdAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),'reused':False}
        write(dest/'manifest.json',result)
        dest.rename(published)
    for todo in reopened:
        save_card(root,todo,'prd','来源条款变化，重新澄清；历史答复已保留')
    write(base/'state.json',dict(version=version,signature=signature,cardPrefix=prefix,owner=owner,origin=origin or old.get('origin'),sourceVersion=source_version or old.get('sourceVersion'),sectionIds=section_ids))
    return result


def correction(root,doc,action,**kw):
    state(root,doc);items=rules(root,doc)
    if action=='list':return {'items':items}
    if action=='add':
        if kw['section'] not in {s['id'] for s in show(root,doc)['sections']}:raise ValueError('修正应绑定已有条款')
        if not kw['old'] or kw['old']==kw['new']:raise ValueError('修正原文不能为空，替换内容应有变化')
        item={k:kw[k] for k in ('section','old','new','reason','by')};item.update(id='fix-'+digest(item)[:12],enabled=True)
        if any(x['id']==item['id'] for x in items):return next(x for x in items if x['id']==item['id'])
        for existing in items:
            if existing['enabled'] and existing['section']==item['section'] and (existing['old'] in item['old'] or item['old'] in existing['old'] or existing['new']==item['old'] or item['new']==existing['old']):
                raise ValueError('同一章节的长期修正规则冲突；先向用户澄清并明确停用/替换旧规则')
        items.append(item)
    else:
        item=next((x for x in items if x['id']==kw['rule_id']),None)
        if not item:raise ValueError('修正规则不存在')
        item.update(enabled=action=='enable',lastReason=kw['reason'],lastBy=kw['by'])
    write(folder(root,doc)/'corrections.json',items)
    write(folder(root,doc)/'corrections/history'/(datetime.datetime.now().strftime('%Y%m%d%H%M%S%f')+'.json'),items)
    return item


def todo_add(root,doc,section,question,key=None):
    st=state(root,doc);d=show(root,doc);ids={s['id']:s['hash'] for s in d['sections']}
    if section!='*' and section not in ids:raise ValueError('澄清条款不存在')
    cid=st['cardPrefix']+'/todo-'+digest([doc,key or [section,question]])[:12]
    if cid in cards(root):
        old=cards(root)[cid]
        if old.fm.get('question')!=question:raise ValueError('相同待办 key 已用于另一个问题')
        return {'cardId':cid,'reused':True}
    payload={'id':cid,'type':'todo','title':question[:60],'summary':question[:200],'question':question,'owner':st['owner'],'todoStatus':'open','prdRef':{'document':doc,'version':d['version'],'sections':[section],'sectionHashes':ids if section=='*' else {section:ids[section]}},'evidence':{'items':[{'kind':'doc','ref':d['sourcePath'],'status':'valid'}]},'body':'## 待澄清问题\n'+question+'\n## 处理记录\n等待用户澄清，不作为已确认事实。\n'}
    c=card_write.prepare(root,payload);card_write.stage(root,c,st['owner'],'建立 PRD 澄清待办')
    return {'cardId':cid,'reused':False}


def todo_resolve(root,cid,answer,by,cancel=False):
    c=cards(root).get(cid)
    if not c or c.type!='todo':raise ValueError('待办卡片不存在')
    if not answer.strip():raise ValueError('需记录用户答复或取消原因')
    d=show(root,c.fm['prdRef']['document']);hashes={s['id']:s['hash'] for s in d['sections']}
    c.fm.update(todoStatus='cancelled' if cancel else 'resolved',answeredBy=by)
    c.fm['resolutionNote' if cancel else 'answer']=answer
    c.fm.setdefault('answerHistory',[]).append({'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'by':by,'answer':answer,'status':c.fm['todoStatus'],'version':d['version']})
    c.fm['prdRef']['version']=d['version'];c.fm['prdRef']['sectionHashes']={s:h for s,h in hashes.items() if '*' in c.fm['prdRef']['sections'] or s in c.fm['prdRef']['sections']}
    c.body+='\n### 用户处理记录\n'+answer+'\n';save_card(root,c,by,'用户澄清' if not cancel else '用户取消待办')
    result=ingest(root,c.fm['prdRef']['document'])
    return {'cardId':cid,'todoStatus':c.fm['todoStatus'],'documentVersion':result['version']}


def organize(root,doc,plan):
    """Persist agent-authored, source-linked summaries without editing source clauses."""
    from . import prd_plan
    d=prd_plan.current(root,doc,plan);allowed={'2','4','5','6'};blocks=plan.get('blocks',{})
    if not blocks or set(blocks)-allowed:raise ValueError('整理段落为 2背景范围、4角色流程、5数据接口、6验收边界')
    for rows in blocks.values():
        if not isinstance(rows,list) or not rows:raise ValueError('每段需来源条款与整理文本')
        for row in rows:
            prd_plan.scope(d,row.get('sections',[]))
            if not row.get('text','').strip():raise ValueError('整理文本不能为空')
    data={'blocks':blocks,'basis':{s['id']:s['intentHash'] for s in d['sections']},'version':d['version']}
    write(folder(root,doc)/'organization.json',data)
    write(folder(root,doc)/'organizations'/(digest(data)+'.json'),data)
    return ingest(root,doc)
