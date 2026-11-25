---
name: frontend-vuln-scan
description: "前端漏洞扫描/依赖审计：audit 依赖+源码模式扫描（加密/XSS/密钥/token），产出分级清单与前后端联动修复计划。触发：前端漏洞扫描、前端安全隐患排查。"
---

# 前端漏洞扫描（依赖 + 源码）与联动修复计划

产出：依赖漏洞总览（全量 vs 生产）、critical/high 明细与真实生效判定、源码层发现、与后端修复计划对齐的分批修复计划，落盘 `<workspace>/前端漏洞扫描报告.md`。

## 0. 漏洞清单来源（在线文档）

1. 漏洞清单若以在线表格等在线文档链接给出，直接用带登录态的浏览器（browser 工具 `profile="user"` 或已连接的扩展）打开读取，不要先试 web_fetch——在线表格是登录态+JS 渲染页面，web_fetch 只返回空内容，白耗一轮。
2. 浏览器各 profile 都 attach 失败时，把报错里的一次性手工步骤原样报给用户（Chrome 开远程调试并保持打开、或确认扩展弹出层显示 Connected），不要用 exec 手动拉起 Chrome 绕路——实例可能立即退出且不受 browser 工具管理，拿不到它期望的 DevToolsActivePort。
3. 拿到表格数据后，先按项目维度拆分漏洞条目再进入第 1 步的环境探测；扫描结果表通常一个工程一段，逐行核对所属仓库，避免把 A 工程的依赖漏洞记到 B 工程头上。

## 1. 环境探测

1. 读 `package.json`：包管理器（有 `pnpm-lock.yaml` 用 pnpm）、框架与版本、dependencies / devDependencies 全量。
2. 记录基线：`git -C <repo> log -1 --date=iso --pretty=format:"%h %ad %s"` 与 `git -C <repo> branch --show-current`。
3. 多包结构看锁文件 importers：`grep "^  <name>:" pnpm-lock.yaml`。锁文件里可能有已无 package.json 的残留子包，先记下。

## 2. 依赖审计（两轮）

1. 全量：`pnpm -C <repo> audit --registry=https://registry.npmjs.org --json > audit.json`
   - 公司 Nexus 私服未配 Lifecycle/Firewall 时 audit 端点返回 400（`Nexus Lifecycle or Nexus Firewall must be configured`）；加 `--registry=https://registry.npmjs.org` 用官方源重试。私服报错不代表无漏洞。
2. 生产：`pnpm -C <repo> audit --prod --registry=https://registry.npmjs.org --json > audit_prod.json`
   - 生产树常被构建插件污染（`vite-plugin-*` 放在 dependencies 会把 vite/rollup/postcss/sass 拖进生产链）；报告注明这一点，两个数字都列。
3. 解析：`python -X utf8 <skill>/scripts/parse_audit.py <audit.json>`，输出严重级别分布 + critical/high 明细（含路径与修复版本）。
   - PowerShell `Out-File -Encoding utf8` 写出的 JSON 带 BOM，Python 读取必须 `encoding="utf-8-sig"`，否则报 `Unexpected UTF-8 BOM`。

## 3. 判定 critical/high 是否真实生效

1. 解析路径：audit 路径形如 `.>a>b>c`（根项目）或 `screen>next`（lock importer 名）。路径首段不是根包名时，去锁文件找该 importer 的声明。
2. 查安装事实：`Test-Path <repo>\node_modules\<pkg>\package.json`，并读版本。未安装 = 锁文件残留，标「死依赖需清理」，不算运行时风险。
3. 分类写报告：直接生产依赖且代码 import → 运行时；构建插件链（vite/rollup/postcss/sass）→ 构建期；残留 importer → 清理项。三类分开。
4. 升级目标取 advisory 的 patched_versions；同一包多条 advisory 取最大版本。

## 4. 源码模式扫描（PowerShell）

