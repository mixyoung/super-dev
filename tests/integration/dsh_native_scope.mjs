// Real frozen command registry + real Core; scripted agent/file adapter, no model.
// This does not claim AgentLoop, protected confirmation provenance or desktop acceptance.
import assert from 'node:assert/strict';
import { execFile } from 'node:child_process';
import { mkdir, mkdtemp, readdir, readFile, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { promisify } from 'node:util';
import { apply } from '../../fundev/integrations/dsh_plugin/index.js';

const python = process.env.FUNDEV_DSH_TEST_PYTHON;
const frozen = process.env.FUNDEV_DSH_TEST_RUNTIME;
const base = process.env.FUNDEV_DSH_TEST_ROOT;
assert.ok(python && frozen && base, 'Explicit isolated runtime inputs are required');
assert.equal(JSON.parse(await readFile(path.join(frozen, 'node_modules/@deepseek-ai/dsh-commands/package.json'), 'utf8')).version, '0.2.2-rc.3');
const require = createRequire(path.join(frozen, 'node_modules/@deepseek-ai/dsh-commands/package.json'));
const { Context } = await import(pathToFileURL(require.resolve('@deepseek-ai/cordis')).href);
const { CommandRuntime } = await import(pathToFileURL(require.resolve('@deepseek-ai/dsh-commands')).href);
const run = promisify(execFile);
let serial = 0;

async function snapshot(root, prefix = '') {
  const result = {};
  for (const entry of await readdir(path.join(root, prefix), { withFileTypes: true })) {
    const relative = path.join(prefix, entry.name);
    if (entry.isDirectory()) Object.assign(result, await snapshot(root, relative));
    else result[relative] = (await readFile(path.join(root, relative))).toString('base64');
  }
  return result;
}

async function fixture({ commandName = 'fundev', pythonExecutable = python } = {}) {
  await mkdir(base, { recursive: true });
  const root = await mkdtemp(path.join(base, 'project-'));
  const events = [];
  const id = `native-scope-${++serial}`;
  const agent = {
    id, messages: [], followup(message) { this.messages.push(message); },
    session: { header: { id, cwd: root }, snapshotEvents: () => [...events],
      append(type, data) { const event = { type, data, seq: events.length }; events.push(event); return event; } },
  };
  function adapter({ pythonExecutable: executable = pythonExecutable } = {}) {
    const context = new Context();
    const commands = new CommandRuntime(context);
    const hooks = new Map();
    let prompt;
    const ctx = { commands, tools: { register(tool) { assert.equal(tool.name, 'fundev_status'); } }, agents: { get: () => undefined },
      workingDirectory: { get: () => root }, systemPrompt: { section(value) { prompt = value; } },
      on(name, handler) { hooks.set(name, handler); } };
    apply(ctx, { pythonExecutable: executable });
    return {
      hooks,
      instructions() { return prompt?.text({ agent }) ?? ''; },
      async command(input, signal = AbortSignal.timeout(15000)) { return (await commands.execute(agent, `/${commandName}${input ? ` ${input}` : ''}`, [], signal)).result; },
      async tool(name, file, content = '', signal = AbortSignal.timeout(15000)) {
        let executed = false;
        const result = await hooks.get('tools/pre-execute')({ agent, name, arguments: { file_path: file }, signal }, async () => {
          executed = true;
          if (name === 'read') return readFile(path.join(root, file), 'utf8');
          await writeFile(path.join(root, file), content);
          return 'written';
        });
        return { result, executed };
      },
    };
  }
  const host = adapter();
  async function operator(status) {
    const script = 'import sys; from fundev.workflow_guard import save_bound_docs_confirmation; save_bound_docs_confirmation(__import__("pathlib").Path(sys.argv[1]), {"status":sys.argv[2],"actor":"synthetic-Core-operator","comment":"补充失败路径"})';
    await run(python, ['-I', '-B', '-c', script, root, status], { cwd: root, env: process.env, windowsHide: true, timeout: 15000 });
  }
  async function documents() {
    const state = JSON.parse(await readFile(path.join(root, '.fundev/workflow-state.json'), 'utf8'));
    const item = state.work_item_id;
    await mkdir(path.join(root, 'output'), { recursive: true });
    for (const suffix of ['research', 'prd', 'architecture', 'uiux']) {
      const body = suffix === 'prd'
        ? '# Native task list\n\n## 功能需求\n\n### Requirement: TASK-01\n系统必须保存新建的任务。\n\n#### Scenario: 新建任务\n- GIVEN 任务清单为空\n- WHEN 用户新建任务\n- THEN 清单显示并保存该任务\n'
        : `# Fixture ${suffix}\n项目内保存任务；未验证的结果保持未验证。\n`;
      await writeFile(path.join(root, `output/${item}-${suffix}.md`), body);
    }
    return item;
  }
  async function ui(operation) {
    const helper = fileURLToPath(new URL('../support/ui_evidence_inputs.py', import.meta.url));
    const script = `import importlib.util,json,pathlib,sys
from fundev.reviewers.ui_review_evidence import UIReviewEvidence
from fundev.workflow_guard import save_bound_preview_confirmation
p=pathlib.Path(sys.argv[1]); action=sys.argv[2]
item=json.loads((p/'.fundev/workflow-state.json').read_text())['work_item_id']
spec=importlib.util.spec_from_file_location('synthetic_ui',sys.argv[3]); helper=importlib.util.module_from_spec(spec); spec.loader.exec_module(helper)
if action=='contract':
 helper.dump(p/'output'/f'{item}-ui-contract.json',{'screen_recipes':[{'id':'home','required_states':['saved']}],'verification_handoff':{'runtime_targets':helper.synthetic_runtime_targets()}})
else:
 helper.publish_browser(UIReviewEvidence(p,item))
 save_bound_preview_confirmation(p,{'status':action,'actor':'synthetic-Core-operator'})
`;
    await run(python, ['-I', '-B', '-c', script, root, operation, helper], { cwd: root, env: process.env, windowsHide: true, timeout: 15000 });
  }
  async function inspect() {
    const state = JSON.parse(await readFile(path.join(root, '.fundev/workflow-state.json'), 'utf8'));
    const request = { op: 'inspect', project: root, session: id, mode: 'standard', item: state.work_item_id };
    const result = await run(python, ['-I', '-B', '-m', 'fundev.integrations.dsh_plugin_bridge', JSON.stringify(request)], { cwd: root, env: process.env, windowsHide: true, timeout: 15000 });
    return JSON.parse(result.stdout);
  }
  async function previewStatus(status) {
    const script = 'import sys; from pathlib import Path; from fundev.workflow_guard import save_bound_preview_confirmation; save_bound_preview_confirmation(Path(sys.argv[1]), {"status":sys.argv[2],"actor":"synthetic-Core-operator"})';
    await run(python, ['-I', '-B', '-c', script, root, status], { cwd: root, env: process.env, windowsHide: true, timeout: 15000 });
  }
  return { root, agent, host, adapter, operator, documents, ui, inspect, previewStatus };
}

test('start configuration failure reports an unverified result and cold resume stays blocked', async () => {
  const missing = path.join(base, 'not-installed-fundev-python.exe');
  await assert.rejects(readFile(missing), { code: 'ENOENT' });
  const f = await fixture({ pythonExecutable: missing });
  await writeFile(path.join(f.root, 'fundev.yaml'), 'name: fixture\nplatform: cli\nfrontend: none\nbackend: python\n');
  const before = await snapshot(f.root);
  const result = await f.host.command('开发合成任务清单');
  assert.equal(result.kind, 'error');
  assert.match(result.text, /尚未核对到启动结果/);
  assert.match(result.text, /先查看当前工作项状态，再决定是否重试/);
  assert.doesNotMatch(result.text, /已收到|已写入|一定未写入/);
  assert.equal(f.agent.messages.length, 0);
  assert.deepEqual(await snapshot(f.root), before);
  const cold = f.adapter({ pythonExecutable: python });
  await cold.hooks.get('agent/created')({ agent: f.agent, source: 'resume' });
  let continued = false;
  const step = await cold.hooks.get('agent/pre-step')({ agent: f.agent, signal: AbortSignal.timeout(15000) }, async () => { continued = true; });
  assert.equal(step.kind, 'reject');
  assert.equal(continued, false);
  assert.equal(cold.instructions(), '');
  assert.equal(f.agent.messages.length, 0);
  assert.deepEqual(await snapshot(f.root), before);
});

test('normal start success and cold resume verify the existing Core work item', async () => {
  const f = await fixture();
  await writeFile(path.join(f.root, 'fundev.yaml'), 'name: fixture\nplatform: cli\nfrontend: none\nbackend: python\n');
  const started = await f.host.command('开发合成任务清单');
  assert.equal(started.kind, 'success');
  const state = JSON.parse(await readFile(path.join(f.root, '.fundev/workflow-state.json'), 'utf8'));
  assert.equal(state.dsh_binding.session_id, f.agent.id);
  assert.ok(f.host.instructions().includes(state.work_item_id));
  assert.equal(f.agent.messages.length, 1);
  const before = await snapshot(f.root);
  const cold = f.adapter();
  assert.equal(cold.instructions(), '');
  await cold.hooks.get('agent/created')({ agent: f.agent, source: 'resume' });
  assert.ok(cold.instructions().includes(state.work_item_id));
  const status = await cold.command('');
  assert.equal(status.kind, 'success');
  assert.ok(status.text.includes(state.work_item_id));
  assert.equal(f.agent.messages.length, 1);
  assert.deepEqual(await snapshot(f.root), before);
});

test('native explicit review keeps an empty project unchanged and only permits reads', async () => {
  const f = await fixture();
  await writeFile(path.join(f.root, 'existing.md'), '# Read-only fixture');
  const before = await snapshot(f.root);
  assert.equal((await f.host.command('只读审查当前项目')).kind, 'success');
  assert.equal((await f.host.tool('read', 'existing.md')).executed, true);
  assert.equal((await f.host.tool('write', 'new.md', 'must not write')).executed, false);
  assert.deepEqual(await snapshot(f.root), before);
  assert.equal(f.agent.messages.length, 1);
  assert.match(f.agent.messages[0].content[0].text, /只读/);
  const resumed = f.adapter();
  await resumed.hooks.get('agent/created')({ agent: f.agent, source: 'resume' });
  assert.equal((await resumed.tool('write', 'new.md', 'must not write')).executed, false);
  assert.deepEqual(await snapshot(f.root), before);
});

test('native command text neither confirms nor requests document revision', async () => {
  const f = await fixture();
  await writeFile(path.join(f.root, 'fundev.yaml'), 'name: fixture\nplatform: cli\nfrontend: none\nbackend: python\n');
  assert.equal((await f.host.command('开发合成任务清单')).kind, 'success');
  await f.documents();
  const before = await snapshot(f.root);
  assert.equal((await f.host.command('确认文档 ' + '0'.repeat(64))).kind, 'error');
  assert.equal((await f.host.command('修改文档')).kind, 'error');
  assert.deepEqual(await snapshot(f.root), before);
});

for (const [commandName, input] of [
  ['fundev', '继续当前流程'],
  ['fundev-jam', '修改文档 命令备注不是返工内容'],
]) {
  test(`bound Core revision comment reaches the native followup: ${commandName}`, async () => {
    const f = await fixture({ commandName });
    await writeFile(path.join(f.root, 'fundev.yaml'), 'name: fixture\nplatform: cli\nfrontend: none\nbackend: python\n');
    assert.equal((await f.host.command('开发合成任务清单')).kind, 'success');
    await f.documents();
    const initial = f.agent.messages.length;
    assert.equal((await f.host.command('修改文档 命令备注不是返工内容')).kind, 'error');
    assert.equal(f.agent.messages.length, initial);
    await f.operator('revision_requested');
    const before = await snapshot(f.root);
    assert.equal((await f.host.command(input)).kind, 'success');
    assert.equal(f.agent.messages.length, initial + 1);
    const delivered = f.agent.messages.at(-1);
    assert.equal(delivered.role, 'user');
    assert.match(delivered.content[0].text, /补充失败路径/);
    assert.doesNotMatch(delivered.content[0].text, /命令备注不是返工内容/);
    assert.doesNotMatch(f.host.instructions(), /补充失败路径/);
    assert.deepEqual(await snapshot(f.root), before);
  });
}

test('only a current Core grant permits bounded edits; cancellation and cold recovery close it', async () => {
  const f = await fixture();
  await writeFile(path.join(f.root, 'fundev.yaml'), 'name: fixture\nplatform: cli\nfrontend: none\nbackend: python\n');
  await f.host.command('开发合成任务清单');
  const item = await f.documents();
  await f.operator('revision_requested');
  assert.equal((await f.host.command('继续当前流程')).kind, 'success');
  const stateBeforeEdits = await snapshot(path.join(f.root, '.fundev'));
  assert.equal((await f.host.tool('write', `output/${item}-prd.md`, '# Revised requirement')).executed, true);
  assert.equal((await f.host.tool('write', `output/${item}-architecture.md`, '# Revised architecture')).executed, true);
  assert.equal((await f.host.tool('write', 'source.py', 'must not write')).executed, false);
  assert.deepEqual(await snapshot(path.join(f.root, '.fundev')), stateBeforeEdits);
  f.host.hooks.get('agent/status')({ agent: f.agent, status: 'idle' });
  assert.equal((await f.host.tool('write', `output/${item}-uiux.md`, 'must wait after the turn')).executed, false);
  const resumed = f.adapter();
  await resumed.hooks.get('agent/created')({ agent: f.agent, source: 'resume' });
  assert.equal((await resumed.tool('write', `output/${item}-uiux.md`, 'not a renewed grant')).executed, false);
  await f.operator('pending_review');
  assert.equal((await f.host.tool('write', `output/${item}-uiux.md`, 'not allowed after cancellation')).executed, false);
  assert.equal((await f.host.command('继续当前流程')).kind, 'success');
  assert.equal((await f.host.tool('write', 'source.py', 'must remain blocked')).executed, false);
});

test('preview rework updates UIUX first, keeps document approval separate and returns to the preview gate', async () => {
  const f = await fixture();
  await writeFile(path.join(f.root, 'fundev.yaml'), 'name: fixture\nplatform: web\nfrontend: react\nbackend: python\n');
  await f.host.command('开发合成任务清单');
  const item = await f.documents();
  await f.ui('contract');
  await f.operator('confirmed');
  await f.host.command('继续当前流程');
  await mkdir(path.join(f.root, 'frontend'));
  assert.equal((await f.host.tool('write', 'frontend/index.html', '<title>Initial fixture</title>')).executed, true);
  await f.ui('revision_requested');
  await f.host.command('继续当前流程');
  assert.equal((await f.host.tool('write', 'frontend/index.html', 'too early')).executed, false);
  assert.equal((await f.host.tool('write', `output/${item}-uiux.md`, '# Revised UIUX')).executed, true);
  assert.equal((await f.host.tool('write', 'frontend/index.html', 'still needs document approval')).executed, false);
  await f.operator('confirmed');
  assert.equal((await f.inspect()).spec_ready, false);
  const beforeSpec = await readFile(path.join(f.root, 'frontend/index.html'), 'utf8');
  assert.equal((await f.host.tool('write', 'frontend/index.html', 'must wait for the current spec')).executed, false);
  assert.equal(await readFile(path.join(f.root, 'frontend/index.html'), 'utf8'), beforeSpec);
  await f.host.command('继续当前流程');
  assert.equal((await f.inspect()).spec_ready, true);
  const binding = JSON.parse(await readFile(path.join(f.root, '.fundev/workflow-state.json'), 'utf8')).dsh_spec_binding;
  const docs = JSON.parse(await readFile(path.join(f.root, '.fundev/review-state/document-confirmation.json'), 'utf8'));
  assert.equal(binding.docs_digest, docs.artifact_binding.digest);
  assert.equal((await f.host.tool('write', 'frontend/index.html', '<title>Revised fixture</title>')).executed, true);
  await f.ui('pending_review');
  const before = await snapshot(f.root);
  assert.equal((await f.host.tool('write', 'frontend/index.html', 'review must wait')).executed, false);
  assert.equal((await f.host.command('确认预览 ' + '0'.repeat(64))).kind, 'error');
  assert.deepEqual(await snapshot(f.root), before);
});

for (const timing of ['before-query', 'during-query']) {
  test(`normal cancellation closes the actual revision scope: ${timing}`, async () => {
    const f = await fixture();
    await writeFile(path.join(f.root, 'fundev.yaml'), 'name: fixture\nplatform: cli\nfrontend: none\nbackend: python\n');
    await f.host.command('开发合成任务清单');
    const item = await f.documents();
    await f.operator('revision_requested');
    await f.host.command('继续当前流程');
    assert.equal((await f.host.tool('write', `output/${item}-prd.md`, '# Current revision')).executed, true);
    const before = await snapshot(f.root);
    const cancellation = new AbortController();
    let timer;
    if (timing === 'before-query') cancellation.abort();
    else timer = setTimeout(() => cancellation.abort(), 10);
    assert.equal((await f.host.tool('write', `output/${item}-architecture.md`, 'cancelled', cancellation.signal)).executed, false);
    clearTimeout(timer);
    assert.equal((await f.host.tool('write', `output/${item}-architecture.md`, 'old range must be gone')).executed, false);
    assert.deepEqual(await snapshot(f.root), before);
    await f.operator('revision_requested');
    await f.host.command('继续当前流程');
    assert.equal((await f.host.tool('write', `output/${item}-architecture.md`, '# Rebound normal revision')).executed, true);
  });
}

for (const input of ['', '继续当前流程']) {
  test(`normal command cancellation revokes the cached range without a new followup: ${input || 'status'}`, async () => {
    const f = await fixture();
    await writeFile(path.join(f.root, 'fundev.yaml'), 'name: fixture\nplatform: cli\nfrontend: none\nbackend: python\n');
    await f.host.command('开发合成任务清单');
    const item = await f.documents();
    await f.operator('revision_requested');
    await f.host.command('继续当前流程');
    await f.host.tool('write', `output/${item}-prd.md`, '# Partial revision before command cancellation');
    const before = await snapshot(f.root);
    const count = f.agent.messages.length;
    const cancellation = new AbortController();
    const timer = setTimeout(() => cancellation.abort(), 10);
    try { await f.host.command(input, cancellation.signal); } catch (error) { assert.equal(error.name, 'AbortError'); }
    clearTimeout(timer);
    assert.equal(f.agent.messages.length, count);
    assert.equal((await f.host.tool('write', `output/${item}-architecture.md`, 'must not reuse command-cancelled scope')).executed, false);
    assert.deepEqual(await snapshot(f.root), before);
    await f.operator('revision_requested');
    await f.host.command('继续当前流程');
    assert.equal((await f.host.tool('write', `output/${item}-architecture.md`, '# Normal rebound revision')).executed, true);
  });
}

test('partial document revision resumes only after the existing Core entry rebinds its current version', async () => {
  const f = await fixture();
  await writeFile(path.join(f.root, 'fundev.yaml'), 'name: fixture\nplatform: cli\nfrontend: none\nbackend: python\n');
  await f.host.command('开发合成任务清单');
  const item = await f.documents();
  await f.operator('revision_requested');
  await f.host.command('继续当前流程');
  await f.host.tool('write', `output/${item}-prd.md`, '# Partial current document');
  f.host.hooks.get('agent/status')({ agent: f.agent, status: 'idle' });
  const cold = f.adapter();
  await cold.hooks.get('agent/created')({ agent: f.agent, source: 'resume' });
  assert.equal((await cold.tool('write', `output/${item}-architecture.md`, 'not rebound')).executed, false);
  await f.operator('revision_requested');
  await cold.command('继续当前流程');
  assert.equal((await cold.tool('write', `output/${item}-architecture.md`, '# Remaining approved revision')).executed, true);
  await f.operator('pending_review');
  assert.equal((await cold.tool('write', `output/${item}-uiux.md`, 'must wait again')).executed, false);
});

test('remaining preview work across idle uses current Core documents/spec and pending review without reusing the old range', async () => {
  const f = await fixture();
  await writeFile(path.join(f.root, 'fundev.yaml'), 'name: fixture\nplatform: web\nfrontend: react\nbackend: python\n');
  await f.host.command('开发合成任务清单');
  const item = await f.documents();
  await f.ui('contract');
  await f.operator('confirmed');
  await f.host.command('继续当前流程');
  await mkdir(path.join(f.root, 'frontend'));
  await f.host.tool('write', 'frontend/index.html', '<title>Initial fixture</title>');
  await f.ui('revision_requested');
  await f.host.command('继续当前流程');
  await f.host.tool('write', `output/${item}-uiux.md`, '# Finished UIUX revision');
  f.host.hooks.get('agent/status')({ agent: f.agent, status: 'idle' });
  const cold = f.adapter();
  await cold.hooks.get('agent/created')({ agent: f.agent, source: 'resume' });
  assert.equal((await cold.tool('write', 'frontend/index.html', 'not rebound')).executed, false);
  await f.operator('confirmed');
  await cold.command('继续当前流程');
  assert.equal((await f.inspect()).spec_ready, true);
  assert.equal((await cold.tool('write', 'frontend/index.html', 'old preview range is not reused')).executed, false);
  await f.previewStatus('pending_review');
  await cold.command('继续当前流程');
  assert.equal((await cold.tool('write', 'frontend/index.html', '<title>Current approved revision</title>')).executed, true);
  await f.ui('pending_review');
  assert.equal((await cold.tool('write', 'frontend/index.html', 'must wait at preview again')).executed, false);
});

test('a missing current specification never executes the remaining frontend write', async () => {
  const f = await fixture();
  await writeFile(path.join(f.root, 'fundev.yaml'), 'name: fixture\nplatform: web\nfrontend: react\nbackend: python\n');
  await f.host.command('开发合成任务清单');
  const item = await f.documents();
  await f.ui('contract');
  await f.operator('confirmed');
  await f.host.command('继续当前流程');
  await mkdir(path.join(f.root, 'frontend'));
  await f.host.tool('write', 'frontend/index.html', '<title>Initial fixture</title>');
  await f.ui('revision_requested');
  await f.host.command('继续当前流程');
  await f.host.tool('write', `output/${item}-uiux.md`, '# Current UIUX');
  await f.operator('confirmed');
  await f.host.command('继续当前流程');
  assert.equal((await f.inspect()).spec_ready, true);
  const { unlink } = await import('node:fs/promises');
  await unlink(path.join(f.root, `.fundev/changes/${item}/plan.md`));
  const current = await f.inspect();
  assert.equal(current.spec_ready, false);
  assert.equal(current.needs_spec, false);
  const before = await readFile(path.join(f.root, 'frontend/index.html'), 'utf8');
  assert.equal((await f.host.tool('write', 'frontend/index.html', 'must not execute stale specification')).executed, false);
  assert.equal(await readFile(path.join(f.root, 'frontend/index.html'), 'utf8'), before);
});
