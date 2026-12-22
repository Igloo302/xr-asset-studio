# XR Asset Studio

从 ObjectionXR《盒中世界》抽出的独立 Studio：XR 素材管理、3D 渲染验证与 Agent 协作中心。

## 启动

```bash
python3 tools/asset_studio_server.py --port 18080
```

访问 http://127.0.0.1:18080/preview/ 。仅 Python 3 标准库，绑定 127.0.0.1，写入受沙箱白名单限制。

东京机部署：systemd user service `xr-asset-studio`，经 Tailscale Serve（tailnet 内）访问 https://jp-agent-1.taild2376.ts.net:10000/preview/

## 结构

- `preview/` Web Studio 前端、场景数据与示例资产
- `tools/` 本地服务、资产生成与导出工具
- `app/src/main/assets/models/` Studio 引用的 GLB 模型（原 ObjectionXR 路径保留，catalog 引用不断）
- `screenshots/_tmp/` 视口快照落点

来源：Igloo302/ObjectionXR main，2026-12-22 抽出。原仓库 screenshots/（80M）未带入。
