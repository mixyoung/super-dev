import Link from 'next/link';
import type { LucideIcon } from 'lucide-react';
import {
  ArrowRight,
  BookOpen,
  Boxes,
  Command,
  FolderTree,
  LifeBuoy,
  Package,
  RefreshCw,
  Search,
  Sparkles,
  Terminal,
  Workflow,
  Zap,
} from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { CodeBlock } from '@/components/ui/CodeBlock';
import { CopyCommand } from '@/components/ui/CopyCommand';
import {
  HOST_CATEGORY_TITLES,
  HOST_INTEGRATION_LABELS,
  HOST_MATRIX_GROUPS,
  INSTALL_COMMAND,
  PREFERRED_HOST,
  RELEASE_TAG,
  RELEASE_VERSION,
  SLASH_HOSTS,
  TEXT_TRIGGER_HOSTS,
  hostFirstPrompt,
  hostTriggerLabel,
} from '@/lib/constants';
import { GITHUB_REPO_URL } from '@/lib/github';
import { localizedPath, type SiteLocale } from '@/lib/site-locale';
import { getWorkflowStages, type WorkflowStageId } from '@/lib/workflow-copy';

const SLASH_HOST_NAMES = SLASH_HOSTS.map((host) => host.name);
const TEXT_TRIGGER_HOST_NAMES = TEXT_TRIGGER_HOSTS.map((host) => host.name);

type SectionLink = { id: string; label: string; icon: LucideIcon };
type SurfaceGroup = { title: string; body: string; points: string[] };
type TriggerCard = { title: string; command: string; hosts: readonly string[]; note: string; variant: 'certified' | 'compatible' };
type Content = {
  heroKicker: string;
  heroTitle: string;
  heroBody: string;
  sections: SectionLink[];
  governanceTitle: string;
  governanceBody: string;
  governanceCards: { title: string; body: string }[];
  installTitle: string;
  installBody: string;
  installBullets: string[];
  installCode: string;
  firstMinutesTitle: string;
  firstMinutesBody: string;
  firstMinutesCards: { title: string; body: string; bullets: string[] }[];
  surfacesTitle: string;
  surfacesBody: string;
  surfaces: SurfaceGroup[];
  triggerTitle: string;
  triggerBody: string;
  triggerCards: TriggerCard[];
  matrixTitle: string;
  matrixBody: string;
  pipelineTitle: string;
  pipelineBody: string;
  pipelineDescriptions: Record<WorkflowStageId, string>;
  controlTitle: string;
  controlBody: string;
  controlCards: { title: string; body: string; code: string }[];
  operationsTitle: string;
  operationsBody: string;
  operationsCards: { title: string; body: string; bullets: string[] }[];
  commandsTitle: string;
  commandsBody: string;
  commands: { title: string; code: string; filename: string }[];
  troubleshootingTitle: string;
  troubleshootingBody: string;
  troubleshootingSteps: string[];
  smokeTitle: string;
  smokeCode: string;
  highlightsTitle: string;
  highlightsBody: string;
  highlightsCards: { title: string; body: string }[];
};

