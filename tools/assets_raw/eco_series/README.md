# eco_series 原始 AI-3D 模型放置目录

将 AI 图生 3D 导出的原始 `.glb` 文件按以下编号放入本目录，然后运行 `tools/blender/process_eco_series_glb.py`：

- `01_polar_glacier_raw.glb`
- `02_rainforest_canopy_raw.glb`
- `03_savanna_oasis_raw.glb`
- `04_snow_mountain_raw.glb`
- `05_valley_wetland_raw.glb`
- `06_coral_bay_raw.glb`

运行命令（需本机安装 Blender 3.6 / 4.x / 5.x 及 Blender Python 内置 Pillow）：

```bash
blender --background --python tools/blender/process_eco_series_glb.py -- --add-outline --export-sketch
```
