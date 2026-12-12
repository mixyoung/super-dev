import assert from 'node:assert/strict';
import { mkdir, mkdtemp, rm, symlink, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import test, { after } from 'node:test';
import { fileURLToPath } from 'node:url';
import { apply, decodeSnapshot, inject } from '../../fundev/integrations/dsh_plugin/index.js';

// No test may select the operator's interpreter configuration.
const home = await mkdtemp(path.join(tmpdir(), 'fundev-status-'));
process.env.USERPROFILE = process.env.HOME = home;
after(async () => {
  if (path.dirname(home) === path.resolve(tmpdir()) && path.basename(home).startsWith('fundev-status-')) {
    await rm(home, { recursive: true, force: true });
  }
});

function definition(get = () => assert.fail('unbound calls must not inspect a directory'), config) {
  const registered = [];
  const commands = [];
  apply({ commands: { register: command => commands.push(command.name) },
    systemPrompt: { section() {} }, on() {}, tools: { register: item => registered.push(item) }, workingDirectory: { get } }, config);
  assert.deepEqual(commands, ['fundev', 'fundev-jam']);
  assert.deepEqual(registered.map(item => item.name), ['fundev_status']);
  return registered[0];
}

const valid = () => ({
  schema: 1, outcome: 'observed', reason: '',
  checks: { standard: 'valid', jam: 'modified', rules: 'valid' },
  workflow: { state: 'recorded', flow: 'standard', stage: 'docs_confirm', work_item: '测试-work', revision: 2, next: 'review_documents', invalid_flow: '' },
});

test('tool refuses a path argument without using the directory service', async () => {
  const result = await definition().execute({ path: 'unrelated-project' }, {});
  assert.equal(result.reason, 'arguments');
});

test('desktop status accepts only empty arguments, including the observed string envelope', async () => {
  const tool = definition();
  assert.deepEqual(tool.parameters, {
    type: 'object', properties: {}, required: [], additionalProperties: false,
  });
  const expected = await tool.execute({}, {});
  assert.equal(expected.reason, 'workspace');
  for (const parameters of ['{}', ' { \t\r\n } ']) {
    assert.deepEqual(await tool.execute(Object.freeze({ parameters }), {}), expected);
    const signal = AbortSignal.abort();
    assert.equal((await tool.execute({ parameters }, { signal })).reason, 'cancelled');
  }
});

test('status rejects nonempty or malformed input before workspace lookup', async () => {
  let lookups = 0;
  const tool = definition(() => { lookups++; });
  const execution = { agent: { session: { header: { cwd: home } } } };
  for (const args of [
    null, [], '{}', { parameters: '{}', path: 'elsewhere' }, { other: '{}' },
    ...[null, {}, [], 1, '', '{', '[]', 'null', 'true', '"{}"', '{ } extra',
      '{"path":"elsewhere"}', '{"command":"status"}', '{"parameters":"{}"}',
    ].map(parameters => ({ parameters })),
  ]) {
    assert.equal((await tool.execute(args, execution)).reason, 'arguments', JSON.stringify(args));
  }
  assert.equal(lookups, 0);
});

test('tool requires an explicit project bound to an existing agent session', async () => {
  const tool = definition();
  assert.equal((await tool.execute({}, {})).reason, 'workspace');
  assert.equal((await tool.execute({}, { agent: { session: { header: {} } } })).reason, 'workspace');
  const controller = new AbortController();
  controller.abort();
  assert.equal((await tool.execute({}, { signal: controller.signal })).reason, 'cancelled');
});

test('an enabled bundle with no trusted Python configuration does not search for one', async () => {
  const root = fileURLToPath(new URL('..', import.meta.url));
  const tool = definition(() => root);
  const result = await tool.execute({}, { agent: { session: { header: { cwd: root } } } });
  assert.equal(result.reason, 'bridge_unavailable');
  const wrapped = await tool.execute({ parameters: '{}' }, { agent: { session: { header: { cwd: root } } } });
  assert.deepEqual(wrapped, result);
  const output = tool.output.render({}, wrapped)[0].text;
  assert.match(output, /BLOCKED/);
  assert.match(output, /fundev install --host deepseek-harness --with-dsh-plugin/);
});

test('only approved fields are visible in canonical value and rendered text', () => {
  const input = valid();
  input.raw_credential = 'OWNED_NOT_FOR_OUTPUT';
  input.workflow.assistant_prompt = 'OWNED_NOT_FOR_OUTPUT';
  input.checks.unrelated_file = 'OWNED_NOT_FOR_OUTPUT';
  const clean = decodeSnapshot(JSON.stringify(input));
  assert.deepEqual(clean, valid());
  const output = definition().output.render({}, clean).map(x => x.text).join('\n');
  assert.match(output, /文档确认/);
  assert.match(output, /\/fundev-jam：内容不符（FAIL）/);
  assert.match(output, /不代表规则已进入会话/);
  assert.doesNotMatch(output, /OWNED_NOT_FOR_OUTPUT/);
});

test('an unsupported flow is rejected without rendering a work item', () => {
  const input = valid();
  input.workflow.flow = 'unknown-variant';
  input.workflow.stage = 'build_fullstack';
  input.workflow.next = 'continue_existing';
  const invalid = { state: 'invalid', flow: '', stage: '', work_item: '', revision: 0, next: '', invalid_flow: input.workflow.flow };
  const clean = decodeSnapshot(JSON.stringify(input));
  assert.deepEqual(clean.workflow, invalid);
  const coreRejection = decodeSnapshot(JSON.stringify({ ...input, workflow: invalid }));
  assert.deepEqual(clean, coreRejection);
  const output = definition().output.render({}, clean).map(x => x.text).join('\n');
  assert.match(output, /不支持的 flow_variant 值/);
  assert.doesNotMatch(output, /工作项：|全栈实现|继续当前流程/);
});

test('JAM flow renders its full-stack stage', () => {
  const input = valid();
  Object.assign(input.workflow, { flow: 'jam', stage: 'build_fullstack', next: 'continue_existing' });
  const output = definition().output.render({}, decodeSnapshot(JSON.stringify(input))).map(x => x.text).join('\n');
  assert.match(output, /工作项：测试-work｜冲刺模式｜全栈实现/);
});

test('unknown, invalid or inconsistent Core data is refused', () => {
  for (const mutation of [
    x => x.schema = 7,
    x => x.workflow.work_item = '../../not-a-work-item',
    x => x.workflow.stage = 'start_shell',
    x => x.workflow.next = ['/approve'],
    x => x.workflow.invalid_flow = 'not-allowed-on-recorded-state',
    x => x.workflow.state = 'invalid',
    x => x.checks.jam = ['valid'],
  ]) {
    const input = valid();
    mutation(input);
    assert.throws(() => decodeSnapshot(JSON.stringify(input)));
  }
});

test('the plugin injects both services and selects row settings before user settings', async () => {
  assert.ok(inject.includes('commands') && inject.includes('tools'));
  const root = path.join(home, 'project');
  await mkdir(root);
  await mkdir(path.join(home, '.fundev'));
  const settings = path.join(home, '.fundev', 'dsh.json');
  const execution = { agent: { session: { header: { cwd: root } } } };
  const query = config => definition(() => root, config).execute({}, execution);
  await writeFile(settings, '{');
  assert.equal((await query()).reason, 'bridge_unavailable');
  // Node is a real executable but cannot run the Python module.
  await writeFile(settings, JSON.stringify({ pythonExecutable: process.execPath }));
  assert.equal((await query()).reason, 'bridge_failed');
  assert.equal((await query({ pythonExecutable: './bad' })).reason, 'bridge_unavailable');
  await writeFile(settings, '{}');
  assert.equal((await query({ pythonExecutable: process.execPath })).reason, 'bridge_failed');
});

test('a POSIX venv link must resolve outside the project', { skip: process.platform === 'win32' }, async () => {
  const root = path.join(home, 'workspace');
  await mkdir(root);
  const external = path.join(home, 'external');
  const internal = path.join(home, 'internal');
  await symlink(process.execPath, external);
  await writeFile(path.join(root, 'python'), 'not an interpreter');
  await symlink(path.join(root, 'python'), internal);
  const execution = { agent: { session: { header: { cwd: root } } } };
  const query = pythonExecutable => definition(() => root, { pythonExecutable }).execute({}, execution);
  assert.equal((await query(internal)).reason, 'bridge_unavailable');
  assert.equal((await query(external)).reason, 'bridge_failed');
});
