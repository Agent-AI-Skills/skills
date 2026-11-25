---
name: "image-pdf-reading"
description: "读取图片型/扫描件 PDF（无文本层）：pymupdf 渲染页面为 PNG + view_image 分批视觉转录。触发：PDF 文字提取为空或每页仅几十字符、简历/证书/扫描件等整页文档批量转录、pdf 分析工具报 PDF model returned no text、文本层混 HTML 标签的报告类 PDF。SonarQube/静态扫描报告等有文本层的 PDF 不适用本流程，直接读文本。"
---

# 图片型 PDF 读取（渲染 + 视觉转录）

扫描件、纸质简历拍照转 PDF 等没有文本层的文件，文本提取只得每页 20-40 字符；pdf 原生分析工具也可能整批报 "PDF model returned no text"（2026-10-23 实测 13 份简历 6 次模型尝试全失败）。**不要在失败路线上反复重试，直接走「提取探测 → 渲染 → 视觉转录」**。

1. **提取与探测（一次完成，区分文本型/图片型）**——`-X utf8` 防 GBK 控制台问题；PS 双引号内多行 `-c` 脚本实测可用：
   ```powershell
   python -X utf8 -c "
   import pymupdf, os, glob
   out = r'<目录>\_extracted'
   os.makedirs(out, exist_ok=True)
   for f in glob.glob(r'<目录>\*.pdf'):
       doc = pymupdf.open(f)
       text = ''.join(p.get_text() + '\n' for p in doc)
       name = os.path.splitext(os.path.basename(f))[0]
       open(os.path.join(out, name + '.txt'), 'w', encoding='utf-8').write(text)
       print(name, len(doc), len(text))
   "
   ```
   - 字符数/页 <100（常见恰 20-40，只有换页符）= **图片型** → 走第 2 步；数百字符以上的文本型直接用 .txt，**比视觉识别更准，不渲染**。
   - 版本注意：新版用 `import pymupdf`，`fitz` 已弃用。
2. **渲染**：`pymupdf.Matrix(2.2, 2.2)`，A4 页 ≈1310×1853 px，拍照/扫描件正文均可转录；PNG 命名 `<名>_p<页码>.png`，**放 workspace 内**子目录——view_image 对 D:\、%TEMP% 等一律报 not under an allowed directory，workspace 内实测可读。
3. **视觉转录**：view_image 每批 **4-5 页**（同一份多页简历的各页放同一批），prompt 要求「逐份完整转录、保持原结构、不遗漏技术关键词与数字指标」。
4. **增量落盘**：每批转录完**立即**把该批结构化笔记写入 md（量大可拆 part 文件，最后不需要合并也能按人/按件检索）——长任务跨批次上下文可能丢失，落盘后已识别内容不丢。
5. **收尾核对**：笔记覆盖的文件数与页数 = 第 1 步探测清单；图片型无「渲染了但没转录」的遗留页，文本型确认 .txt 内容已进入笔记。

完成标准：每份 PDF 页数 = 已转录页数；全部分件在笔记中有对应小节。