const zhContent: Content = {
  heroKicker: '文档中心',
  heroTitle: '先装上，再回宿主开始真正的开发。',
  heroBody:
    '安装 Fundev 后回到宿主，用首句提示发起需求研究，然后审阅三份核心文档并确认。',
  sections: [
    { id: 'highlights', label: `${RELEASE_TAG} 版本重点`, icon: Zap },
    { id: 'governance', label: '核心路径', icon: BookOpen },
    { id: 'install', label: '安装方式', icon: Package },
    { id: 'first-minutes', label: '安装后 5 分钟', icon: Sparkles },
    { id: 'surfaces', label: '安装器会写什么', icon: Boxes },
    { id: 'triggers', label: '首句提示', icon: Command },
    { id: 'hosts', label: '宿主矩阵', icon: Terminal },
    { id: 'pipeline', label: '流水线', icon: Workflow },
    { id: 'control', label: '宿主里怎么继续', icon: RefreshCw },
    { id: 'operations', label: '研究、预览与交付门', icon: FolderTree },
    { id: 'commands', label: '只需要记住的入口', icon: Package },
    { id: 'troubleshooting', label: '排障', icon: LifeBuoy },
  ],
  governanceTitle: '回到宿主开始开发',
  governanceBody:
    '在终端完成安装、升级和清理。需求研究、核心文档确认、规范生成、前端预览确认和后续交付都在宿主中推进。',
  governanceCards: [
    { title: '终端只做接入', body: '安装器负责把当前宿主接好，让用户知道下一句该怎么说。' },
    { title: '宿主里完成第一轮', body: '在宿主中发起需求研究、确认三份文档，并审阅前端预览。' },
    { title: '关键产物都会落盘', body: '需求研究报告、产品需求文档（PRD）、架构设计、界面与交互设计（UI/UX）、规范、运行验证和交付证据都保存在项目中。' },
  ],
  installTitle: '安装方式',
  installBody:
    `Fundev ${RELEASE_VERSION} 已在 PyPI 发布。用 uv 安装 Fundev，再运行 fundev 打开宿主安装引导。`,
  installBullets: [
    '首页和主文档使用同一条 uv 安装命令。',
    `请先安装需要使用的宿主，例如 ${PREFERRED_HOST.name}、Claude Code 或 Codex。`,
    '运行 fundev 后，安装器会先写入当前宿主需要的项目级文件。可选的用户级文件由你确认后写入。',
    '安装完成后会显示推荐宿主、标准流程与比赛模式的首句提示，以及接入后自检。',
  ],
  installCode:
    `${INSTALL_COMMAND}\n\n# 打开安装引导\nfundev\n\n# ${PREFERRED_HOST.name}、Claude Code、Codex 等宿主由同一安装器接入\n\n# 清理宿主接入文件\nfundev uninstall`,
  firstMinutesTitle: '安装后 5 分钟',
  firstMinutesBody:
    '安装完成后，重开宿主并新建会话。复制首句提示，再用安装自检确认宿主已加载 Fundev。',
  firstMinutesCards: [
    {
      title: '先离开终端',
      body: '完成安装和接入后，回到宿主继续开发。',
      bullets: ['完全关闭宿主并重开项目', '用新会话加载项目规则', '复制适合该宿主的启动提示词'],
    },
    {
      title: '直接复制宿主第一句',
      body: '用安装器提供的首句提示启动标准流程或比赛模式。',
      bullets: ['标准项目复制标准流程的首句提示', '比赛项目复制比赛模式的首句提示', '宿主应说明先做需求研究，再生成三份核心文档并等待确认'],
    },
    {
      title: '检查宿主是否已接入',
      body: '用自检提示词核对宿主的首轮回复。',
      bullets: ['复制安装自检提示词', '检查回复是否说明需求研究、三份文档和文档确认'],
    },
    {
      title: '在首轮方案中确定界面设计方向',
      body: '界面视觉评审属于交付质量检查，从首轮界面方案开始约定可验收的设计方向。',
      bullets: ['先确定视觉方向，再实现页面', '用实际页面截图检查设计质量'],
    },
  ],
  surfacesTitle: '安装器会写什么',
  surfacesBody:
    '你不需要记住每个宿主的文件路径。安装器会把当前宿主需要的项目级接入文件写好，可选的用户级接入文件只有在你显式选择时才补。',
  surfaces: [
    {
      title: '当前项目里的接入文件',
      body: '默认先写当前项目真正需要的文件，让宿主在这个项目里知道什么时候进入 Fundev。',
      points: ['优先当前项目', '先让这个仓库跑通', '默认只写项目级文件'],
    },
    {
      title: '可选的用户级接入文件',
      body: '明确选择后，安装器会写入常用宿主的用户级接入文件，减少后续重复配置。',
      points: ['不是默认路径', '面向常用宿主和个人习惯', '先以项目级为主'],
    },
    {
      title: '真正会持续累积的项目产物',
      body: '项目会逐步沉淀需求研究、三份核心文档、规范、运行验证和交付证据。',
      points: ['knowledge/', 'output/*', '.fundev/changes/*'],
    },
  ],
  triggerTitle: '首句提示',
  triggerBody: '大多数用户只需要记住自己宿主的第一句。斜杠命令宿主用 /fundev，Codex CLI 用 $fundev，文本触发宿主用 fundev:。其他方式见宿主矩阵。',
  triggerCards: [
    {
      title: '斜杠命令宿主',
      command: '/fundev 你的需求',
      hosts: SLASH_HOST_NAMES,
      note: '当安装器已经把当前宿主需要的项目级接入文件写好时，直接用这句进入 Fundev。Codex 桌面应用也会在 `/` 列表中显示已启用的 Fundev 技能。',
      variant: 'certified',
    },
    {
      title: '文本触发宿主',
      command: 'fundev: 你的需求',
      hosts: TEXT_TRIGGER_HOST_NAMES,
      note: '在支持文本触发的宿主中直接输入首句提示。安装器会显示宿主当前的接入状态。',
      variant: 'compatible',
    },
  ],
  matrixTitle: '宿主矩阵',
  matrixBody: `首选宿主为 ${PREFERRED_HOST.name}。下方列出各宿主的接入方式、首句提示和接入等级。`,
  pipelineTitle: '流水线',
  pipelineBody: '在宿主中按九个阶段推进，由用户分别确认三份核心文档和前端预览。',
  pipelineDescriptions: {
    research: '用宿主的联网工具研究同类产品、交互方式和差异化机会，同时补足需求边界、异常路径与验收标准。',
    docs: '编写产品需求文档（PRD）、架构设计和界面与交互设计（UI/UX）三份核心文档。',
    docs_confirm: '等用户确认三份文档后，再制定规范并开始编码。',
    spec: '根据确认的文档生成变更提案和任务清单，明确范围、顺序及验收条件。',
    frontend: '实现可运行的前端，提供真实预览供用户检查。',
    preview_confirm: '由用户确认前端预览。收到确认后，才能进入后端实现。',
    backend: '完成接口、服务、数据层与前后端联调。',
    quality: '执行界面评审、红队审查以及安全、性能和架构检查。',
    delivery: '整理交付包及验证证据，完成交付前检查。',
  },
  controlTitle: '流程控制',
  controlBody: '公开主路径里，不再要求用户记住一串终端治理命令。安装完成后，继续、返工、确认、补充，都优先在宿主里用自然语言推进。',
  controlCards: [
    {
      title: '继续改三文档',
      body: '用户补需求、业务范围变化、或者需要重做方案时，不用回终端跳阶段，直接在宿主里继续围绕三文档修改。',
      code: '/fundev 这里补一下业务范围，先继续改产品需求文档、架构设计和界面与交互设计，不要开始编码\n\nfundev: 这个方案还不对，继续改三文档并等待我再次确认',
    },
    {
      title: '继续当前阶段',
      body: '界面改版、接口调整、交付前复检，都优先在宿主里继续当前流程，不再把普通用户赶回终端。',
      code: '/fundev 继续当前流程\n/fundev 现在下一步是什么\n\nfundev: 继续当前流程，不要重新开题',
    },
    {
      title: '确认关键门',
      body: '文档确认、前端预览确认、界面改版闭环、架构返工闭环、质量整改闭环，都优先在宿主里明确回复。',
      code: '/fundev 文档确认，可以继续\n/fundev 前端预览确认，可以继续\n\nfundev: 界面改版已完成，继续当前流程\nfundev: 质量整改已完成，继续当前流程',
    },
  ],
  operationsTitle: '研究、预览与交付门',
  operationsBody: '结合本地知识、前端预览和交付检查，验证项目是否达到当前阶段要求。',
  operationsCards: [
    {
      title: '知识库优先',
      body: '当 knowledge/ 和知识包存在时，宿主先读本地知识，再做外部研究。',
      bullets: ['研究前读取本地知识', '按阶段写入三份核心文档', '质量检查和交付沿用已确认的基线'],
    },
    {
      title: '改动前先看影响范围',
      body: '接手旧仓库、修改登录流、重构 API 或动关键状态流前，先跑 repo-map、feature-checklist 和 impact，把范围覆盖率、受影响模块和回归重点确认清楚。',
      bullets: ['fundev repo-map', 'fundev feature-checklist', 'fundev impact "变更描述" --files ...'],
    },
    {
      title: '代码库理解与回归守卫',
      body: '复杂仓库不要靠宿主临场猜结构。先生成依赖图，再把影响分析转换成可执行的回归清单。',
      bullets: ['fundev dependency-graph', 'fundev regression-guard "变更描述" --files ...', '先补回归重点再修改关键路径'],
    },
    {
      title: '前端运行验证门',
      body: '前端运行验证通过后，由用户确认预览。项目如已约定框架实施指南，还需要验证对应的执行和交付证据。',
      bullets: ['preview.html', 'frontend-runtime.json', '真实预览证据与交付材料', '用户确认预览后进入后端'],
    },
    {
      title: '质量与交付门',
      body: '交付前核对界面审查、规范完整性、交付包和最终检查结果。视觉审查以实际页面截图为依据。',
      bullets: ['界面审查', '页面截图验收', '规范完整性', '交付前检查'],
    },
  ],
  commandsTitle: '只需要记住的入口',
  commandsBody: '升级时，选择目标 PyPI 版本，并将安装命令中的版本号改为目标版本。',
  commands: [
    {
      title: '终端公开入口',
      code: `${INSTALL_COMMAND}\n\nfundev           # 进入宿主安装引导\nfundev uninstall # 清理宿主接入文件`,
      filename: '终端',
    },
    {
      title: '宿主内正常使用',
      code: '/fundev 你的需求\n/fundev 继续当前流程\n/fundev 现在下一步是什么\n/fundev 文档确认，可以继续\n\nfundev: 你的需求\nfundev: 继续当前流程\nfundev: 质量整改已完成，继续当前流程',
      filename: '宿主会话',
    },
  ],
  troubleshootingTitle: '排障',
  troubleshootingBody: '大多数问题都出在宿主没有重新加载当前项目的接入文件。先确认安装器生成的项目级文件存在，再确认宿主已重开并用了新会话。',
  troubleshootingSteps: [
    '重新运行 fundev，确认安装器仍然识别到当前宿主。',
    '确认安装引导提示的项目级文件和你选择的用户级文件均已生成。',
    '完全关闭宿主，重新打开项目，并新建一个会话。',
    '先发送安装自检提示词。',
    '如果宿主直接开始开发，优先判断当前会话没有重新加载规则。',
  ],
  highlightsTitle: `${RELEASE_TAG} 当前版本重点`,
  highlightsBody: '发行包、模块、命令行入口、配置、状态、环境变量、技能和宿主接入均使用 Fundev 名称。',
  highlightsCards: [
    { title: '统一产品与包名', body: 'Python 发行包、模块和唯一终端入口统一为 Fundev；安装后只提供 fundev 命令。' },
    { title: '配置与环境一次性切换', body: '项目配置、当前状态目录和环境变量前缀只使用 Fundev 名称，不回退读取旧名称。' },
    { title: '宿主与插件同步', body: '技能、代理、命令、插件清单、宿主触发词和安装目录统一为 Fundev。' },
    { title: '配置边界', body: '只读取当前 Fundev 项目配置、状态与环境变量，不自动清理或覆盖宿主自定义文件。' },
    { title: '文档与官网同步', body: '维护脚本、CI、部署配置、文档、官网、品牌图片、演示视频和架构图均切换到 Fundev。' },
    { title: '历史证据保留', body: '既有发布说明、历史变更回执和历史渲染测试样例沿用原记录，仓库名和 Pages 路径保持一致。' },
  ],
  smokeTitle: '安装自检',
  smokeCode:
    '# 斜杠命令宿主\n/fundev "请先不要开始编码，只回复 SMOKE_OK，并说明你会先做需求研究、再写三份核心文档并等待确认。"\n\n# 文本触发宿主\nfundev: 请先不要开始编码，只回复 SMOKE_OK，并说明你会先做需求研究、再写三份核心文档并等待确认。',
};

