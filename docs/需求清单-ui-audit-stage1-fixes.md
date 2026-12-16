# 需求清单：阶段 1 P1 修复执行

| 字段 | 内容 |
|---|---|
| 目标 | 按已确认的 V2 阶段 1 计划修复 7 项 P1 缺陷（审计 D01–D06、D14），补回归测试，重建根目录 exe，并同步交接文档。 |
| 范围（含不做什么） | 修改 `core_runner.py`、`config_page.py`、`monitor_page.py`、`main_window.py`、`settings_page.py`、`tools/build_gui_exe.ps1`、根目录 `WelearnHelper-GUI.exe`、相关 UI 测试、README 与 `docs/defects.md`。不修 D07–D23、UA 设计项、阶段 2 系统补盲；不改 `release/` 已发布 exe；不真实登录、不上报心跳、不提交真实任务；不执行 commit/push。 |
| 交付物与格式 | 源码与测试修改；重建后的根目录 `WelearnHelper-GUI.exe`；`README.md`、`docs/defects.md` 更新；本清单 `docs/需求清单-ui-audit-stage1-fixes.md`。 |
| 关键约束 | 优先 WSL 执行命令；保持 `core/` 无 Qt 依赖与 Python 3.9 兼容；不引入新依赖；页面颜色/字号取 `theme.py`；不主动 commit/push/删除；D04 采用文案纠偏、不自动清空任务后密码框；覆盖根 exe 前已列影响清单并获确认。 |
| 验收标准 | D01–D06、D14 修复生效并有回归测试；WSL 全量单测通过且无回归；offscreen 1040×660 监控表可读、锁定态密码掩码、加载态阻止启动/入队、reload_history 后已执行章节不可再次选中；根 exe FileVersion=0.4.0 且包含 app.ico；`git status` 改动仅限本清单列出的文件；README 记录用户确认的 release exe 干净 Windows 真实任务验证结果。 |
| 待确认项 | 无。用户已确认：按阶段 1 执行计划执行，授权覆盖根目录 `WelearnHelper-GUI.exe`。 |
