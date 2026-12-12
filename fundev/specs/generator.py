"""
Spec-Driven Development 生成器

开发：Excellent（11964948@qq.com）
功能：从需求或 PRD 自动生成规范和变更提案
作用：辅助用户快速创建 SDD 文档
创建时间：2025-12-30
"""

import re
from pathlib import Path

from .manager import ChangeManager, SpecManager
from .models import (
    Change,
    ChangeStatus,
    DeltaType,
    Proposal,
    Requirement,
    Scenario,
    SpecDelta,
    Task,
    TaskStatus,
)


class SpecGenerator:
    """规范生成器 - 从需求自动生成规范"""

    def __init__(self, project_dir: Path | str):
        """初始化生成器"""
        self.project_dir = Path(project_dir).resolve()
        self.spec_manager = SpecManager(self.project_dir)
        self.change_manager = ChangeManager(self.project_dir)

    @staticmethod
    def render_confirmed_change(
        change_id: str,
        documents: dict[str, str],
        tech_stack: dict,
        document_digest: str,
    ) -> dict[str, str]:
        """Render real document requirements with existing Spec/Task models.

        This pure renderer grants no approval and writes nothing. The calling
        Core entry must check the current work item and document confirmation.
        Ambiguous prose is left for document revision rather than invented here.
        """
        import yaml

        sections: list[tuple[str, list[str]]] = []
        active = False
        title = ""
        body: list[str] = []
        for line in documents["prd"].splitlines():
            if line.startswith("## "):
                if title:
                    sections.append((title, body))
                    title, body = "", []
                active = bool(
                    re.search(r"功能需求|核心功能|需求列表|requirements|features", line, re.I)
                )
            elif active and line.startswith("### "):
                if title:
                    sections.append((title, body))
                title, body = line[4:].strip(), []
            elif active and title:
                body.append(line)
        if title:
            sections.append((title, body))
        if not sections:
            raise ValueError("已确认PRD缺少可核对的功能需求段；请在原文档门修订并重新确认。")

        requirements: list[Requirement] = []
        dependencies: dict[str, list[str]] = {}
        titles: dict[str, str] = {}
        for index, (heading, lines) in enumerate(sections, 1):
            match = re.match(r"(?:Requirement:|需求[:：])\s*(\S+)", heading, re.I)
            match = match or re.match(r"([A-Za-z][A-Za-z0-9_-]*-\d+)\b", heading)
            name = match.group(1) if match else f"REQ-{index:03}"
            if name in titles:
                raise ValueError(f"已确认PRD存在重复需求编号：{name}")
            scenarios: list[Scenario] = []
            current: dict[str, str] = {}
            deps: list[str] = []
            descriptive: list[str] = []
            for line in lines:
                scenario = re.match(
                    r"^\s*[-*]?\s*(GIVEN|WHEN|THEN|前置条件|触发条件|预期结果)(?:\s*[:：]\s*|\s+)(.+)$",
                    line,
                    re.I,
                )
                dependency = re.match(
                    r"^\s*[-*]?\s*(?:Depends on|依赖)\s*[:：]\s*(.+)$", line, re.I
                )
                if dependency:
                    deps = [
                        part.strip(" `")
                        for part in re.split(r"[,，、\s]+", dependency[1])
                        if part.strip(" `").lower() not in {"", "none", "无"}
                    ]
                if scenario:
                    key = {
                        "given": "given",
                        "when": "when",
                        "then": "then",
                        "前置条件": "given",
                        "触发条件": "when",
                        "预期结果": "then",
                    }[scenario[1].lower()]
                    if key == "given" and current:
                        if set(current) != {"given", "when", "then"}:
                            raise ValueError(f"需求{name}的场景不完整。")
                        scenarios.append(Scenario(**current))
                        current = {}
                    current[key] = scenario[2].strip()
                elif not dependency and not re.match(r"^####\s*(?:Scenario|场景)", line, re.I):
                    descriptive.append(line)
            if current:
                if set(current) != {"given", "when", "then"}:
                    raise ValueError(f"需求{name}的场景不完整。")
                scenarios.append(Scenario(**current))
            if not scenarios:
                raise ValueError(f"需求{name}缺少明确GIVEN/WHEN/THEN场景；不生成空壳Spec。")
            description = "\n".join(descriptive).strip() or heading
            requirements.append(
                Requirement(name=name, description=description, scenarios=scenarios)
            )
            titles[name], dependencies[name] = heading, deps
        names = set(titles)
        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(name: str) -> None:
            if name in visiting:
                raise ValueError("已确认需求的依赖存在循环。")
            if name in visited:
                return
            visiting.add(name)
            for dependency in dependencies[name]:
                if dependency not in names:
                    raise ValueError(f"需求{name}引用了不存在的依赖：{dependency}")
                visit(dependency)
            visiting.remove(name)
            visited.add(name)

        for name in titles:
            visit(name)
        frontend = str(tech_stack.get("frontend", "none")).lower() not in {"", "none"}
        backend = str(tech_stack.get("backend", "none")).lower() not in {"", "none"}
        numbers = {requirement.name: index for index, requirement in enumerate(requirements, 1)}
        tasks: list[Task] = []
        for requirement in requirements:
            number = numbers[requirement.name]
            refs = [f"{change_id}::{requirement.name}"]
            deps = dependencies[requirement.name]
            tasks.append(
                Task(
                    id=f"1.{number}",
                    title=f"{'前端实现' if frontend else '实现'}：{titles[requirement.name]}",
                    description=f"按output/{change_id}-prd.md的同编号需求与场景实施。",
                    spec_refs=refs,
                    dependencies=[f"1.{numbers[dep]}" for dep in deps],
                )
            )
            last = f"1.{number}"
            if frontend and backend:
                last = f"2.{number}"
                tasks.append(
                    Task(
                        id=last,
                        title=f"后端实现：{titles[requirement.name]}",
                        spec_refs=refs,
                        dependencies=[f"1.{number}", *(f"2.{numbers[dep]}" for dep in deps)],
                    )
                )
            tasks.append(
                Task(
                    id=f"3.{number}",
                    title=f"验证：{titles[requirement.name]}",
                    description="；".join(scenario.then for scenario in requirement.scenarios),
                    spec_refs=refs,
                    dependencies=[last],
                )
            )
        tasks.append(
            Task(
                id="4.1",
                title="版本变更与更新 CHANGELOG.md",
                description="同步包清单与项目文档，核对同版发布说明。",
                spec_refs=[f"{change_id}::{name}" for name in numbers],
                dependencies=[f"3.{number}" for number in numbers.values()],
            )
        )
        proposal = Proposal(
            title=f"{change_id} 已确认需求实施",
            description=f"依据当前三文档版本 {document_digest} 实施，需求来源为output/{change_id}-prd.md。",
            motivation="落实已确认的实际需求与场景。",
            impact="；".join(titles.values()),
        )
        spec = SpecDelta(spec_name=change_id, delta_type=DeltaType.ADDED, requirements=requirements)
        plan = f"# Plan: {change_id}\n\n## Context\n文档版本：{document_digest}\n\n## Architecture Impact\n参见[已确认架构](../../../output/{change_id}-architecture.md)。\n\n## Risks & Mitigations\n沿用已确认架构与UIUX中的约束；未运行的结果保持未验证。\n\n## Rollout Strategy\n参见[已确认UIUX](../../../output/{change_id}-uiux.md)，按当前工作项已有阶段、确认和权限实施，不自动发布或部署。\n"
        return {
            "proposal.md": proposal.to_markdown(),
            "change.yaml": yaml.safe_dump(
                {"id": change_id, "title": proposal.title, "status": "proposed"}, allow_unicode=True
            ),
            f"specs/{change_id}/spec.md": spec.to_markdown(),
            "tasks.md": "# Tasks\n\n" + "\n\n".join(task.to_markdown() for task in tasks) + "\n",
            "plan.md": plan,
            "checklist.md": "# Checklist\n\n- [ ] 核对同编号需求、场景与任务依赖\n- [ ] 按适用阶段完成真实验证\n- [ ] 保留当前版本及原始结果，未知不算通过\n",
        }

    def create_change(
        self, change_id: str, title: str, description: str, motivation: str = "", impact: str = ""
    ) -> Change:
        """创建新变更提案"""
        from ..artifact_utils import resolve_work_item_identity
        from ..workflow_guard import require_parking_lot_clean, require_spec_work_item_binding

        if not resolve_work_item_identity(self.project_dir).legacy:
            require_spec_work_item_binding(self.project_dir, change_id)
        else:
            require_parking_lot_clean(self.project_dir, action="create_spec")
        change = Change(
            id=change_id,
            title=title,
            status=ChangeStatus.PROPOSED,
            proposal=Proposal(
                title=title, description=description, motivation=motivation, impact=impact
            ),
        )
        self.change_manager.save_change(change)
        return change

    def scaffold_change_artifacts(self, change_id: str, *, force: bool = False) -> dict[str, Path]:
        """为变更生成 Spec 四件套（spec/plan/tasks/checklist）"""
        change = self.change_manager.load_change(change_id)
        if not change:
            raise FileNotFoundError(f"变更不存在: {change_id}")

        change_path = self.change_manager.get_change_path(change_id)
        change_path.mkdir(parents=True, exist_ok=True)

        spec_name = self._guess_primary_spec_name(change_id)
        spec_path = change_path / "specs" / spec_name / "spec.md"
        plan_path = change_path / "plan.md"
        tasks_path = change_path / "tasks.md"
        checklist_path = change_path / "checklist.md"

        spec_path.parent.mkdir(parents=True, exist_ok=True)

        files_and_content = {
            spec_path: self._render_spec_template(
                title=change.title,
                description=change.proposal.description if change.proposal else "",
            ),
            plan_path: self._render_plan_template(
                title=change.title,
                description=change.proposal.description if change.proposal else "",
            ),
            tasks_path: self._render_tasks_template(title=change.title),
            checklist_path: self._render_checklist_template(),
        }

        written: dict[str, Path] = {}
        for file_path, content in files_and_content.items():
            if file_path.exists() and not force:
                written[file_path.name] = file_path
                continue
            file_path.write_text(content, encoding="utf-8")
            written[file_path.name] = file_path

        return written

    def add_requirement_to_change(
        self,
        change_id: str,
        spec_name: str,
        requirement_name: str,
        description: str,
        scenarios: list[dict] | None = None,
        delta_type: DeltaType = DeltaType.ADDED,
    ) -> SpecDelta:
        """向变更添加需求"""
        change = self.change_manager.load_change(change_id)
        if not change:
            raise FileNotFoundError(f"变更不存在: {change_id}")

        # 创建场景
        req_scenarios = []
        if scenarios:
            for s in scenarios:
                req_scenarios.append(
                    Scenario(
                        given=s.get("given", ""), when=s.get("when", ""), then=s.get("then", "")
                    )
                )

        requirement = Requirement(name=requirement_name, description=description, keyword="SHALL")
        requirement.scenarios = req_scenarios

        # 查找或创建增量
        for delta in change.spec_deltas:
            if delta.spec_name == spec_name:
                delta.requirements.append(requirement)
                break
        else:
            delta = SpecDelta(
                spec_name=spec_name, delta_type=delta_type, requirements=[requirement]
            )
            change.spec_deltas.append(delta)

        self.change_manager.save_change(change)
        return delta

    def generate_tasks_from_requirements(
        self, change_id: str, tech_stack: dict | None = None
    ) -> list[Task]:
        """从需求自动生成任务"""
        change = self.change_manager.load_change(change_id)
        if not change:
            raise FileNotFoundError(f"变更不存在: {change_id}")

        tasks = []
        task_id = [1, 0]  # [major, minor]

        # 根据规范增量生成任务
        for delta in change.spec_deltas:
            for req in delta.requirements:
                # 为每个需求生成实现任务
                task_id[1] += 1
                task = Task(
                    id=f"{task_id[0]}.{task_id[1]}",
                    title=f"Implement: {req.name}",
                    description=req.description,
                    status=TaskStatus.PENDING,
                    spec_refs=[f"{delta.spec_name}::{req.name}"],
                )
                tasks.append(task)

        # 根据 tech_stack 生成差异化任务
        if tech_stack:
            task_id[0] += 1
            task_id[1] = 0
            frontend_tech = tech_stack.get("frontend")
            if frontend_tech:
                task_id[1] += 1
                tasks.append(
                    Task(
                        id=f"{task_id[0]}.{task_id[1]}",
                        title=f"前端实现: {frontend_tech} 组件开发",
                        description=f"基于 {frontend_tech} 技术栈实现前端组件与页面",
                        status=TaskStatus.PENDING,
                    )
                )
            backend_tech = tech_stack.get("backend")
            if backend_tech:
                task_id[1] += 1
                tasks.append(
                    Task(
                        id=f"{task_id[0]}.{task_id[1]}",
                        title=f"后端实现: {backend_tech} API 开发",
                        description=f"基于 {backend_tech} 技术栈实现后端 API 接口",
                        status=TaskStatus.PENDING,
                    )
                )
            database_tech = tech_stack.get("database")
            if database_tech:
                task_id[1] += 1
                tasks.append(
                    Task(
                        id=f"{task_id[0]}.{task_id[1]}",
                        title="数据库: Schema 设计与迁移脚本",
                        description=f"设计 {database_tech} 数据库 Schema 并编写迁移脚本",
                        status=TaskStatus.PENDING,
                    )
                )

        # 添加测试任务
        task_id[0] += 1
        task_id[1] = 0
        for delta in change.spec_deltas:
            task_id[1] += 1
            task = Task(
                id=f"{task_id[0]}.{task_id[1]}",
                title=f"Test: {delta.spec_name} requirements",
                description=f"Verify all scenarios for {delta.spec_name}",
                status=TaskStatus.PENDING,
                spec_refs=[delta.spec_name],
            )
            tasks.append(task)

        tasks.append(
            Task(
                id=f"{task_id[0] + 1}.1",
                title="版本变更与更新 CHANGELOG.md",
                description="同步包清单、PRD 和架构的产品版本，编写同版发布说明并通过质量门。",
                status=TaskStatus.PENDING,
            )
        )
        # 更新变更
        change.tasks = tasks
        self.change_manager.save_change(change)

        return tasks

    # PRD 标题匹配模式（支持中英文变体）
    _OVERVIEW_PATTERNS = (
        "## 概述",
        "## 产品概述",
        "## Overview",
        "## 1. 产品愿景",
        "## 简介",
        "## Introduction",
    )
    _FEATURES_PATTERNS = (
        "## 功能需求",
        "## 核心功能",
        "## Features",
        "## 2. 功能需求",
        "## 需求列表",
        "## Requirements",
    )

    def propose_from_prd(self, prd_content: str) -> Change:
        """从 PRD 内容生成变更提案 (简化版)"""
        # 解析 PRD 提取关键信息
        lines = prd_content.split("\n")

        title = "Feature from PRD"
        description = ""
        features: list[str] = []

        current_section: str | None = None
        for line in lines:
            if line.startswith("# "):
                title = line[2:].strip()
            elif any(line.startswith(p) for p in self._OVERVIEW_PATTERNS):
                current_section = "overview"
            elif any(line.startswith(p) for p in self._FEATURES_PATTERNS):
                current_section = "features"
            elif line.startswith("## "):
                # 遇到其他二级标题时重置 section，避免误收集
                current_section = None
            elif line.startswith("- ") or line.startswith("* "):
                if current_section == "features":
                    features.append(line[2:].strip())
            elif current_section == "overview" and line.strip():
                description += line.strip() + "\n"

        # 创建变更 ID（只保留安全字符）
        change_id = re.sub(r"[^a-z0-9_-]+", "-", title.lower()).strip("-")[:50]

        change = self.create_change(
            change_id=change_id,
            title=title,
            description=description.strip(),
            motivation="Derived from PRD",
            impact=", ".join(features[:3]),
        )

        return change

    def init_sdd(self):
        """初始化 SDD 目录结构"""
        self.spec_manager.init()
        self.change_manager.init()

        # 创建 AGENTS.md 文件
        agents_path = self.project_dir / ".fundev" / "AGENTS.md"
        if not agents_path.exists():
            agents_content = """# Fundev Spec-Driven Development

This project uses Fundev's Spec-Driven Development (SDD) workflow.

## Workflow

1. **Propose**: Create a change proposal with `fundev spec propose <id>`
2. **Review**: Review the generated specs and tasks
3. **Implement**: Work through the tasks with AI assistance
4. **Archive**: Archive the change with `fundev spec archive <id>`

## Directory Structure

```
.fundev/
├── specs/          # Current specifications (source of truth)
├── changes/        # Proposed changes (proposals + tasks + deltas)
└── archive/        # Archived changes
```

## Commands

- `fundev spec show <id>` - Show change details
- `fundev spec propose <id>` - Create new change proposal
- `fundev spec apply <id>` - Start implementing a change
- `fundev spec archive <id>` - Archive completed change

## AI Integration

When working with AI coding assistants, reference the change:

"Please help me implement change `add-user-auth`. The tasks are in `.fundev/changes/add-user-auth/tasks.md` and the specs are in `.fundev/changes/add-user-auth/specs/`."
"""
            agents_path.write_text(agents_content, encoding="utf-8")

        # 创建 project.md 模板
        project_path = self.project_dir / ".fundev" / "project.md"
        if not project_path.exists():
            project_content = """# Project Context

## Purpose
_What is this project about?_

## Tech Stack
- **Language**: _e.g., Python, JavaScript, Go_
- **Framework**: _e.g., FastAPI, Express, Gin_
- **Database**: _e.g., PostgreSQL, MongoDB_
- **Frontend**: _e.g., React, Vue, None_

## Conventions
### Code Style
- _e.g., PEP 8 for Python, ESLint + Prettier for JS_

### Git Flow
- _e.g., main for production, develop for integration_

### Testing
- _e.g., pytest with >80% coverage required_

## Architecture Notes
_Add architectural patterns and decisions here_

## Domain Knowledge
_Add domain-specific information here_
"""
            project_path.write_text(project_content, encoding="utf-8")

        return agents_path, project_path

    def _guess_primary_spec_name(self, change_id: str) -> str:
        candidate = re.sub(r"^(add|update|remove|refactor)-", "", change_id.strip().lower())
        candidate = re.sub(r"[^a-z0-9_-]+", "-", candidate).strip("-")
        return candidate or "core"

    def _render_spec_template(self, *, title: str, description: str) -> str:
        summary = description.strip() or "请补充功能背景与范围。"
        return (
            f"# {title}\n\n"
            "## Summary\n"
            f"{summary}\n\n"
            "以下为待填写结构，不是已确认需求或执行证据。沿用原需求编号与权威文档；"
            "仅保留本次适用项，未知先定位，不虚构路径、接口、版本或目标数字。\n\n"
            "## ADDED Requirements\n\n"
            "### Requirement: core-behavior\n"
            "SHALL 系统必须满足核心行为定义。\n\n"
            "#### Scenario 1: Happy path\n"
            "- GIVEN 前置条件成立\n"
            "- WHEN 用户执行核心动作\n"
            "- THEN 返回预期结果\n\n"
            "## Notes\n"
            "- 用户故事：作为 <角色>，我希望 <能力>，以便 <价值>\n"
            "- 性能/可靠性/安全：引用本项目已确认且适用的目标与约束\n\n"
            "## Execution Context\n"
            "引用已有设计与词表，不重复维护定义；只填写已核实的影响面。\n\n"
            "| 文件/模块或接口 | 当前定义与版本依据 | 本次变化及消费者 | 已知风险/待核对项 |\n"
            "| --- | --- | --- | --- |\n\n"
            "## Acceptance Checklist\n"
            "- [ ] AC1: 核心流程可验证通过\n"
            "- [ ] AC2: 失败路径有明确处理\n"
            "- [ ] AC3: 回归测试覆盖关键场景\n\n"
            "## Out of Scope\n"
            "- 明确不在本次变更范围的内容\n\n"
            "## Verification\n"
            "- 根据实际影响写出环境、输入、命令或人工步骤、预期输出和未覆盖范围。\n"
            "- 复用现有测试；覆盖适用的成功/失败场景及受影响旧行为。纯文字改动不虚构全栈 E2E。\n"
            "- 实际结果另附代码版本、退出结果和原始证据；计划与空表不表示通过。\n"
        )

    def _render_plan_template(self, *, title: str, description: str) -> str:
        summary = description.strip() or "请补充变更目标。"
        return (
            f"# Plan: {title}\n\n"
            "## Context\n"
            f"{summary}\n\n"
            "## Architecture Impact\n"
            "- 引用原架构与规格中的实际文件/接口，不另建需求或词表\n"
            "- 核对数据流、调用方与共享状态，记录适用的兼容性影响\n\n"
            "## Risks & Mitigations\n"
            "- 风险1: <描述> -> 缓解: <策略>\n"
            "- 风险2: <描述> -> 缓解: <策略>\n\n"
            "## Rollout Strategy\n"
            "- 按交付形态说明适用的发布与恢复方式，不强制灰度或云部署\n"
            "- 核对恢复授权、目标版本与数据兼容；没有实跑证据不能宣布恢复完成\n"
        )

    def _render_tasks_template(self, *, title: str) -> str:
        return (
            f"# Tasks: {title}\n\n"
            "## 1. Discovery & Design\n"
            "- [ ] 1.1 梳理边界与验收标准\n"
            "- [ ] 1.2 输出实现设计与风险评估\n\n"
            "## 2. Implementation\n"
            "- [ ] 2.1 完成核心能力实现\n"
            "- [ ] 2.2 完成失败路径与恢复逻辑\n\n"
            "## 3. Quality\n"
            "- [ ] 3.1 补齐单元与集成测试\n"
            "- [ ] 3.2 执行回归与验收验证\n\n"
            "## 4. Delivery\n"
            "- [ ] 4.1 核对版本变更，更新包清单、CHANGELOG.md 和发布说明\n"
            "- [ ] 4.2 完成交付检查清单\n"
        )

    def _render_checklist_template(self) -> str:
        return (
            "# Checklist\n\n"
            "## Before Merge\n"
            "- [ ] 规范与任务一致\n"
            "- [ ] 已确认的 MUST 场景有适用验证，受影响旧行为已复核\n"
            "- [ ] 核心 PRD/架构文档无未入账的未决/待定占位，`.fundev/parking-lot.json` 合规\n"
            "- [ ] 风险与适用恢复策略已确认\n\n"
            "## Release Readiness\n"
            "仅在本轮涉及发布时使用；不适用须说明，不能勾选作通过。\n"
            "- [ ] 质量门禁通过\n"
            "- [ ] 第二套账本交付阻塞项（`blocks_delivery=true`）已实改回写核心文档并解除\n"
            "- [ ] 所需运行与恢复证据可复查，未运行平台单列\n"
            "- [ ] 发布说明已准备\n"
        )
