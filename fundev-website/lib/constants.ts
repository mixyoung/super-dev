/**
 * 开发：Excellent（11964948@qq.com）
 * 功能：全局静态数据常量
 * 作用：宿主列表、站点统计与演示数据
 * 创建时间：2026-03-08
 * 最后修改：2026-03-08
 */

import type { SiteLocale } from './site-locale';

export const RELEASE_TAG = 'v3.0.1';
export const RELEASE_VERSION = RELEASE_TAG.slice(1);
export const INSTALL_COMMAND = `uv tool install --default-index https://pypi.org/simple "fundev==${RELEASE_VERSION}"`;

export const PUBLIC_BRAND_COPY = {
  zh: { lead: '令人快乐的', emphasis: 'AI研发驾驭工具', subtitle: '手把手带你走过专业研发流水线的每一步' },
  en: { lead: 'A joyful way to ', emphasis: 'guide AI development', subtitle: 'Step-by-step guidance through a professional development workflow' },
} as const;

export function publicTagline(locale: SiteLocale): string {
  const { lead, emphasis } = PUBLIC_BRAND_COPY[locale];
  return lead + emphasis;
}

export type HostStatus = 'certified' | 'compatible' | 'experimental';
export type HostTriggerMode = 'slash' | 'text';
export type HostCategory = 'cli' | 'ide' | 'assistant';

type LocalizedHostText = Record<SiteLocale, string>;

export interface Host {
  name: string;
  category: HostCategory;
  integration: HostStatus;
  runtime: HostStatus;
  abbr: string;
  trigger: HostTriggerMode;
  firstPrompt: string;
  acceptsGoal?: boolean;
  triggerLabel?: string | LocalizedHostText;
  protocol: LocalizedHostText;
  bestFor: LocalizedHostText;
}

