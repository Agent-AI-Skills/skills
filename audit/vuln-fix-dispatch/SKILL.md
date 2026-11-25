---
name: vuln-fix-dispatch
description: 审计漏洞清单转修复计划并用 Claude Code 多 agent 并行修复；含回填、决策回退、合并他人代码后复核与复扫评估。触发：漏洞修复计划、多agent修复、按审计清单拉起ClaudeCode整改、在线表格审计Excel、回填处理结果、低危不修复回退、rebase后复核、Burp复扫、hasRole 403排查、SSRF内网500、审计日志静默丢失。
---

# 审计漏洞清单 → 修复计划 → Claude Code 多 agent 并行修复

产出：修复计划文档（批次划分+状态跟踪表）落盘 workspace 项目目录，多个 Claude Code worker 在隔离 worktree 并行完成漏洞整改。报告本身的解析与核真不在本流程内：Sonar PDF 用 sonar-report-audit，前端扫描用 frontend-vuln-scan；本流程假定已有一份带 编号/等级/文件/行号/问题描述/整改建议/责任人的清单（Excel 或在线表格导出）。

## 1. 取数（在线表格）

1. 在线表格 链接 web_fetch 拿不到内容（需登录/JS 渲染），不要接入用户日常 Chrome（新版 Chrome 禁止默认 profile 开调试端口，CDP attach 必失败），也不要试图控制桌面（需节点授权）。直接请用户在在线表格右上角「…」→导出→下载为 Excel，存入 workspace 项目子目录（如 `<项目>/代码审计/`）。
2. 解析用 `python -X utf8` + openpyxl（`data_only=True`），把三个 sheet 全部行导出为 JSON 中转文件再读；表头通常在第 3 行，前两行是标题/统计行，跳过空行。
3. 按「责任人」列过滤出本次范围（用户指定人名），统计高中低数量并向用户复述确认范围。

## 2. 修复计划文档

1. 落盘 `<项目>/代码审计/漏洞修复计划.md`。
2. 批次按**文件不相交**划分：同一文件的所有条目（含低危）归同一 worker，否则合入时必冲突。典型切法：凭证硬编码/加密算法/会话口令/访问控制Web/依赖升级各一批。
3. 标注两类代码修不了的事：**人工项**（密钥在云端轮换作废、历史日志/审计表明文清理）与**前后端联动项**（加密协议改动，单端先改会断链路，需版本化密文双读兼容）。联动必要性先判定再标注，不要默认「前端必须同步」：全仓 grep 加解密工具类调用方向（`AesUtil.encrypt|decrypt` 等），仅 decrypt（前端加密→后端解密）单方向且后端已双读兼容旧密文时，前端无需同步、可以照常发布；encrypt 结果回传前端解密的才强制同窗口。CryptoJS 不支持 GCM，前端彻底迁移需 WebCrypto(AES-GCM)，按新需求排期。URL 严格化类整改（StrictHttpFirewall 恢复）同理先判定：防火墙只拦路径段（编码斜杠/双斜杠/编码点），查询串不受影响，扫前端 src 的 encodeURIComponent/%2F 是否用在路径段即可给结论。
4. 含状态跟踪表（每编号一行：等级/批次/状态/备注，图例 ⏳进行中→✅分支完成→🔀已合入→🧪验收）、验收标准（编译通过+两轮复核+/docs 同步）、多 agent 执行说明。

## 3. 基线与 worktree

1. `git -C <repo> fetch --prune origin` 后取 `git rev-parse origin/<目标分支>` 作基线 SHA；对比本地分支 SHA，本地领先且差异只是无关小提交（如 gitignore）时仍用 origin SHA 建基线并在计划中注明。
2. 每 worker 一个 worktree，放仓库外：`git -C <repo> worktree add "<PROJECTS_DIR>\<repo>-vulnfix\w<N>" -b fix/<批次主题> <SHA>`，用 `git worktree list` 核对 HEAD=基线 SHA。

## 4. Worker 提示词

