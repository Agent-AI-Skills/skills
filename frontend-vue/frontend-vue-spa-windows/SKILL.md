---
name: frontend-vue-spa-windows
description: "新建 Vue3+Vite 前端连 FastAPI、dev server 127.0.0.1 打不开、build 类型错、前后端分仓。产出：可构建联调的 SPA。"
---

# Vue3 + Vite SPA 开工（连 Python 后端，Windows）

## 1. 脚手架与依赖

```powershell
npm create vite@latest <name> -- --template vue-ts
npm install
npm install pinia vue-router naive-ui
```

Node 26 + Vite 8 + vue-tsc 是实测可用组合；`npm run build` 同时跑 vue-tsc 类型检查与打包，是每次改动的验证门。

## 2. Vite 配置：显式绑 IPv4 + 代理

Vite dev server 默认只监听 IPv6 `::1`——浏览器输入 `http://127.0.0.1:<port>` 会打不开，且 `localhost` 恰好走 IPv6 时误显正常。`vite.config.ts` 必须显式：

```ts
server: {
  host: '127.0.0.1',   // 默认 ::1 会导致 IPv4 访问失败
  port: 5273,
  strictPort: true,
  proxy: { '/api': { target: 'http://127.0.0.1:8600', changeOrigin: true } },
}
```

验证监听地址族用 `Get-NetTCPConnection -LocalPort <port> -State Listen` 看 `LocalAddress`（`::1` = 未修复），不要只测 localhost。改配置后重启 dev server；确认端口占用/释放也用它，`Start-Process`/会话簿记可能滞后于真实进程。

## 3. TS 契约类型从后端字段抄，不从想象写

client.ts 的 interface 字段名与后端 JSON 响应逐字段一致（如后端返回 `video_id` 就写 `video_id`，不写 `task_id`）；提交响应与列表项字段不同时拆成两个类型。`npm run build` 的 TS 报错是发现字段不一致的主手段——每次改 client.ts 或后端响应结构都跑一遍。

存进 `Record<string, T>` 的状态没有类型保护，模板读错键名不报任何错，只会让状态标签永远渲染兜底文案（实测：接口已确认保存成功、标签却恒显「未配置」）。写模板前先 curl 端点看真实响应体的键名——后端常直接用环境变量原名作键（如 `SILICONFLOW_API_KEY`），不是想象中的小写驼峰；键名从响应体抄，不从想象写。

## 4. 联调链路验证（三层）

1. 后端直连：`curl http://127.0.0.1:8600/api/health`。
2. 前端页面：`curl -o NUL -w "%{http_code}" http://127.0.0.1:5273/`。
3. 代理透传：`curl http://127.0.0.1:5273/api/health` 应返回与直连相同内容。

三层都 200 才算联调通过；浏览器渲染效果需人工确认，curl 只验证数据流。

## 5. 仓库与忽略

前后端分仓（本机惯例：`<name>` 与 `<name>-web`，各推 GitHub develop 分支）：npm 依赖树（node_modules 150MB+）与 pip 工具链隔离、部署目标不同（静态托管 vs 长驻进程）。`.gitignore` 必须含 `node_modules`、`dist`；Vite 模板的 `.vscode/extensions.json` 带 `!` 例外应入库，其余 `.vscode` 忽略。API 契约以 FastAPI `/openapi.json` 为准，双仓协调靠它。

## 6. 上传用确认门，失败用显式错误态

- 文件上传不能选中即提交：先本地暂存（URL.createObjectURL 做视频/图片预览 + 读大小/时长），用户点「确认处理」才发请求，「重新选择」随时可换——否则用户选错文件时任务已经开始，中途换不回。销毁预览时 revokeObjectURL 释放内存。

## 7. Naive UI 侧边栏折叠：collapsed-width=0 会完全消失

