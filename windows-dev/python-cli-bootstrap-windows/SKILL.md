---
name: python-cli-bootstrap-windows
description: "Windows 开工 Python CLI 项目。触发：新 Python 项目开工、装 ffmpeg 卡住、print ✅ 报 UnicodeEncodeError、写 doctor 自检。产出：骨架/venv/ffmpeg/GBK 修复/git 身份/doctor。"
---

# Windows Python CLI 项目开工

## 1. 仓库骨架

- 先查占用：`Test-Path <PROJECTS_DIR>\<name>`，为 false 才建。
- 目录：`src/<pkg>/`（加 `__init__.py`）、`docs/plan/`、`docs/research/`。
- `git init -q` 后立即写**仓库级**作者身份（全局可能未配，漏写会导致 commit 身份缺失）：
  ```powershell
  git config user.name "<YourName>"; git config user.email "<you@example.com>"
  ```
- workspace 侧立项文档（PRD/research）用 `Copy-Item` 迁入 `docs/`，源文件保留在 workspace 项目子目录。
- 基础三件：README（当前阶段声明+特性规划）、requirements.txt、.gitignore（`.venv/ __pycache__/ data/ *.pyc`，加 `build/ dist/ *.egg-info/`——`python -m build` 打包后必生成 build/，漏加会在首次打包时整目录误提交）。二进制与大文件不入仓（推 GitHub 前置条件）。

## 2. venv 与依赖

```powershell
python -m venv <PROJECTS_DIR>\<name>\.venv
.venv\Scripts\python.exe -m pip install --quiet --upgrade pip
.venv\Scripts\python.exe -m pip install --quiet <deps>
```
- 验证：`.venv\Scripts\python.exe -c "import <关键包>;print('OK')"`。
- 装带二进制的依赖优先走 pip，本机 pip 速度快。
- `py_compile` 只查语法不查名字解析：重构或删除代码后必须跑真实入口（doctor / CLI 子命令）验证，`NameError` 类错误（未导入的函数、被误删的变量）编译全过、运行才炸——实测 doctor 缺 getenv 导入、切片循环缺 ff 变量，py_compile 均通过。
- 整文件重写（`write` 全量覆盖）后必须核对函数定义数量：`Select-String -Path <file> -Pattern '^def <name>' | Measure-Object`。重写常丢掉此前分批编辑追加的函数，或与残留旧版并存成重复定义；Python 里重复定义能跑（后者静默覆盖前者），丢函数要到运行才炸 NameError。发现重复删旧留新，一次清零。

## 3. ffmpeg：pip 路线，不走下载

- 不从 gyan.dev 直下静态包（限速 ~18KB/s，几分钟只拉几 MB），也不 winget 拉同源（非 TTY 下无输出静默卡住；判断卡没卡看 `%TEMP%\WinGet` 目录体积，卡死 kill 换路线）。
- 正解：`pip install imageio-ffmpeg`（半分钟内完成），二进制路径用 `imageio_ffmpeg.get_ffmpeg_exe()` 取——文件名带版本号（如 `ffmpeg-win-x86_64-v9.0.2.exe`），`shutil.which("ffmpeg")` 找不到它。
- 项目内封装 resolver，查找顺序：环境变量（如 `APP_FFMPEG`）→ 系统 PATH → imageio-ffmpeg。
- imageio-ffmpeg **不含 ffprobe**：读 WAV/媒体时长这类需求用标准库（如 `wave` 的 `nframes/framerate`），不要假设 ffprobe 存在再去装系统依赖。

## 4. 控制台输出（GBK 坑，双侧修复）

Windows 控制台默认 GBK，print ✅/❌/表格线直接 `UnicodeEncodeError`；且只修 Python 侧在 exec 管道下仍会乱码（✅ 显示成「鉁�」= UTF-8 字节被 GBK 读）。双侧都要修：

**Python 侧**（封装成 `console.py: setup_console()`，所有 CLI 命令入口第一行调用）：

```python
import ctypes
if sys.platform == "win32":
    ctypes.windll.kernel32.SetConsoleOutputCP(65001)
    ctypes.windll.kernel32.SetConsoleCP(65001)
for s in (sys.stdout, sys.stderr):
    if hasattr(s, "reconfigure"):
        s.reconfigure(encoding="utf-8", errors="replace")
```

**读侧**（通过 PowerShell exec 管道运行并查看输出时，命令开头加）：

```powershell
[Console]::OutputEncoding=[System.Text.Encoding]::UTF8
```

验证：CLI 打印含 ✅ 的行在 exec 管道输出中逐字正确。

## 5. 配置读取三层：进程环境 > 项目 .env > 用户注册表

长驻父进程（如网关）不感知新 setx 的用户环境变量；封装 `envkeys.getenv()` 统一读取：进程 `os.environ` → 解析仓库根 `.env`（UTF-8、支持注释/引号/行内注释，读一次缓存，提供 `reload_dotenv()`；不装 python-dotenv）→ `winreg` 查 `HKEY_CURRENT_USER\Environment`。数据库密码、API Key 一律走这条链路；`.env` 入 .gitignore，模板写 `.env.example`（占位符用 change-me，不放真实密钥）。

## 6. doctor 自检命令模式

新 CLI 项目的第一个交付物是 `doctor` 自检，后续每个开发批次先跑它确认环境。

- 结构：装饰器注册检查项到 `CHECKS` 列表，每项返回 `(ok, detail, hint)`；遍历打印 `✅/❌ name detail`，❌ 追加「修复提示」，退出码 0/1。
- 检查项覆盖：Python 版本下限、ffmpeg（经 resolver）、外部工具（`shutil.which` → venv `Scripts/` 目录两路找）、关键包 import、API Key 环境变量（缺失项标注哪个阶段才真正需要，不阻塞早期阶段）。
- 验收：doctor 首跑除预期未配置项外全绿。
- 检查项读 Key/配置一律走统一 getenv 链（进程环境 → .env → 注册表），禁止直接 `os.environ.get`：统一读取是后加的抽象时，早期写的检查代码最容易漏改，pip install 后用户环境没有仓库 .env 副本时直读会误报未配置。

## 7. 开发中文件编辑的恢复规则

- 小改动用唯一短锚点 edit；一次失败后先读目标文件再修，不凭记忆连续重试长 `oldText`，避免把同一文件的多个未落盘改动混在一批。
- `apply_patch` 对仓库外绝对路径报沙箱越界时，改用 `read` 取目标文件、`edit` 用精确片段替换；确需整文件重写才用 `write`，不要为绕过路径限制改项目位置。
- 含 JSON/正则/中文标点的脚本编辑失败时，先区分是工具 JSON 转义错误还是文件锚点不匹配；前者缩短参数重发，后者读原文取锚点，不混用两种修法。
- PowerShell 里用 `[System.IO.File]::ReadAllLines/WriteAllLines` 等 .NET API 做行级文件手术时路径必须绝对：.NET 相对路径按进程 CWD（OpenClaw workspace）解析，不跟随 shell 的 `cd`；流程是绝对路径 `ReadAllLines` 取原文 → 按行号切片 → `WriteAllLines` 写回（UTF-8 无 BOM 编码器）。



## 8. 提交纪律

每批次完成不自动 commit，等用户确认后再提交（全局铁律）；首次 commit 前 `git status` 核对应提交清单，`.venv` 必须被忽略。