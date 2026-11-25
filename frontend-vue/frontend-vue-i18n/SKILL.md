---
name: frontend-vue-i18n
description: Vue3 UI 文案迁移到 vue-i18n@9：基建、语言包键一致校验、ConfigProvider、逐视图 $t。触发：UI 国际化、新增语言、中文文案迁移、语言切换器。
---

# Vue3 项目 UI 文案迁移到 vue-i18n@9

按序执行；每批（基建 / 每个视图）构建验证后再提交。

## 1. 基建三件套

```bash
npm install vue-i18n@9
```

- `src/i18n/index.js`：组合式 `legacy: false` + `globalInjection: true`（模板直接用 `$t`）；语言持久化到 localStorage 并回读；浏览器语言探测：`navigator.language` 以 `zh` 开头 → `zh-CN`，否则 `en-US`；`fallbackLocale` 设为现有用户的语言（不因迁移改变老体验）。
- `src/i18n/locales/<lang>.js`：语言包按模块组织（nav/common/<业务模块>）；**键结构与可见文案原则**——键值必须与现有硬编码文案逐字一致（如导航原文是「模板」就写「模板」，不趁迁移改词），迁移只换机制不改文案。
- `src/main.js`：`app.use(i18n)`。

键结构一致性用递归取键路径比对断言（键集合完全相等才算过）：

```js
const keyPaths = (o, p='') => Object.entries(o||{}).flatMap(([k,v]) =>
  typeof v === 'object' && v !== null ? keyPaths(v, p+k+'.') : [p+k]);
```

比对语言包用键路径集合，不要用 `includes("key: {")` 之类的文本匹配——语言包可能混用带引号/不带引号的键风格，文本匹配会误报。

## 2. 根组件接入（AntD 项目）

- 根模板包 `<a-config-provider :locale="antdLocale">`，`antdLocale` 用 computed 按当前语言返回 `ant-design-vue/es/locale/zh_CN` 或 `en_US`。
- **闭合标签插在首个 `</template>` 前**，不要按文件末尾匹配——SFC 根模板后面还有 script/style 块，按末尾匹配的正则会失配、只插开标签，构建报 `Element is missing end tag`。
- 头部加语言切换器：调 `setLocale`（写 i18n.global.locale + localStorage + `document.documentElement.setAttribute('lang', …)`），按钮加 active 态与 scoped 样式。

## 3. 逐视图迁移

