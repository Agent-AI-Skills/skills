---
name: windows-offline-installer-inno
description: "做 Windows 离线 exe 安装器、pythonw 托盘常驻、卸载数据保护、安装包瘦身、组件产出物文案、能力菜单首帧、生成最新版包时读。产出无黑窗、可双击、卸载保留用户数据的 setup.exe。"
---

# Windows 离线安装器（Inno Setup + Python embeddable + 嵌入式服务）

把 Python CLI/服务 + 可选嵌入式数据库打包成普通用户双击即用的 `setup.exe`。
本流程的方法均为真机反复试错后确认，按节执行可一次做对。

## 1. 先定架构：为什么用「离线预装 + 托盘」而非脚本安装

- 目标用户不装 Python/数据库/Docker、不联网 → 安装包必须自包含：Python embeddable + 已预装的 wheels + 数据库 zip + 前端 dist，安装时**只做文件复制、不跑 pip、不联网**。
- 常驻服务用 `pythonw.exe`（无控制台）跑托盘进程，不用 `start.cmd` 当主入口——cmd 窗口会残留，且初始化耗时时窗口一直亮着。快捷方式和 `[Run]` 都直接指向 `pythonw.exe -m <pkg>.tray`。
- 托盘进程自行完成全部引导（起库、建表、起服务、开浏览器、驻留托盘），cmd 脚本降级为备用入口。

## 2. Python 运行时：embeddable + 标准 site-packages 布局

- 下载 python.org 官方 embeddable zip（`python-3.12.10-embed-amd64.zip`，约 11MB），解压到 `stage\python\`。
- `python312._pth` 最小化写三行：`python312.zip` / `.` / `import site`。**不要**在 `._pth` 里列 site-packages 或源码路径。
- 依赖必须用「另一套 Python 的 pip `--target`」预装到 **`stage\python\Lib\site-packages`（标准布局）**：
  ```powershell
  & "<dev-venv>\Scripts\python.exe" -m pip install --upgrade --no-index --find-links installer\wheels --target "$spDir" @corePkgs
  ```
  原因：embeddable 的 `._pth` 不做 `.pth` 扫描，只有标准布局才能让 `site` 处理 pywin32/pystray 等的 `.pth` 引导。
- **应用包直接复制成 `site-packages\<pkg>\`**，与依赖平级。不要用 `*.pth` 指源码目录——stage 布局与安装后布局的相对层级不同，stage 探针通过但安装后必报 `No module named <pkg>`。
- 装完跑导入探针，且探针要含包自身：`<stage-python> -W ignore -c "import <核心依赖>, <pkg>.tray; print('ok')"`。
- 离线 wheels：`pip download --only-binary=:all: --python-version 3.12 --platform win_amd64`；纯源码包（如 jieba）单独用 `--no-deps` 下 sdist，并额外补 `setuptools` wheel（否则 jieba 构建隔离环境找不到 setuptools）。

## 3. 嵌入式 PostgreSQL + pgvector（Windows 唯一可行路径）

- 用 EDB PostgreSQL Windows binaries zip（自带 `include\server` + `lib\postgres.lib`，可直接编译扩展，无需另下源码包）。
- pgvector 官方**无 Windows 预编译**：用 VS Build Tools（MSVC + Windows SDK）+ `nmake /F Makefile.win` 本地编译 `vector.dll`。设置 `PGROOT` 指向解压后的 PG 目录。
- **版本必须匹配**：pgvector v0.8.0 与 PG18 不兼容（`vacuum_delay_point` 签名变更报 C2198），用 v0.8.7+。源码走 `api.github.com/repos/.../tarball/<tag>` 通道（codeload / jsdelivr / ghproxy 常被墙）。
- 产物装入：`vector.dll` → `pg\lib\`；`vector--*.sql` 与 `vector.control` → `pg\share\extension\`（迁移链要全，CREATE EXTENSION 才会校验通过）。
- 真机验证裁剪后的 PG：`initdb` → `pg_ctl -o "-p <port>" -l <log> start` → `psql -c "CREATE EXTENSION vector; SELECT '[1,2,3]'::vector <-> '[1,2,4]'::vector;"` 返回 1。
- **build-stage 里裁掉 EDB 包自带的 `pgAdmin 4` / `StackBuilder`**（GUI 工具，应用不用）：实测 16878 文件/676MB，占全部文件 63%，删后文件数 -75%、安装包 -58%、用户安装 3.3min→69s。同时清 `*.pdb`、`LICENSES.chromium.html`、`__pycache__`。

## 4. 端口与认证：避免占用、免密码

- 嵌入式 PG 端口**动态探测**（如 15499 起），不要写死 15432（常被 Docker Desktop / 本机 PostgreSQL 占用，冲突时应用会误连到别人的库，出现 `relation ... does not exist`）。端口写 `<data>\pg.port`，重启复用。
- 嵌入式单机库只绑 `127.0.0.1`，用 `initdb` 默认 **trust 认证**，全程无需密码管理。
- 后端连接读 `APP_DB_HOST/PORT/USER/NAME`，用 `pg_ctl -D <data>\pg stop -m fast` 停库（别去解析 pg.port 拼 findstr）。

## 5. 禁止一切控制台窗口（两个独立根因）

**根因 A：启动入口是 cmd。** 解决见第 1 节（快捷方式直指 pythonw）。

**根因 B：pythonw 无控制台时，子进程调控制台程序（ffmpeg/yt-dlp/ffprobe）会各自新建黑窗。** 统一封装子进程：

```python
# <pkg>/proc.py
_CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
_DETACHED_PROCESS = 0x00000008 if sys.platform == "win32" else 0
def no_window_flags(extra=0):
    if extra & _DETACHED_PROCESS:   # 两者互斥，同时置位是未定义行为
        return extra
    return extra | _CREATE_NO_WINDOW
