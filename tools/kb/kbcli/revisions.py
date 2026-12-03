"""Independent revision drafts; the published card remains the retrieval source."""
import datetime
import json
from pathlib import Path
import shutil

from . import loader, events


def directory(root, cid):
    return Path(root)/'revisions'/cid.replace('/', '__')


def pending(root):
    cards, errors = [], []
    for path in sorted((Path(root)/'revisions').glob('*/card.md')):
        fm, body, error = loader.parse_card(str(path))
        if error:
            errors.append({'path': str(path.relative_to(root)), 'error': error})
        elif fm.get('id') != json.loads((path.parent/'baseline.json').read_text(encoding='utf-8')).get('cardId'):
            errors.append({'path': str(path.relative_to(root)), 'error': '修订稿 ID 不可改变'})
        else:
            cards.append(loader.Card(str(root), str(path), fm, body))
    return cards, errors


def baseline(root, cid):
    return json.loads((directory(root,cid)/'baseline.json').read_text(encoding='utf-8'))


def start(root, cid, reason, by):
    cards, errors = loader.load_cards(root)
    if errors:
        raise SystemExit('卡片解析失败，请先 lint')
    card = next((c for c in cards if c.id == cid or cid in (c.fm.get('aliases') or [])), None)
    if card is None or card.status not in ('active', 'stale'):
        raise SystemExit('revise 适用于正式或待复核卡片；已有普通草稿直接编辑')
    dest = directory(root,card.id)
    if dest.exists():
        raise SystemExit('修订稿已存在，请继续编辑并评审: '+str(dest/'card.md'))
    fm = dict(card.fm)
    fm.update(status='draft', revision=fm.get('revision',1)+1)
    for key in ('lastReviewedAt','lastReviewedBy'):
        fm.pop(key,None)
    if card.type == 'requirement':
        fm['workStatus']='open';fm.pop('closedAt',None)
        if 'requirementStage' in fm:fm['requirementStage']='proposal'
    dest.mkdir(parents=True)
    meta = {'cardId':card.id,'revision':card.fm['revision'],'contentHash':card.content_hash,
            'sourceHash':loader.source_hash(card.path),'path':card.rel,'reason':reason}
    (dest/'baseline.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (dest/'card.md').write_text(loader.dump_card(fm,card.body),encoding='utf-8')
    events.append_event(root,events.make_event(root,card,'revision-started',card.status,card.status,
                                              by,reason,'revise'))
    return {'cardId':card.id,'path':str((dest/'card.md').resolve()),'status':'draft','liveStatus':card.status}


def archive(root, card, live=None, keep_pending=False):
    stamp = datetime.datetime.now().strftime('%Y%m%d%H%M%S%f')
    target = Path(root)/'revisions/archive'/card.id.replace('/','__')/stamp
    target.mkdir(parents=True)
    if live:
        shutil.copy2(live.path,target/'previous.md')
    source=directory(root,card.id)
    for name in ('card.md','baseline.json'):
        if (source/name).exists():
            if keep_pending:
                shutil.copy2(source/name,target/name)
            else:
                shutil.move(str(source/name),str(target/name))
    if not keep_pending:
        source.rmdir()
    return str(target)


def finish(root,cid):
    source=directory(root,cid)
    for name in ('card.md','baseline.json'):
        (source/name).unlink()
    if not list(source.iterdir()):source.rmdir()


def discard(root,cid,reason,by):
    cards,_=loader.load_cards(root)
    live=next((c for c in cards if c.id==cid),None)
    candidate=next((c for c in pending(root)[0] if c.id==cid),None)
    if live is None or candidate is None:
        raise SystemExit('没有可放弃的修订稿')
    target=archive(root,candidate)
    events.append_event(root,events.make_event(root,live,'revision-discarded',live.status,live.status,by,reason,'revise'))
    return {'cardId':cid,'archived':target,'liveStatus':live.status}