const enContent: Content = {
  heroKicker: 'Documentation Center',
  heroTitle: 'Install once, then go back to the host and start the real work.',
  heroBody:
    'This page is not a protocol dictionary. It exists to move you from install to the host first prompt and the first five minutes. What matters is simple: install, go back to the host, start with research, then generate the three core docs and wait for approval.',
  sections: [
    { id: 'highlights', label: `${RELEASE_TAG} Release Highlights`, icon: Zap },
    { id: 'governance', label: 'Core path', icon: BookOpen },
    { id: 'install', label: 'Installation', icon: Package },
    { id: 'first-minutes', label: 'First 5 Minutes', icon: Sparkles },
    { id: 'surfaces', label: 'What the installer writes', icon: Boxes },
    { id: 'triggers', label: 'First prompt', icon: Command },
    { id: 'hosts', label: 'Host Matrix', icon: Terminal },
    { id: 'pipeline', label: 'Pipeline', icon: Workflow },
    { id: 'control', label: 'How to continue in-host', icon: RefreshCw },
    { id: 'operations', label: 'Research, preview, and delivery gates', icon: FolderTree },
    { id: 'commands', label: 'The only entrypoints to remember', icon: Package },
    { id: 'troubleshooting', label: 'Troubleshooting', icon: LifeBuoy },
  ],
  governanceTitle: 'The real development loop starts after you return to the host.',
  governanceBody:
    'Use the terminal for installation, upgrades, and removal. Start the workflow in the host, approve the three core documents, and confirm the frontend preview before backend implementation.',
  governanceCards: [
    { title: 'The terminal only onboards', body: 'The installer connects the current host and tells the user what to type next.' },
    { title: 'The first pass happens in-host', body: 'Research, the three core docs, approval gates, and the first frontend preview stay in the host conversation.' },
    { title: 'Key artifacts stay on disk', body: 'Research, PRD, Architecture, UI/UX, specification, runtime reports, and delivery evidence are written back into the repo.' },
  ],
  installTitle: 'Installation',
  installBody:
    `Fundev ${RELEASE_VERSION} is available on PyPI. Install Fundev with uv, then run fundev to open the host installer.`,
  installBullets: [
    'The homepage and the documentation use the same uv install command.',
    `Install your host application first, such as ${PREFERRED_HOST.name}, Claude Code, or Codex.`,
    'Running fundev opens the installer and writes project-first host files by default; user/global enhancements are explicit opt-ins.',
    'The installer displays the recommended host, first prompts, and post-onboarding checks.',
  ],
  installCode:
    `${INSTALL_COMMAND}\n\n# Open the installer\nfundev\n\n# ${PREFERRED_HOST.name}, Claude Code, Codex, and other hosts use the same installer\n\n# Remove installed host integration files\nfundev uninstall`,
  firstMinutesTitle: 'The first 5 minutes after install',
  firstMinutesBody:
    'This is where the product either feels sharp or feels like just another setup page. After install, the terminal should get out of the way. Users should go straight back into the host, copy the first prompt, read the framework coaching focus, and confirm the host really enters the commercial delivery flow.',
  firstMinutesCards: [
    {
      title: 'Leave the terminal',
      body: 'After installation and onboarding, return to your host to start the project.',
      bullets: ['Close the host completely and reopen the project', 'Start a fresh host session to load the project rules', 'Copy the first prompt for that host'],
    },
    {
      title: 'Copy the first prompt exactly',
      body: 'Do not paraphrase. Do not preload your own background. Start with the standard-flow or competition-flow first prompt from the smoke guide so the host enters Fundev precisely.',
      bullets: ['Use the standard-flow first prompt for normal projects', 'Use the competition-flow first prompt for JAM work', 'The first host reply must explicitly promise research and the three-core-doc gate'],
    },
    {
      title: 'Follow the smoke guide and the first prompt first',
      body: 'Do not paraphrase the workflow. Start with the exact standard-flow or competition-flow first prompt from the installer, then use the smoke guide to confirm the host really enters the research → three core docs → approval path.',
      bullets: ['Copy the first prompt instead of rewriting it', 'Use the smoke guide to inspect the first reply', 'Confirm that research, the three core docs, and approval are all explicit'],
    },
    {
      title: 'Treat UI as a delivery gate, not decoration',
      body: 'The screenshot-grade visual gate now blocks flat, empty, template-looking pages. Users should demand stronger visual direction from the first UI pass, not after implementation is “finished.”',
      bullets: ['Lock art direction before page implementation', 'Reject placeholder-grade flat UI', 'Expect UI review / quality / release to keep enforcing this'],
    },
  ],
  surfacesTitle: 'What the installer writes',
  surfacesBody:
    'You should not have to memorize every host file path. The installer writes the project-level files the current host needs, and user-level enhancements stay optional.',
  surfaces: [
    {
      title: 'Project-level host files',
      body: 'The installer writes the files this repository needs so the current host can recognize and enter Fundev here first.',
      points: ['project-first by default', 'make this repo work first', 'no silent global pollution'],
    },
    {
      title: 'Optional user-level enhancements',
      body: 'Global or user-level host surfaces are opt-ins. They are useful when you use the same host constantly, but they are no longer the default.',
      points: ['not the default path', 'useful for repeat host setups', 'project-first still comes first'],
    },
    {
      title: 'The project artifacts that keep accumulating',
      body: 'Research, the three core docs, the specification, runtime verification, and delivery evidence are what actually carry the workflow forward.',
      points: ['knowledge/', 'output/*', '.fundev/changes/*'],
    },
  ],
  triggerTitle: 'First prompt',
  triggerBody: 'Most users only need to remember the first prompt for their host. Slash hosts use /fundev, Codex CLI uses $fundev, and text-first hosts use fundev:. The matrix handles the edge cases.',
  triggerCards: [
    {
      title: 'Slash hosts',
      command: '/fundev your requirement',
      hosts: SLASH_HOST_NAMES,
      note: 'When the installer has already written the right project-level files for the current host, this is the shortest way to enter Fundev. Codex App/Desktop also exposes the enabled fundev Skill in the `/` list.',
      variant: 'certified',
    },
    {
      title: 'Text-trigger hosts',
      command: 'fundev: your requirement',
      hosts: TEXT_TRIGGER_HOST_NAMES,
      note: 'Text-first hosts do not depend on a slash list. They treat this line as the project entrypoint, and the installer tells you whether that host is already ready.',
      variant: 'compatible',
    },
  ],
  matrixTitle: 'Host matrix',
  matrixBody: `${PREFERRED_HOST.name} is the preferred host. See each host's integration details, first prompt, and integration rating below.`,
  pipelineTitle: 'Pipeline',
  pipelineBody: 'The nine-stage pipeline runs in the host, with separate user approvals for the three core documents and the frontend preview.',
  pipelineDescriptions: {
    research: 'Use the host’s web tools to study comparable products, interactions, and opportunities. Clarify boundaries, edge cases, and acceptance criteria.',
    docs: 'Write the product requirements (PRD), architecture, and UI/UX design documents.',
    docs_confirm: 'Wait for the user to approve the three documents before drafting the specification or writing code.',
    spec: 'Create a change proposal and task list that define the approved scope, sequence, and acceptance criteria.',
    frontend: 'Build a working frontend and make a real preview available for the user to review.',
    preview_confirm: 'Wait for the user to approve the frontend preview before starting backend implementation.',
    backend: 'Complete the APIs, services, data layer, and frontend-to-backend integration.',
    quality: 'Run UI review, red-team review, and checks for security, performance, and architecture.',
    delivery: 'Package the deliverables and verification evidence, then complete the final checks.',
  },
  controlTitle: 'Workflow control',
  controlBody: 'The public path no longer expects end users to memorize a long list of terminal workflow commands. After install, continue, revise, confirm, and recover primarily inside the host conversation.',
  controlCards: [
    {
      title: 'Keep revising the three core docs',
      body: 'When scope changes or the user adds requirements, keep the work inside the host and continue revising PRD / Architecture / UI/UX instead of bouncing back to terminal flow-control commands.',
      code: '/fundev Add the missing scope and keep revising PRD / Architecture / UI/UX. Do not start coding.\n\nfundev: The plan is still wrong. Keep revising the three core docs and wait for confirmation again.',
    },
    {
      title: 'Continue the current stage',
      body: 'When UI, APIs, or release checks need another pass, keep the user in the host conversation and continue the same Fundev flow.',
      code: '/fundev Continue the current flow\n/fundev What is the next step right now?\n\nfundev: Continue the current flow. Do not restart the project from scratch.',
    },
    {
      title: 'Clear the key gates in-host',
      body: 'Docs approval, preview approval, UI revision closure, architecture revision closure, and quality remediation closure should all be expressed inside the host first.',
      code: '/fundev The core docs are approved. Continue.\n/fundev The frontend preview is approved. Continue.\n\nfundev: UI revision is finished. Continue the current flow.\nfundev: Quality remediation is finished. Continue the current flow.',
    },
  ],
  operationsTitle: 'Knowledge and gates',
  operationsBody: 'Local knowledge, approval gates, runtime verification, and delivery standards define how the workflow runs.',
  operationsCards: [
    {
      title: 'Knowledge-first execution',
      body: 'When knowledge/ and a knowledge bundle exist, the host reads them before external research.',
      bullets: ['knowledge before research', 'phase-based mapping into PRD / Architecture / UI/UX', 'continued reuse in quality and delivery'],
    },
    {
      title: 'Inspect impact before changing critical flows',
      body: 'Before refactoring a mature repo, changing auth, reshaping APIs, or touching major state flows, run repo-map, feature-checklist, and impact analysis so the host starts with scope truth instead of guesses.',
      bullets: ['fundev repo-map', 'fundev feature-checklist', 'fundev impact "change description" --files ...'],
    },
    {
      title: 'Codebase intelligence and regression guard',
      body: 'Do not let the host guess its way through a large repo. Generate the dependency graph first, then turn impact analysis into an executable regression checklist.',
      bullets: ['fundev dependency-graph', 'fundev regression-guard "change description" --files ...', 'lock the regression focus before modifying critical paths'],
    },
    {
      title: 'Frontend runtime gate',
      body: 'A page file existing is not enough. A passing frontend runtime report is required before later stages continue; when a framework playbook exists, its execution and delivery evidence become part of the gate too.',
      bullets: ['preview.html', 'frontend-runtime.json', 'real preview evidence and delivery materials', 'backend starts after the user approves the preview'],
    },
    {
      title: 'Quality & delivery gates',
      body: 'UI review, specification completeness, delivery packaging, and the final review pass define completion. The screenshot-grade visual gate now blocks flat, overly empty, template-looking pages.',
      bullets: ['UI Review', 'Screenshot-level visual gate', 'Specification quality', 'Final delivery checks'],
    },
  ],
  commandsTitle: 'The only entrypoints to remember',
  commandsBody: 'To upgrade, choose the target PyPI release and change the version pin in the install command.',
  commands: [
    {
      title: 'Public terminal entrypoints',
      code: `${INSTALL_COMMAND}\n\nfundev           # Open the host installer\nfundev uninstall # Remove installed host integration files`,
      filename: 'Terminal',
    },
    {
      title: 'Normal usage inside the host',
      code: '/fundev your requirement\n/fundev Continue the current flow\n/fundev What is the next step right now?\n/fundev The core docs are approved. Continue.\n\nfundev: your requirement\nfundev: Continue the current flow\nfundev: Quality remediation is finished. Continue the current flow.',
      filename: 'Host Conversation',
    },
  ],
  troubleshootingTitle: 'Troubleshooting',
  troubleshootingBody: 'Most failures happen because the host did not reload the project files written by onboarding. First check that the project files exist, then verify the host was fully reopened and a fresh session was used.',
  troubleshootingSteps: [
    'Run fundev again and confirm the installer still recognizes the current host.',
    'Verify that the project-level and user-level surfaces reported by onboarding actually exist.',
    'Close the host completely, reopen the project, and start a fresh chat.',
    'Use a smoke prompt before trying the real requirement.',
    'If the host starts coding immediately, assume the current session did not reload the rules.',
  ],
  highlightsTitle: `${RELEASE_TAG} Release Highlights`,
  highlightsBody: 'The distribution, module, CLI, configuration, state, environment variables, skills, and host registrations all use Fundev.',
  highlightsCards: [
    { title: 'One Product and Package Name', body: 'The Python distribution, module, and sole terminal entry point use Fundev; installation provides only the fundev command.' },
    { title: 'One-Way Configuration Migration', body: 'Project configuration, current state, and environment variables use only Fundev names and never fall back to legacy names.' },
    { title: 'Host and Plugin Alignment', body: 'Skills, Agent/Command surfaces, plugin manifests, host triggers, and installation directories use Fundev.' },
    { title: 'Configuration Boundary', body: 'Fundev reads only current project configuration, state, and environment variables. It does not clean up or overwrite customized host files.' },
    { title: 'Docs and Website Alignment', body: 'Maintenance scripts, CI, deployment configuration, docs, website, brand images, demo video, and architecture diagrams use Fundev.' },
    { title: 'Historical Evidence Preserved', body: 'Existing release notes, historical change receipts, and genuine historical rendering fixtures remain unchanged; the repository slug and Pages path stay intact.' },
  ],
  smokeTitle: 'Smoke validation',
  smokeCode:
    '# slash hosts\n/fundev "Do not start coding. Reply only with SMOKE_OK and explain that you will do research first, then generate the three core docs, then wait for confirmation."\n\n# non-slash hosts\nfundev: Do not start coding. Reply only with SMOKE_OK and explain that you will do research first, then generate the three core docs, then wait for confirmation.',
};

