"""
AI 提示词生成器 - 生成可直接给 AI 的提示词

开发：Excellent（11964948@qq.com）
功能：将 Spec 转换为 AI 可理解的提示词
作用：用户复制给 AI 即可开始开发
创建时间：2025-12-30
"""

from __future__ import annotations

from pathlib import Path
from typing import cast

from ..artifact_utils import resolve_active_change_id, sanitize_artifact_name
from ..specs.models import TaskStatus
from ..ui_contract_governance import UI_REVIEW_EVIDENCE_GUIDANCE
from ..workflow_contract import knowledge_authority_guidance, readonly_request_guidance
from .prompt_sections import PromptBuilder, PromptSection
from .requirement_parser import RequirementParser

try:
    from ..experts.behavioral_prompts import (
        CODE_STYLE_DONTS,
        FALSE_CLAIMS_DEFENSE,
        NUMERIC_ANCHORS,
        STRUCTURED_OUTPUT_FORMAT,
        SYNTHESIS_RULES,
    )

    BEHAVIORAL_PROMPTS_AVAILABLE = True
except ImportError:
    BEHAVIORAL_PROMPTS_AVAILABLE = False
    NUMERIC_ANCHORS = {}

try:
    from ..experts.loader import load_expert_profiles

    EXPERT_LOADER_AVAILABLE = True
except ImportError:
    EXPERT_LOADER_AVAILABLE = False

try:
    from ..reminders import build_full_reminders

    REMINDERS_AVAILABLE = True
except ImportError:
    REMINDERS_AVAILABLE = False


