---
name: "sonar-report-audit"
description: "分析 SonarQube/ReflectSonar 等静态扫描报告 PDF 并对仓库核真：issue 提取去重、行号抽查、扫描分支判定、覆盖率解释、修复优先级与修复计划。触发：分析 SAST 报告、核实扫描结果、评级存疑、按扫描结果出修复计划。"
---

# SonarQube 报告 PDF 解析与真实性审计

拿到静态扫描报告 PDF（SonarQube/ReflectSonar 导出），产出：质量评级表、去重后的 issue 清单、报告失真结论、修正后的修复优先级。PDF 文本提取探测按 image-pdf-reading 第 1 步；平均字符/页 >100 = 文本型，文本里混 `<span class=...>` 标签 = HTML 机器导出报告，走本流程，不渲染不转录。前端项目无 PDF 报告时（依赖+源码扫描、前后端联动修复）用 frontend-vuln-scan，两份报告的批次编号对齐。

## 1. 解析 issue 清单

完整脚本 scripts/extract_issues.py：`python -X utf8 scripts/extract_issues.py <提取.txt> <源码包名关键词>`，输出章节小计/文件聚合/规则聚合/去重数，明细落 issues.csv。自行改写时保持以下要点：

1. 先剥离 HTML 标签（`re.sub(r'<[^>]+>', '', text)`）再把全文压平（删换行与空格）——报告把文件路径、行号、规则代码按版面折行切碎，压平后一个正则才能完整匹配锚点。
2. 章节定位用宽松正则在压平文本上重新 search（压平后形如 `SecurityIssues`/`ReliabilityIssues`/`MaintainabilityIssues`/`SecurityHotspots`），起始偏移跳过开头看板（前约 500 字符的看板含同样的章节词）——清洗后位置漂移，复用清洗前的偏移必报 substring not found。
3. issue 锚点用 `\(Line(\d+)\)java:(S\d+)`；归属路径取锚点前 500 字符内最近一个 `<包名>[\w/.\[\]-]*?\.java` 片段——路径与规则被拆成多行，顺序匹配不到；折行可能吞掉路径中的斜杠，精确路径按文件名回搜仓库。折行还会把目录名与前缀粘到文件名上（如 `implBenchmarkServiceImpl.java`、`configXxx.java`），解析时先剥离 impl/config/controller*/schedule/task/support/utils 等粘连前缀再按 basename 回搜，仍不中的用后缀唯一匹配，剩余 `<未知>` 归为批量批改项不影响出计划。
4. 多步提取写成脚本文件放 `_extracted/` 增量改跑，不写 `-c` 内联长脚本——多行内联正则难调试，一处错全部重来。

## 2. 计数核对与去重（报告数字不可直接引用）

1. 锚点提取总数必须等于看板声明总数（各章 Open Issues 之和）——不等说明解析有遗漏，先修解析再下结论。
2. 按（文件，行号，规则）去重得独立 issue 数——同一 issue 会在两个维度章节重复计入（字段注入类规则同时计入 Reliability 与 Maintainability，实测 241 个锚点去重后 110~160，随报告浮动）；引用章节小计相加会夸大问题量和评级水分，结论必须给去重后的数。

## 3. 仓库真实性验证（四项必做）

1. 行号抽查按规则类别抽样：真实缺陷类规则（NPE/资源泄漏/时间类型混用等）每类抽 ≤2 处、读仓库该行号±3 行比对，机械批改类抽 2-3 处即可——逐类抽中 = 报告真实且行号可直接用于修复计划。
2. 数量级独立统计：对最高频规则在仓库独立计数（如 @Autowired 字段注入用正则 Matches 统计）与报告对比，量级吻合 = 无凭空捏造。
3. 扫描分支判定：`git rev-parse main origin/main` 确认指向，再用 `git ls-tree -r main --name-only` 查报告涉及的业务文件在该分支是否存在——报告的 Project Branch 是 CI 传入的字符串，可能与 git 分支名错位（标 main 实扫 develop 线），扫描对象以文件存在性判定为准。
4. 覆盖率 0% 解释：`git ls-tree` 查该分支 src/test 是否有测试文件——有测试而覆盖率 0% = CI 未接 JaCoCo/未执行测试，是配置缺失不是零测试事实，转述时必须更正。

## 4. 规则含义与结论

1. 每条规则的真实含义取报告文本中规则代码行的下一行消息，不凭规则号凭记忆解释——凭记忆错报规则含义会带偏整个修复优先级。
2. 结论输出四块：评级表（标注失真）、失真点清单（重复计数/分支错位/覆盖率假象）、修正后的独立问题数、修复优先级（真实运行期缺陷 NPE/资源泄漏/SQL 拼接 > 高危安全 > 机械批改如字段注入 > CI 配置补齐）。
3. 出修复计划按批次落盘 md：P0 真实运行期缺陷（逐条 文件:行号+修法方向）→ P1 高危安全 → P2 机械批改 → P3 CI 补齐（JaCoCo 接入让覆盖率现真值 + 分支映射修正），验收标准写「重扫后去重 issue 清零或有书面豁免」。每批标注豁免候选：mock 代码固定种子的 `new Random`、工具类 127.0.0.1 回环判断、无 session 架构有意禁用的 CSRF 常见可豁免。加密实现的注释若声明与前端对齐（如 AES/ECB 与 CryptoJS），计划必须标跨端联动迁移，单端切换断链路。字段注入改构造器注入时，`@Lazy @Autowired` 自注入代理需保留 `@Lazy`。

版式细节与解析陷阱见 references/report-format.md。