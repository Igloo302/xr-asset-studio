// Unified XR Asset Taxonomy, Naming Rules, Stages & Presets (mirrors tools/asset_taxonomy.py)

export const ASSET_TYPE_SPECS = {
  diorama: { label: 'Diorama 场景', short: 'Diorama', prefix: 'dio_', targetDir: 'preview/assets/diorama', color: '#4cc9f0' },
  hero_prop: { label: 'Prop 道具', short: 'Prop', prefix: 'prop_', targetDir: 'preview/assets/props', color: '#43d9a2' },
  modular_kit: { label: 'Kit 模块件', short: 'Kit', prefix: 'kit_', targetDir: 'preview/assets/kits', color: '#a78bfa' },
  character: { label: 'Character 角色', short: 'Char', prefix: 'chr_', targetDir: 'preview/assets/characters', color: '#f472b6' },
  environment: { label: 'Env 环境', short: 'Env', prefix: 'env_', targetDir: 'preview/assets/environments', color: '#38bdf8' },
  fx_shader: { label: 'Shader/VFX', short: 'VFX', prefix: 'vfx_', targetDir: 'preview', color: '#fb923c' },
  audio: { label: 'Audio 音频', short: 'Audio', prefix: 'sfx_', targetDir: 'app/src/main/assets/artifacts', color: '#facc15' },
  lighting_ibl: { label: 'IBL 光照', short: 'IBL', prefix: 'ibl_', targetDir: 'app/src/main/assets/ibl', color: '#fde047' },
  concept: { label: 'Ref 参考图', short: 'Ref', prefix: 'ref_', targetDir: 'docs/concepts', color: '#c084fc' },
  screenshot: { label: 'Shot 实拍图', short: 'Shot', prefix: 'shot_', targetDir: 'screenshots', color: '#60a5fa' },
  generator: { label: 'Gen 脚本', short: 'Gen', prefix: 'gen_', targetDir: 'tools', color: '#34d399' },
  bundle: { label: 'Bundle 资产包', short: 'Bundle', prefix: 'bundle_', targetDir: 'app/src/main/assets/artifacts', color: '#f5b841' },
};

export const PIPELINE_STAGES = [
  { id: 'inbox', label: '待整理', color: '#94a3b8' },
  { id: 'wip', label: '制作中', color: '#60a5fa' },
  { id: 'lookdev', label: 'LookDev', color: '#c084fc' },
  { id: 'xr_ready', label: 'XR 就绪', color: '#43d9a2' },
  { id: 'in_app', label: '已实装', color: '#4cc9f0' },
  { id: 'archived', label: '已归档', color: '#64748b' },
];

export const SOURCE_PIPELINES = [
  { id: 'ai_rodin', label: 'Rodin AI 3D' },
  { id: 'ai_tripo', label: 'Tripo AI' },
  { id: 'ai_meshy', label: 'Meshy AI' },
  { id: 'blender_mcp', label: 'Blender MCP' },
  { id: 'python_bpy', label: 'Python bpy' },
  { id: 'threejs_export', label: 'Three.js Export' },
  { id: 'manual_dcc', label: 'Manual DCC' },
  { id: 'pico_capture', label: 'PICO Capture' },
  { id: 'unknown', label: '未知来源' },
];

export const COLOR_MOOD_PRESETS = [
  { id: '', label: '未设置' },
  { id: 'warm-retro', label: '暖调复古 (Warm Retro)' },
  { id: 'ghibli-pastel', label: '吉卜力水粉 (Ghibli Pastel)' },
  { id: 'mint-studio', label: '薄荷手作 (Mint Studio)' },
  { id: 'deep-ocean', label: '深海玻璃 (Deep Ocean)' },
  { id: 'neon-cyber', label: '霓虹赛博 (Neon Cyber)' },
];

export const STYLE_TAG_SUGGESTIONS = [
  'ghibli-painterly',
  'stop-motion',
  'pbr',
  'unlit',
  'hero-prop',
  'modular-kit',
  'portal-diorama',
  'retro',
  'lookdev',
];

export function getTypeSpec(assetType) {
  return ASSET_TYPE_SPECS[assetType] || ASSET_TYPE_SPECS.hero_prop;
}

export function getStageSpec(stageId) {
  return PIPELINE_STAGES.find((s) => s.id === stageId) || PIPELINE_STAGES[0];
}

export function suggestFilenameClient(filename, assetType) {
  const spec = getTypeSpec(assetType);
  const dotIdx = filename.lastIndexOf('.');
  const stem = dotIdx >= 0 ? filename.slice(0, dotIdx) : filename;
  const ext = dotIdx >= 0 ? filename.slice(dotIdx).toLowerCase() : '.glb';
  let clean = stem
    .replace(/([a-z0-9])([A-Z])/g, '$1_$2')
    .replace(/[^a-zA-Z0-9]+/g, '_')
    .toLowerCase()
    .replace(/^_+|_+$/g, '')
    .replace(/_+/g, '_') || 'asset';
  if (!clean.startsWith(spec.prefix)) {
    clean = `${spec.prefix}${clean}`;
  }
  return `${clean}${ext}`;
}