1. UTF-8 写到 `<项目>/代码审计/prompts/w<N>.md`，内容含：本批每个条目的编号/条款/等级/文件/行号/问题描述/整改建议**原文**（照抄审计报告，别改写）；Git prep block（canonical remote、目标分支、基线 SHA、worktree 路径、工作分支、preparation receipt）；约束：项目 Java 版本、禁写真实密钥、移除硬编码默认值（注入方式见下条）、不 push 不 merge、commit 格式 `fix(security): <编号> <主题>`、遵守仓库 CLAUDE.md；构建验证命令。
2. 整改前先确认项目既有配置注入模型并整批沿用：`application.yml` 出现 `@key@` + pom `<filters>` 指向 `misc/filters/filter-${env}.properties` 就是 Maven 构建期注入；出现 `${ENV_VAR:}` 才是运行时环境变量。不要默认改成环境变量注入 + 启动 fail-fast：构建期模型的项目按环境在 filter 文件补键（缺配置由打包保障，代码用空默认值读取），否则运行时会读到未替换的 `@key@` 字面量或直接拒启。用户说「部署时保障配置齐全即可」即按此处理，不加 fail-fast。修复中新增的 `@Value("${key:}")` 配置键（如 cors.allowed-origins）必须补全同一条注入链，否则 @Value 永远只读到代码默认值：application.yml 加 `key: @key@` 条目 + 每份 filter-*.properties 加同名键并给安全默认值（如跨域键默认留空=不注册 CORS 过滤器）；用户说「各环境配置文件未见注入」时缺的就是这条链。cors.allowed-origins 是否要填值按源判定：前端页面地址的协议+主机+端口与 API 不同源（常见为不同端口）才需要；实际要放行的来源从前端仓库的本地构建配置文件里查 API 基地址常量确认跨域关系，按该配置文件名推断对应后端打包环境写入对应 filter；Origin 格式为 `http://host[:port]`——80 端口不写 :80、不带路径与尾斜杠、多来源逗号分隔、禁 `*`（与 allowCredentials 组合会被代码拒绝）。用户问「是否要改成后端地址：端口」时答案恒为否：CORS 匹配的是前端页面源（浏览器 Origin 头），后端监听地址与端口不参与；判定以 DevTools 抓到的 Origin 头为准（白名单命中时响应 200）。新增 `@Value` 键缺失注入链有两种可反推缺键的症状：跨域报错（缺 CORS 键）、连接测试 500「目标地址不允许访问」（缺 SSRF 键——SSRF 防护组件 默认拒绝回环与一切内网段，白名单值取对应环境 filter 里 datasource url 的库地址，127.0.0.1 的库也必须放行回环）；修复上线后的联调逐关推进，报错从 403 变 500 即角色关已过。往 application.yml 插入新的顶级键（security:、cors: 等）前先 grep 是否已有同名顶级键，已有则把子键并入既有节点——重复顶级键启动即抛 DuplicateKeyException；脚本修复此类问题前先重读文件现状，用户可能在 IDE 里已手工改掉同一处，对旧文本的硬断言会误报。

## 5. 构建工具链（本机）

1. mvn 不在 PATH，用 IDEA 内置：`<IDEA_DIR>\plugins\maven\lib\maven3\bin\mvn.cmd`；Java 8 项目用 `<JDK8_HOME>`（系统默认 JAVA_HOME 指向的 JDK8 已损坏）。
2. 验证命令：`$env:JAVA_HOME='<JDK8_HOME>'; & "<mvn.cmd>" -q -DskipTests compile`。
3. 私有 Nexus 拉不到依赖导致编译失败不算 worker 失败：先让 worker 改用本机 maven（3.9.4 + `<MAVEN_HOME>\settings.xml`）重试，仍失败才报告依赖解析错误转人工 review。IDEA 内置 maven 解析私服 SNAPSHOT（如 internal-dependencies）经常失败，以本机 maven 为准。
4. Maven filter 项目编译要带环境 profile（`-P dev|test|online`）才会替换 `@key@` 占位符；编译后确认产物无残留：`Select-String 'target\classes\application.yml' -Pattern '@[a-z]'` 应为空，否则是 filter 缺键、启动会读到字面量。合并后在主仓再全量编译一次。

## 6. 启动与监控

