---
name: video-pipeline-ytdlp
description: "用 yt-dlp+ffmpeg 封装视频下载/字幕/音频转写管道（B站/YouTube/本地）时读；含合并、格式回退、字幕 Cookie、幂等缓存等实测坑。"
---

# yt-dlp 视频管道开发（Windows）

## 1. 下载器封装要点（逐个都是实测坑）

- **合并音视频必须显式传 ffmpeg 路径**：`--ffmpeg-location <resolve_ffmpeg()>`。pip 装的 imageio-ffmpeg 二进制文件名带版本号（如 `ffmpeg-win-x86_64-v9.0.2.exe`）不在 PATH，yt-dlp 找不到 ffmpeg 时**静默不合并**，留下 `xxx.f30032.mp4` + `xxx.f30280.m4a` 两个流文件（下游转写拿不到音轨）。验收时检查 source 目录只余一个 mp4。
- **格式选择加逐级回退链**：竖屏/低清源 `height<=360` 可能无任何匹配，yt-dlp 直接报 `Requested format is not available`。用：
  ```text
  bv*[height<=N]+ba/b[height<=N]/bv*+ba/b/worst
  ```
- **网络参数**：`--socket-timeout 20 --retries 3 --newline`（逐行进度便于日志）。外网站点（YouTube）本机直连可能整体超时挂死——可达性探测用 `--simulate` + 5s 超时跑一次看 stderr，不要直接跑全量下载等它超时。代理支持：`APP_PROXY` 环境变量或常见本地端口（127.0.0.1:7890/10809）探测注入。
- **缓存幂等保留元信息**：同视频重复提交秒级返回的前提是命中缓存时读取已有 meta.json 合并更新，不要用新建空对象覆盖——实测空对象覆盖会把首次下载保存的标题/时长洗成空。

## 2. 平台字幕（第一级转写源）

- **B站 cc/AI 字幕需登录态**：无 Cookie 时 `--list-subs` 只返回 danmaku（弹幕），且 stderr 有 `Subtitles are only available when logged in`。拿真实字幕要 `--cookies-from-browser <browser>` 或 cookies.txt；danmaku 是弹幕不是语音转写原料，不得当字幕用。
- 下载字幕：`--write-subs --sub-langs ai-zh,zh-Hans,zh-CN,zh --sub-format json3/srt/vtt/best`，排除文件名含 danmaku 的产物。json3/srt/vtt 各写一个解析器归一成 `{start_ts, end_ts, text}` jsonl。

## 3. 音频抽取（转写前置）

```text
ffmpeg -y -i <src> -vn -ac 1 -ar 16000 -f wav <out>/audio.wav
```

16k/单声道/pcm_s16le 是语音识别标准输入（SenseVoice 等）。抽取后用 `ffmpeg -i` 查 Duration/Stream 核对规格。已有 >44 字节的 wav 跳过重抽（幂等）。

## 4. faster-whisper 本地保底（实测通过路径）

- **先固定依赖与模型端点**：安装 `faster-whisper` 后显式 `pip install "av>=15,<16"`——av 14 在 Windows 编不出 wheel，av 19 没有 `metadata_errors` 参数，会在 `model.transcribe()` 处 TypeError；转写入口在创建模型前设 `os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")`，避免 HuggingFace 直连超时。用一个小 wav 验证 `decode_audio()` 能返回数组，再跑整段。
- **VAD 过滤成 0 段时先关 VAD**：`vad_filter=True` 可能把背景音乐重/人声断续的视频全部滤掉，模型加载与音频解码正常但秒级返回 0 段。保底路径用 `vad_filter=False`，并保留 `APP_WHISPER_VAD=1` 作为显式开关。
- **CPU 默认 `beam_size=1`**：`beam_size=5` 在 10 分钟中文音频上要烧几十分钟 CPU；`WhisperModel("small", device="cpu", compute_type="int8")` + `beam_size=1` 是可用起点，模型名与 beam 都留环境变量。不要用 wall-clock 短就判失败，查 python 进程 CPU 时间判断是在算还是挂死。
- **空产物要区分「无语音」与「通道故障」**：先打日志列出实际段数，再落盘；0 段返回 None 让上层报具体原因，不写空 jsonl 冒充成功。验收抽查开头几段是否贴合视频实际语音，而非只看文件存在。

## 5. SenseVoice API Key 与网络异常

