# 交付项目版本规范的采纳记录

## 问题与现有覆盖

Fundev 自身已有发布版本检查。交付项目还需要单独记录产品版本，避免把生成器版本当作产品版本，或把清单、文档、变更记录不一致的包标为可交付。DSH 原生命令和状态工具也需要按同一核心版本安装和核对。

## 来源与适用条件

2026-12-12 的所有者任务《Fundev 分支收敛与 DSH 插件单包化》要求区分工具与产出项目的版本。版本结构依据 [SemVer 2.0.0](https://semver.org/lang/zh-CN/)。项目规则见 [版本规范](../../../knowledge/development/versioning-conventions.md)，工具发版规则见 [版本命名](../../../docs/VERSIONING.md)。

规则适用于 Fundev 生成的标准和冲刺项目。独立发布的子项目各自核对其根清单。工具的发布检查覆盖随核心交付的 DSH 插件，独立编号的 npm 引导器不参与同版检查。

## 取舍与核心影响

- 工具保留 `pyproject.toml` 单一版本源，技能、Python、DSH、官网和发布文档受一致性测试约束。当前工作分支以 3.0.1 为开发基线，不替换同名制品。
- 新项目草稿以 0.1.0 为起点。生成器可分别接收初始版本和目标版本。质量门只核对当前工作项的产品版本行，文档修订号可以独立变化。
- 版本变更和 CHANGELOG 进入标准、冲刺和原生 DSH 的技能及任务生成。交付清单纳入根包清单、变更记录和发布说明，版本不一致时标为未完成。
- 同一发布单元核对根目录 Python、Node、Rust 清单及 VERSION。子项目独立定版时分别从其根目录核对，避免把工具依赖的版本带入产品。
- 仅记录本次规则采纳，不修改流程状态、审批记录或历史标签。安装引导器独立编号。
- DSH 命令、写入门禁与状态工具由同一插件包提供，版本与 Python 核心一致。下面的路径清单覆盖本次版本规则和单包整合，包括合并前的独立包文件。与本批重命名记录共同涉及的受控文件只在一份范围清单中登记。

## 改动范围

- knowledge/development/versioning-conventions.md
- docs/VERSIONING.md
- fundev/project_version.py
- fundev/deployers/delivery.py
- fundev/integrations/dsh_plugin/package.json
- fundev/integrations/dsh_plugin/index.js
- fundev/integrations/dsh_plugin/cordis.patch.yml
- fundev/integrations/dsh_plugin/README.md
- fundev/integrations/dsh_plugin/docs/DETAIL.md
- fundev/integrations/dsh_plugin/icon.png
- fundev/integrations/dsh_plugin/locale/en.json
- fundev/integrations/dsh_plugin/locale/zh.json
- fundev/templates/prd_template_v1.md
- fundev/templates/architecture_template_v1.md
- plugins/fundev-dsh/README.md
- plugins/fundev-dsh/cordis.patch.yml
- plugins/fundev-dsh/index.js
- plugins/fundev-dsh/package.json
- plugins/fundev-dsh/test/status.test.js
- tests/integration/dsh_status_tool.test.mjs
- tests/integration/dsh_write_gate.test.mjs
- tests/unit/test_dsh_bundle_manifest.py
- tests/unit/test_version_naming.py

## 验证与未验证

- `python scripts/sync_fundev_skills.py --write` 输出 `FUNDEV_SKILLS_IN_SYNC=yes`。共更新 8 个副本。
- `pytest tests/unit/test_version_naming.py -q` 通过 24 项，涵盖版本格式、源与副本、提示词、版本缺失和不一致以及交付压缩包。
- 版本、发版、打包、质量门和宿主技能回归共通过 176 项。初检发现打包样例欠缺必需文件、归档自定义版本与新规则的冲突，已补齐样例并保留指定归档版本。指定版本与实际清单不符会阻止完成交付。
- 原生 DSH 任务断言在 `tests/unit/test_dsh_spec_documents.py`，检查 4.1 的依赖和 CHANGELOG。上述测试之外，在 Windows 的 DSH 桌面版对提交 3d8a78d5 完成安装、重启、状态查询、配置恢复和写入对照检查。已接入项目的未绑定写入被拒绝，普通项目正常写入。未验证其他系统的桌面运行，未正式发布。

## 决定与回退

采用独立产品版本字段和同版 DSH 单包。若需回退，先在 DSH 移除测试登记，按安装清单清理本次受管副本。通过新的回退提交整体还原规则、生成器、质量门、打包器、插件和测试，重新同步技能并核对交付包。保留项目原始记录、人工确认、已发布制品和历史标签。