def run(cmd, **kw):
    kw["creationflags"] = no_window_flags(kw.pop("creationflags", 0))
    return subprocess.run(cmd, **kw)
def popen(cmd, **kw):
    kw["creationflags"] = no_window_flags(kw.pop("creationflags", 0))
    return subprocess.Popen(cmd, **kw)
```

逐文件把 `subprocess.run/Popen` 换成 `proc.run/proc.popen`（download/frames/transcribe/doctor/tray/pipeline 逐个查），并把接收结果的局部变量命名为 `res`、`p` 或其他非模块名，禁止写 `proc = proc.run(...)`，因为局部变量与模块同名会让 Python 把右侧模块也判为未赋值局部变量并抛 `UnboundLocalError`。替换后执行 `Get-ChildItem src\<pkg> -Filter *.py | Select-String -Pattern 'proc\s*=\s*proc\.'`，命中数必须为 0；再运行 `<dev-venv>\Scripts\python.exe -c "import <pkg>.download, <pkg>.transcribe, <pkg>.frames, <pkg>.doctor, <pkg>.pipeline, <pkg>.tray; print('ok')"`，并实跑用户失败路径对应的函数（如音频抽取、下载、帧探测）。验收：`proc.no_window_flags()` 应为 `0x8000000`，带 DETACHED 时应为 `0x8`。

## 6. 托盘进程：自包含引导 + 崩溃可见性

- 自解析安装路径：`sys.executable`（pythonw）往上两级 = `{app}`；数据目录 `%APPDATA%\<app>`。
- 引导顺序：单实例探测（health 通则只开浏览器）→ 起 PG → 建库建表（调幂等 `init_db`）→ uvicorn 后台线程 → pystray 图标 → health 就绪后再开浏览器（避免首启拒连闪屏）。
- **`pg_ctl start` 必须用 `stdout/stderr=DEVNULL`**，不能用 `capture_output=True`：postgres 守护进程继承 stdout 管道，capture 会等不到 EOF 而 timeout，导致托盘进程静默崩溃（表现：双击没反应、PG 其实已起）。日志交给 `pg_ctl -l <file>`。
- pythonw 无 stdout/stderr（`None`），入口先把它们重定向到 `os.devnull`，否则 uvicorn 日志写流异常。
- 顶层套 `try/except BaseException`，异常写 `<data>\app.log` 并 `ctypes.windll.user32.MessageBoxW` 弹窗——无窗口程序静默退出最难排查。
- 托盘右键「退出」→ 停 PG + `icon.stop()` + `os._exit(0)`。

## 7. 卸载保护（用户数据默认不删）

Inno `[Code]` 里按序弹窗：

1. 服务在运行 → MsgBox 问「是否停止服务并继续卸载」，否=中止。
2. 检测到知识库目录 → 问「是否删除数据库及数据」，**默认按钮 MB_DEFBUTTON2（否，保留）**，显示完整路径。
3. 检测到沉淀成果目录（skill/md/videos）→ 问「是否彻底删除」，默认保留。
4. 全保留时再弹窗告知数据位置。

- 数据目录**从安装时写入的 `.env` 里 `APP_DATA` 解析**，不要写死 `%APPDATA%`。
- `InitializeSetup` / `InitializeUninstall` 用 `ServiceRunning()`（netstat 两步串联判断），`CurUninstallStepChanged(usPostUninstall)` 按用户选择 `DelTree`。
- 静默卸载（`/VERYSILENT`）无法交互 → 停服务 + 一律保留数据，不卡弹窗。
- Pascal Script 坑：`LoadStringFromFile` 的 var 参数是 `AnsiString`，声明成 `String` 会 `Type mismatch`；`Trim()` 不保证内置，用 `StringChange` 去 `\r\n`。
- 卸载后残留运行时生成的 `__pycache__`（不在安装清单内）：递归删 `__pycache__` + 自底向上删空目录，否则留下空目录树。

## 8. setup.iss 关键参数与构建分级

```iss
#define MyAppVersion "1.2.0"   ; 或用 /DMyAppVersion 注入
#ifndef FastBuild
  #define FastBuild 0
