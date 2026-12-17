#!/usr/bin/env python3
"""Build the offline, copy-friendly version of SKILL-USAGE.md."""
import argparse
import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "kb"))
from kbcli.markdown import render_md


def render():
    source = (ROOT / "SKILL-USAGE.md").read_text(encoding="utf-8")
    source = re.sub(r"^\[直接试用示例\].*$", "", source, flags=re.M)
    page = render_md(source)
    toc = []
    anchors = set()
    snippets = 0

    def heading(match):
        level, text = match.groups()
        anchor = re.sub(r"[^\w -]", "", text).replace(" ", "-")
        if anchor in anchors:
            raise ValueError("重复标题 " + text)
        anchors.add(anchor)
        if level == "2":
            number, label = text.split(". ", 1)
            toc.append(f'<a href="#{anchor}"><span>{number.zfill(2)}</span>{label}</a>')
        return f'<h{level} id="{anchor}">{text}</h{level}>'

    def snippet(match):
        nonlocal snippets
        snippets += 1
        name = f"prompt-{snippets}"
        return (f'<div class="sample"><pre id="{name}"><code>{match[1]}</code></pre>'
                f'<button class="copy" data-copy="{name}" aria-label="复制提示词 {snippets}">复制提示词</button></div>')

    def link(match):
        text, target = match.groups()
        if target.startswith("#") and target[1:] not in anchors:
            raise ValueError("无效的章节链接 " + target)
        target = {"docs/demo.html": "demo.html", "npm/README.md": "index.html#install"}.get(target, target)
        return f'<a href="{html.escape(target, quote=True)}">{text}</a>'

    page = re.sub(r"<h([23])>(.*?)</h\1>", heading, page)
    page = re.sub(r"\[([^\]\n]+)\]\(((?:#|docs/|npm/)[^ )\n]+)\)", link, page)
    page = re.sub(r'<pre class="code"><code>(.*?)</code></pre>', snippet, page, flags=re.S)
    links = "\n".join(toc)
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>使用手册 · 知识基座</title>
<meta name="description" content="从建库、查询与评审到需求交付、纠错复测和迁移，按场景提供操作步骤和可直接复制的提示词。">
<link rel="stylesheet" href="guide.css">
</head>
<body>
<!-- 自动生成。请编辑 SKILL-USAGE.md 后运行 python3 tools/build_manual.py -->
<a class="skip" href="#main">跳到正文</a>
<header class="mast"><div class="shell bar">
  <a class="brand" href="index.html"><span class="mark" aria-hidden="true"></span>知识基座 <small>Skill</small></a>
  <nav class="nav" aria-label="主要导航"><a href="index.html#install">安装</a><a href="index.html#use">提示词</a><a href="demo.html">工作台示例</a><a href="report.html">项目报告</a></nav>
  <a class="repo" href="index.html">回到首页 →</a>
</div></header>
<main class="shell manual" id="main">
  <aside class="manual-toc"><div class="kicker">使用手册　/　目录</div><nav aria-label="指南目录">{links}</nav></aside>
  <details class="mobile-toc"><summary>查看目录 · {len(toc)} 个章节</summary><nav aria-label="指南目录">{links}</nav></details>
  <article class="guide-text"><div class="kicker">0.8.0　/　{snippets} 组可复制的提示词</div>
{page}
  </article>
</main>
<footer><div class="shell foot"><span>知识基座 Skill　/　0.8.0</span><div><a href="#main">返回顶部 ↑</a><a href="demo.html">体验工作台</a><a href="report.html">项目报告</a></div></div></footer>
<div class="toast" role="status" aria-live="polite" hidden></div>
<script src="guide.js"></script>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="只检查手册是否同步")
    args = parser.parse_args()
    dest = ROOT / "docs" / "manual.html"
    page = render()
    if args.check:
        if not dest.is_file() or dest.read_text(encoding="utf-8") != page:
            raise SystemExit("请运行 python3 tools/build_manual.py 更新手册")
    else:
        dest.write_text(page, encoding="utf-8")
    print("使用手册已同步")


if __name__ == "__main__":
    main()
