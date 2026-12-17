#!/usr/bin/env python3
"""Retrieval evaluation using real rankers, held-out qrels and transparent per-query results."""
import argparse
from collections import defaultdict
from importlib.metadata import version
import csv
import hashlib
import json
import math
from pathlib import Path
import platform
import random
import re
import sqlite3
import statistics
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'kb'))
from kbcli import loader, retrieval, __version__

SCIFACT = {
    'corpus.jsonl': 'f0d32db0d156b526d75921ed7a76f2cb912902631c87248c5c97c617bad0b60c',
    'queries.jsonl': '9db7df096f7414435d52bafcbacf814c30cea50eb565c1e8fa6d11440759bba8',
    'test.tsv': '0864bb985e0ca2367ba217977e72004d549054b2b06666ed9d4825ac7c21284c',
}


def load_dataset(path):
    if not path:
        source = HERE / 'team.json'
        data = json.loads(source.read_text(encoding='utf-8'))
        rows = [('team/shared/' + k, title, summary, body, (other or [[]])[0])
                for k, title, summary, body, *other in data['cards']]
        labels = [(str(i+1), q, {'team/shared/' + k for k in ids})
                  for i, (q, ids) in enumerate(data['queries'])]
        return rows, labels, {'team.json': hashlib.sha256(source.read_bytes()).hexdigest()}
    for name, digest in SCIFACT.items():
        if hashlib.sha256((path / name).read_bytes()).hexdigest() != digest:
            raise ValueError(name + ' 文件摘要与记录不符，请核对数据版本')
    def read(name):
        with (path / name).open(encoding='utf-8') as handle:
            return [json.loads(row) for row in handle if row.strip()]
    rows = [(str(d['_id']), d.get('title') or '', '', d['text'], []) for d in read('corpus.jsonl')]
    queries = {str(d['_id']): d['text'] for d in read('queries.jsonl')}
    labels = defaultdict(set)
    with (path / 'test.tsv').open(encoding='utf-8') as handle:
        for r in csv.DictReader(handle, delimiter='\t'):
            if int(r['score']) > 0:
                labels[r['query-id']].add(r['corpus-id'])
    return rows, [(key, queries[key], ids) for key, ids in labels.items()], SCIFACT


def original_terms(text):
    text = re.sub(r'([a-z])([A-Z])', r'\1 \2', text).casefold()
    words = set(re.findall(r'[a-z0-9]+', text))
    for part in re.findall(r'[\u4e00-\u9fff]+', text):
        words.update(part[i:i+2] for i in range(len(part)-1))
        if len(part) == 1:
            words.add(part)
    return words - {'the', 'and', 'for', 'with', 'synthetic', 'fixture', '说明', '范围', '相关', '知识', '卡片', '需求'}


class Previous:
    """Frozen 0.7 scoring, with document token sets precomputed to avoid repeated parsing."""
    def __init__(self, cards):
        self.docs = {}
        for c in cards:
            title = ' '.join([c.fm['title'], c.id, ' '.join(c.fm['triggerKeywords'])])
            self.docs[c.id] = [(s.casefold(), original_terms(s)) for s in (title, c.fm['summary'], c.body)]

    def __call__(self, query):
        q = original_terms(query)
        phrase = query.strip().casefold()
        identifier = not re.search(r'\s', phrase) and ('/' in phrase or '#' in phrase)
        out = []
        for cid, doc in self.docs.items():
            matched, score = set(), 0
            for (s, words), weight in zip(doc, (4, 2, 1)):
                if identifier and phrase not in s:
                    continue
                hits = q & words
                matched.update(hits)
                score += weight * (len(hits) + (len(q)+1 if phrase in s else 0))
            if score and not (len(q) >= 5 and len(matched) == 1 and score == 1):
                out.append((-score, cid))
        return [cid for _, cid in sorted(out)[:10]]


class FTS5:
    def __init__(self, cards):
        self.conn = sqlite3.connect(':memory:')
        self.conn.execute('CREATE VIRTUAL TABLE docs USING fts5(cid UNINDEXED, title, names, summary, body)')
        self.conn.executemany('INSERT INTO docs VALUES(?,?,?,?,?)', (
            (c.id, *[' '.join(retrieval.tokens(x)) for x in retrieval.fields(c)]) for c in cards))
        self.conn.commit()

    def __call__(self, query):
        match = ' OR '.join('"'+s+'"' for s in sorted(retrieval.keywords(query)))
        if not match:
            return []
        rows = self.conn.execute('SELECT cid FROM docs WHERE docs MATCH ? ORDER BY bm25(docs),cid LIMIT 10', (match,))
        return [r[0] for r in rows]