export const HOSTS: Host[] = [
  { name: 'DeepSeek Harness', category: 'assistant', abbr: 'D', integration: 'compatible', runtime: 'compatible', trigger: 'slash', firstPrompt: '/fundev', acceptsGoal: true, triggerLabel: '/fundev · /fundev-jam',
    protocol: { zh: 'DSH 原生技能、dsh-v1 和 Core 写入门禁', en: 'DSH native skills + dsh-v1 + Core write gates' },
    bestFor: { zh: '已完成当前版本的接入适配，额外桌面能力单独复核', en: 'Adapted for the current release. Additional desktop capabilities are verified separately.' },
  },
  { name: 'Claude Code', category: 'cli', abbr: 'C', integration: 'certified', runtime: 'compatible', trigger: 'slash', firstPrompt: '/fundev', acceptsGoal: true,
    protocol: { zh: 'CLAUDE.md、设置、项目和用户技能、子代理', en: 'CLAUDE.md + settings + project/user skills + subagents' },
    bestFor: { zh: '在 CLI 中从需求研究开始，完成三份核心文档', en: 'Start with research and complete the three core documents in the CLI.' },
  },
  { name: 'Codex', category: 'assistant', abbr: 'C', integration: 'certified', runtime: 'compatible', trigger: 'text', firstPrompt: '/fundev', triggerLabel: { zh: '桌面端：从 / 菜单选 fundev', en: 'App/Desktop: / → fundev' },
    protocol: { zh: 'AGENTS.md、技能和已启用的桌面端技能入口', en: 'AGENTS.md + skills + enabled App/Desktop skill entry' },
    bestFor: { zh: '在 Codex 桌面端通过技能菜单使用完整流程', en: 'Use the full workflow from the skill menu in Codex App/Desktop.' },
  },
  { name: 'Codex CLI', category: 'cli', abbr: 'C', integration: 'certified', runtime: 'compatible', trigger: 'text', firstPrompt: '$fundev', triggerLabel: { zh: '命令行：$fundev', en: 'CLI: $fundev' },
    protocol: { zh: 'AGENTS.md、官方技能和 $skill 命令行入口', en: 'AGENTS.md + official skills + CLI $skill entry' },
    bestFor: { zh: '在命令行显式调用 Fundev 技能', en: 'Invoke the Fundev skill explicitly from the command line.' },
  },
  { name: 'Droid CLI', category: 'cli', abbr: 'D', integration: 'certified', runtime: 'compatible', trigger: 'slash', firstPrompt: '/fundev', acceptsGoal: true,
    protocol: { zh: 'AGENTS.md、.factory/rules、.factory/skills，并兼容命令入口', en: 'AGENTS.md + .factory/rules + .factory/skills (+ commands compatibility)' },
    bestFor: { zh: '在 Factory 会话中启动标准流程或竞赛冲刺模式', en: 'Start the standard workflow or competition sprint in a Factory session.' },
  },
  { name: 'Copilot CLI', category: 'cli', abbr: 'C', integration: 'compatible', runtime: 'experimental', trigger: 'text', firstPrompt: 'fundev:', acceptsGoal: true,
    protocol: { zh: 'copilot-instructions、AGENTS.md、技能和代理', en: 'copilot-instructions + AGENTS.md + skills + agents' },
    bestFor: { zh: '以仓库指令和规则约束文本触发的流程', en: 'Use repository instructions and rules to guide a text-triggered workflow.' },
  },
  { name: 'Gemini CLI', category: 'cli', abbr: 'G', integration: 'compatible', runtime: 'experimental', trigger: 'slash', firstPrompt: '/fundev', acceptsGoal: true,
    protocol: { zh: 'GEMINI.md、设置和 TOML 命令', en: 'GEMINI.md + settings + TOML commands' },
    bestFor: { zh: '使用 GEMINI.md 和自定义斜杠命令启动流程', en: 'Start with GEMINI.md and custom slash commands.' },
  },
  { name: 'Kimi Code', category: 'cli', abbr: 'K', integration: 'compatible', runtime: 'compatible', trigger: 'text', firstPrompt: 'fundev:', acceptsGoal: true, triggerLabel: 'fundev: · /skill:fundev · /flow:fundev',
    protocol: { zh: 'AGENTS.md、/skill: 和 /flow: 入口与原生续接，技能作为补充', en: 'AGENTS.md + explicit /skill:/flow entries + native resume (+ skills enhancement)' },
    bestFor: { zh: '通过显式入口和原生续接处理中文长流程项目', en: 'Work on long-running Chinese-language projects with explicit entry points and native resume.' },
  },
  { name: 'OpenCode', category: 'cli', abbr: 'O', integration: 'experimental', runtime: 'experimental', trigger: 'slash', firstPrompt: '/fundev', acceptsGoal: true,
    protocol: { zh: 'AGENTS.md、命令和技能，代理作为补充', en: 'AGENTS.md + commands + skills (+ agents enhancement)' },
    bestFor: { zh: '通过原生命令和技能接入 Fundev', en: 'Use native slash commands and skills to start Fundev.' },
  },
  { name: 'Kiro CLI', category: 'cli', abbr: 'K', integration: 'compatible', runtime: 'experimental', trigger: 'slash', firstPrompt: '/fundev', acceptsGoal: true, triggerLabel: '/fundev · fundev:',
    protocol: { zh: 'AGENTS.md、引导规则、技能和原生续接', en: 'AGENTS.md + steering + skills + native resume' },
    bestFor: { zh: '用引导规则和技能共同约束 CLI 工作流', en: 'Guide a CLI workflow with steering and skills together.' },
  },
  { name: 'Grok Build TUI', category: 'cli', abbr: 'C', integration: 'compatible', runtime: 'experimental', trigger: 'text', firstPrompt: 'fundev:', acceptsGoal: true,
    protocol: { zh: 'AGENTS.md、.cursor/rules 和原生续接', en: 'AGENTS.md + .cursor/rules + native resume' },
    bestFor: { zh: '在当前目录通过文本触发并继续流程', en: 'Start or resume in the current directory with a text trigger.' },
  },
  { name: 'Qoder CLI', category: 'cli', abbr: 'Q', integration: 'compatible', runtime: 'experimental', trigger: 'slash', firstPrompt: '/fundev', acceptsGoal: true,
    protocol: { zh: 'AGENTS.md、规则、命令和技能，代理作为补充', en: 'AGENTS.md + rules + commands + skills (+ agents enhancement)' },
    bestFor: { zh: '在 Qoder CLI 中同时使用规则、命令和技能', en: 'Use rules, commands, and skills together in Qoder CLI.' },
  },
  { name: 'CodeBuddy CLI', category: 'cli', abbr: 'C', integration: 'compatible', runtime: 'experimental', trigger: 'slash', firstPrompt: '/fundev', acceptsGoal: true,
    protocol: { zh: 'CODEBUDDY.md、规则、命令、技能和代理', en: 'CODEBUDDY.md + rules + commands + skills + agents' },
    bestFor: { zh: '在 CodeBuddy CLI 中协作完成长流程任务', en: 'Collaborate on long-running tasks in CodeBuddy CLI.' },
  },
  { name: 'Qwen Code', category: 'cli', abbr: 'Q', integration: 'compatible', runtime: 'experimental', trigger: 'slash', firstPrompt: '/fundev', acceptsGoal: true,
    protocol: { zh: 'QWEN.md、命令、技能及检查点的保存与恢复', en: 'QWEN.md + commands + skills + checkpoint/restore' },
    bestFor: { zh: '用 QWEN.md 和命令从需求研究进入实现', en: 'Use QWEN.md and commands to go from research to implementation.' },
  },
  { name: 'Antigravity', category: 'ide', abbr: 'A', integration: 'experimental', runtime: 'compatible', trigger: 'slash', firstPrompt: '/fundev', acceptsGoal: true,
    protocol: { zh: '推荐使用 GEMINI.md 和自定义命令，工作流作为补充', en: 'recommended GEMINI.md + custom commands (+ workflows enhancement)' },
    bestFor: { zh: '在 IDE 中验证 Gemini 项目上下文', en: 'Evaluate Gemini-style project context in the IDE.' },
  },
  { name: 'Grok Build', category: 'ide', abbr: 'C', integration: 'experimental', runtime: 'experimental', trigger: 'slash', firstPrompt: '/fundev', acceptsGoal: true,
    protocol: { zh: 'Agent Chat、AGENTS.md 和规则，可选用测试版命令', en: 'Agent Chat + AGENTS.md + rules (+ beta commands)' },
    bestFor: { zh: '在 Agent Chat 中迭代界面和修改实现', en: 'Iterate on interfaces and revise implementations in Agent Chat.' },
  },
  { name: 'Windsurf', category: 'ide', abbr: 'W', integration: 'experimental', runtime: 'experimental', trigger: 'slash', firstPrompt: '/fundev', acceptsGoal: true,
    protocol: { zh: 'AGENTS.md、工作流和技能', en: 'AGENTS.md + workflows + skills' },
    bestFor: { zh: '在 IDE 工作区内组织多阶段任务', en: 'Coordinate multi-stage work within an IDE workspace.' },
  },
  { name: 'Kiro', category: 'ide', abbr: 'K', integration: 'experimental', runtime: 'experimental', trigger: 'slash', firstPrompt: '/fundev', acceptsGoal: true,
    protocol: { zh: 'AGENTS.md、引导规则、技能和代理续接', en: 'AGENTS.md + steering + skills + agent continuity' },
    bestFor: { zh: '在 Kiro IDE 中沿用引导规则和代理上下文', en: 'Preserve steering and agent context in the Kiro IDE.' },
  },
  { name: 'Qoder', category: 'ide', abbr: 'Q', integration: 'experimental', runtime: 'experimental', trigger: 'slash', firstPrompt: '/fundev', acceptsGoal: true,
    protocol: { zh: 'AGENTS.md、规则、命令和技能，代理作为补充', en: 'AGENTS.md + rules + commands + skills (+ agents enhancement)' },
    bestFor: { zh: '让同一工作区共享规则、命令和技能', en: 'Keep rules, commands, and skills together in the Qoder workspace.' },
  },
  { name: 'CodeBuddy', category: 'ide', abbr: 'C', integration: 'compatible', runtime: 'compatible', trigger: 'slash', firstPrompt: '/fundev', acceptsGoal: true,
    protocol: { zh: 'CODEBUDDY.md、规则、技能和工作区续接', en: 'CODEBUDDY.md + rules + skills + workspace continuity' },
    bestFor: { zh: '在同一工作区内持续迭代团队项目', en: 'Iterate on team projects in the same workspace.' },
  },
  { name: 'Trae', category: 'ide', abbr: 'T', integration: 'compatible', runtime: 'experimental', trigger: 'text', firstPrompt: 'fundev:', acceptsGoal: true,
    protocol: { zh: '推荐先载入项目上下文，再使用兼容规则和可选技能', en: 'recommended project context + compatibility rules + optional skills' },
    bestFor: { zh: '通过项目上下文接手已有工作区', en: 'Use project context when taking over an existing workspace.' },
  },
  { name: 'TraeCN', category: 'ide', abbr: 'T', integration: 'compatible', runtime: 'compatible', trigger: 'text', firstPrompt: 'fundev:', acceptsGoal: true,
    protocol: { zh: '推荐使用中文工作区技能及 /plan 和 /spec 入口', en: 'recommended CN workspace skills + /plan /spec model' },
    bestFor: { zh: '在中文工作区使用 /plan 和 /spec 组织文本交互', en: 'Use /plan and /spec for text-based work in a Chinese workspace.' },
  },
  { name: 'CodeBuddyCN', category: 'ide', abbr: 'C', integration: 'compatible', runtime: 'compatible', trigger: 'slash', firstPrompt: '/fundev', acceptsGoal: true,
    protocol: { zh: 'CODEBUDDY.md、规则、技能和工作区续接', en: 'CODEBUDDY.md + rules + skills + workspace continuity' },
    bestFor: { zh: '在中文工作区持续协作和迭代', en: 'Collaborate and iterate in a Chinese workspace.' },
  },
  { name: 'Claude', category: 'assistant', abbr: 'C', integration: 'compatible', runtime: 'compatible', trigger: 'text', firstPrompt: 'fundev:', acceptsGoal: true, triggerLabel: 'fundev:',
    protocol: { zh: 'Projects（项目）、项目指令、项目知识和桌面扩展或 MCP', en: 'Projects + project instructions + project knowledge + desktop extensions/MCP' },
    bestFor: { zh: '在桌面端围绕项目指令、项目知识和 MCP 工作', en: 'Work with project instructions, project knowledge, and MCP on the desktop.' },
  },
  { name: 'WorkBuddy', category: 'assistant', abbr: 'W', integration: 'compatible', runtime: 'compatible', trigger: 'text', firstPrompt: 'fundev:', acceptsGoal: true,
    protocol: { zh: '推荐使用任务工作台、技能和 MCP', en: 'recommended task workbench + skills + MCP model' },
    bestFor: { zh: '通过桌面任务工作台继续多阶段流程', en: 'Continue a multi-stage workflow from the desktop task workbench.' },
  },
  { name: 'Trae SOLO', category: 'assistant', abbr: 'T', integration: 'compatible', runtime: 'compatible', trigger: 'slash', firstPrompt: '/fundev', acceptsGoal: true,
    protocol: { zh: '推荐使用工作区规则，可搭配技能', en: 'recommended workspace rules + optional skills model' },
    bestFor: { zh: '在 SOLO 工作区内接入并继续当前流程', en: 'Set up in a SOLO workspace and resume the current workflow.' },
  },
  { name: 'Trae SOLOCN', category: 'assistant', abbr: 'T', integration: 'compatible', runtime: 'compatible', trigger: 'text', firstPrompt: 'fundev:', acceptsGoal: true,
    protocol: { zh: '推荐使用中文工作区的 MTC、Code 和技能', en: 'recommended CN workspace MTC / Code + skills model' },
    bestFor: { zh: '在中文 SOLO 工作区完成竞赛和短周期交付', en: 'Use a Chinese SOLO workspace for competitions and short delivery cycles.' },
  },
];

