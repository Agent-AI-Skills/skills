---
name: docker-python-productize-windows
description: "docker 不在 PATH、build 卡住、compose 端口、容器边界资源（卷/挂载/端点）修复、Python 容器化。产出：真机运行的镜像与编排。"
---

# Windows 上 Docker 化 Python 项目（国内网络，真机验证路线）

## 1. docker 不在 PATH 时定位 Docker Desktop

用户级安装不在 Program Files，`Get-ChildItem Program Files` 扫不到。按序定位：

1. 从开始菜单快捷方式反查主程序（最可靠）：
   ```powershell
   $sh = New-Object -ComObject WScript.Shell
   $target = $sh.CreateShortcut("$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Docker Desktop.lnk").TargetPath
   ```
   实测指向 `%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe`，CLI 在同级 `resources\bin\docker.exe`。
2. 把 CLI 目录前置进会话 PATH：`$env:Path = "<bin目录>;$env:Path"`，再 `docker version --format 'client={{.Client.Version}} server={{.Server.Version}}'` 验证。
3. `wsl -l -v` 里 `docker-desktop` 发行版 Running ≠ Windows 侧可用，且在 docker-desktop 发行版内调 docker CLI 官方不支持——一律用 Windows 侧 CLI。
4. Start Menu 里若同时存在 `docker-desktop`/`docker-desktop-data` 目录（非 .lnk），只是 WSL 数据残留，不代表 CLI 可用。

## 2. 国内网络构建：无输出卡死的修法

症状：`docker build` 长时间无输出退出，`docker-buildx`/`com.docker.build` 进程 CPU 停在 1s 不增长。根因是容器内 pip 走官方 PyPI 被网络卡死。

构建报 `docker-credential-desktop not found in %PATH%` 时是凭证助手路径问题：Docker Desktop 用户级安装时把 `resources\bin` 前置进会话 PATH（`$env:Path = "<安装目录>\resources\bin;$env:Path"`）再重跑构建。

修法（两条都必须）：

1. Dockerfile builder 阶段加构建参数（默认清华源，海外可覆盖）：
   ```dockerfile
   ARG PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
   ARG PIP_TRUSTED_HOST=pypi.tuna.tsinghua.edu.cn
   ENV PIP_INDEX_URL=${PIP_INDEX_URL} PIP_TRUSTED_HOST=${PIP_TRUSTED_HOST} PIP_DISABLE_PIP_VERSION_CHECK=1
   ```
2. 运行命令加 `--progress=plain`——默认 progress 在 exec 管道下完全无输出，无法判断卡在哪。

验证：build 输出出现 `Successfully installed ...` 与 `naming to docker.io/<name> done`，`docker images --filter "reference=<name>/*"` 可见镜像。compose 用户把镜像源做成 `.env` 可覆盖变量（`PIP_INDEX_URL`），海外部署改官方源。

## 3. 多阶段 Dockerfile（src-layout Python 包）

- `pip install .` 需要 pyproject + README + **源码三件都在镜像内**：缺 src 构建必失败。`COPY pyproject.toml README.md ./` 与 `COPY src ./src` 一行都不能少。
- runtime 阶段 `COPY --from=builder /install /usr/local` 后，pyproject `[project.scripts]` 声明的命令直接可用（`which <pkg-cli>` 应命中 /usr/local/bin）。
- 容器监听 0.0.0.0（compose 才能映射），数据目录用固定容器路径并挂 volume（如 `APP_DATA=/data`），非 root 运行。
- `.dockerignore` 项目开工就写：`build/ dist/ data/ .env docs/ web/ node_modules/`——`python -m build` 会生成 `build/`，漏加会在首次打包时把整个副本误提交进镜像与 git（实测 -3290 行清理）。

## 4. compose 端口变量：映射与直连分开命名