#endif
#if FastBuild
Compression=none
SolidCompression=no
#else
Compression=lzma2/normal
SolidCompression=yes
#endif
```

- 安装产物名**不带版本号**（`<app>-setup.exe`），版本放 `AppVersion`；升版改单一来源 `VERSION` 文件。
- `[Types]` 只放真实选项：若只有一个可选组件，删掉「自定义」（选它也只能勾那一个，纯冗余）；每个选项 `Description` 用一行写明**产出物**（Inno 的 Description 不支持 `\n`）。写产出物前执行 `Get-ChildItem src\<pkg> -Filter *.py | Select-String -Pattern 'psycopg|import kb|db_conn'`，只把对可选组件零依赖的能力写入对应选项，并保留随 `core` 一起安装的能力，因为按组件名推断文案会漏写实际随核心安装的能力。
- 可选组件对应的 Web UI 用运行时能力标志驱动：后端 `/api/config` 返回 `kb_available` 这类布尔值，前端把能力状态声明为 `boolean | null`，`null` 时只渲染基础菜单，探测结果写入 `localStorage`，`watch` 到 `false` 时把不可用模块对应的深链跳到基础页；不要用 `true` 作默认值，否则首帧会先渲染不该出现的模块并在接口返回后闪退。能力标志必须探测本应用自己的资源：知识库只认 `<data>\pg.port` 记录的端口是否监听，禁止用 `db_conn_kwargs()` 默认连 `localhost:5432`——用户本机可能装有 PostgreSQL，探测会误连而误判知识库可用。
- 大件（Python/PG）源行加 `nocompression` 做开发包：正式 LZMA2 压 141MB/370s，快速不压 541MB/43s（仅供自测，产物名加 `-dev` 区分，验收后删掉）。
- `.gitignore` 挡住 `installer/{wheels,stage,runtime,Output}/`；`git add -An` 核验只有源码入仓。

## 8b. 安装器视觉与组件降级

- 向导视觉用 `[Setup]` 的 `WizardImageFile`（现代样式左侧大图，190×346）与 `WizardSmallImageFile`（页眉 58×58）；`WizardStyleImageFile` 不是合法指令名。路径相对 `.iss` 所在目录解析，指向仓库根的资源要写 `..\assets\...`，写成 `assets\...` 会让 Inno 报找不到文件。生成方式与前端 Logo 同一套：HTML 排版 + Chrome 截图（纸白渐变底、竖排字标、底部品牌色条）；PNG 尺寸不符时 Inno 编译直接报错，`-Fast` 构建通过即证明资源被读到。
- 覆盖安装时 Inno **不会**清除本次未选中组件的旧文件：完整安装改精简安装后旧组件与数据原地保留，托盘仍会拉起被「精简」掉的数据库，菜单仍是完整形态。要在 `[Code]` 的 `NextButtonClick` 检测「旧装含该组件目录 且 本次 `WizardIsComponentSelected('<组件>')` 为假」并让用户确认：同意则记标志、在 `CurStepChanged(ssPostInstall)` 删组件目录与对应数据；拒绝则零操作（组件与数据天然保留）。
- `NextButtonClick` 对向导**每一页**的「下一步」都触发：确认标志的重置只能写在 `CurPageId = wpSelectComponents` 分支内，写在函数顶部会被后续页面的下一步清掉，用户确认过降级也不会执行删除。
- `IsComponentSelected` 在新版 Inno 已改名 `WizardIsComponentSelected`，旧名仍可用但编译出弃用提示。
- 内置的 `NoUninstallWarning` 弹窗文案（「取消选中这些组件不会卸载它们」）与降级删除行为相反，改写 `ChineseSimplified.isl` 里该消息即可；不要再加自定义 MsgBox，否则双重弹窗且两份文案互相矛盾。
- 静默安装无法交互：`WizardSilent()` 为真时跳过全部确认，按安全默认（保留组件与数据）处理。
- `[Setup]` 加 `SetupIconFile=<ico>`，否则安装器/卸载器 exe 自身显示 Inno 默认图标——`[Icons]` 的 `IconFilename` 只管快捷方式，管不到 exe 本身。

## 9. 构建脚本幂等（PowerShell `$ErrorActionPreference=Stop` 陷阱）

- `pip --target` 重复构建会告警「Target directory already exists」，Stop 模式下被当错误中止 → 用 `--upgrade` 并在 pip 段临时 `Continue` 再恢复。
- 导入探针里第三方包（如 jieba）的 `SyntaxWarning` 走 stderr，同样被当错误 → python 加 `-W ignore`，探针段临时 `Continue`。
- 校验法：单独跑 `build-stage.ps1` 应 `exit=0` 且探针输出 `imports-ok`；再 `-SkipStage` 只重打包。
- `-SkipStage` 分支**仍要同步 `src\<pkg>` 到 stage 的 site-packages**，否则改完代码打出旧包（用文件哈希对比 src 与 stage 验证）。

## 10. 端到端验收（每个改动后必跑）

命令行测耗时别用轮询计时猜——用 `[Diagnostics.Stopwatch]` 包安装/卸载：

```powershell
$sw=[Diagnostics.Stopwatch]::StartNew()
$p=Start-Process -FilePath "<setup.exe>" -ArgumentList "/VERYSILENT","/SUPPRESSMSGBOXES","/NORESTART","/CURRENTUSER","/DIR=`"<test-dir>`"" -Wait -PassThru
$sw.Stop(); "exit=$($p.ExitCode) 秒=$([math]::Round($sw.Elapsed.TotalSeconds,0))"
```

