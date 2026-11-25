---
name: frontend-ui-debug-cdp
description: 复现用户 UI 截图、排查布局塌陷/畸形、登录态页面诊断截图时读。系统 Chrome+CDP+Playwright 产出截图与 DOM 诊断。
---

# 无头浏览器 UI 实测（系统 Chrome + CDP + Playwright）

## 适用
用户发来 UI 畸形截图、需要登录态页面截图、或纯读代码无法定位的渲染问题。先在真实浏览器复现，再改代码；截图与 DOM 数据是验收证据。

## 环境准备（一次性）
1. `npm i -g playwright-core`；`npm root -g` 记录全局路径，诊断脚本用绝对路径 require 它。
2. 用系统 Chrome：`C:\Program Files\Google\Chrome\Application\chrome.exe`（受限网络下载 Chromium 会失败，不依赖）。

## 启动与诊断同一条 exec
Chrome 独立进程可能活不到下一次工具调用（会话回收/内存压力被杀）：把「启动 Chrome → 等 4s → node 诊断脚本」写进同一条命令。重新进入对话续跑时先探活 `netstat`，死了就重启。

```powershell
Start-Process -FilePath "C:\Program Files\Google\Chrome\Application\chrome.exe" -ArgumentList "--headless=new","--remote-debugging-port=9223","--user-data-dir=<temp>\ui-debug","--window-size=1440,900","--no-first-run","about:blank"
```
就绪判定：`(Invoke-WebRequest http://127.0.0.1:9223/json/version -UseBasicParsing).StatusCode -eq 200`。

## 诊断脚本要点（写 .cjs 文件执行，不内联）
- 连接：`chromium.connectOverCDP('http://127.0.0.1:' + process.argv[2])`；复用 `browser.contexts()[0]`；端口作为 argv 传入，不在脚本里写死。
- 登录模态框用 placeholder 精确选择器（如 `input[placeholder="用户名或邮箱"]`）；禁止 `page.locator('input').first()`——会命中隐藏的 file/checkbox 输入，fill 陷入 "element is not visible" 重试直至超时。
- 挂 `page.on('console')` 与 `page.on('pageerror')` 收集器，前端报错与截图一起取证。
- 布局塌陷类问题先跑 DOM 结构诊断再截图：
  - 各区块 `getElementById` 的 `getBoundingClientRect()`（top/left/height）：left 或 top 异常 = 元素叠放/脱离容器；
  - 父链遍历（while parentElement 收集 tagName.className）与健康区块对比：父容器少一层 = 模板 `</div>` 提前闭合的指纹；
  - `waitForSelector('#目标id', {timeout:25000})` 后再取数据：Vite 冷编译时 networkidle 不可靠。
- 截图前 `el.scrollIntoView({block:'start'})` 定位目标区块；`page.screenshot({path})` 落 tmp 后复制进工作区 media 目录才能 view_image（tmp 不在允许目录）。

## 登录态截图：临时用户法（无管理员口令时）
拿不到管理员口令、但目标页只需普通登录时，不要靠猜密码或反复试登录（会触发限流/顶号）：
1. 用公开的注册接口建一个临时用户，密码随机生成并留在内存/临时文件。注册响应 HTTP 200 也可能是业务失败（`R` 包装把业务错误也包成 200），必须解析 body 的 `code` 确认为 200。
2. 在页面内注入会话，避开登录弹窗：`await page.evaluate(async (body) => { const r = await fetch('/api/auth/login', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)}); return r.json(); }, creds)`，成功后把 `token/refreshToken/user` 写进 `localStorage` 对应键，再 `page.reload()`。
3. 截图完成后删掉临时用户及其 token 记录，释放会话名额。
4. 目标页限管理员、普通临时用户被拦时，不要直改数据库密码来获取登录态——那是对真实系统的危险操作。改用测试环境专用账号，或向系统管理员申请临时账号。

### 临时凭据替换的还原纪律（通用铁律）

任何「备份原值 → 写入临时值 → 用完还原」的验证流程（临时账号、临时配置、临时开关）都适用：

1. **原始值一次性锚定**：首次备份写入固定路径，此后永不覆盖；每轮还原一律从该文件取值，核验标准是「当前值 == 原始文件值」而非「当前值 == 本轮备份」。
2. **连续验证复用同一临时值**：多轮验证复用同一临时凭据，第一轮写入、中间轮直接使用、末轮还原一次；避免每轮随机新值层层叠加。
3. **链式污染不可自愈**：某轮把错误值当作「备份」存进去后，此后每轮「当前值==备份」核验都自洽通过，但原值早已丢失——自洽核验发现不了链污染。链已断裂时主动向用户披露，请用户重置。
4. **还原必须放在 finally**：失败（超时/401/脚本 FATAL）往往发生在写入之后、还原之前，还原步骤不可依赖流程正常走到末尾。
## 收尾
`Get-CimInstance Win32_Process -Filter "Name='chrome.exe'"` 按命令行含调试 `--user-data-dir` 过滤，逐实例 Stop-Process，防残留进程吃内存。