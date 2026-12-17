"""Explicitly requested training library. Never import samples during init or install."""
from pathlib import Path
import tempfile

from . import card_write, cases, events, feedback, knowledge, loader, materials, prd, prd_plan, preanalysis, sources, wiki

PREFIX = 'demo/office/travel/'
ACTOR = 'demo'
MANUAL = """# 差旅手册

## 电子发票
电子发票需要提交原始文件。截图无法用于核验。纸质票据请保留原件。

## 同行住宿
多人同住时只提交一份住宿发票，同时填写同行人名单和入住日期。

## 出差审批
提交行程和预计费用，主管确认后再预订交通和住宿。

## 交通改签
如发生改签，保留改签记录和实际支付的票据。
"""


def seed(root):
    root = Path(root)
    if loader.load_cards(root)[0]:
        raise ValueError('体验库需要空目录')
    version = materials.ingest(root, 'handbook', MANUAL.encode(), '虚构示例 · 差旅手册')
    parts = materials.read(root, version)
    receipt, hotel, trip = [PREFIX + s for s in ('invoice', 'hotel', 'request')]
    for i, cid in enumerate((receipt, hotel, trip, PREFIX+'overview')):
        is_module = i == 3
        source = parts[0 if is_module else i]
        title = '差旅报销指南' if is_module else source['title']
        text = '出发前确认审批，报销时按票据类型和同行情况准备材料。' if is_module else materials.content_of(source)
        body = '## 模块说明\n'+text+'\n\n## 模块边界\n本示例涵盖审批和凭证，未规定补助金额。' if is_module else text
        payload = {'id': cid, 'owner': ACTOR, 'title': title, 'type': 'module' if is_module else 'concept',
                   'summary': text.split('。')[0]+'。', 'body': body+'\n',
                   'evidence': {'items': [materials.evidence(version, source)]}}
        if is_module:
            payload['relations'] = [{'type': 'contains', 'targetId': key} for key in (trip, receipt, hotel)]
        if cid == hotel:
            payload['relations'] = [{'type': 'related', 'targetId': receipt, 'note': '同时核对票据形式'}]
        candidate = card_write.prepare(str(root), payload)
        # Only fixture cards in the new sample directory receive simulated review history.
        card = loader.Card(str(root), candidate.path, dict(candidate.fm, status='active', reviewers=[ACTOR]), candidate.body)
        path = Path(card.path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(loader.dump_card(card.fm, card.body), encoding='utf-8')
        events.append_event(str(root), events.make_event(str(root), card, 'reviewed', 'draft', 'active',
                            ACTOR, '虚构体验库中的模拟记录', 'demo', result='approve'))
        sources.save(root, card, sources.snapshot(card, None), by=ACTOR)
    materials.stage(str(root), list(prd.cards(root).values()), version, '交通改签', cid=PREFIX+'ticket', by=ACTOR)
    cards = list(prd.cards(root).values())
    trace = knowledge.context(str(root), cards, '数电票', limit=1)['retrievalRecord']
    gap = feedback.add(str(root), 'miss', '日常叫法没有匹配到手册中的电子发票。', trace=trace,
                       by=ACTOR, correction='提交电子发票原始文件，截图无法核验。', cause='retrieval')
    cases.add(root, cards, expect=[receipt], top=1, fid=gap['id'], by=ACTOR)
    cases.add(root, cards, '同住要交几份住宿发票', expect=[hotel], top=1, by=ACTOR)
    cases.add(root, cards, '宠物寄养补贴', abstain=True, by=ACTOR)
    revised = MANUAL.replace('电子发票需要', '电子发票（数电票）需要')
    update = materials.ingest(root, 'handbook', revised.encode(), version['origin'])
    materials.stage(str(root), cards, update, '电子发票', into=receipt, replace=True,
                    keywords=['数电票'], by=ACTOR)
    doc = 'mobile-expenses'
    with tempfile.TemporaryDirectory() as temp:
        src = Path(temp)/'mobile.md'
        src.write_text('## 移动端提交\n员工可在手机上提交电子发票，缺少原件时应提示原因。\n\n'
                       '## 批量上传\n一次上传多张票据，数量上限待确认。\n', encoding='utf-8')
        prd.ingest(str(root), doc, str(src), PREFIX.rstrip('/'), ACTOR, origin='虚构示例 · 移动报销')
    d = prd.show(str(root), doc)
    submit, batch = [s['id'] for s in d['sections']]
    prd.todo_add(str(root), doc, batch, '单次最多能上传多少张票据？超过上限时如何提示？')
    prd_plan.mapping(str(root), doc, {'version': d['version'], 'items': [
        {'section': submit, 'disposition': 'planned', 'cards': [receipt], 'note': '手册只说明凭证要求，移动端提交待开发。'}]})
    prd_plan.split(str(root), doc, {'version': d['version'], 'requirements': [
        {'id': PREFIX+'mobile', 'title': '移动端提交电子发票', 'goal': '在手机上补交发票原件。',
         'sections': [submit], 'acceptance': ['仅上传截图时提示补交原件'], 'involves': [receipt]}]}, apply=True)
    preanalysis.save(str(root), doc, {'version': d['version'], 'findings': [
        {'id': 'original', 'sections': [submit], 'text': '移动端是否沿用手册要求，只接收原始文件？',
         'evidence': [{'kind': 'prd', 'section': submit}, {'kind': 'card', 'cardId': receipt}]}],
         'retrieval': [knowledge.context(str(root), cards, '电子发票', intent='current')['retrievalRecord']]})
    wiki.build(root, list(prd.cards(root).values()))
    (root / '.kb-demo').write_text('虚构示例。模拟评审人 demo，仅用于本地体验。\n', encoding='utf-8')
