# -*- coding: utf-8 -*-
"""符号索引：把 codeRefs 解析到真实仓库（类/方法/表/Mapper/路由/配置/组件/钩子/日志关键字）。"""
import os
import re
import yaml

SKIP_DIRS = {'.git', '.claude', 'target', 'node_modules', 'dist', 'build',
             '.venv', '.venv-pack', 'generated', '__pycache__', '.idea', '.cache',
             '.dsh-pyenv', 'worktrees'}
JAVA = ('.java',)
XML = ('.xml',)
SQL = ('.sql',)
PROPS = ('.properties',)
TS = ('.ts', '.tsx', '.js', '.jsx')

METHOD_RE = re.compile(
    r'(?:public|protected|private)\s+(?:static\s+)?(?:final\s+)?(?:synchronized\s+)?'
    r'[\w<>\[\],.?\s]+\s+(\w+)\s*\(')
IFACE_METHOD_RE = re.compile(r'^\s+[\w<>\[\],.?]+\s+(\w+)\s*\([^)]*\)\s*;', re.M)
MAPPER_ID_RE = re.compile(r'<(?:select|insert|update|delete)\s+[^>]*id="([^"]+)"', re.I)
TABLE_RE = re.compile(r'\b(?:from|join|into|update)\s+([a-zA-Z_][\w.]*)', re.I)
CREATE_TABLE_RE = re.compile(r'create\s+table\s+(?:if\s+not\s+exists\s+)?([a-zA-Z_][\w.]*)', re.I)
TABLENAME_RE = re.compile(r'@TableName\(\s*"([^"]+)"')
PROP_RE = re.compile(r'^\s*([A-Za-z0-9_.\-]+)\s*=', re.M)
VALUE_RE = re.compile(r'@(?:Value|LafValue|LafValue\.Value)\s*\(\s*"([^"]+)"')
HOOK_RE = re.compile(r'\b(?:export\s+)?(?:const|function)\s+(use[A-Z]\w*)\s*[=:(]')
REQMAP_RE = re.compile(r'@RequestMapping\s*\(\s*(?:value\s*=\s*)?"([^"]*)"')
METHMAP_RE = re.compile(r'@(Get|Post|Put|Delete|Patch)Mapping\s*\(\s*(?:value\s*=\s*)?"([^"]*)"')


def _walk_files(repo_path):
    for base, dirs, files in os.walk(repo_path):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith('.')]
        for name in files:
            yield os.path.join(base, name)


def discover_repos(repo_root, explicit=None):
    """repo_root 下按目录名映射仓库；也支持 core/repos.yaml 与 --repo name=path。"""
    mapping = {}
    if explicit:
        for item in explicit:
            if '=' in item:
                name, path = item.split('=', 1)
                mapping[name] = os.path.abspath(path)
    cfg = os.path.join(repo_root, 'core', 'repos.yaml') if repo_root else None
    if cfg and os.path.exists(cfg):
        try:
            data = yaml.safe_load(open(cfg, encoding='utf-8')) or {}
            for name, path in (data.get('repos') or {}).items():
                p = path if os.path.isabs(path) else os.path.join(repo_root, path)
                mapping.setdefault(name, os.path.abspath(p))
        except Exception:
            pass
    if repo_root and os.path.isdir(repo_root):
        for name in os.listdir(repo_root):
            p = os.path.join(repo_root, name)
            if not os.path.isdir(p) or name in SKIP_DIRS:
                continue
            if any(os.path.exists(os.path.join(p, m)) for m in ('.git', 'pom.xml', 'package.json', 'build.gradle')):
                mapping.setdefault(name, os.path.abspath(p))
    return {k: v for k, v in mapping.items() if os.path.isdir(v)}