const EXAMPLE_GOAL = { zh: '你的需求', en: 'your goal' } satisfies LocalizedHostText;

export function hostTriggerLabel(host: Host, locale: SiteLocale): string | undefined {
  return typeof host.triggerLabel === 'string' ? host.triggerLabel : host.triggerLabel?.[locale];
}

export function hostFirstPrompt(host: Host, locale: SiteLocale): string {
  return host.acceptsGoal ? `${host.firstPrompt} ${EXAMPLE_GOAL[locale]}` : host.firstPrompt;
}

export const SLASH_HOSTS = HOSTS.filter((host) => host.trigger === 'slash');
export const TEXT_TRIGGER_HOSTS = HOSTS.filter((host) => host.trigger === 'text');
export const PREFERRED_HOST = HOSTS[0];
export const HOST_COUNT = HOSTS.length;

const INTRO_HOSTS = HOSTS.slice(0, 3).map((host) => host.name);
export const PUBLIC_INTRO = {
  zh: `Fundev 为 ${INTRO_HOSTS.join('、')} 等 AI 编程宿主提供研发流程、质量门禁与交付追溯。`,
  en: `Fundev brings engineering workflows, quality gates, and delivery traceability to ${INTRO_HOSTS.join(', ')}, and other AI coding hosts.`,
} as const;

