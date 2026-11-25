# .openclaw 目录冗余判定详表

判定基于 2026.10.x 版本实测。各目录定位：`agents\<agent>\sessions\` 存会话 JSONL，`agents\<agent>\agent\` 存该代理的 sqlite 与技能，`state\openclaw.sqlite` 是主状态库，`plugin-runtime-deps\` 按版本目录存插件运行时依赖，`npm\projects\` 是 ACP 生成任务的临时工作区，`tmp\plugin-captures\` 是 ACP 启动 codex/claude 时解压的运行时副本。

## 🔴 可安全删除

| 路径模式 | 是什么 | 判定依据 |
|---|---|---|
| `tmp\plugin-captures\` 整体 | ACP 启动器解压的 codex.exe/claude.exe 等运行时临时副本，单份可达数百 MB | 纯临时解压产物，重启后按需重建；按 LastWriteTime 确认已过期 |
| `npm\projects\openclaw-*` | ACP 插件/驱动生成任务的 node_modules 工作目录 | 生成任务的中间产物；删除前确认对应生成任务已完成 |
| `agents\*\sessions\*.jsonl.bak-*` | 会话 SQLite 迁移期间的 JSONL 备份 | 迁移完成后即遗留；核对系统已在新库上稳定运行 |
| `plugin-runtime-deps\openclaw-<旧版本>\` | 旧版本插件运行时依赖 | 用 `openclaw --version` 核对当前版本，仅删版本号不同的目录 |
| `agents\*\agent\*.sqlite.pre-startup-migration-*.bak` 与 `state\*.sqlite.pre-startup-migration-*.bak` | 启动迁移前的数据库快照 | 迁移成功且主库正常后无用；主库是同目录下不带后缀的文件 |
| `agents\*\session-sqlite-import-archive\` | JSONL 导入 SQLite 后的源文件归档 | 迁移运行记录在 `session-sqlite-migration-runs\` 可验证完成；告知用户删后无法回滚 JSONL 格式 |

## 🟢 保留

- 顶层 `openclaw.json.bak` / `.bak.N` / `.last-good`：配置回滚点，体积小。
- 各目录 `*.migrated` 文件：旧格式迁移保险存档，合计 <1MB。
- 空运行时目录（worktrees、subagents、identity、workspace-attestations 等）：运行时结构，删后重建。
- `media\`：聊天历史图片存储，删除破坏历史消息图片显示。
- `cache\`：可重建，但删除后 Control UI 首次打开变慢，收益小。
- `logs\`：重启失败等诊断日志，收益小，留用户决定。

## 🟡 用户决策

- `workspace\` 全部内容是用户项目数据，不是垃圾：大体积 SQL 初始化文件（单文件可达 GB 级）、项目内 node_modules、`.pack`/`.old` 文件。逐项列出体积与性质让用户决定。
- `media\`、`agents\main\sessions\` 的正常会话文件属于历史数据，列入决策而非冗余。

## 验证方式

删除前对每个 🔴 项抽查 LastWriteTime 与文件数；删除后重跑步骤 2 的统计命令对比总大小，确认回收量与清单一致。