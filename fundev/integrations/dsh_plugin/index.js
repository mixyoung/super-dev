import { execFile } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { lstat, readFile, realpath, stat } from 'node:fs/promises';
import { homedir } from 'node:os';
import path from 'node:path';
import { promisify } from 'node:util';

export const inject = ['commands', 'tools', 'workingDirectory', 'systemPrompt', 'agents'];
const run = promisify(execFile);
const PROTOCOL = 'dsh-v1';
const HOST_CONTRACT = 'core-scopes-document-spec-v1';
const MODULE = 'fundev.integrations.dsh_plugin_bridge';
const OWNER = 'Fundev 已绑定 DSH 工作项 ';
const READ_ONLY = 'Fundev 本轮只读';
const START_UNCERTAIN = '尚未核对到启动结果。请先查看当前工作项状态，再决定是否重试。';
const MODES = { 'fundev': 'standard', 'fundev-jam': 'jam' };
const ITEM = /^dsh-[0-9a-f]{20}$/;
const SESSION = /^[A-Za-z0-9_.:-]{1,128}$/;
const DIGEST = /^(?:sha256:)?[0-9a-f]{64}$/;
const CONTINUE = new Set(['继续', '继续当前流程']);
const LABELS = {
  baseline: '基线核对', research: '调研', docs: '三份核心文档', docs_confirm: '文档确认',
  spec: '执行规格', frontend: '前端', preview_confirm: '预览确认', backend: '后端与测试',
  build_fullstack: '全栈实现', polish: '收尾优化', quality: '质量检查', delivery: '交付',
};
const PROTECTED_NAMES = new Set(['.fundev', '.dsh', '.agents', '.claude', '.codex', '.git',
  'fundev.yaml', 'agents.md', 'agents.local.md', 'claude.md', 'claude.local.md']);
const WINDOWS_DEVICES = /^(?:con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³])(?:\.|$)/i;
const deny = () => ({ kind: 'deny', reason: 'Fundev 门禁未允许这个工具调用。' });
const error = text => ({ kind: 'error', text: `受阻（BLOCKED）：${text}` });
const success = text => ({ kind: 'success', text });

function localAbsolute(value) {
  return typeof value === 'string' && !value.includes('\0') && path.isAbsolute(value)
    && !value.split(process.platform === 'win32' ? /[\\/]/ : '/').includes('..')
    && (process.platform !== 'win32' || /^[A-Za-z]:[\\/]/.test(value));
}

function inside(root, target) {
  const rel = path.relative(root, target);
  return rel !== '..' && !rel.startsWith(`..${path.sep}`) && !path.isAbsolute(rel);
}

async function plain(value) {
  if (!localAbsolute(value)) return null;
  const resolved = await realpath(value);
  return path.relative(resolved, value) === '' ? resolved : null;
}

// The status tool observes the project without binding its session. Only
// known read operations can run in an enrolled project before a Core grant.
const UNBOUND_READS = new Set(['fundev_status', 'read', 'read_image', 'glob', 'grep', 'skill']);

async function projectText(root, relative) {
  const file = path.join(root, relative);
  try {
    const info = await lstat(file);
    if (!info.isFile() || info.size > 1024 * 1024 || !(await plain(file))) return '';
    return (await readFile(file, 'utf8')).replace(/\r\n/g, '\n');
  } catch {
    return '';
  }
}

async function projectRecord(root, relative) {
  const text = await projectText(root, relative);
  if (!text) return null;
  try { return JSON.parse(text); } catch { return null; }
}

async function enrolledProject(agent) {
  const cwd = agent?.session?.header?.cwd;
  if (!localAbsolute(cwd)) return false;
  const root = await realpath(cwd);
  if (root === path.parse(root).root) return false;

  // Check the session root on every attempt, including after install or uninstall.
  const receipt = await projectRecord(root, '.fundev/install-manifest.json');
  if (receipt?.targets?.['deepseek-harness']?.scopes?.project === true) return true;
  const workflow = await projectRecord(root, '.fundev/workflow-state.json');
  if (workflow?.dsh_binding?.protocol === PROTOCOL) return true;
  const rules = await projectText(root, 'AGENTS.local.md');
  if (/^<!-- BEGIN FUNDEV DSH -->$[\s\S]*^<!-- END FUNDEV DSH -->$/m.test(rules)) return true;
  for (const name of Object.keys(MODES)) {
    const skill = await projectText(root, '.dsh/skills/' + name + '/SKILL.md');
    if (skill.includes('\n# ' + name + ' for DeepSeek Harness 桌面版')
        && skill.includes('\nname: ' + name + '\n')) return true;
  }
  return false;
}

