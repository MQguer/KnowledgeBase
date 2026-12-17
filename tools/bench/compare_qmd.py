#!/usr/bin/env python3
"""Direct measurement of QMD searchLex, same task inputs, independent native ranking."""
import argparse
import json
import os
from pathlib import Path
import statistics
import subprocess
import tempfile

from run import load_dataset, metrics, paired_ci, Current, loader, retrieval, __version__


def compare(prefix, scifact=None, runtime='bun'):
    package = Path(prefix).resolve()/'node_modules/@tobilu/qmd'
    script = Path(__file__).with_name('qmd.mjs').resolve()
    rows, labels, checksums = load_dataset(scifact)
    cards = [loader.Card('.', 'card.md', dict(id=k, type='concept', status='active', title=t,
             summary=s, triggerKeywords=terms), b) for k,t,s,b,terms in sorted(rows)]
    index = Current(cards)
    ids = {c.id for c in cards}
    # Two tasks distinguish question retrieval from exact title lookup.
    tasks = [('questions', labels)]
    if not scifact:
        tasks.append(('titles', [(cid, t, {cid}) for cid,t,_,_,_ in rows]))
    with tempfile.TemporaryDirectory(prefix='lexical-') as work:
        root = Path(work)
        for cid, title, summary, body, terms in rows:
            dest = root/'docs'/(cid+'.md')
            dest.parent.mkdir(exist_ok=True, parents=True)
            dest.write_text('\n\n'.join(s for s in ('# '+title, cid, ' '.join(terms), summary, body) if s), encoding='utf-8')
        queries = [q for _,task in tasks for _,q,_ in task]
        # Also try the same tokenizer with native QMD per-term lookups.
        # This is an explicit adapter, independent of QMD's hybrid/embedding pipeline.
        raw_count = len(queries)
        split = sorted({token for q in queries for token in retrieval.keywords(q)})
        queries.extend(split)
        (root/'input.json').write_text(json.dumps({'size':len(rows),'tests':[{'name':'docs','queries':queries}]}))
        env = dict(os.environ, HOME=work, XDG_CACHE_HOME=work, XDG_CONFIG_HOME=work, QMD_CONFIG_DIR=work)
        subprocess.run([runtime, str(script), str(package), work], check=True, cwd=work, env=env)
        response = json.loads((root/'output.json').read_text(encoding='utf-8'))
    assert len(response['docs']) == len(queries)
    iterator = iter(response['docs'][:raw_count])
    postings = dict(zip(split, response['docs'][raw_count:]))

    def adapted(query):
        scores = {}
        for token in sorted(retrieval.keywords(query)):
            for rank, cid in enumerate(postings[token], 1):
                scores[cid] = scores.get(cid, 0) + 1/(60 + rank)
        return sorted(scores, key=lambda cid: (-scores[cid], cid))[:10]
    data = {'dataset':'SciFact' if scifact else 'team', 'documents':len(cards), 'sha256': checksums,
            'sdk':response['version'], 'runtime':runtime+' '+response['runtime'], 'kb': __version__}
    for name, task in tasks:
        results = []
        for qid, query, gold in task:
            qmd = next(iterator)
            assert set(qmd) <= ids and len(set(qmd)) == len(qmd), qmd
            results.append({'id':qid, 'gold':sorted(gold), 'qmdLex':qmd, 'qmdSplitRrf':adapted(query), 'kb':index(query)})
        summary = {}
        ndcg = {}
        for engine in ('qmdLex', 'qmdSplitRrf', 'kb'):
            scores = [metrics(r['gold'], r[engine]) for r in results if r['gold']]
            ndcg[engine] = [r['ndcg10'] for r in scores]
            summary[engine] = {k:round(statistics.mean(s[k] for s in scores),5) for k in scores[0]}
            summary[engine].update(answerable=len(scores), emptyOnAnswerable=sum(not r[engine] for r in results if r['gold']),
                                   correctEmpty=sum(not r[engine] for r in results if not r['gold']))
        diff = [a-b for a,b in zip(ndcg['kb'],ndcg['qmdLex'])]
        adapted_diff = [a-b for a,b in zip(ndcg['kb'],ndcg['qmdSplitRrf'])]
        data[name] = {'summary':summary,'ndcgDelta':round(statistics.mean(diff),5),'ci95':paired_ci(diff),
                      'vsSplitDelta':round(statistics.mean(adapted_diff),5),'vsSplitCi95':paired_ci(adapted_diff),
                      'results':results}
        print(name, summary)
    return data


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('prefix', help='private npm installation directory')
    parser.add_argument('--runtime', default='bun')
    parser.add_argument('--scifact', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    data = compare(args.prefix,args.scifact,args.runtime)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
