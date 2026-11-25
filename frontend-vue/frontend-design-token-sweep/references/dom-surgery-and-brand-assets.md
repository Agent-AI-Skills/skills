# 脚本化 DOM 区块改精度 + 品牌资产（Logo/favicon）落地

## A. 按块删除/替换模板与 CSS：必须先立安全闸

改 `<div>` 块、组件模板段、SCSS 规则块时，**不要靠文本锚点或「第一个同名闭合标签」**——Sibling 区块（如 tools-grid 与紧邻的 pending 卡片）会混入，造成整页结构被删。实测有效做法：

1. **定位**：从起始行起做深度计数。
   - HTML/Vue：`<div[\s>]` 深度 +1，`</div>` 深度 -1，归零即该块闭合。
   - SCSS/CSS：`{` +1、`}` -1，归零即规则块结束（能跨嵌套 SCSS）。
2. **写盘前打印待删清单**（行号 + 原文）并人工/规则核验，确认只含目标内容。
3. **安全闸硬条件**（任一不满足立即 `process.exit(1)`，绝不写盘）：
   - 待删内容**必须**含目标特征类名（如 `tool-card` + `tool-desc`）；
   - 待删内容**不得**含相邻区块特征（`console-card` / `pending` 等）。
4. 校验 `git diff --stat`：删除+新增行数量级与预期一致；LF 主导文件回写后 CRLF 计数应与改前相同。

> 为什么值得这么重：实测一次安全闸拦下了「按 CRLF 切分 LF 主导文件」导致的整个模板折叠成一行；无安全闸时这会直接写盘毁掉组件。

## B. 品牌 Logo 落地为可用资产

### 概念必须先渲染再给人看
写 SVG 是「闭眼画画」。任何 Logo 概念先出图，肉眼过一遍再呈现：
- 多方向对比页（每方向：大尺寸 + 64/40/24/16px 阶梯 + 深色反白 lockup），用 `C:\Program Files\Google\Chrome\Application\chrome.exe --headless=new --screenshot=... --window-size=... --force-device-scale-factor=2 file:///绝对路径.html`；
- 16px 单独做像素压力测试：真实 16px + 8× `image-rendering:pixelated` 放大并排；
- 小尺寸不可辨是常态（细节型标志在 16px 会丢），标准解法是提供**无细节的 favicon 简化版**，不是删掉细节。

### 几何与具象都被否定时，转文字标识
几何标（四格/取景框/字母 G）被连续否定时，别继续在几何里微调参数。先转具象 + 文化母题（如「格物致知」→ 竹节即「格」→ 熊猫持竹），主动避开对话气泡、机器人头、星形闪光等陈词。
具象也被全部否掉（「都太丑」）、用户又强调要「具象化」时，第三条路是**文字本身当标志**：中文字标 / 印章 / 书法字标。参考图里出现印章、竖排字、红墨对比、胶片环字这类构图时，直接按参考图的构图语言出 3–6 个候选，每轮渲染成图给人选字母，别在抽象几何里死循环。
用户提供了参考图时，**参考图就是规格**：按它的构图、字重、配色关系复刻，不要用 `logo-design` 的 `--industry --summary` 品类惯例替代看图；评审只看图，不看你对品类的推理。

### 交付前机器审计
`python <logo-design>/scripts/svg_audit.py x.svg` 追到 100/100、零 WARN 再交付。常见 WARN 与修法：
- `white-knockout`：白色是画上去的，反白/单色版会破 → 改 `fill-rule="evenodd"` 真实镂空（脸盘、眼孔、字母孔）。
- `near-miss-angle`：±12°、-18° 等脏角度 → 归零或走 45° 正转。
- `off-centre-x/y`：装饰偏置导致重心偏移 → 改对称，或有意光学居中并在文案说明。
- `strokes`：描边改实心轮廓（双圆 evenodd）在小尺寸更可预测。

## C. SVG → favicon PNG（Chrome 正确姿势）

`export_variants.py --png` 在无渲染后端时会静默跳过并**保留旧 PNG**（旧品牌残留在浏览器标签页）。用系统 Chrome 补渲染：
1. `favicon.svg` 只留 `viewBox`，**去掉固定 `width/height`**；固定 256 的 SVG 在 16×16 视口会溢出，截出的是黑角残影。
2. 写 `favicon-src.html`：body flex 居中、背景透明、内嵌同一 SVG（viewBox 自适应）。
3. 每档渲染进同一条命令：
   ```powershell
   & $chrome --headless=new --disable-gpu --default-background-color=00000000 `
     --screenshot="...\favicon-$sz.png" --window-size=$sz,$sz --hide-scrollbars `
     "file:///D:/.../favicon-src.html"
   ```
4. **必须目视验证 PNG**（`view_image`）；大小正常不等于内容正常（坏图曾只有 88 B 黑角）。
5. `index.html` 里 SVG 声明置顶、旧 PNG 兜底在后；用 `page.evaluate(() => [...document.querySelectorAll('link[rel*=icon]')].map(l=>l.getAttribute('href')))` 核对全部生效。

## D. 设计令牌改动与页面视觉改动分开提交
用户常要求「先提交令牌防污染」。还原页面级 Logo/视觉改动、只保留令牌 diff 时，用 `git show HEAD:<path>` 取回原模板+CSS 整块（按行定位 splice），别手拼中文锚点；提交字节级核验后，再单独一笔接品牌资产。

## E. commit message 里的十六进制色值会被脱敏毁掉
写中文 commit message 文件时，包含 `#3370FF` 这类十六进制色值的行会被脱敏层替换成占位符，落盘的 message 里是坏文本。message 里写颜色相关内容时用中文数量词（「十级色阶」「七档阴影」）代替具体 hex 值；写完立即 grep 文件确认无占位符残留再 `git commit -F`。

## F. GitHub 品牌交付导出（头像 / README banner / 媒体指令）

用户要「最新 logo 图片」上 GitHub 时，先盘点存量资产再交付，按以下顺序：

1. **存量资产先查陈旧**：docs/、public/ 下的旧 banner/favicon 用 mtime + view_image 目视核查设计年代——改版前的旧设计常残留在展示位置（实测 docs/banner.png 残留熊猫改版前的旧 G 形设计，README 引用它就会展示旧 Logo）。
2. **view_image 只读工作区**：仓库路径直接查看会被拒（不在允许目录）——先把资产拷进工作区 assets 目录再查看/交付。
3. **repo 头像 PNG（512×512 透明底）**：Playwright `page.setContent` 内嵌 SVG 并用内联 style 缩放到目标尺寸，`locator('#box').screenshot({ omitBackground: true })` 精确裁形；GitHub 头像需 Settings 手动上传（无 API），512×512 符合其建议尺寸。
4. **README banner（1200×300 lockup）**：标记（同 SVG 内联缩放）+ 字标 + 副标题横向排版，白底非透明；存量旧 banner 直接替换文件或让用户手动上传。
5. **交付用 `MEDIA:` 指令逐文件输出**（一行一文件），并附逐文件的 GitHub 用途映射表（头像 / banner / 无需更换项）。
