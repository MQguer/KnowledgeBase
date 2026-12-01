#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""KB Card Viewer 启动器：定位知识基座根 → 生成静态视图 → 用默认浏览器打开。

设计约束：
- 只读知识基座（packs/ cards/ events/），产物写入用户缓存目录；
- 无网络请求；不修改卡片/文档/规则；
- 可打包为 macOS .app（PyInstaller），未签名分发。
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import traceback
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

APP_NAME = 'KB Card Viewer'
VERSION = '0.2.0'
IS_MAC = sys.platform == 'darwin'


def app_dir(kind):
    if IS_MAC:
        base = os.path.expanduser('~/Library/Application Support/kb-viewer' if kind == 'config'
                                  else '~/Library/Caches/kb-viewer')
    else:
        base = os.path.expanduser('~/.kb-viewer' if kind == 'config' else '~/.cache/kb-viewer')
    try:
        os.makedirs(base, exist_ok=True)
    except Exception:
        base = os.path.join(tempfile.gettempdir(), 'kb-viewer-' + kind)
        os.makedirs(base, exist_ok=True)
    return base


def config_path():
    return os.path.join(app_dir('config'), 'config.json')


def load_config():
    try:
        with open(config_path(), encoding='utf-8') as f:
            cfg = json.load(f)
        return cfg if isinstance(cfg, dict) else {}
    except Exception:
        return {}


def save_config(cfg):
    try:
        with open(config_path(), 'w', encoding='utf-8') as f:
            json.dump(cfg, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


def valid_root(path):
    return bool(path) and os.path.isdir(os.path.join(path, 'packs'))


def alert(msg, title=APP_NAME):
    sys.stderr.write('%s: %s\n' % (title, msg))
    try:
        if IS_MAC:
            script = 'display alert "%s" message "%s" as warning' % (
                title.replace('"', '\\"'), str(msg).replace('"', '\\"')[:800].replace('\n', ' '))
            subprocess.run(['osascript', '-e', script], check=False, timeout=10)
            return
        import tkinter.messagebox as mb
        mb.showwarning(title, str(msg)[:800])
    except Exception:
        pass


def choose_folder(initial=None):
    if IS_MAC:
        try:
            prompt = '请选择知识基座根目录（包含 packs/ 文件夹）'
            loc = (' default location (POSIX file "%s")' % initial.replace('"', '\\"')) if initial else ''
            script = 'POSIX path of (choose folder with prompt "%s"%s)' % (prompt, loc)
            r = subprocess.run(['osascript', '-e', script], capture_output=True, text=True, timeout=180)
            if r.returncode == 0 and r.stdout.strip():
                return r.stdout.strip().rstrip('/')
            return None
        except Exception:
            pass
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk(); root.withdraw(); root.attributes('-topmost', True)
        p = filedialog.askdirectory(title='请选择知识基座根目录（包含 packs/）', initialdir=initial or os.path.expanduser('~'))
        root.destroy()
        return p or None
    except Exception:
        return None


def log_run(cache_base, line):
    try:
        with open(os.path.join(cache_base, 'run.log'), 'a', encoding='utf-8') as f:
            f.write(line + '\n')
    except Exception:
        pass


def fail(cache_base, msg, detail=''):
    try:
        os.makedirs(cache_base, exist_ok=True)
        with open(os.path.join(cache_base, 'error.log'), 'a', encoding='utf-8') as f:
            f.write(msg + '\n' + detail + '\n')
    except Exception:
        pass
    alert(msg)
    return 2


def main():
    ap = argparse.ArgumentParser(prog='cardview', description='KB Card Viewer：本地生成知识卡片视图')
    ap.add_argument('--root', help='知识基座根目录（包含 packs/），缺省读取上次使用或弹窗选择')
    ap.add_argument('--out', help='输出目录，缺省为用户缓存目录')
    ap.add_argument('--project', help='显式项目覆盖')
    ap.add_argument('--legacy-patches', action='store_true')
    ap.add_argument('--include-restricted', action='store_true')
    ap.add_argument('--no-open', action='store_true', help='只生成不打开浏览器（自测用）')
    ap.add_argument('--choose', action='store_true', help='强制重新选择知识基座根目录')
    ap.add_argument('--version', action='version', version='%s %s' % (APP_NAME, VERSION))
    args = ap.parse_args()

    cfg = load_config()
    root = None if args.choose else (args.root or cfg.get('lastRoot'))
    if not valid_root(root):
        picked = choose_folder(root if root and os.path.isdir(root) else cfg.get('lastRoot'))
        if not picked:
            return fail(app_dir('config'), '未选择知识基座根目录，已退出。请选择包含 packs/ 的目录。')
        root = picked
    if not valid_root(root):
        return fail(app_dir('config'), '目录不是知识基座根：%s\n需要包含 packs/ 子目录。' % root)

    cache_base = os.path.dirname(os.path.abspath(args.out)) if args.out else app_dir('cache')
    tag = hashlib.sha1(root.encode('utf-8')).hexdigest()[:10]
    out_dir = args.out or os.path.join(cache_base, tag)
    try:
        import build as kb_build
        out_html, data = kb_build.build(root, out_dir, args.project, args.legacy_patches, args.include_restricted)
    except Exception as e:
        return fail(cache_base, '生成视图失败：%s' % e, traceback.format_exc())

    cfg['lastRoot'] = root
    cfg.setdefault('recent', [])
    recent = [r for r in cfg['recent'] if r != root]
    cfg['recent'] = ([root] + recent)[:5]
    save_config(cfg)
    log_run(cache_base, '%s root=%s cards=%s out=%s' % (
        __import__('datetime').datetime.now().isoformat(timespec='seconds'), root,
        data.get('meta', {}).get('cards'), out_html))
    if not args.no_open:
        webbrowser.open('file://' + out_html)
    return 0


if __name__ == '__main__':
    sys.exit(main())