- 迁移前把现有文案录成清单（grep 中文串，按含中文的非注释行统计），逐行全量输出不截断——超长行尾部的文案（如行尾的 `预估费用 ${{…}}`）会被截断藏住，迁移后才发现漏网；迁移后核对可见文案零变化——迁移只换机制不改文案。
- 作为存库键/归并键的文案不翻译（如分组名「默认」既是展示词又是数据写入与分组归并键），只迁 UI 消息与展示词；判定方法看该串是否参与数据写入或键匹配。
- 精确替换硬编码文案为 `$t('key')`，用「锚点数组 + 计数断言」执行：每条替换记录 n/total，n < total 说明锚点文本已漂移，逐条核对而不是静默跳过。同一条源串常在多处重复（异常处理共用同一兜底行，如 `message.error('异常：' + e.message)` 出现 4 次）——`replace()` 只换第一处，统一用 `t.split(from).join(to)` 全量替换并记录每条的实际替换次数，次数与取证计数不符即为漏网。每替换一批跑 `npm run build`。替换串从取证脚本输出的完整原文逐字节复制，不凭记忆重构——按钮文本可能无空格（实况 `>+ 新建 Agent`，写 `>+ 新建 Agent` 带空格不命中）；整行只有文案的独立文本行（如 `"保存昵称"`）按行级替换处理，套标签上下文的替换串不会命中。
- `<script setup>` 里用 `t()`（`const { t } = useI18n()`），`$t` 只存在于模板——computed/事件处理/message/Modal.confirm 里写 `$t` 是运行时错误，同文件模板里 `$t` 正常工作会掩盖它。静态 label 数组（如 tabs、统计卡）改成 `computed(() => […t(…)…])`，声明与闭合一起改（`const x = [` 变 `const x = computed(() => [`，闭合 `]` 补成 `])`），并确认 `const { t } = useI18n()` 声明在该数组之前——只改声明漏改闭合，构建报括号错误。两段式替换（原文→占位符→新代码体）先从文件取证确认实际变量名，两段命中后立即 grep 占位符残留——第一段吃掉原文而第二段锚点不命中（如变量实叫 `categories` 脚本里写 `tabs`）会把占位符字符串留在文件里，构成语法坏损。
- 模板内不写 TypeScript（`as any` 在 JS 项目是语法错误）；脚本里 import 的函数名不得与本地 ref 同名（`currentLocale` 函数与 ref 重名会触发 TDZ，import 时 `as getLocale` 重命名）。
- 往语言包对象插入新键前，先确认锚点行是否对象内最后一个键：末键行尾无逗号，直接在其后插新行会报 `Expected ',', got 'string literal'`（行号指向新行而非末键）。先给末键行补尾逗号再插入，插入后立即跑构建确认语法。
- 程序化编辑语言包后、跑构建前，先 `node --check src/i18n/locales/<lang>.js`：文本拼接（JSON.stringify 块 + 手动逗号/括号）极易产生语法错，vite 只报截断的「Failed to parse source for import analysis」+ file:line，无可用上下文，node --check 秒级给权威结论。不要用 `JSON.stringify(line)` 包装的逐行显示判断语法——引号被转义后显示形式与文件字节无法区分，会误判「文件没问题」。vite 报的行号可能是级联错误位置，以 node --check 的报错为准。
- 迁移与修复脚本自身先 `node --check <脚本文件>` 再执行：对象字面量键拼接（`{ 'k' + n: v }`）、辅助函数未定义、重复声明等语法错会在执行中段才爆，而脚本承担写盘——前面的语言包写入已经生效，各步骤加幂等守卫（目标已存在即跳过），中段崩溃后先核实已生效部分再重跑，不盲目整脚本重放。
- 语言包新增顶层模块时**整文件重写**（一次写全所有模块），不要用 `lastIndexOf('\n}')` 定位往嵌套结构里追加——嵌套对象下会插错层级、丢根括号；node --check 失败后直接整文件重建，不要逐行目测修补。

## 4. 提交前复核

- 双语言包键集合相等（键路径递归比对）、无占位符/密钥残留、代码块与标签配平。
- 反向消费检查：本批新增的每个语言包键必须在对应视图被消费——按键名+引号/逗号的存在性判定（`key'` 或 `key,`），不要用 `$t('key')` 字面量匹配，插值调用 `$t('key', { … })` 不会命中字面量。曾出现 uploadBtn 只进了语言包、视图按钮漏改。
- 中文残留检查排除 HTML 注释行（`<!-- … -->` 不渲染）：只统计非注释的含中文行，模板区段注释行会被误判为残留。排除清单同时覆盖 `console.*` 开发者日志、行内注释（`/* 静默 */` 等）与存库数据清洗正则——这些按口径保留中文，逐条核实为非 UI 文案后不迁移。
- 反向消费检查后预期一轮孤儿键清理：语言包注入/预设的键名与迁移实采键名不一致的键无消费者，成对删除（zh/en 同步）；顺带修正语义错配（如 placeholder 误绑 `common.*` 泛用键而非本模块键）。判定方法是拿未消费清单与实采键名逐一对照，同名即孤儿、近义即改绑定。
- 复核脚本自身防误判：t() 声明顺序检查只扫 `<script` 段并用负向断言定位独立 `t(`（裸 `indexOf("t('")` 会命中模板区 `$t(` 的子串）；预期计数（如某键消费 N 处）从取证实况推导，不拍脑袋预设——预设错值会把正确代码误判 FAIL。
- 文档层双语（README.md / README.en.md）逐节对齐：功能表、技术栈、项目结构双语同步新增条目——一方先行另一方落后即双语不一致。
- script 区无 `$t` 残留：按 `<script` 之后的文本段检查（模板区的 `$t` 合法，整文件文本检查会误报）。
- 默认语言不变（老用户零感知）；切换后 `localStorage` 与 `document.lang` 同步。
- `git status --porcelain` 与预期改动清单比对：只动 i18n 目录、main.js、根组件与已迁移视图和 package*.json，未迁移的视图不算遗漏（属后续批次）；新目录按 1 项计，不要按内含文件数预期。
