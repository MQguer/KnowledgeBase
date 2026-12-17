#!/usr/bin/env python3
"""Compare term-based methods on fixed Chinese candidate pools; never redistribute the texts."""
import argparse
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import sqlite3
import statistics
from types import SimpleNamespace

from run import Previous, FTS5, Okapi, Current, metrics, paired_ci, __version__


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def compare(pool):
    number, query, positive, negative = pool
    pos, neg = set(positive), set(negative)
    ambiguous = pos & neg
    positive_ids = {digest(p) for p in (pos - ambiguous)}
    bodies = {digest(p): p for p in (pos ^ neg)}
    if not positive_ids or len(positive_ids) == len(bodies):
        return None
    # The candidate's order cannot reveal its label, including on score ties.
    ids = sorted(bodies)
    cards = [SimpleNamespace(id=key, body=bodies[key], code_refs=[],
                             fm={'title':'', 'summary':'', 'triggerKeywords':[]}) for key in ids]
    row = {'row': number, 'pool': len(ids), 'positive': len(positive_ids),
           'ambiguous': len(ambiguous), 'ranks': {}}
    row['ranks']['hash-order'] = [i for i,k in enumerate(ids[:10],1) if k in positive_ids]
    for label, engine in [('v0.7',Previous), ('SQLite FTS5',FTS5), ('rank-bm25',Okapi), ('v'+__version__,Current)]:
        method = engine(cards)
        hits = method(query, fixed_pool=True) if engine is Okapi else method(query)
        if isinstance(method, FTS5):
            method.conn.close()
        # Re-ranking has a fixed candidate pool, including zero-match candidates.
        seen = set(hits)
        top = (hits + [key for key in ids if key not in seen])[:10]
        row['ranks'][label] = [i for i, key in enumerate(top, 1) if key in positive_ids]
    return row


def summarize(rows):
    summary, scores = {}, {}
    for label in rows[0]['ranks']:
        points = []
        for row in rows:
            gold = row['ranks'][label]
            missing = row['positive'] - len(gold)
            points.append(metrics(set(gold + list(range(11, 11+missing))), list(range(1, 11))))
        scores[label] = [x['ndcg10'] for x in points]
        summary[label] = {key:round(statistics.mean(p[key] for p in points), 5) for key in points[0]}
    current = 'v'+__version__
    paired = {}
    for label in scores:
        if label == current:
            continue
        changes = [a-b for a,b in zip(scores[current],scores[label])]
        paired[label] = {'ndcg10Delta':round(statistics.mean(changes),5), 'ci95':paired_ci(changes),
                         'better':sum(d>0 for d in changes), 'worse':sum(d<0 for d in changes),
                         'tied':sum(d==0 for d in changes)}
    return summary, paired


def main():
    import duckdb
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dataset',type=Path)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--limit',type=int,help='optional first N rows for a smoke test only')
    parser.add_argument('--jobs',type=int,default=1)
    args = parser.parse_args()
    sha = hashlib.sha256(args.dataset.read_bytes()).hexdigest()
    if sha != 'ceaf1ba1a4777dbb7aecad86fb8aa9cae7a678af6d711d5529c238e89bb6adff':
        raise ValueError('T2Reranking file differs from the measured dev split. Check the dataset version.')
    print('SHA-256', sha, flush=True)
    db = duckdb.connect(config={'threads':1})
    raw = db.execute('select query, positive, negative from read_parquet(?)',
                     [str(args.dataset)])
    def pools():
        i=0
        while not args.limit or i < args.limit:
            data = raw.fetchone()
            if data is None:
                break
            i += 1
            yield i, *data
    rows, skipped = [], 0
    def accumulate(results):
        nonlocal skipped
        for i, item in enumerate(results,1):
            if item:
                rows.append(item)
            else:
                skipped += 1
            if i%250==0:
                print('processed',i,flush=True)
    if args.jobs>1:
        from multiprocessing import get_context
        with get_context('spawn').Pool(args.jobs) as pool:
            accumulate(pool.imap(compare,pools(),chunksize=8))
    else:
        accumulate(map(compare,pools()))
    db.close()
    summary, paired = summarize(rows)
    result = {'dataset':'C-MTEB/T2Reranking dev','sha256':sha,'evaluated':len(rows),'skipped':skipped,
              'ambiguousPairs':sum(r['ambiguous'] for r in rows),'candidates':sum(r['pool'] for r in rows),
              'runtime':{'duckdb':duckdb.__version__,'rank-bm25':version('rank-bm25'),
                         'numpy':version('numpy'),'sqlite':sqlite3.sqlite_version},
              'summary':summary,'paired':paired}
    print(json.dumps(result,indent=2))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(dict(result,results=rows),ensure_ascii=False)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