class AIPromptGenerator:
    """AI 提示词生成器"""

    def __init__(self, project_dir: Path, name: str):
        """初始化提示词生成器"""
        self.project_dir = Path(project_dir).resolve()
        self.name = name
        self._prompt_workflow: dict | None = None

        # 加载专家工具箱（用于注入多维度审查指令）
        try:
            from ..experts.toolkit import load_expert_toolkits

            self._toolkits = load_expert_toolkits()
        except Exception:
            self._toolkits = {}

    # ------------------------------------------------------------------
    # Main entry point
    # ------------------------------------------------------------------

    def generate(self) -> str:
        """生成 AI 提示词"""
        import yaml  # type: ignore[import-untyped]

        from ..design import UIIntelligenceAdvisor

        config_path = self.project_dir / "fundev.yaml"
        project_config: dict = {}
        if config_path.exists():
            with open(config_path, encoding="utf-8") as f:
                project_config = yaml.safe_load(f) or {}

        self._prompt_workflow = None
        workflow = self._workflow_context()
        description = project_config.get("description", "见 PRD 文档")
        frontend = project_config.get("frontend", "react")
        advisor = UIIntelligenceAdvisor()
        request_mode = RequirementParser().detect_request_mode(description)
        ui_profile = (
            advisor.recommend(
                description=description,
                frontend=frontend,
                product_type=self._infer_product_type(description),
                industry=self._infer_industry(description),
                style=self._infer_style(description),
            )
            if workflow["frontend_required"]
            else {}
        )

        research_content = self._read_document("research")
        prd_content = self._read_document("prd")
        arch_content = self._read_document("architecture")
        uiux_content = self._read_document("uiux")
        plan_content = self._read_document("execution-plan")
        frontend_blueprint = self._read_document("frontend-blueprint")

        change_content, change_id = self._read_change_spec()
        artifact_name = sanitize_artifact_name(change_id) if change_id else self.name

        # Build context dict shared across all sections
        ctx = {
            "name": artifact_name,
            "project_config": project_config,
            "description": description,
            "frontend": frontend,
            "request_mode": request_mode,
            "ui_profile": ui_profile,
            "research_content": research_content,
            "prd_content": prd_content,
            "arch_content": arch_content,
            "uiux_content": uiux_content,
            "plan_content": plan_content,
            "frontend_blueprint": frontend_blueprint,
            "change_content": change_content,
            "change_id": change_id,
            "workflow": workflow,
            "frontend_required": workflow["frontend_required"],
        }

        builder = PromptBuilder()
        self._register_all_sections(builder)
        self._prompt_workflow = workflow
        try:
            return builder.resolve(**ctx)
        finally:
            self._prompt_workflow = None

    # ------------------------------------------------------------------
    # Section registration
    # ------------------------------------------------------------------

    def _register_all_sections(self, builder: PromptBuilder) -> None:
        """Register every prompt section in priority order."""

        builder.register(
            PromptSection(
                name="critical_reminders",
                content_fn=self._section_critical_reminders,
                cacheable=True,
                priority=5,
            )
        )
        builder.register(
            PromptSection(
                name="static_intro",
                content_fn=self._section_static_intro,
                priority=10,
            )
        )
        builder.register(
            PromptSection(
                name="expert_mapping",
                content_fn=self._section_expert_mapping,
                priority=20,
            )
        )
        builder.register(
            PromptSection(
                name="execution_order",
                content_fn=self._section_execution_order,
                priority=30,
            )
        )
        builder.register(
            PromptSection(
                name="tech_stack_rules",
                content_fn=self._section_tech_stack_rules,
                cacheable=True,
                priority=35,
            )
        )
        builder.register(
            PromptSection(
                name="knowledge_constraints",
                content_fn=self._section_knowledge_constraints,
                priority=40,
            )
        )
        builder.register(
            PromptSection(
                name="document_confirmation_gate",
                content_fn=self._section_document_confirmation_gate,
                priority=50,
            )
        )
        builder.register(
            PromptSection(
                name="implementation_rules",
                content_fn=self._section_implementation_rules,
                priority=60,
            )
        )
        builder.register(
            PromptSection(
                name="session_context",
                content_fn=self._section_session_context,
                cacheable=False,
                priority=70,
            )
        )
        builder.register(
            PromptSection(
                name="compact_instructions",
                content_fn=self._section_compact_instructions,
                priority=80,
            )
        )
        builder.register(
            PromptSection(
                name="flow_contract",
                content_fn=self._section_flow_contract,
                priority=90,
            )
        )

    # ------------------------------------------------------------------
    # Section content generators
    # ------------------------------------------------------------------

    def _section_static_intro(self, **ctx: object) -> str:
        name = ctx["name"]
        project_config: dict = ctx["project_config"]  # type: ignore[assignment]
        description = ctx["description"]
        frontend = ctx["frontend"]
        request_mode = ctx["request_mode"]
        return f"""# {name} - AI 开发提示词

> 由 Fundev 自动生成
> 生成时间: {self._get_timestamp()}

---

## 项目概述

**项目名称**: {name}
**项目描述**: {description}
**目标平台**: {project_config.get('platform', 'web').upper()}
**技术栈**:
- 前端: {frontend}
- 后端: {project_config.get('backend', 'node')}

---

## 你的任务

以下是 {name} 的工作指导；只执行本轮已授权的范围，不把规划或只读请求当作实施授权。

{readonly_request_guidance()}

**重要**:
1. **先研究，再三文档，再等待用户确认，再 Spec，再编码，严禁跳步**
2. **优先使用宿主原生联网 / browse / search 能力研究同类产品**
3. **优先读取并继承当前项目 `knowledge/` 与 `output/*-knowledge-bundle.json` 命中的本地知识**
4. **每完成一个任务，标记为 [x]**
5. **遵循规范中的所有要求**
6. **参考架构文档中的技术选型**
7. **如果用户明确表示 UI 不满意、要求改版、重做视觉、页面太 AI 味，必须先更新 `output/*-uiux.md`，再重做前端，并重新执行 frontend runtime 与 UI review**
8. **如果当前任务属于缺陷修复 / bugfix / 回归修复，也不得跳过文档与验证；必须先完成轻量复现分析与补丁文档，再实施修复**
9. **如果当前项目启用了 policy / 强治理策略，不得默认建议关闭红队、降低质量阈值或跳过门禁；只有在用户明确要求降低治理强度时，才可以说明风险后再调整 policy**

---

## 首轮响应契约（首次触发必须执行）

1. 第一轮回复必须明确说明：`Fundev` 流水线已激活，当前不是普通聊天模式。
2. 继续前核对有效记录，当前阶段是 `{self._current_phase()}`；仅在研究阶段待完成时读取 `knowledge/` 与 `output/knowledge-cache/{name}-knowledge-bundle.json`（若存在），再使用宿主原生联网 / browse / search 研究同类产品。
2.1 第一轮回复前，优先读取 `.fundev/WORKFLOW.md` 与 `output/{name}-bootstrap.md`（若存在），把其中的初始化契约视为当前仓库的显式 bootstrap 规则。
3. 第一轮回复必须明确说明固定顺序：
   - research
   - 三份核心文档
   - 等待用户确认
   - Spec / tasks
   - 本轮适用时前端优先并运行验证
   - 标准模式暂停等待用户预览确认（无 UI 和冲刺模式沿用各自合同）
   - 后端 / 测试 / 交付
4. 第一轮回复必须明确说明：三份核心文档完成后会暂停等待用户确认；未经确认不会创建 `.fundev/changes/*`，也不会开始编码。
5. 如果当前需求明显属于 bugfix / regression / hotfix，第一轮回复必须明确说明会先整理问题现象、复现条件、影响范围与回归风险，再输出轻量 PRD / Architecture / UIUX 补丁文档。

---

## 多专家 Agent 架构

Fundev 内置 11 位专家 Agent，每位专家有独立的角色定义、专业目标、思维框架和质量标准。在不同阶段以不同专家的专业身份工作。

### 阶段-专家映射

| 阶段 | 主导专家 | 专业视角 |
|:---|:---|:---|
| 研究 | PRODUCT + PM + ARCHITECT | 产品机会判断 + 用户价值分析 + 技术可行性评估 |
| PRD | PRODUCT + PM | 需求拆解、用户故事、验收标准、商业规则 |
| 架构 | ARCHITECT + DBA | 系统设计、技术选型、API 契约、数据建模 |
| UI/UX | UI + UX | 视觉系统、设计 Token、组件规范、交互设计 |
| Spec | PM + CODE | 任务分解、优先级排序、依赖分析 |
| 前端 | CODE + UI | 组件实现、页面搭建、状态管理、交互还原 |
| 后端 | CODE + DBA | API 实现、数据层、认证授权、性能优化 |
| 质量 | PRODUCT + QA + SECURITY | 闭环复核、测试策略、安全审查、质量门禁 |
| 交付 | PRODUCT + DEVOPS + QA | 交付证据、CI/CD、发布演练、交付打包 |

### 专家角色画像

{self._build_expert_profiles_section()}

### 执行规则

1. **角色切换**: 进入每个阶段时，必须以该阶段主导专家的身份、目标和思维框架工作
2. **交叉审查**: 每个专家完成工作后，下一阶段的专家应验证前序产出是否满足自己的需求
3. **冲突解决**: 当两个专家视角冲突时（如 ARCHITECT 要简单但 SECURITY 要复杂），以用户价值和安全底线为判断标准
4. **知识传递**: 每个阶段的产出是下一阶段的输入，专家必须读取前序文档后再开始工作

---

### 当前请求模式

- `{request_mode}`
- 若为 `bugfix`，请执行轻量补丁流程，不得跳过文档与验证。"""

    def _section_critical_reminders(self, **ctx: object) -> str:
        """关键约束提醒 — 数据驱动加载，从 knowledge/ 和 config 获取规则。"""
        if REMINDERS_AVAILABLE:
            frontend = str(ctx.get("frontend", ""))
            return build_full_reminders(
                frontend=frontend,
                project_dir=self.project_dir,
                knowledge_dir=self.project_dir / "knowledge",
                scoped=self._workflow_context().get("flow_variant") != "jam",
            )
        # Fallback: 基础版（无知识库时）
        return (
            "## 关键约束提醒（每次操作前必读）\n\n"
            "1. **图标系统**: 功能图标只能来自 Lucide / Heroicons / Tabler。"
            "绝对禁止 emoji 作为功能图标。\n\n"
            "2. **AI 模板化禁令**: 禁止紫/粉渐变、emoji 图标、无层级卡片墙。\n\n"
            "3. **自检**: 展示 UI 前自检无 emoji 字符。"
        )

    def _section_tech_stack_rules(self, **ctx: object) -> str:
        """Read the existing architecture before choosing framework-specific methods."""
        frontend = str(ctx.get("frontend", "")).lower().strip()
        universal = (
            "## 技术栈与本次改动\n\n"
            "读取实际依赖版本和已有架构，沿用本次已确认的接口、目录、路由与工具。"
            "与本次有关的 API、版本或迁移行为不确定时，定向查对应版本官方文档；"
            "不要求每轮重读全部入门资料，不凭框架名称迁移项目。\n"
        )
        if frontend in ("next", "nextjs", "next.js"):
            return universal + self._nextjs_rules()
        if frontend in ("nuxt", "nuxtjs", "nuxt.js", "vue"):
            return universal + self._nuxt_vue_rules(frontend)
        return universal

    @staticmethod
    def _nextjs_rules() -> str:
        return (
            "\n## Next.js 适用指导\n"
            "- 先核对实际版本和已有架构中的路由模式；仅使用与该模式匹配的导航、"
            "数据读取和 API 写法，不擅自转换路由目录或替换独立后端。\n"
            "- 涉及组件交互时按实际组件类型核对客户端边界；图片、导航与元数据"
            "沿用已确认方案，相关接口不确定时查该版本官方文档。\n"
            "- 新项目在架构确认时选择路由与服务边界，不从模板推定用户已经选好。\n"
        )

    @staticmethod
    def _nuxt_vue_rules(frontend: str) -> str:
        framework = "Nuxt" if frontend in ("nuxt", "nuxtjs", "nuxt.js") else "Vue"
        return (
            f"\n## {framework} 适用指导\n"
            "- 核对当前版本、已有架构、组件写法、路由、状态管理与后端边界；"
            "本次修改复用已确认选择，不自动替换 API 风格、状态库或独立服务。\n"
            "- 仅对本次使用的组件和接口补充版本核对，保持现有消费者兼容；"
            "迁移或新依赖需要明确的任务依据。\n"
        )

    def _section_expert_mapping(self, **ctx: object) -> str:
        # Expert profiles are already embedded in static_intro via
        # _build_expert_profiles_section().  This section returns empty
        # so there is no duplication; the mapping table lives in static_intro.
        return ""

    def _section_execution_order(self, **ctx: object) -> str:
        name = ctx["name"]
        workflow = self._workflow_context()
        ui_required = bool(ctx.get("frontend_required", workflow["frontend_required"]))
        if workflow.get("flow_variant") == "jam":
            frontend_steps = "### 前后端一体化开发\n\n沿用冲刺模式合同，不新增独立预览确认。"
        elif ui_required:
            frontend_steps = (
                "### 阶段 3. 前端优先实现并运行验证（CODE + UI 专家主导）\n\n"
                "仅实施本轮已确认的界面范围，展示预览方式、状态和风险。\n\n"
                f"{UI_REVIEW_EVIDENCE_GUIDANCE}\n"
                "### 阶段 3.5. 预览确认\n\n"
                "暂停等待用户预览确认后再进入后端主实现；有效确认不重复索取，"
                "变更后按既有产物绑定检查确认是否仍有效，不用可运行代替确认。"
            )
        else:
            frontend_steps = (
                "### 阶段 3. 界面与预览不适用\n\n本项目无 UI，不创建页面或安排前端运行验证。"
            )
        return f"""## 强制执行顺序

以下是模式中各阶段的工作说明，恢复时只接续当前阶段，不重做已完成任务或已有效确认的步骤。

### 阶段 0. 同类产品研究（PM + ARCHITECT 专家主导）

> 以产品经理的市场洞察 + 架构师的技术评估双重视角工作

1. 如果当前宿主支持联网 / browse / search / web，请先使用宿主原生能力搜索与本需求相近的产品、官网、案例、文档或体验流程。
2. 同时读取当前项目内的本地知识上下文：
   - `knowledge/` 目录下与当前需求相关的知识文件
   - `output/{name}-research.md`
   - `output/knowledge-cache/{name}-knowledge-bundle.json`（若存在）
3. {knowledge_authority_guidance()}
3.1 如果 `output/knowledge-cache/{name}-knowledge-bundle.json` 中存在 `knowledge_application_plan`，必须按其中的阶段应用计划使用本地知识：
   - research 阶段只做对标研究和机会判断
   - PRD / Architecture / UIUX / Spec / Frontend / Backend / Quality / Delivery 各阶段分别继承对应知识条目
   - 标记为 hard constraints 的知识按原要求及显式条件进入相应文档、Spec 或验收，不改变既有门禁
4. 至少总结以下内容后再进入 PRD：
   - 3 到 5 个同类产品或可借鉴对象
   - 共性功能模块
   - 关键用户流程与信息架构
   - 可借鉴的信任设计、商业化表达、交互模式
   - 不应照搬的缺点与本项目的差异化方向
5. 将研究结论写入 `output/{name}-research.md`，并在后续 PRD / 架构 / UIUX 中继承这些结论。

### 阶段 1. 冻结核心文档（PM + ARCHITECT + UI/UX 专家协作）

> PRD 由 PM 专家主导（关注用户价值、商业规则）；架构由 ARCHITECT 专家主导（关注技术选型、系统边界）；UIUX 由 UI/UX 设计师主导（关注视觉系统、组件规范、品牌一致性）

PRD 必须声明 SemVer 版本策略，说明破坏性变更、新功能和修复如何升版。架构必须写明初始版本、发布节奏、版本清单路径和定版责任。两份文档都要按项目实际版本单列 `产品版本：X.Y.Z`，与包清单一致。

1. 先完整读取 `output/*-research.md`
1.0 先读取 `.fundev/WORKFLOW.md` 与 `output/{name}-bootstrap.md`（若存在），确认该仓库已经完成 bootstrap，以及固定触发方式、阶段顺序和产物路径。
2. 再读取 `output/*-prd.md`
3. 再读取 `output/*-architecture.md`
4. 再读取 `output/*-uiux.md`
5. 再读取 `output/*-execution-plan.md`
6. 如果三份核心文档缺失，先补齐文档，不得直接创建 Spec 或开始编码。
7. 如果 `output/knowledge-cache/*-knowledge-bundle.json` 存在，必须先读取其中命中的 `local_knowledge`、`web_knowledge` 与 `research_summary`，并把这些结论继承到文档和实现中。

### 阶段 1.5. 文档确认门（强制暂停）

1. 完成 `output/*-prd.md`、`output/*-architecture.md`、`output/*-uiux.md` 后，必须先向用户汇报：
   - 三份文档路径
   - 每份文档的核心结论
   - 与 research 的承接关系
2. 明确要求用户做二选一反馈：
   - `确认进入 Spec / 开发`
   - `提出修改意见`
3. 如果用户提出修改意见，先只修改文档并再次汇报，不得跳过确认门。
4. **未经用户明确确认，不得创建 `.fundev/changes/*`、不得开始前端、不得开始后端、不得声称进入实现阶段。**

### 阶段 2. 创建 Spec 与任务（PM + CODE 专家协作）

> 以产品经理的需求拆解能力 + 代码专家的技术评估能力协作

1. 仅在用户明确确认三份文档后，才允许创建 `.fundev/changes/*/proposal.md` 与 `tasks.md`
- Spec 必须列出版本变更、更新 CHANGELOG 与编写同版发布说明的任务。
2. Spec 必须完整继承 research、PRD、架构、UIUX 中已经冻结的结论
3. 创建 Spec 后，向用户说明本次 change id、任务总数、前后端实施顺序

{frontend_steps}

### 阶段 4. 后端、联调、测试与交付（CODE + DBA + QA + DEVOPS 专家协作）

> 代码专家负责 API 实现，DBA 专家负责数据层和迁移，QA 专家负责测试策略，DEVOPS 专家负责部署配置

1. 完成当前模式适用的前置阶段与确认后，仅实施本轮需要的后端、数据或联调范围
2. 每完成一项任务立即标记 `[x]`
3. 完成测试、质量门禁、交付清单后，才可以宣称项目完成

### 阶段 4.5. UI 改版返工（UI + UX 专家主导）

> 切换回 UI/UX 设计师身份，从设计系统层面重新审视，而不是从代码层面打补丁

1. 当用户明确表示 UI 不满意、需要改版、要重做视觉、页面太 AI 味时，禁止直接改 CSS 或局部样式。
2. 必须先回到 `output/*-uiux.md`，更新视觉方向、字体系统、版式节奏、组件状态、CTA 层级或信任设计。
3. 然后重做前端实现，并重新执行 frontend runtime 与 UI review。
4. 只有在 UI 改版通过后，才允许继续后续交付动作。

### 阶段 4.6. 架构返工（ARCHITECT + DBA 专家主导）

> 切换回架构师身份，从系统全局视角重新评估，而不是在实现层面打补丁

1. 当用户明确表示架构不合理、模块边界错误、技术方案需要重构、接口设计需要调整时，禁止直接跳到实现细节。
2. 必须先回到 `output/*-architecture.md`，更新系统边界、模块拆分、依赖关系、接口契约、容错与扩展方案。
3. 然后同步调整 Spec / tasks 与相关实现方案，再继续执行。
4. 只有在架构返工通过后，才允许恢复后续实施动作。

### 阶段 4.7. 质量返工（QA + SECURITY 专家主导）

> 切换回 QA 和安全专家身份，以质量和安全视角审视所有产出

1. 当用户明确表示质量不达标、安全问题未解决、交付证据不完整、测试或门禁结果不可接受时，禁止直接宣称完成。
2. 必须先修复相关质量问题，并重新执行 quality gate 与交付证据刷新。
3. 如问题涉及文档、架构或 UI，同步回写对应 `output/*` 文档。
4. 只有在质量返工通过后，才允许继续交付或恢复后续动作。

### 阶段 4.8. 缺陷修复轻量路径（RCA + CODE 专家协作）

> RCA 专家负责根因分析和风险评估，代码专家负责修复实现

1. 如果当前需求是修复已有问题，仍然必须输出文档，但文档应聚焦于：问题现象、复现条件、影响范围、根因假设、修复边界、回归风险。
2. 轻量 bugfix 文档也必须真实写入项目：
   - `output/*-research.md`：记录问题背景、历史行为、同类案例或错误上下文
   - `output/*-prd.md`：记录期望行为与验收条件
   - `output/*-architecture.md`：记录根因、受影响模块、回滚点与回归范围
   - `output/*-uiux.md`：若影响前端，则记录交互、状态或文案补丁
3. 未完成这些补丁文档前，不得直接跳到修复实现。
4. 修复后先验证原失败和受影响行为，执行既有必过检查并刷新相应证据；前端验证仅在本轮涉及 UI 时执行。"""

    def _section_knowledge_constraints(self, **ctx: object) -> str:
        # Knowledge constraints are woven into execution_order (phase 0 steps 2-3)
        # and into session_context (expert section).  Return empty to avoid
        # duplication — the constraints are already present.
        return ""

    def _section_document_confirmation_gate(self, **ctx: object) -> str:
        # The confirmation gate is rendered inside execution_order as phase 1.5.
        # Return empty to avoid duplication.
        return ""

    def _section_implementation_rules(self, **ctx: object) -> str:
        ui_profile: dict = ctx["ui_profile"]  # type: ignore[assignment]
        research_content = cast(str | None, ctx.get("research_content"))
        prd_content = cast(str | None, ctx.get("prd_content"))
        arch_content = cast(str | None, ctx.get("arch_content"))
        uiux_content = cast(str | None, ctx.get("uiux_content"))
        plan_content = cast(str | None, ctx.get("plan_content"))
        frontend_blueprint = cast(str | None, ctx.get("frontend_blueprint"))
        ui_guidance = (
            self._section_ui_implementation_rules(ui_profile)
            if ctx.get("frontend_required", True)
            else ""
        )
        return (
            f"""---

## 核心文档摘要

### 0. 研究报告

{self._excerpt(research_content, 1800) if research_content else f'请查看 output/{ctx["name"]}-research.md'}
...

### 1. PRD (产品需求文档)

{self._excerpt(prd_content, 1800) if prd_content else f'请查看 output/{ctx["name"]}-prd.md'}
...

### 2. 架构设计文档

{self._excerpt(arch_content, 1800) if arch_content else f'请查看 output/{ctx["name"]}-architecture.md'}
...

### 3. UI/UX 设计文档

{self._excerpt(uiux_content, 1800) if uiux_content else f'请查看 output/{ctx["name"]}-uiux.md'}
...

### 4. 执行路线图

{self._excerpt(plan_content, 1400) if plan_content else f'请查看 output/{ctx["name"]}-execution-plan.md'}
...

### 5. 前端蓝图

{(self._excerpt(frontend_blueprint, 1400) if frontend_blueprint else f'请查看 output/{ctx["name"]}-frontend-blueprint.md') if ctx.get("frontend_required", True) else '本次无 UI，不需要前端蓝图。'}
...

---

{self._build_expert_section()}

---

## 开发规范

### 代码规范

1. **遵循项目代码风格**
   - 使用项目已配置的格式化和静态检查工具
   - 遵循现有命名规范

2. **提交规范**
   - Conventional Commits
   - 按已有授权提交；提示词生成和测试通过不构成提交、推送或发布授权
   - Commit message 清晰描述变更

3. **测试规范**
   - 项目配置及现有默认质量要求继续有效；覆盖率目标不由通用提示另行指定
   - 每个功能点都有测试
   - 沿用适合本项目的现有测试工具

{ui_guidance}

### 实现收尾与自审闭环（必须遵守）

1. 每轮代码修改完成后，必须先做一次最小 diff review，再汇报"已完成"。
2. 按本轮风险运行适用的 `build / compile / type-check / test / runtime smoke` 和已有必过检查；同代码与范围的有效证据可复用，未执行项如实说明。
3. 对本轮新增的函数、方法、字段、组件、配置、日志埋点，核验其实际用途；公共库接口通过消费者或契约测试验证，不因本仓库尚未调用而自动删除。
4. 不用未接入功能或无效兜底冒充完成；合法公共接口与有依据的后续记录不作为自动删除对象。
5. 如果新增的是日志、恢复逻辑、告警、埋点，必须验证它们会在真实路径上触发，不能只把方法写进去却不挂到入口。
6. 结束汇报时必须说明：运行了哪些命令、修掉了哪些报错或 warning、还有哪些残余风险。
7. **测试完整性反作弊红线**：严禁通过注释断言（`# assert` / `// expect`）、无条件跳过标记（`@pytest.mark.skip` / `it.skip`）或空断言占位测试来换取绿灯；合法的平台或环境条件跳过必须带有明确的动态条件守卫。
8. **多视角与按风险分级自审**：常规微调做极简自检，高风险变更按“架构一致性、安全防御、性能并发、契约兼容”四视角逐一复核；发现缺证据时如实标明未验证。
9. **设计双方案与词表契约**：重大架构选型需给出至少 2 个独立备选方案及放弃理由（常规 CRUD 与局部微调豁免）；核心业务实体严格沿用 PRD 领域词汇表的唯一标准名称与禁用别名约定。
10. **未决事项独立停泊硬门禁**：暂缓或妥协决策统一通过 `fundev parking add` 写入 `.fundev/parking-lot.json`（同步至 `SESSION_BRIEF.md`；交付前必须拍板的项附加 `--blocks-delivery`），核心 PRD/架构文档禁止残留 `TBD`/`[待定]`/暂缓补丁；解除时必须先修改核心文档写回最终定论，再携带真实非空文档及命中的 `#锚点` 与 `--notes` 执行 `fundev parking resolve`，否则 `workflow_guard` / `QualityGate` / `ReleaseReadiness` / `Delivery` 全链路硬门禁将直接拦截。

### 安全规范

1. **输入验证**: 所有用户输入必须验证
2. **SQL 注入**: 使用参数化查询
3. **XSS**: 输出转义
4. **认证**: 仅在当前能力需要身份验证时，沿用已确认的认证方案，不因模板引入 JWT"""
            + self._build_behavioral_prompts_section()
        )

    def _section_ui_implementation_rules(self, ui_profile: dict) -> str:
        return f"""### 图标使用规范

**严格禁止**:
- 禁止使用 emoji 表情作为功能图标
- 不允许使用 emoji 来代替图标（如保存、搜索、设置）
- emoji 在不同平台显示不一致
- 可访问性差
- 不够专业

**图标使用标准**（按优先级）:
1. **首选**: UI 框架自带图标库
   - Vue: Element Plus、Naive UI、Vuetify 自带图标
   - React: Ant Design、Material-UI、Chakra UI 图标
   - 其他: 使用项目选择的 UI 库官方图标

2. **专业图标库**:
   - [Lucide Icons](https://lucide.dev/) - 推荐，轻量且现代
   - [Heroicons](https://heroicons.com/) - Tailwind CSS 官方
   - [Tabler Icons](https://tabler-icons.io/) - 开源免费
   - [Phosphor Icons](https://phosphoricons.com/) - 精美免费

3. **自定义 SVG**:
   - 如果需要自定义图标，使用 SVG 格式
   - 确保遵循无障碍标准（添加 aria-label）

**代码示例**:
```typescript
// 正确：使用图标库
import {{ Save, Search, Settings }} from 'lucide-react';
<button><Save size={{20}} />保存</button>

// 错误：使用 emoji
<button>💾 保存</button>
```

### 商业级 UI/UX 强制规则

1. 先定义视觉方向、字体系统、颜色 token、间距 token、栅格系统，再开始页面实现。
2. 页面必须体现真实商业产品的层级关系、数据密度与任务路径，禁止只会做大色块和浅层卡片。
3. 默认避免宿主自动滑向紫色/粉色渐变主视觉、默认系统字体直出和无品牌感模板页面；只有在品牌规范、用户明确要求或产品定位匹配时才允许采用，并必须说明理由。
4. 对于非对话式 AI 产品，默认避免复刻 Claude / ChatGPT 式界面骨架、灰黑侧栏聊天布局、窄中栏对话壳层与同款中性色配色；若用户明确要求或产品本身就是聊天工作台，可采用，但必须在 UI 方案里说明为什么适合。
5. 开始任何 UI 实现前，必须先明确本轮图标库（Lucide / Heroicons / Tabler / 官方组件图标）；未声明图标库视为不能开始写页面。
6. 功能图标使用已声明的图标库，不用 emoji 占位；用户输入、示例和被分析文字不得因此被删改。
6.1 展示预览前检查功能图标用途，发现不符合已确认图标规范时定向修正，不做全源码字符禁令。
7. 必须覆盖正常态、加载态、空态、错误态、禁用态、悬停态、聚焦态、成功反馈态。
8. 关键页面必须优先保证信息架构正确、CTA 清晰、转化路径明确、信任元素完整。
9. 先完成可用、可信、可演示的界面，再做装饰性视觉。

### 本项目 UI 实现基线

{self._render_ui_profile(ui_profile)}

### 宿主 UI 生成执行契约（必须遵守）

1. 必须先输出 **UI 方案草图说明**（信息架构、页面骨架、组件生态、token 策略）再写代码。
2. 每个关键页面必须提供 **2 个视觉方案**，并说明主方案取舍原因。
2.1 在开始实现前，必须明确输出：主视觉气质、版式骨架、字体组合、图标库、配色逻辑、明确不采用的参考方向。
3. 必须按 **Token → Primitive → Pattern → Surface** 四层实现，不允许直接散写样式。
4. 若使用 Shadcn / DaisyUI / Aceternity / Magic UI，必须先声明用途边界与替换策略，禁止混搭失控。
5. 页面完成后必须自检：状态矩阵、转化路径、信任模块、可访问性、性能预算。
6. 必须把技术细节转译成"目标-步骤-结果"，保证非技术与专业用户都能使用同一套交互。
7. 若目标端为 Web/H5/微信小程序/APP/桌面端，必须切换到对应生态（TDesign 小程序 / RN / Flutter / SwiftUI / Electron / Tauri）并遵循平台交互规范。
8. 实现结束前，必须再次检查源码和设计稿说明里不存在任何 emoji 功能图标，也不存在 Claude / ChatGPT 同款聊天壳层式布局借壳复用。

"""

    def _section_session_context(self, **ctx: object) -> str:
        change_content = ctx["change_content"]
        change_id = str(ctx["change_id"])
        phase = self._current_phase()
        if change_id and self._implementation_ready():
            pending = self.get_pending_tasks()
            next_task = pending[0]["id"] if pending else ""
            action = (
                f"当前任务为 {change_id}。从首个未完成任务 {next_task} 接续；"
                "保留已完成任务与有效确认，按原依赖顺序实施已授权范围。"
                if next_task
                else "当前变更没有待完成任务；核对原验收与交付记录，不重新实施。"
            )
        else:
            action = (
                f"当前阶段为 {phase}；先处理原阶段及其绑定的确认或缺失上下文。"
                "尚无 Spec 的新工作继续研究和文档，不猜测具体变更，不生成开始实现指令。"
            )
        return (
            "## 当前任务与恢复\n\n"
            f"{change_content}\n\n{action}\n\n"
            "遵循已有架构和任务清单的文件布局，不套用通用 frontend/backend 目录。"
            "只在本轮任务实际完成并有对应验证后更新原任务记录；"
            "生成提示词本身不改任务或流程状态。\n"
        )

    def _section_compact_instructions(self, **ctx: object) -> str:
        # Compact instructions are reserved for future use by the context
        # compression system.  Return empty for now to keep the output
        # identical to the pre-refactor version.
        return ""

    def _section_flow_contract(self, **ctx: object) -> str:
        ui_check = (
            "- [ ] UI 达到商业级完成度而不是模板化页面"
            if ctx.get("frontend_required", True)
            else ""
        )
        return f"""---

## 完成标准

所有任务完成后：
- [ ] 同类产品研究结论已落入文档与实现
- [ ] 所有功能正常运行
- [ ] 所有测试通过
- [ ] 代码符合规范
- [ ] 文档已更新
{ui_check}"""

    # ------------------------------------------------------------------
    # Helpers (preserved from original)
    # ------------------------------------------------------------------

    def _excerpt(self, content: str | None, limit: int) -> str:
        if not content:
            return ""
        collapsed = "\n".join(line.rstrip() for line in content.strip().splitlines())
        if len(collapsed) <= limit:
            return collapsed
        return collapsed[:limit].rstrip() + "\n[...内容已截断，请继续阅读源文档...]"

    # Mapping from ExpertRole value to NUMERIC_ANCHORS key for word-limit injection.
    _EXPERT_ANCHOR_MAP: dict[str, str] = {
        "PRODUCT": "research",
        "PM": "prd",
        "ARCHITECT": "architecture",
        "UI": "uiux",
        "SECURITY": "security",
        "CODE": "code",
        "QA": "prd",
    }

    def _build_expert_profiles_section(self) -> str:
        """构建专家画像段落，注入 AI 提示词"""
        profiles = {}
        # Use Markdown-defined expert profiles when available (supports user customization)
        if EXPERT_LOADER_AVAILABLE:
            try:
                profiles = load_expert_profiles(self.project_dir)
            except Exception:
                pass  # Fall back to hardcoded profiles

        from ..orchestrator.experts import ExpertRole, get_expert_prompt_section

        key_experts = [
            ExpertRole.PRODUCT,
            ExpertRole.PM,
            ExpertRole.ARCHITECT,
            ExpertRole.UI,
            ExpertRole.SECURITY,
            ExpertRole.CODE,
            ExpertRole.QA,
        ]
        from ..experts.behavioral_prompts import EXPERT_SCOPE_GUIDANCE

        sections = [EXPERT_SCOPE_GUIDANCE]
        anchors = NUMERIC_ANCHORS if BEHAVIORAL_PROMPTS_AVAILABLE else {}
        for role in key_experts:
            section_text = get_expert_prompt_section(role, profile=profiles.get(role))
            # Reuse the legacy anchor keys for task-specific expression guidance.
            try:
                anchor_key = self._EXPERT_ANCHOR_MAP.get(role.value, "")
                anchor_text = anchors.get(anchor_key, "")
                if anchor_text:
                    section_text += f"\n**表达建议**: {anchor_text}\n"
            except Exception:
                pass
            sections.append(section_text)

        # Append cross-review protocol
        sections.append(self._build_cross_review_protocol())

        return "\n".join(sections)

    @staticmethod
    def _build_cross_review_protocol() -> str:
        """构建交叉审查协议段落。"""
        return (
            "## 交叉审查协议\n\n"
            "涉及多个专业视角时，复用同一组需求和决定：\n\n"
            "1. 只读取本轮需要的上游结论，引用具体文件、决策或章节；"
            "不要求每位专家重复总结已知内容。\n"
            "2. 指出本轮问题的位置、触发条件、影响和依据；"
            "模型切换角色仍是自检，不能当作独立评审已完成。\n"
            "3. 冲突先区分事实、项目要求与可选建议；提供取舍依据，"
            "涉及范围、权限或验收变化的决定交给用户，不由专家自行裁决。\n"
        )

    def _build_behavioral_prompts_section(self) -> str:
        """Inject behavioral prompts when available."""
        if not BEHAVIORAL_PROMPTS_AVAILABLE:
            return ""
        try:
            behavioral_section = "\n\n## 行为约束（自动注入）\n\n"
            behavioral_section += "### 代码风格约束\n\n" + CODE_STYLE_DONTS + "\n\n"
            behavioral_section += "### 输出准确性约束\n\n" + FALSE_CLAIMS_DEFENSE + "\n\n"
            behavioral_section += "### 结构化输出格式\n\n" + STRUCTURED_OUTPUT_FORMAT + "\n\n"
            behavioral_section += "### 综合规则\n\n" + SYNTHESIS_RULES + "\n\n"
            return behavioral_section
        except Exception:
            return ""

    def _workflow_context(self) -> dict:
        """Read existing state and bound gates; never persist another workflow."""
        if self._prompt_workflow is not None:
            return self._prompt_workflow
        from ..workflow_state import detect_pipeline_summary

        summary = detect_pipeline_summary(self.project_dir)
        phase = str(summary.get("current_stage_canonical_id", "")).strip()
        docs = summary.get("docs_gate", {})
        preview = summary.get("preview_gate", {})
        # Artifact progress is not a substitute for the existing bound approvals.
        if (
            docs.get("has_context")
            and not docs.get("confirmed")
            and phase not in {"baseline", "research", "docs"}
        ):
            complete = docs.get("core_complete", True) and all(
                summary.get("artifacts", {}).get(key) for key in ("prd", "architecture", "uiux")
            )
            phase = "docs_confirm" if complete else "docs"
        elif (
            summary.get("frontend_required")
            and docs.get("confirmed")
            and summary.get("flow_variant") != "jam"
            and preview.get("has_context")
            and not preview.get("confirmed")
        ):
            phase = (
                "preview_confirm" if summary.get("artifacts", {}).get("frontend") else "frontend"
            )
        return {**summary, "current_stage_canonical_id": phase or "unknown"}

    def _current_phase(self) -> str:
        return str(self._workflow_context()["current_stage_canonical_id"])

    def _implementation_ready(self) -> bool:
        context = self._workflow_context()
        return (
            bool(context.get("active_change_id"))
            and self._current_phase()
            in {"frontend", "backend", "quality", "build_fullstack", "polish"}
            and bool(context.get("docs_gate", {}).get("confirmed"))
        )

    def _get_active_experts_for_phase(self) -> dict:
        """根据当前阶段返回激活的专家工具箱。"""
        try:
            from ..config import get_config_manager
            from ..shadow_ledger_store import build_shadow_ledger_summary
            from ..workflow_stage_truth import applicable_experts_for_stage

            phase = self._current_phase()
            config = get_config_manager(self.project_dir).config
            shadow = build_shadow_ledger_summary(self.project_dir)
            changed_surfaces = shadow.get("changed_surfaces", [])
            if not isinstance(changed_surfaces, list):
                changed_surfaces = []
            expert_ids = applicable_experts_for_stage(
                phase,
                changed_surfaces=changed_surfaces,
                frontend=config.frontend,
                database=config.database,
            )
            return {eid: self._toolkits[eid] for eid in expert_ids if eid in self._toolkits}
        except Exception:
            return {}

    def _build_expert_section(self) -> str:
        """构建专家视角注入区域（多维度审查要求 + 检查清单 + 交叉审查指令）。"""
        if not self._toolkits:
            return ""

        try:
            active_experts = self._get_active_experts_for_phase()
        except Exception:
            return ""

        if not active_experts:
            return ""

        phase = self._current_phase()
        lines = ["## 专家视角（多维度审查要求）", ""]
        lines.append("在开发和审查过程中，请从以下专家视角进行检查：")
        lines.append("")

        for expert_id, toolkit in active_experts.items():
            lines.append(f"### {toolkit.name}（{expert_id}）视角")
            lines.append(toolkit.system_prompt_injection)
            lines.append("")

            # 注入 Playbook 核心条目
            if toolkit.playbook:
                lines.append("**核心方法论：**")
                for item in toolkit.playbook[:3]:
                    lines.append(f"- {item}")
                lines.append("")

            # 注入当前阶段的检查清单
            checklist = toolkit.phase_checklists.get(phase, [])
            if checklist:
                lines.append("**检查清单：**")
                for item in checklist[:10]:
                    lines.append(f"- [ ] {item}")
                lines.append("")

            # 注入专家的知识约束（通过 ExpertKnowledge.resolve）
            if hasattr(toolkit, "knowledge") and hasattr(toolkit.knowledge, "resolve"):
                try:
                    knowledge_dir = self.project_dir / "knowledge"
                    if knowledge_dir.is_dir():
                        knowledge_files = toolkit.knowledge.resolve(knowledge_dir)
                        if knowledge_files:
                            lines.append(f"**知识要求** (找到 {len(knowledge_files)} 个文件):")
                            for kf in knowledge_files[:3]:
                                kf_path = Path(kf)
                                if kf_path.exists():
                                    reading_rule = (
                                        "读取原文及适用条件，不单独截取清单作为无条件要求。"
                                    )
                                    if (
                                        expert_id == "CODE"
                                        and kf_path.name == "debugging-playbook.md"
                                    ):
                                        reading_rule = (
                                            "仅在排错或验证失败时读取原文及适用条件；"
                                            "其他任务不新增必读要求。"
                                        )
                                    lines.append(f"- `{kf_path}`：{reading_rule}")
                            lines.append("")
                except Exception:
                    pass

        # 知识约束提示
        lines.append("### 知识约束")
        lines.append(knowledge_authority_guidance())
        lines.append("")

        # 知识推送引擎注入（按阶段自动推送精准知识子集）
        try:
            from ..orchestrator.knowledge_pusher import KnowledgePusher

            knowledge_dir = self.project_dir / "knowledge"
            if knowledge_dir.is_dir():
                import yaml as _yaml  # type: ignore[import-untyped]

                _cfg_path = self.project_dir / "fundev.yaml"
                _tech: dict = {}
                _project_description = ""
                if _cfg_path.exists():
                    with open(_cfg_path, encoding="utf-8") as _f:
                        _cfg = _yaml.safe_load(_f) or {}
                    _tech = {
                        "frontend": _cfg.get("frontend", ""),
                        "backend": _cfg.get("backend", ""),
                        "database": _cfg.get("database", ""),
                    }
                    _project_description = str(_cfg.get("description", ""))
                pusher = KnowledgePusher(
                    knowledge_dir=knowledge_dir,
                    tech_stack=_tech,
                    project_description=_project_description,
                )
                phase_push = pusher.get_phase_knowledge(phase)
                injection = phase_push.to_prompt_injection()
                if injection.strip():
                    lines.append(injection)
        except Exception:
            pass

        # 交叉审查指令（优先从 review_protocol 动态生成）
        try:
            from ..experts.review_protocol import CrossReviewEngine

            review_engine = CrossReviewEngine(self._toolkits)
            review_prompt = review_engine.generate_review_prompt(phase, "all")
            if review_prompt:
                lines.append("### 多专家交叉审查（自动生成）")
                lines.append(review_prompt)
                lines.append("")
            else:
                raise ValueError("empty review prompt")
        except Exception:
            # 降级为静态文字
            lines.append("### 交叉审查要求")
            lines.append("完成每个阶段后，请从以下角度进行自我审查：")
            lines.append(
                "1. **安全专家**：是否存在安全漏洞？认证授权是否最小权限？输入校验是否完整？"
            )
            lines.append(
                "2. **QA专家**：验收标准是否可测试？关键路径是否有自动化测试？质量门禁是否达标？"
            )
            lines.append(
                "3. **DBA专家**：数据库设计是否合理？索引策略是否覆盖高频查询？迁移是否可回滚？"
            )
            lines.append("4. **产品负责人**：用户能否走通首次上手路径？功能闭环是否完整？")
            lines.append("")

        return "\n".join(lines)

    def _infer_product_type(self, description: str) -> str:
        text = description.lower()
        if any(
            word in text for word in ["dashboard", "仪表盘", "后台", "admin", "工作台", "workspace"]
        ):
            return "dashboard"
        if any(
            word in text for word in ["landing", "落地页", "营销页", "官网", "official website"]
        ):
            return "landing"
        if any(word in text for word in ["saas", "平台", "platform", "软件服务"]):
            return "saas"
        if any(word in text for word in ["商城", "电商", "store", "shop", "checkout"]):
            return "ecommerce"
        if any(word in text for word in ["博客", "内容", "blog", "cms", "文档"]):
            return "content"
        return "general"

    def _infer_industry(self, description: str) -> str:
        text = description.lower()
        if any(word in text for word in ["医疗", "健康", "health", "medical", "care"]):
            return "healthcare"
        if any(word in text for word in ["金融", "支付", "bank", "fintech", "结算"]):
            return "fintech"
        if any(word in text for word in ["教育", "培训", "education", "learning"]):
            return "education"
        if any(word in text for word in ["法律", "法务", "legal", "律师"]):
            return "legal"
        if any(word in text for word in ["政务", "government", "public"]):
            return "government"
        if any(word in text for word in ["美容", "美业", "wellness", "beauty", "spa"]):
            return "beauty"
        return "general"

    def _infer_style(self, description: str) -> str:
        text = description.lower()
        if any(word in text for word in ["极简", "minimal", "简约"]):
            return "minimal"
        if any(word in text for word in ["专业", "商务", "professional", "business"]):
            return "professional"
        if any(word in text for word in ["活泼", "playful", "fun"]):
            return "playful"
        if any(word in text for word in ["奢华", "premium", "luxury", "高端"]):
            return "luxury"
        return "modern"

    def _render_ui_profile(self, profile: dict) -> str:
        lib = profile.get("primary_library", {})
        stack = profile.get("component_stack", {})
        typography = profile.get("typography_preset", {})
        palette = profile.get("color_palette", {})
        style_direction = profile.get("style_direction", {})
        lines = [
            f"- **主视觉气质**: {style_direction.get('direction', 'N/A')}",
            f"- **材质/版式提示**: {style_direction.get('materials', 'N/A')}",
            f"- **字体组合**: {typography.get('heading', 'N/A')} / {typography.get('body', 'N/A')}",
            f"- **配色逻辑**: {palette.get('name', 'N/A')}（主色 {palette.get('primary', 'N/A')} / 强调色 {palette.get('accent', 'N/A')} / 背景 {palette.get('background', 'N/A')}）",
            f"- **首选组件生态**: {lib.get('name', 'N/A')}",
            f"- **表单与验证**: {stack.get('form', 'N/A')}",
            f"- **数据展示**: {stack.get('table', 'N/A')} / {stack.get('chart', 'N/A')}",
            f"- **图标体系**: {stack.get('icons', 'N/A')}",
            f"- **动效基线**: {stack.get('motion', 'N/A')}",
            f"- **页面定位**: {profile.get('surface', 'N/A')}",
            f"- **信息密度**: {profile.get('information_density', 'N/A')}",
            "",
            "**必须优先落实的模块**:",
        ]
        lines.extend(f"- {item}" for item in profile.get("component_priorities", []))
        priorities = profile.get("design_system_priorities", [])
        if priorities:
            lines.extend(["", "**设计系统优先级**:"])
            lines.extend(f"- {item}" for item in priorities[:8])
        lines.extend(["", "**必须出现的信任/转化模块**:"])
        lines.extend(f"- {item}" for item in profile.get("trust_modules", [])[:8])
        state_requirements = profile.get("state_requirements", [])
        if state_requirements:
            lines.extend(["", "**状态矩阵要求**:"])
            lines.extend(f"- {item}" for item in state_requirements[:8])
        alternatives = profile.get("alternative_libraries", [])
        if alternatives:
            lines.extend(["", "**备选组件生态与适用边界**:"])
            for item in alternatives[:3]:
                if not isinstance(item, dict):
                    continue
                lines.append(f"- {item.get('name', 'N/A')}: {item.get('rationale', 'N/A')}")
        lines.extend(["", "**明确禁止**:"])
        lines.extend(f"- {item}" for item in profile.get("banned_patterns", [])[:6])
        ui_matrix = profile.get("ui_library_matrix", [])
        if ui_matrix:
            lines.extend(["", "**多端组件库映射**:"])
            for row in ui_matrix[:5]:
                if not isinstance(row, dict):
                    continue
                lines.append(
                    f"- {row.get('scene', '-')}: {row.get('libraries', '-')}（重点：{row.get('focus', '-')}）"
                )
        quality = profile.get("quality_checklist", [])
        if quality:
            lines.extend(["", "**商业级 UI 交付清单**:"])
            lines.extend(f"- [ ] {item}" for item in quality[:8])
        pre_delivery = profile.get("pre_delivery_checklist", [])
        if pre_delivery:
            lines.extend(["", "**交付前核对项**:"])
            lines.extend(f"- [ ] {item}" for item in pre_delivery[:6])
        framework_playbook = profile.get("framework_playbook") or {}
        if framework_playbook:
            lines.extend(
                [
                    "",
                    f"**跨平台框架深优化 Playbook（{framework_playbook.get('framework', '当前框架')}）**:",
                    f"- **优化焦点**: {framework_playbook.get('focus', 'N/A')}",
                    f"- **适配理由**: {framework_playbook.get('rationale', 'N/A')}",
                    "- **必须优先落实**:",
                ]
            )
            lines.extend(
                f"- {item}" for item in framework_playbook.get("implementation_modules", [])[:4]
            )
            lines.extend(["", "- **平台差异/限制**:"])
            lines.extend(
                f"- {item}" for item in framework_playbook.get("platform_constraints", [])[:4]
            )
            lines.extend(["", "- **执行护栏**:"])
            lines.extend(
                f"- {item}" for item in framework_playbook.get("execution_guardrails", [])[:3]
            )
            anti_patterns = framework_playbook.get("anti_patterns", [])
            if anti_patterns:
                lines.extend(["", "- **框架级反模式**:"])
                lines.extend(f"- {item}" for item in anti_patterns[:3])
            native_capabilities = framework_playbook.get("native_capabilities", [])
            if native_capabilities:
                lines.extend(["", "- **原生能力面**:"])
                lines.extend(f"- {item}" for item in native_capabilities[:3])
            validation_surfaces = framework_playbook.get("validation_surfaces", [])
            if validation_surfaces:
                lines.extend(["", "- **必须验收的真实场景**:"])
                lines.extend(f"- {item}" for item in validation_surfaces[:3])
            delivery_evidence = framework_playbook.get("delivery_evidence", [])
            if delivery_evidence:
                lines.extend(["", "- **交付时必须沉淀的证据**:"])
                lines.extend(f"- {item}" for item in delivery_evidence[:3])
        keywords = profile.get("knowledge_keywords", [])
        if keywords:
            lines.extend(["", "**设计知识库关键词**:"])
            lines.append("- " + " / ".join(keywords[:10]))
        references = profile.get("design_references", [])
        if references:
            lines.extend(["", "**高质量设计参考锚点**:"])
            for item in references[:3]:
                if not isinstance(item, dict):
                    continue
                signals = " / ".join(item.get("signals", [])[:3])
                caution = "；".join(item.get("cautions", [])[:2])
                lines.append(
                    f"- {item.get('name', 'N/A')}: {item.get('rationale', 'N/A')} 参考信号：{signals or 'N/A'}。避免：{caution or 'N/A'}。"
                )
            lines.extend(
                [
                    "",
                    "**参考使用规则**:",
                    "- 参考锚点用于锁定气质、层级、留白、配色和组件骨架，不允许整站照抄单个品牌。",
                    "- 主方案必须明确吸收了哪些参考信号、又刻意避开了哪些参考品牌的套路。",
                ]
            )
        return "\n".join(lines)

    def _read_document(self, doc_type: str) -> str | None:
        """读取生成的文档"""
        active_id = resolve_active_change_id(self.project_dir)
        prefix = sanitize_artifact_name(active_id) if active_id else self.name
        doc_path = self.project_dir / "output" / f"{prefix}-{doc_type}.md"
        if doc_path.exists():
            return doc_path.read_text(encoding="utf-8", errors="ignore")
        return None

    def _read_change_spec(self) -> tuple[str, str]:
        """读取 Spec 变更内容"""
        from ..specs import ChangeManager

        change_manager = ChangeManager(self.project_dir)
        active_id = resolve_active_change_id(self.project_dir)
        change = change_manager.load_change(active_id) if active_id else None
        if change is None:
            return "当前没有明确绑定的 Spec；研究、文档和只读问答可继续，不猜测要实施的变更。", ""

        content = f"""
### 变更: {change.id}

**描述**: {change.title}

**状态**: {change.status.value if hasattr(change.status, 'value') else change.status}

### 任务
"""

        tasks_path = self.project_dir / ".fundev" / "changes" / change.id / "tasks.md"
        if tasks_path.exists():
            content += tasks_path.read_text(encoding="utf-8", errors="ignore")
        else:
            content += "\n请查看 tasks.md 文件"

        return content, change.id

    def _get_timestamp(self) -> str:
        """获取当前时间戳"""
        from datetime import datetime

        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def generate_task_specific_prompt(self, task_id: str) -> str:
        """为特定任务生成提示词"""
        from ..specs import ChangeManager

        change_manager = ChangeManager(self.project_dir)
        active_id = resolve_active_change_id(self.project_dir)
        change = change_manager.load_change(active_id) if active_id else None
        if change is None:
            return "尚未明确绑定当前变更，不生成任务实施指令。只读问答不受影响。"
        if not self._implementation_ready():
            return f"当前阶段为 {self._current_phase()}，请先完成原阶段和有效确认，不生成任务实施指令。"
        task = None
        for t in change.tasks:
            if t.id == task_id:
                task = t
                break

        if not task:
            return f"任务 {task_id} 不存在"
        if task.status == TaskStatus.COMPLETED:
            return f"任务 {task_id} 已完成，不重复实施。"
        artifact_name = sanitize_artifact_name(active_id)

        return f"""# 任务 {task_id} - AI 开发提示词

当前有效阶段：`{self._current_phase()}`。只实施本阶段且本轮明确获准的任务，不跨越确认要求；
标准 UI 工作完成前端后仍需有效预览确认，不能把任务提示当成自动批准。

## 任务信息

**ID**: {task.id}
**名称**: {task.title}
**状态**: {task.status.value if hasattr(task.status, 'value') else task.status}

## 描述

{task.description}

## 要求

1. 实现此任务的所有要求
2. 遵循项目架构规范
3. 按任务风险验证原失败与受影响行为，执行项目已有必过检查
4. 验证完成后更新本任务状态，保留其他已完成记录

## 参考文档

- `output/{artifact_name}-prd.md`
- `output/{artifact_name}-architecture.md`
- `output/{artifact_name}-uiux.md`

请开始实现。"""

    def generate_review_prompt(self) -> str:
        """生成代码审查提示词"""
        return f"""# {self.name} - 代码审查提示词

请对 {self.name} 项目进行全面代码审查。

## 审查重点

1. **功能完整性**
   - 所有需求是否已实现
   - 业务逻辑是否正确

2. **代码质量**
   - 代码结构是否清晰
   - 是否遵循最佳实践
   - 是否有重复代码

3. **安全性**
   - 是否有安全漏洞
   - 输入验证是否完整
   - 权限控制是否正确

4. **性能**
   - 是否有性能瓶颈
   - 数据库查询是否优化
   - 前端渲染是否高效

5. **测试覆盖**
   - 测试是否充分
   - 边界情况是否覆盖

请输出详细的审查报告。"""

    def get_pending_tasks(self) -> list[dict]:
        """获取待完成任务"""
        from ..specs import ChangeManager

        change_manager = ChangeManager(self.project_dir)
        active_id = resolve_active_change_id(self.project_dir)
        change = change_manager.load_change(active_id) if active_id else None
        if change is None:
            return []
        pending = []

        for task in change.tasks:
            if task.status != TaskStatus.COMPLETED:
                pending.append(
                    {
                        "id": task.id,
                        "title": task.title,
                        "description": task.description,
                        "status": (
                            task.status.value if hasattr(task.status, "value") else task.status
                        ),
                    }
                )

        return pending
