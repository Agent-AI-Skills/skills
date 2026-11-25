---
name: vue-dark-mode
description: Vue SPA 暗色模式/深色主题/主题切换落地时读。产出三态主题服务、暗色令牌表、antd 组件覆盖与双主题冒烟验证。
---

# Vue SPA 暗色模式完整落地

## 前置摸底（决定技术路线）
1. 查组件库版本：ant-design-vue v3 无 theme algorithm（编译产物 CSS 无变量），antd 侧走手写 `[data-theme='dark']` 覆盖；v4+/v5 用 ConfigProvider `theme.algorithm` 优先。
2. 区分品牌令牌的前景/背景语义：grep `var(--nav)` 等品牌色的全部使用处——全部是 SVG fill/文字色（前景墨色）则暗色下直接翻转；同时用于背景与前景则先拆成两个令牌再翻转，否则 Logo/文字在暗底上消失。
3. 确认样式已令牌化（未清扫先走 frontend-design-token-sweep）：硬编码色不跟令牌表，是暗色遗漏的主源头。

## 主题服务（composables/useTheme.js）
三态 light/dark/system；localStorage 持久化；`matchMedia('(prefers-color-scheme: dark)')` 加 change 监听供 system 态实时跟随；watchEffect 把生效主题写 `document.documentElement.dataset.theme`。核心：

```js
const t = theme.value === 'system' ? (systemDark.value ? 'dark' : 'light') : theme.value
applied.value = t
document.documentElement.dataset.theme = t
```

## 切换入口
顶栏加单按钮循环（light→dark→system），每个态一个 feather 风格 SVG（sun/moon/monitor），title 用 `$t('header.theme.' + theme)` 三态文案；图标体系必须与既有顶栏一致。

## 暗色令牌表
`:root` 之后加 `[data-theme='dark'] { ... }` 覆盖语义令牌；语义别名（`--text-primary: var(--text-800)`）引用中间档，只覆盖中间档即可全链路跟随。覆盖清单：背景三层、文字八档、边框三级、品牌墨色翻转、软色板改 rgba(var(--x-rgb), α)、阴影七级换黑基加深、`--accent-hover` 暗色下亮一档（--accent-400）。

## antd v3 组件覆盖（写在 dark 块内）
覆盖清单：`.ant-input`/`.ant-input-number`/`.ant-input-affix-wrapper`/`.ant-select-selector`/`textarea.ant-input`（背景+边框+文字）、placeholder 色、`.ant-select-dropdown`/`.ant-select-item`（含 active/selected 态）、`.ant-modal-content`/`.ant-modal-header`/`.ant-modal-close-x`、`.ant-form-item-label > label`、`.ant-table` 与表头、`.ant-checkbox-inner`/`.ant-radio-inner`、`.ant-btn-default`、`.ant-slider-rail`、`.ant-tooltip-inner`。取值全部引用暗色令牌。

## 白底清扫（暗色遗漏的主源头）
grep `background:\s*(#fff\b|#ffffff|white)\s*;` 全部改 `var(--bg-secondary)`——浅色下同值零视觉变化，暗色下自动变深。典型遗漏：侧边栏容器、卡片、弹层（设置页侧栏最常见）。

## 双主题冒烟（Playwright）
1. 登录态注入（ADMIN 页面用临时改密法，见 frontend-ui-debug-cdp）。
2. `localStorage.setItem('app-theme', 'dark')` → reload → 断言 `document.documentElement.dataset.theme === 'dark'` 且 `getComputedStyle(.app-root).backgroundColor` 变化。
3. 每主题三页截图；顶栏按钮循环点击验证 stored 与 applied 联动。
4. 截图目视检查遗漏浅色块（侧栏/卡片/弹层），命中补令牌后重跑。

## 生产形态验证
前端静态托管无容器时，vite.config 加 `preview: { port: 4173, proxy: { '/api': target 后端容器 } }`，`npm run preview` 即 nginx 形态等价（dist 产物 + 反代），在构建产物上复跑双主题验证。

## 验收
npm run build 过；双主题三页截图目视无浅色遗漏块；循环切换 stored/applied 一致；system 态跟随系统实际值。