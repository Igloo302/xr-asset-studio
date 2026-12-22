# ObjectionXR Studio · XR 素材管理、渲染验证与 Agent 协作中心

统一工作台入口：**[`preview/index.html`](./index.html)**（兼容保留独立检视器 [`preview/model-viewer.html`](./model-viewer.html)）。

## 启动方式

### 1. 完整读写模式（推荐：实时资产扫描 + 视口快照 + Agent 收件箱 + XR Bundle 同步）

```bash
python3 tools/asset_studio_server.py --port 8080
```
启动后访问 `http://127.0.0.1:8080/preview/`。

- 仅使用 Python 3 标准库，严格绑定 `127.0.0.1`。
- 写入边界受 `realpath` 白名单沙箱限制：`preview/studio-meta.json`、`preview/agent-inbox.json`、`preview/catalog.json`、`screenshots/_tmp/studio-*.png`、`app/src/main/assets/models/*.glb` 与 `app/src/main/assets/artifacts/<id>/manifest.json`。

### 2. 纯静态 Fallback 模式（只读浏览、3D 检视、XR 体检与 Prompt 组装复制）

```bash
python3 -m http.server 8080
```
访问 `http://localhost:8080/preview/` 时自动回退读取 [`catalog.json`](./catalog.json) 与 [`studio-meta.json`](./studio-meta.json)。若仓库新增了 `.glb` 或脚本，可刷新静态索引：

```bash
python3 tools/asset_studio_server.py --export-catalog
```

## Agent 协作队列 (`preview/agent-inbox.json`)

在 Studio 右侧「Agent 协作」面板中：
1. 开启「3D 拾取」或按住 `Shift + 点击` 模型表面拾取精准节点名与局部坐标；
2. 点击「📷 截取 3D 视角」将快照存至 `screenshots/_tmp/`；
3. 选择场景模板并投递任务至 [`agent-inbox.json`](./agent-inbox.json)，随后一键复制领单指令发给任意 Agent 会话执行。

## 原型与工具清单

| 路线 / 定位 | 预览文件 | 对应 Spec | 概念 / 资产来源 |
| :--- | :--- | :--- | :--- |
| **Full Space · 120° 极地时空星盘** | [`fullspace-time-dilator.html`](./fullspace-time-dilator.html) | [`2026-12-03-web-fullspace-time-dilator.md`](../docs/specs/2026-12-03-web-fullspace-time-dilator.md) | — |
| **路线 4 · 光学琉璃 × 凝视水彩晕染** | [`gaze-bloom-glacier.html`](./gaze-bloom-glacier.html) | [`2026-12-03-gaze-bloom-optical-glacier.md`](../docs/specs/2026-12-03-gaze-bloom-optical-glacier.md) | [`01`–`03`](../docs/concepts/iceberg/) |
| **路线 3 · TeamLab 光影粒子** | [`aurora-tide-teamlab.html`](./aurora-tide-teamlab.html) | [`2026-12-03-teamlab-aurora-tide-prototype.md`](../docs/specs/2026-12-03-teamlab-aurora-tide-prototype.md) | — |
| **路线 2 · 超现实自然奇观** | [`dawn-glacier-island.html`](./dawn-glacier-island.html) | [`2026-12-03-dawn-glacier-island-surreal-nature.md`](../docs/specs/2026-12-03-dawn-glacier-island-surreal-nature.md) | [`05-dawn-glacier-northstar.jpg`](../docs/concepts/iceberg/05-dawn-glacier-northstar.jpg) |
| **路线 1 · 科幻 A/B/C 对比台** | [`glacier-scifi-lookdev.html`](./glacier-scifi-lookdev.html) | [`2026-12-03-glacier-scifi-abc-lookdev.md`](../docs/specs/2026-12-03-glacier-scifi-abc-lookdev.md) | — |
| **基线原型 · Progressive + GLB 导出** | [`iceberg-prototype.html`](./iceberg-prototype.html) | [`2026-12-03-iceberg-prototype-v2.md`](../docs/specs/2026-12-03-iceberg-prototype-v2.md) / [`2026-12-03-web-progressive-immersion-sim.md`](../docs/specs/2026-12-03-web-progressive-immersion-sim.md) | [`01`–`04`](../docs/concepts/iceberg/) |
| **3D 资产 · 独立 GLB LookDev 检视台** | [`model-viewer.html`](./model-viewer.html) | — | [`app/src/main/assets/models/`](../app/src/main/assets/models/) |
| **基础研究 · NPR 着色器实验台** | [`painterly-npr-shader.html`](./painterly-npr-shader.html) | — | — |
| **PICO 渲染验证截图墙** | 收录于 [`index.html`](./index.html) | — | [`screenshots/`](../screenshots/) |
