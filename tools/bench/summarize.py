#!/usr/bin/env python3
"""Generate the compact, shareable metrics file without the downloaded texts or per-query IDs."""
import argparse
import json
from pathlib import Path


def compact(data):
    if isinstance(data, dict):
        return {k: compact(v) for k, v in data.items() if k != 'results'}
    return data


def summarize(folder):
    result = {}
    for key in ('team', 'scifact', 't2', 'qmd-team', 'qmd-scifact', 'journey'):
        item = json.loads((folder / (key + '.json')).read_text(encoding='utf-8'))
        result[key] = compact(item)
    for key in ('team', 'scifact'):
        native = result[key]
        qmd = result['qmd-' + key]
        assert native['sha256'] == qmd['sha256']
        for metric in ('hit1', 'recall5', 'mrr10', 'ndcg10', 'correctEmpty'):
            assert native['summary']['v'+qmd['kb']][metric] == qmd['questions']['summary']['kb'][metric]
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    output = summarize(args.folder)
    args.out.parent.mkdir(exist_ok=True, parents=True)
    args.out.write_text(json.dumps(output, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
