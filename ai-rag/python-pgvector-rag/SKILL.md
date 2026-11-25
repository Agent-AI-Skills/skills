---
name: python-pgvector-rag
description: "Python+pgvector 搭 RAG 知识库。触发：建知识库、pgvector 类型错、embedding 维度不匹配、tsvector 中文检索、MCP server 封装。产出：入库/检索/问答/MCP 可用链路。"
---

# Python + pgvector RAG 知识库

## 1. 选 embedding 模型：先实测维度，再写 DDL

各供应商模型维度差异大（硅基流动实测：`BAAI/bge-m3`=1024，`Qwen/Qwen3-Embedding-8B`=4096）。写 `vector(N)` 前先真调一次 API 确认维度：

```python
r = requests.post("https://api.siliconflow.cn/v1/embeddings",
    headers={"Authorization": f"Bearer {key}"},
    json={"model": MODEL, "input": ["测试"], "encoding_format": "float"}, timeout=60)
print(len(r.json()["data"][0]["embedding"]))
```

选与已冻结表结构匹配的维度；要换维度必须同批改列类型与代码，两处一起动。

## 2. psycopg 读写 vector：list 会被适配成 double precision[]

直接把 Python list 传给 `<=>`/`<->` 报 `vector <=> double precision[]`（没有匹配的算子）。写与查统一用文本字面量 + 显式 cast：

```python
def vec_literal(emb):
    return "[" + ",".join(f"{x:.8g}" for x in emb) + "]"

cur.execute("INSERT INTO chunks (..., embedding, ...) VALUES (..., %s::vector, ...)", (..., vec_literal(emb), ...))
cur.execute("... ORDER BY embedding <=> %s::vector LIMIT %s", (vec_literal(q), k))
```

## 3. 中文全文检索：不装分词扩展，应用侧 jieba

Windows 上 zhparser/pg_jieba 难编译。写入时对文本 jieba 分词后存 `to_tsvector('simple', 空格串)`，查询用 `to_tsquery('simple', '词1 & 词2')`，tsvector 列加 GIN 索引。

tsv 列容易在首版 schema 漏掉：用幂等迁移文件（`ADD COLUMN IF NOT EXISTS` + `CREATE INDEX IF NOT EXISTS`）+ 迁移执行器按文件名序执行，同时更新 schema 主文件，保持契约与库一致。

## 4. chunk 文本必须融合全部模态，过滤 ASR 噪声

纯口播 chunk 在美食/教程类视频上是空壳（SenseVoice 对背景音输出🎼类符号）。构建 chunk 时融合【口播 + 画面事实(VLM 描述) + 屏幕文字(OCR)】，并过滤噪声：speech 去掉音乐符号/标点后剩余 ≤1 字符的丢弃。

验收：入库后抽 chunk 文本应含画面/OCR 内容；检索「画面里有什么」应命中视觉 chunk 且 score 有区分度（如 0.67 vs 0.45）。

## 5. MCP Server 封装 REST API（mcp 2.x）

mcp 2.x 把 FastMCP 改名：`from mcp.server.mcpserver import MCPServer`；旧教程的 `mcp.server.fastmcp` 会 ModuleNotFoundError。

- 工具用 `@mcp.tool()` 装饰器 + docstring 参数说明；注册验证：`asyncio.run(mcp.list_tools())` 数工具数。
- stdio 冒烟：stdin 喂 initialize JSON-RPC，输出含 `"serverInfo"` 即握手成功。
- Agent 工具薄包装 REST API（契约不二写）；API 不可达时返回带修复提示的结构化 JSON，不抛异常。

## 6. 任务提交幂等与上传内容级去重

POST 建任务对「已完成/处理中」返回 409 + 既有 task_id，调用方据此引导查状态而非重复处理；GET 详情带 stage 状态机（queued→downloading→transcribing→visual→summarizing→done/failed）。

本地上传的内容级去重（同名文件加时间戳后缀会生成新 video_id，ID 级去重拦不住重复处理）：

- 上传落盘的同一个循环里写文件并更新 SHA256（`sha.update(chunk)`），免二次全量读盘。
- 双查去重：先查在途任务表，再按 content_hash 查知识库 `videos.content_hash` 列（需迁移加列 + 索引）；命中即 409 返回既有 task_id + reason=duplicate_content，并把刚落盘的重复文件删除——零处理，尤其不重复帧检测与 VLM 调用。
- 去重闭环依赖管道末端自动入库：pipeline 最后一步调入库函数并写入 content_hash；入库若是手动步骤，查重必然落空。
- 验收：首传返回 200 + content_hash 且 DB 行与响应一致；同内容重传 409；任务列表无新条目。

## 7. ask 端点的挂起防护

RAG 问答串着向量检索 + LLM 生成，任一环慢都会让前端请求永久 pending：

- 前端 fetch 带 `AbortSignal.timeout(180_000)`，并识别 `TimeoutError/AbortError` 给「后端繁忙请稍后重试」提示，而非通用报错。
- 后端对同一问题（question+top_k）做 10 分钟 TTL 缓存：命中直接返回并带 `cached: true`。
- max_tokens 按输出 JSON 实际长度定（答案+引用约 900 用 1400），过小截断、过大拉长等待。

## 8. 检索结果与引用带深链，字段命名避开语义冲突

引用要能跳回原视频时间点：写一个 `deep_link(video_id, ts)` 函数按 ID 规则生成链接（B站 `https://www.bilibili.com/video/{id}/?t=秒`；YouTube `&t=秒s`；本地文件返回 None），RAG 的每条 citation（LLM 给出的与兜底检索 hit 的）都补上 `url` 字段，前端渲染成可点击标签。

检索结果字段命名避免语义冲突：`source` 若已被「命中方式标记」（vector/fulltext）占用，就不能再放原始链接——链接用 `url`，命中方式用 `source_kind`；否则下游拿到的字段含义二义。
