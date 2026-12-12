# Fundev 安装方式

> 当前版本 `3.0.1` 已在 [PyPI](https://pypi.org/project/fundev/3.0.1/) 发布。

本版变更与验证边界见 [3.0.1 发布说明](releases/3.0.1.md)。从 2.x 升级时，请改用当前的命令、配置和环境变量命名。

- 默认使用 `uv tool install fundev` 从 PyPI 安装。指定版本和源码开发见下文。
- Windows、macOS、Linux 都先装包再运行 `fundev`
- macOS 和 Linux 用户安装 Fundev 后，也可从仓库运行 `install.sh` 打开宿主接入向导
- 安装真正完成的判断，不是“终端提示写入成功”，而是 `host-onboard-smoke` 里的首句、自检项、框架焦点和官方工作流检查都对上了

宿主详细试用方式请看：

- [HOST_USAGE_GUIDE.md](HOST_USAGE_GUIDE.md)

## 方式 1：从 PyPI 安装固定版本

```bash
uv tool install --default-index https://pypi.org/simple "fundev==3.0.1"
```

这个命令适合需要精确复现 3.0.1 环境的用户。升级步骤见本页「升级到已发布版本」。

### GitHub 同版本切换到 PyPI

如果已经通过 GitHub 标签安装了 `3.0.1`，用以下命令重装同版本的 PyPI 制品。`--force` 用于主动更换安装来源。

```bash
uv tool install --force --default-index https://pypi.org/simple "fundev==3.0.1"
```

## 方式 2：安装指定版本（复现/回滚）

复现或回滚时，查阅目标版本的安装说明和校验文件，例如 [2.6.0 发布说明](releases/2.6.0.md)。安装前先核对该版本的兼容性和安全限制。

适用：需要稳定复现、灰度回滚。

安装完成后，直接执行：

```bash
fundev
```

默认会进入交互式宿主安装引导。当前矩阵统一按 `CLI / IDE / 桌面助手` 分组：

1. 顶部显示 `Fundev` 安装入口
2. `↑ / ↓` 选择宿主
3. `Space` 勾选宿主
4. `Enter` 开始安装
5. `A` 全选
6. `C` 仅选择 CLI 宿主
7. `I` 仅选择 IDE 宿主
8. `R` 清空选择

安装完成后，终端会直接输出该宿主的最终触发方式。安装器默认采用项目优先注入：先写项目级接入面，再按需补齐用户/全局接入面。

1. 原生 slash 宿主：`/fundev 你的需求`
2. Codex App/Desktop：从 `/` 列表选择 `fundev`
3. Codex CLI：`$fundev`
4. Droid CLI：优先 `/fundev 你的需求`；冲刺模式 `/fundev-jam 比赛需求`；回退 `fundev: 你的需求`
5. 非 slash 宿主：`fundev: 你的需求` 或 `fundev：你的需求`

并且会直接显示：

1. `标准流第一句`
2. `比赛流第一句`
3. `接入后自检`
4. `框架焦点（Framework Coaching Focus）`
5. `官方工作流检查`
6. `修复优先级`

这样安装完就能直接判断：

- 这个宿主现在能不能直接开标准项目
- 这个宿主现在能不能直接开冲刺模式
- 对依赖用户级 Skills 的宿主，标准版 Skill 和冲刺模式 Skill 是否分别就绪
- 如果还没 ready，第一步该怎么补

并且会在仓库里落盘安装后烟测指南：

- `output/maintenance/host-onboard-smoke-*.json`
- `output/maintenance/host-onboard-smoke-*.md`

建议先按这份 smoke guide 验收：

1. 标准流第一句
2. 比赛流第一句
3. 接入后自检
4. 框架焦点、必验场景与交付证据
5. 官方工作流检查
6. 恢复指导和修复剧本

安装结束后，终端就应该退场。真正开发回到宿主里，先复制首句，再按 smoke guide 验证；如果宿主没进入 `research -> 三文档 -> 等待确认`，再回终端跑 `doctor`。

一句话记忆：

- 接入宿主：`fundev`
- 升级：从 PyPI 重新安装目标版本
- 清理前先预演：`fundev uninstall --dry-run`
- 真正开发：回宿主复制第一句，不要继续停留在终端

## 安装后 5 分钟应该完成什么

1. 按本页方式 1 执行当前版本的安装命令
2. 在项目目录运行 `fundev`
3. 让安装器写入项目级接入面
4. 打开 `output/maintenance/host-onboard-smoke-*.md`
5. 先看 `标准流第一句` / `比赛流第一句`
6. 再看 `接入后自检`、`框架焦点`、`官方工作流检查`
7. 回到宿主触发第一句，确认宿主真的进入 `research -> 三文档 -> 等待确认`

这 5 分钟路径比“看到了安装成功提示”更重要，因为它验证的是宿主是否已经被训练成当前项目的教练系统。

## 方式 3：从 GitHub 源码安装与开发

需要使用 [GitHub Release v3.0.1](https://github.com/mixyoung/fundev/releases/tag/v3.0.1) 对应源码时，固定标签可作为备选安装方式。

```bash
uv tool install --force --from "git+https://github.com/mixyoung/fundev.git@v3.0.1" fundev
```

二次开发和调试使用本地源码环境。

```bash
git clone https://github.com/mixyoung/fundev.git
cd fundev
uv sync
uv run fundev --help
```

## 方式 4　使用 npm 引导器

引导器发布后可用 `npx fundev` 检查 uv 的安装记录。运行 `npx fundev setup` 并确认后，引导器执行 `uv tool install fundev`。缺少 uv 时按提示安装。请勿使用 `npm i -g fundev`，避免同名命令冲突。

## 方式 5　离线安装

在与目标环境的系统、架构和 Python 版本相同的联网机器上准备 Fundev 及全部依赖的 wheel。核对来源与校验和后，将整个 `wheelhouse` 复制到已装好 Python 和 uv 的目标机器。

```sh
python -m pip download --only-binary=:all: --dest wheelhouse "fundev==3.0.1"
```

在目标机器的 wheelhouse 父目录执行以下命令。

```sh
uv tool install --offline --no-index --find-links ./wheelhouse "fundev==3.0.1"
```

需要 DSH 原生命令时，另见[插件安装与重启](DSH_PLUGIN.md)。项目技能可单独使用。

## 验证

```bash
fundev --help
fundev
```

如果已接入宿主，推荐在宿主内验证：

1. 支持原生映射的宿主：`/fundev 你的需求`
2. Codex App/Desktop：从 `/` 列表选择 `fundev`
3. Codex CLI：在会话内输入 `$fundev`
4. 自然语言回退宿主：输入 `fundev: 你的需求`
5. 对需要用户级增强面的宿主，只有显式启用 `--with-user-surfaces` 时才补齐用户/全局接入面；默认仍以项目级接入面为主

如果要清理接入面，先预演：

```bash
fundev uninstall --dry-run
```

卸载也会落盘 cleanup report：

- `output/maintenance/host-cleanup-*.json`
- `output/maintenance/host-cleanup-*.md`

先预演再清理，是当前推荐动作。它更像企业产品里的 cleanup audit，而不是“直接删完再说”。

如果你是在清理一次已经验收过的宿主接入，建议顺手保留：

- 本轮 `host-onboard-smoke` 报告
- `host-cleanup` 预演报告
- 当前宿主的 `框架焦点（Framework Coaching Focus）` 与交付证据

默认流程不是直接编码，而是：

1. 先研究同类产品，输出 `output/*-research.md`
2. 再生成 PRD、架构、UI/UX 三份核心文档
3. 等用户确认三份核心文档
4. 再生成 Spec 与 `tasks.md`
5. 最后才进入编码、质量门禁与交付

宿主接入完成后，普通用户应直接回宿主做真实触发与恢复验证。只有维护者在补正式验收证据时，才进入 `integrate smoke` 这条维护链。

## 升级到已发布版本

默认安装可使用 `uv tool upgrade fundev`。指定版本安装时，`==` 会锁定 Fundev 的版本。`uv tool upgrade` 会保留原来的版本约束。要升级 Fundev，先核对[目标版本已在 PyPI 发布](https://pypi.org/project/fundev/#history)，再将方式 1 命令中的版本号改为目标版本并重新安装。

按 GitHub Release 渠道维护的安装，见[更新边界与恢复](FORK_UPDATES.md)。

升级后建议立刻做两件事：

1. 重开终端，执行 `fundev --version`
2. 如果宿主后续没有进入 `research -> 三文档 -> 等待确认`，再回终端执行 `fundev doctor --host <host> --repair --force`