async function workspace(ctx, agent) {
  const header = agent?.session?.header;
  if (!SESSION.test(String(agent?.id ?? '')) || header?.id !== agent.id || !localAbsolute(header.cwd)) return null;
  const root = await plain(header.cwd);
  if (!root || root === path.parse(root).root || !(await stat(root)).isDirectory()) return null;
  const cwd = ctx.workingDirectory.get(agent.session);
  if (!localAbsolute(cwd) || !inside(root, cwd)) return null;
  const current = await plain(cwd);
  return current && inside(root, current) && (await stat(current)).isDirectory() ? root : null;
}

async function fileWithin(project, cwd, value, { writing = false } = {}) {
  if (typeof value !== 'string' || !value || value.includes('\0') || value.split(/[\\/]/).includes('..')) return null;
  if (!localAbsolute(cwd) || !inside(project, cwd)) return null;
  const absolute = path.isAbsolute(value) ? value : path.join(cwd, value);
  if (!localAbsolute(absolute)) return null;
  const target = path.resolve(absolute);
  if (!inside(project, target)) return null;
  const relative = path.relative(project, target);
  if (!relative) return null;
  let cursor = project;
  for (const part of relative.split(path.sep)) {
    if (process.platform === 'win32' && (/[<>:"|?*]/.test(part) || /[. ]$/.test(part) || WINDOWS_DEVICES.test(part))) return null;
    cursor = path.join(cursor, part);
    try {
      const info = await lstat(cursor);
      if (info.isSymbolicLink() || path.relative(await realpath(cursor), cursor) !== '') return null;
      if (cursor === target && (!info.isFile() || (writing && info.nlink !== 1))) return null;
    }
    catch (err) { if (err?.code !== 'ENOENT') return null; }
  }
  return relative.split(path.sep).join('/');
}

function commandKind(raw) {
  if (!raw) return 'status';
  if (/^(?:只读(?:解释|分析|审查|评审)?|read[ -]?only\b)/i.test(raw)) return 'review';
  if (CONTINUE.has(raw)) return 'continue';
  if (/^确认(?:基线|文档|预览)(?:\s|$)/.test(raw)) return 'confirm';
  if (/^(?:修改|补充|返工|拒绝)(?:文档|预览|当前)/.test(raw)) return 'revise';
  return 'start';
}

function activationFromHistory(session) {
  // Use the public command lifecycle. Experimental plugin records are not
  // available to outside plugins in this DSH version.
  const starts = new Map();
  let bound;
  let uncertain;
  for (const event of session.snapshotEvents()) {
    const data = event.data;
    if (event.type === 'command/run' && data?.source?.kind === 'user' && Object.hasOwn(MODES, data.name)) {
      const args = typeof data.args === 'string' ? data.args.trim() : '';
      starts.set(data.commandId, { mode: MODES[data.name], starting: commandKind(args) === 'start' });
    } else if (event.type === 'command/done') {
      const command = starts.get(data?.commandId);
      if (!command) continue;
      starts.delete(data.commandId);
      if (data.kind === 'success' && typeof data.text === 'string' && data.text.startsWith(OWNER)) {
        const item = data.text.slice(OWNER.length).split(/[。\s]/, 1)[0];
        if (ITEM.test(item)) bound = { mode: command.mode, item, readOnly: false };
      } else if (data.kind === 'success' && typeof data.text === 'string' && data.text.startsWith(READ_ONLY)) {
        bound = { ...bound, mode: command.mode, readOnly: true };
      } else if (command.starting && data.kind === 'error'
          && data.text === `受阻（BLOCKED）：${START_UNCERTAIN}`) {
        uncertain = { mode: command.mode, item: '' };
      }
    }
  }
  const pending = [...starts.values()].reverse().find(command => command.starting);
  return bound ?? (pending && { mode: pending.mode, item: '' }) ?? uncertain;
}

function message(text) {
  // Public rc.3 UserMessage shape. A user message is never a Core approval.
  return Object.freeze({ id: randomUUID(), role: 'user', source: Object.freeze({ kind: 'user' }),
    content: Object.freeze([Object.freeze({ type: 'text', text })]) });
}


async function pythonFor(config, root) {
  try {
    let candidate = config.pythonExecutable;
    if (candidate == null || candidate === '') {
      const file = path.join(homedir(), '.fundev', 'dsh.json');
      if (inside(root, file) || !(await plain(file)) || !(await stat(file)).isFile()) throw new Error();
      candidate = JSON.parse(await readFile(file, 'utf8')).pythonExecutable;
    }
    if (!localAbsolute(candidate) || inside(root, candidate)) throw new Error();
    // POSIX virtual environments often link bin/python to the base interpreter.
    // Invoke the venv path so Python can still locate its installed packages.
    const resolved = await realpath(candidate);
    if (inside(root, resolved) || !(await stat(resolved)).isFile()) throw new Error();
    if (process.platform === 'win32') {
      if (path.extname(candidate).toLowerCase() !== '.exe' || !(await plain(candidate))) throw new Error();
    } else if (!(await plain(path.dirname(candidate)))) throw new Error();
    return candidate;
  } catch { /* Missing or invalid settings leave the command blocked. */ }
  const failure = new Error('请在插件行或 ~/.fundev/dsh.json 配置项目外的 Fundev Python 绝对路径。');
  failure.configuration = true;
  throw failure;
}

const SNAPSHOT_MODULE = 'fundev.integrations.dsh_plugin_snapshot';
const FLOW_VARIANTS = ['standard', 'jam'];
const FLOW_TOKEN = /^[a-zA-Z0-9_. -]{1,64}$/;
const NAMES = ['standard', 'jam', 'rules'];
const CHECKS = {
  valid: '通过（PASS）', missing: '缺失（FAIL）', modified: '内容不符（FAIL）',
  unreadable: '无法安全读取（BLOCKED）', unchecked: '未检查',
};
const REASONS = {
  workspace: '没有已绑定的本地项目，或当前目录不在该项目内。',
  not_setup: '当前项目未发现可核对的 Fundev 接入或任务记录。',
  bridge_unavailable: '尚未配置项目之外的可信 Fundev Python，或该解释器不可用。'
    + '请检查插件行 pythonExecutable 或 ~/.fundev/dsh.json。'
    + '如需重建用户配置，请在项目目录运行 fundev install --host deepseek-harness --with-dsh-plugin。',
  bridge_failed: '只读查询失败或超时；请核对同版 Fundev 核心。',
  cancelled: '本次查询已取消。',
  arguments: '这个工具不接受路径、命令或其他参数。',
};
const STAGES = {
  baseline: '基线核对', research: '调研', docs: '三份核心文档', docs_confirm: '文档确认',
  spec: '执行规格', frontend: '前端', preview_confirm: '预览确认', backend: '后端与测试',
  quality: '质量检查', delivery: '交付', build_fullstack: '全栈实现', polish: '收尾优化',
};
const HINTS = {
  review_documents: '请先核对当前任务的三份核心文档，确认由你本人作出。',
  review_preview: '请先核对当前任务的预览，确认由你本人作出。',
  continue_existing: '如需续跑，请在原会话说「继续当前流程」，由现有核心重新判定。',
};
const TEXT = { type: 'string' };
const CLOSED = properties => ({ type: 'object', properties, required: Object.keys(properties), additionalProperties: false });
const SCHEMA = CLOSED({
  schema: { type: 'integer' }, outcome: TEXT, reason: TEXT,
  checks: CLOSED({ standard: TEXT, jam: TEXT, rules: TEXT }),
  workflow: CLOSED({ state: TEXT, flow: TEXT, stage: TEXT, work_item: TEXT, revision: { type: 'integer' }, next: TEXT, invalid_flow: TEXT }),
});

function denied(reason) {
  return {
    schema: 1, outcome: 'blocked', reason,
    checks: { standard: 'unchecked', jam: 'unchecked', rules: 'unchecked' },
    workflow: { state: 'unchecked', flow: '', stage: '', work_item: '', revision: 0, next: '', invalid_flow: '' },
  };
}

function object(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

async function toolWorkspace(ctx, execution) {
  const session = execution?.agent?.session;
  const original = session?.header?.cwd;
  if (!localAbsolute(original)) return null;
  const root = await plain(original);
  if (!root || root === path.parse(root).root || !(await stat(root)).isDirectory()) return null;
  // Unlike ensure(), get() only observes the directory projection. The explicit
  // header above prevents the service's default directory from granting access.
  const current = ctx.workingDirectory.get(session);
  if (!localAbsolute(current) || !inside(root, current)) return null;
  const resolved = await plain(current);
  return resolved && inside(root, resolved) && (await stat(resolved)).isDirectory() ? root : null;
}

function namedOption(options, value) {
  return typeof value === 'string' && Object.hasOwn(options, value);
}

export function decodeSnapshot(text) {
  const value = JSON.parse(text);
  if (!object(value) || value.schema !== 1 || !object(value.checks) || !object(value.workflow)) {
    throw new Error('unsupported snapshot');
  }
  const { checks } = value;
  let { workflow } = value;
  // Refuse unsupported modes without forwarding any task data.
  if (value.outcome === 'observed' && typeof workflow.flow === 'string'
      && workflow.flow !== '' && !FLOW_VARIANTS.includes(workflow.flow)) {
    workflow = {
      state: 'invalid', flow: '', stage: '', work_item: '', revision: 0, next: '',
      invalid_flow: FLOW_TOKEN.test(workflow.flow) ? workflow.flow : '<invalid>',
    };
  }
  const invalidFlow = value.outcome === 'observed' && workflow.state === 'invalid'
    && typeof workflow.invalid_flow === 'string'
    && (workflow.invalid_flow === '<invalid>' || FLOW_TOKEN.test(workflow.invalid_flow));
  if (!['observed', 'blocked'].includes(value.outcome)
      || (value.outcome === 'observed' ? value.reason !== '' : !['workspace', 'not_setup'].includes(value.reason))
      || NAMES.some(name => !namedOption(CHECKS, checks[name]))
      || !['recorded', 'not_started', 'invalid', 'unchecked'].includes(workflow.state)
      || !(workflow.flow === '' || FLOW_VARIANTS.includes(workflow.flow))
      || !(workflow.stage === '' || namedOption(STAGES, workflow.stage))
      || !(workflow.next === '' || namedOption(HINTS, workflow.next))
      || !(workflow.invalid_flow === '' || invalidFlow)
      || typeof workflow.work_item !== 'string'
      || !/^(?:[\p{L}\p{N}](?:[\p{L}\p{N}_.-]{0,126}[\p{L}\p{N}])?)?$/u.test(workflow.work_item)
      || !Number.isSafeInteger(workflow.revision) || workflow.revision < 0) {
    throw new Error('invalid snapshot values');
  }
  const recorded = workflow.state === 'recorded';
  if (recorded ? (!workflow.flow || !workflow.stage || !workflow.work_item || !workflow.revision)
    : (workflow.flow || workflow.stage || workflow.work_item || workflow.revision || workflow.next)) {
    throw new Error('inconsistent workflow snapshot');
  }
  // Never expose arbitrary data from a subprocess, even if the Core changes.
  return {
    schema: 1, outcome: value.outcome, reason: value.reason,
    checks: Object.fromEntries(NAMES.map(name => [name, checks[name]])),
    workflow: {
      state: workflow.state, flow: workflow.flow, stage: workflow.stage,
      work_item: workflow.work_item, revision: workflow.revision, next: workflow.next,
      invalid_flow: workflow.invalid_flow,
    },
  };
}

function render(value) {
  const lines = ['Fundev 项目检查（只读）'];
  if (value.outcome === 'blocked') lines.push(`受阻（BLOCKED）：${REASONS[value.reason]}`);
  if (NAMES.some(name => value.checks[name] !== 'unchecked')) {
    lines.push(`标准入口 /fundev：${CHECKS[value.checks.standard]}`,
      `冲刺入口 /fundev-jam：${CHECKS[value.checks.jam]}`,
      `DSH 项目规则：${CHECKS[value.checks.rules]}`);
  }
  const task = value.workflow;
  if (task.state === 'recorded') {
    lines.push(`工作项：${task.work_item}｜${task.flow === 'jam' ? '冲刺模式' : '标准'}｜${STAGES[task.stage]}`);
    if (task.next) lines.push(HINTS[task.next]);
  } else if (task.state === 'not_started') {
    lines.push('当前项目没有已记录的工作项。');
  } else if (task.state === 'invalid') {
    lines.push(task.invalid_flow
      ? `受阻（BLOCKED）：不支持的 flow_variant 值：${JSON.stringify(task.invalid_flow)}；允许值：{${FLOW_VARIANTS.join(', ')}}。`
      : '当前任务状态不可核验（BLOCKED）。没有使用历史快照或替你继续。');
  }
  lines.push('只检查项目文件和已落盘任务；不代表规则已进入会话、技能来源已受保护或桌面流程已验收。');
  return [{ type: 'text', text: lines.join('\n') }];
}

function workerEnvironment() {
  const keys = new Set(['SYSTEMROOT', 'WINDIR', 'SYSTEMDRIVE']);
  return Object.fromEntries(Object.entries(process.env).filter(([key]) => keys.has(key.toUpperCase())));
}

function emptyStatusInput(args) {
  if (!object(args)) return false;
  const keys = Object.keys(args);
  if (!keys.length) return true;
  // DSH desktop may represent an empty call as { parameters: '{}' }.
  return keys.length === 1 && keys[0] === 'parameters' && typeof args.parameters === 'string'
    && /^[ \t\r\n]*\{[ \t\r\n]*\}[ \t\r\n]*$/.test(args.parameters);
}

function registerStatus(ctx, config) {
  ctx.tools.register({
    name: 'fundev_status',
    description: '只读查询当前项目的 Fundev 双入口接入、已记录任务和确认等待状态；不推进或确认流程。',
    parameters: CLOSED({}),
    output: { schema: SCHEMA, render: (_args, value) => render(value) },
    timeoutMs: 7500,
    async execute(args, execution) {
      if (!emptyStatusInput(args)) return denied('arguments');
      if (execution?.signal?.aborted) return denied('cancelled');
      let project;
      try { project = await toolWorkspace(ctx, execution); } catch { return denied('workspace'); }
      if (!project) return denied('workspace');
      let python;
      try {
        python = await pythonFor(config, project);
      } catch { return denied('bridge_unavailable'); }
      if (execution?.signal?.aborted) return denied('cancelled');
      try {
        const { stdout, stderr } = await run(python, ['-I', '-B', '-m', SNAPSHOT_MODULE, project], {
          cwd: path.dirname(python), env: workerEnvironment(), shell: false, windowsHide: true,
          timeout: 6500, maxBuffer: 32768, encoding: 'utf8', signal: execution?.signal,
        });
        if (execution?.signal?.aborted) return denied('cancelled');
        if (stderr.trim()) return denied('bridge_failed');
        return decodeSnapshot(stdout);
      } catch {
        return denied(execution?.signal?.aborted ? 'cancelled' : 'bridge_failed');
      }
    },
  });
}

export function apply(ctx, config = {}) {
  const sessions = new Map();
  const activating = new Set();
  if (config.allowImplementationTerminal === true) throw new Error('当前插件没有经验证的独立终端授权入口。');
  registerStatus(ctx, config);
  const delegated = agent => Boolean(agent?.session?.header?.parentSession);
  function scope(agent, seen = new Set()) {
    if (!agent?.session || seen.has(agent.id)) return null;
    seen.add(agent.id);
    const cached = sessions.get(agent.id);
    const history = activationFromHistory(agent.session);
    if (cached || history) return { ...history, ...cached, child: delegated(agent) };
    if (delegated(agent)) {
      const parent = ctx.agents.get(agent.session.header.parentSession);
      if (scope(parent, seen)) return { child: true };
    }
    return null;
  }

  async function core(op, root, agent, mode, item = '', digest = '', signal) {
    const python = await pythonFor(config, root);
    if (signal?.aborted) throw new Error('操作已取消。');
    const envKeys = new Set(['SYSTEMROOT', 'WINDIR', 'SYSTEMDRIVE', 'PATH', 'HOME', 'USERPROFILE', 'HOMEDRIVE', 'HOMEPATH', 'XDG_CONFIG_HOME']);
    const env = Object.fromEntries(Object.entries(process.env).filter(([key]) => envKeys.has(key.toUpperCase())));
    // Fixed read-only Git identity is captured before Core installs its no-subprocess hook.
    env.GIT_OPTIONAL_LOCKS = '0';
    const arg = JSON.stringify({ op, project: root, session: String(agent.id), mode, item, digest });
    const { stdout, stderr } = await run(python, ['-I', '-B', '-m', MODULE, arg], {
      cwd: path.dirname(python), env, shell: false, windowsHide: true, timeout: 8500,
      maxBuffer: 512 * 1024, encoding: 'utf8', signal,
    });
    if (stderr.trim()) throw new Error('Core 查询未完成。');
    const reply = JSON.parse(stdout);
    if (reply.protocol === PROTOCOL && reply.ok === false && reply.binding === 'unowned') {
      const failure = new Error('该会话没有接管 Core 工作项。');
      failure.bindingUnowned = true;
      throw failure;
    }
    if (reply.protocol === PROTOCOL && reply.ok === false && reply.code === 'retired_flow_variant') {
      const value = typeof reply.invalid_flow === 'string' && /^[a-zA-Z0-9_. -]{1,64}$/.test(reply.invalid_flow)
        ? reply.invalid_flow : '<invalid>';
      const failure = new Error(`不支持的 flow_variant 值：${JSON.stringify(value)}；允许值：{standard, jam}。`);
      failure.invalidFlow = true;
      throw failure;
    }
    if (reply.protocol !== PROTOCOL || reply.host_contract !== HOST_CONTRACT || reply.ok !== true) throw new Error('Core 能力、会话或产物版本不匹配。');
    const readOnly = reply.policy === 'read_only';
    if (reply.mode !== mode || (readOnly ? reply.item !== '' : !ITEM.test(reply.item)) || (!readOnly && item && reply.item !== item)
        || !['draft', 'wait', 'frontend', 'implement', 'read_only'].includes(reply.policy) || typeof reply.stage !== 'string'
        || !Array.isArray(reply.artifacts) || reply.artifacts.length > 16
        || reply.artifacts.some(name => typeof name !== 'string' || !name.startsWith(`output/${reply.item}-`))
        || ![reply.baseline_digest, reply.docs_digest, reply.preview_digest].every(value => value === '' || (typeof value === 'string' && DIGEST.test(value)))) {
      throw new Error('Core 返回的绑定或门禁信息无效。');
    }
    if (reply.revision != null) {
      const revision = reply.revision;
      const suffixes = revision.gate === 'docs'
        ? ['prd.md', 'architecture.md', 'uiux.md', 'ui-contract.json'] : ['uiux.md', 'ui-contract.json'];
      if (!['docs', 'preview'].includes(revision.gate) || !DIGEST.test(revision.token)
          || typeof revision.ready !== 'boolean' || typeof revision.docs_confirmed !== 'boolean'
          || !DIGEST.test(revision.uiux_digest) || !Array.isArray(revision.artifacts)
          || revision.artifacts.length > 4
          || revision.artifacts.some(file => !suffixes.some(suffix => file === `output/${reply.item}-${suffix}`))) {
        throw new Error('Core 的返工范围不可验证。');
      }
    }
    if (reply.needs_spec !== undefined && typeof reply.needs_spec !== 'boolean') throw new Error('Core 的 Spec 绑定状态无效。');
    if (typeof reply.spec_ready !== 'boolean') throw new Error('Core 未正向核对当前规格。');
    return reply;
  }

  function cache(agent, root, reply) {
    if (typeof reply.instructions !== 'string' || !reply.instructions.trim()) throw new Error('当前任务的流程正文未加载。');
    const previous = sessions.get(agent.id);
    sessions.set(agent.id, { item: reply.item || previous?.item || '', mode: reply.mode, root,
      instructions: reply.instructions, readOnly: reply.policy === 'read_only',
      revision: reply.policy === 'read_only' ? undefined : previous?.revision });
  }

  function revisionScope(agent, reply, open = false) {
    const binding = sessions.get(agent.id);
    if (!binding) return reply;
    if (reply.needs_spec) return { ...reply, policy: 'wait', artifacts: [] };
    const current = reply.revision;
    if (!current) { delete binding.revision; return reply; }
    if (open && current.ready && binding.revision?.token !== current.token) {
      // Cache only a Core grant checked against the exact version at entry.
      // It is revoked by any changed/removed Core request, and is never restored
      // from session text after partial edits or a process restart.
      binding.revision = { token: current.token, gate: current.gate, uiux: current.uiux_digest };
    }
    const grant = binding.revision;
    if (!grant || grant.token !== current.token || grant.gate !== current.gate) {
      delete binding.revision;
      return { ...reply, policy: 'wait', artifacts: [] };
    }
    if (current.gate === 'preview' && current.docs_confirmed && current.uiux_digest !== grant.uiux) {
      if (reply.spec_ready !== true) return { ...reply, policy: 'wait', artifacts: [] };
      return { ...reply, policy: 'frontend', artifacts: [] };
    }
    return { ...reply, policy: 'draft', artifacts: current.artifacts };
  }

  function describe(reply) {
    if (reply.policy === 'read_only') return `${READ_ONLY}。不创建任务、不改文件或流程状态。`;
    const stage = Object.hasOwn(LABELS, reply.stage) ? LABELS[reply.stage] : '待核对阶段';
    const command = reply.mode === 'jam' ? '/fundev-jam' : '/fundev';
    const headline = `当前任务 ${reply.item}：${stage}`;
    if (reply.stage === 'baseline' && reply.baseline_digest) {
      return `${headline}。基线摘要 ${reply.baseline_digest}；请通过既有 Core 操作者入口处理，原生命令不写批准。`;
    }
    if (reply.stage === 'docs_confirm' && reply.docs_digest) {
      return `${headline}。文档摘要 ${reply.docs_digest}；请通过既有 Core 操作者入口处理，原生命令不写批准。`;
    }
    if (reply.stage === 'preview_confirm' && reply.preview_digest) {
      return `${headline}。预览摘要 ${reply.preview_digest}；请通过既有 Core 操作者入口处理，原生命令不写批准。`;
    }
    if (reply.policy === 'wait' && reply.stage !== 'spec') return `${headline}。当前没有可放行的执行范围。`;
    return `${headline}。如需推进，请使用 ${command} 继续当前流程。`;
  }

  ctx.systemPrompt.section({ name: 'fundev:dsh', order: 120, interpolate: false,
    text: context => sessions.get(context.agent?.id)?.instructions ?? '' });
  ctx.on('agent/disposed', ({ agent }) => { sessions.delete(agent.id); });
  function closeRevision(agent) {
    const binding = sessions.get(agent.id);
    if (binding) delete binding.revision;
  }
  ctx.on('agent/status', ({ agent, status }) => {
    if (status === 'idle') closeRevision(agent);
  });
  ctx.on('agent/created', async ({ agent, source }) => {
    if (source !== 'resume') return;
    const binding = scope(agent);
    if (!binding?.mode || binding.child) return;
    try {
      const root = await workspace(ctx, agent);
      if (root) cache(agent, root, await core(binding.readOnly ? 'review' : 'instructions', root, agent, binding.mode, binding.readOnly ? '' : binding.item ?? ''));
    } catch { /* The persisted command identity keeps this session fail-closed. */ }
  });

  async function gated(agent, binding, signal) {
    if (binding.child || (!binding.item && !binding.readOnly) || !binding.instructions) return null;
    if (signal?.aborted) { closeRevision(agent); return null; }
    try {
      const root = await workspace(ctx, agent);
      if (!root || root !== binding.root) return null;
      const reply = await core(binding.readOnly ? 'review' : 'inspect', root, agent, binding.mode, binding.readOnly ? '' : binding.item, '', signal);
      return binding.readOnly ? reply : revisionScope(agent, reply);
    } catch { if (signal?.aborted) closeRevision(agent); return null; }
  }

  ctx.on('agent/pre-step', async ({ agent, signal }, next) => {
    const binding = scope(agent);
    if (!binding) return next();
    const reply = await gated(agent, binding, signal);
    return reply && reply.policy !== 'wait' ? next() : { kind: 'reject' };
  });

  ctx.on('tools/pre-execute', async (exec, next) => {
    const binding = exec.agent && scope(exec.agent);
    if (!binding) {
      if (UNBOUND_READS.has(exec.name)) return next();
      try {
        if (!await enrolledProject(exec.agent)) return next();
      } catch {
        return deny();
      }
      return {
        kind: 'deny',
        reason: '当前项目已接入 Fundev，此会话未绑定工作项，不能写入。请先使用 /fundev 或 /fundev-jam 绑定工作项。',
      };
    }
    if (exec.name === 'fundev_status' && !binding.child) return next();
    const reply = await gated(exec.agent, binding, exec.signal);
    if (!reply) return deny();
    const cwd = ctx.workingDirectory.get(exec.agent.session);
    if (['read', 'read_image'].includes(exec.name)) return await fileWithin(binding.root, cwd, exec.arguments?.file_path) ? next() : deny();
    if (reply.policy === 'read_only') return deny();
    if (reply.policy === 'wait') return deny();
    if (exec.name === 'skill') {
      const name = exec.arguments?.name;
      return typeof name === 'string' && !Object.hasOwn(MODES, name.toLowerCase()) ? next() : deny();
    }
    if (['write', 'edit'].includes(exec.name)) {
      const target = await fileWithin(binding.root, cwd, exec.arguments?.file_path, { writing: true });
      if (!target) return deny();
      if (reply.policy === 'draft') return reply.artifacts.includes(target) ? next() : deny();
      const targetKey = target.toLowerCase();
      if (targetKey.split('/').some(part => PROTECTED_NAMES.has(part))) return deny();
      if (reply.policy === 'frontend') {
        const inFrontend = targetKey.startsWith('frontend/') || targetKey.startsWith('output/frontend/');
        const sourceFile = /\.(?:html|css|scss|js|mjs|jsx|ts|tsx|vue|svelte|json|svg|md)$/.test(targetKey);
        return inFrontend && sourceFile && !targetKey.split('/').some(part => part.startsWith('.')) ? next() : deny();
      }
      if (targetKey.startsWith('output/') && !targetKey.startsWith('output/frontend/')) return deny();
      return next();
    }
    // No unscoped Shell, PTC, new child or unverified executor in a managed session.
    return deny();
  });

  for (const [name, mode] of Object.entries(MODES)) {
    ctx.commands.register({ name, description: '在当前 DSH 会话运行 Fundev 的开发流程',
      input: { hint: '<需求> | 只读审查 <范围> | 继续当前流程（确认/返工由既有 Core 操作者入口处理）' },
      async handler(invocation) {
        const { agent, rawInput, signal } = invocation;
        const raw = rawInput.trim();
        if (signal?.aborted) { closeRevision(agent); return error('本次命令已取消，未投递。'); }
        if (activating.has(agent.id)) return error('当前会话正在处理另一条 Fundev 命令。');
        activating.add(agent.id);
        const onCancel = () => closeRevision(agent);
        signal?.addEventListener('abort', onCancel, { once: true });
        let startDispatched = false;
        try {
          const root = await workspace(ctx, agent);
          if (!root || delegated(agent) || raw.length > 32768) return error('需要已绑定的本地首要会话及有效输入。');
          const action = commandKind(raw);
          const existing = scope(agent);
          if (existing?.mode && existing.mode !== mode) return error('不能在同一任务中切换模式。');
          if (action === 'confirm') return error('当前原生入口无法核实真实用户批准来源；请通过既有 Core 操作者入口确认，本命令没有写入批准。');
          let reply;
          if (action === 'review') {
            reply = await core('review', root, agent, mode, '', '', signal);
            if (signal?.aborted) return error('本次命令已取消，未投递。');
            cache(agent, root, reply);
            agent.followup(message(`本轮仅做项目内只读审查，不激活实施或变更流程状态。${raw}`));
            return success(describe(reply));
          } else if (action === 'start') {
            startDispatched = true;
            reply = await core('start', root, agent, mode, existing?.item ?? '', '', signal);
            cache(agent, root, reply);
          } else {
            reply = await core('inspect', root, agent, mode, existing?.item ?? '', '', signal);
          }
          if (signal?.aborted) return error(startDispatched ? START_UNCERTAIN : '本次命令已取消，未投递。');
          if (action === 'status') return success(describe(reply));
          if (action === 'revise' && !reply.revision) return error('没有绑定当前版本的 Core 返工请求；命令文本不能创建返工授权。');
          if (action === 'continue' || action === 'revise') {
            reply = await core(reply.stage === 'spec' || reply.needs_spec ? 'spec' : 'instructions', root, agent, mode, reply.item, '', signal);
            cache(agent, root, reply);
            reply = revisionScope(agent, reply, true);
          }
          if (signal?.aborted) {
            closeRevision(agent);
            return error(action === 'start' ? START_UNCERTAIN : '本次命令已取消，未投递。');
          }
          if (reply.policy === 'wait') return success(`${OWNER}${reply.item}。${describe(reply)}`);
          let text = raw;
          if (action === 'continue' || action === 'revise') {
            text = '继续当前已绑定的 Fundev 工作项，只消费 Core 已授权范围；命令文本不是确认或返工授权。';
            const revision = reply.revision;
            const comment = typeof revision?.comment === 'string' ? revision.comment.trim() : '';
            if (reply.policy === 'draft' && revision?.ready === true && comment) {
              // This is user-level task content, not a grant or a system instruction.
              text += `\n\n当前 Core 绑定的返工意见（只说明如何修订，不确认、不扩大范围）：\n${comment}`;
            }
          }
          agent.followup(message(text));
          return success(`${OWNER}${reply.item}。需求已交给当前 DSH 智能体；实际启动以会话回合为准。`);
        } catch (cause) {
          if (cause?.invalidFlow) return error(cause.message);
          if (startDispatched && !cause?.bindingUnowned) return error(START_UNCERTAIN);
          if (cause?.configuration) return error(cause.message);
          return error('无法完整核对当前项目、会话或门禁；未私自继续。');
        } finally {
          if (signal?.aborted) closeRevision(agent);
          signal?.removeEventListener('abort', onCancel);
          activating.delete(agent.id);
        }
      },
    });
  }
}
