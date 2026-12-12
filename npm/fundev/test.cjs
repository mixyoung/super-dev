const test = require('node:test');
const assert = require('node:assert/strict');
const main = require('./bin/fundev.cjs');

test('only explicit setup consent starts installation', async () => {
  const calls = [];
  const run = (bin, args) => {
    calls.push([bin, ...args]);
    return { status: 0, stdout: 'uv 1.0' };
  };
  const log = () => {};
  assert.equal(await main([], run, () => assert.fail(), log), 0);
  assert.equal(await main(['setup'], run, () => false, log), 0);
  assert.ok(calls.every(call => !call.includes('install')));
  assert.equal(await main(['setup'], run, () => true, log), 0);
  assert.deepEqual(calls.at(-1), ['uv', 'tool', 'install', 'fundev']);
});

test('missing uv prints both platform commands and does not prompt', async () => {
  const lines = [];
  assert.equal(await main(['setup'], () => ({ status: null }), () => assert.fail(),
    line => lines.push(line)), 1);
  assert.match(lines.join('\n'), /install\.ps1/);
  assert.match(lines.join('\n'), /install\.sh/);
});

test('installed status and install exit code are preserved', async () => {
  const lines = [];
  const run = (_, args) => ({ status: args.includes('install') ? 7 : 0, stdout: 'fundev v3.0.1\n' });
  assert.equal(await main([], run, () => assert.fail(), x => lines.push(x)), 0);
  assert.ok(lines.at(-1).includes('接入宿主'));
  assert.equal(await main(['setup'], run, () => true, () => {}), 7);
});