1. 启动：`exec`（background:true，workdir=对应 worktree，timeoutSeconds=3600）执行 `& '<GIT_DIR>\bin\bash.exe' -c "claude --permission-mode bypassPermissions --print < 'C:/<项目>/代码审计/prompts/w<N>.md'"`（bash 接受 C:/ 风格路径）；`cmd /c "claude ... < <提示词路径>"` 字节级重定向等效。PowerShell 没有 `<` stdin 重定向，Get-Content 管道会按系统 ANSI 解码无 BOM 的 UTF-8 中文提示词导致乱码，不要用。
2. webchat 会话没有可靠的 message send 通知路由，自动完成通知不可用：在计划文档注明，用 `process` poll/log 看 `--print` 的 stdout 总结作为完成信号。`--print` worker 收尾前不输出任何内容，「无新输出」不等于失败：先 `process list` 确认会话存活，再用 worktree 的 `git log`/`git status --porcelain` 实测进度。
3. 用户要周期汇报时用 automations 建 agentTurn 任务（schedule kind=every + sessionTarget=current + delivery announce），任务指令里必须写入：完成判定为「所有 worker 会话退出 且 每个 worktree 工作树干净」二者同时满足，单次 poll 快照不得当作「无产出/已结束」的结论；已完成的批次背景随指令带入，避免重复误报；全部完成后任务自删（list 取 id 再 remove）。
4. worker 整改会改变落库内容格式时（如验证码哈希导致字段长度不够），在提示词里要求同步产出 SQL 变更脚本并列入「部署前置人工项」，漏掉会导致功能全挂。
5. PowerShell 里 git 版本区间必须整体加引号：`$range = "$base..HEAD"` 再 `git diff $range`。裸写 `$base..HEAD` 会被 PowerShell 当成范围运算符拆碎参数，git 报 usage 错误，而 Select-String 扫 usage 文本会输出假「无命中」——敏感值扫描结果必须先确认 diff 命令真的执行过。插值字符串里变量名后紧跟冒号（如 `"filter-$f: ..."`）同样解析失败，变量一律写成 `${f}`。
6. worker 自报不作数，复核要读 diff 实证：第一轮 `git diff $range -U0` 全分支扫描已知泄露的凭证值（真实 AK/SK、Cookie 值、弱密钥）确认为 0 残留，并核对改动面是否越界；第二轮亲自抽查关键安全实现的 diff（如加密算法双读兼容、fail-close 分支、CORS 默认行为），与整改建议逐条对上后才把状态表改为 ✅。
7. worker 只在自己分支 commit；全部完成后逐批核对 `git log` 与整改位置，更新状态表。

## 7. 合入与收尾

1. merge 前检查主仓未提交改动（`git status --porcelain`）：若涉及修复批次同一文件（如用户手动清理过同一处硬编码），先 `git stash push -m "<描述>(被批次修复覆盖,可drop)" -- <file>` 保底再 merge，合入后向用户报告 stash 内容与处置建议，不擅自 drop。
2. 「文件不相交」只按计划划分不可靠：各分支完成后用 `git diff --name-only "$base..<branch>"` 求出每批实际改动文件集并两两求交集，交集文件（常见为 SysConf/LoginService 这类共享配置与登录类）预判为冲突点并安排合并顺序；合并冲突时两侧新增都保留（各自的方法与校验逻辑），只合并重复注释，不选边丢弃。
3. PowerShell 传中文 commit message 用 `-m` 实际存储是正确 UTF-8，用 `git cat-file commit <sha>` 直读核验；控制台 `git log` 乱码不等于存储乱码，先核验再决定是否重做历史。中文**路径**参数会被 PS 啃成乱码：`git commit -F` 的消息文件必须放纯 ASCII 路径（如 `$env:TEMP\openclaw-commit-msg.txt`）。
4. merge 用 `git merge --no-ff -m "merge: 漏洞修复批次 <W> (<branch>) - <编号范围>" <branch>` 逐批进行，把每个 merge SHA 记入计划文档；/docs 同步以独立 commit 落一份「安全修复部署说明」（必需环境变量、新增配置键及安全默认值、SQL 迁移脚本、行为变更、按 merge SHA 的 revert 指引），push 等用户单独确认。
5. IDE 打开着的项目里 `edit` 可能回执成功但文件未变（IDE 自动保存回写旧内容）：每次 edit 后用 grep/read 读回关键行确认落盘，未生效就改用 Python 脚本直写（`io.open(path, encoding="utf-8")` 读写、`newline="\n"`）再 grep 复验，整批改完再提交；不要把工具回执当磁盘状态。把文件里的字面密钥值替换为 Maven `@key@` 引用时，编辑内容中出现与密钥占位符同形的 token（双花括号 SECRET_*）会被还原成真实值写回、edit 仍回执成功或「无变化」，等于没改：目标令牌用 Python 从片段拼装（`"@" + "sec" + ".cookie" + "@"`），落盘后用泄露特征 grep（如 JSESSIONID 残留）与该行 `encode("utf-8").hex()`（@=0x40、无花括号）核验。
6. PowerShell 修改含中文的 UTF-8 文本文件不要用 Get-Content + Set-Content（Windows PowerShell 5.1 默认按 ANSI 解码读，写回后中文注释全乱码且可能带 BOM）：改用 Python io.open(path, encoding="utf-8") 读改写，写完回读校验目标行内容与 BOM 缺失。

