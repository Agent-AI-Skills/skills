# agent-skills

> [!IMPORTANT]
> Moved to the [Agent-AI-Skills](https://github.com/Agent-AI-Skills) org. This URL is archived and read-only. See [Agent-AI-Skills/skills](https://github.com/Agent-AI-Skills/skills) for the latest; flagship repo: [interface-as-world](https://github.com/Agent-AI-Skills/interface-as-world).

[中文](./README.md) | **English**

Battle-tested AI agent skills (AgentSkills / Claude Code `SKILL.md` format) distilled from real-world projects where every lesson was paid for in production.

Every skill documents real failure modes — actual error messages, root causes, and working fixes — not generic best-practice advice.

## This Is Not a Tutorial Collection

The internet doesn't lack "best practices". What it lacks is **pitfall records with real error samples**. Every skill in this repo was iterated against a live production environment, for example:

- Silent "everything on one line" corruption caused by mixed line endings (CRLF/LF segments within a single file)
- Two-sided fix for Windows console GBK vs UTF-8 output
- Locating the Docker Desktop CLI for per-user installs, and unblocking builds behind China-network proxies
- The only viable path to compile embedded PostgreSQL + pgvector on Windows
- Inno Setup offline installers: no console windows, uninstall data protection, component downgrade handling

## Structure

```
agent-skills/
├── workflow/          Workflow & methodology
├── windows-dev/       Windows dev lifecycle
├── frontend-vue/      Vue3 frontend
├── audit/             Security audit & remediation
├── ai-rag/            RAG & video knowledge base
├── content-tools/     Content tools
└── openclaw/          OpenClaw-specific
```

## Skill Index

### workflow/ — Workflow & Methodology

| Skill | Description |
|---|---|
| execution-excellence | Four-phase engineering execution discipline: plan → divide → verify → distill. |
| primary-source-research | Primary-source research delegation: official docs/source only, every claim traceable. |
| business-system-dev | Seven-stage full-stack feature pipeline: Vue3 + Spring Boot + MyBatis Plus. |
| [interface-as-world](https://github.com/Agent-AI-Skills/interface-as-world) (flagship standalone repo) | Interface-as-world — studio-grade UI methodology: three-direction gate, screenshot polish loop, tiered gates, anti-AI-slop redlines, plus zero-dependency screenshot/appearance-ledger scripts. |

### windows-dev/ — Windows Dev Lifecycle

| Skill | Description |
|---|---|
| windows-file-surgery | Multi-anchor patching & secrets-safe scripting: EOL detection, atomic writes, five-point verification, masked-literal handling. |
| python-cli-bootstrap-windows | Python CLI project bootstrap: venv, ffmpeg via pip, dual-side GBK fix, doctor self-check pattern. |
| docker-python-productize-windows | Dockerize Python projects: per-user install CLI discovery, China mirror builds, container boundary contracts, image slimming. |
| windows-offline-installer-inno | Inno Setup offline installer: embedded Python+PostgreSQL+pgvector, pythonw tray, uninstall data protection. |
| backend-jar-docker-release | JAR release to Docker: build → deploy → artifact verification, the `--force-recreate` trap, version anchoring, smoke tests. |
| ci-triage | GitHub Actions CI failure triage: fault-layer from email signatures, API rate-limit forensics, local YAML pre-validation. |

### frontend-vue/ — Vue3 Frontend

| Skill | Description |
|---|---|
| frontend-vue-spa-windows | Vue3+Vite SPA bootstrap with FastAPI: IPv4 binding, TS contracts, three-layer integration, SPA hosting. |
| frontend-design-token-sweep | Design token sweep: legacy color replacement, self-reference repair, undefined-variable audit, logo consolidation. |
| vue-dark-mode | Dark mode end to end: three-state theme service, token flipping, antd v3 overrides, dual-theme smoke tests. |
| frontend-vue-i18n | UI text migration to vue-i18n@9: key-set verification, ConfigProvider, reverse-consumption checks. |
| frontend-ui-debug-cdp | Headless UI testing with system Chrome+CDP+Playwright: layout collapse diagnosis, login-state screenshots, temp-credential restoration discipline. |

### audit/ — Security Audit & Remediation

| Skill | Description |
|---|---|
| package-structure-audit | Java package structure audit: circular dependencies, God classes, package migration, controller splits, docker/SQL layout. |
| disk-redundancy-audit | Disk redundancy analysis with graded verdicts: 🔴 safe to delete / 🟡 user decision / 🟢 keep. |
| frontend-vuln-scan | Frontend vulnerability scan: dual-pass dependency audit + source-pattern scanning (crypto/XSS/secrets/tokens/prototype pollution/postMessage), graded findings with joint front/back-end remediation plans. |
| vuln-fix-dispatch | Audit findings → remediation plan → multi-agent worktree parallel fixes: file-disjoint batches, build-time vs runtime injection models, two-pass diff review, revert & post-rebase re-verification, Burp rescan semantics. |
| sonar-report-audit | SonarQube report PDF parsing & authenticity audit: issue dedup, line-number sampling, branch identification, coverage mirage detection, remediation priorities. |

### ai-rag/ — RAG & Video Knowledge Base

| Skill | Description |
|---|---|
| python-pgvector-rag | Python+pgvector RAG: embedding dimension probing, vector literal casting, jieba Chinese full-text, multimodal chunk fusion, MCP wrapping. |
| video-pipeline-ytdlp | yt-dlp+ffmpeg video pipeline: format fallback chains, guided cookie login, transcription degradation chain, keyframe sampling, task state machine. |

### content-tools/ — Content Tools

| Skill | Description |
|---|---|
| image-pdf-reading | Image-based PDF reading: pymupdf rendering + visual transcription, with text-layer detection criteria. |
| wechat-article-fetch | WeChat official-account article full-text extraction (the primary path when readability extractors fail). |
| logo-bitmap-vectorize | Bitmap logo → vector SVG: contour tracing, knockout countershapes, render self-check with size ladder. |

### openclaw/ — OpenClaw-Specific

| Skill | Description |
|---|---|
| openclaw-migrate | OpenClaw backup & machine migration: `openclaw backup` flow and asset checklist. |
| exec-service-lifecycle-windows | Long-running service management for agent exec sessions: bookkeeping-vs-OS reconciliation, process recycling patterns, standard restart sequence. |

## Usage

- **Claude Code**: copy a skill folder into `~/.claude/skills/`
- **OpenClaw**: place into the agent's workshop-skills or skills directory
- Skills are plain markdown instructions — adapt the placeholders (`<PROJECTS_DIR>`, `<app>`, `APP_*` env vars) to your environment.

## Environment Notes

- `windows-dev/` and `frontend-vue/` assume Windows + PowerShell 5.1 + Node/Python; most pitfalls apply on other platforms too.
- The `openclaw/` group depends on the OpenClaw runtime (exec sessions, workshop mechanics); all other groups are platform-agnostic.
- Privacy: this repo contains no real paths, credentials, or company information; project prefixes are generalized to `APP_*`.

## License

[MIT](LICENSE)
