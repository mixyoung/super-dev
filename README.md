# Fundev

<div align="center">

<img src="docs/assets/fundev-logo.png" alt="Fundev 品牌封面、宿主适配和九阶段开发流程" width="100%">

### 令人快乐的AI研发驾驭工具

手把手带你走过专业研发流水线的每一步

[![MIT 许可证](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/downloads/)
[![类型检查](https://img.shields.io/badge/type%20checks-mypy-success)](https://mypy-lang.org/)
[![代码检查](https://img.shields.io/badge/lint-ruff-success)](https://docs.astral.sh/ruff/)
[![持续集成与巡检](https://img.shields.io/badge/Actions-CI%20%26%20Watcher-brightgreen)](https://github.com/mixyoung/fundev/actions)

[English](README_EN.md) | 简体中文

</div>

## 简介与版本

Fundev 在 DeepSeek Harness、Claude Code、Codex 等宿主内提供研发流程治理。宿主负责模型与执行，Fundev 负责文档、阶段门禁、质量验证和交付证据。

`3.0.1` 提供基于 React 的 Web 控制台。默认从 [PyPI](https://pypi.org/project/fundev/3.0.1/) 安装，同一版本的制品和校验文件也可在 [GitHub Release v3.0.1](https://github.com/mixyoung/fundev/releases/tag/v3.0.1) 查看。

- [3.0.1 版本说明](docs/releases/3.0.1.md)
- [3.0.0 版本说明](docs/releases/3.0.0.md)
- [流水线与巡检动态](https://github.com/mixyoung/fundev/actions)
- 参与本仓库开发前，请阅读 [贡献指南](CONTRIBUTING.md) 与 [项目演进与贡献准则](docs/CONTRIBUTION_POLICY.md)；这些规则不改变普通用户的使用方式。

## 项目介绍

Fundev 不是另一套命令集合或脚手架壳，也不是独立的模型服务。它把宿主已有的推理、搜索和编码能力组织成稳定、清晰、可审计的商业软件交付流程。

- **宿主负责执行**：模型调用、联网研究、代码生成、终端命令和文件修改。
- **Fundev 负责治理**：管理三份核心文档、工作流与确认门，核对设计约束、质量门禁及交付标准，并保留审计证据。

它重点解决“宿主会写代码，但交付过程不稳定”的问题：

- 把需求整理为可追踪的文档、规范、任务清单和交付清单。
- 用固定阶段与确认门组织开发，支持中断恢复、已有项目迭代和正式返工。
- 在相应开发阶段完成安全、界面、测试与发布检查。
- 让 27 个 CLI、IDE 和桌面宿主共享同一套项目优先的接入与交付标准。

## 核心功能

### 1. 可恢复的工作流与确认门

- 新项目：`research -> docs -> docs_confirm -> spec -> frontend -> preview_confirm -> backend -> quality -> delivery`。
- 已有项目：先完成 `baseline -> baseline_confirm`，再进入差量研究、三份核心文档与后续阶段。
- 三份核心文档和前端预览设有明确的确认门。文档、预览、界面改版、架构返工和质量整改留在同一状态机中。
- `new / evolve / variant / patch / resume` 覆盖新建、迭代、派生、修复与恢复；`.fundev/SESSION_BRIEF.md` 和工作流状态保存恢复依据。
- JAM 冲刺模式保留研究、三份核心文档、文档确认和规范，随后进入前后端一体化冲刺，不另设预览确认门。

### 2. 三份核心文档、规范与专家协作

| 产物 | 主要内容 |
| --- | --- |
| 产品需求文档（PRD） | 用户画像、功能矩阵、验收标准、竞品研究与商业规则 |
| 技术架构文档 | 系统架构、数据模型、接口契约、安全策略与部署方案 |
| 界面设计文档（UI/UX） | 设计令牌、页面骨架、组件清单、交互状态与响应式策略 |
| 规范与任务清单 | 已确认文档对应的实施范围、任务和验证要求 |

11 个领域专家覆盖产品、项目管理、架构、界面设计、用户体验、安全、开发、数据库、质量、运维和根因分析。每个专家都有适用条件、输入输出、权限边界、证据和交接约定，并按阶段获得知识与规则。同一模型切换角色仍属于自检。

<details>
<summary>查看 11 位专家及其参与阶段</summary>

| 专家标识 | 角色 | 参与阶段 |
| --- | --- | --- |
| PRODUCT | 产品负责人 | baseline, research, docs_confirm, preview_confirm, quality, delivery, polish |
| PM | 产品经理 | research, docs, docs_confirm, spec, build_fullstack |
| ARCHITECT | 系统架构师 | baseline, research, docs, spec, backend, build_fullstack |
| UI | 界面设计师 | docs, frontend, preview_confirm, build_fullstack, polish |
| UX | 交互设计师 | docs, frontend, preview_confirm, polish |
| SECURITY | 安全工程师 | quality |
| CODE | 开发工程师 | baseline, spec, frontend, backend, build_fullstack |
| DBA | 数据库工程师 | backend |
| QA | 质量工程师 | frontend, backend, quality, delivery, build_fullstack, polish |
| DEVOPS | 运维工程师 | delivery |
| RCA | 根因分析师 | quality |

</details>

缺陷修复使用轻量补丁路径，仍记录现象、复现条件、影响范围和回归风险；分析阶段默认排除 `.venv`、`site-packages`、`node_modules` 等非项目源码目录。

### 3. 知识驱动治理

- 从项目 `knowledge/` 检索与当前需求相关的架构、安全、设计、测试、运维等本地知识。
- 通过 L1 索引、L2 文件内容和 L3 段落引用逐层加载，控制模型上下文用量。
- 匹配到的标准、场景包和检查清单可用于三份核心文档、规范和实现阶段。已有知识包缓存可继续使用。
- 支持把宿主联网研究与本地知识结合；知识使用跟踪为后续权重优化提供依据。

### 4. 界面设计契约与前端运行验证

- 119 套配色、39 个组件库、17 套字体预设，覆盖 11 个前端技术栈和 10 个行业方向。
- 冻结色阶、排版、间距、阴影、动效、组件状态和页面骨架，并覆盖暗色、响应式与无障碍要求。
- `output/*-uiux.md`、`output/*-ui-contract.json` 和 `output/frontend/design-tokens.css` 共同记录界面设计契约。
- 界面审查、前端运行验证、质量门禁、交付证据包和发布就绪检查共同核对源码和运行结果是否符合契约。

### 5. 质量门禁与可审计交付

- 使用 YAML 声明式规则和 `default / balanced / enterprise` 策略，检查规范质量及其与代码的一致性。
- 覆盖无障碍、性能预算、安全与架构红队审查，并给出按优先级排序的修复建议。
- `product-audit` 区分“流水线走完”和“范围真正完成”，把范围缺口交给质量整改与发布判断。
- 结合交付证据包（`proof-pack`）、交付清单、追溯矩阵、前端运行证据和发布就绪检查（`release readiness`）核对交付结果。

### 6. 宿主接入与维护边界

- 统一接入 12 个 CLI、9 个 IDE 和 6 个桌面助手，默认先写项目级接入面，用户级或全局面需显式选择。
- 安装器与诊断报告提供宿主推荐、首句提示、重启要求、宿主就绪状态和修复指引，并支持预演（`--dry-run`）、稳定宿主筛选及自定义路径。
- 在真实宿主中提交首句提示，并用运行证据验收接入结果。
- `doctor / review / quality / release / spec / task` 等保留为维护面，不作为普通用户的日常开发入口。

## 5 分钟上手

先完成下方安装，然后在目标项目根目录启动接入：

```bash
cd /your/projects/folder
fundev
```

1. 在安装器中选择目标宿主，默认写入项目级接入面；只有明确需要跨项目复用时才增加用户级或全局面。
2. 打开接入后自检指南 `output/maintenance/host-onboard-smoke-*.md`，复制“标准流第一句”或“比赛流第一句”，并查看接入后自检、框架焦点和官方工作流检查。
3. 回到宿主发送首句提示。以接入后自检指南列出的入口为准，常见入口见下方。

```text
/fundev your requirement
fundev: your requirement
/fundev-jam your competition brief
```

4. 确认首次回复进入需求研究（`research`），并在三份核心文档完成后等待确认。已有项目应先完成基线确认，恢复工作时直接在宿主里说“继续当前流程”。

终端主要负责宿主接入、启动 Web 控制台和卸载。需求、文档、确认、编码与交付都回到宿主。清理前可运行 `fundev uninstall --dry-run` 查看范围。

## 安装

### 首次安装

要求 Python 3.10+，并已安装 `uv`。

从 [PyPI](https://pypi.org/project/fundev/) 安装 Fundev。

```bash
uv tool install fundev
```

用 `fundev --version` 核对安装版本，再按“5 分钟上手”完成项目接入。Windows、macOS 和 Linux 使用同一个 `fundev` 入口。macOS 和 Linux 用户安装 Fundev 后，也可从仓库运行 `install.sh` 打开宿主接入向导。

### 依赖边界与可选初始化

`uv` 会安装 Fundev 自己的 Python 依赖，包括 `rich`、`pyyaml`、`ddgs`、`requests`、`fastapi` 和 `uvicorn`。

它不会替用户安装宿主软件、Node.js、Docker、数据库或项目业务依赖，也不会准备宿主账号登录、联网权限和浏览器能力。

如需在接入前显式初始化项目契约：

```bash
fundev init my-project --platform web --frontend next --backend node
```

这会生成 `.fundev/WORKFLOW.md` 和 `output/*-bootstrap.md`，固定初始化规范、触发方式和阶段顺序。

切换安装来源、GitHub 源码备选与本地开发见[安装方式](docs/INSTALL_OPTIONS.md)。更新范围、备份与恢复见[更新边界与恢复](docs/FORK_UPDATES.md)。

DeepSeek Harness 可选装 [DSH 插件](docs/DSH_PLUGIN.md)，在同一会话使用原生命令、写入门禁和只读状态工具。

## 本地 Web 控制台

在项目根目录运行：

```bash
fundev web
```

默认访问 `http://127.0.0.1:7890`；端口被占用时会自动递增探测。服务在当前终端前台运行，使用期间需保持终端开启，按 `Ctrl+C` 或关闭窗口会停止服务。

```bash
# 通过命令行选项指定地址和端口
fundev web --host 127.0.0.1 --port 8080

# 通过环境变量为本次启动指定端口
FUNDEV_API_PORT=8080 fundev web
```

在控制台可查看以下内容。

1. 当前工作流阶段，以及三份核心文档和前端预览的确认状态。
2. 待审文档、专家目录和运行产物，以及已生成的界面审查和红队审查结果。
3. 项目交付证据的就绪状态，以及报告和证据路径。

## 系统如何工作

1. 用户在项目目录运行 `fundev`，安装引导把规则、技能（Skill）和适用的命令映射写入目标宿主。
2. 用户通过宿主支持的 `/fundev`、`fundev:` 或对应技能入口提出需求。
3. 宿主进入 Fundev 流程，读取相关知识，由 11 个专家按阶段约束产物。
4. 宿主负责研究、推理、编码和实际执行。Fundev 统一维护工作流状态、确认门和恢复规则。
5. 标准流水线先进行核心文档确认，之后进入规范生成，形成变更提案和任务清单。前端项目经过前端运行验证与预览确认后，再进入后端、测试和交付。
6. 项目状态与证据落在 `.fundev/` 和 `output/`，质量报告和交付产物可通过本地 CLI 生成或刷新。

## 架构概览

Fundev 由五个职责面协同：宿主接入、合同与编排核心、知识与专家注入、生成与实现指导、验证与交付审计。每张静态图都保留 Archify JSON 图源和可交互 HTML。

### 系统高阶流转架构

展示用户、宿主工具、编排引擎与最终产物之间的关系。

[交互原图](https://github.com/mixyoung/fundev/blob/main/docs/assets/architecture/system-overview.html) · [Archify 图源](https://github.com/mixyoung/fundev/blob/main/docs/assets/architecture/system-overview.archify.json)

![系统高阶流转架构](docs/assets/architecture/system-overview.png)

### 标准九阶段核心工作流

展示每次宿主触发后的阶段推进、确认门与恢复路径。

[交互原图](https://github.com/mixyoung/fundev/blob/main/docs/assets/architecture/pipeline-12-phase.html) · [Archify 图源](https://github.com/mixyoung/fundev/blob/main/docs/assets/architecture/pipeline-12-phase.archify.json)

![标准九阶段核心工作流](docs/assets/architecture/pipeline-12-phase.png)

### 核心模块调用拓扑

展示 `fundev` 下核心源码目录的职责边界和调用关系。

[交互原图](https://github.com/mixyoung/fundev/blob/main/docs/assets/architecture/module-topology.html) · [Archify 图源](https://github.com/mixyoung/fundev/blob/main/docs/assets/architecture/module-topology.archify.json)

![核心模块调用拓扑](docs/assets/architecture/module-topology.png)

## 宿主接入矩阵

首选宿主为 DeepSeek Harness（DSH），接入等级为**兼容**。此前在 DSH 0.2.3-alpha.4 桌面版验证了插件加载、原生命令、写入门禁、回执，以及从需求研究到文档生成的流程。遮挡窗口场景及计算机操作授权的复核仍受阻。[2.7.1 发布说明](docs/releases/2.7.1.md)

当前公开矩阵为 12 个 CLI、9 个 IDE 和 6 个桌面助手，共 27 个宿主。默认采用项目优先接入。`Codex` 与 `Codex CLI`、`Claude` 与 `Claude Code` 分别作为不同宿主处理。

- **已认证**：已完成针对该宿主的专门适配。
- **兼容**：接入链路完整，仍需更多长期运行验证。
- **实验性**：可接入试用，仍需更广泛的真实项目验证。

公开宿主名称为 Grok Build，终端版本为 Grok Build TUI。`cursor` / `cursor-cli` 内部标识、`.cursor/` 配置路径与现有 `agent` 自动化保持兼容。

完整清单、逐宿主触发方式、重启要求和接入面说明不在主页重复维护：

- [统一接入宿主矩阵](docs/HOST_MATRIX.md)
- [宿主使用指南](docs/HOST_USAGE_GUIDE.md)
- [宿主接入面说明](docs/HOST_INSTALL_SURFACES.md)

## 社群

<div align="center">

<img src="docs/assets/fundev-community-qr.jpg" alt="Fundev AI 技术交流微信群和飞书群二维码" width="420">

扫码加入 Fundev AI 技术交流微信群或飞书群。

</div>

## 关键文档

- [文档总览](docs/README.md)
- [快速开始](docs/QUICKSTART.md)
- [安装方式](docs/INSTALL_OPTIONS.md)
- [工作流指南](docs/WORKFLOW_GUIDE.md)
- [集成指南](docs/INTEGRATION_GUIDE.md)
- [宿主使用指南](docs/HOST_USAGE_GUIDE.md)
- [宿主能力审计](docs/HOST_CAPABILITY_AUDIT.md)
- [宿主运行时验收矩阵](docs/HOST_RUNTIME_VALIDATION.md)
- [产品审查](docs/PRODUCT_AUDIT.md)
- [外部参考知识库看板](docs/references/README.md)
- [当前版本 3.0.1 说明](docs/releases/3.0.1.md) · [历史版本 3.0.0 说明](docs/releases/3.0.0.md)
- [贡献指南](CONTRIBUTING.md) 与 [项目演进与贡献准则](docs/CONTRIBUTION_POLICY.md)

## 许可证

[MIT](LICENSE)