## 8. Excel 处理结果回填

1. 修复完成后把结果回填审计 Excel「处理结果」列：openpyxl 扫描前 8 行定位表头行与「编号/责任人/处理结果」列号（表头行号随模板变动，勿硬编码），写前 `shutil.copy2` 备份为 `<原名>_备份_<时间戳>.xlsx`。
2. 按责任人列过滤，逐项写「已修复（commit <sha>）：<关键做法>；状态：待测试」，需人工动作的写明（如「部署前必须执行 <SQL>」）；单元格设 `Alignment(wrap_text=True, vertical="top")`。
3. 保存后重开文件回读校验：目标行非空计数=预期数，抽查前 3 行内容，向用户报告「N/N 已回填」。

## 9. 合入后的决策变更回退

0. 用户可能在会话间隙自行 reset/revert/rebase 提交（如回退刚做的调整、把批次 merge 拍平成线性历史并叠加同事代码）：接续任何 git 操作前先 `git log --oneline -4` 与 `git status --porcelain` 核对当前 HEAD 与工作树，不假设此前记录的 SHA 仍然存在，回退产生的 Revert 提交也不再重复执行。发现历史被 rebase 后：用 `git merge-base --is-ancestor <旧SHA> HEAD` 逐条确认旧 merge SHA 是否仍在历史中；不在则说明 Excel/文档里的提交引用已成死链，先按提交标题把旧 SHA 映射到新线性 SHA，再批量替换 Excel 处理结果列、修复计划状态表与部署说明回滚节，最后才允许清理 worktree/分支。删除前抽查修复内容标记（关键类里 2~3 个特征字符串）确认 rebase 未丢内容；`git worktree remove --force` + `git branch -D` 后 `git worktree list` 应只剩主仓，最后提交文档同步 commit。

1. 用户在合入后改决策（如「低危不修复」）：独立 commit 的条目逐个 `git revert --no-edit <sha>`。
2. 多条目混在同一 commit 的手术式回退：先 `git diff <base>..<HEAD> -- <file>` 看清保留/回退边界，只回退决策条目的改动块，保留同 commit 内更高等级修复及其编译修正，回退后重新编译验证。
3. 与更高等级修复同 commit、回退会连带撤销的条目：保留代码，Excel 与计划/部署说明标注「不修复（决策；代码随 <编号> 同 commit 保留）」。
4. 回退后三处同步：Excel 处理结果列、修复计划状态表、部署说明（删掉已回退条目的行为变更与配置表行），独立 commit 提交，push 等用户确认。

## 10. 合并/rebase 外部代码后的全量复核

1. 用户说「合并了同事代码」先核实落地形态：`git log --oneline -3`、`git status --porcelain`、`git reflog -15`、`git fetch --prune origin` 对比远端；HEAD 未变时不要假定已合并，同事代码可能早已作为 rebase 基线在历史里（看提交作者与主题判断）。
2. 逐项核验写脚本而非手查：Python 对每个编号定义「文件 + 期望存在/不存在正则」，一次输出 PASS/FAIL 表；文件不存在按功能已下线记 N/A，不算 FAIL（先确认对应功能类/接口是否真被删除）。
3. 每个 FAIL 必须读上下文行精查再下结论，典型误报：说明注释里出现已删除的 API 名（如 setAllowedHeaderValues）、保留 getBytes() 但之前已有大小上限校验、掩码逻辑在 Service 而非 VO、return true 仅在成功分支。只有读到真实风险代码才报回归。
4. 同时扫外部代码 diff 的新增风险：`git diff <旧base>..<新base> --name-only` 取文件清单，匹配硬编码密钥、SQL 拼接（信息 schema 静态常量串 + `?` 参数、白名单校验后 quoteIdentifier 包裹属安全）、eval/new Function、密码日志（排除 test 目录）。
5. 结论落盘 `<项目>/代码审计/复核报告_<日期>.md`：逐项等级/结论/证据，单列「脚本 FAIL 精查结论」与「新增代码风险扫描」两节，避免下一位读报告的人把脚本无命中当结论。

