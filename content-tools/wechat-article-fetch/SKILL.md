---
name: wechat-article-fetch
description: 抓取微信公众号文章（mp.weixin.qq.com）全文纯文本。触发：用户发微信文章链接要总结/提取正文、web_fetch 对微信链接返回空内容。
---

# 抓取微信公众号文章全文

readability 类抽取器对 mp.weixin.qq.com 通常返回空（正文在 `id="js_content"` 的富 HTML 里），不要反复重试 web_fetch，直接走下面的主路径。

## 步骤

1. **下载 HTML**（需要浏览器 UA，否则拿不到正文页）：
   ```powershell
   curl.exe -sL -A "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36" "<文章URL>" -o wx_article.html
   (Get-Item wx_article.html).Length
   ```
   检查：文件应达 MB 级；只有几十 KB 说明拿到的是验证/拦截页，换 UA 或直接给用户报错。

2. **提取元信息与正文**（PowerShell，同一进程内完成）：
   ```powershell
   $html = Get-Content wx_article.html -Raw -Encoding UTF8
   $title  = [regex]::Match($html, '<span class="js_title_inner">([\s\S]*?)</span>').Groups[1].Value.Trim()
   $author = [regex]::Match($html, 'id="js_name"[^>]*>([\s\S]*?)</a>').Groups[1].Value.Trim()
   $content = [regex]::Match($html, 'id="js_content"[^>]*>([\s\S]*?)<script').Groups[1].Value
   ```

3. **去标签转纯文本**：`<br>`、`</p>`、`</section>`、`</li>` 替换为换行；其余 `<[^>]+>` 删除；`[System.Net.WebUtility]::HtmlDecode` 解码；连续空行压成一个。

4. **落盘与验证**：`Set-Content -Encoding UTF8` 写 txt；行数 ≥30 且含正文句子才算成功。行数极少说明正文是图片（长图文章），改告知用户需截图方案而不是硬解析。

5. **清理**：用完删除临时 html（体积 MB 级），保留 txt 作为取证归档（如项目 `docs/research/`）。

## 注意

- 若下游只需文章要点，全文 txt 即可；蒸馏/PRD 类任务把 txt 归档进项目目录并在文档里引用路径。
- raw.githubusercontent.com 在本机网络可能不通（node fetch/Invoke-WebRequest/curl 均失败），拉 GitHub README 走 web_fetch blob 页面；api.github.com 用 node 带 User-Agent 可靠。