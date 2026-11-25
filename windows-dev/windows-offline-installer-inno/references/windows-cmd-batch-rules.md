# Windows .cmd 备用脚本与 .ps1 生成脚本规则

用于安装器备用入口、一键启动脚本、安装向导等 `.cmd` 产物，以及生成这些产物的 `.ps1` 脚本。

## 1. 写 .cmd 文件

1. 用 GBK(cp936)+CRLF 且无 BOM：

```powershell
$gbk = [System.Text.Encoding]::GetEncoding(936)
$content = $content -replace "`n", "`r`n"
[IO.File]::WriteAllText((Resolve-Path $p), $content, $gbk)
```

2. 用 `[IO.File]::ReadAllBytes((Resolve-Path $p))[0..3]` 验证开头是 `64,101,99,104` 且没有 `239,187,191`。
3. 不要在 `.cmd` 中写 `chcp 65001`；UTF-8 多字节字符会让 cmd 按 GBK 字节偏移解析时把行碎片当命令。
4. 用 `cmd /c <script.cmd>` 真实执行验收，不用 PowerShell 管道喂输入；读侧中文乱码只影响查看，写侧编码错误才会让脚本执行失败。

## 2. 写生成脚本的 .ps1 文件

1. 写 UTF-8 BOM，前三字节应为 `239,187,191`；PowerShell 5 无 BOM 时按 GBK 读中文会破坏 here-string。
2. 用绝对路径读写文件，`.NET` 方法的 CWD 不跟随 PowerShell `Set-Location`。
3. 用 `powershell -NoProfile -ExecutionPolicy Bypass -File <abs-path.ps1>` 实跑生成脚本。

## 3. cmd 语法

1. `if (...)` 块里的 `echo` 行不要含未转义半角括号或行尾 `)`；把提示里的括号改成全角或移出块。
2. 只有在脚本确实使用 `!VAR!` 延迟变量时才写 `setlocal enabledelayedexpansion`；启用时删掉所有字面 `!` 提示，因为 `echo [!]` 会被吞成 `[]`。不用延迟变量时写 `setlocal`。
3. 组件勾选逐项问 Y/N：

```cmd
choice /c YN /n /m "安装知识库组件? [Y/N]: "
if not errorlevel 2 set "SEL_KB=1"
```

4. 端口监听判定用两级管道：

```cmd
netstat -ano | findstr ":8600" | findstr "LISTENING" >nul 2>&1
```

不要写 `findstr ":8600 .*LISTENING"`，因为 findstr 把空格当多个搜索词的 OR，会匹配任意 LISTENING 行并造成假幂等。

## 4. 安装向导与启动脚本

1. 安装向导按序检查 Python、venv、依赖、`.env`、组件、`doctor`，每步幂等，重复执行不覆盖用户配置。
2. 启动脚本只做环境准备或备用入口；正式安装包的快捷方式应直接指向 `pythonw.exe -m <pkg>.tray`，避免启动阶段出现 cmd 窗口。
3. 启动脚本若保留就绪轮询，用 `curl -s -o nul -w "%%{http_code}"`；批处理里 `%{http_code}` 的 `%` 必须写成 `%%`。
