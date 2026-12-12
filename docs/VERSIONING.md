# Fundev 版本命名

Fundev 使用 [SemVer 2.0.0](https://semver.org/lang/zh-CN/)。唯一版本源是 `pyproject.toml` 的 `project.version`，包内版本不带 v。

| 变化 | 调整 | 示例 |
|---|---|---|
| 已公开接口发生破坏性变更 | MAJOR 加一，其余归零 | 3.0.1 → 4.0.0 |
| 新增功能且保持已公开接口 | MINOR 加一，PATCH 归零 | 3.0.1 → 3.1.0 |
| 修复问题且保持已公开接口 | PATCH 加一 | 3.0.1 → 3.0.2 |

正式版本为 `MAJOR.MINOR.PATCH`。发布候选追加 `-rc.N`，例如 `4.0.0-rc.1`。数字不写多余的前导零。Git 标签为 `vX.Y.Z`，候选标签保留候选后缀。已发布版本的制品和标签不可覆盖。

## 发版前逐项核对

1. 先选择版本并修改 `pyproject.toml`。同步 `uv.lock`、`fundev/__init__.py`、`fundev.yaml` 和宿主插件清单。
2. 核对技能模板 `fundev/skills/skill_template.py` 的版本，运行 `python scripts/sync_fundev_skills.py --write`，再去掉 `--write` 复查。
3. 同步 DSH 插件 `fundev/integrations/dsh_plugin/package.json` 和官网 `fundev-website/lib/constants.ts` 的 `RELEASE_TAG`，确认 `RELEASE_VERSION` 由标签去掉 v 得出。
4. 将当前版本写在 `CHANGELOG.md` 最新的版本标题中，补齐 `docs/releases/<version>.md`，说明变更影响、使用要求与验证结果。
5. 运行 `pytest tests/unit/test_version_naming.py tests/unit/test_release_version.py -q`。版本核对通过后，按授权单独执行发布。

`npm/fundev` 是独立编号的引导器。用 Fundev 创建的项目遵循[项目版本规范](../knowledge/development/versioning-conventions.md)，使用自己的包版本。