export const HOST_CATEGORY_TITLES = {
  cli: { zh: 'CLI', en: 'CLI' },
  ide: { zh: 'IDE', en: 'IDE' },
  assistant: { zh: '桌面助手', en: 'Desktop assistants' },
} satisfies Record<HostCategory, LocalizedHostText>;

export const HOST_INTEGRATION_LABELS = {
  certified: { zh: '已认证', en: 'Certified' },
  compatible: { zh: '兼容', en: 'Compatible' },
  experimental: { zh: '实验性', en: 'Experimental' },
} satisfies Record<HostStatus, LocalizedHostText>;

export const HOST_MATRIX_GROUPS = Array.from(new Set(HOSTS.map((host) => host.category))).map((key) => ({
  key,
  hosts: HOSTS.filter((host) => host.category === key),
}));

export const STATS = {
  zh: [
    { value: String(HOST_COUNT), label: '支持宿主' },
    { value: '9', label: '治理阶段' },
    { value: '2', label: '强制确认门' },
  ],
  en: [
    { value: String(HOST_COUNT), label: 'Supported hosts' },
    { value: '9', label: 'Governed stages' },
    { value: '2', label: 'Required approval gates' },
  ],
} as const;

const DEMO_HOST_NAMES = HOSTS.slice(0, 4).map((host) => host.name);

