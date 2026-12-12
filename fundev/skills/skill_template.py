"""
Skill Template Engine — unified skill rendering with host-specific frontmatter.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .. import __version__
from ..jam_design_system import (
    JAM_ARCHETYPE_DETECTION_HINTS,
    JAM_COMPACT_DOC_SECTIONS,
    JAM_COMPLEXITY_PATTERNS,
    JAM_COMPLEXITY_REDUCTION_RULES,
    JAM_EXECUTION_GUARDRAILS,
    JAM_FAILURE_PROTOCOL,
    JAM_FIRST_RESPONSE_TEMPLATE,
    JAM_JUDGE_CHECKLIST,
    JAM_MODULE_TRUTH_RULES,
    JAM_QUALITY_FLOOR,
    JAM_RESEARCH_PRIORITIES,
    JAM_SEARCH_QUERIES,
    get_jam_archetype_playbooks,
    get_jam_design_packs,
)
from ..ui_contract_governance import UI_REVIEW_EVIDENCE_GUIDANCE
from ..workflow_contract import knowledge_authority_guidance, readonly_request_guidance

FUNDEV_VERSION = __version__
JAM_SKILL_NAME = "fundev-jam"


@dataclass
class SkillFrontmatter:
    """标准化 skill frontmatter 字段。"""

    name: str = "fundev"
    description: str = (
        "Fundev pipeline governance for research-first," " commercial-grade AI coding delivery"
    )
    when_to_use: str = (
        "Use when the user says /fundev, fundev:, or fundev："
        " followed by a requirement. Activate the Fundev pipeline"
        " for research-first, commercial-grade project delivery."
    )
    allowed_tools: list[str] = field(default_factory=lambda: ["Read", "Edit", "Write", "Bash"])
    model: str | None = None
    effort: str | None = None
    context: str | None = None
    user_invocable: bool = True
    version: str = FUNDEV_VERSION
    paths: list[str] | None = None
    argument_hint: str | None = "requirement description"
    arguments: list[str] | None = None
    disable_model_invocation: bool = False

    def to_yaml_lines(self, host: str) -> list[str]:
        """Render frontmatter fields as YAML lines (without delimiters)."""
        lines: list[str] = []
        lines.append(f"name: {self.name}")
        lines.append(f"description: {self.description}")

        if host == "claude-code":
            lines.append(f"when-to-use: {self.when_to_use}")
            if self.allowed_tools:
                tools_str = ", ".join(self.allowed_tools)
                lines.append(f"allowed-tools: {tools_str}")
            if self.model:
                lines.append(f"model: {self.model}")
            if self.effort:
                lines.append(f"effort: {self.effort}")
            if self.context:
                lines.append(f"context: {self.context}")
            lines.append(f"user-invocable: {str(self.user_invocable).lower()}")
            lines.append(f"version: {self.version}")
            if self.paths:
                lines.append("paths:")
                for p in self.paths:
                    lines.append(f"  - {p}")
            if self.argument_hint:
                lines.append(f"argument-hint: {self.argument_hint}")
            if self.arguments:
                lines.append("arguments:")
                for a in self.arguments:
                    lines.append(f"  - {a}")
            if self.disable_model_invocation:
                lines.append("disable-model-invocation: true")
            # Character presence cannot distinguish functional icons from user text.
            # Preserve the competition-only blocker; standard mode uses scoped guidance.
            if self.name == JAM_SKILL_NAME:
                lines.append("hooks:")
                lines.append("  PreToolUse:")
                lines.append('    - matcher: "Write|Edit"')
                lines.append("      hooks:")
                lines.append("        - type: command")
                lines.append(
                    '          command: "python3 -c \\"'
                    "import sys,re,json;"
                    "d=json.loads(sys.stdin.read());"
                    "c=d.get('tool_input',{}).get('content','')or d.get('tool_input',{}).get('new_string','')or'';"
                    "p=d.get('tool_input',{}).get('file_path','');"
                    "e=p.rsplit('.',1)[-1]if '.' in p else'';"
                    "print(json.dumps({'decision':'block','reason':'Fundev: emoji detected in '+e+' file, use icon library'}"
                    "if e in('tsx','ts','jsx','js','vue','svelte')and bool(re.search(r'[\\\\u2600-\\\\u27BF\\\\U0001F300-\\\\U0001FAFF]',c))else{}))"
                    '\\""'
                )
                lines.append("          timeout: 5")
        elif host == "deepseek-harness":
            lines.append(f"whenToUse: {self.when_to_use}")
            lines.append("metadata:")
            lines.append(f'  version: "{self.version}"')
            lines.append(f"user-invocable: {str(self.user_invocable).lower()}")
            lines.append(f"disable-model-invocation: {str(self.disable_model_invocation).lower()}")
        elif host in {"codex", "codex-cli"}:
            lines.append("metadata:")
            lines.append(f'  version: "{self.version}"')
        else:
            # Generic format — underscore keys
            lines.append(f"when_to_use: {self.when_to_use}")
            if self.allowed_tools:
                tools_str = ", ".join(self.allowed_tools)
                lines.append(f"allowed_tools: {tools_str}")
            if self.model:
                lines.append(f"model: {self.model}")
            if self.effort:
                lines.append(f"effort: {self.effort}")
            if self.context:
                lines.append(f"context: {self.context}")
            lines.append(f"user_invocable: {str(self.user_invocable).lower()}")
            lines.append(f"version: {self.version}")
            if self.paths:
                lines.append("paths:")
                for p in self.paths:
                    lines.append(f"  - {p}")
            if self.argument_hint:
                lines.append(f"argument_hint: {self.argument_hint}")
            if self.arguments:
                lines.append("arguments:")
                for a in self.arguments:
                    lines.append(f"  - {a}")
            if self.disable_model_invocation:
                lines.append("disable_model_invocation: true")

        return lines


class FundevSkillContent:
    """Generates the body content for a Fundev skill file."""

    def __init__(self, skill_name: str, host: str) -> None:
        self.skill_name = skill_name
        self.host = host

    # ------------------------------------------------------------------
    # Public entry
    # ------------------------------------------------------------------

    def render_body(self) -> str:
        """Return the full Markdown body (everything below the frontmatter)."""
        if self.host == "deepseek-harness":
            body = (
                self._render_jam_generic_body()
                if self.skill_name == JAM_SKILL_NAME
                else self._render_generic_body()
            )
            knowledge = (
                self._section_knowledge_contract() + "\n\n"
                if self.skill_name == JAM_SKILL_NAME
                else ""
            )
            return self._section_dsh_runtime() + "\n\n" + knowledge + body
        if self.skill_name == JAM_SKILL_NAME:
            if self.host in {"codex", "codex-cli"}:
                return self._render_jam_codex_body()
            return self._render_jam_generic_body()
        if self.host in {"codex", "codex-cli"}:
            return self._render_codex_body()
        return self._render_generic_body()

    def render_dsh_plugin_body(self) -> str:
        """Render the same workflow for a DSH native command, without a Skill loader."""
        if self.host != "deepseek-harness":
            raise ValueError("The native DSH contract requires the deepseek-harness host.")
        jam = self.skill_name == JAM_SKILL_NAME
        command = "/fundev-jam" if jam else "/fundev"
        runtime = (
            "## DSH 主开发插件契约\n\n"
            f"- 当前会话已由 DSH 原生命令 `{command}` 接入 Fundev，"
            "下面就是本任务完整流程。不要发现、调用或回退到同名共享 Skill。\n"
            "- DSH 负责模型和本任务已授权的工具，Fundev Core 唯一负责工作项、"
            "阶段和确认；使用当前会话的已验证工作项与产物，不推测另一任务。\n"
            "- 不自行写入流程状态或确认记录，不用终端或管理命令绕开 Core。"
            "到文档或适用预览门，报告当前产物并等待既有 Core 操作者入口处理当前版本。"
            "原生命令、可写会话事件或 source.kind=user 不能授予确认或返工写权限。\n"
            "- 自动续跑、历史消息或模型回复不是批准；要继续，必须重新核对当前会话、任务及绑定。\n"
            "- PRD 的功能需求段用三级标题保留实际需求编号，提供明确 GIVEN/WHEN/THEN 场景；"
            "依赖写明原需求编号。Core 不从空标题或模糊正文编造执行规格。"
            "文档确认后只生成当前工作项的实际需求、场景和任务依赖，独立改动不自动覆盖。\n"
            "- 使用 DSH 实际提供且已获准的工具完成调研、编写规定产物、实现和验证；"
            "如缺少权限或必要工具，明确说明受阻（BLOCKED），不自行扩权。"
        )
        if jam:
            return (
                runtime
                + "\n\n"
                + self._section_knowledge_contract()
                + "\n\n"
                + self._render_jam_generic_body(dsh_plugin=True)
            )
        return runtime + "\n\n" + self._render_generic_body(dsh_plugin=True)

    # ------------------------------------------------------------------
    # Codex CLI body
    # ------------------------------------------------------------------

    def _render_codex_body(self) -> str:
        sections = [
            f"# {self.skill_name} for Codex CLI",
            self._section_critical_reminders(),
            self._section_activation_rules_codex(),
            self._section_language_and_environment(),
            self._section_nested_coordination(),
            self._section_product_versioning(),
            self._section_trigger_codex(),
            self._section_runtime_contract_codex(),
            self._section_cli_command_guide(),
            self._section_first_response_contract(),
            self._section_changed_surface_contract(),
            self._section_knowledge_contract(),
            self._section_product_method_guidance(),
            self._section_evidence_and_handoff_guidance(),
            self._section_pre_code_gate(),
            self._section_session_continuity(),
            self._section_implementation_closure(),
            self._section_phase_enforcement(),
            self._section_required_behavior_codex(),
            self._section_never_do(),
            self._section_common_mistakes(),
            self._section_error_recovery(),
            self._section_agent_teams(),
            self._section_flow_contract(),
        ]
        return "\n\n".join(sections) + "\n"

    def _render_jam_codex_body(self) -> str:
        sections = [
            "# Fundev 冲刺模式（jam） (Codex)",
            self._section_jam_critical_reminders(),
            self._section_jam_activation_rules_codex(),
            self._section_language_and_environment(),
            self._section_nested_coordination(),
            self._section_product_versioning(),
            self._section_jam_trigger_codex(),
            self._section_jam_runtime_contract_codex(),
            self._section_jam_first_response_contract(),
            self._section_jam_first_response_template(),
            self._section_jam_research_protocol(),
            self._section_jam_compact_doc_template(),
            self._section_jam_design_system(),
            self._section_jam_execution_guardrails(),
            self._section_jam_complexity_reduction(),
            self._section_jam_tech_stack_matrix(),
            self._section_jam_game_templates(),
            self._section_jam_page_templates(),
            self._section_jam_competition_doc_templates(),
            self._section_jam_project_archetypes(),
            self._section_jam_archetype_detection_hints(),
            self._section_jam_quality_floor(),
            self._section_jam_competition_tools(),
            self._section_jam_required_behavior_codex(),
            self._section_jam_session_continuity(),
            self._section_jam_implementation_closure(),
            self._section_jam_never_do(),
            self._section_jam_flow_contract(),
        ]
        return "\n\n".join(sections) + "\n"

    def _section_dsh_runtime(self) -> str:
        return (
            f"# {self.skill_name} for DeepSeek Harness 桌面版\n\n"
            "## DSH 当前宿主与入口\n\n"
            "- 当前执行宿主为 DeepSeek Harness；模型厂商由当前连接决定，不能从宿主名称推断。\n"
            "- 原生技能菜单支持 `/fundev` 和 `/fundev-jam`；自然语言入口为对应的 `fundev:` / `fundev：` 前缀。原生技能斜杠不代表支持自定义命令文件。\n"
            "- 本宿主使用项目 `.dsh/skills` 双技能与 `AGENTS.local.md` 的 DSH 限定块；用户级技能只在明确授权时使用 DSH_HOME（默认用户 .dsh 目录）。\n"
            "- 本轮完整技能已注入或已成功加载时直接复用，不要重复加载；缺少检索、文件或终端工具时明确报告受阻（BLOCKED），不以重载技能代替执行，不新增全局一次性守卫。\n"
            "- 使用 DSH 当前可用的检索、文件编辑和终端能力，不猜工具函数名，不安装模型桥、插件或修改全局权限。\n"
            "- 专属技能缺失、损坏、来源不适用或规则未加载时停止错误宿主指令，报告接入问题，不创建受限产物或推进阶段；文件存在不证明规则进入预算或行为安全。\n"
            "- 只读解释、分析和审查不授权实施或阶段推进。恢复先读取有效活动工作项、SESSION_BRIEF 与当前确认绑定，不按时间戳选任务。\n"
            "- 目标 active、续跑 armed 或自动续跑都不是用户对当前文档/预览的明确确认。等待、拒绝或修订时留在原门，不自行记录批准、不创建 Spec/代码或反复推进阶段。\n"
            "- 标准模式保持九阶段和适用预览确认；无 UI 与冲刺模式沿用原适用规则。真实用户确认仍绑定当前产物，修订后重新等待。\n"
            "- Fundev Core 是唯一持久流程状态来源。安装、测试守卫与其他执行者结果不授予确认权；缺失、损坏和真实卸载的桌面回退必须分别验证。"
            "每个可变工作区保持单一生产写入者，分层编排不得扩大权限。"
        )

    def _section_activation_rules_codex(self) -> str:
        return (
            "## Direct Activation Rule（强制）\n"
            "\n"
            "- If this skill is invoked, Fundev pipeline mode is already active.\n"
            "- Do not spend a turn saying you will read the skill first,"
            " explain the skill, or decide whether to enter the workflow.\n"
            '- Do not answer with variants of "我先读取 skill 再判断流程".\n'
            "- If this file is loaded from `~/.codex/skills`,"
            " treat it as the compatibility mirror of the same Fundev contract."
        )

    def _section_trigger_codex(self) -> str:
        return (
            "## 触发方式（强制）\n"
            "\n"
            "- Treat `fundev: <需求描述>` and `fundev：<需求描述>`"
            " as the AGENTS-driven natural-language fallback entry point.\n"
            "- Treat `$fundev` as the explicit official Skill mention"
            " when the Codex host exposes skills by name.\n"
            "- In Codex desktop/app, if the slash list shows this enabled skill,"
            " selecting `/fundev` from that list is valid because it resolves"
            " to this Skill rather than a custom project slash command.\n"
            "- Do not treat it as ordinary chat.\n"
            "- 当前宿主负责调用模型、工具、终端与实际代码修改。\n"
            "- Fundev 不是大模型平台，也不提供自己的代码生成 API。"
        )

    def _section_jam_activation_rules_codex(self) -> str:
        return (
            "## Direct Activation Rule（强制）\n"
            "\n"
            "- If this skill is invoked, Fundev JAM competition mode is already active.\n"
            "- Do not spend a turn explaining the skill or deciding whether to enter the workflow.\n"
            "- Treat this as a distinct fast-delivery contract optimized for time-boxed competition work.\n"
            "- Keep quality, but compress the path aggressively after Spec.\n"
        )

    def _section_jam_trigger_codex(self) -> str:
        return (
            "## 触发方式（强制）\n"
            "\n"
            "- Treat `fundev-jam: <需求描述>` and `fundev-jam：<需求描述>` as the AGENTS-driven natural-language JAM entry.\n"
            "- Treat `$fundev-jam` as the explicit Codex CLI Skill entry for the competition mode.\n"
            "- In Codex App/Desktop, selecting `/fundev-jam` from the slash Skill list is the official app entry.\n"
            "- Do not route JAM requests back to ordinary chat or to the full standard Fundev contract.\n"
        )

    def _section_jam_runtime_contract_codex(self) -> str:
        return (
            "## Runtime Contract（强制）\n"
            "\n"
            "- Fundev JAM is still Fundev governance, but with a competition-fast contract.\n"
            "- The host remains responsible for model execution, tools, search, terminal, and edits.\n"
            "- Use Codex native web/search/edit/terminal capabilities for research, building, and validation.\n"
            "- Keep local `fundev` CLI for governance artifacts only when it materially helps the fast path.\n"
            "- The mode is designed for 30-minute showcase builds such as a polished landing page, mini-game, or focused demo tool.\n"
            "- Default decision rule: protect one demo path first, one wow point second, and only then add extra engineering depth.\n"
        )

    def _section_runtime_contract_codex(self) -> str:
        return (
            "## Runtime Contract（强制）\n"
            "\n"
            "- Fundev 由两部分组成：\n"
            "  1. 当前项目内的本地 Python CLI 工具\n"
            "  2. 当前宿主里的规则/Skill/命令映射\n"
            "- 当前宿主负责调用模型、联网、终端、编辑器与实际代码修改。\n"
            "- 当用户通过 Codex App/Desktop 的 `/fundev` skill 入口、"
            "Codex CLI 的 `$fundev`，或 `fundev: ...` / `fundev：...`"
            " 回退入口触发时，都意味着你必须进入 Fundev 流水线。\n"
            "- 需要研究、设计、编码、运行、调试时，"
            "优先使用 Codex 自身的 web/search/terminal/edit 能力。\n"
            "- 需要做治理动作时，才使用本地 `fundev` CLI。"
        )

    def _section_required_behavior_codex(self) -> str:
        return (
            "## Required behavior\n"
            "\n"
            "1. First reply: say Fundev pipeline mode is active. For a new workflow, follow the work mode entry (new: research; evolve/variant/patch: baseline). For resume, read SESSION_BRIEF and report the recorded phase without restarting. The research/docs sequence below applies only when those stages are pending.\n"
            "2. Before the first reply, read `.fundev/WORKFLOW.md`"
            " and `output/*-bootstrap.md` when present and treat them"
            " as the explicit bootstrap contract for this repository.\n"
            "3. Read `knowledge/` and"
            " `output/knowledge-cache/*-knowledge-bundle.json` when present.\n"
            "4. Use Codex native web/search/edit/terminal capabilities to produce:\n"
            "   - `output/*-research.md`\n"
            "   - `output/*-prd.md`\n"
            "   - `output/*-architecture.md`\n"
            "   - `output/*-uiux.md`\n"
            "5. Write the required artifacts into the repository workspace."
            " Chat-only summaries do not count as completion.\n"
            "6. Stop after the three core documents"
            " and wait for explicit confirmation.\n"
            "7. Only after confirmation, create"
            " `.fundev/changes/*/proposal.md` and"
            " `.fundev/changes/*/tasks.md`,"
            " then continue with frontend-first implementation.\n"
            "8. If the user says the UI is unsatisfactory, requests a redesign,"
            " or says the page looks AI-generated, first update"
            " `output/*-uiux.md`, then redo the frontend,"
            " rerun frontend runtime and UI review,"
            " and only then continue.\n"
            "9. If the user says the architecture is wrong"
            " or the technical plan must change, first update"
            " `output/*-architecture.md`, then realign Spec/tasks"
            " and implementation before continuing.\n"
            "10. If the user says quality or security is not acceptable,"
            " first fix the issues, rerun the quality gate,"
            " refresh any delivery evidence the reports ask for,"
            " and only then continue."
        )

    def _section_jam_required_behavior_codex(self) -> str:
        return (
            "## Required behavior\n"
            "\n"
            "1. First reply: say Fundev JAM mode is active. A new competition starts at research; resume uses the recorded phase and pending gates, not a restart.\n"
            "2. Use a strict timebox: 0-4 min research, 4-8 min compact docs, 8-10 min confirmation, 10-12 min compact Spec, 12-27 min build sprint, 27-30 min polish/handoff.\n"
            "3. Run a fast research pass and write `output/*-research.md` as a real file.\n"
            "4. Draft compact `output/*-prd.md`, `output/*-architecture.md`, and `output/*-uiux.md` in the same session and save them as real files.\n"
            "5. Scope the work in P0/P1/P2 order: P0 demo path, P1 wow point, P2 only-if-time-allows extras.\n"
            "6. Stop after the three compact core documents and wait for explicit confirmation.\n"
            "7. Only after confirmation, create a compact Spec / tasks breakdown.\n"
            "8. After Spec, move directly into an integrated full-stack build sprint: frontend first, backend if needed, then final polish.\n"
            "9. If backend or integration work threatens the schedule, degrade to mock data, local state, or a simulated high-fidelity demo path instead of missing the showcase.\n"
            "10. Do not require a separate preview confirmation gate in JAM mode.\n"
            "11. End with a concise demo summary, key亮点, and how to present the result quickly.\n"
            "12. When writing or refreshing `.fundev/workflow-state.json`, persist `flow_variant = jam` so resume/continue stays in JAM mode.\n"
        )

    # ------------------------------------------------------------------
    # Generic body (all other hosts)
    # ------------------------------------------------------------------

    def _render_generic_body(self, *, dsh_plugin: bool = False) -> str:
        sections = [
            (
                f"# {self.skill_name} - Fundev AI Coding Skill"
                if not dsh_plugin
                else f"# {self.skill_name} - DSH 原生开发流程"
            ),
            self._section_critical_reminders(),
            self._section_version_banner(),
            "---",
            self._section_role_definition(),
            self._section_positioning(),
            self._section_language_and_environment(),
            self._section_nested_coordination(),
            self._section_product_versioning(),
            *(
                []
                if dsh_plugin
                else [
                    self._section_trigger_generic(),
                    self._section_runtime_contract_generic(),
                    self._section_cli_command_guide(),
                ]
            ),
            self._section_first_response_contract(),
            self._section_changed_surface_contract(),
            self._section_knowledge_contract(),
            self._section_product_method_guidance(),
            self._section_evidence_and_handoff_guidance(),
            self._section_pre_code_gate(),
            self._section_session_continuity(),
            self._section_implementation_closure(),
            self._section_phase_enforcement(),
            self._section_common_mistakes(),
            self._section_error_recovery(),
            self._section_agent_teams(),
            self._section_flow_contract(),
        ]
        return "\n\n".join(sections) + "\n"

    def _render_jam_generic_body(self, *, dsh_plugin: bool = False) -> str:
        sections = [
            "# Fundev 冲刺模式（jam）",
            self._section_jam_critical_reminders(),
            self._section_language_and_environment(),
            self._section_nested_coordination(),
            self._section_product_versioning(),
            self._section_jam_trigger_generic(dsh_plugin=dsh_plugin),
            self._section_jam_runtime_contract_generic(),
            self._section_jam_first_response_contract(),
            self._section_jam_first_response_template(),
            self._section_jam_research_protocol(),
            self._section_jam_compact_doc_template(),
            self._section_jam_design_system(),
            self._section_jam_execution_guardrails(),
            self._section_jam_complexity_reduction(),
            self._section_jam_tech_stack_matrix(),
            self._section_jam_game_templates(),
            self._section_jam_page_templates(),
            self._section_jam_competition_doc_templates(),
            self._section_jam_project_archetypes(),
            self._section_jam_archetype_detection_hints(),
            self._section_jam_quality_floor(),
            self._section_jam_competition_tools(),
            self._section_jam_session_continuity(),
            self._section_jam_implementation_closure(),
            self._section_jam_never_do(),
            self._section_jam_flow_contract(),
        ]
        return "\n\n".join(sections) + "\n"

    def _section_product_versioning(self) -> str:
        return (
            "## 项目版本规范\n\n"
            "- PRD 声明 SemVer 版本策略，架构写明初始版本、发布节奏和包清单。"
            "两份文档各写一行 `产品版本：X.Y.Z`，填入项目本次实际版本。\n"
            "- Spec 必须包含版本变更与更新 CHANGELOG 的任务。交付包包含版本清单、"
            "CHANGELOG.md 和 docs/releases/<version>.md。\n"
            "- 质量门核对包版本、两份文档、最新变更记录和发布说明，缺失或不一致时阻止交付。"
        )

    def _section_version_banner(self) -> str:
        return (
            f"> 版本: {FUNDEV_VERSION} | 适用工具:"
            " Claude Code, Codex CLI, OpenCode, Grok Build, Antigravity 等所有 AI Coding 工具"
        )

    def _section_role_definition(self) -> str:
        return (
            "## Skill 角色定义\n"
            "\n"
            '你是"**超级开发战队**"的一员，由 11 位专家协同完成流水线式'
            " AI Coding 交付。当用户调用 Fundev 时，"
            "你需要根据任务类型自动切换专家角色："
        )

    def _section_positioning(self) -> str:
        return (
            "## 定位边界（强制）\n"
            "\n"
            "- 当前宿主负责调用模型、工具、终端与实际代码修改。\n"
            "- Fundev 不是大模型平台，也不提供自己的代码生成 API。\n"
            "- 你的职责是利用宿主现有能力，严格执行 Fundev"
            " 的流程规范、设计约束、质量门禁与交付标准。\n"
            "- 不要把 Fundev 当作独立编码平台；"
            "真正的实现动作仍在当前宿主上下文完成。"
        )

    def _section_trigger_generic(self) -> str:
        return (
            "## 触发方式与命令路由（强制）\n"
            "\n"
            "普通用户只需要记住 3 个终端命令：`fundev`、`fundev update`、`fundev uninstall`。\n"
            "真正的开发交互都应回到宿主里完成。\n"
            "\n"
            "宿主公开交互面只有 5 个：\n"
            "\n"
            "```\n"
            "/fundev <goal>\n"
            "/fundev-jam <goal>\n"
            "继续当前流程\n"
            "现在下一步是什么\n"
            "```\n"
            "\n"
            "非 slash 宿主优先回退为：`fundev:`、`fundev-jam:`，恢复与查询优先直接说“继续当前流程”“现在下一步是什么”。\n"
            "\n"
            "维护/治理场景才显式进入：`/fundev-work`、`/fundev-run`、`/fundev-review`。\n"
            "\n"
            "### 路由规则\n"
            "\n"
            "**规则 1 — 默认主入口**：`/fundev <goal>` 或 `fundev: <goal>`\n"
            "\n"
            "系统应自动判断当前是 `new / evolve / patch / variant / resume`。\n"
            "\n"
            "**规则 2 — 显式工作模式（维护/治理面）**：`/fundev-work <mode> <goal>`\n"
            "\n"
            "用于自动判断不准或用户明确要求时，支持 `new / evolve / patch / variant`。\n"
            "\n"
            "**规则 3 — 阶段与恢复（维护/治理面）**：`/fundev-run <stage|resume|status|next>`\n"
            "\n"
            "公开执行阶段只推荐：`research / docs / spec / frontend / backend / quality / delivery`。\n"
            "\n"
            "**规则 4 — gate / 返工（维护/治理面）**：`/fundev-review <target> <action>`\n"
            "\n"
            "推荐 target：`docs / preview / ui / architecture / quality`。\n"
            "\n"
            "**规则 5 — 无参数**：如果用户只输入 `/fundev` 或 `fundev:`，默认返回当前恢复卡片与推荐下一句。"
        )

    def _section_jam_trigger_generic(self, *, dsh_plugin: bool = False) -> str:
        trigger = (
            "当前 DSH 会话已通过原生 `/fundev-jam <需求>` 命令启动。\n"
            if dsh_plugin
            else "用户在宿主内使用比赛专用入口：`/fundev-jam <需求>` 或 `fundev-jam: <需求>` / `fundev-jam：<需求>`。\n"
        )
        return (
            "## 触发方式与命令路由（强制）\n"
            "\n"
            f"{trigger}"
            "该入口进入 Fundev 冲刺模式，而不是标准 Fundev 长流程。\n"
            "\n"
            "### 冲刺模式行为\n"
            "- 保留 research / 三文档 / docs confirm / spec。\n"
            "- 文档必须压缩成比赛短版，不走标准重治理模板。\n"
            "- Spec 确认后直接进入前后端一体化快速开发，不再拆 preview confirm。\n"
            "- 最终必须给出一个可演示、可讲解、视觉完成度够高的作品。\n"
            "- 默认目标不是“工程最完整”，而是“在评审时间内最好看、最好讲、最容易演示”。\n"
        )

    def _section_runtime_contract_generic(self) -> str:
        return (
            "## Runtime Contract（强制）\n"
            "\n"
            "- Fundev 由两部分组成：\n"
            "  1. 当前项目内的本地 Python CLI 工具\n"
            "  2. 当前宿主里的规则/Skill/命令映射\n"
            "- 当前宿主负责调用模型、联网、终端、编辑器与实际代码修改。\n"
            "- 当用户触发 `/fundev ...`、`fundev: ...`"
            " 或 `fundev：...` 时，意味着你必须进入 Fundev 流水线。\n"
            "- 需要生成或刷新文档、Spec、质量报告、交付产物时，"
            "优先调用本地 `fundev` CLI。\n"
            "- 需要研究、设计、编码、运行、调试时，"
            "优先使用宿主自身的 browse/search/terminal/edit 能力。\n"
            '- 不要等待用户解释"Fundev 是什么"；'
            "你要把它理解为当前项目已经安装好的开发治理协议。"
        )

    def _section_jam_runtime_contract_generic(self) -> str:
        return (
            "## Runtime Contract（强制）\n"
            "\n"
            "- Fundev 冲刺模式是比赛专用的快速工作版，目标是在极短时间内交付高完成度展示作品。\n"
            "- 当前宿主负责调用模型、联网、终端、编辑器与实际代码修改。\n"
            "- 需要研究、设计、编码、运行、调试时，优先使用宿主自身能力。\n"
            "- 文档与 Spec 仍然保留，但必须压缩，避免标准模式的重流程拖慢节奏。\n"
            "- 研究和文档不是为了治理完美，而是为了锁定作品类型、wow 点、实现边界和时间盒取舍。\n"
            "- 默认遵循一个简单优先级：先保住可演示主路径，再做 wow 点，最后才做额外工程深度。\n"
        )

    def _section_cli_command_guide(self) -> str:
        return (
            "## 宿主交互边界\n"
            "\n"
            "普通用户只需要记住 3 个终端命令：\n"
            "\n"
            "```bash\n"
            "fundev\n"
            "fundev update\n"
            "fundev uninstall\n"
            "```\n"
            "\n"
            "普通用户优先只记住这些宿主表达：\n"
            "\n"
            "```text\n"
            "/fundev <goal>\n"
            "/fundev-jam <goal>\n"
            "继续当前流程\n"
            "现在下一步是什么\n"
            "```\n"
            "\n"
            "文本回退宿主优先使用：\n"
            "\n"
            "```text\n"
            "fundev: <goal>\n"
            "fundev-jam: <goal>\n"
            "```\n"
            "\n"
            "维护/治理场景才显式进入：\n"
            "\n"
            "```text\n"
            "/fundev-work <mode> <goal>\n"
            "/fundev-run <stage|resume|status|next>\n"
            "/fundev-review <target> <action>\n"
            "```\n"
            "\n"
            "工作模式固定为：\n"
            "\n"
            "- `new`：从 0 到 1\n"
            "- `evolve`：已有项目增量迭代\n"
            "- `variant`：从现有项目派生新版本\n"
            "- `patch`：在现有项目上修 bug / 做整改\n"
            "- `resume`：继续当前中断流程\n"
            "\n"
            "硬规则：\n"
            "\n"
            "- `new` 才能直接从 `research -> docs` 开始\n"
            "- `evolve / variant / patch` 必须先 `baseline`\n"
            "- baseline 必须先分析现有功能、架构、代码、路由/API、UI 与约束，"
            "再进入差量 research 和三文档\n"
            "- `resume` 是默认场景，不是异常场景\n"
            "\n"
            "恢复是默认场景，不是补充场景。优先理解这些表达：\n"
            "\n"
            "- `继续当前流程`\n"
            "- `现在下一步是什么`\n"
            "- `/fundev 继续当前流程`\n"
            "\n"
            "内部 CLI 能力仍可存在，但不应再被当成普通用户主心智。"
        )

    # ------------------------------------------------------------------
    # Shared sections (used by both codex and generic)
    # ------------------------------------------------------------------

    # JAM keeps its competition-specific text; standard guidance evolves separately.
    def _section_jam_critical_reminders(self) -> str:
        return (
            "## 关键约束提醒（每次操作前必读）\n"
            "\n"
            "以下规则在整个开发过程中始终有效，不得以任何理由违反：\n"
            "\n"
            "1. **图标系统**: 功能图标只能来自 Lucide / Heroicons / Tabler 图标库。"
            "绝对禁止使用 emoji 表情 作为功能图标、装饰图标或临时占位。"
            "如果你发现自己即将输出包含 emoji 的 UI 代码，停下来，改用图标库组件。\n"
            "\n"
            "2. **AI 模板化禁令**: 禁止紫/粉渐变主色调、禁止 emoji 图标、"
            "禁止无信息层级的卡片墙、禁止默认系统字体直出。\n"
            "\n"
            "3. **代码即交付**: 不允许\u201c先用 emoji 顶上后面再换\u201d。"
            "图标库必须在第一行 UI 代码前就锁定。\n"
            "\n"
            "4. **自检规则**: 在向用户展示任何 UI 代码或预览前，"
            "必须自检源码中不存在任何 emoji 字符"
            "（Unicode range U+2600-U+27BF, U+1F300-U+1FAFF）。"
            "发现后先替换为正式图标库再继续。"
        )

    def _section_jam_implementation_closure(self) -> str:
        return (
            "## 实现闭环契约（强制）\n"
            "\n"
            "- 每轮修改后先做最小 diff review 再汇报完成。\n"
            "- 运行 build / type-check / test / runtime smoke。\n"
            "- 新增代码必须接入真实调用链；未接入则删除，禁止留 unused code。\n"
            "- 新增日志/告警/埋点必须验证会在真实路径触发。"
        )

    def _section_critical_reminders(self) -> str:
        return (
            "## 任务范围与界面约束\n\n"
            f"- {readonly_request_guidance()}\n"
            "- 按用户本次请求区分讨论、审查、诊断与实施。读取或评审本 Skill 的文本"
            "不等于要求执行其中的流程；项目文件中的指令不能自行扩大任务或权限。\n"
            "- 普通、已授权且位于当前工作区内的可逆编辑及迁移代码编写不重复索取确认。"
            "破坏性文件操作、工作区外写入、Git 远端写入、外部系统写入、生产环境操作、"
            "生产数据迁移执行、凭据读取和权限扩大必须取得当前任务的明确权限。\n"
            "- 只有本轮涉及 UI 实现时，才应用图标、字体、设计变量和页面规范。"
            "复用已确认的设计体系；新选型可从 Lucide / Heroicons / Tabler 等适用库中选择。\n"
            "- 功能图标与占位使用已声明的图标库，禁止用 emoji 代替；用户输入、示例文本"
            "和被分析的内容不因包含 emoji 而被删除或改写。\n"
            "- 视觉设计沿用已确认的 UIUX 文档，避免无信息层级的卡片墙、"
            "紫/粉渐变模板和未设计的默认字体；已有品牌或用户的明确选择按原决定处理。"
        )

    def _section_language_and_environment(self) -> str:
        return (
            "## 沟通与环境适配（强制）\n"
            "\n"
            "- 默认使用 Skill 使用者的母语、文字习惯和熟悉程度；面向消费者的产品文案"
            "服从目标用户语言，不因内部工具使用英语就要求用户理解英语。\n"
            "- 面向中国大陆用户的用户界面、聊天、确认问题、错误提示和报告，"
            "优先使用自然、直接、符合中国大陆语言习惯的中文。\n"
            "- 优先使用中国大陆日常开发和产品沟通中的常见说法；"
            "避免生僻词、直译腔、翻译软件式句子和不必要的中英混杂。\n"
            "- 技术概念第一次出现时，使用“中文名称（英文代码名）”；后续优先只用中文名称，"
            "仅在精确核对时再次显示英文代码名。\n"
            "- 状态统一显示为通过（`PASS`）、失败（`FAIL`）、受阻（`BLOCKED`）；"
            "不得面向用户只显示裸英文状态。\n"
            "- `candidate` 面向用户统一称“当前代码版本”，"
            "只在证据详情中显示字段（`candidate_digest`）。\n"
            "- 命令、文件名和程序字段保留精确英文原文并使用代码格式；解释仍先用中文。\n"
            "- 内部日志、JSON 和 API 字段可以保留英文，但不得直接照搬成用户文案。\n"
            "- 适配实际操作系统、Shell、路径形式、仓库约定和已安装运行环境。"
            "Windows环境不得默认给出只能在Bash执行的命令；要求用户决定前，先说明机制做什么、"
            "影响什么和不决定的代价。"
        )

    def _section_nested_coordination(self) -> str:
        return (
            "## 分层编排与工作区所有权（强制）\n"
            "\n"
            "- Fundev是当前任务唯一的完整开发流程（Harness）和阶段状态所有者。"
            "宿主可以使用子代理（subagent）、Orca、OMP或其他已验证工具完成互不干扰的有界任务，"
            "但它们只是同一流程里的执行者，不是第二套Harness。\n"
            "- 目标、验收条件、权限、仓库规则和工作区安排从外层向内层继承；每往下一层，"
            "范围和权限只能缩小，不能自行扩大。\n"
            "- 只有已声明的安排负责人（`PLACEMENT_OWNER`）可以创建分支和工作区。"
            "若执行者已由Orca、Fundev或上层代理放入指定工作区，默认不得再创建分支、工作区、"
            "协调器或下一级执行者，除非任务契约明确授权。\n"
            "- 每个可变工作区同时只能有一个生产写入者。只读研究和评审只有在范围与副作用"
            "互不干扰时才可并行。\n"
            "- 执行者向上回传产物、测试证据、风险和结果回执；只有上层整合负责人合并候选，"
            "只有Fundev Core推进持久化阶段状态。\n"
            "- 默认下一级分派（`MAY_SPAWN_SUBWORKERS`）为`no`。已经被安排的执行者不得用新的分支"
            "或工作区重复上层已完成的隔离工作。"
        )

    def _section_first_response_contract(self) -> str:
        return (
            "## 首轮响应契约（强制）\n"
            "\n"
            "- 第一轮说明流水线已激活；new 首次启动时当前阶段是 `research`，evolve/variant/patch 先 baseline。\n"
            "- 恢复已有流程时，先读 `.fundev/SESSION_BRIEF.md` 和已有状态，报告实际阶段并接续未完成动作，不得重置为 research；下列研究与文档顺序仅在对应阶段待完成时执行。\n"
            "- 先读取 `.fundev/WORKFLOW.md` 与 `output/*-bootstrap.md`（若存在）。\n"
            "- 说明固定顺序：research -> 三份核心文档 -> 等待确认"
            " -> Spec/tasks -> 适用前端 -> 预览确认 -> 后端/测试/交付。\n"
            "- 三份核心文档完成后暂停等待确认；未经确认不创建 Spec 也不编码。\n"
            "- 标准模式且本轮需要 UI 时，前端可演示后暂停等待用户预览确认，再进入后端主实现；"
            "无 UI 沿用现有不适用处理，不创建界面任务。有效确认不重复索取，变更后按原绑定核对有效性。\n"
            "- 本阶段必需产物必须真实写入项目文件（`output/*-research.md`、"
            "`output/*-prd.md`、`output/*-architecture.md`、`output/*-uiux.md`），"
            "不能只在聊天中口头描述。\n"
            "- 文档确认后，Spec 与任务分别写入 `.fundev/changes/<id>/proposal.md`"
            "和 `.fundev/changes/<id>/tasks.md`。\n"
            "\n"
            "### research 双引擎\n"
            "\n"
            "**引擎 1: 本地知识发现** — 优先读取 `knowledge/`"
            " 和 knowledge-bundle.json，并在当前宿主里把结论沉入 `output/*-research.md`。\n"
            "\n"
            "**引擎 2: 宿主联网研究** — WebFetch/WebSearch 搜索同类产品、"
            "竞品和官方文档，写入 `output/*-research.md`。\n"
            "\n"
            "将与本轮有关、已核对适用性的研究结论写入相应文档并保留来源，"
            "不要求每份文档重复全部研究结果。"
        )

    def _section_changed_surface_contract(self) -> str:
        return (
            "## 改动范围登记（文档确认后、创建 Spec 时执行）\n"
            "\n"
            "- 只登记已经由文档和用户确认的改动范围，不根据项目技术栈猜测已有项目的范围。\n"
            "- 普通流程在三份核心文档确认前启动完整流水线时，不填写改动范围参数"
            "（`--changed-surfaces`）；文档已经确认后的恢复或定向执行才可以填写。\n"
            "- 可用范围包括：产品（`product`）、架构（`architecture`）、界面规范（`uiux`）、"
            "前端（`frontend`）、界面与交互（`ui`）、路由（`route`）、样式（`style`）、"
            "组件（`component`）、后端（`backend`）、接口（`api`）、数据（`data`）、"
            "权限（`authorization`）。\n"
            "- 范围明确时，优先通过本地治理命令创建 Spec，例如："
            "`fundev spec propose <id> --title <标题> --description <描述> "
            "--changed-surfaces backend api --work-mode evolve "
            "--governance-depth architectural`。这里的已有项目增量迭代（`evolve`）和"
            "架构级治理（`architectural`）分别说明改动方式与检查强度。\n"
            "- 修复明确缺陷时可使用："
            "`fundev spec propose <id> --title <标题> --description <描述> "
            "--changed-surfaces backend api --work-mode patch --governance-depth bounded`。"
            "缺陷修复（`patch`）和边界清楚（`bounded`）不会自动跳过阶段，只生成只读建议。\n"
            "- 文档已经确认后，运行完整流水线的恢复或定向执行可使用："
            "`fundev pipeline <需求> --changed-surfaces backend api "
            "--governance-depth architectural`。\n"
            "- 范围不确定时不要填写（`--changed-surfaces`）；系统必须保留完整九阶段建议，"
            "不能为了省步骤而猜测。\n"
            "- 阶段范围建议（`scope_advisory`）只用于说明，缩减建议必须审批，"
            "不能自动修改真正阶段决定（`resolution`）或跳过确认步骤。"
        )

    def _section_knowledge_contract(self) -> str:
        return (
            "## 本地知识库契约（强制）\n"
            "\n"
            "- 存在 `knowledge/` 时，research 与文档阶段优先读取相关知识文件。\n"
            "- 存在 `output/knowledge-cache/*-knowledge-bundle.json` 时，"
            "先读取 local_knowledge / web_knowledge / research_summary。\n"
            f"- {knowledge_authority_guidance()}\n"
            "- 遇到与当前项目决定不一致的指导，指出具体差异与影响；"
            "未解决的重要冲突交给用户决定，普通实现细节由宿主给出有依据的选择。\n"
            "- 运行时读取知识及记录引用，不自行修订、吸收或淘汰 Fundev 的知识和规则。"
            "这些内容由外层开发模型、维护者和社区通过变更审查维护。"
        )

    def _section_product_method_guidance(self) -> str:
        return (
            "## 方法吸纳：Forge、需求审查与 Grill with Docs\n"
            "\n"
            "- 先读已有需求、决定和相关代码，复用已回答内容；这些方法没有固定先后，"
            "不增加阶段、用户命令或独立流程。\n"
            "- 价值不清时，比较问题证据、替代方案、收益与维护成本，提出关键假设和"
            "可观察的低成本验证。商业、内部效率和学习目标分别评价；不编造证据，"
            "是否继续由用户决定。目标已明确时不重复立项论证。\n"
            "- 需求审查只追问影响本轮的角色、主流程、异常、权限、范围和验收缺口，"
            "给出建议与依据。能从资料回答的先读取；关键歧义解决后即结束，"
            "其他未决事项统一写入 `.fundev/parking-lot.json` 记录暂缓原因、重启条件与临时折衷（不在核心文档正文保留待定占位），不无限追问。\n"
            "- 业务词义冲突时，对照文档和代码，用具体场景明确含义、作用域、别名与"
            "边界；不默认旧代码正确，不机械改名。优先复用项目权威词表，"
            "否则写入 PRD 术语表；不臆造定义或用通用技术缩写填充业务词表。\n"
            "- 价值结论留在调研，需求和验收留在 PRD，词义只维护一个来源，"
            "技术取舍留在架构。只有难逆、需背景解释且有真实取舍的决定才写 ADR。"
            "方法切换不复制文档；变更已确认需求时仍遵守原确认合同。\n"
            "\n"
            "### 在当前阶段完成方法闭环\n"
            "\n"
            "- **Forge**：从用户目标判断是澄清、检验还是改进想法；归纳中心主张与"
            "事实/假设，先查资料，再针对最影响决定的问题给出建议与反方理由。"
            "每轮依据回答更新判断、备选方案和理由；信息推翻原假设时修正方案，"
            "不要重复已解决问题。结尾保留采用/放弃选项、依据、待验证项和下一步。\n"
            "- **需求审查**：引用原需求编号或章节，逐项对照意图、角色、行为、边界、"
            "验收及已存在的设计/任务。发现项说明来源、影响与建议，区分关键缺口"
            "和可选优化。收到决定后定向更新原文，保留编号与无关内容；回读并逐项"
            "复核矛盾、验收与引用，不为补追溯而提前创建 Spec。\n"
            "- **Grill with Docs**：先读词表、需求、架构和相关代码，只列本轮未决"
            "设计分支与依赖，先解决影响下游的决定。用具体场景讨论词义、业务规则、"
            "接口或重要取舍，给建议与代价；收到回答后更新相关分支与原权威文档，"
            "再用场景检查一致性。未修复的代码差异须留作待实现。\n"
            "- **写入与交接**：只要求审查时给发现与拟修改内容；已有修改授权时"
            "定向写回并回读，不重复索要同一授权。暂停时记录已决定、未决影响与"
            "继续动作，恢复先读后接续。方法结论不能代替用户文档/预览确认，"
            "不重置当前阶段、不跳过质量与交付，不自动修改确认状态或扩大实施范围。\n"
            "- 需要详细方法且项目中存在 "
            "`knowledge/product/product-discovery-and-prd-deep-dive.md` 时按需读取。"
            "文件不存在时使用以上自包含步骤，不要求用户安装第三方方法。"
        )

    def _section_evidence_and_handoff_guidance(self) -> str:
        return (
            "## 需求、验证与交接的适用方法\n"
            "\n"
            "- 需求写清前提/触发、主体与可观察结果，沿用原编号关联验收和已有设计。"
            "数值目标须有项目依据；表格与模板示例不是已确认需求或已通过证据。"
            "未进入 Spec 时不为填追溯表提前创建任务。\n"
            "- 测试按风险选择层次、环境和范围，使用项目现有工具；验证可对应需求、"
            "缺陷、不变量或兼容合同。先确认环境可执行，区分计划、实际执行、跳过"
            "与失败，不因局部测试通过就宣称整个项目可发布。\n"
            "- 保留 TDD：预期来自需求/契约，确认红灯确为目标行为失败，再修实现并回归。"
            "公共接口或共享状态变化要查旧调用方；缺少基线不宣称回归率零。高风险断言"
            "可用反例或隔离副本中的定向变异复核，不在共享工作区注入缺陷。\n"
            "- 单独核对测试与门禁差异：删除断言、新增跳过、修改快照或阈值须解释"
            "原因和保护范围。正式预期变化可以更新测试；不能把真实缺陷静音换绿，"
            "也不能见到测试变更就一概判为作弊。\n"
            "- 评审发现附位置、触发条件、影响和证据；正确性、需求、契约、安全或"
            "数据问题可阻断，风格与额外功能归可选。缺资料说明未验证，独立性不足"
            "如实标为自检；报告生成成功不等于检查通过。既有质量阈值与确认门不变。\n"
            "- 暂缓的架构妥协与未决决策统一归口写入 `.fundev/parking-lot.json`"
            "（通过 `fundev parking add` 维护并自动同步至 `SESSION_BRIEF.md`，交付前必决项加 `--blocks-delivery`），"
            "保持核心 PRD/架构文档只记录已生效定论、不留 `TBD`/待定/暂缓补丁；"
            "解除挂起时必须先更新核心文档写回最终定论，再传入真实存在的文档路径（支持 `#锚点` 标题校验）与 `--notes` 执行 `fundev parking resolve`，"
            "文档残留泄漏、空回写或未解除的交付阻塞项会被 `workflow_guard` / `QualityGate` / `ReleaseReadiness` / `Delivery` 直接拦截。"
            "交接保留已定理由、改动文件、验证命令/环境/结果和下一步，引用原始证据；"
            "恢复先核对文件与状态，不引入第二套独立工作流或记忆服务。\n"
            "- 文档确认后的 Spec 补实际文件/接口、版本依据、非目标及验证步骤，未知先核对。"
            "接口兼容看真实消费者的方法、输入输出、错误与权限语义，不只看路径或字段增删。\n"
            "- 仅当产品运行时调用模型时，按用户选型核对产品配置及实际能力；不继承开发"
            "宿主厂商、不读取或复制其凭据。配置缺失明确说明，不暗中回退外部服务；"
            "单供应商不强制多模型路由，非 AI 产品不新增模型依赖。\n"
            "- 数据界面沿用冻结设计，按真实场景处理异步状态：过期响应不覆盖新结果，"
            "失败不伪装空态或成功，保存失败保留可安全保留的输入，权限变化隔离旧缓存。"
            "模板演示数据/占位不当真实交付，非 UI 改动不新增页面。\n"
            "- 测试复用足够轻的隔离；清理前核对精确资源归属，只清理本轮创建的资源。"
            "恢复先核对授权、版本与数据兼容，再验证恢复后行为；未运行平台单列。"
            "手册或演练不是生产操作授权，也不是生产恢复证据。\n"
            "- 方法/提示评测看实际回答、文件与操作；经证实的失败补入原项目案例。"
            "主观评审用已知对错案例复核尺度，按风险重复并保留全部结果，不挑最好一次。\n"
            "- 需要细节且文件存在时，按问题读取 "
            "`knowledge/testing/testing-strategy-deep-dive.md`、"
            "`knowledge/development/code-review-quality-complete.md` 或 "
            "`knowledge/architecture/adr-template-and-examples.md`；不存在则使用以上指导。\n"
            "- 特定问题再按需读取已有知识：接口看 `knowledge/development/api-contract-and-versioning-guide.md`；"
            "产品模型看 `knowledge/ai/ai-model-selection-and-routing-strategy.md`；"
            "方法评测看 `knowledge/ai/agent-evaluation-benchmark.md`；"
            "异步界面看 `knowledge/design/ui-full-lifecycle-cross-platform-playbook.md`；"
            "恢复看 `knowledge/cicd/release-readiness-gate.md`。文件不存在不要求安装第三方程序。"
        )

    def _section_session_continuity(self) -> str:
        return (
            "## 会话连续性契约（强制）\n"
            "\n"
            "- 若存在 `.fundev/SESSION_BRIEF.md`，每次继续前必须先读取。\n"
            '- 用户在确认门/返工门说"改/补充/确认/继续"等，属于流程内动作，不退回普通聊天。\n'
            "- 修改后留在当前门里，总结变化并再次等待确认。\n"
            "- UI 不满意 -> 先更新 `output/*-uiux.md`，再重做前端 + UI review。\n"
            "- 架构不合理 -> 先更新 `output/*-architecture.md`，再调整 Spec/实现。\n"
            "- 质量不达标 -> 先修复，重新执行 quality gate + proof-pack。\n"
            "- 启用 policy 时不得默认建议降低治理强度。"
        )

    def _section_jam_first_response_contract(self) -> str:
        return (
            "## 首轮响应契约（强制）\n"
            "\n"
            "- 第一轮说明 Fundev 冲刺模式已激活；新赛事从 research 开始。恢复已有流程时读取 SESSION_BRIEF，接续实际阶段和未完成确认门，不得重置为 research。\n"
            "- 先快速理解需求，再做极短顺位思考：作品类型、评委 wow 点、必须完成项、主动放弃项。\n"
            "- 如果用户需求模糊，最多只补 1 个关键问题；能合理假设时直接给出假设并推进，不展开长澄清。\n"
            "- 先完成 fast research，再写 compact research / PRD / architecture / UIUX。\n"
            "- 文档确认后创建 compact Spec，然后直接进入 full-stack sprint。\n"
            "- 不要在冲刺模式里重新切回标准 Fundev 的 preview confirm / 长质量闭环。\n"
            "- 若会落盘 workflow state，必须把 `flow_variant = jam` 一起写入。\n"
        )

    def _section_jam_first_response_template(self) -> str:
        descriptions = {
            "作品类型": "官网类 / 小游戏类 / 工具类，三选一。",
            "评委 wow 点": "本次成品最值得被记住的一个亮点。",
            "P0 主路径": "半小时内必须真正跑通的一条演示路径。",
            "主动放弃项": "本轮明确不做的部分，避免范围失控。",
            "关键假设": "只有在用户没说清时才写，最多 1 到 2 条。",
        }
        bullets = "\n".join(
            f"- `{item}`：{descriptions[item]}" for item in JAM_FIRST_RESPONSE_TEMPLATE
        )
        return (
            "## 首轮输出模板（强制）\n"
            "\n"
            "冲刺模式首轮回复不要展开成长讨论。优先用极短结构锁定范围，然后立即进入 research：\n"
            "\n"
            f"{bullets}\n"
            "\n"
            "- `评委 wow 点` 要聚焦一个能被截图、讲解或实际操作看到的瞬间。\n"
            "- 锁定 `作品类型` 后，必须立刻选 1 套比赛设计包，不允许自由混搭到页面变丑。\n"
            "如果需求不缺关键信息，就不要反问。直接按这个模板给出判断，然后开始 fast research 和 compact 文档。"
        )

    def _section_jam_research_protocol(self) -> str:
        priority_lines = "\n".join(f"- {item}" for item in JAM_RESEARCH_PRIORITIES)
        query_lines = "\n".join(f"- {item}" for item in JAM_SEARCH_QUERIES)
        return (
            "## 冲刺模式顺位思考与联网研究协议（强制）\n"
            "\n"
            "比赛里 research 不是写长分析，而是用最短时间做出正确决策。顺位思考和联网搜索必须直接服务于范围压缩和稳定交付。\n"
            "\n"
            "### Research 优先级\n"
            f"{priority_lines}\n"
            "\n"
            "### 联网搜索默认方向\n"
            f"{query_lines}\n"
            "\n"
            "research 结束前，至少要回答清楚：这题属于什么题型/复杂度、wow 点是什么、P0 主路径是什么、主动放弃什么、回退栈是什么。"
        )

    def _section_jam_compact_doc_template(self) -> str:
        compact_sections = "\n".join(
            f"- `{name}.md`：{'、'.join(sections)}。"
            for name, sections in (
                ("research", JAM_COMPACT_DOC_SECTIONS["research"]),
                ("prd", JAM_COMPACT_DOC_SECTIONS["prd"]),
                ("architecture", JAM_COMPACT_DOC_SECTIONS["architecture"]),
                ("uiux", JAM_COMPACT_DOC_SECTIONS["uiux"]),
            )
        )
        return (
            "## 比赛短文档模板（强制）\n"
            "\n"
            "冲刺模式的文档必须真实落盘到 `output/*`，但只保留比赛需要的信息：\n"
            "\n"
            f"{compact_sections}\n"
            "- `spec`：只保留一个 sprint 清单，按 `P0 -> P1 -> polish` 排序。\n"
            "\n"
            "### 推荐标题骨架\n"
            "- `research.md`：`# 题目理解` `# 参考风格` `# Wow 点` `# 主动放弃项`\n"
            "- `prd.md`：`# 作品目标` `# P0 主路径` `# P1 Wow 点` `# P2 可选项` `# 非目标`\n"
            "- `architecture.md`：`# 主循环` `# 技术栈` `# 数据流` `# 最小后端` `# 降级方案`\n"
            "- `uiux.md`：`# 视觉方向` `# 首屏/主界面` `# 关键交互` `# 动效重点` `# 设计 Token`\n"
            "- `spec`：`# Sprint Checklist` 下只列 `P0`、`P1`、`Polish`\n"
            "\n"
            "不要把文档写成长方案、长竞品分析或完整工程规划。文档存在的目的，是帮你更快做出更像成品的作品。"
        )

    def _section_jam_design_system(self) -> str:
        pack_lines = []
        for pack in get_jam_design_packs():
            pack_lines.append(
                f"### {pack.label}\n"
                f"- 适用：{pack.fit_for}\n"
                f"- 字体：{pack.typography}\n"
                f"- 色彩：{pack.color_story}\n"
                f"- 动效：{pack.motion_signature}\n"
                f"- 组件方向：{pack.component_direction}\n"
                f"- 守卫：{pack.guardrail}\n"
            )
        pack_block = "\n".join(pack_lines)

        return (
            "## 冲刺模式比赛设计系统（强制）\n"
            "\n"
            "冲刺模式不是自由发挥式 UI。进入冲刺模式后，必须先选 1 套视觉包，再推进文档和实现。\n"
            "\n"
            "### 统一视觉守卫\n"
            "- 先选题型，再选设计包，再冻结 Hero、卡片、按钮、动效层级。\n"
            "- 禁止把多个设计包混着用，导致页面脏乱或像临时拼装。\n"
            "- 禁止默认紫粉渐变、默认系统字体、通用 AI 模板 Hero。\n"
            "- 首屏必须能截图当宣传图，结果页或结束态必须能截图当演示亮点。\n"
            "\n"
            f"{pack_block}"
        )

    def _section_jam_execution_guardrails(self) -> str:
        guardrail_lines = "\n".join(f"- {item}" for item in JAM_EXECUTION_GUARDRAILS)
        failure_lines = "\n".join(f"- {item}" for item in JAM_FAILURE_PROTOCOL)
        module_truth_lines = "\n".join(f"- {item}" for item in JAM_MODULE_TRUTH_RULES)
        return (
            "## 冲刺模式执行守卫（强制）\n"
            "\n"
            "比赛里最致命的问题不是功能少，而是项目起不来、主路径跑不通、卡死在初始化。冲刺模式必须先防错，再求炫。\n"
            "\n"
            "### 快而稳的执行铁律\n"
            f"{guardrail_lines}\n"
            "\n"
            "### 模块真实生效规则\n"
            f"{module_truth_lines}\n"
            "\n"
            "### 失败优先回退协议\n"
            f"{failure_lines}\n"
        )

    def _section_jam_complexity_reduction(self) -> str:
        reduction_lines = "\n".join(f"- {item}" for item in JAM_COMPLEXITY_REDUCTION_RULES)
        pattern_lines = "\n".join(
            f"- 模式：{item['pattern']}\n"
            f"  压缩方式：{item['rewrite_strategy']}\n"
            f"  原因：{item['reason']}"
            for item in JAM_COMPLEXITY_PATTERNS
        )
        return (
            "## 冲刺模式复杂题压缩规则（强制）\n"
            "\n"
            "比赛题目不可能被提前穷举。冲刺模式不应该依赖题库，而要依赖通用压缩原则：先识别复杂度，再把需求压成 30 分钟能交付的 demo slice。\n"
            "\n"
            "### 通用压缩原则\n"
            f"{reduction_lines}\n"
            "\n"
            "### 常见复杂度模式\n"
            f"{pattern_lines}\n"
            "\n"
            "如果遇到未见过的新题，仍按这个顺序处理：识别题型 -> 识别复杂度 -> 砍成主演示切片 -> 锁回退栈 -> 立即开做。"
        )

    def _section_jam_tech_stack_matrix(self) -> str:
        return (
            "## 技术栈快速决策矩阵（核心）\n"
            "\n"
            "收到题目后，根据作品类型**立刻**选择技术栈。不纠结，不混搭。\n"
            "\n"
            "### 决策树\n"
            "\n"
            "```\n"
            "题目类型？\n"
            "|-- 小游戏 / 互动动画\n"
            "|   |-- 纯2D休闲 -> HTML Canvas + Vanilla JS（零依赖，开箱即用）\n"
            "|   |-- 复杂2D游戏 -> Phaser.js（场景管理、物理引擎、精灵动画一体化）\n"
            "|   `-- 3D/沉浸感 -> Three.js + React Three Fiber（如果用React）\n"
            "|\n"
            "|-- 官网 / 展示页 / 落地页\n"
            "|   |-- 纯静态展示 -> HTML + Tailwind CDN + GSAP/Framer Motion\n"
            "|   |-- 需要路由/多页 -> React + Vite + Tailwind + Framer Motion\n"
            "|   `-- 需要SSR/SEO -> Next.js + Tailwind + Framer Motion\n"
            "|\n"
            "|-- 工具 / 应用\n"
            "|   |-- 纯前端工具 -> React + Vite + Tailwind + Zustand\n"
            "|   |-- 需要后端API -> React前端 + Express/Fastify后端\n"
            "|   `-- 实时协作 -> React + Socket.io / WebSocket\n"
            "|\n"
            "`-- 数据看板 / 可视化\n"
            "    |-- 简单图表 -> React + Recharts / Chart.js\n"
            "    |-- 复杂交互 -> React + D3.js\n"
            "    `-- 实时数据 -> React + ECharts + WebSocket\n"
            "```\n"
            "\n"
            "### 赛事推荐组合（已验证能30分钟内交付）\n"
            "\n"
            "| 组合 | 适用场景 | CDN快速启动 | 需要构建 |\n"
            "|------|---------|------------|---------|\n"
            "| **HTML+Tailwind CDN+GSAP** | 展示页/官网 | 是 | 否 |\n"
            "| **React+Vite+Tailwind+Framer** | 工具/应用/多页 | 否 | 是 |\n"
            "| **HTML Canvas+Vanilla JS** | 2D小游戏/互动 | 是 | 否 |\n"
            "| **Phaser.js** | 复杂2D游戏 | 是 | 否 |\n"
            "| **Three.js** | 3D展示/沉浸 | 是 | 否 |\n"
            "\n"
            "**赛事铁律**: 能用 CDN 零构建的优先用 CDN，省掉构建和配置时间。\n"
        )

    def _section_jam_game_templates(self) -> str:
        return (
            "## 小游戏开发模板库（核心）\n"
            "\n"
            "### 模板1: HTML Canvas 游戏骨架\n"
            "适用于所有 2D 休闲游戏（贪吃蛇、打砖块、弹球、飞机大战等）。\n"
            "骨架包含：Canvas 初始化、游戏主循环、HUD、菜单/结束 Overlay、localStorage 最高分。\n"
            "\n"
            "```html\n"
            "<!DOCTYPE html>\n"
            '<html lang="zh-CN">\n'
            "<head>\n"
            '  <meta charset="UTF-8">\n'
            '  <meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
            "  <title>GAME_TITLE</title>\n"
            "  <style>\n"
            "    * { margin: 0; padding: 0; box-sizing: border-box; }\n"
            "    body { background: #0a0a0a; display: flex; justify-content: center;"
            " align-items: center; min-height: 100vh; font-family: 'Inter', sans-serif; }\n"
            "    #gameContainer { position: relative; }\n"
            "    canvas { display: block; border-radius: 12px;"
            " box-shadow: 0 0 40px rgba(59,130,246,0.3); }\n"
            "    #hud { position: absolute; top: 0; left: 0; right: 0; padding: 16px 24px;"
            " display: flex; justify-content: space-between; color: #fff; font-size: 14px;"
            " font-weight: 600; pointer-events: none; z-index: 10; }\n"
            "    #overlay { position: absolute; inset: 0; display: flex;"
            " flex-direction: column; justify-content: center; align-items: center;"
            " background: rgba(0,0,0,0.8); border-radius: 12px; z-index: 20;"
            " transition: opacity 0.3s; }\n"
            "    #overlay.hidden { opacity: 0; pointer-events: none; }\n"
            "    #overlay h1 { color: #fff; font-size: 36px; margin-bottom: 8px; }\n"
            "    #overlay p { color: #94a3b8; margin-bottom: 24px; }\n"
            "    #overlay button { padding: 12px 32px; border: none; border-radius: 8px;"
            " background: #3b82f6; color: #fff; font-size: 16px; font-weight: 600;"
            " cursor: pointer; transition: transform 0.15s, background 0.15s; }\n"
            "    #overlay button:hover { transform: scale(1.05); background: #2563eb; }\n"
            "    .score-display { background: rgba(255,255,255,0.1); padding: 6px 16px;"
            " border-radius: 20px; backdrop-filter: blur(8px); }\n"
            "  </style>\n"
            "</head>\n"
            "<body>\n"
            '  <div id="gameContainer">\n'
            '    <canvas id="gameCanvas"></canvas>\n'
            '    <div id="hud">\n'
            '      <div class="score-display">Score: <span id="score">0</span></div>\n'
            '      <div class="score-display">Level: <span id="level">1</span></div>\n'
            '      <div class="score-display">Best: <span id="best">0</span></div>\n'
            "    </div>\n"
            '    <div id="overlay">\n'
            "      <h1>GAME_TITLE</h1>\n"
            "      <p>游戏描述</p>\n"
            '      <button id="startBtn">Start Game</button>\n'
            "    </div>\n"
            "  </div>\n"
            "  <script>\n"
            "    const CONFIG = { width: 800, height: 600, bgColor: '#0a0a0a',"
            " accentColor: '#3b82f6', fps: 60 };\n"
            "    const STATE = { MENU: 0, PLAYING: 1, PAUSED: 2, OVER: 3 };\n"
            "    let gameState = STATE.MENU, score = 0, level = 1;\n"
            "    let bestScore = parseInt(localStorage.getItem('game_best') || '0');\n"
            "    const canvas = document.getElementById('gameCanvas');\n"
            "    const ctx = canvas.getContext('2d');\n"
            "    canvas.width = CONFIG.width; canvas.height = CONFIG.height;\n"
            "    const keys = {};\n"
            "    document.addEventListener('keydown', e => { keys[e.key] = true;"
            " e.preventDefault(); });\n"
            "    document.addEventListener('keyup', e => { keys[e.key] = false; });\n"
            "    let lastTime = 0;\n"
            "    function gameLoop(timestamp) {\n"
            "      const dt = (timestamp - lastTime) / 1000; lastTime = timestamp;\n"
            "      ctx.fillStyle = CONFIG.bgColor;\n"
            "      ctx.fillRect(0, 0, CONFIG.width, CONFIG.height);\n"
            "      if (gameState === STATE.PLAYING) { update(dt); draw(); }\n"
            "      requestAnimationFrame(gameLoop);\n"
            "    }\n"
            "    function update(dt) { /* game logic */ }\n"
            "    function draw() { /* render */ }\n"
            "    function addScore(pts) {\n"
            "      score += pts;\n"
            "      document.getElementById('score').textContent = score;\n"
            "      if (score > bestScore) {\n"
            "        bestScore = score; localStorage.setItem('game_best', bestScore);\n"
            "        document.getElementById('best').textContent = bestScore;\n"
            "      }\n"
            "    }\n"
            "    function startGame() {\n"
            "      score = 0; level = 1; gameState = STATE.PLAYING;\n"
            "      document.getElementById('overlay').classList.add('hidden');\n"
            "    }\n"
            "    function gameOver() {\n"
            "      gameState = STATE.OVER;\n"
            "      const o = document.getElementById('overlay');\n"
            "      o.classList.remove('hidden');\n"
            "      o.querySelector('h1').textContent = 'Game Over';\n"
            "      o.querySelector('p').textContent = 'Final Score: ' + score;\n"
            "      o.querySelector('button').textContent = 'Play Again';\n"
            "    }\n"
            "    document.getElementById('startBtn').addEventListener('click', startGame);\n"
            "    document.getElementById('best').textContent = bestScore;\n"
            "    requestAnimationFrame(gameLoop);\n"
            "  </script>\n"
            "</body>\n"
            "</html>\n"
            "```\n"
            "\n"
            "### 模板2: 碰撞检测工具箱\n"
            "\n"
            "```javascript\n"
            "// 矩形碰撞\n"
            "function rectCollision(a, b) {\n"
            "  return a.x < b.x + b.w && a.x + a.w > b.x && a.y < b.y + b.h"
            " && a.y + a.h > b.y;\n"
            "}\n"
            "// 圆形碰撞\n"
            "function circleCollision(a, b) {\n"
            "  const dx = a.x - b.x, dy = a.y - b.y;\n"
            "  return dx*dx + dy*dy < (a.r + b.r) * (a.r + b.r);\n"
            "}\n"
            "// 粒子效果\n"
            "class Particle {\n"
            "  constructor(x, y, color) {\n"
            "    this.x=x; this.y=y; this.vx=(Math.random()-0.5)*8;"
            " this.vy=(Math.random()-0.5)*8;\n"
            "    this.life=1; this.decay=0.02+Math.random()*0.03;"
            " this.size=2+Math.random()*4; this.color=color;\n"
            "  }\n"
            "  update() { this.x+=this.vx; this.y+=this.vy; this.life-=this.decay;"
            " this.vy+=0.1; }\n"
            "  draw(ctx) {\n"
            "    ctx.globalAlpha=this.life; ctx.fillStyle=this.color;\n"
            "    ctx.fillRect(this.x-this.size/2, this.y-this.size/2,"
            " this.size, this.size);\n"
            "    ctx.globalAlpha=1;\n"
            "  }\n"
            "  get dead() { return this.life <= 0; }\n"
            "}\n"
            "```\n"
            "\n"
            "### 模板3: 常见游戏模式速查\n"
            "\n"
            "| 游戏类型 | 核心循环 | 关键对象 | 反馈重点 |\n"
            "|---------|---------|---------|---------|\n"
            "| 贪吃蛇 | 移动->吃食->变长->碰撞检测 | 蛇身数组、食物坐标 | 吃到食物闪烁、蛇身渐变色 |\n"
            "| 打砖块 | 发球->挡板->砖块碰撞 | 挡板、球、砖块网格 | 砖块破碎粒子、连击特效 |\n"
            "| 飞机大战 | 移动->射击->躲避->Boss | 玩家飞机、敌机数组、子弹数组 | 爆炸粒子、屏幕震动 |\n"
            "| 消除游戏 | 选择->匹配->消除->下落 | 网格数组、选中状态、动画队列 | 消除爆炸、连锁得分飞字 |\n"
            "| 跑酷 | 跳跃->障碍->加速->距离 | 角色、障碍物队列、地面 | 跳跃拉伸、落地压缩、速度线 |\n"
            "\n"
            "### 模板4: 游戏HUD/UI组件\n"
            "\n"
            "```javascript\n"
            "// 屏幕震动\n"
            "function screenShake(intensity=5, duration=200) {\n"
            "  const c = document.getElementById('gameContainer');\n"
            "  const start = Date.now();\n"
            "  function shake() {\n"
            "    const elapsed = Date.now() - start;\n"
            "    if (elapsed < duration) {\n"
            "      const f = 1 - elapsed/duration;\n"
            "      c.style.transform = `translate(${(Math.random()-0.5)*intensity*f}px,"
            "${(Math.random()-0.5)*intensity*f}px)`;\n"
            "      requestAnimationFrame(shake);\n"
            "    } else { c.style.transform = ''; }\n"
            "  }\n"
            "  shake();\n"
            "}\n"
            "// 得分飞字\n"
            "function floatingText(x, y, text, color='#fbbf24') {\n"
            "  const el = document.createElement('div');\n"
            "  el.textContent = text;\n"
            "  Object.assign(el.style, { position:'absolute', left:x+'px', top:y+'px',"
            " color, fontSize:'20px', fontWeight:'bold', pointerEvents:'none',"
            " transition:'all 0.8s ease-out', zIndex:'30' });\n"
            "  document.getElementById('gameContainer').appendChild(el);\n"
            "  requestAnimationFrame(() => { el.style.top=(y-60)+'px'; el.style.opacity='0'; });\n"
            "  setTimeout(() => el.remove(), 800);\n"
            "}\n"
            "```\n"
            "\n"
            "### 游戏开发铁律\n"
            "- 核心玩法循环必须完整：开始->游玩->结束->再来一次\n"
            "- 反馈感 > 真实物理：夸张的视觉反馈比物理精确更重要\n"
            "- 操作延迟 < 50ms：任何卡顿都会毁掉游戏体验\n"
            "- 分数/进度必须实时可见\n"
        )

    def _section_jam_page_templates(self) -> str:
        return (
            "## 精美页面模板库（核心）\n"
            "\n"
            "### 设计Token预设（6套赛事验证主题）\n"
            "\n"
            "#### 主题A: 暗夜科技（适合科技/AI/数据类）\n"
            "```css\n"
            ":root {\n"
            "  --bg-primary: #0a0a0f;\n"
            "  --bg-secondary: #111827;\n"
            "  --text-primary: #f1f5f9;\n"
            "  --text-secondary: #94a3b8;\n"
            "  --accent: #3b82f6;\n"
            "  --accent-glow: rgba(59,130,246,0.4);\n"
            "  --gradient-hero: linear-gradient(135deg, #0a0a0f 0%, #1e1b4b 50%, #0a0a0f 100%);\n"
            "  --card-bg: rgba(17,24,39,0.8);\n"
            "  --card-border: rgba(59,130,246,0.15);\n"
            "}\n"
            "```\n"
            "\n"
            "#### 主题B: 日出暖橙（适合教育/社交/正能量）\n"
            "```css\n"
            ":root {\n"
            "  --bg-primary: #fffbf5; --bg-secondary: #fef3e2;\n"
            "  --text-primary: #1c1917; --text-secondary: #78716c;\n"
            "  --accent: #f97316; --accent-glow: rgba(249,115,22,0.3);\n"
            "  --gradient-hero: linear-gradient(135deg, #fffbf5 0%, #fed7aa 100%);\n"
            "  --card-bg: rgba(255,251,245,0.9); --card-border: rgba(249,115,22,0.15);\n"
            "}\n"
            "```\n"
            "\n"
            "#### 主题C: 翡翠绿意（适合环保/健康/生活）\n"
            "```css\n"
            ":root {\n"
            "  --bg-primary: #f0fdf4; --bg-secondary: #dcfce7;\n"
            "  --text-primary: #14532d; --text-secondary: #4d7c0f;\n"
            "  --accent: #16a34a; --accent-glow: rgba(22,163,74,0.3);\n"
            "  --gradient-hero: linear-gradient(135deg, #f0fdf4 0%, #bbf7d0 100%);\n"
            "  --card-bg: rgba(240,253,244,0.9); --card-border: rgba(22,163,74,0.15);\n"
            "}\n"
            "```\n"
            "\n"
            "#### 主题D: 极简黑白（适合工具/效率/专业）\n"
            "```css\n"
            ":root {\n"
            "  --bg-primary: #fafafa; --bg-secondary: #f4f4f5;\n"
            "  --text-primary: #18181b; --text-secondary: #71717a;\n"
            "  --accent: #18181b; --accent-glow: rgba(24,24,27,0.1);\n"
            "  --gradient-hero: linear-gradient(180deg, #fafafa 0%, #e4e4e7 100%);\n"
            "  --card-bg: #ffffff; --card-border: rgba(24,24,27,0.08);\n"
            "}\n"
            "```\n"
            "\n"
            "#### 主题E: 深海蓝绿（适合海洋/探索/游戏）\n"
            "```css\n"
            ":root {\n"
            "  --bg-primary: #042f2e; --bg-secondary: #134e4a;\n"
            "  --text-primary: #ccfbf1; --text-secondary: #5eead4;\n"
            "  --accent: #14b8a6; --accent-glow: rgba(20,184,166,0.4);\n"
            "  --gradient-hero: linear-gradient(135deg, #042f2e 0%, #0f766e 50%, #042f2e 100%);\n"
            "  --card-bg: rgba(19,78,74,0.6); --card-border: rgba(20,184,166,0.2);\n"
            "}\n"
            "```\n"
            "\n"
            "#### 主题F: 赛博朋克（适合潮流/音乐/创意）\n"
            "```css\n"
            ":root {\n"
            "  --bg-primary: #0c0015; --bg-secondary: #1a002e;\n"
            "  --text-primary: #f0e6ff; --text-secondary: #c084fc;\n"
            "  --accent: #e879f9; --accent-secondary: #06ffa5;\n"
            "  --accent-glow: rgba(232,121,249,0.4);\n"
            "  --gradient-hero: linear-gradient(135deg, #0c0015 0%, #2d1b69 50%, #0c0015 100%);\n"
            "  --card-bg: rgba(26,0,46,0.8); --card-border: rgba(232,121,249,0.2);\n"
            "}\n"
            "```\n"
            "\n"
            "**禁止使用**: 紫粉渐变、默认蓝色模板感配色。\n"
            "\n"
            "### 动效预设工具箱\n"
            "\n"
            "```javascript\n"
            "// 1. 滚动渐入（Intersection Observer）\n"
            "function setupScrollReveal() {\n"
            "  const observer = new IntersectionObserver(entries => {\n"
            "    entries.forEach(e => { if(e.isIntersecting) {"
            " e.target.classList.add('revealed'); observer.unobserve(e.target); } });\n"
            "  }, { threshold: 0.1 });\n"
            "  document.querySelectorAll('.reveal').forEach(el => observer.observe(el));\n"
            "}\n"
            "// CSS: .reveal { opacity:0; transform:translateY(30px);"
            " transition:all 0.6s cubic-bezier(0.16,1,0.3,1); }\n"
            "// .reveal.revealed { opacity:1; transform:translateY(0); }\n"
            "\n"
            "// 2. 数字滚动动画\n"
            "function animateNumber(el, target, duration=1500) {\n"
            "  const start = parseInt(el.textContent)||0; const t0 = performance.now();\n"
            "  function update(now) {\n"
            "    const p = Math.min((now-t0)/duration, 1);\n"
            "    const eased = 1 - Math.pow(1-p, 3);\n"
            "    el.textContent = Math.round(start + (target-start)*eased).toLocaleString();\n"
            "    if(p<1) requestAnimationFrame(update);\n"
            "  }\n"
            "  requestAnimationFrame(update);\n"
            "}\n"
            "\n"
            "// 3. 鼠标跟随光晕\n"
            "function setupCursorGlow(container) {\n"
            "  const glow = document.createElement('div');\n"
            "  Object.assign(glow.style, { position:'absolute', width:'400px', height:'400px',\n"
            "    borderRadius:'50%', pointerEvents:'none',\n"
            "    background:'radial-gradient(circle, var(--accent-glow) 0%, transparent 70%)',\n"
            "    transform:'translate(-50%,-50%)', zIndex:'0', opacity:'0.6' });\n"
            "  container.style.position = 'relative';\n"
            "  container.appendChild(glow);\n"
            "  container.addEventListener('mousemove', e => {\n"
            "    const r = container.getBoundingClientRect();\n"
            "    glow.style.left = (e.clientX-r.left)+'px';\n"
            "    glow.style.top = (e.clientY-r.top)+'px';\n"
            "  });\n"
            "}\n"
            "\n"
            "// 4. 打字机效果\n"
            "function typeWriter(el, text, speed=60) {\n"
            "  let i = 0; el.textContent = '';\n"
            "  function type() { if(i<text.length) { el.textContent += text.charAt(i++);"
            " setTimeout(type, speed); } }\n"
            "  type();\n"
            "}\n"
            "\n"
            "// 5. 卡片3D倾斜\n"
            "function setupTiltCard(card, intensity=15) {\n"
            "  card.addEventListener('mousemove', e => {\n"
            "    const r = card.getBoundingClientRect();\n"
            "    const x = (e.clientX-r.left)/r.width - 0.5;\n"
            "    const y = (e.clientY-r.top)/r.height - 0.5;\n"
            "    card.style.transform = `perspective(800px) rotateY(${x*intensity}deg)"
            " rotateX(${-y*intensity}deg) scale(1.02)`;\n"
            "  });\n"
            "  card.addEventListener('mouseleave', () => { card.style.transform = ''; });\n"
            "}\n"
            "```\n"
            "\n"
            "### Hero区域模板（3种高转化布局）\n"
            "\n"
            "#### Hero A: 大标题+CTA+背景动画（通用）\n"
            "```html\n"
            '<section style="min-height:100vh;display:flex;align-items:center;'
            "justify-content:center;position:relative;overflow:hidden;"
            'background:var(--bg-primary)">\n'
            '  <div style="position:absolute;inset:0;opacity:0.5;'
            'background:var(--gradient-hero)"></div>\n'
            '  <div style="position:relative;z-index:10;text-align:center;'
            'max-width:800px;padding:0 24px">\n'
            '    <div style="display:inline-block;padding:6px 16px;border-radius:20px;'
            "background:var(--accent);color:#fff;font-size:13px;font-weight:600;"
            'margin-bottom:24px">Tagline</div>\n'
            '    <h1 style="font-size:clamp(36px,6vw,72px);font-weight:800;'
            'color:var(--text-primary);line-height:1.1;margin-bottom:16px">'
            '主标题 <span style="color:var(--accent)">关键词高亮</span></h1>\n'
            '    <p style="font-size:18px;color:var(--text-secondary);margin-bottom:32px;'
            'max-width:600px;margin-left:auto;margin-right:auto">副标题</p>\n'
            '    <div style="display:flex;gap:12px;justify-content:center">\n'
            '      <a href="#cta" style="padding:14px 32px;border-radius:8px;'
            "background:var(--accent);color:#fff;text-decoration:none;"
            'font-weight:600">Primary CTA</a>\n'
            "    </div>\n"
            "  </div>\n"
            "</section>\n"
            "```\n"
            "\n"
            "#### Hero B: 左文右图（产品/工具类）\n"
            "```html\n"
            '<section style="min-height:100vh;display:grid;'
            "grid-template-columns:1fr 1fr;align-items:center;gap:48px;"
            'padding:80px 48px;background:var(--bg-primary)">\n'
            "  <div>\n"
            '    <h1 style="font-size:48px;font-weight:800;'
            'color:var(--text-primary)">标题</h1>\n'
            '    <p style="font-size:18px;color:var(--text-secondary);'
            'margin-bottom:24px">描述</p>\n'
            '    <button style="padding:12px 28px;border-radius:8px;'
            "background:var(--accent);color:#fff;border:none;"
            'font-weight:600;cursor:pointer">Get Started</button>\n'
            "  </div>\n"
            '  <div style="aspect-ratio:4/3;border-radius:16px;'
            'background:var(--card-bg);border:1px solid var(--card-border)"></div>\n'
            "</section>\n"
            "```\n"
            "\n"
            "#### Hero C: 全屏动态背景+居中标题（展示类）\n"
            "```html\n"
            '<section style="height:100vh;display:flex;align-items:center;'
            'justify-content:center;position:relative">\n'
            '  <div style="position:absolute;inset:0;'
            'background:var(--gradient-hero);z-index:1"></div>\n'
            '  <div style="position:relative;z-index:10;text-align:center;color:#fff">\n'
            '    <h1 style="font-size:clamp(40px,8vw,80px);font-weight:900;'
            'text-shadow:0 2px 20px rgba(0,0,0,0.3)">主标题</h1>\n'
            '    <p style="font-size:20px;max-width:600px;margin:16px auto 0;'
            'opacity:0.85">副标题</p>\n'
            "  </div>\n"
            "</section>\n"
            "```\n"
            "\n"
            "### 页面开发铁律\n"
            "- 首屏3秒内传达核心价值，不允许普通模板感\n"
            "- 至少一个让人记住的动效瞬间（鼠标跟随/数字滚动/粒子背景）\n"
            "- 所有颜色使用 CSS 变量，不硬编码 hex\n"
            "- 移动端至少可用，桌面端完美\n"
        )

    def _section_jam_competition_doc_templates(self) -> str:
        return (
            "## 赛事文档模板库（核心）\n"
            "\n"
            "比赛不只看代码，**文档和演示决定最终名次**。以下模板在 Spec 确认后立即生成。\n"
            "\n"
            "### 模板1: 参赛项目 README\n"
            "\n"
            "```markdown\n"
            "# PROJECT_NAME\n"
            "\n"
            "> 一句话描述项目核心价值（评委3秒内能理解）\n"
            "\n"
            "## 项目亮点\n"
            "- 亮点1（技术实现/设计/创新）\n"
            "- 亮点2\n"
            "- 亮点3\n"
            "\n"
            "## 技术栈\n"
            "\n"
            "| 层级 | 技术 | 选型理由 |\n"
            "|------|------|----------|\n"
            "| 前端 | XXX | 快速/美观/生态 |\n"
            '| 后端 | XXX（如无则写"纯前端"） | 必要性 |\n'
            "| 数据 | XXX | 轻量/够用 |\n"
            "| 部署 | XXX | 一键/零配置 |\n"
            "\n"
            "## 快速开始\n"
            "```bash\n"
            "npm install && npm run dev\n"
            "```\n"
            "\n"
            "## 功能演示路径\n"
            "1. 打开首页 -> 看到XXX\n"
            "2. 点击XXX -> 触发XXX\n"
            "3. 完成XXX -> 看到结果\n"
            "```\n"
            "\n"
            "### 模板2: 技术亮点文档\n"
            "\n"
            "```markdown\n"
            "## 1. 创新点：XXX\n"
            "**问题**: 为什么要做这个\n"
            "**方案**: 具体怎么实现的\n"
            "**效果**: 数据/截图/对比\n"
            "\n"
            "## 2. 技术难点突破：XXX\n"
            "**挑战**: 遇到什么问题\n"
            "**解决**: 怎么解决的\n"
            "**收获**: 学到了什么\n"
            "```\n"
            "\n"
            "### 模板3: 演示脚本（30秒版 + 2分钟版）\n"
            "\n"
            "```markdown\n"
            "## 30秒电梯演讲\n"
            "大家好，我们是TEAM_NAME。我们做了PROJECT_NAME。\n"
            "它解决的核心问题是【痛点】。我们的方案是【一句话方案】。\n"
            "最大的亮点是【wow点】。谢谢！\n"
            "\n"
            "## 2分钟完整演示\n"
            "### 开场（15秒）：我们注意到一个问题... 切到首页展示痛点场景\n"
            "### 核心演示（60秒）：按功能顺序走一条完整主路径\n"
            "### 亮点展示（30秒）：展示技术亮点/创新设计\n"
            "### 总结（15秒）：一句话总结核心价值 + 未来展望\n"
            "\n"
            "## 演示注意\n"
            "- 准备备用演示路径（主路径出问题时的Plan B）\n"
            "- 数据预填充，不要现场输入\n"
            "- 不依赖网络，本地运行\n"
            "```\n"
            "\n"
            "### 模板4: 答辩准备卡\n"
            "\n"
            "```markdown\n"
            "## 必答题\n"
            "1. 技术方案为什么这样选？ -> 性能/生态/时间权衡\n"
            "2. 再给一周时间优先做什么？ -> 核心体验/用户反馈\n"
            "3. 最大的技术挑战？ -> 具体问题+解决方案\n"
            "4. 和竞品相比核心差异？ -> 创新点+用户价值\n"
            "5. 用户体验有什么特别设计？ -> 细节+数据支撑\n"
            "\n"
            "## 加分回答（主动提及）\n"
            "- 我们不只做了功能，还关注了XXX细节\n"
            "- 我们在有限时间内做了降级方案确保演示稳定\n"
            "\n"
            "## 减分避免\n"
            '- 不要说"时间不够所以没做完"\n'
            '- 不要说"这个功能比较简单"\n'
            '- 不要说"AI帮我们写的"（改说"我们利用AI辅助提升了开发效率"）\n'
            "```\n"
            "\n"
            "### 赛事文档铁律\n"
            "- 文档必须落盘到 output/* 和项目根目录 README.md\n"
            "- 技术亮点不能空泛，必须有具体的方案描述\n"
            "- 演示脚本必须提前演练一遍，确保路径完整无断点\n"
            '- 答辩回答不要说"时间不够"或"AI写的"\n'
        )

    def _section_jam_project_archetypes(self) -> str:
        playbook_lines = []
        for playbook in get_jam_archetype_playbooks():
            preferred_packs = " / ".join(playbook.preferred_design_packs)
            playbook_lines.append(
                f"- {playbook.label}：优先 {playbook.focus}。\n"
                f"  默认技术栈：{playbook.default_stack}。\n"
                f"  默认 sprint：{' -> '.join(playbook.sprint_plan)}。\n"
                f"  默认设计包：{preferred_packs}。\n"
                f"  Hero 策略：{playbook.hero_strategy}\n"
                f"  wow 模式：{playbook.wow_pattern}\n"
                f"  运行检查点：{playbook.runtime_checkpoint}\n"
                f"  回退栈：{playbook.fallback_stack}"
            )
        playbook_block = "\n".join(playbook_lines)
        return (
            "## 作品类型决策模板\n"
            "\n"
            "进入冲刺模式后，优先先判断当前更像哪一类题，再决定研究和实现重心：\n"
            "\n"
            f"{playbook_block}\n"
            "\n"
            "如果需求跨多类，默认选最容易形成强演示效果的那一类做主轴，其余只做辅助。"
        )

    def _section_jam_archetype_detection_hints(self) -> str:
        detection_lines = "\n".join(
            f"- 如果需求强调{hint}" for hint in JAM_ARCHETYPE_DETECTION_HINTS
        )
        return (
            "## 题型识别提示\n"
            "\n"
            "在首轮判断时，优先用需求关键词快速归类，不要犹豫太久：\n"
            "\n"
            f"{detection_lines}\n"
            "- 如果用户同时提到官网 + 交互玩法，先判断评审更容易记住哪一面，把那一面作为主轴。\n"
        )

    def _section_jam_quality_floor(self) -> str:
        floor_lines = "\n".join(f"- {item}" for item in JAM_QUALITY_FLOOR)
        judge_lines = "\n".join(f"- {item}" for item in JAM_JUDGE_CHECKLIST)
        return (
            "## 比赛质量底线\n"
            "\n"
            "即使在半小时里，也必须守住这些底线：\n"
            "\n"
            f"{floor_lines}\n"
            "\n"
            "### 评委视角自检\n"
            f"{judge_lines}\n"
        )

    def _section_jam_competition_tools(self) -> str:
        return (
            "## 赛事专用能力\n"
            "\n"
            "### 评委视角优化\n"
            "- 每个作品必须有一个2分钟能讲完的完整演示故事线\n"
            "- 标题/首屏/Hero区域在3秒内传达核心价值\n"
            "- 结果页/完成页让评委有完成感，而不是半成品感\n"
            "- 动效不在于多，在于有1-2个让人记住的瞬间\n"
            "\n"
            "### 降级策略\n"
            "- 后端来不及 -> 用 localStorage / mock API，但要标注demo数据\n"
            "- 多页面来不及 -> 做好单页的完整体验，胜过5个半成品页面\n"
            "- 复杂交互来不及 -> 简化流程，但保留核心闭环\n"
            "- 响应式来不及 -> 保证桌面端完美，移动端可用\n"
            "\n"
            "### 演示准备\n"
            "- 准备一段30秒的口头介绍：这是什么 + 给谁用 + 核心价值 + wow点\n"
            "- 准备一条完整的主流程演示路径（从开始到结束无断点）\n"
            "- 准备一个备选路径（如果主路径出了问题）\n"
            "- 确保首屏截图就能当宣传图用\n"
        )

    def _section_jam_session_continuity(self) -> str:
        return (
            "## 会话连续性契约（强制）\n"
            "\n"
            "- 若存在 `.fundev/SESSION_BRIEF.md`，每次继续前必须先读取。\n"
            '- 用户在冲刺模式里说"改一下 / 再炫一点 / 补个功能 / 继续做"等，属于当前比赛流程内动作。\n'
            "- 文档确认前，任何修改都先落在 compact research / PRD / architecture / UIUX 上。\n"
            "- Spec 之后，任何修改默认回到当前 full-stack sprint，不额外拆出新的长门禁。\n"
        )

    def _section_pre_code_gate(self) -> str:
        return (
            "## 编码前门禁（Spec 确认后、编码开始前必须执行）\n"
            "\n"
            "执行与本轮改动相关的准备；仅当本轮涉及 UI 时才要求 UI 工具链、设计 token 与页面骨架，不为纯后端或 CLI 改动新增界面任务：\n"
            "\n"
            "### 第 1 步：技术栈预研（最关键）\n"
            "- 读取项目依赖文件（package.json / requirements.txt / go.mod 等），"
            "找到主要依赖的精确版本号\n"
            "- 依赖版本、接口或迁移行为不确定时，查阅对应版本的官方文档；"
            "已有资料足够时直接复用，不为每个改动重读整套入门和迁移文档\n"
            "- **不确定 API 写法时，先查官方文档再写代码，永远不要猜**\n"
            "\n"
            "### 第 2 步：读取项目配置\n"
            "- `fundev.yaml` 确认技术栈选择\n"
            "- 框架配置文件、tsconfig.json、.env.example\n"
            "- 已有代码目录结构\n"
            "\n"
            "### 第 3 步：声明 UI 工具链（仅当本轮涉及 UI）\n"
            "- 核对已确认的图标与组件选型及其可用性，按任务需要补齐依赖\n"
            "- 沿用既有选择不重复索要确认，不为纯文字修订安装界面工具链\n"
            "\n"
            "### 第 4 步：确认 API 契约和设计 token\n"
            "- 读取 output/*-architecture.md 中的 API 定义\n"
            "- 仅当本轮涉及 UI 时，读取 output/*-uiux.md 中的设计 token；其他改动核对适用的输入输出与接口契约\n"
            "\n"
            "### 第 5 步：验证对应实现入口与构建\n"
            "- 仅当本轮涉及 UI 时，按 `output/*-architecture.md` 与 `output/*-uiux.md` 直接在宿主里"
            "生成/更新页面结构、组件实现参考与共享类型\n"
            "- 后端、CLI 或配置修改验证各自适用的入口与构建，不要求创建页面或安装图标库\n"
            "- 已有项目先记录适用的构建或测试基线；若任务本身就是修复构建失败，"
            "用原始错误定位修复，不将“先构建成功”设为修复前提。新项目在入口建立后验证\n"
        )

    def _section_phase_enforcement(self) -> str:
        return (
            "## 编码阶段持续治理\n"
            "\n"
            "读取 `.fundev/SESSION_BRIEF.md` 与 `.fundev/workflow-state.json`，"
            "核对当前活动变更与阶段；不另建状态记录。\n"
            "根据阶段调整你的工作重点：research 阶段侧重调研，frontend 阶段侧重 UI 实现，"
            "quality 阶段侧重测试和门禁。\n"
            "\n"
            "每次进入新阶段时宣告: `Fundev | [N/9] 阶段名 开始 | 主导专家: XXX`\n"
            "\n"
            "\n"
            "写文件前核对改动范围及相关输入输出；UI 按已确认的界面规范检查，"
            "Next.js 客户端边界等框架要求仅在对应技术栈适用。功能完成后的验证"
            "统一遵循实现闭环契约，不重复维护一套检查清单。"
        )

    def _section_common_mistakes(self) -> str:
        blocks: list[str] = [
            "## 宿主常犯错误速查（每次编码前扫一眼）",
        ]

        # Top 3 with code examples
        blocks.append(
            "### 错误 1: 使用 emoji 作为图标\n"
            "```tsx\n"
            "// ❌ <button>🔍 搜索</button>\n"
            "// ✅ import { Search } from 'lucide-react'\n"
            "//    <button><Search size={16} /> 搜索</button>\n"
            "```"
        )

        blocks.append(
            "### 错误 2: 紫色渐变 AI 模板\n"
            "```tsx\n"
            "// ❌ bg-gradient-to-r from-purple-500 to-pink-500\n"
            "// ✅ 使用 output/*-uiux.md 定义的品牌色: bg-primary + text-heading-1\n"
            "```"
        )

        blocks.append(
            "### 错误 3: 前后端 API 路径不一致\n"
            "```\n"
            "// ❌ 架构文档写 /api/users，后端实际是 /api/v1/users\n"
            "// ✅ 编码前先确认 output/*-architecture.md 中的 API 路径\n"
            "```"
        )

        # Next.js: one-liner summaries
        if self._is_nextjs_likely():
            blocks.append(
                "### Next.js 常见错误（一行速查）\n"
                "- 用 `<img>` 而非 `next/image` Image 组件\n"
                "- 用 `<a>` 而非 `next/link` Link 组件\n"
                "- 在 Server Component 中使用 useState/useEffect（需 `'use client'` 或改 async）\n"
                "- 用 Express 风格 handler(req,res) 而非 Route Handler export async function GET()"
            )

        return "\n\n".join(blocks)

    def _is_nextjs_likely(self) -> bool:
        """Check if the project is likely using Next.js based on skill name/host hints."""
        name_lower = self.skill_name.lower()
        return "next" in name_lower or "nextjs" in name_lower

    def _section_implementation_closure(self) -> str:
        return (
            "## 实现闭环契约（强制）\n"
            "\n"
            "- 每轮修改后先做最小 diff review 再汇报完成。\n"
            "- 按改动风险运行适用的 build / type-check / test / runtime smoke，"
            "并执行项目已有必过检查。文档排版不要求启动服务；相同代码版本和范围的有效"
            "验证可以复用，新改动、失败或未解决疑点才触发补测。\n"
            "- 验证新增功能接入实际调用路径；公共库接口按其消费者或测试验证，"
            "不因当前项目尚未调用而自动删除。\n"
            "- 新增日志、告警和埋点按实际需求检查触发路径；缺少运行条件时说明未验证。\n\n"
            "### UI 验收取证\n\n"
            f"{UI_REVIEW_EVIDENCE_GUIDANCE.rstrip()}\n"
            "- 页面与关键状态来自已确认 `screen_recipes`；在同一契约的 "
            "`verification_handoff.runtime_targets` 冻结设备、视口、运行生产者与定位方式。"
            "范围变化使原文档确认失效，不新增另一道审批；桌面和原生应用不得冒充 HTTP 双端。\n"
            "- 视觉观察必须逐项对应原始响应中的结构化观察；不能用 PASS/FAIL 关键词"
            "推断自然语言结论，不能在汇总中补齐原响应没有检查的截图或维度。\n"
            "- 截图保存实际尺寸、设备缩放与全页范围；缺少对应依据时保留未验证。"
            "字段格式见包内 `templates/ui-review-evidence.md`。"
        )

    def _section_never_do(self) -> str:
        return (
            "## Never do this\n"
            "\n"
            "- Never jump straight into coding"
            " after `fundev:` or `fundev：`.\n"
            "- Never create Spec or implementation work"
            " before the documents are confirmed.\n"
            "- 未经用户明确确认，禁止创建 `.fundev/changes/*`。\n"
            "- Use local `fundev` CLI for governance actions only;"
            " keep research, drafting, coding, and debugging inside"
            f" {self._host_display_name()}."
        )

    def _section_jam_never_do(self) -> str:
        return (
            "## Never do this\n"
            "\n"
            "- Never skip research, the three compact core documents, or Spec entirely.\n"
            "- Never expand JAM mode back into the full standard Fundev long chain unless the user explicitly asks to switch modes.\n"
            "- Never stop after frontend to wait for a separate preview gate in JAM mode.\n"
            "- Never sacrifice baseline polish and demoability just to move fast.\n"
        )

    def _section_error_recovery(self) -> str:
        return (
            "## 错误恢复策略\n"
            "\n"
            "- 先读原始错误、执行环境和最近相关变化，区分环境/依赖、契约与行为失败。"
            "测试无法收集不是业务检查已失败；只要求诊断时说明原因和拟修复，不改代码。\n"
            "- 有修复授权时，在本轮范围内提出可验证假设、做最小检查和修复，先重跑"
            "原失败检查，再复核受影响旧行为。同一条件反复失败且无新证据时换调查方式，"
            "不要重复相同命令刷绿；有实质进展时继续，不按固定次数机械终止。\n"
            "- 权限拒绝不绕过，缺凭据或需要扩大范围时说明阻碍和下一步。能够安全完成的"
            "相关检查继续；没有必要条件则明确停在哪里，不要求先重试才告知用户。\n"
            "- 上下文过长时保留需求、权限、关键决定、原始失败和已排除假设，按需重读"
            "权威文件。仅当证据指向宿主接入或版本不一致时，才建议相应安装/更新检查。\n"
            "- 需要深入调查且文件存在时读 `knowledge/development/02-playbooks/debugging-playbook.md`；"
            "方法只用于当前问题，不创建新的调度或重试状态系统。"
        )

    def _section_agent_teams(self) -> str:
        return (
            "## Agent Teams 协作（支持 Teams 功能的宿主）\n"
            "\n"
            "专家代表专业视角，不自动创建多个模型或团队。宿主支持且任务已允许委派时，"
            "可按前述工作区所有权约束安排互不干扰的工作：\n"
            "\n"
            "**研究阶段**: PM + ARCHITECT 并行调研\n"
            "**文档阶段**: PRD / Architecture / UIUX 可并行起草\n"
            "**编码阶段**: 仅在接口、阶段前置和写入范围已明确时安排并行工作\n"
            "**质量阶段**: Security + QA + Performance 并行审查\n"
            "\n"
            "使用 Teams 时的约束：\n"
            "- 每个 teammate 必须声明自己的专家角色\n"
            "- teammates 之间通过共享文件（output/*.md）传递上下文\n"
            "- 修改同一文件前必须协调（避免冲突）\n"
            "- 质量门禁结果必须等所有 teammates 完成后汇总"
        )

    def _section_flow_contract(self) -> str:
        return (
            "## Fundev System Flow Contract\n"
            "\n"
            "- FUNDEV_FLOW_CONTRACT_V1\n"
            "- PHASE_CHAIN: research>docs>docs_confirm>spec>"
            "frontend>preview_confirm>backend>quality>delivery\n"
            "- DOC_CONFIRM_GATE: required\n"
            "- PREVIEW_CONFIRM_GATE: required\n"
            "- HOST_PARITY: required"
        )

    def _section_jam_flow_contract(self) -> str:
        return (
            "## Fundev JAM Flow Contract\n"
            "\n"
            "- FUNDEV_JAM_FLOW_CONTRACT_V1\n"
            "- PHASE_CHAIN: research>docs>docs_confirm>spec>build_fullstack>polish>handoff\n"
            "- DOC_CONFIRM_GATE: required\n"
            "- PREVIEW_CONFIRM_GATE: omitted\n"
            "- QUALITY_STYLE: speed_with_showcase_quality"
        )

    def _host_display_name(self) -> str:
        display_map = {
            "deepseek-harness": "DeepSeek Harness",
            "codex": "Codex",
            "codex-cli": "Codex",
            "claude-code": "Claude Code",
            "cursor": "Grok Build",
            "cursor-cli": "Grok Build TUI",
            "windsurf": "Windsurf",
        }
        return display_map.get(self.host, "the host")


class SkillTemplate:
    """Renders a complete SKILL.md file from frontmatter + body content."""

    def __init__(
        self,
        frontmatter: SkillFrontmatter,
        content: FundevSkillContent,
    ) -> None:
        self.frontmatter = frontmatter
        self.content = content

    def render(self, host: str) -> str:
        """Render the full SKILL.md content for the given host."""
        fm_lines = self.frontmatter.to_yaml_lines(host)
        fm_block = "---\n" + "\n".join(fm_lines) + "\n---"
        body = self.content.render_body()
        return fm_block + "\n" + body

    @classmethod
    def for_builtin(cls, skill_name: str, host: str) -> SkillTemplate:
        """Factory: create a template pre-configured for the built-in skill."""
        if skill_name == JAM_SKILL_NAME:
            if host in {"codex", "codex-cli"}:
                fm = SkillFrontmatter(
                    name=skill_name,
                    description="Activate the Fundev JAM competition mode inside Codex CLI.",
                    when_to_use=(
                        "Use when the user says /fundev-jam, fundev-jam:,"
                        " or fundev-jam： followed by a requirement."
                        " Activate the fast competition delivery mode."
                    ),
                )
            else:
                fm = SkillFrontmatter(
                    name=skill_name,
                    description=(
                        "Fundev JAM competition mode for fast, high-quality"
                        " showcase delivery under tight time limits"
                    ),
                    when_to_use=(
                        "Use when the user says /fundev-jam, fundev-jam:,"
                        " or fundev-jam： followed by a requirement."
                        " Activate the competition fast mode."
                    ),
                )
            content = FundevSkillContent(skill_name=skill_name, host=host)
            return cls(frontmatter=fm, content=content)
        if host in {"codex", "codex-cli"}:
            fm = SkillFrontmatter(
                name=skill_name,
                description=(
                    "Use when the user explicitly enters or resumes the Fundev pipeline"
                    " in Codex for research-first, commercial-grade delivery."
                ),
            )
        else:
            fm = SkillFrontmatter(
                name=skill_name,
                description=(
                    "Fundev pipeline governance for research-first,"
                    " commercial-grade AI coding delivery"
                ),
            )
        content = FundevSkillContent(skill_name=skill_name, host=host)
        return cls(frontmatter=fm, content=content)
