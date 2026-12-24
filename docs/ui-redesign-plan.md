# Studio UI 重构方案（零功能回退）

本文档记录 `preview/` Studio 界面的重构蓝图：方法论来源、现状诊断、设计规则、结构改造与功能对照。
目标是在不丢失任何既有交互的前提下，把界面从"高噪声面板叠加"收敛为"冷静、克制、信息密度可控的工作台"。

---

## 1. 方法论来源与许可

本次重构不新写自研 Skill，而是直接采用既有的开源 Skill 作为方法论指引。

### 选定

| 项目 | 值 |
| --- | --- |
| Skill | **`pbakaus/impeccable` v4.13.20** |
| 仓库 | <https://github.com/pbakaus/impeccable> |
| 许可 | **Apache-2.0** |
| 快照（2026-12-24） | ★ **130,261** / **7,973 forks** / last pushed **2026-12-24** |
| 安装方式 | `npx skills add pbakaus/impeccable` |

选择理由：该 Skill 明确区分 **Operate mode**（`mode-operate.md`，面向已经在使用的工具界面）与面向新建项目的模式，
并提供了与本次任务一一对应的重构手册：`distill.md`（去噪声）、`quieter.md`（降饱和 / 去光晕）、
`layout.md`（栅格与节奏）、`typeset.md`（字号阶梯）、`craft-floor.md`（基础工艺底线）。

> 说明：本仓库不内联、不复制该 Skill 的任何文件，仅在设计与验收时引用其规则；方法论归属上游作者（Apache-2.0）。

### 候选对比（2026-12-24 通过 GitHub API 实时查询）

| 候选 | 指标 | 许可 | 评估 |
| --- | --- | --- | --- |
| `anthropics/skills`（`skills/frontend-design`） | ★211,386 / 24,674 forks / pushed 2026-12-22 | Apache-2.0 | 新建页面的美学方向很强，对改造既有高密度工具界面着墨较少 |
| `nextlevelbuilder/ui-ux-pro-max-skill` | ★168,806 / 17,624 forks / pushed 2026-12-23 | MIT | 可检索的设计系统与 UX 规则库很强，但偏向 greenfield SaaS / Landing 脚手架 |
| `Leonxlnx/taste-skill` | ★133,003 / 9,046 forks / pushed 2026-12-24 | MIT | 艺术指导、编辑型页面很强，工具型界面重构不是重点 |
| **`pbakaus/impeccable`（选定）** | ★130,261 / 7,973 forks / pushed 2026-12-24 | Apache-2.0 | 有独立的 Operate mode 与 `distill` / `quieter` / `layout` / `typeset` / `craft-floor` 重构手册 |

---

## 2. 现状诊断（Before → After）