同一个变量（如 `APP_DB_PORT`）承担「应用直连端口」和「宿主机端口映射」双语义会互相打架：本地直连 PostgreSQL 是 5432，容器映射要用 15432。宿主机映射一律独立变量（如 `APP_DB_HOST_PORT`），容器内端口固定；`docker compose config` 核对 published 值与预期一致。

## 5. 真机验收清单

镜像构建成功 ≠ 可用，逐条实测：

1. `docker run --rm <image> python -c "import <pkg>;print(__version__)"`——版本与环境一致。
2. `docker run --rm <image> sh -c "which <script1> <script2>"`——console scripts 在 /usr/local/bin。
3. 起服务容器（映射端口 + 注入 Key 环境变量 + 挂载前端 dist），`curl /api/health` 200、根路径返回 index.html、SPA 深链 200、静态资源 200。
4. 故意断依赖（如不连 DB）：API 返回 503 友好错误而非崩溃退出。
5. `docker exec <容器> <cli> config`——环境变量穿透验证。

## 7. 宿主机进程在容器内不可达（MCP/本地服务联调）

容器内连宿主机服务用 `host.docker.internal`，且服务必须监听 `0.0.0.0`——`nc` 探测通不代表 HTTP 可达（nc 走 ICMP/端口，HTTP 客户端走应用层绑定）。实测顺序：宿主机 `netstat` 确认监听地址 → 容器内 `wget -T 3` 复测。

宿主机临时进程会被系统回收（内存压力/会话回收），联调期服务应跑成容器入同一 compose 网络：`docker run -d --name <svc> --network <项目>_default --restart unless-stopped <image> ...`，容器间用服务名直连（如 `http://<svc>:3001/sse`），绕开宿主机边界的全部坑。

## 7b. 容器边界资源：把「哪一侧生效」写成契约

部署后功能失效、但本地直跑正常，先按资源逐类查生效侧。实测四类同源故障：

1. **数据卷只初始化一次**：改 `POSTGRES_DB` / `APP_DB_NAME` 对已存在卷不生效，旧库名留着，服务连新库 FATAL。卷初始化脚本（`docker-entrypoint-initdb.d`）也只在建卷时跑一次。改库名要么卷内 `ALTER DATABASE ... RENAME TO`，要么删卷重建（丢数据）。建库语句不要写进 init 脚本体（脚本连的是已建好的库，写 `CREATE DATABASE` 会建错库/多余库），写进执行说明。
2. **默认路径硬编码成宿主机路径**：扫描/读取类服务默认 `C:\Users\...\.agents\skills` 时容器内必然不存在。做法是宿主机目录只读挂载进容器固定点（`- ${HOST_DIR:?必填}:/app/skills:ro`）+ 注入容器内路径变量（`APP_SKILLS_DIR=/app/skills`），`.env` 用 `${VAR:?提示}` 强制填写。
3. **种子/内置样例端点写成 `localhost`**：容器内 localhost 是容器自身，`localhost:800x` 占位端点安装/连接必失败。修法二选一：安装逻辑改「登记优先、尽力连接」（登记时不因连接失败回滚，端点可达后再启用），或把样例换成同 compose 网络内可直连的容器服务名。
4. **构建凭证助手**：`docker-credential-desktop not found in %PATH%` 是 PATH 问题不是网络，前置 `resources\bin` 到会话 PATH。

排查顺序：宿主机 `netstat`/`ls` 确认资源存在 → `docker exec <容器> sh -c "nc -z -w 3 <目标> <端口> && echo REACHABLE || echo UNREACHABLE"` 确认容器视角可达 → 再看应用层认证/参数。用 `docker inspect <容器> --format '{{range .Config.Env}}{{println .}}{{end}}'` 核对变量真的注入了。

> 这些不是「容器化有缺陷」，是「宿主机与容器两侧各有一份语义、哪侧生效没写进契约」。倾向保留容器化（交付一致性价值明确），但要把挂载/端点/端口/内存写成部署检查清单。