清单：全新静默安装 exit 0 → 布局关键文件齐全 → 模拟双击 pythonw 首启（首次含 initdb，等 50-60 秒）→ health/web 200 → `pythonw` 单进程常驻、`conhost` 无可见新增窗口 → psql 验扩展/表/向量运算 → 静默卸载后程序目录**完全清除**且数据保留。

「装/卸 20 多分钟」先拆分实测：通常是**开发期重编译**耗时，不是用户端安装。区分两者再优化，别盲目砍功能。

## 11. 手动生成最新版安装包

1. 改完后端、前端或安装器配置后，先按变更范围选择构建档：后端 Python 代码可用 `powershell -NoProfile -ExecutionPolicy Bypass -File <repo>\installer\build-installer.ps1 -Fast -SkipStage` 生成内测包；依赖、前端 dist、PG、安装脚本或正式发布必须用 `powershell -NoProfile -ExecutionPolicy Bypass -File <repo>\installer\build-installer.ps1` 全量构建，因为离线包把源码、依赖、前端和数据库都打进 exe，任何一层变化都要重打包。
2. 前端变更后先执行 `cd <frontend-repo>; npm run build`，确认 `dist\index.html` 时间戳更新，再跑全量构建；不要把 dist 产物推入仓库，只允许构建机本地持有。
3. 升版时改单一来源 `<repo>\VERSION`，或临时用 `powershell -NoProfile -ExecutionPolicy Bypass -File <repo>\installer\build-installer.ps1 -Version <x.y.z>`；安装产物保持无版本号文件名，版本写进 `AppVersion`。
4. 构建后用 `Get-ChildItem <repo>\installer\Output` 检查只剩正式 `setup.exe`，删除 `-dev`/`-fast` 自测包；用 `git status --porcelain` 验证 `installer/{wheels,stage,runtime,Output}/`、前端 `dist/` 均被忽略。
5. 后台 exec 跑 ISCC 必须禁用超时（timeoutSeconds=0）：全量 LZMA 压缩 2.7 万文件约 5-6 分钟，后台会话的默认超时会杀掉 ISCC 留下体积明显偏小的截断 exe（如 89MB 对 144MB）；判成功看输出里的 `Successful compile` 加产物体积与时间戳，会话退出码不可靠时直接查磁盘。ISCC 常装在 `%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe`（per-user 安装，不在 Program Files），从 build-installer.ps1 里抄路径。

