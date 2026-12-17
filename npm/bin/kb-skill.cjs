#!/usr/bin/env node
'use strict';

const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const { spawnSync } = require('node:child_process');

const packageRoot = path.resolve(__dirname, '..');
const payload = path.join(packageRoot, 'skill');
const version = require('../package.json').version;
const packageName = require('../package.json').name;

function defaultTarget() {
  return path.join(process.env.CODEX_HOME || path.join(os.homedir(), '.codex'), 'skills', 'knowledge-base');
}

function pythonCommand() {
  const specified = process.env.KB_SKILL_PYTHON;
  const candidates = specified ? [[specified]] : process.platform === 'win32'
    ? [['py', '-3'], ['python'], ['python3']] : [['python3'], ['python']];
  for (const command of candidates) {
    const result = spawnSync(command[0], [...command.slice(1), '-c', 'import sys;sys.exit(0 if sys.version_info >= (3,9) else 1)'], { stdio: 'ignore' });
    if (result.status === 0) return command;
  }
  throw new Error('需要 Python 3.9+；安装后重试，或用 KB_SKILL_PYTHON 指定 Python 可执行文件。');
}

function runPython(target, args, command = pythonCommand()) {
  const result = spawnSync(command[0], [...command.slice(1), path.join(target, 'scripts', 'kb.py'), ...args], {
    stdio: 'inherit', env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' }
  });
  if (result.error) throw result.error;
  return result.status === null ? 1 : result.status;
}

function install(args) {
  let target = defaultTarget(), update = false, skipSetup = false, wheels;
  for (let i = 0; i < args.length; i++) {
    if (args[i] === '--target' && args[i + 1]) target = path.resolve(args[++i]);
    else if (args[i] === '--wheelhouse' && args[i+1]) wheels = path.resolve(args[++i]);
    else if (args[i] === '--update') update = true;
    else if (args[i] === '--skip-setup') skipSetup = true;
    else if (args[i] === '--help' || args[i] === '-h') { help(); return 0; }
    else throw new Error('未知安装参数：' + args[i]);
  }
  target = path.resolve(target);
  if (target === payload || target.startsWith(payload + path.sep)) throw new Error('安装目标不能在 npm 包内。');
  if (fs.existsSync(target)) {
    const entry = path.join(target, 'SKILL.md');
    const sameSkill = fs.existsSync(entry) && /^name:\s*knowledge-base\s*$/m.test(fs.readFileSync(entry, 'utf8'));
    if (!update || !sameSkill) throw new Error('目标已存在，未覆盖。更新已有 knowledge-base 请使用 install --update；其他内容请另选 --target。');
  }
  const python = skipSetup ? null : pythonCommand();
  fs.mkdirSync(target, { recursive: true });
  for (const name of ['SKILL.md', 'LICENSE', 'agents', 'references', 'assets', 'scripts']) {
    fs.cpSync(path.join(payload, name), path.join(target, name), { recursive: true });
  }
  console.log('Skill 已安装：' + target);
  if (skipSetup) {
    console.log('依赖准备已跳过；需要时执行 kb-skill setup。');
    return 0;
  }
  const status = runPython(target, wheels ? ['setup', '--wheelhouse', wheels] : ['setup'], python);
  if (status !== 0) console.error('Skill 文件已安装；依赖准备未完成，请重试 kb-skill setup。');
  return status;
}

function help() {
  console.log(`@gagerain/knowledge-base-skill ${version}

安装 Skill（准备独立 Python 环境）：
  npx ${packageName} install
  kb-skill install --update

使用：
  kb-skill demo --open
  kb-skill --root ./knowledge init
  kb-skill --root ./knowledge material import handbook ./handbook.md --draft
  kb-skill --root ./knowledge view --open
  kb-skill --root ./knowledge search "关键词" --full
  kb-skill --root ./knowledge review build --scope draft --no-symbols
  kb-skill --root ./knowledge members <card-id> --recursive
  kb-skill --root ./knowledge upgrade
  kb-skill --root ./knowledge context "任务关键词" --format markdown
  kb-skill --root ./knowledge health scan
  kb-skill --root ./knowledge cases run --preview
  kb-skill --root ./knowledge wiki
  kb-skill --root ./knowledge mcp --config
  kb-skill --root ./knowledge report

安装选项：--target <目录>、--update、--skip-setup、--wheelhouse <离线依赖目录>
运行选项：--skill-dir <安装目录>；其余参数转发给知识工具。
支持 CODEX_HOME、KB_ROOT、KB_SKILL_PYTHON；需要 Node 18+、Python 3.9+。
不会自动修改 npm registry，npm install 本身不会执行安装脚本。`);
}

function main(args) {
  if (!args.length || ['help', '--help', '-h'].includes(args[0])) { help(); return 0; }
  if (args[0] === '--version') { console.log(version); return 0; }
  if (args[0] === 'install') return install(args.slice(1));
  let target = defaultTarget();
  const forwarded = [];
  for (let i = 0; i < args.length; i++) {
    if (args[i] === '--skill-dir' && args[i + 1]) target = path.resolve(args[++i]);
    else forwarded.push(args[i]);
  }
  if (!fs.existsSync(path.join(target, 'scripts', 'kb.py'))) throw new Error('尚未安装 Skill，请先运行 npx ' + packageName + ' install。');
  return runPython(target, forwarded);
}

try { process.exitCode = main(process.argv.slice(2)); }
catch (error) { console.error('ERROR: ' + error.message); process.exitCode = 1; }
