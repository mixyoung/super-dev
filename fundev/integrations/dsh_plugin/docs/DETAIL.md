# 在 DSH 中使用 Fundev

在安装 Fundev 的环境执行以下命令，按输出的绝对路径安装本地组合包。

    fundev install --host deepseek-harness --with-dsh-plugin

启用 fundev-dsh 行后重启 DSH。行配置 pythonExecutable 优先于 ~/.fundev/dsh.json。
解释器必须位于工作项目外，并能导入同版 Fundev。未配置时命令和工具返回受阻原因。

- /fundev 和 /fundev-jam 使用当前会话的项目，分别启动标准和冲刺流程。
- fundev_status 不接受参数，只读显示项目接入与已记录的任务。
- dsh-v1 将工作项绑定和阶段检查交给 Core。确认必须经 Core 操作者入口完成。
- DSH 技能独立提供流程说明，插件可独立注册命令和工具。

先在 DSH 移除加载行，再运行 fundev uninstall --host deepseek-harness。
