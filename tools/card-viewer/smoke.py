#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""card-viewer 冒烟测试：构建到临时目录并断言产物自包含、数据可用。"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'kb'))
from fixtures import populate_fixture


def fail(msg):
    print('FAIL:', msg)
    return 1


def main():
    failures = 0
    with tempfile.TemporaryDirectory() as tmp:
        fixture = populate_fixture(os.path.join(tmp, 'knowledge'))
        r = subprocess.run([sys.executable, os.path.join(HERE, 'build.py'), '--root', fixture, '--out', tmp],
                           capture_output=True, text=True)
        if r.returncode != 0:
            return fail('构建失败：' + r.stderr.strip()[:400])
        html_path = os.path.join(tmp, 'index.html')
        data_path = os.path.join(tmp, 'data.json')
        if not (os.path.exists(html_path) and os.path.getsize(html_path) > 10000):
            failures += fail('index.html 不存在或过小')
        if not os.path.exists(data_path):
            failures += fail('data.json 不存在')
        html_text = open(html_path, encoding='utf-8').read()
        if re.search(r'(?:src|href)=["\']https?://', html_text):
            failures += fail('HTML 存在外部网络资源引用')
        if '<meta http-equiv="Content-Security-Policy"' not in html_text:
            failures += fail('缺少 CSP meta')
        for marker in ['id="kb-data"', 'id="list"', 'id="detail"', 'id="filters"']:
            if marker not in html_text:
                failures += fail('缺少 UI 锚点：' + marker)
        m = re.search(r'<script id="kb-data" type="application/json">(.*?)</script>', html_text, re.S)
        if not m:
            return fail('未找到内嵌数据块')
        try:
            data = json.loads(m.group(1))
        except Exception as e:
            return fail('内嵌 JSON 解析失败：%s' % e)
        cards = data.get('cards') or []
        if len(cards) < 1:
            failures += fail('内嵌数据无卡片')
        for c in cards:
            for k in ['id', 'type', 'title', 'status', 'confidence', 'history']:
                if k not in c:
                    failures += fail('卡片字段缺失 %s: %s' % (k, c.get('id')))
                    break
        snap = json.load(open(data_path, encoding='utf-8'))
        if len(snap.get('cards') or []) != len(cards):
            failures += fail('data.json 与内嵌数据卡片数不一致')
        meta = snap.get('meta') or {}
        if 'counts' not in meta or 'type' not in meta['counts']:
            failures += fail('meta.counts 结构缺失')
    if failures:
        print('SMOKE: %d 项失败' % failures)
        return 1
    print('SMOKE: PASS（卡片 %d 张，HTML 自包含，数据一致）' % len(cards))
    return 0


if __name__ == '__main__':
    sys.exit(main())