| # | 现象（Before） | 影响 | 处理（After） |
| --- | --- | --- | --- |
| 1 | 长资产路径横向溢出 `.asset-card`，压到相邻卡片 | 卡片栅格被撑破，读不到正文 | 卡片全部子项 `min-width: 0`，标题 / 副标题 / 指标一律单行省略 + `title` 悬浮全文 |
| 2 | `.drawer-tabs` 用 `repeat(4, 1fr)` 排 5 个页签（体检 / XR 装配 / 环境编排 / PICO / Agent） | `Agent` 被挤到第二行，右栏顶部永久错位 | 改为 `repeat(5, minmax(0, 1fr))` 单行五页签，底部细线指示器 |
| 3 | `.org-toolbar` 一次平铺 11 个控件（7 个 `<select>` + 视图切换 + 3 个按钮） | 两行密集换行，扫描成本高 | 主行只留视图切换 / 排序 / 筛选开关 / 3 个工具动作；6 个筛选下拉收进可折叠 `#org-filter-tray` |
| 4 | 画廊卡片堆 2 个高饱和 pill + 溢出副标题 + 4 个带框 chip + 会竖排的 `+ 放入环境` 按钮 | 单卡视觉噪声过大，按钮文字换行 | 统一三段式：标题行（1 行省略 + 1 个静默状态徽标）／副标题（1 行省略）／页脚（等宽数字摘要 + 不换行幽灵按钮） |
| 5 | `⌖ 3D 拾取` 渲染成缺字形方框；`.node-tree-overlay` 常开遮住画布左上角并显示无名节点 `. . .`；检视器工具栏两行堆叠 | 出现 tofu 字形，画布被遮挡 | 全量替换为内联 SVG；节点树默认折叠（`.open` 控制）；空节点名回退 `(unnamed node)` / `mesh_N`；工具栏单行分组 + 细分隔线 |
| 6 | 用原始 emoji 当图标（`💾` `📷` `🖼️` `📥` `⚠️` `🔥` `🧩` `⭐`）；`studio.css` 混用两套色板（`#080d14`/`#5ad8dc` 与硬编码 `#0f172a`/`#4cc9f0`）；`studio-app.js` 引用不存在的 `.drawer-card` | 跨平台字形不一致、配色割裂、样式失效 | 图标统一为单色内联 SVG；全部颜色收敛到 CSS 自定义属性；`.drawer-card` → `.panel-card` |
| 7 | `scene-panel.js` 6 张卡片全部常开；`emulator-panel.js` 在 `.panel-card` 外用裸 `<hr>`；`agent-bridge.js` 有 3 段互相嵌套、永远不可达的重复 `if (templateId === 'asset_refactor')` | 右栏过长、层级混乱、死代码 | 场景面板改为 `<details class="panel-section">` 渐进披露；PICO 面板改为两张 `.panel-card`；Agent 模板逻辑改为平铺 5 分支 |

---

## 3. 落地设计规则

### 3.1 色板与表面（`preview/studio/studio.css`）

- 冷静矿物墨色板：`--bg #0b0e14` / `--bg-rail #0f131b` / `--surface #141923` / `--surface-hover #1a2130` / `--surface-sunken #090c11`。
- 文本：`--text #edf2f8` / `--text-secondary #a2b2c8` / `--muted #8a9bb3`（在 `#141923` 上对比度 ≈ 6.22:1，在 `#1a2130` 上 ≈ 5.69:1，满足 WCAG AA）。
- 语义色：`--accent #4ec6d8`、`--green #4ade9f`、`--amber #f2c464`、`--red #f28482`，各带低饱和 `-soft` 背景。
- 移除：三层 radial-gradient 页面背景、零偏移霓虹光晕（`.brand-dot`、`.asset-card.selected`）、装饰性 `backdrop-filter`、全部硬编码 v2 十六进制色。
- 高度声明只保留一种：`1px` 发丝边框，或柔和偏移投影（浮层 `.batch-action-bar` 与 `.studio-modal-card` 仅保留投影），二者不叠加。

### 3.2 排版

- 单一无衬线栈：`-apple-system, BlinkMacSystemFont, "SF Pro Text", "PingFang SC", "Segoe UI", sans-serif`。
- 等宽栈仅用于代码、路径、ID、坐标与数值读数。
- 四级主字号：区块标题 `15px / 600`（`letter-spacing: -0.01em`）；卡片标题 `13.5px / 600`；正文 / 控件 `13px / 400–500`（`line-height: 1.5`）；微标签 / 遥测 `11.5px / 500–600`。部分紧凑徽标与工具栏辅助读数使用 `10.5–12.5px` 过渡字号。
- 所有计数、指标、坐标、遥测加 `font-variant-numeric: tabular-nums`；标题加 `text-wrap: balance`。

### 3.3 图标

- 统一 `class="ui-icon"`（14–15px）：`viewBox="0 0 24 24"`、`fill="none"`、`stroke="currentColor"`、`stroke-width="1.75"`、圆角端点、`aria-hidden="true"`。
- 界面 chrome 中不保留任何 emoji 或 `⌖` 等缺字形符号；次级按钮允许纯文字标签。

