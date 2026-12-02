# agent-skills

> [!IMPORTANT]
> ⛔ 本仓已迁移至 [Agent-AI-Skills](https://github.com/Agent-AI-Skills) 组织，本址归档只读。最新版本见 [Agent-AI-Skills/skills](https://github.com/Agent-AI-Skills/skills)；旗舰独立仓：[interface-as-world](https://github.com/Agent-AI-Skills/interface-as-world)。
>
> [!IMPORTANT]
> ⛔ Moved to the [Agent-AI-Skills](https://github.com/Agent-AI-Skills) org. This URL is archived and read-only. See [Agent-AI-Skills/skills](https://github.com/Agent-AI-Skills/skills) for the latest.

**中文** | [English](./README.en.md)

经过真实项目反复试错沉淀的 AI Agent 技能集（AgentSkills / Claude Code `SKILL.md` 格式）。

Battle-tested agent skills distilled from real Windows development projects. Every skill documents real failure modes — actual error messages, root causes, and working fixes — not generic best-practice advice.

## 这不是教程合集

网上不缺「最佳实践」，缺的是**带真实报错样本的踩坑记录**。本仓库每个 skill 都是生产环境实测迭代出来的规程，例如：

- 混合行尾（同一文件内 CRLF/LF 段落混用）导致的「单行超长」静默破坏
- Windows 控制台 GBK 与 UTF-8 输出的双侧修复
- Docker Desktop 用户级安装的 CLI 定位与国内网络构建卡死
- 嵌入式 PostgreSQL + pgvector 在 Windows 上的唯一可行编译路径
- Inno Setup 离线安装器的无黑窗、卸载数据保护与组件降级

## 目录结构 / Structure

```
agent-skills/
├── workflow/          工作流与方法论 / Workflow & methodology
├── windows-dev/       Windows 开发全生命周期 / Windows dev lifecycle
├── frontend-vue/      Vue3 前端实测系列 / Vue3 frontend
├── audit/             安全审计与修复 / Security audit & remediation
├── ai-rag/            RAG 与视频知识库 / RAG & video knowledge base
├── content-tools/     内容处理工具 / Content tools
└── openclaw/          OpenClaw 平台专用 / OpenClaw-specific
```

## 技能索引 / Skill Index

### workflow/ — 工作流与方法论

| Skill | 说明 / Description |
|---|---|
| execution-excellence | 工程执行四阶段纪律：规划→分治→验证→沉淀。Engineering execution discipline loop. |
| primary-source-research | 一手来源调研任务书：只查官方文档/源码，每条主张可溯源。Primary-source research delegation. |
| business-system-dev | Vue3+Spring Boot+MyBatis Plus 业务功能七阶段开发流水线。Full-stack feature pipeline. |
| [interface-as-world](https://github.com/Agent-AI-Skills/interface-as-world)（旗舰独立仓） | 界面即世界——设计工作室级 UI 方法论：三方向门、打磨环截图迭代、分级门禁、反 AI 味红线，附零依赖截图/外观账本脚本。Studio-grade UI design methodology. |

### windows-dev/ — Windows 开发全生命周期

| Skill | 说明 / Description |
|---|---|
| windows-file-surgery | 多锚点补丁与涉密脚本编写：EOL 探测、原子写、校验五件套、脱敏字面处理。Multi-anchor patching & secrets-safe scripting. |
| python-cli-bootstrap-windows | Python CLI 项目开工：venv、ffmpeg pip 路线、GBK 双侧修复、doctor 自检模式。Project bootstrap. |
| docker-python-productize-windows | Docker 化 Python 项目：用户级安装定位、国内镜像构建、容器边界契约、镜像瘦身。Dockerize & slim. |
| windows-offline-installer-inno | Inno Setup 离线安装器：嵌入式 Python+PostgreSQL+pgvector、pythonw 托盘、卸载数据保护。Offline installer. |
| backend-jar-docker-release | 后端 jar 发版部署：构建→部署→产物核验，--force-recreate 陷阱、版本锚定、冒烟判定。JAR release to Docker. |
| ci-triage | GitHub Actions CI 失败排障：邮件判读故障层、API 限流取证、YAML 本地预验证。CI failure triage. |

### frontend-vue/ — Vue3 前端实测系列

| Skill | 说明 / Description |
|---|---|
| frontend-vue-spa-windows | Vue3+Vite SPA 开工连 FastAPI：IPv4 监听、TS 契约、三层联调、SPA 托管。SPA bootstrap. |
| frontend-design-token-sweep | 设计令牌统一清扫：旧色替换、自引用修复、未定义变量审计、Logo 收口。Design token sweep. |
| vue-dark-mode | 暗色模式完整落地：三态主题服务、令牌翻转、antd v3 组件覆盖、双主题冒烟。Dark mode. |
| frontend-vue-i18n | UI 文案迁移 vue-i18n@9：键一致校验、ConfigProvider、反向消费检查。i18n migration. |
| frontend-ui-debug-cdp | 系统 Chrome+CDP+Playwright UI 实测：布局塌陷诊断、登录态截图、临时凭据还原纪律。Headless UI debugging. |

### audit/ — 安全审计与修复

| Skill | 说明 / Description |
|---|---|
| package-structure-audit | Java 包结构审计：循环依赖、God Class、迁包解环、控制器拆分、docker/SQL 布局。Package structure audit. |
| disk-redundancy-audit | 目录冗余分级分析：🔴 可删 / 🟡 用户决策 / 🟢 保留。Disk redundancy audit. |
| frontend-vuln-scan | 前端漏洞扫描：依赖双轮 audit + 源码模式扫描（加密/XSS/密钥/token/原型污染/postMessage），产出分级清单与前后端联动修复计划。Frontend vulnerability scan. |
| vuln-fix-dispatch | 审计漏洞清单→修复计划→多 agent worktree 并行修复：批次按文件不相交划分、构建期/运行时注入模型判定、两轮 diff 复核、回退与 rebase 后复核、Burp 复扫口径。Multi-agent vulnerability remediation. |
| sonar-report-audit | SonarQube 报告 PDF 解析与真实性审计：issue 去重、行号抽查、分支判定、覆盖率假象识别、修复优先级。SAST report audit. |

### ai-rag/ — RAG 与视频知识库

| Skill | 说明 / Description |
|---|---|
| python-pgvector-rag | Python+pgvector RAG 知识库：embedding 维度实测、vector 字面量 cast、jieba 中文检索、多模态 chunk 融合、MCP 封装。pgvector RAG. |
| video-pipeline-ytdlp | yt-dlp+ffmpeg 视频管道：格式回退链、Cookie 引导登录、转写降级链、关键帧采样、任务状态机。Video ingestion pipeline. |

### content-tools/ — 内容处理工具

| Skill | 说明 / Description |
|---|---|
| image-pdf-reading | 图片型 PDF 读取：pymupdf 渲染 + 视觉转录，含文本层探测判据。Image-based PDF reading. |
| wechat-article-fetch | 微信公众号文章全文抓取纯文本（readability 抽取器失效的主路径）。WeChat article fetch. |
| logo-bitmap-vectorize | Logo 位图转矢量 SVG：轮廓追摹、白文镂空、渲染自查尺寸梯。Bitmap logo vectorize. |

### openclaw/ — OpenClaw 平台专用

| Skill | 说明 / Description |
|---|---|
| openclaw-migrate | OpenClaw 备份与换机迁移：`openclaw backup` 流程与资产清单。OpenClaw migration. |
| exec-service-lifecycle-windows | agent exec 长驻服务管理：簿记滞后对账、进程回收规律、标准重启序。Long-running service lifecycle. |

## 使用方式 / Usage

- **Claude Code**：将 skill 目录复制到 `~/.claude/skills/`
- **OpenClaw**：放入 agent 的 workshop-skills 或 skills 目录
- Skills are plain markdown instructions — adapt the placeholders (`<PROJECTS_DIR>`, `<app>`, `APP_*` env vars) to your environment.

## 环境基准 / Environment Notes

- `windows-dev/` 与 `frontend-vue/` 以 Windows + PowerShell 5.1 + Node/Python 为基准，多数坑在其他平台同样成立
- `openclaw/` 组依赖 OpenClaw 运行时（exec 会话、workshop 机制），其余组平台无关
- 项目隐私：仓库内不含任何真实路径、凭据与公司信息，项目前缀已泛化为 `APP_*`

## License

[MIT](LICENSE)