- **发请求前做 Key 预检**：读进程环境，缺失时在 Windows 用 `winreg` 查 `HKCU\Environment` 兜底，因为新设的用户级环境变量不会自动进入已运行的父进程。发现非 ASCII（尤其省略号）、非 `sk-` 前缀、明显过短就直接提示疑似打码/截断并降级，避免 urllib3 在 `Authorization` 头 latin-1 编码阶段炸栈。
- **每个转写片段单独 try/except**：HTTP、超时、编码异常只影响当前片段；连续失败数次后退出本通道并交下一降级级，不让单片段异常中断整个任务。
- **分片循环上界按 WAV 时长算**：ffmpeg 对越界 `-ss` 会产出约 78 字节仅文件头的 wav，`st_size<=44` 之类的阈值拦不住，循环会空转到上限（实测 683 号分片跑在 10.7 分钟音频上）。用标准库 `wave` 读 `nframes/framerate` 得时长，`max_idx = int(duration/slice_len)+1`，空片判据阈值提到 1KB。
- **跑分片前先做单片段探针**：用 30 秒小切片调一次转写 API 看真实响应；HTTP 401 时再用只读 `GET /v1/user/info` 复测，区分「Key 失效」与「模型/端点问题」——Key 失效就直接降级，不要让整条管道静默失败后跌进几十分钟的本地转写重算。

## 6. 真实测试素材获取

- 本地素材：ffmpeg 合成 `testsrc=duration=10` + `sine` 音轨（10 秒、秒级生成）。
- B站真实 BV 号：不要编造（会报 deleted/geo-restricted），从热门 API 取：
  ```powershell
  Invoke-RestMethod -Uri "https://api.bilibili.com/x/web-interface/popular?ps=5&pn=1" -Headers @{"User-Agent"="Mozilla/5.0"} | Select-Object -ExpandProperty data | % { $_.list | Select bvid,title,duration }
  ```
- 验收矩阵：本地文件直通 + 横屏 URL + 竖屏 URL（触发格式回退）各一条真实跑通。

## 6b. 关键帧提取（PySceneDetect 0.7）

- 检测循环在 `SceneManager` 上：`sm.detect_scenes(video, show_progress=False)`；0.6 的 `video.detect_scenes(sm)` 写法在 0.7 报 `AttributeError: 'VideoStreamCv2' object has no attribute 'detect_scenes'`。
- 零场景切换（静态画面类视频）回退均匀抽帧；每场景取代表帧用 `ffmpeg -ss <ts> -i <src> -frames:v 1 -q:v 2`。
- 帧索引落盘 `frames.json`、VLM 帧描述落盘 `descriptions.json` 做缓存，重复组装不重提取不重调 API。
- 视觉 API 传图用 base64 内联（`data:image/jpeg;base64,...`）：主流国产视觉 API 已支持，不需要图床中转；部分后端有最小面积校验（如 >200px），用真实帧测试而不是 1px 探针。
- 长视频（≥10 分钟）直接放弃场景检测，改 ffmpeg 定点 seek 均匀采样：瓶颈是 OpenCV 逐帧解码而非检测算法（17 分钟/204MB 视频 `frame_skip=2` 仍 >12 分钟零产出），而 `-ss <ts> -i` seek 不解码前置帧、单帧 O(1)。实测 17 帧/10.8s。短于阈值（如 <10min）保留 PySceneDetect，切点更准。
- 帧数按时长封顶（约 1 帧/分钟，夹在 [6, 请求值] 之间）：帧只服务画面理解，过密只推高下游 VLM 调用成本。
- 本地文件进管道没有平台元数据：不走 yt-dlp 下载的本地视频没有 info.json，`meta.duration` 为 0 会让按时长计算的采样/分片直接报「无法确定视频时长」。时长探针分类型兜底：wav 用标准库 `wave`（nframes/framerate），视频用 cv2 读 `CAP_PROP_FRAME_COUNT / CAP_PROP_FPS`（scenedetect 已带 cv2 依赖，零新增）。
- 提取精度暴露为用户可选参数而非纯自动决策：seek 采样（长视频秒级）与逐帧场景检测（长视频 10min+ 但切点更准）耗时差几十倍，让用户按内容价值选（fast/precise 两档，全链路从 Web/CLI 穿透到提取函数）；帧索引缓存记录 precision 字段，切换档位自动失效重提，避免旧档缓存冒充新档结果。

## 6c. LLM 摘要的 JSON 解析与重试

- 要求「只输出 JSON」时模型可能把 JSON 嵌在字符串字段里再包一层：解析器先剥 markdown 栅栏取首尾大括号，解出后若主字段本身以 `{` 开头再做一次嵌套解包。
- 免费档 LLM 的 503/读超时是波动不是故障：429/5xx 自动重试 2 次（5s/15s 退避），非 5xx 不重试直接报错。

## 1b. 平台识别与 Cookie 登录（DR-38/39）