### 3.4 结构规则

- 不使用圆角矩形左侧单边色条（改为背景淡染 / 完整边框 / 前置图标）。
- 右栏 `.drawer-body` 内不嵌套卡片：用 `16–20px` 段间距、`8–10px` 组内间距、`border-top` 细线分隔；标题上方留白大于下方。
- 渐进披露：`<details class="panel-section">`，仅「场景工程 + 交付与导出」「选中对象 · Transform」「添加素材与体块」默认展开；「PICO 目标配置」「环境光影与空间尺度」「视角书签」默认折叠。

### 3.5 浏览器表面

- 深色滚动条（`scrollbar-color` + `::-webkit-scrollbar`）、`::selection`、`caret-color: var(--accent)`。
- `:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }`。
- `@media (prefers-reduced-motion: reduce)` 关闭位移 / 过渡。

---

## 4. 结构改造

### 4.1 外壳

- `52px` 顶栏，实体 `--bg-rail` + `1px` 底边框；左：几何 SVG 标记 + `XR Asset Studio` + `#branch-label`；中：4 段模式切换（`gallery` / `viewer` / `compare` / `scene`）+ `#search-input`；右：`#toast-msg`、`#hot-toast`、`#emu-pill`、`#conn-pill`、新增 `#btn-toggle-drawer`。
- 栅格 `224px minmax(0, 1fr) 376px`；`.workspace.drawer-collapsed` → `224px minmax(0, 1fr) 0px`（`.right-drawer` 透明、去左框线、`overflow: hidden`），切换后 `requestAnimationFrame` 内调用 `viewer.resize()` / `sceneBuilder.resize()`。
- 断点 `1200px`、`920px`；所有栅格子项保持 `min-width: 0`。

### 4.2 左栏

- `16px 12px` 内边距；三段节奏（资产库 / 智能视图 / 虚拟集合），段标题上方留白大于下方；右对齐 `tabular-nums` 计数；当前项用淡染背景 + 完整边框（无左边条）；底部保留 `#local-glb-input`。

### 4.3 画廊

- `state.filtersOpen`；主行 + 折叠 `#org-filter-tray`（6 个下拉 + 重置）。
- `.gallery-view` 内边距 `24px 28px 56px`；`.asset-grid` `minmax(260px, 1fr)` / `gap: 20px`。
- `.asset-card`：`min-width: 0; overflow: hidden; border-radius: 12px; padding: 12px; gap: 10px`；缩略图 `height: 156px; background: #0d1017`。

### 4.4 3D 检视 / 对比 / 环境搭建

- 单行工具栏（`min-height: 44px`）+ `.toolbar-sep` 细分隔；保留全部 `[data-preset]` 值与控件 ID。
- 节点树默认折叠，`#btn-toggle-node-tree` 切换 `.open`，头部提供收起按钮；空节点名回退可读文本。
- 场景工具栏保留 `#btn-cam-orbit`、`#btn-cam-fps`、`[data-gizmo]`、`#btn-scene-snap`、`#btn-scene-focus`、`[data-fps-sub]`、`[data-eye-preset]`、`#btn-fps-lock`、`#btn-scene-reset-cam`、`#btn-scene-snap-img`、`#btn-scene-save`。

### 4.5 右栏

- 单行五页签（`体检` / `XR 装配` / `场景` / `PICO` / `Agent`）。
- 体检页：顶部 2×2 关键指标条（Size / Tris / Bounds / Pipeline，等宽数字），下方细线分隔的扁平审计行，再下为分组的元数据表单。
- 场景页：`场景工程`（含 `交付与导出` 与默认折叠的 `PICO 目标配置`）→ `选中对象 · Transform` → `添加素材与体块` → `环境光影与空间尺度`（默认折叠）→ `视角书签`（默认折叠，操作按钮置于展开内容区）。
- PICO 页两张 `.panel-card`（`设备连接与部署` / `空间实拍、配方与热推`），无裸 `<hr>`。
- Agent 页两段（`Prompt 组装` / `任务收件箱`）。

