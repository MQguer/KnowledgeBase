#!/usr/bin/env python3
"""Prepare an offline workshop with matching example, manuals, skill and optional artifacts."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import tempfile
import zipfile

import package_skill
import showcase

ROOT = Path(__file__).resolve().parents[1]
PAGES = ('index.html', 'guide.js', 'guide.css', 'manual.html', 'report.html', 'measurements.json')


def build(destination, wheels, example=None, include=()):
    version = json.loads((ROOT / 'npm/package.json').read_text(encoding='utf-8'))['version']
    destination = Path(destination).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        kit = Path(tmp) / 'kit'
        skill, _ = package_skill.build(Path(tmp) / 'build', wheels)
        kit.mkdir()
        shutil.move(str(skill), str(kit/'knowledge-base'))
        for page in PAGES:
            shutil.copyfile(ROOT/'docs'/page, kit/page)
        if example:
            shutil.copyfile(ROOT/'docs/demo.html', kit/'demo.html')
        else:
            example = Path(tmp)/'example.zip'
            showcase.build(kit/'demo.html', example)
        page = (kit/'demo.html').read_text(encoding='utf-8')
        data = json.loads(page.split('<script id="kb-data" type="application/json">')[1].split('</script>')[0])
        with zipfile.ZipFile(example) as z:
            sessions = [r['data']['meta']['sessionId'] for r in data['reviewSessions'] if r.get('data')]
            if (not data['meta']['demo'] or '.kb-demo' not in z.namelist() or not sessions or
                    any(f'generated/review/{sid}/manifest.json' not in z.namelist() for sid in sessions)):
                raise ValueError('体验页与体验库不匹配，请用 showcase.py 同时生成两者')
            z.extractall(kit/'knowledge-demo')
        for file in include:
            extra = kit/'extras'/file.name
            extra.parent.mkdir(exist_ok=True)
            shutil.copyfile(file, extra)
        shutil.copyfile(ROOT/'LICENSE', kit/'LICENSE')
        (kit/'开始使用.txt').write_text(f"""知识基座 {version}   /   离线体验

先完整解压到一个可写目录。直接打开 index.html，无需启动服务。
示例与真实业务无关。打开 demo.html，在「维护与复测」查看三道题。
再到「资料与需求」对照手册，在「知识评审」查看修订。

如果只想看效果，到这里就可以了。

要应用本机的评审结果，请在本目录打开终端。
使用带 venv 和 pip 的 Python 3.9 或更高版本。Windows 可把 python3 换为 python。
第一行使用随包的本地依赖，第二行只预演，第三行打开当前体验库。

python3 knowledge-base/scripts/kb.py setup
python3 knowledge-base/scripts/kb.py --root knowledge-demo cases run --preview
python3 knowledge-base/scripts/kb.py demo --open

预期正式检索 2/3，修订预演 3/3。demo.html 是固定快照。
更新后请在新生成的 knowledge-demo/generated/viewer/index.html 查看。
已经从固定快照导出结果时，请先把文件交给助手应用，再生成新工作台。

可以对能操作本地文件的助手说

请阅读这个目录内的 knowledge-base/SKILL.md，使用同目录的 knowledge-demo，
帮我检查「数电票」为何搜不到。对比修订前后，请保留正式版本等我评审。

使用我刚导出的评审文件，先预检再应用到 knowledge-demo。
复测原问题，生成并打开新工作台，告诉我正式回答的依据。

要接入自己的知识，请另选一个可写目录。支持 Skill 的客户端可将整个
knowledge-base 放入其技能目录，然后在新位置执行 setup。不要复制虚拟环境。
人类手册见 manual.html。多种 Agent 与在线只读接入见
knowledge-base/references/integrations.md。报告与量化对照见 report.html。
SHA256SUMS.txt 用于首次解压后的完整性核验，填写与应用操作会改变示例文件。
""", encoding='utf-8')
        files = [p for p in sorted(kit.rglob('*')) if p.is_file()]
        manifest = kit/'SHA256SUMS.txt'
        manifest.write_text(''.join(f'{sha256(p.read_bytes()).hexdigest()}  {p.relative_to(kit).as_posix()}\n'
                                    for p in files), encoding='utf-8')
        output = destination/f'knowledge-base-{version}-complete.zip'
        with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as z:
            for p in [*files, manifest]:
                z.write(p, 'knowledge-base-' + version + '/' + p.relative_to(kit).as_posix())
        return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT/'_local/build/kit')
    parser.add_argument('--wheels', type=Path, required=True, help='与目标设备匹配的运行依赖')
    parser.add_argument('--demo', type=Path, help='与 docs/demo.html 同时生成的虚构体验库 ZIP，默认重新生成一对')
    parser.add_argument('--include', type=Path, action='append', default=[], help='逐个指定已检查的附加文件')
    opts = parser.parse_args()
    print(build(opts.out, opts.wheels, opts.demo, opts.include))