class Okapi:
    def __init__(self, cards):
        from rank_bm25 import BM25Okapi
        self.ids = [c.id for c in cards]
        self.engine = BM25Okapi([list(retrieval.tokens(' '.join(retrieval.fields(c)))) for c in cards])

    def __call__(self, query, fixed_pool=False):
        scores = self.engine.get_scores(sorted(retrieval.keywords(query)))
        return [self.ids[i] for i in (-scores).argsort(kind='stable')[:10] if fixed_pool or scores[i] > 0]


class Current:
    def __init__(self, cards):
        self.index = retrieval.SearchIndex(cards)

    def __call__(self, query):
        return [c.id for c, _, _ in self.index.rank(query)[:10]]


def metrics(gold, hits):
    ranks = [i for i, cid in enumerate(hits, 1) if cid in gold]
    discount = lambda i: 1 / math.log2(i+1)
    return {'hit1': int(bool(hits and hits[0] in gold)),
            'recall5': sum(i <= 5 for i in ranks) / len(gold),
            'mrr10': 1 / ranks[0] if ranks else 0,
            'ndcg10': sum(map(discount, ranks)) / sum(map(discount, range(1, min(10, len(gold))+1)))}


def paired_ci(diffs):
    rng = random.Random(812)
    trials = sorted(sum(rng.choices(diffs, k=len(diffs))) / len(diffs) for _ in range(2000))
    return [round(trials[50], 4), round(trials[1949], 4)]


def benchmark(path=None, okapi=False):
    rows, labels, digests = load_dataset(path)
    cards = [loader.Card('.', 'card.md', dict(id=cid, title=title, summary=summary, type='concept',
             status='active', triggerKeywords=terms), body)
             for cid, title, summary, body, terms in sorted(rows)]
    all_ids = {c.id for c in cards}
    assert len(all_ids) == len(rows) and all(gold <= all_ids for _, _, gold in labels)
    engines = [('v0.7', Previous), ('SQLite FTS5', FTS5)]
    if okapi:
        import rank_bm25  # Keep optional import overhead outside the measured index build.
        engines.append(('rank-bm25', Okapi))
    engines.append(('v' + __version__, Current))
    results = [{'id': key, 'gold': sorted(gold), 'rankings': {}} for key, _, gold in labels]
    summary, quality = {}, {}
    for label, engine in engines:
        start = time.perf_counter()
        search = engine(cards)
        init_ms = (time.perf_counter() - start) * 1000
        times, scores, empty = [], [], []
        for row, (_, query, gold) in zip(results, labels):
            start = time.perf_counter()
            hits = search(query)
            times.append(1000 * (time.perf_counter() - start))
            row['rankings'][label] = hits
            if gold:
                scores.append(metrics(gold, hits))
            else:
                empty.append(int(not hits))
        if isinstance(search, FTS5):
            search.conn.close()
        quality[label] = [r['ndcg10'] for r in scores]
        summary[label] = {k: round(statistics.mean(r[k] for r in scores), 5) for k in scores[0]}
        summary[label].update(correctEmpty=sum(empty), buildMs=round(init_ms, 2),
                              medianMs=round(statistics.median(times), 3),
                              p95Ms=round(sorted(times)[math.ceil(.95 * len(times)) - 1], 3))
        print(label, summary[label], flush=True)
    paired = {}
    for label, _ in engines[:-1]:
        diffs = [a-b for a, b in zip(quality[engines[-1][0]], quality[label])]
        paired[label] = {'ndcg10Delta': round(statistics.mean(diffs), 5), 'ci95': paired_ci(diffs),
                         'better': sum(v > 0 for v in diffs), 'worse': sum(v < 0 for v in diffs),
                         'tied': sum(v == 0 for v in diffs)}
    return {'dataset': 'SciFact' if path else 'team', 'sha256': digests, 'documents': len(cards),
            'answerable': len(scores), 'unanswerable': len(empty), 'summary': summary, 'paired': paired,
            'machine': {'python': platform.python_version(), 'sqlite': sqlite3.sqlite_version,
                        'os': platform.system(), 'arch': platform.machine(),
                        'rank_bm25': version('rank-bm25') if okapi else None,
                        'numpy': version('numpy') if okapi else None}, 'results': results}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scifact', type=Path, help='directory with corpus.jsonl, queries.jsonl and test.tsv')
    parser.add_argument('--okapi', action='store_true', help='also compare optional rank-bm25 0.2.2')
    parser.add_argument('--out', type=Path, help='write summary and per-query top 10')
    args = parser.parse_args()
    result = benchmark(args.scifact, args.okapi)
    print('paired vs current', result['paired'])
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