export const TERMINAL_LINES = {
  zh: [
    { type: 'input', text: `# 从 PyPI 安装 Fundev ${RELEASE_VERSION}` },
    { type: 'input', text: INSTALL_COMMAND },
    { type: 'success', text: `已安装 Fundev ${RELEASE_VERSION}` },
    { type: 'blank', text: '' },
    { type: 'input', text: 'fundev' },
    { type: 'brand', text: 'Fundev 安装器 · 宿主接入' },
    { type: 'info', text: `检测到的宿主：${DEMO_HOST_NAMES.join('、')}` },
    { type: 'info', text: `推荐宿主：${PREFERRED_HOST.name}` },
    { type: 'info', text: '已为项目写入 Fundev 接入配置' },
    { type: 'info', text: '三份核心文档完成后，等待你确认' },
    { type: 'blank', text: '' },
    { type: 'output', text: '下一步去宿主' },
    { type: 'output', text: `开始输入提示词：${hostFirstPrompt(PREFERRED_HOST, 'zh')}` },
  ],
  en: [
    { type: 'input', text: `# Install Fundev ${RELEASE_VERSION} from PyPI` },
    { type: 'input', text: INSTALL_COMMAND },
    { type: 'success', text: `Installed Fundev ${RELEASE_VERSION}` },
    { type: 'blank', text: '' },
    { type: 'input', text: 'fundev' },
    { type: 'brand', text: 'Fundev installer · Host setup' },
    { type: 'info', text: `Detected hosts: ${DEMO_HOST_NAMES.join(', ')}` },
    { type: 'info', text: `Recommended host: ${PREFERRED_HOST.name}` },
    { type: 'info', text: 'Wrote the Fundev setup files for this project' },
    { type: 'info', text: 'Review and approve the three core documents when they are ready' },
    { type: 'blank', text: '' },
    { type: 'output', text: 'Next, open your host' },
    { type: 'output', text: `Enter this prompt: ${hostFirstPrompt(PREFERRED_HOST, 'en')}` },
  ],
} as const;
