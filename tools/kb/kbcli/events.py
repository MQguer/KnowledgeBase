# -*- coding: utf-8 -*-
"""事件日志：追加写、读取、git 提交探测。"""
import datetime
import json
import os
import re
import subprocess


def events_dir(root):
    return os.path.join(root, 'events', 'cards')


def event_path(root, card_id):
    return os.path.join(events_dir(root), card_id.replace('/', '__') + '.jsonl')


def read_events(root, card_id, project=None):
    p = event_path(root, card_id)
    if not os.path.exists(p):
        return []
    out = []
    with open(p, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                event = json.loads(line)
                if event.get('project') == project:
                    out.append(event)
            except Exception:
                out.append({'op': 'unparsable', 'raw': line[:200]})
    return out


def _today_seq(root):
    today = datetime.date.today().strftime('%Y%m%d')
    mx = 0
    d = events_dir(root)
    if os.path.isdir(d):
        for name in os.listdir(d):
            if not name.endswith('.jsonl'):
                continue
            try:
                with open(os.path.join(d, name), encoding='utf-8') as f:
                    for line in f:
                        try:
                            e = json.loads(line)
                        except Exception:
                            continue
                        eid = str(e.get('eventId') or '')
                        m = re.match(r'^evt-(\d{8})-(\d+)$', eid)
                        if m and m.group(1) == today:
                            mx = max(mx, int(m.group(2)))
            except Exception:
                pass
    return mx + 1


def next_event_id(root):
    today = datetime.date.today().strftime('%Y%m%d')
    return 'evt-%s-%06d' % (today, _today_seq(root))


def git_available(root):
    try:
        r = subprocess.run(['git', '-C', root, 'rev-parse', '--show-toplevel'],
                           capture_output=True, text=True, timeout=5)
        return r.returncode == 0
    except Exception:
        return False


def git_commit(root):
    try:
        r = subprocess.run(['git', '-C', root, 'rev-parse', '--short', 'HEAD'],
                           capture_output=True, text=True, timeout=5)
        return r.stdout.strip() if r.returncode == 0 else None
    except Exception:
        return None


def append_event(root, event):
    p = event_path(root, event['cardId'])
    os.makedirs(os.path.dirname(p), exist_ok=True)
    line = json.dumps(event, ensure_ascii=False)
    with open(p, 'a', encoding='utf-8') as f:
        f.write(line + '\n')
    return p


def make_event(root, card, op, before_status, after_status, by, reason, source,
               before_hash=None, after_hash=None, result=None, extra=None):
    ev = {
        'eventId': next_event_id(root),
        'cardId': card.id,
        'project': getattr(card, 'project', None),
        'op': op,
        'beforeHash': before_hash or card.content_hash,
        'afterHash': after_hash or card.content_hash,
        'gitCommit': git_commit(root),
        'by': by,
        'at': datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
        'reason': reason,
        'source': source,
    }
    if before_status:
        ev['beforeStatus'] = before_status
    if after_status:
        ev['afterStatus'] = after_status
    if result:
        ev['result'] = result
    if extra:
        ev.update(extra)
    return ev