NLayoutSider 想要「缩成图标列」而不是「整个消失」：`collapsed-width` 设 64（不是 0），并用 `v-model:collapsed` 双向绑定 ref；同时给 NMenu 传 `:collapsed`、`:collapsed-width="64"`、`:collapsed-icon-size="20"`，否则菜单文字在收起态不收。logo 区加 `white-space: nowrap; overflow: hidden`，副标题用 `v-if="!collapsed"` 隐藏，避免收起态文字换行撑破 64px。

Naive UI 同名组件从包根 import 只写一次（`NLayout` 写两遍报 TS2300 Duplicate identifier），`npm run build` 的 vue-tsc 阶段会抓到。

删除等危险操作的按钮说明用原生 `title` 属性做悬浮提示（写清适用状态、保留/删除范围、对进行中任务的注意事项），配 NPopconfirm 二次确认；零组件嵌套成本，悬停即显。

## 8. 生产托管：FastAPI 托管 dist（单容器全栈）

后端设 `APP_WEB_DIST` 指向 `dist` 目录即开启托管，未设置保持纯 API。挂载必须写在所有 /api 路由之后（catch-all 会拦截后续路由）：

```python
app.mount("/assets", StaticFiles(directory=str(dist / "assets")), name="assets")

@app.get("/{full_path:path}", include_in_schema=False)
def spa_fallback(full_path: str):
    candidate = (dist / full_path).resolve()
    if candidate.is_file() and str(candidate).startswith(str(dist.resolve())):
        return FileResponse(candidate)      # 目录穿越防护保留
    return FileResponse(dist / "index.html")
```

- SPA 视图路由名必须避开 FastAPI 保留路径（`/docs`、`/redoc`、`/openapi.json`）：前端内点走 history 路由不请求服务器、看似正常，但刷新会对该路径发 GET，被 Swagger 抢占显示 API 页；改视图路由名后 grep 前端源码确认无残留旧路径。

验收四点：根路径含 `<div id="app">`；SPA 深链（如 /library）200；静态资源用 **dist/index.html 里引用的真实 hash 文件名**测（猜旧文件名会误判 404）；API 端点仍 200。容器部署时 dist 用只读挂载而非 COPY 进镜像——前端改动只需 build+restart，不重建镜像；镜像构建细节见 docker-python-productize-windows。

## 9. 列表接口：统计与分页由后端返回，前端只渲染

支持状态筛选的列表接口，响应必须包含基于**全量数据**计算的各状态计数（stats），与筛选后的**当前页**列表一起返回。前端基于筛选后的子集推算统计，会导致「点击 0 数量的筛选项时其他统计全部清零」。分页也在后端做（返回 page/page_size/total/pages，列表只返当前页），数据量增长后前端渲染压力不随总量增长。

```python
@app.get("/api/tasks")
def list_tasks(stage_filter: str = "all", page: int = 1, page_size: int = 20, keyword: str = ""):
    rows = [...all rows...]
    stats = {"total": len(rows), "running": ..., "done": ..., "failed": ...}  # 全量算，不随筛选
    rows = [r for r in rows if <筛选>]                       # 筛选语义：running 匹配一组具体阶段
    rows = [r for r in rows if kw in title/id]               # 关键词模糊
    total = len(rows); page = min(page, max(1, ceil(total/page_size)))
    return {"tasks": rows[start:start+page_size], "stats": stats, "total": total, "page": page, "pages": ...}
```

筛选语义注意：`running` 这类筛选值对应**一组**具体阶段（queued/downloading/transcribing/...），匹配用阶段集合 `in` 判断，不与 stage 精确相等——否则筛不出任何运行中任务。前端拿到响应后：统计卡片读 stats（不重算），筛选/搜索/改每页条数都回第一页重新请求；分页器用 total+page_size 驱动。

顺带规则：会话/task 追踪字段（如 auto_resume_count）写入状态时不能被下次 set 覆盖——set 函数需从既有状态读出并保留这些字段（参数遮蔽类 bug 的变体）。
