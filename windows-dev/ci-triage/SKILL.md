---
name: ci-triage
description: 推送后收 Actions 失败邮件、CI 持续失败、改 workflow 前后。邮件签名定位故障层，API 限流时取证，YAML 本地预验证。
---

# GitHub Actions CI 失败排障

按序执行；每步给出命令与判定标准。

## 1. 先从失败邮件/标题判读故障层，再决定去哪找证据

- 标题或正文显示工作流 **name**（如 `ci: All jobs have failed`）→ job 已运行，看失败步骤与耗时：耗时只有几秒 = checkout/setup 阶段就挂（查 action 配置，不是构建命令）；跑了一两分钟 = 构建/扫描步骤挂。
- 标题显示**文件路径**（如 `.github/workflows/ci.yml - develop`）且正文为 `No jobs were run` → **YAML 解析失败**，job 根本没创建。直接跳到第 4 步本地解析验证，不要去找 job 日志。

## 2. 用工作流文件的 git 历史定位失败起点

```bash
git log --oneline --follow -- .github/workflows/*.yml
```

失败起点 = 改工作流的那个提交（逐个 diff 核对改动引入了什么）。纯文档提交也失败 → 故障是基础设施级的，与代码无关，不用查业务 diff。

## 3. 取日志与状态（gh 缺失或 API 受限时的三条路）

1. gh CLI：`gh run view <id> --log-failed`（安装且已登录时首选）。
2. REST API（public 仓库可匿名，限额按出口 IP 共享、易耗尽）：
   `GET /repos/{owner}/{repo}/actions/runs?per_page=N` 拿 run_id，
   `GET .../actions/runs/{run_id}/jobs` 拿每个 step 的 conclusion。
3. badge SVG 兜底（返回体含 passing/failing 字样）：
   `https://github.com/{owner}/{repo}/actions/workflows/ci.yml/badge.svg?branch=develop`

比对「已推送内容 vs 磁盘」确认推送完整：`git show <sha>:<path>` 与本地文件 diff。修复合入后，这次 push 本身触发的 run 就是验证；限流期等失败/成功邮件即可。

## 4. 改 workflow 前后都用真实解析器本地验证

```js
// yaml 包用 parse()；js-yaml 才是 load()，混用会报 "YAML.load is not a function"
const YAML = require('yaml');   // 可从 <GLOBAL_NODE_MODULES>/openclaw resolve
const doc = YAML.parse(fs.readFileSync('.github/workflows/ci.yml', 'utf8'));
console.log(Object.keys(doc), Object.keys(doc.jobs));
```

解析成功后核对语义：`name` 是否存在、`jobs` 键齐全、出问题步骤的键结构是否符合预期。GitHub 端解析失败的实证特征：运行通知里工作流名显示为文件路径。

## 5. 本次已踩实的工作流坑（修复模式）

- `setup-node` 配 `cache: npm` 时，若 lockfile 不在工作区根（子目录 checkout，如 `path: app-web`），必须加 `cache-dependency-path: app-web/package-lock.json`，否则 setup 阶段秒挂。
- 「报告型不阻断」的扫描步骤（dependency-check 等）：删掉 `--failOnCVSS N` 类阈值参数并加 `continue-on-error: true`；留参数会让 job 在发现高危项时失败，与报告型口径矛盾。
- 步骤级 `env:` 必须与 `with:` 同级；嵌进 `with:` 块里是缩进错误，触发第 1 步的 `No jobs were run`。
- YAML 里 `${{ secrets.X }}` 表达式合法；用脚本生成/编辑 workflow 文件后，grep 确认没有 `***` 掩码字面量残留。

## 6. 修复提交与验证

- 提交信息写清两个 job 各自的根因与引入提交（用第 2 步的结论）。
- push 后用第 3 步任一路径确认新 run 通过；受限期明确告知用户「以邮件为准」。
