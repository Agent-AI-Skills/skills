# ReflectSonar 报告版式与解析陷阱

本次实测样本：SonarQube SAST Report（ReflectSonar 导出），151 页，241 个 issue 锚点全部解析成功。以下细节来自真实踩坑，改样本后先复验。

## 版式

- 首页看板：各维度评级字母 + Open Issues 数 + Coverage/Duplications，随后 Security Issues（含 H/M/L 分级）、Reliability Issues、Maintainability Issues、Security Hotspots、Accepted Issues。
- 每个 issue 块：严重级别字母（H/M/L）→ 折行切碎的文件路径 → `(Line N)` → `java:Sxxxx` → 规则消息一行 → `I Problematic Code:` + 带行号的代码片段（HTML 转义残留混在代码行里，`&quot;` 等实体未还原）。
- 代码片段行有 `>>>` 前缀标记问题行。

## 已踩过的坑

1. **HTML span 残留**：文本层混大量 `<span class="sym-131 sym">` 标签。先剥标签再压平；若还要读规则消息等含版面折行的内容，保留一份未压平的 clean 文本。
2. **路径折行吞斜杠**：压平后路径形如 `servicedata/implDataQualityCallbackProcessor.java`（`impl/` 的斜杠被折行吞掉），从文件名回搜仓库拿完整路径。
3. **截断/粘连路径**：版面折行使路径形如 `implBenchmarkServiceImpl.java`（目录名与文件名粘连）或只剩 `servic…Impl.java` 尾巴。解析法：os.walk 建仓库 文件名→相对路径 索引，剥离粘连前缀 `^(impl|config|schedule|task|support|utils|controller\w*?|service\w*?)(?=[A-Z])` 后按文件名精确匹配，失败用唯一 endswith 匹配；实测 116 条独立 issue 解析出 60 条，残留全是机械批改类（S6813/S1313/S7180）——真实缺陷类 issue 必须解析到 文件:行号 才能进修复计划，机械类残留不阻塞结论。
4. **章节定位偏移**：清洗（剥标签+压平）后字符位置漂移，必须对压平文本重新 search；看板在前 ~500 字符也含章节词，起始偏移要跳过。
5. **重复计入**：S6813（字段注入）类规则同时出现在 Reliability 与 Maintainability 两章节，文件+行号+规则完全相同。任何总量结论先去重。
6. **规则消息取法**：规则代码行的下一行就是消息，但只在未压平文本上可靠；压平文本上消息与下一块粘连。

## 验证手段备忘

- 行号抽查：PowerShell `Get-Content <file> | Select-Object -Skip <N-1> -First <行数>`，对照报告 Problematic Code 片段。
- 严重级别提取：Security 章节锚点前 80 字符内最后一个独立 H/M/L 标记（压平文本上 `(?:^|[^A-Za-z])([HML])(?=[^a-z]|$)` 取 back[-80:]），实测与看板分级数完全一致。
- 字段注入计数：`[regex]::Matches($content, '@Autowired\s*(\r?\n\s*)?(private|protected|public)\s+')`，跳过构造器注入。
- 分支判定：`git rev-parse main origin/main` + `git ls-tree -r <branch> --name-only | Select-String <业务文件名>`；报告 Project Branch 字段不可信（CI 传参可能错位）。
- 覆盖率解释：`git ls-tree` 查该分支 src/test 是否有 `*Test.java`；有测试而 0% = CI 未接 JaCoCo。
- 代码量核对：报告 total lines vs 实测（main+test 行数合计），±5% 内可接受。