1. `Get-ChildItem -Filter` 只接受单个字符串；多扩展名用 `-Recurse -Include *.js,*.vue,*.ts`，否则报「无法将 System.Object[] 转换为参数 Filter」。
2. 加密：`Select-String -Pattern "crypto-js|CryptoJS|mode\.ECB"`。ECB 模式与硬编码密钥是最高优先级跨端问题。
3. 密钥来源：扫 `env/` 与 `.env*`：`Select-String -Pattern "(secret|key|password|CRYPTO)"`。前端密钥随 bundle 下发、必可被提取，报告写明该事实，不要当作「已加密保护」。
4. XSS：先数 `v-html` 总数，再 `Where-Object { $_.Line -notmatch "iconMap" }` 过滤静态图标映射；只把渲染接口/用户数据的调用点算风险，静态图标映射不算。
5. 动态执行：`-Pattern "\beval\(|new Function\("`。
6. 硬编码凭据：`-Pattern "(secret|apiKey|accessKey)\s*[:=]\s*['\"][A-Za-z0-9+/=_-]{8,}['\"]"`；PowerShell 里正则用单引号传入，双引号会二次转义。
7. token 存储：grep `persist:`（pinia persist）与 `localStorage` 读 accessToken。`persist: true` = token 明文落 localStorage，列中危并给 httpOnly Cookie / 短 token + refresh 替代方案。
8. 每条扫描都要给覆盖面结论：src 内硬编码密钥 0 命中、eval 0 处这类「无风险」结果也要写进报告，证明扫描不是漏项。

## 4b. 客户端进阶攻击面（原型污染 / DOM clobbering / postMessage / SW）

常规扫描之外，对管理后台类工程补扫以下模式；每条同样要报「0 命中」结论。

1. 原型污染：`Select-String -Pattern '(__proto__|constructor\s*\[|\.prototype\s*\[)'`，并定位对用户可控 JSON 递归合并的工具函数（`deepMerge|deepClone|merge\(` 定义点）。命中后追查该函数是否处理接口响应/路由 query：用户可控键名可达 `__proto__` 即风险，gadget 链看下游是否读 `Object.prototype` 上的敏感属性。
2. DOM clobbering：`document.(getElementById|getElementsByName|querySelector)` 与 `window.<名>` 全局读取配对——命名元素（id/name）会遮蔽 window 属性，公共脚本把 `window.<名>` 当程序对象用时即被页面内容注入污染。重点扫跨页面共享的公共脚本。
3. postMessage：发端 `postMessage\(`，收端 `addEventListener\(['"]message`——收端必须校验 `event.origin`（白名单比对，非 truthy 判断）；`targetOrigin` 写 `'*'` 且携带 token/用户数据列高危。
4. Service Worker / WebSocket：`navigator\.serviceWorker\.register` 的 URL 必须同源（跨域 SW 可劫持页面全部流量）；`new WebSocket\(` 检查 wss 与 token 传递方式（query 传 token 会进访问日志）。
5. 链接安全：`target=["\']_blank` 的 `<a>` 缺 `rel="noopener noreferrer"` 列低危（reverse tabnabbing）；`javascript:` 协议 URL 出现在路由跳转/拼链接处即报。
6. XS-Leaks 类（frame 计数、错误页差异枚举、搜索 oracle）grep 探测不了：在报告「需人工评估」节列出候选面（导出/搜索/错误页），只列证据不判定。

报告要求：4b 各条与第 4 节同格式——模式、命中 `文件:行`、判定（运行时/静态/无风险）、修复建议；修复建议写 Vue 层等价方案（如 `:href` 绑定替代拼接链接、收端 origin 白名单常量）。

## 5. 联动修复计划

1. 与后端扫描报告（sonar-report-audit 产物）用同一批次编号 P0/P1/P2。
2. 前后端共享协议的加密改动（后端注释声明与 CryptoJS 对齐、或同算法同模式）标「同窗口发布」：前端 `<file>:<line>` 与后端 `<file>:<line>` 成对列出，附双读兼容期方案。单端先改会断登录/加解密链路。
3. 批次顺序：P0 联动（加密协议 + 密钥管理）→ P0 依赖（生产链 critical/high）→ P1 工具链（`pnpm.overrides` 收敛传递版本、构建插件移 devDependencies、清理 lock 残留 importer）→ P2 加固（token 存储、CI `pnpm audit --prod --audit-level=high` 门禁）。
4. 验收：`pnpm audit --prod --registry=https://registry.npmjs.org` 复扫 critical/high 归零或书面豁免；`pnpm build:prod` 与 `pnpm lint` 通过；加密链路前后端联调。

## 检查点

- 全量与生产两轮 audit 数字都拿到并写入报告。
- 每条 critical 有「运行时 / 构建期 / 残留」判定与依据（node_modules 存在性）。
- v-html 过滤后剩余动态渲染点逐条列出或为 0。
- 报告落盘，P0 联动项前后端文件成对出现。
