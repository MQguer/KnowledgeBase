"""Rebuild a Markdown catalog and a chronological change log without copying source cards."""
from collections import defaultdict
from pathlib import Path
from urllib.parse import quote
import os
import re

from . import events, knowledge, retrieval


def inline(text):
    return re.sub(r'([\\*\[\]<>\x60])', r'\\\1', ' '.join(str(text or '').split()))


def build(root, cards, status='active,stale', project=None):
    dest = Path(root) / 'generated/wiki'
    if project:
        dest = dest / ('project-' + quote(project, safe=''))
    dest.mkdir(parents=True, exist_ok=True)
    cards = [c for c in cards if status == 'all' or c.status in status.split(',')]
    lookup = {c.id: c for c in cards}
    links = retrieval.links(cards)
    def link(c):
        path = Path(os.path.relpath(c.path, dest)).as_posix()
        return f"[{inline(c.fm.get('title', c.id))}]({quote(path)})"
    groups, history, attention = defaultdict(list), [], []
    for card in cards:
        groups[' / '.join(card.id.split('/')[:-1])].append(card)
        warnings = knowledge._warnings(card)
        if any(item['relation'] == 'contradicts' for item in links.get(card.id, [])):
            warnings.append('存在矛盾关系，请对照原始证据')
        if warnings:
            attention.append('- ' + link(card) + ' · ' + '、'.join(map(inline, warnings)))
        for event in events.read_events(root, card.id, card.project):
            if event.get('at'):
                history.append((event['at'], f"- {event['at']} · {link(card)} · "
                               f"{inline(event['op'])} {inline(event.get('result'))} · {inline(event.get('by'))}"))
    lines = ['# 知识目录', '', f'{len(cards)} 张卡片 · {len(groups)} 个主题 · [变更记录](log.md)',
             '', '本页由原卡片生成。请在源卡片中维护事实，按需重新生成目录。', '']
    if attention:
        lines += ['## 阅读提示', '', *attention, '']
    for group, group_cards in sorted(groups.items()):
        lines += ['## ' + inline(group), '']
        for card in sorted(group_cards, key=lambda c: c.id):
            lines += [f"### {link(card)}", '',
                      f"{card.status} · r{card.fm['revision']} · "+inline(card.fm.get('summary')), '']
            for direction, title in [('out', '引用'), ('in', '反向引用')]:
                items = [link(lookup[r['id']]) + ' (' + r['relation'] + ')' for r in links.get(card.id, [])
                         if r['direction'] == direction]
                if items:
                    lines += ['- ' + title + ' · ' + '、'.join(items)]
            lines.append('')
    log = ['# 变更记录', '', '[返回知识目录](index.md)', '']
    log.extend(s for _, s in sorted(history, reverse=True))
    for name, contents in [('index', lines), ('log', log)]:
        (dest/(name+'.md')).write_text('\n'.join(contents)+'\n', encoding='utf-8')
    return {'index': str(dest/'index.md'), 'log': str(dest/'log.md'), 'cards': len(cards),
            'topics': len(groups), 'events': len(history)}
