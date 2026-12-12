#!/usr/bin/env node
'use strict';

const { spawnSync } = require('node:child_process');
const readline = require('node:readline');

async function confirm() {
  const lines = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
  process.stdout.write('执行 uv tool install fundev？ [y/N] ');
  try {
    for await (const line of lines) return /^(y|yes)$/i.test(line.trim());
    return false;
  } finally {
    lines.close();
  }
}

async function main(args, run = spawnSync, ask = confirm, log = console.log) {
  if (args.length > 1 || (args.length && args[0] !== 'setup')) {
    log('用法  npx fundev  或  npx fundev setup');
    return 2;
  }
  const probe = run('uv', ['--version'], { encoding: 'utf8', windowsHide: true });
  if (probe.status !== 0) {
    log('找不到可用的 uv。安装后重新打开终端，运行 npx fundev setup。');
    log('Windows PowerShell\npowershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"');
    log('Linux / macOS\ncurl -LsSf https://astral.sh/uv/install.sh | sh');
    return args.length ? 1 : 0;
  }
  if (!args.length) {
    // npx puts its own bin first on PATH. Query uv instead of calling this shim again.
    const tools = run('uv', ['tool', 'list'], { encoding: 'utf8', windowsHide: true });
    const installed = tools.status === 0 && tools.stdout.match(/^fundev\s+v?\d[^\r\n]*/m);
    log(probe.stdout.trim());
    if (installed) {
      log(installed[0]);
      log('在项目目录中运行 fundev 接入宿主。');
    } else {
      log(tools.status === 0 ? 'uv 工具列表中没有 Fundev。' : '未能读取 uv 工具列表。');
      log('下一步运行 npx fundev setup，或直接运行 uv tool install fundev。');
    }
    return 0;
  }
  if (!(await ask())) {
    log('已取消，未安装 Fundev。');
    return 0;
  }
  const result = run('uv', ['tool', 'install', 'fundev'], { stdio: 'inherit', windowsHide: true });
  if (result.status === 0) log('在项目目录中运行 fundev 接入宿主。');
  else log('安装未完成，请检查 uv 输出。');
  return result.status ?? 1;
}

module.exports = main;
if (require.main === module) {
  main(process.argv.slice(2)).then(code => { process.exitCode = code; }).catch(error => {
    console.error(error.message);
    process.exitCode = 1;
  });
}
