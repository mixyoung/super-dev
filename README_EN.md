# Fundev

<div align="center">

<img src="docs/assets/fundev-cover-en.png" alt="Fundev cover, host integrations, and the nine-stage development workflow" width="100%">

### A joyful way to guide AI development

Step-by-step guidance through a professional development workflow

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/downloads/)
[![Type Checks](https://img.shields.io/badge/type%20checks-mypy-success)](https://mypy-lang.org/)
[![Lint](https://img.shields.io/badge/lint-ruff-success)](https://docs.astral.sh/ruff/)
[![CI / Actions](https://img.shields.io/badge/Actions-CI%20%26%20Watcher-brightgreen)](https://github.com/mixyoung/fundev/actions)

[简体中文](README.md) | English

</div>

## Introduction and Version

Fundev brings governed software delivery to hosts such as DeepSeek Harness, Claude Code, and Codex. The host supplies the model and executes the work. Fundev supplies documents, stage gates, quality checks, and delivery evidence.

`3.0.1` ships a React-based Web Console. Install from [PyPI](https://pypi.org/project/fundev/3.0.1/) by default. The same release artifacts and checksums are also available from [GitHub Release v3.0.1](https://github.com/mixyoung/fundev/releases/tag/v3.0.1).

- [3.0.1 release notes](docs/releases/3.0.1.md)
- [3.0.0 release notes](docs/releases/3.0.0.md)
- [CI and inspection runs](https://github.com/mixyoung/fundev/actions)
- Before contributing to this repository, read the [contribution guide](CONTRIBUTING.md) and [repository evolution policy](docs/CONTRIBUTION_POLICY.md). These rules do not change the end-user workflow.

## What Is Fundev

Fundev is not another command collection, scaffolding shell, or standalone model service. It turns a host's existing reasoning, research, and coding capabilities into a consistent, transparent, and auditable delivery process for commercial software.

- **The host executes**: model inference, web research, code generation, terminal commands, and file edits.
- **Fundev governs** the three core documents, workflow, and approval gates. It checks design constraints, quality gates, and delivery standards, and retains audit evidence.

It addresses the gap between writing code and delivering reliably:

- Turns requirements into traceable documents, a specification, a task list, and a delivery manifest.
- Organizes work around explicit stages and approval gates, with support for resume, existing projects, and governed rework.
- Runs security, interface, testing, and release checks at the relevant stages.
- Gives 27 CLI, IDE, and desktop hosts the same project-first onboarding and delivery standards.

## Core Features

### 1. Resumable Workflows and Approval Gates

- New work: `research -> docs -> docs_confirm -> spec -> frontend -> preview_confirm -> backend -> quality -> delivery`.
- Existing projects: complete `baseline -> baseline_confirm` before delta research, the three core documents, and later stages.
- Document and frontend-preview approvals are explicit gates. Document changes, preview changes, UI redesign, architecture rework, and quality remediation stay in one state machine.
- `new / evolve / variant / patch / resume` cover greenfield work, iteration, derivatives, fixes, and recovery. `.fundev/SESSION_BRIEF.md` and the workflow state provide the recovery context.
- JAM sprint mode retains research, the three core documents, document approval, and the specification, then moves into an integrated full-stack sprint without a separate preview gate.

### 2. Three Core Documents, Specification, and Expert Collaboration

| Artifact | Primary content |
| --- | --- |
| Product requirements document (PRD) | User profiles, feature matrix, acceptance criteria, competitive research, and business rules |
| Technical architecture document | System architecture, data models, API contracts, security strategy, and deployment plan |
| Interface design document (UI/UX) | Design tokens, page skeletons, component inventory, interaction states, and responsive behavior |
| Specification and task list | Implementation scope, tasks, and verification derived from the approved documents |

Eleven domain experts cover product, project management, architecture, interface design, user experience, security, engineering, databases, quality, operations, and root-cause analysis. Each has guidelines for applicability, inputs, outputs, authority limits, evidence, and handoff, with knowledge and rules supplied by stage. Switching roles within one model remains self-review.

<details>
<summary>View the 11 experts and their stages</summary>

| Expert ID | Role | Stages |
| --- | --- | --- |
| PRODUCT | Product Lead | baseline, research, docs_confirm, preview_confirm, quality, delivery, polish |
| PM | Product Manager | research, docs, docs_confirm, spec, build_fullstack |
| ARCHITECT | System Architect | baseline, research, docs, spec, backend, build_fullstack |
| UI | Interface Designer | docs, frontend, preview_confirm, build_fullstack, polish |
| UX | Interaction Designer | docs, frontend, preview_confirm, polish |
| SECURITY | Security Engineer | quality |
| CODE | Software Engineer | baseline, spec, frontend, backend, build_fullstack |
| DBA | Database Architect | backend |
| QA | Quality Assurance | frontend, backend, quality, delivery, build_fullstack, polish |
| DEVOPS | DevOps Engineer | delivery |
| RCA | Root Cause Analyst | quality |

</details>

Bug fixes use a lightweight patch path that still records symptoms, reproduction conditions, blast radius, and regression risk. Analysis excludes non-source directories such as `.venv`, `site-packages`, and `node_modules` by default.

### 3. Knowledge-Driven Governance

- Retrieves relevant local architecture, security, design, testing, operations, and other domain knowledge from the project's `knowledge/` directory.
- Loads L1 indexes, L2 files, and L3 passages progressively to manage model context usage.
- Carries matched standards, scenario packs, and checklists into the three core documents, specification, and implementation. Existing knowledge-bundle caches can be reused.
- Combines host-side web research with local knowledge, while usage tracking informs later knowledge weighting.

### 4. Interface Design Contracts and Frontend Runtime Verification

- 119 color palettes, 39 component libraries, and 17 typography presets across 11 frontend stacks and 10 industry directions.
- Freezes color scales, typography, spacing, shadows, motion, component states, and page skeletons, including dark mode, responsive behavior, and accessibility.
- `output/*-uiux.md`, `output/*-ui-contract.json`, and `output/frontend/design-tokens.css` record the interface design contract.
- Interface reviews, frontend runtime verification, quality gates, delivery evidence packs, and release readiness checks compare source code and runtime results against the contract.

### 5. Quality Gates and Auditable Delivery

- Uses declarative YAML rules and `default / balanced / enterprise` policies to check specification quality and consistency with the code.
- Accessibility, performance budgets, and security/architecture red-team review, with prioritized remediation guidance.
- `product-audit` distinguishes a completed pipeline from a completed scope and feeds scope gaps into remediation and release decisions.
- Delivery evidence packs (`proof-pack`), delivery manifests, traceability matrices, frontend runtime evidence, and release readiness checks (`release readiness`) support delivery verification.

### 6. Host Onboarding and Maintenance Boundaries

- Onboards 12 CLI hosts, 9 IDE hosts, and 6 desktop assistants through one matrix. Project surfaces come first; user-level or global surfaces require an explicit choice.
- The installer and diagnostics provide host recommendations, first prompts, restart requirements, host readiness, and repair guidance, with preview (`--dry-run`), stable-only, and custom-path options.
- Installed does not mean verified. Acceptance requires a real host trigger and runtime evidence.
- `doctor / review / quality / release / spec / task` remain maintenance surfaces rather than everyday end-user commands.

## 5-Minute Start

Complete the installation below, then start onboarding from the target project root:

```bash
cd /your/projects/folder
fundev
```

1. Select the target hosts in the installer. Project-level surfaces are the default; add user-level or global surfaces only when you explicitly want them shared across projects.
2. Open the post-onboarding check guide at `output/maintenance/host-onboard-smoke-*.md`. Copy the first prompt for the standard workflow or JAM sprint and review the onboarding, framework, and official workflow checks.
3. Send that prompt in the host. Follow the entry listed in the post-onboarding check guide. Common entries are shown below.

```text
/fundev your requirement
fundev: your requirement
/fundev-jam your competition brief
```

4. Confirm that the first response starts requirement research (`research`) and waits for approval once the three core documents are ready. Existing projects must complete baseline approval first. To resume, ask the host to continue the current workflow.

Use the terminal to onboard hosts, start the Web Console, or uninstall Fundev. Requirements, documents, approvals, coding, and delivery stay in the host. Run `fundev uninstall --dry-run` to preview cleanup.

## Install

### First-Time Installation

Python 3.10+ and `uv` are required.

Install Fundev from [PyPI](https://pypi.org/project/fundev/).

```bash
uv tool install fundev
```

Run `fundev --version` to verify the installed version, then follow the 5-minute start to onboard a project. Windows, macOS, and Linux all use the `fundev` entry point. After installing Fundev on macOS or Linux, you can also run the repository’s `install.sh` to open the host onboarding wizard.

### Dependency Boundaries and Optional Initialization

`uv` installs Fundev's own Python dependencies, including `rich`, `pyyaml`, `ddgs`, `requests`, `fastapi`, and `uvicorn`.

It does not install host applications, Node.js, Docker, databases, or project-specific dependencies. It also does not provide host accounts, sign-in state, network permission, or browser capabilities.

To initialize the project contract explicitly before onboarding:

```bash
fundev init my-project --platform web --frontend next --backend node
```

This generates `.fundev/WORKFLOW.md` and `output/*-bootstrap.md`, fixing the initialization rules, trigger method, and stage order.

See [installation options](docs/INSTALL_OPTIONS.md) for switching sources, the GitHub source alternative, and local development. See [update boundaries and recovery](docs/FORK_UPDATES.md) for refresh scope, backups, and recovery.

For DeepSeek Harness, the optional [DSH plugin](docs/DSH_PLUGIN.md) adds native commands, Core write gates and the read-only `fundev_status` tool.

## Local Web Console

Run this command from the project root:

```bash
fundev web
```

The default address is `http://127.0.0.1:7890`; occupied ports are incremented automatically. The service runs in the foreground, so keep the terminal open while using it. Pressing `Ctrl+C` or closing the window stops the service.

```bash
# Use explicit command-line options
fundev web --host 127.0.0.1 --port 8080

# Or set the port for this command
FUNDEV_API_PORT=8080 fundev web
```

The Web Console displays the following information.

1. The current workflow stage and approval status for the three core documents and frontend preview.
2. Documents awaiting review, the expert directory, run artifacts, and available interface and red-team review results.
3. Readiness of project delivery evidence, along with report and evidence paths.

## How It Works

1. The user runs `fundev` in the project directory. The onboarding wizard writes rules, skills, and applicable command mappings to the selected hosts.
2. The user submits a requirement through the host's supported `/fundev`, `fundev:`, or skill entry.
3. The host enters the Fundev flow, reads relevant knowledge, and receives stage-specific constraints from the 11 experts.
4. The host handles research, reasoning, coding, and execution. Fundev owns workflow state, approval gates, and recovery rules.
5. In the standard workflow, core document approval comes before specification creation, which produces the change proposal and task list. Projects with a frontend go through frontend runtime verification and preview approval before backend work, testing, and delivery.
6. Project state and evidence live in `.fundev/` and `output/`; the local CLI can generate or refresh quality reports and delivery artifacts.

## Architecture Overview

Fundev has five cooperating responsibility areas: host onboarding, contracts and orchestration, knowledge and expert injection, generation and implementation guidance, and verification and delivery audit.

### System Flow Architecture

Shows the relationships among users, host tools, the orchestration engine, and final artifacts.

[Interactive diagram](https://github.com/mixyoung/fundev/blob/main/docs/assets/architecture/system-overview.html) · [Archify source](https://github.com/mixyoung/fundev/blob/main/docs/assets/architecture/system-overview.archify.json)

![System flow architecture](docs/assets/architecture/en/system-overview.png)

### Standard Nine-Stage Workflow

Shows stage progression, approval gates, and recovery after each host trigger.

[Interactive diagram](https://github.com/mixyoung/fundev/blob/main/docs/assets/architecture/pipeline-12-phase.html) · [Archify source](https://github.com/mixyoung/fundev/blob/main/docs/assets/architecture/pipeline-12-phase.archify.json)

![Standard nine-stage workflow](docs/assets/architecture/en/pipeline-12-phase.png)

### Core Module Topology

Shows the responsibility boundaries and call relationships among the core source directories under `fundev`.

[Interactive diagram](https://github.com/mixyoung/fundev/blob/main/docs/assets/architecture/module-topology.html) · [Archify source](https://github.com/mixyoung/fundev/blob/main/docs/assets/architecture/module-topology.archify.json)

![Core module topology](docs/assets/architecture/en/module-topology.png)

## Unified Host Matrix

DeepSeek Harness (DSH) is the first recommended host and has a **Compatible** integration rating. Plugin loading, native commands, write gates, receipts, and the workflow from requirement research to document creation were verified on DSH 0.2.3-alpha.4 Desktop. Checks for obscured windows and Computer Use authorization remain blocked. [2.7.1 release notes](docs/releases/2.7.1.md)

The current public matrix contains 12 CLI hosts, 9 IDE hosts, and 6 desktop assistants: 27 in total. Project-first onboarding is the default. `Codex` and `Codex CLI` are separate hosts, as are `Claude` and `Claude Code`.

- **Certified**: tailored to the host's capabilities.
- **Compatible**: complete integration path, with more long-term runtime validation still needed.
- **Experimental**: available for evaluation, with broader real-project validation still needed.

The public host name is Grok Build, and the terminal version is Grok Build TUI. The `cursor` / `cursor-cli` internal identifiers, `.cursor/` configuration paths, and existing `agent` automations remain compatible.

The full inventory, per-host triggers, restart requirements, and integration surfaces are maintained in one place rather than duplicated here:

- [Unified host matrix](docs/HOST_MATRIX.md)
- [Host usage guide](docs/HOST_USAGE_GUIDE.md)
- [Host integration surfaces](docs/HOST_INSTALL_SURFACES.md)

## Community

<div align="center">

<img src="docs/assets/fundev-community-qr.jpg" alt="QR codes for the Fundev AI technical community on WeChat and Feishu" width="420">

Scan a QR code to join the Fundev AI technical community on WeChat or Feishu.

</div>

## Documentation

- [Documentation overview](docs/README.md)
- [Quick start](docs/QUICKSTART.md)
- [Installation options](docs/INSTALL_OPTIONS.md)
- [Workflow guide](docs/WORKFLOW_GUIDE_EN.md)
- [Integration guide](docs/INTEGRATION_GUIDE.md)
- [Host usage guide](docs/HOST_USAGE_GUIDE.md)
- [Host capability audit](docs/HOST_CAPABILITY_AUDIT.md)
- [Host runtime validation matrix](docs/HOST_RUNTIME_VALIDATION.md)
- [Product audit](docs/PRODUCT_AUDIT.md)
- [External reference knowledge board](docs/references/README.md)
- [Current 3.0.1 release notes](docs/releases/3.0.1.md) · [Historical 3.0.0 release notes](docs/releases/3.0.0.md)
- [Contribution guide](CONTRIBUTING.md) and [repository evolution policy](docs/CONTRIBUTION_POLICY.md)

## License

[MIT](LICENSE)
