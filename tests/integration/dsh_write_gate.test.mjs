import assert from 'node:assert/strict';
import { copyFile, mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { apply } from '../../fundev/integrations/dsh_plugin/index.js';

async function fixture(t) {
  const root = await mkdtemp(path.join(tmpdir(), 'fundev-gate-'));
  t.after(() => rm(root, { recursive: true, force: true }));
  const hooks = new Map();
  const agent = {
    id: 'test',
    session: { header: { id: 'test', cwd: root }, snapshotEvents: () => [] },
  };
  let cwd = root;
  apply({
    commands: { register() {} }, tools: { register() {} }, systemPrompt: { section() {} },
    workingDirectory: { get: () => cwd }, on(name, fn) { hooks.set(name, fn); },
  });
  const put = async (name, data) => {
    const file = path.join(root, name);
    await mkdir(path.dirname(file), { recursive: true });
    await writeFile(file, data);
  };
  const run = async (name, next = async () => ({ kind: 'allow' })) =>
    hooks.get('tools/pre-execute')({ name, agent, arguments: { file_path: 'probe.txt' } }, next);
  return { root, put, run, chdir(dir) { cwd = dir; } };
}

const receipt = project => JSON.stringify({
  targets: { 'deepseek-harness': { scopes: { project, global: true } } },
});

test('project enrollment gates writes before the first command and follows removal', async t => {
  const { root, put, run, chdir } = await fixture(t);
  const manifest = '.fundev/install-manifest.json';
  await put(manifest, receipt(true));
  await mkdir(path.join(root, 'src'));
  chdir(path.join(root, 'src'));
  for (const name of ['write', 'edit', 'apply_patch', 'bash', 'run_code', 'unknown_writer']) {
    const result = await run(name, () => assert.fail('must not dispatch a write'));
    assert.equal(result.kind, 'deny');
    assert.match(result.reason, /未绑定.*工作项/);
    assert.match(result.reason, /\/fundev-jam/);
  }
  for (const name of ['read', 'read_image', 'glob', 'grep', 'fundev_status', 'skill']) {
    assert.equal((await run(name)).kind, 'allow');
  }
  await put(manifest, '{"targets":{}}');
  assert.equal((await run('write')).kind, 'allow');
});

test('ordinary workspaces and other host installs keep their own tool policy', async t => {
  const { run, put } = await fixture(t);
  const next = async () => ({ kind: 'host-decision' });
  assert.equal((await run('write', next)).kind, 'host-decision');
  await put('.fundev/install-manifest.json', '{"targets":{"codex":{"scopes":{"project":true}}}}');
  await put('AGENTS.local.md', 'Fundev notes without a managed section');
  await put('.dsh/skills/fundev/SKILL.md', 'Local notes');
  await put('.fundev/workflow-state.json', '{"work_item_id":"other"}');
  for (const name of ['write', 'edit', 'bash', 'apply_patch']) {
    assert.equal((await run(name, next)).kind, 'host-decision');
  }
  await put('.fundev/install-manifest.json', receipt(false));
  assert.equal((await run('write', next)).kind, 'host-decision');
});

test('managed DSH rules still protect a project with an unreadable receipt', async t => {
  const { run, put } = await fixture(t);
  await put('.fundev/install-manifest.json', '{');
  await put('AGENTS.local.md', '<!-- BEGIN FUNDEV DSH -->\r\nrules\r\n<!-- END FUNDEV DSH -->\r\n');
  assert.equal((await run('write')).kind, 'deny');
});

test('a different session cannot write against the project DSH binding', async t => {
  const { run, put } = await fixture(t);
  await put('.fundev/workflow-state.json', JSON.stringify({
    dsh_binding: { protocol: 'dsh-v1', session_id: 'another' },
  }));
  assert.equal((await run('write')).kind, 'deny');
});

for (const name of ['fundev', 'fundev-jam']) {
  test('checked-in DSH skill marks a project even without a local receipt: ' + name, async t => {
    const { run, root } = await fixture(t);
    const file = '.dsh/skills/' + name + '/SKILL.md';
    await mkdir(path.dirname(path.join(root, file)), { recursive: true });
    await copyFile(new URL('../../' + file, import.meta.url), path.join(root, file));
    assert.equal((await run('edit')).kind, 'deny');
  });
}
