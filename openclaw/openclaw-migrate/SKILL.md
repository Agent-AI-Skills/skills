---
name: openclaw-migrate
description: 备份/迁移 OpenClaw 到新电脑、生成校验备份包、恢复安装。触发：换机迁移、.openclaw 拷贝疑问、备份包、恢复备份。
---

# OpenClaw 备份与换机迁移

## 生成备份包

1. 先 `openclaw backup create --output <目录> --verify`，不要先裸拷贝 .openclaw——命令对 SQLite 走在线一致性快照并自动剔除易变文件（活动会话/队列/socket/tmp），运行中 Gateway 也能安全打包；裸拷贝运行中的库会拿到数据库与 WAL 不匹配的坏快照。
2. 输出目录必须先 `New-Item -ItemType Directory -Force` 建好再执行——exec 的 workdir 校验发生在命令执行前，workdir 指向尚不存在的目录会被直接拒绝。
3. 归档约 300MB、耗时 1-2 分钟：用 exec yieldMs 转后台再 process poll 收结果；成功标志是输出含 `Archive verification: passed` 且退出码 0。收尾阶段可能出现 `CLI cleanup timed out after 5000ms` 的 error 日志，属清理告警非备份失败，以退出码为准。
4. 归档含全部 API key 与渠道凭据——交付时提醒用户走可信通道，不放公共网盘。

## 判断「整体拷贝 .openclaw 够不够」

只拷 .openclaw 不够。扫记忆/脚本里的绝对路径引用，把状态目录之外的资产列进迁移清单。本机（gateway-owner 环境）固定三项：

- `C:\Users\<you>\.agents\skills`（用户级技能，不在 .openclaw）
- `C:\Users\<you>\.claude\rules`（MEMORY.md 引用的规范路径）
- `<PROJECTS_DIR>` 全部项目仓库——记忆路由全按绝对路径，不带走则路由悬空

## 新机恢复流程

1. 新机装 Node + OpenClaw CLI（版本 ≥ 旧机 `openclaw --version`）。
2. `openclaw backup restore <包>.tar.gz --target <新目录>`——restore 绝不原地激活，须停 Gateway 后把恢复产物挪到状态目录（或设 `OPENCLaw_STATE_DIR`）。
3. 新机路径布局尽量原样复刻：同用户名、同盘符路径（本机为 `C:\Users\<you>\` + `<PROJECTS_DIR>\`）——工作区数百个脚本与记忆文件硬编码这些绝对路径。
4. 激活后跑 `openclaw doctor && openclaw gateway restart && openclaw status`；补装插件依赖（`openclaw plugins update <id>` 或重新 install），跑 `openclaw skills list` 重建插件技能索引。
5. 验证清单：status 网关在跑、渠道仍在线、Dashboard 显示历史会话、workspace 记忆文件在位。

## 陷阱

- 用过 `--profile` 或自定义 `OPENCLAW_STATE_DIR` 的安装，新机必须用同样的启动方式，否则表现为渠道全掉线、会话全空。
- 拷贝后换用户运行会因凭据文件归属不对导致 Gateway 读凭据失败。
- `openclaw migrate` 是从其他 agent 系统（Claude/Codex/Hermes）导入的命令，与本机换机迁移无关，不要用它。