---

## 5. 功能对照矩阵（重构后逐项可用）

| 能力 | 入口 | 关键 ID / 状态 |
| --- | --- | --- |
| 画廊 网格 / 表格 / 看板 | 画廊主行视图切换 | `state.viewMode` |
| 排序（名称 / 完整度 / 星级 / 面数 / 体积） | `#org-sort-by` | `state.sortBy` |
| 6 维筛选 + 重置 | `#org-filter-tray` | `filterAssetType/Stage/Source/Naming/Xr/Rating` |
| 批量整理（阶段 / 类型 / 集合 / 标签 / 命名预检 / 缩略图 / CSV） | 批量条 | `#org-batch-toggle`、`#batch-*` |
| 缩略图生成与单卡重渲染 | `#org-gen-thumbs`、卡片重渲染按钮 | `thumbRenderer` |
| 审计导出 | `#org-export-json` | `exportAuditReport` |
| 3D 检视：7 组光照预设 | `[data-preset]` | `golden/daylight/unlit/wireframe/normals/clay/gaze-bloom` |
| 物理笼 / 尺度模式 | `#cage-select`、`#scale-mode-select` | `setCageMode` / `setScaleMode` |
| 3D 拾取 / 快照 / 设为封面 | `#btn-pick-mode`、`#btn-viewer-snap`、`#btn-viewer-set-thumb` | `pickMode`、`saveSnapshot`、`saveThumbnail` |
| 节点层级树 + 孤立 | `#btn-toggle-node-tree`、`#btn-isolate-node` | `state.nodeTreeOpen`、`isolateSelected` |
| 3D ↔ PICO 对比 | `#compare-pane` | `#compare-emu-capture`、`#compare-shot-select`、`#compare-shot-img` |
| 场景：Orbit / FPS / Transform / 视角书签 | 场景工具栏 + 右栏 | `#btn-cam-*`、`[data-gizmo]`、`#vp-*` |
| 场景：编译清单 / 热推 / 导出 GLB / 发布 | `交付与导出操作组` | `#pico-compile`、`#pico-hotpush`、`#pico-export-glb`、`#pico-publish` |
| XR Manifest 装配 | 右栏 `XR 装配` | `renderXrManifestPanel`（全部旋钮与回调保留） |
| PICO 模拟器控制 | 右栏 `PICO` | `#emu-*` 全量保留 |
| Agent Prompt 组装 + 收件箱 | 右栏 `Agent` | `#agent-*`、`#btn-snap-now`、`#btn-copy-prompt`、`#btn-submit-inbox`、`#inbox-*` |

---

## 6. P0 加固与测试

- `state.exportingGlb` 标记 + `#pico-export-glb` 在导出期间禁用并显示 `导出 GLB 中…`。
- 导出成功后重新拉取 catalog 并刷新左栏 / 画廊，失败仅提示，不丢失已完成状态。
- 服务端 `_EXPORT_GLB_LOCK.acquire(blocking=False)` 保持，占用时返回 `409` + `GLB export already in progress; try again later`，`finally` 释放。
- 新增两个单测：锁占用 → `409`；导出前置条件缺失 → `400` 且锁已释放。

---

## 7. 验收清单

1. `for f in preview/studio/*.js; do node --check "$f"; done` 全通过。
2. 无无参 `renderScenePanel()` 调用。
3. `preview/` 无新增打包器或构建步骤；仅原生 ES Module + 单一 `studio.css`。
4. 五页签在 376px 与 320px 宽度下单行显示。
5. 卡片在任意路径长度下不产生横向溢出。
6. 界面 chrome 中无 emoji / 缺字形符号。
7. `python3 -m unittest discover -s tools/tests -v` 除既有两个提取基线用例外全部通过。

---

