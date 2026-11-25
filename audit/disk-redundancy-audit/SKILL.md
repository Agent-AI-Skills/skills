---
name: disk-redundancy-audit
description: 递归分析目录冗余并产出「是否真的无用」分级清单。触发：分析冗余文件、磁盘瘦身、清理目录、判断哪些能删。含 OpenClaw .openclaw 判定表。
---

# 目录冗余分析

目标：对任意目录递归找出冗余文件，产出分级清单，每项给出路径、大小、是什么、为什么无用（或为什么不能删）。先分析出清单，再等用户确认后才删除。

## 步骤

1. 先看顶层全貌（`-Force` 含隐藏项）：
   ```powershell
   Get-ChildItem -Path $root -Force | Select-Object Mode, Length, Name
   ```

2. 统计每个顶层子目录的文件数与体积，排序找大头：
   ```powershell
   Get-ChildItem $root -Directory -Force | ForEach-Object {
     $files = Get-ChildItem $_.FullName -Recurse -File -Force -ErrorAction SilentlyContinue
     [PSCustomObject]@{ Name = $_.Name; Files = $files.Count
       SizeMB = [math]::Round((($files | Measure-Object Length -Sum).Sum)/1MB, 2) }
   } | Sort-Object SizeMB -Descending | Format-Table -AutoSize
   ```
   文件数上万时该命令会转后台运行，用 `process poll` 收结果，不要重复发起。

3. 对每个大头目录下钻，按基准目录下第一段路径分组，定位字节真正所在：
   ```powershell
   $files | Group-Object { $_.FullName.Replace("$base\",'').Split('\')[0] } | ForEach-Object {
     $sum = ($_.Group | Measure-Object Length -Sum).Sum
     [PSCustomObject]@{ Dir = $_.Name; Files = $_.Count; SizeMB = [math]::Round($sum/1MB,2) }
   } | Sort-Object SizeMB -Descending | Format-Table -AutoSize
   ```
   对结果里的最大项重复此下钻，直到能指名具体文件/子目录；再按 `Group-Object Extension` 区分类型化垃圾（node_modules、.pack、.old、.bak 等）。

4. 疑似过期的版本化产物（如 `plugin-runtime-deps\openclaw-<版本>`），先核对软件当前版本（`openclaw --version`）再判定 stale，不凭文件名猜。

5. 产出三级清单表格：
   - 🔴 高置信冗余：每项写明「是什么 + 为什么无用」，并给出可回收总量。
   - 🟡 项目数据需用户决策：单个大数据文件、node_modules、.pack、.old——不是垃圾，标出来让用户决定。
   - 🟢 不要动：配置回滚点、`*.migrated`、空运行时目录、media、可重建 cache、日志。

6. 只主动提出删除 🔴 级；🟡 级逐项问用户。删除优先可恢复方式（回收站/move 到暂存目录）。

## OpenClaw `.openclaw` 目录专属判定表

分析目标包含 `.openclaw` 时，按下表判定，完整背景见 [references/openclaw-redundancy-map.md](references/openclaw-redundancy-map.md)：

- 🔴 可删：`tmp\plugin-captures\`、`npm\projects\openclaw-*`、`agents\*\sessions\*.jsonl.bak-*`、`plugin-runtime-deps\openclaw-<旧版本>\`（核对版本后）、sqlite 旁 `*.pre-startup-migration-*.bak`、`agents\main\session-sqlite-import-archive\`（提示：删后无法回滚 JSONL 格式）。
- 🟢 保留：`openclaw.json.bak*`/`.last-good`、各目录 `*.migrated`、空运行时目录、`media\`、`cache\`、`logs\`。
- 🟡 用户决策：`workspace\` 下的项目数据（大 SQL、node_modules、.pack）。