## 8. 单设备登录互顶下线

后端按 userId 全量失效旧 token 时（单活会话），自动化脚本登录会踢掉用户浏览器会话，反之亦然——多轮 401「刚登录就失效」先查此处。验证脚本必须原子化：一条命令内完成登录→请求→清理；或直接复用用户浏览器 token。改造成按设备多活见项目 V2.7.0 规划 P19。

## 9. FastAPI 托管前端 dist（单容器全栈）

后端设置 `APP_WEB_DIST` 指向前端构建产物即开启托管；未设置保持纯 API。挂载顺序在所有 /api 路由之后：

```python
app.mount("/assets", StaticFiles(directory=str(dist / "assets")), name="assets")

@app.get("/{full_path:path}", include_in_schema=False)
def spa_fallback(full_path: str):
    candidate = (dist / full_path).resolve()
    if candidate.is_file() and str(candidate).startswith(str(dist.resolve())):
        return FileResponse(candidate)      # 目录穿越防护必须保留
    return FileResponse(dist / "index.html")  # SPA 回退
```

验证三点：根路径含 `<div id="app">`、真实资源文件名（从 dist/index.html 抄，别猜 hash 名）200、深链 200。compose 里前端 dist 用只读挂载（`../<name>-web/dist:/app/web:ro`）而非 COPY 进镜像——前端改动只需重新 build+restart，不重建镜像。


Python+OpenCV 依赖链（如 scenedetect）会同时装入 opencv-python（GUI，.libs ~116MB 含 Qt5）与 opencv-python-headless：两者共用 cv2/ 目录，后装的 GUI 版覆盖 cv2.abi3.so，使其链接 Qt5 全家桶。镜像 1.13GB 里依赖层占 697MB，大头即此处。

瘦身规则：

1. 删减必须在 builder 阶段完成。runtime 层 `rm -rf` 不缩减体积——Docker 分层只标记删除，下层文件物理仍在；正确做法是 builder 里把 /install 目录清干净，runtime COPY 拿到的就是干净状态。判据：`docker history <img> --format "{{.Size}}"` 逐层对比，runtime 出现新增层即为反模式（实测 v3 方案反增 161MB）。
2. `pip uninstall` 对 `--prefix=/install` 安装的包是 no-op（卸载查的是系统 site-packages）——用 `rm -rf` 直接删 GUI 文件（`opencv_python.libs/` 与 `opencv_python-*.dist-info/`），再 `pip install --force-reinstall --no-deps opencv-python-headless==<同版本>` 恢复不链 Qt 的 cv2.so。
3. 不要整目录删 `opencv_python.libs/`：里面混装着 headless cv2 依赖的公共 so（libopenblas/libavif/libpng/libavcodec），整删会断 cv2 导入；也不要只删 Qt 系（cv2.so 本身已是 GUI 链接版）。卸载+重装是唯一正解。

builder 阶段代码（放在 `pip install --prefix=/install .` 之后）：

```dockerfile
RUN OPENCV_VER=$(pip show --path /install opencv-python-headless 2>/dev/null | grep '^Version' | cut -d' ' -f2) \
    && rm -rf /install/lib/python3.12/site-packages/opencv_python.libs \
           /install/lib/python3.12/site-packages/opencv_python-*.dist-info \
    && pip install --no-cache-dir --prefix=/install --force-reinstall --no-deps "opencv-python-headless==${OPENCV_VER:-5.0.0.93}" \
    && find /install -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null; \
    find /install -name "*.pyc" -delete 2>/dev/null; \
    true
```

验收：`docker run --rm <img> python -c "import cv2;print(cv2.__version__)"`、真实功能（cv2.VideoCapture 读挂载视频取时长）、`docker images` 体积对比（实测 1.13GB→899MB，-20%）。`docker system df -v` 的 Size 含共享层虚值，容器内 `du -sm /usr/local` 才是真实内容体积。