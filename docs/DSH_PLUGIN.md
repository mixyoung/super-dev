# 在 DeepSeek Harness 使用 Fundev

项目技能提供标准和冲刺两套流程说明。可选的 `fundev-dsh` 插件在当前 DSH 会话注册原生命令 `/fundev`、`/fundev-jam` 和只读工具 `fundev_status`。Python Core 持有工作项、核对阶段和写入范围，插件通过 `dsh-v1` 调用它。

本页对应包含该插件的 Fundev 构建。先运行 `fundev install --help` 核对是否有 `--with-dsh-plugin`。已有同版本发布记录不能证明当前安装包含本次改造。插件清单要求 DSH `>=0.2.2 <0.3.0`。桌面加载结果需要在所用配置档中实测。

## 路径一　由 Fundev 准备副本

在要接入的项目根目录执行以下命令。

```sh
fundev install --host deepseek-harness --with-dsh-plugin
```

1. 安装器写入项目技能和规则，复制插件到 `~/.fundev/dsh-plugin/<version>/`，将当前解释器绝对路径写入 `~/.fundev/dsh.json`。请使用安装器打印的绝对目录。
2. 打开 DSH 的插件管理，以本地组合包方式选择该目录。核对并启用 `fundev-dsh` 行，然后重启 DSH。
3. 在此项目新开会话，检查原生命令列表，调用无参数的 `fundev_status`。确认输出属于当前项目。

省略插件参数时，交互安装只询问一次，回车默认跳过。非交互安装和 `--yes` 不自动选装。重复安装相同内容会复用当前版本的副本。

## 路径二　直接加载本地包

适用于维护者或已取得独立插件包的用户。在 DSH 的插件管理中选择同版源代码的 `fundev/integrations/dsh_plugin/` 或同版包的解包目录。目录中应有 `package.json` 和 `cordis.patch.yml`。保证该路径稳定，启用插件行并重启。若 DSH 的包源已提供同版 `fundev-dsh`，也可从包源选择该包。引导器 `npx fundev` 只用于安装 Python CLI。

自管目录需要自行配置解释器。已安装 Fundev 的 Python 必须位于工作项目之外。可从其环境执行 `python -c "import sys, fundev; print(sys.executable)"` 取得路径。

插件首先使用加载行的 `config.pythonExecutable`。留空时读取用户配置 `~/.fundev/dsh.json`，例如下列 Windows 路径。Linux 和 macOS 请填写本机实际绝对路径。

```json
{
  "pythonExecutable": "C:/Tools/fundev/Scripts/python.exe"
}
```

两处均未配置、所填路径无效或解释器位于项目内时，查询受阻。显式填写有误时须修正该行。两种路径都不自动编辑 DSH 配置档。

## 四种组合

| 项目技能 | 可用插件 | 当前会话可用能力 |
|---|---|---|
| 有 | 有 | 技能菜单提供流程说明，原生命令直接获取 Core 流程。已由原生命令接管的任务无需再加载同名技能。 |
| 有 | 无 | 可从技能菜单进入流程。没有插件注册的状态工具和命令写入门禁。 |
| 无 | 有 | 原生命令与只读工具可用。Core 提供流程正文，项目技能检查会显示缺失。 |
| 无 | 无 | 没有项目技能入口和插件命令。可先安装项目接入文件。 |

## 未绑定工作项时的写入限制

插件按会话的项目根目录判断接入范围。DSH 项目安装记录、带 Fundev 标记的 DSH 规则块、内置 DSH 技能或 Core 的 DSH 绑定记录，任一项都能识别已接入项目。全局安装和其他宿主的安装记录不会单独触发限制。

已接入项目的新会话可以查询状态、读取文件、检索和查看技能。写入、编辑、补丁、终端和其他未经确认的工具调用会受阻。先用 `/fundev` 或 `/fundev-jam` 绑定工作项，后续按 Core 当前阶段授权。仅调用 `fundev_status` 不会绑定工作项。普通 DSH 项目继续由宿主决定工具权限。

## 诊断和卸载

运行 `fundev doctor --host deepseek-harness --json`。`dsh_plugin` 中的 `copy_ok` 比较受管副本和安装包，`version` 与 `expected_version` 核对版本，`config_ok` 检查用户配置中的路径，`registered` 与 `profiles` 展示可读配置档中的登记。自管包或仅在加载行配置时，对应的副本或用户配置检查可能为 false。诊断不改写配置档，登记本身也无法证明插件已在当前会话运行。

- 命令缺失时，确认选中了正确的 DSH 配置档，核对组合包加载行并重启。
- 状态工具受阻时，检查项目根目录、解释器路径和同版 Core 是否可以导入。只读工具不接受项目路径或命令参数。
- 工作项未绑定时，先核对当前会话和项目。文本确认不会写入批准，必须通过 Core 操作者入口完成确认。
- 若副本内容被修改，先核对本地差异。安装器和卸载器会保留有差异的副本。

卸载前在 DSH 移除插件登记并重启。执行 `fundev uninstall --host deepseek-harness --dry-run` 查看影响，再执行 `fundev uninstall --host deepseek-harness`，清理项目接入、当前受管副本和用户配置。已登记时会提示先从 DSH 移除。自管目录由其所有者维护。