class SymbolIndex(object):
    def __init__(self, repos):
        self.repos = repos
        self.classes = set()
        self.class_methods = {}      # (repo, class) -> set(method)
        self.methods = set()         # (repo, method)
        self.tables = set()          # (repo, table)
        self.mappers = set()         # (repo, filebase, id)
        self.api_files = {}
        self.apis = set()            # (repo, "METHOD /path")
        self.configs = set()         # (repo, key)
        self.components = set()      # (repo, relpath without ext)
        self.class_files = {}        # (repo, class) -> relpath
        self.mapper_namespaces = set()  # (repo, simpleName+'.xml', id)
        self.hooks = set()           # (repo, name)
        self.sqls = set()            # (repo, filebase, id)
        self._log_cache = {}
        self.files = 0
        self.errors = []
        self.source_files = {}

    def build(self):
        for repo, path in sorted(self.repos.items()):
            try:
                self._scan_repo(repo, path)
            except Exception as e:  # pragma: no cover
                self.errors.append('%s: %s' % (repo, e))
        return self

    def _scan_repo(self, repo, path):
        for fp in _walk_files(path):
            self.source_files.setdefault(repo, []).append(os.path.relpath(fp, path))
            self.files += 1
            low = fp.lower()
            name = os.path.basename(fp)
            try:
                if low.endswith(JAVA):
                    self._scan_java(repo, fp, name)
                elif low.endswith(XML):
                    self._scan_xml(repo, fp, name)
                elif low.endswith(SQL):
                    self._scan_sql(repo, fp, name)
                elif low.endswith(PROPS):
                    self._scan_props(repo, fp)
                elif low.endswith(TS):
                    self._scan_ts(repo, fp, name)
            except Exception:
                continue

    def _read(self, fp):
        try:
            with open(fp, encoding='utf-8', errors='ignore') as f:
                return f.read()
        except Exception:
            return ''

    def _scan_java(self, repo, fp, name):
        text = self._read(fp)
        cls = name[:-5]
        self.classes.add((repo, cls))
        self.class_files.setdefault((repo, cls), fp)
        ms = set(METHOD_RE.findall(text)) | set(IFACE_METHOD_RE.findall(text))
        if ms:
            self.class_methods.setdefault((repo, cls), set()).update(ms)
            for m in ms:
                self.methods.add((repo, m))
        for t in TABLENAME_RE.findall(text):
            self.tables.add((repo, t.split('.')[-1].lower()))
        for key in VALUE_RE.findall(text):
            key = re.sub(r'^\$\{([^}:]+).*$', r'\1', key)
            self.configs.add((repo, key))
        if '@RestController' in text or '@Controller' in text:
            base = REQMAP_RE.search(text)
            base_path = (base.group(1) if base else '').rstrip('/')
            for verb, sub in METHMAP_RE.findall(text):
                path = (base_path + '/' + sub.lstrip('/')).rstrip('/') or '/'
                key = (repo, verb.upper() + ' ' + path)
                self.apis.add(key)
                self.api_files.setdefault(key, []).append(fp)

    def _scan_xml(self, repo, fp, name):
        text = self._read(fp)
        if '<mapper' not in text and 'namespace=' not in text:
            return
        ns = re.search(r'namespace="([^"]+)"', text)
        if ns:
            simple = ns.group(1).split('.')[-1]
            if simple and not simple.endswith('.xml'):
                simple = re.sub(r'Mapper$', 'Mapper', simple)
            for sid in MAPPER_ID_RE.findall(text):
                self.mappers.add((repo, name, sid))
                if ns:
                    self.mappers.add((repo, ns.group(1).split('.')[-1] + '.xml', sid))
        for t in TABLE_RE.findall(text):
            self.tables.add((repo, t.split('.')[-1].lower()))

    def _scan_sql(self, repo, fp, name):
        text = self._read(fp)
        for t in CREATE_TABLE_RE.findall(text):
            self.tables.add((repo, t.split('.')[-1].lower()))
        for sid in re.findall(r'--\s*name:\s*(\w+)', text):
            self.sqls.add((repo, name, sid))

    def _scan_props(self, repo, fp):
        for key in PROP_RE.findall(self._read(fp)):
            self.configs.add((repo, key))

    def _scan_ts(self, repo, fp, name):
        text = self._read(fp)
        for h in HOOK_RE.findall(text):
            self.hooks.add((repo, h))
        rel = fp.replace(os.sep, '/')
        idx = rel.find('/src/')
        if idx >= 0:
            sub = rel[idx + 5:]
            self.components.add((repo, sub))
            self.components.add((repo, re.sub(r'\.(tsx?|jsx?)$', '', sub)))

    def known_repos(self):
        return sorted(self.repos)

    def resolve(self, repo, kind, ref):
        """返回 (ok: True/False/None, reason)。None 表示无法判定（仓库未配置/索引不可用）。"""
        if repo and repo not in self.repos:
            return None, '仓库未配置: %s（可用 --repo %s=路径）' % (repo, repo)
        if kind == 'method':
            if '#' not in ref:
                return False, 'method 引用需形如 Class#method'
            cls, meth = ref.split('#', 1)
            if not any((r, cls) in self.classes for r in self._candidates(repo)):
                return False, '类不存在: %s' % cls
            for r in self._candidates(repo):
                if meth in self.class_methods.get((r, cls), ()) or (r, meth) in self.methods:
                    return True, ''
            return False, '方法不存在: %s#%s' % (cls, meth)
        if kind == 'class':
            ok = any((r, ref) in self.classes for r in self._candidates(repo))
            return (True, '') if ok else (False, '类不存在: %s' % ref)
        if kind == 'table':
            ok = any((r, ref.lower()) in self.tables for r in self._candidates(repo))
            return (True, '') if ok else (False, '未找到表引用: %s' % ref)
        if kind == 'mapper':
            if '#' in ref:
                fname, sid = ref.split('#', 1)
            else:
                fname, sid = ref, None
            for r in self._candidates(repo):
                for (rr, ff, ss) in self.mappers:
                    if rr == r and ff == fname and (sid is None or ss == sid):
                        return True, ''
            return False, 'Mapper 语句不存在: %s' % ref
        if kind == 'api':
            norm = ' '.join(ref.split())
            if norm.upper() not in {a.upper() for a in (x[1] for x in self.apis)}:
                return False, '路由不存在: %s' % ref
            return True, ''
        if kind == 'config':
            ok = any((r, ref) in self.configs for r in self._candidates(repo))
            return (True, '') if ok else (False, '配置键未找到: %s' % ref)
        if kind == 'component':
            target = ref.lstrip('/')
            target = re.sub(r'\.(tsx?|jsx?)$', '', target)
            for r in self._candidates(repo):
                for (rr, comp) in self.components:
                    if rr != r:
                        continue
                    if comp == target or comp.startswith(target + '/') or target.startswith(comp + '/'):
                        return True, ''
                    if comp.split('/')[-1] == target.split('/')[-1]:
                        return True, ''
            return False, '组件不存在: %s' % ref
        if kind == 'hook':
            ok = any((r, ref) in self.hooks for r in self._candidates(repo))
            return (True, '') if ok else (False, 'Hook 未找到: %s' % ref)
        if kind == 'sql':
            if '#' in ref:
                fname, sid = ref.split('#', 1)
            else:
                fname, sid = ref, None
            ok = any((r, fname, sid) in self.sqls for r in self._candidates(repo))
            return (True, '') if ok else (False, 'SQL 语句未找到: %s' % ref)
        if kind == 'log-key':
            return self._resolve_log_key(repo, ref)
        if kind == 'package':
            return True, ''
        return None, '未知 kind: %s' % kind

    def _candidates(self, repo):
        return [repo] if repo else sorted(self.repos)

    def _resolve_log_key(self, repo, ref):
        key = (repo, ref)
        if key in self._log_cache:
            return self._log_cache[key]
        for r in self._candidates(repo):
            base = self.repos[r]
            for fp in _walk_files(base):
                if fp.lower().endswith(('.java', '.xml', '.properties', '.yml', '.yaml')):
                    if ref in self._read(fp):
                        self._log_cache[key] = (True, '')
                        return self._log_cache[key]
        self._log_cache[key] = (False, '日志关键字未出现: %s' % ref)
        return self._log_cache[key]


    def ref_files(self, repo, kind, ref):
        ref = ref or ''
        if kind in ('class', 'method'):
            cls = ref.split('#')[0]
            found = self.class_files.get((repo, cls))
            if found:
                return {os.path.relpath(found, self.repos[repo])}
            return {f for f in self.source_files.get(repo, []) if os.path.basename(f) == cls + '.java'}
        if kind == 'api':
            parts = ref.split(None, 1)
            path = parts[1] if len(parts) == 2 else ref
            return {f for f in self.source_files.get(repo, []) if f.endswith('.java') and path in self._read(os.path.join(self.repos[repo], f))}
        token = ref.split('#')[0]
        if kind in ('component', 'sql', 'mapper'):
            return {f for f in self.source_files.get(repo, []) if f.rsplit('.', 1)[0].endswith(token.rsplit('.', 1)[0])}
        extensions = {
            'table': ('.java', '.xml', '.sql'),
            'config': ('.java', '.properties', '.yaml', '.yml'),
            'log-key': ('.java', '.xml', '.properties', '.yaml', '.yml'),
            'hook': TS,
            'package': ('.java',),
        }.get(kind, ())
        return {f for f in self.source_files.get(repo, [])
                if f.endswith(extensions) and ref and ref in self._read(os.path.join(self.repos[repo], f))}