## 11b. 发新版批次：换前端 / 升版本 / 重编 / 替换资产

前端仓库改动要进安装包时按此序执行，漏任何一步都会出现「装出来还是旧页面 / 旧版本」：

1. 前端 `npm run build` 后，**镜像同步 dist → stage/web**：先 `Rename-Item` 旧 web 为 web.old，再新建目录 `Copy-Item dist\* -Recurse -Force`。stage/web 是上次构建的快照，不会自动吸收前端修复；直接覆盖会把新旧哈希资产混放，必须先清后拷。
2. 核验同步：在 stage/web 全部 .js 里搜新文案关键字（如新表单标签），命中 true 才继续，并确认旧关键字已不在。
3. 升版本号**五处联动**：`VERSION`、`pyproject.toml`、`setup.iss` 的 `#define MyAppVersion`、`src/<pkg>/__init__.py` 的回退值（安装环境读不到仓库 VERSION 时用它的硬编码）、`stage/python/Lib/VERSION`。
4. 同步改过的后端源码到 `stage/python/Lib/site-packages/<pkg>/`，并**删除对应 `__pycache__/*.pyc`**——陈旧 pyc 会让新 py 源码不生效。
5. 提交推送 + 打 tag（指向含全部修复的提交）→ ISCC 编译 → 核验 `(Get-Item exe).VersionInfo.ProductVersion` 等于新版本号。
6. 比较远程与本地哈希 / 大小时**先统一大小写**（PowerShell `-eq` 大小写敏感），否则假阴性误判资产不一致。
7. API 上传 / 删除 Release 资产会被 fine-grained PAT 403（资产写端点不被 Contents RW 覆盖），让用户网页编辑 Release 拖入新 exe；文章正文 `releases/latest` 自动指向最新版，无需改动。

规则：用户报「装的还是旧版本 / 旧页面」时，先对账运行实例的构建时间与修复提交时间——安装版是打包时的快照，仓库已修复不等于用户手里的包已修复；处置 = 升 patch 版本重发新批次，而不是让用户重装旧包。

## 12. .cmd 备用脚本与 .ps1 生成脚本

- 写 `.cmd` 前按 `references/windows-cmd-batch-rules.md` 设置 GBK+CRLF、无 BOM、`setlocal`/延迟扩展、`choice` 和两级 `findstr`，因为 cmd 对编码、括号和空格分隔模式极敏感。
- 写生成脚本的 `.ps1` 前按同一 reference 设置 UTF-8 BOM 与绝对路径，并用 `powershell -NoProfile -ExecutionPolicy Bypass -File <abs-path.ps1>` 实跑，因为 PowerShell 5 无 BOM 会按 GBK 读中文 here-string。
- 用 `cmd /c <script.cmd>` 真实验收备用脚本，不把 PowerShell 管道输出当作脚本解析结果。

## 交叉引用

- cmd 脚本的 GBK+CRLF、延迟扩展、choice、findstr 与启动脚本规则：见 `references/windows-cmd-batch-rules.md`。
- 子进程无窗与 DETACHED 互斥的实现代码模板：见本 skill `scripts/proc.py`。
- 卸载 `[Code]` 段 Pascal 片段模板：见本 skill `references/setup-uninstall-code.md`。