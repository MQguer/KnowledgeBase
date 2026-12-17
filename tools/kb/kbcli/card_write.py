"""Shared validated draft staging; no activation or replacement of approved facts."""
import copy
import getpass
import datetime
import shutil
import re
from pathlib import Path
from jsonschema import Draft7Validator
from . import loader, events, index, revisions


def prepare(root, payload):
    data=copy.deepcopy(payload)
    if not isinstance(data,dict):raise ValueError('卡片必须为对象')
    cid=data.get('id','')
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]*(/[a-z0-9][a-z0-9-]*){3}',cid):raise ValueError('无效卡片 ID')
    prefix,domain,module,slug=cid.split('/')
    pack=index._packs(str(root)).get(prefix)
    if not pack:raise ValueError('未知内容包前缀: '+prefix)
    body=data.pop('body','')
    if not isinstance(body,str) or not body.strip():raise ValueError('卡片正文不能为空')
    if data.get('status','draft')!='draft' or data.get('workStatus','open')!='open' or data.get('closedAt'):
        raise ValueError('只能暂存未关闭草稿')
    data.setdefault('owner',getpass.getuser());data.setdefault('refs',{'codeRefs':[]})
    data.setdefault('evidence',{'items':[]})
    for item in data['evidence']['items']:
        if item.get('kind') in ('run','test'):item.setdefault('verification','source')
    data['status']='draft';fm=loader.with_defaults(data)
    if fm['type']=='requirement':fm['requirementStage']='proposal'
    errors=list(Draft7Validator(loader.load_schema(str(root))).iter_errors(fm))
    if errors:raise ValueError('; '.join(e.message for e in errors[:5]))
    path=Path(pack['dir'])/'cards'/domain/module/(slug+'.md')
    return loader.Card(str(root),str(path),fm,body)


def stage(root, card, by, reason, update=False, source='prd'):
    current=next((c for c in loader.load_cards(str(root))[0] if c.id==card.id),None)
    if current:
        if not update:raise ValueError('卡片已存在: '+card.id)
        if current.type!=card.type:raise ValueError('修订不能改变类型')
        if current.status in ('active','stale'):
            dest=revisions.directory(root,card.id)
            if dest.exists():raise ValueError('已有修订稿: '+card.id)
            revisions.start(str(root),card.id,reason,by)
            card.path=str(dest/'card.md')
        elif current.status!='draft':raise ValueError('已归档卡片不能直接覆盖')
        else:
            history=Path(root)/'revisions/archive'/card.id.replace('/','__')/datetime.datetime.now().strftime('%Y%m%d%H%M%S%f')
            history.mkdir(parents=True);shutil.copy2(current.path,history/'previous.md')
        card.fm['reviewFeedback']=copy.deepcopy(current.fm.get('reviewFeedback',[]))
        card.fm['revision']=current.fm['revision']+1
    elif any(card.id in (c.fm.get('aliases') or []) for c in loader.load_cards(str(root))[0]):
        raise ValueError('ID 与别名冲突')
    elif Path(card.path).exists():raise ValueError('目标文件已存在')
    Path(card.path).parent.mkdir(parents=True,exist_ok=True)
    Path(card.path).write_text(loader.dump_card(card.fm,card.body),encoding='utf-8')
    if not current or current.status=='draft':
        events.append_event(str(root),events.make_event(str(root),card,'updated' if current else 'created',current.status if current else None,'draft',by,reason,source,before_hash=current.content_hash if current else card.content_hash,after_hash=loader.canonical_hash(card.fm,card.body)))
    return card.id
