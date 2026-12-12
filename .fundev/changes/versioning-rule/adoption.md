# 交付项目版本规范的采纳记录

## 来源和目标

2026-12-12 的所有者任务《Fundev 分支收敛与 DSH 插件单包化》要求区分工具与产出项目的版本。版本结构依据 [SemVer 2.0.0](https://semver.org/lang/zh-CN/)。项目规则见 [版本规范](../../../knowledge/development/versioning-conventions.md)，工具发版规则见 [版本命名](../../../docs/VERSIONING.md)。

## 取舍与范围

- 工具保留 `pyproject.toml` 单一版本源，技能、Python、DSH、官网和发布文档受一致性测试约束。当前工作分支以 3.0.1 为开发基线，不替换同名制品。
- 新项目草稿以 0.1.0 为起点。生成器可分别接收初始版本和目标版本。质量门只核对当前工作项的产品版本行，文档修订号可以独立变化。
- 版本变更和 CHANGELOG 进入标准、冲刺和原生 DSH 的技能及任务生成。交付清单纳入根包清单、变更记录和发布说明，版本不一致时标为未完成。
- 同一发布单元核对根目录 Python、Node、Rust 清单及 VERSION。子项目独立定版时分别从其根目录核对，避免把工具依赖的版本带入产品。
- 仅记录本次规则采纳，不修改流程状态、审批记录或历史标签。安装引导器独立编号。

## 核验

- `python scripts/sync_fundev_skills.py --write` 输出 `FUNDEV_SKILLS_IN_SYNC=yes`。共更新 8 个副本。
- `pytest tests/unit/test_version_naming.py -q` 通过 24 项，涵盖版本格式、源与副本、提示词、版本缺失和不一致以及交付压缩包。
- 版本、发版、打包、质量门和宿主技能回归共通过 176 项。初检发现打包样例欠缺必需文件、归档自定义版本与新规则的冲突，已补齐样例并保留指定归档版本。指定版本与实际清单不符会阻止完成交付。
- 原生 DSH 任务断言在 `tests/unit/test_dsh_spec_documents.py`，检查 4.1 的依赖和 CHANGELOG。上述结果未覆盖真实桌面运行与正式发布。