## 11. 复扫工具口径（Burp/DAST）

1. 测试方用 Burp Suite Professional 时按 DAST 解释：只扫运行时行为，源码级修复（硬编码凭证、日志泄露、依赖版本）不会复现；行为级修复（口令回显、IDOR、CORS、SSRF、登录锁定、验证码一次性）会被复测，修复后应通过。
2. 预期仍会被扫出的项：按决策回退的低危（如点击劫持缺 X-Frame-Options，可在 Nginx 层 add_header 规避，不动代码）；全站 HTTP 明文属环境告警，需 TLS 解决。
3. 不在修复范围的未修项会被主动扫描命中（SQL 注入、错误信息泄露、上传限制）：复扫前先修或确认接口已限管理员，否则复扫仍带高危。
4. 扫描前准备：给专用账号并临时调高登录失败阈值（锁定会打断扫描流程）、说明验证码一次性机制、配置 SSRF 内网白名单、先执行 SQL 迁移，否则制造假故障被当成功能缺陷。

## 12. 修复后功能联调：@ss.hasRole 403 排查

1. 用户报「账号有 admin 角色仍被注解拦截」时先看登录响应 JSON 的 roles 字段：null 即登录装配缺失——createLoginSession 历史上只装 permissions 未装 roles，首个 hasRole 注解上线才会暴露；修复为在 LoginService.createLoginSession 里 `roleService.getRolesByUserId(userId)` → `RoleDO::getRoleKey` → 过滤非空 → `loginUserInfo.setRoles(...)`（与 permissions 同源同模式），role code 以初始化 SQL/实际库为准；编译验证后等用户实测确认再提交。
2. 登录响应有 roles 但注解仍 403：按链路逐环核验——setRoles 必须在 resetAccessToken 之前、buildCacheUser 的 BeanUtils.copyProperties 全字段拷贝含 roles、Redis 反序列化回 LoginUser、TokenAuthFilter 写入 SecurityContext、SecurityUtils.getLoginUser() 从 principal 读。链路无缺口时唯一常见解释是旧会话：roles 是登录时刻写入的快照，修复部署前签发的 token 不重新登录一直是空集，绝对有效期内不会自愈。
3. roles 修复连带恢复其他 `loginUser.getRoles().contains("admin")` 旁路（如数据源归属校验 admin 直通），回归时一并覆盖。
4. 提交前敏感值 grep 限定在本次 diff 新增行（核对 `git diff` 输出），全文件扫描会命中存量合法代码造成误判；两轮复核结论写明每处命中的归属（新增行/存量代码）。
5. 用户报「修复后仍 403」先核对失败请求用的 token 与重新登录签发的是否同一枚——前端未彻底退出重登、拿旧 token 继续调用是高发场景，旧会话的 roles 快照仍是空集；链路核实无误后让用户在 `SecurityFrameworkService.userHasAnyRoles` 内断点看 `getLoginUser()` 与 `getRoles()`——在 controller 方法体断点只能证明方法体时刻的上下文，不能证明注解求值时刻。报错从 403 变成下一环节的异常即说明本关已过，逐关推进。

## 13. 修复后功能联调二：DO 缺字段导致的静默插入失败

1. 控制台出现 SQL 插入异常（如 `Field 'xxx' doesn't have a default value`）但业务接口正常返回时，先查落库调用是否被切面 try-catch 吞掉——吞掉意味着审计/日志类记录一直在静默丢失，历史缺口不可恢复，汇报中单列这一事实。
2. 根因按 MyBatis-Plus 机制判定：DO 实体缺该字段时 INSERT 动态 SQL 直接省略该列，MetaObjectHandler 的 strict 填充对不存在的 setter 不生效；目标列 NOT NULL 无默认值即插入失败。
3. 修复：DO 补上字段并按项目内其他 DO 的写法加 `@TableField(fill = FieldFill.INSERT_UPDATE)`，由既有 MetaObjectHandler 自动填充，不改 DDL；影响面按注解全部使用点清点（如 @AuditLog 的全部端点）并汇报。
