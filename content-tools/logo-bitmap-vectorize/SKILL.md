---
name: logo-bitmap-vectorize
description: 触发：Logo 位图/印章稿转矢量 SVG、做中文书法字标、渲染 Logo 对比样图供选。产出分层矢量 SVG 与尺寸梯验证。
---

# 位图 Logo 矢量化与中文字标

概念阶段（多方案对比、用户字母选定）用 logo-design / logo-generator skill；本 skill 覆盖「用户选定稿 → 可交付矢量 SVG」的制作。替换到 favicon/托盘/安装器的收口用 frontend-design-token-sweep。

## 1. 概念样图：Chrome 截图对比页

- 概念写成独立 SVG 文件；每轮用一页 HTML 网格展示，每格附 32–48px 小尺寸样张——Logo 会缩到 favicon/托盘，细线和小部件在缩图下是否存活是用户选定依据。
- cairosvg 常缺失；渲染用系统 Chrome：

```
chrome --headless --disable-gpu --hide-scrollbars --screenshot=OUT.png --window-size=W,H --default-background-color=F8FAFC file:///path/page.html
```

- view_image 读不了项目盘路径（如 <PROJECTS_DIR>）：先把 PNG 复制进 ~/.openclaw/workspace 再看。
- 只出样图等用户回字母选定；用户选定前不生成套件。

## 2. 中文字标：禁用 <text> + 系统字体

- `<text>` 依赖系统字体：换机器渲染即变样，黑体字形远逊书法参考——会被评「脱离参考图元素，远不如我提供的logo」。
- 做法：PIL 高位渲染（白底黑字，anchor="mm"）→ `cv2.findContours(RETR_CCOMP)` 追轮廓（含孔洞）→ 轮廓点转 path d，`fill-rule="evenodd"` 让白文自动成孔。
- 书法感字体（Windows 自带）：STXINWEI.TTF（新魏）、simkai.ttf（楷体）；现代对比用 msyh.ttc。
- 用 scripts/glyph_to_svg.py：`char_to_paths()` 返回 (d, w, h)；`glyph_d()` 平移缩放放置。

## 3. 位图稿矢量化（用户选定印章/手绘稿）

用 scripts/vectorize_bitmap.py（红黑双层模板；改阈值适配其它配色）：

1. UP=6 放大后再描摹（UP=3 时 approxPolyDP 会把书法曲线打成多边形碎片——第一版失败根因）
2. approxPolyDP 的 EPS 用绝对小值 0.4（放大坐标系下）；epsilon 随 UP 放大会碎笔画
3. 分色（红黑稿）：红层 `(r>110)&(r-max(g,b)>45)`；黑层 `max(r,g,b)<115`；各自 MORPH_OPEN 3x3 去噪
4. MIN_AREA 分两轮调：先 180 保大件，若「Logotype」类小字母部件断裂降到 90
5. 白文镂空：RETR_CCOMP 层级 + `fill-rule="evenodd"`，不要手动挖孔
6. 在点数组（numpy）上完成平移缩放后再拼 path 字符串——禁止字符串解析自己输出的 path：坐标与命令字母粘连（"M807 584L806"）会让按 token 的解析直接 float 失败
7. viewBox 从源图最大红连通域推导（`cv2.connectedComponentsWithStats` 取面积最大分量，方形裁剪外扩 6px）：不要对红层整层 path 取 bbox——红层常混有字标旁小方块等卫星子路径，包围盒被拉成横版导致整图错位；黑层轮廓只保留中心落在印章矩形内的，排除章外笔画混入
8. SVG 根元素必须带固有 `width`/`height` 属性：Chrome 截图裸 SVG 文件（file:///...svg）时无固有尺寸会按视口默认几何渲染，产物错位裁切；渲染一律用 HTML 包装 `<img>` 并显式指定宽高

## 4. 渲染自查（每次生成后必做）

- 自查页三要素：白底大图、暗底反白行、96/48/32/16px 尺寸梯
- 检查三项：书法笔意是否保留（曲线非折线）、小字母部件是否断裂、暗底上黑层是否需换白
- 失败判据：字形笔画成折线多边形 = epsilon/UP 太小；字母缺失 = MIN_AREA 太大

## 5. 交付

- SVG 放 `assets/logo/final/`；渲染 PNG 留作验证图；矢量化脚本与 SVG 同仓以便复现
- 交付清单必须含每个形态的光栅成品：横版 Logo 单独渲染一张宽幅 PNG（HTML 包装 img 按目标比例铺满再 Chrome 截图），不能只交付方形套件加横版 SVG——README/社交卡的 `<img>` 引用不了矢量横版，缺横版 PNG 时品牌位会一直空着
- 后续收口（favicon.ico/托盘/安装器/前端引用）走 frontend-design-token-sweep