function SectionShell({
  id,
  icon: Icon,
  label,
  title,
  body,
  children,
}: {
  id: string;
  icon: LucideIcon;
  label: string;
  title: string;
  body: string;
  children: React.ReactNode;
}) {
  return (
    <section id={id} className="scroll-mt-24 border-b border-border-default/70 pb-10 last:border-b-0 last:pb-0">
      <div className="mb-6 flex items-start gap-4">
        <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-border-default bg-bg-tertiary text-accent-blue">
          <Icon size={20} />
        </div>
        <div className="max-w-4xl">
          <p className="mb-2 text-xs font-mono uppercase tracking-[0.22em] text-accent-blue">{label}</p>
          <h2 className="mb-3 text-2xl font-bold tracking-tight text-text-primary sm:text-[2rem]">{title}</h2>
          <p className="text-[15px] leading-8 text-text-secondary">{body}</p>
        </div>
      </div>
      {children}
    </section>
  );
}

export function DocsPageContent({ locale = 'zh' }: { locale?: SiteLocale }) {
  const content = locale === 'en' ? enContent : zhContent;
  const homeHref = localizedPath(locale, '/');
  const stages = getWorkflowStages(locale);

  return (
    <main className="min-h-screen bg-bg-primary pt-14" id="main-content" lang={locale}>
      <section className="border-b border-border-muted bg-bg-primary">
        <div className="mx-auto w-full max-w-[1380px] px-4 py-14 sm:px-6 lg:px-8 lg:py-16">
          <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_340px]">
            <div className="max-w-[860px]">
              <div className="mb-5 flex flex-wrap items-center gap-2">
                <Badge variant="version">{content.heroKicker}</Badge>
                <Badge variant="certified">{RELEASE_TAG} · {locale === 'en' ? 'Released' : '已发布'}</Badge>
                <Badge variant="compatible">{locale === 'en' ? 'Bilingual' : '中英双语'}</Badge>
              </div>
              <h1 className="max-w-[900px] text-4xl font-bold leading-[1.08] tracking-tight text-text-primary sm:text-5xl lg:text-[3.5rem]">
                {content.heroTitle}
              </h1>
              <p className="mt-5 max-w-[760px] text-lg leading-8 text-text-secondary">{content.heroBody}</p>
              <div className="mt-8 flex flex-wrap gap-3">
                <Link
                  href="#first-minutes"
                  className="liquid-action-primary inline-flex items-center gap-2 rounded-xl px-5 py-3 text-sm font-semibold"
                >
                  {locale === 'en' ? 'Open the first 5 minutes' : '先看安装后 5 分钟'}
                  <ArrowRight size={16} />
                </Link>
                <Link
                  href="#install"
                  className="liquid-action-secondary inline-flex items-center gap-2 rounded-xl px-5 py-3 text-sm font-semibold"
                >
                  {locale === 'en' ? 'Open install guide' : '查看安装方式'}
                </Link>
                <Link
                  href={homeHref}
                  className="inline-flex items-center gap-2 rounded-xl border border-border-default px-5 py-3 text-sm font-semibold text-text-secondary transition-colors hover:bg-bg-tertiary hover:text-text-primary"
                >
                  {locale === 'en' ? 'Back to website' : '返回官网'}
                </Link>
              </div>
            </div>

            <div className="rounded-[24px] border border-border-default bg-bg-secondary p-5">
              <div className="mb-4 flex items-center justify-between gap-3">
                <div className="flex items-center gap-2 text-sm font-semibold text-text-primary">
                  <Sparkles size={16} className="text-accent-blue" />
                  {locale === 'en' ? 'Install command' : '安装指令'}
                </div>
                <Badge variant="default">{locale === 'en' ? 'First step' : '第一步'}</Badge>
              </div>
              <p className="mb-5 text-sm leading-7 text-text-secondary">
                {locale === 'en'
                  ? `Install Fundev ${RELEASE_VERSION} from PyPI, then run fundev to open the host installer.`
                  : `从 PyPI 安装 Fundev ${RELEASE_VERSION}，然后运行 fundev 打开宿主安装引导。`}
              </p>
              <div className="rounded-2xl border border-border-default bg-bg-primary p-4">
                <CopyCommand command={INSTALL_COMMAND} locale={locale} className="w-full" />
                <div className="mt-3">
                  <CodeBlock
                    locale={locale}
                    code={`${INSTALL_COMMAND}\n\nfundev`}
                    filename={locale === 'en' ? 'Install' : '安装'}
                    className="bg-bg-primary"
                  />
                </div>
              </div>
            </div>
          </div>

        </div>
      </section>

      <section className="mx-auto w-full max-w-[1380px] px-4 py-10 sm:px-6 lg:px-8 lg:py-14">
        <div className="grid gap-8 xl:grid-cols-[220px_minmax(0,860px)]">
          <aside className="hidden xl:block">
            <div className="sticky top-24 rounded-[24px] border border-border-default bg-bg-secondary p-4">
              <div className="mb-3 text-xs font-mono uppercase tracking-[0.18em] text-text-muted">
                {locale === 'en' ? 'Path' : '路径'}
              </div>
              <nav className="space-y-1.5">
                {content.sections.map((section) => {
                  const Icon = section.icon;
                  return (
                    <a
                      key={section.id}
                      href={`#${section.id}`}
                      className="flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm text-text-secondary transition-colors hover:bg-bg-tertiary hover:text-text-primary"
                    >
                      <Icon size={15} className="text-accent-blue" />
                      <span>{section.label}</span>
                    </a>
                  );
                })}
              </nav>
            </div>
          </aside>

          <div className="space-y-8">
            <SectionShell id="highlights" icon={Zap} label={content.sections[0].label} title={content.highlightsTitle} body={content.highlightsBody}>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                {content.highlightsCards.map((card) => (
                  <div key={card.title} className="rounded-2xl border border-border-default bg-bg-secondary p-5">
                    <h3 className="mb-2 text-base font-semibold text-text-primary">{card.title}</h3>
                    <p className="text-sm leading-7 text-text-secondary">{card.body}</p>
                  </div>
                ))}
              </div>
            </SectionShell>

            <SectionShell id="governance" icon={BookOpen} label={content.sections[1].label} title={content.governanceTitle} body={content.governanceBody}>
              <div className="grid gap-4 lg:grid-cols-2">
                {content.governanceCards.map((item) => (
                  <div key={item.title} className="rounded-2xl border border-border-default bg-bg-secondary p-5">
                    <h3 className="mb-2 text-base font-semibold text-text-primary">{item.title}</h3>
                    <p className="text-sm leading-7 text-text-secondary">{item.body}</p>
                  </div>
                ))}
              </div>
            </SectionShell>

            <SectionShell id="install" icon={Package} label={content.sections[2].label} title={content.installTitle} body={content.installBody}>
              <div className="grid gap-4 lg:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)]">
                <div className="rounded-2xl border border-border-default bg-bg-secondary p-5">
                  <h3 className="mb-4 text-lg font-semibold text-text-primary">{locale === 'en' ? 'Installation notes' : '安装说明'}</h3>
                  <ul className="space-y-3 text-sm leading-7 text-text-secondary">
                    {content.installBullets.map((bullet) => (
                      <li key={bullet} className="flex gap-3">
                        <span className="mt-2 h-1.5 w-1.5 rounded-full bg-accent-blue" />
                        <span>{bullet}</span>
                      </li>
                    ))}
                  </ul>
                </div>
                <CodeBlock locale={locale} code={content.installCode} filename={locale === 'en' ? 'Install Flow' : '安装流程'} />
              </div>
            </SectionShell>

            <SectionShell id="first-minutes" icon={Sparkles} label={content.sections[3].label} title={content.firstMinutesTitle} body={content.firstMinutesBody}>
              <div className="grid gap-4 lg:grid-cols-2">
                {content.firstMinutesCards.map((card) => (
                  <div key={card.title} className="rounded-2xl border border-border-default bg-bg-secondary p-5">
                    <h3 className="mb-3 text-lg font-semibold text-text-primary">{card.title}</h3>
                    <p className="mb-4 text-sm leading-7 text-text-secondary">{card.body}</p>
                    <ul className="space-y-2 text-sm text-text-secondary">
                      {card.bullets.map((bullet) => (
                        <li key={bullet} className="flex gap-2">
                          <Sparkles size={16} className="mt-1 text-accent-blue" />
                          <span>{bullet}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            </SectionShell>

            <SectionShell id="surfaces" icon={Boxes} label={content.sections[4].label} title={content.surfacesTitle} body={content.surfacesBody}>
              <div className="grid gap-4 lg:grid-cols-2">
                {content.surfaces.map((surface) => (
                  <div key={surface.title} className="rounded-2xl border border-border-default bg-bg-secondary p-5">
                    <h3 className="mb-3 text-lg font-semibold text-text-primary">{surface.title}</h3>
                    <p className="mb-4 text-sm leading-7 text-text-secondary">{surface.body}</p>
                    <ul className="space-y-2 text-sm text-text-secondary">
                      {surface.points.map((point) => (
                        <li key={point} className="flex gap-2">
                          <span className="mt-2 h-1.5 w-1.5 rounded-full bg-accent-blue" />
                          <span>{point}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            </SectionShell>

            <SectionShell id="triggers" icon={Command} label={content.sections[5].label} title={content.triggerTitle} body={content.triggerBody}>
              <div className="space-y-4">
                {content.triggerCards.map((card) => (
                  <div key={card.title} className="rounded-2xl border border-border-default bg-bg-secondary p-5">
                    <div className="mb-3 flex items-center justify-between gap-3">
                      <h3 className="text-lg font-semibold text-text-primary">{card.title}</h3>
                      <Badge variant={card.variant}>{card.variant === 'certified'
                        ? (locale === 'en' ? 'Slash command' : '斜杠命令')
                        : (locale === 'en' ? 'Text trigger' : '文本触发')}</Badge>
                    </div>
                    <div className="mb-4 rounded-xl border border-border-default bg-bg-primary px-4 py-3 font-mono text-sm text-accent-blue">{card.command}</div>
                    <p className="mb-4 text-sm leading-7 text-text-secondary">{card.note}</p>
                    <div className="flex flex-wrap gap-2">
                      {card.hosts.map((host) => (
                        <Badge key={host} variant="default" className="font-mono">{host}</Badge>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </SectionShell>

            <SectionShell id="hosts" icon={Terminal} label={content.sections[6].label} title={content.matrixTitle} body={content.matrixBody}>
              <div className="space-y-4">
                {HOST_MATRIX_GROUPS.map(({ key, hosts }) => (
                  <div key={key} className="rounded-2xl border border-border-default bg-bg-secondary p-5">
                    <div className="mb-5 flex items-center justify-between gap-3">
                      <h3 className="text-lg font-semibold text-text-primary">{HOST_CATEGORY_TITLES[key][locale]}</h3>
                      <Badge variant="version">{hosts.length}</Badge>
                    </div>
                    <div className="space-y-3">
                      {hosts.map((host) => {
                        const entry = hostTriggerLabel(host, locale);
                        return (
                          <div key={host.name} className="rounded-xl border border-border-default bg-bg-primary p-4">
                            <div className="mb-2 flex items-center justify-between gap-3">
                              <div className="font-mono text-sm text-text-primary">{host.name}</div>
                              <Badge variant={host.integration}>
                                {HOST_INTEGRATION_LABELS[host.integration][locale]}
                              </Badge>
                            </div>
                            <div className="mb-2 font-mono text-xs text-accent-blue">{hostFirstPrompt(host, locale)}</div>
                            {entry && <p className="mb-2 text-xs text-text-secondary">{entry}</p>}
                            <div className="text-sm leading-6 text-text-secondary [overflow-wrap:anywhere]">{host.protocol[locale]}</div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                ))}
              </div>
            </SectionShell>

            <SectionShell id="pipeline" icon={Workflow} label={content.sections[7].label} title={content.pipelineTitle} body={content.pipelineBody}>
              <div className="space-y-4">
                {stages.map((stage, index) => (
                  <div key={stage.id} className="grid gap-4 rounded-2xl border border-border-default bg-bg-secondary p-5 lg:grid-cols-[88px_minmax(0,1fr)]">
                    <div className="flex items-center gap-3 lg:block">
                      <div className="inline-flex h-12 w-12 items-center justify-center rounded-2xl border border-border-default bg-bg-tertiary font-mono text-sm text-accent-blue">
                        {String(index + 1).padStart(2, '0')}
                      </div>
                      {index < stages.length - 1 ? <div className="hidden h-10 w-px translate-x-6 bg-border-default lg:block" /> : null}
                    </div>
                    <div>
                      <h3 className="mb-2 text-lg font-semibold text-text-primary">{stage.label}</h3>
                      <p className="text-sm leading-7 text-text-secondary">{content.pipelineDescriptions[stage.id]}</p>
                    </div>
                  </div>
                ))}
              </div>
            </SectionShell>

            <SectionShell id="control" icon={RefreshCw} label={content.sections[8].label} title={content.controlTitle} body={content.controlBody}>
              <div className="grid gap-4 lg:grid-cols-3">
                {content.controlCards.map((card) => (
                  <div key={card.title} className="rounded-2xl border border-border-default bg-bg-secondary p-5">
                    <h3 className="mb-3 text-lg font-semibold text-text-primary">{card.title}</h3>
                    <p className="mb-4 text-sm leading-7 text-text-secondary">{card.body}</p>
                    <CodeBlock locale={locale} code={card.code} filename={locale === 'en' ? 'Control' : '控制'} />
                  </div>
                ))}
              </div>
            </SectionShell>

            <SectionShell id="operations" icon={FolderTree} label={content.sections[9].label} title={content.operationsTitle} body={content.operationsBody}>
              <div className="space-y-4">
                {content.operationsCards.map((card) => (
                  <div key={card.title} className="rounded-2xl border border-border-default bg-bg-secondary p-5">
                    <h3 className="mb-3 text-lg font-semibold text-text-primary">{card.title}</h3>
                    <p className="mb-4 text-sm leading-7 text-text-secondary">{card.body}</p>
                    <ul className="space-y-2 text-sm text-text-secondary">
                      {card.bullets.map((bullet) => (
                        <li key={bullet} className="flex gap-2">
                          <Search size={16} className="mt-1 text-accent-blue" />
                          <span>{bullet}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            </SectionShell>

            <SectionShell id="commands" icon={Package} label={content.sections[10].label} title={content.commandsTitle} body={content.commandsBody}>
              <p className="mb-4 text-sm">
                <a className="text-accent-blue hover:underline" href={`${GITHUB_REPO_URL}/blob/main/docs/INSTALL_OPTIONS.md`}>
                  {locale === 'en' ? 'Installation and upgrade guide' : '安装与升级指南'}
                </a>
              </p>
              <div className="space-y-4">
                {content.commands.map((command) => (
                  <div key={command.title} className="rounded-2xl border border-border-default bg-bg-secondary p-5">
                    <h3 className="mb-4 text-lg font-semibold text-text-primary">{command.title}</h3>
                    <CodeBlock locale={locale} code={command.code} filename={command.filename} />
                  </div>
                ))}
              </div>
            </SectionShell>

            <SectionShell id="troubleshooting" icon={LifeBuoy} label={content.sections[11].label} title={content.troubleshootingTitle} body={content.troubleshootingBody}>
              <div className="space-y-4">
                <div className="rounded-2xl border border-border-default bg-bg-secondary p-5">
                  <h3 className="mb-4 text-lg font-semibold text-text-primary">{locale === 'en' ? 'Troubleshooting order' : '排查顺序'}</h3>
                  <ol className="space-y-3 text-sm leading-7 text-text-secondary">
                    {content.troubleshootingSteps.map((step, index) => (
                      <li key={step} className="flex gap-3">
                        <span className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-full border border-border-default bg-bg-tertiary font-mono text-xs text-accent-blue">
                          {index + 1}
                        </span>
                        <span>{step}</span>
                      </li>
                    ))}
                  </ol>
                  <div className="mt-6 border-t border-border-default pt-6">
                    <h3 className="mb-4 text-lg font-semibold text-text-primary">{content.smokeTitle}</h3>
                    <CodeBlock locale={locale} code={content.smokeCode} filename={locale === 'en' ? 'Smoke test' : '安装自检'} />
                  </div>
                </div>
              </div>
            </SectionShell>
          </div>
        </div>
      </section>
    </main>
  );
}