## 8. 第二轮迭代：Don't Make Me Think + XR / 游戏行业术语与布局重构

在第一轮视觉降噪基础上，针对「界面看不懂、左栏与当前工作模式脱节、术语偏内部黑话」的问题，按 *Don't Make Me Think* 原则与 Unity / Unreal / Blender 等 DCC 工作流惯例重排信息架构与文案：

### 8.1 上下文左栏（Contextual Left Rail）

- **资产库模式**（`#rail-gallery-pane`）：显示分类、`快捷视图`（预算告警 / 命名待修 / 未被引用 / 未归类 / 高分精选）、`资产合集` 与「打开本地 GLB / glTF」。修正「全部资产」计数口径，纳入 `models + bundles + prototypes + generators + concepts + screenshots + resources`，保证总数不小于任一快捷视图；空分类（计数为 0）降低视觉权重（`.is-empty`）。移除重复的「Agent 任务收件箱」条目，待处理计数收敛至右栏 `AI 派单` 页签徽标。
- **3D 视口 / 真机对比模式**（`#rail-viewer-pane`）：切换为 `← 返回资产库` + 当前模型摘要卡 + 双页签（`模型列表` / `网格层级`）。原悬浮在 3D 画布上的 `.node-tree-overlay` 移入左栏停靠，工具栏「层级树」改为切换左栏 `网格层级` 页签。
- **场景编辑模式**（`#rail-scene-pane`）：切换为 `← 返回资产库` + 停靠式「场景大纲」（`场景物体` / `机位书签`），彻底解除原悬浮窗对画布的遮挡。

### 8.2 工作流顺序与顶栏

- 顶栏模式切换按实际作业顺序重排：**资产库 → 3D 视口 → 场景编辑 → 真机对比**。
- 状态指示器简化为可读标签：`本地读写` / `只读预览`（悬停 `title` 查看连接详情）；`PICO 在线` / `PICO 离线` / `PICO 未连接` 改为可点击 `<button>`，点击自动展开右栏并切换至 `真机` 页签。

### 8.3 术语收敛（XR / 游戏行业惯例）

| 原文案（内部黑话） | 新文案（行业通用） |
| --- | --- |
| 摆件包 / 积木 | XR 资产包 / 组件（Behaviors） |
| 体检 / XR FAIL | XR 规范检查 / 可行动摘要（预算合格 / 超面数预算 / 含 WebP 贴图 / Pivot 偏移 / 需按框缩放 等） |
| 虚拟集合 | 资产合集 |
| 血缘关系 | 关联脚本与引用 |
| 物理笼 / 双笼叠加 | 参考框 / 双框叠加 |
| 节点树 / 孤立选中 | 网格层级 / 仅看选中 |
| 环境搭建 / 落地 | 场景编辑 / 贴地 |
| 语义描述 / 逻辑规范名 | 说明备注 / 规范文件名 |
| Prompt 组装 / 投递到 Inbox / 领单 | 派发修改任务 / 加入任务队列 / 复制执行指令 |

### 8.4 右栏与场景面板信息优先级

- 右栏页签改为 **属性 / 组件 / 场景 / 真机 / AI 派单**。
- `属性` 页顶部增加选中资产头部卡与快捷操作行（在 3D 视口查看 / 放入场景 / AI 派单），将核心 4 字段（展示名称、说明备注、资产类型、制作阶段）与 `归档、合集与规范重命名` 折叠区分层，移除硬编码颜色与内联样式。
- `场景` 页按关卡编辑器优先级重排：**场景文件条（含折叠的重命名与 JSON 导入/导出） → Transform 属性 → 添加到场景 → 真机预览与导出（折叠的 PICO 空间参数） → 灯光与参考空间（折叠） → 机位书签（折叠）**。
- `organize-modals.js` 补全弹窗底部按钮的 `btn` 基础类（修复 Round 1 遗留的 `.btn-secondary` 裸类样式缺失）。