- **识别层与下载层分开看待**：`detect_source` 的平台表决定来源标记与深链格式，下载兼容面由 yt-dlp 提取器决定（`--list-extractors` 实测远大于识别表，含抖音/西瓜/微博/小红书/Twitter/Vimeo/Twitch/腾讯/优酷）。未识别的 http(s) URL 标 unknown 仍交 yt-dlp 通用处理，不要当成不支持直接拒绝。
- **平台表用数据结构而非 if 链**：`(域名关键词, source_type, ID 提取正则)` 列表驱动，正则 None 时回落 URL 哈希（去重仍有效）。新增平台只加一行。
- **视频号与快手没有 yt-dlp 提取器**，不要试图用通用逻辑硬跑；标记为暂不支持。
- **Cookie 走「引导登录」而非让用户手动导出**：playwright `launch(channel="msedge", headless=False)` 复用本机 Edge 弹可见窗口，用户在窗口里登录，轮询目标域关键 Cookie（B站=SESSDATA、抖音=sessionid、小红书=web_session、微博=SUB）出现即捕获，导出 Netscape 格式（yt-dlp `--cookies` 原生兼容），失败自动降级内置 chromium。
- **Cookie 缓存按站点分文件**（`<data>/cookies/<site>.txt`），下载时按 URL 匹配站点自动带上（`ytdlp_cookie_args(url)`）；失效判定靠下载报错关键字（login/logged in/登录/premium），命中且允许交互（非 Linux 容器，`APP_INTERACTIVE` 可覆盖）就重新弹窗引导，重试一次。
- **长操作（登录等待）走后台线程+轮询端点**，不要在 API 请求里阻塞 300 秒；参考 `/api/cookies/{site}/login`（202 立即返回）+ GET 状态查询的模式。

## 6d. 单命令编排与任务状态

- 首次处理时 meta 尚未落盘：编排层若只用 video_id 反查 meta 取源，首次 ingest 必报「无源信息」并立即 failed。命令层把原始 URL/路径作为 `src` 参数传进编排函数，meta 存在时才优先用 meta。
- **统计与列表分开返回**：列表接口同时返回 stats（全量各状态计数，基于所有任务算）与 tasks（筛选+分页后的当前页）；stats 绝不能由筛选后的列表推算——实测点击「处理中(0)」卡片会把其他状态统计也刷成 0。配套分页（page/page_size 上限保护/total/pages）与 keyword 模糊搜索。
- **py_compile 只查语法不查名字解析**：`NameError`（漏 import、调用了未定义函数）必须 import + 最小调用实跑才暴露；edit/重写后跑一次模块级 smoke，别把「编译通过」当完整验证。
- 状态落 `<data>/videos/<id>/task.json` 的 stage + detail + updated_at，作为唯一状态源，命令层不共享内存状态。
- `watch` 要带陈旧心跳检测：updated_at 超 10 分钟未更新且 stage 不在 queued 时打印「进程可能已退出」并返回非零，否则父进程死后会无限傻等。
- 后台执行先证实再依赖：子进程每 5 秒向一个文件追加时间戳，另起一次独立 exec 读该文件并查进程，验证子进程能否跨会话存活；未验证通过时 `ingest` 默认同步执行，异步队列留给常驻服务层。
- **删除分两档且默认只清任务记录**：DELETE 端点带 `mode=record|all`——record（默认）只删 task.json/meta.json，保留知识库条目与 source/产物；all 才级联删 KB 行与目录。用户明确纠偏过「删除应只清任务记录而非全量数据」：源视频是重处理/换模型重识别/播放的锚点，误删的代价（重下重跑全管道）远大于保留。前端两个按钮分开（清除记录=普通样式，彻底删除=红色+不可恢复警告），响应里返回删除明细（kb_deleted/dir_deleted）供提示。
- **上传副本在拷入工作目录后即删**：incoming 临时落盘的源文件在管道把它拷进 `videos/<id>/source/` 后没有保留价值，管道完成步骤顺手 unlink（按路径 is_relative_to incoming 判定），否则每次上传永久累积一份副本。

## 6e. 端到端验收集材

- 端到端验收用 ≤3 分钟的 B站视频跑完整 ingest（下载→转写→视觉→摘要），迭代循环快；长视频关键帧成本已被 seek 采样解决（见 6b），17 分钟视频全流程也可在分钟级跑完。
- 验收看产物内容是否贴合视频实际语音与画面（摘要主题、段落文本、时间戳），不看命令退出码。

## 7. 卡死进程的诊断与清理

- PowerShell `Start-Process` **没有** `-Timeout` 参数（会报参数绑定错误）；限时等调用 `Wait-Process -Timeout <s>`，超时 `$p.Kill()`。
- yt-dlp 长时间无输出时先查产物目录与 `Get-Process yt-dlp`，判断是下载中还是挂死；挂死 kill 后删半成品目录再重跑。
- exec 管道里跑长下载命令要设 `yieldMs` 足够大或改 background 会话 + poll 跟踪，否则命令句柄提前返回。