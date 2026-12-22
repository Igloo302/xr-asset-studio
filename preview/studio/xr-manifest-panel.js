/**
 * XR Manifest & PropSpec Panel
 * 100% aligned with ArtifactManifestCodec.kt and diorama/xrkit/*.kt behaviors.
 */

export const XR_BEHAVIOR_CATALOG = [
  {
    type: 'xr.model.glb',
    defaultId: 'hero_model',
    title: 'xr.model.glb · 模型挂载',
    knobs: [
      { key: 'asset', label: '模型相对路径', type: 'string', default: 'models/fruit_tv_room.glb' },
      { key: 'boundsX', label: '包围盒 X (m)', type: 'float', default: 0.30, min: 0.04, max: 0.65, step: 0.01 },
      { key: 'boundsY', label: '包围盒 Y (m)', type: 'float', default: 0.22, min: 0.04, max: 0.65, step: 0.01 },
      { key: 'boundsZ', label: '包围盒 Z (m)', type: 'float', default: 0.30, min: 0.04, max: 0.65, step: 0.01 },
      { key: 'scale', label: '整体缩放', type: 'float', default: 1.0, min: 0.2, max: 3.0, step: 0.01 },
      { key: 'posZ', label: '纵深偏移 Z (m)', type: 'float', default: -0.18, min: -0.45, max: 0.25, step: 0.005 },
      { key: 'yawDeg', label: '初始朝向 Yaw (°)', type: 'float', default: -24, min: -180, max: 180, step: 1 },
      { key: 'posX', label: 'X (m)', type: 'float', default: 0, min: -80, max: 80, step: 0.01 },
      { key: 'posY', label: 'Y (m)', type: 'float', default: 0, min: -80, max: 80, step: 0.01 },
      { key: 'pitchDeg', label: 'Pitch (°)', type: 'float', default: 0, min: -180, max: 180, step: 1 },
      { key: 'rollDeg', label: 'Roll (°)', type: 'float', default: 0, min: -180, max: 180, step: 1 },
      { key: 'scaleX', label: 'Scale X', type: 'float', default: 1, min: 0.01, max: 20, step: 0.01 },
      { key: 'scaleY', label: 'Scale Y', type: 'float', default: 1, min: 0.01, max: 20, step: 0.01 },
      { key: 'scaleZ', label: 'Scale Z', type: 'float', default: 1, min: 0.01, max: 20, step: 0.01 },
      { key: 'visible', label: '可见', type: 'bool', default: true },
    ],
  },
  {
    type: 'xr.prim.block',
    defaultId: 'prim_block',
    title: 'xr.prim.block · 原生几何原语',
    knobs: [
      {
        key: 'primitiveType',
        label: '原语',
        type: 'enum',
        default: 'pedestal',
        options: [
          { key: 'pedestal', label: 'pedestal' },
          { key: 'table', label: 'table' },
          { key: 'wall', label: 'wall' },
          { key: 'floor_pad', label: 'floor_pad' },
          { key: 'pillar', label: 'pillar' },
          { key: 'arch', label: 'arch' },
        ],
      },
      { key: 'colorHex', label: '颜色', type: 'string', default: '#3b4b63' },
      { key: 'roughness', label: '粗糙度', type: 'float', default: 0.72, min: 0, max: 1, step: 0.01 },
      { key: 'metallic', label: '金属度', type: 'float', default: 0.05, min: 0, max: 1, step: 0.01 },
      { key: 'posX', label: 'X (m)', type: 'float', default: 0, min: -80, max: 80, step: 0.01 },
      { key: 'posY', label: 'Y (m)', type: 'float', default: 0, min: -80, max: 80, step: 0.01 },
      { key: 'posZ', label: 'Z (m)', type: 'float', default: 0, min: -80, max: 80, step: 0.01 },
      { key: 'yawDeg', label: 'Yaw (°)', type: 'float', default: 0, min: -180, max: 180, step: 1 },
      { key: 'visible', label: '可见', type: 'bool', default: true },
    ],
  },
  {
    type: 'xr.stage.config',
    defaultId: 'stage_config',
    title: 'xr.stage.config · 全空间出生点',
    knobs: [
      {
        key: 'stageStyle',
        label: 'Stage',
        type: 'enum',
        default: 'mixed',
        options: [{ key: 'mixed', label: 'mixed' }, { key: 'full', label: 'full' }],
      },
      { key: 'spawnX', label: 'spawnX', type: 'float', default: 0, min: -80, max: 80, step: 0.05 },
      { key: 'spawnY', label: 'spawnY', type: 'float', default: 0, min: -10, max: 10, step: 0.05 },
      { key: 'spawnZ', label: 'spawnZ', type: 'float', default: 3.2, min: -80, max: 80, step: 0.05 },
      { key: 'spawnYawDeg', label: 'spawnYawDeg', type: 'float', default: 0, min: -180, max: 180, step: 1 },
      { key: 'floorSize', label: 'floorSize', type: 'float', default: 12, min: 4, max: 80, step: 0.5 },
      { key: 'showFloor', label: 'showFloor', type: 'bool', default: true },
      { key: 'envPreset', label: 'envPreset', type: 'string', default: 'gallery' },
    ],
  },
  {
    type: 'xr.habitat.part_poke',
    defaultId: 'habitat_part_poke',
    title: 'xr.habitat.part_poke · 零件点触',
    knobs: [
      { key: 'partId', label: 'partId', type: 'string', default: 'part_a' },
    ],
  },
  {
    type: 'xr.portal.flip',
    defaultId: 'portal_flip',
    title: 'xr.portal.flip · 180° 传送门',
    knobs: [
      { key: 'apertureSize', label: '洞口边长 (m)', type: 'float', default: 0.36, min: 0.18, max: 0.62, step: 0.01 },
      { key: 'frameSize', label: '外框边长 (m)', type: 'float', default: 0.42, min: 0.24, max: 0.72, step: 0.01 },
      { key: 'caveDepth', label: '洞穴纵深 (m)', type: 'float', default: 0.34, min: 0.10, max: 0.80, step: 0.01 },
      { key: 'flipDurationMs', label: '翻转时长 (ms)', type: 'float', default: 460, min: 120, max: 1500, step: 10 },
      { key: 'overflowBirthRate', label: '溢出粒子速率 (/s)', type: 'float', default: 8.0, min: 0, max: 30, step: 0.5 },
      { key: 'startOpen', label: '初始朝向 B 面', type: 'bool', default: false },
    ],
  },
  {
    type: 'xr.anim.drag_orbit',
    defaultId: 'drag_orbit',
    title: 'xr.anim.drag_orbit · 单手拖拽旋转',
    knobs: [
      { key: 'degPerPx', label: '拖拽灵敏度 (°/px)', type: 'float', default: 0.32, min: 0.05, max: 1.2, step: 0.01 },
      { key: 'defaultYawDeg', label: '初始 Yaw (°)', type: 'float', default: -26, min: -180, max: 180, step: 1 },
    ],
  },
  {
    type: 'xr.anim.tap_elastic',
    defaultId: 'tap_elastic',
    title: 'xr.anim.tap_elastic · 点击果冻回弹',
    knobs: [
      { key: 'peakMultiplier', label: '回弹峰值倍率 (x)', type: 'float', default: 1.18, min: 1.02, max: 1.6, step: 0.01 },
      { key: 'halfDurationSec', label: '半程时长 (s)', type: 'float', default: 0.14, min: 0.05, max: 0.40, step: 0.01 },
    ],
  },
  {
    type: 'xr.anim.unlit_alive',
    defaultId: 'unlit_alive',
    title: 'xr.anim.unlit_alive · 抽帧悬浮与弹簧挤压',
    knobs: [
      { key: 'steppedMode', label: '阶梯化 10 FPS', type: 'bool', default: true },
      { key: 'stepBucketSec', label: '阶梯步长 (s)', type: 'float', default: 0.10, min: 0.02, max: 0.50, step: 0.01 },
      { key: 'floatAmpM', label: '悬浮幅度 (m)', type: 'float', default: 0.016, min: 0, max: 0.10, step: 0.001 },
      { key: 'floatHz', label: '悬浮频率 (Hz)', type: 'float', default: 0.60, min: 0, max: 3.0, step: 0.05 },
      { key: 'swayDeg', label: '摇摆角度 (°)', type: 'float', default: 4.5, min: 0, max: 20, step: 0.5 },
      { key: 'springK', label: '弹簧刚度 K', type: 'float', default: 160, min: 40, max: 400, step: 1 },
      { key: 'springC', label: '弹簧阻尼 C', type: 'float', default: 7, min: 1, max: 40, step: 0.5 },
      { key: 'shadowPatchVisible', label: '假投影贴片', type: 'bool', default: true },
    ],
  },
  {
    type: 'xr.audio.spatial',
    defaultId: 'spatial_sound',
    title: 'xr.audio.spatial · 空间音效',
    knobs: [
      { key: 'bedAsset', label: '底噪相对路径', type: 'string', default: 'audio/tv_lofi_bed.ogg' },
      { key: 'sfxAsset', label: '单次音效路径', type: 'string', default: 'audio/cat_purr_tap.ogg' },
      { key: 'surroundMode', label: '环绕声场', type: 'bool', default: false },
      { key: 'volume', label: '音量', type: 'float', default: 0.75, min: 0, max: 1, step: 0.01 },
      { key: 'soundRadiusLevel', label: '声源半径档位', type: 'float', default: 0.15, min: 0, max: 1, step: 0.01 },
      { key: 'inverseSquared', label: '平方反比衰减', type: 'bool', default: true },
    ],
  },
  {
    type: 'xr.light.studio',
    defaultId: 'studio_light',
    title: 'xr.light.studio · 棚拍灯光与 IBL',
    knobs: [
      {
        key: 'preset',
        label: '灯光预设',
        type: 'enum',
        default: 'studio_3pt',
        options: [
          { key: 'studio_3pt', label: '三点棚拍' },
          { key: 'golden_mini', label: '黄金微缩' },
          { key: 'high_contrast_rim', label: '高反差轮廓' },
          { key: 'neutral_inspect', label: '中性检视' },
          { key: 'unlit_original', label: 'Unlit 原画' },
        ],
      },
      { key: 'useSpotKey', label: '聚光主光 (Spot)', type: 'bool', default: false },
      { key: 'keyYawDeg', label: '主光方位 Yaw (°)', type: 'float', default: 35, min: -180, max: 180, step: 1 },
      { key: 'keyPitchDeg', label: '主光俯仰 Pitch (°)', type: 'float', default: -42, min: -85, max: 85, step: 1 },
      { key: 'keyIntensity', label: '主光强度', type: 'float', default: 1400, min: 0, max: 4000, step: 25 },
      { key: 'fillIntensity', label: '补光强度', type: 'float', default: 550, min: 0, max: 2000, step: 20 },
      { key: 'rimIntensity', label: '轮廓光强度', type: 'float', default: 900, min: 0, max: 2500, step: 20 },
      {
        key: 'colorTempK',
        label: '色温',
        type: 'enum',
        default: '4500',
        options: [
          { key: '3200', label: '3200K 暖' },
          { key: '4500', label: '4500K 中' },
          { key: '6500', label: '6500K 冷' },
        ],
      },
      { key: 'envLightingScale', label: '环境光缩放', type: 'float', default: 0.45, min: 0, max: 2, step: 0.05 },
      { key: 'castsShadow', label: '主光投影', type: 'bool', default: false },
      { key: 'iblAsset', label: '局部 IBL 路径（可选）', type: 'string', default: '' },
    ],
  },
];

const KNOWN_BEHAVIOR_TYPES = new Set(XR_BEHAVIOR_CATALOG.map((b) => b.type));

const PANEL_MANAGED_PRIMARY_IDS = new Set(['act_flip', 'act_audio']);

function cloneBehavior(b) {
  return {
    id: b.id,
    type: b.type,
    enabled: b.enabled !== false,
    params: { ...(b.params || {}) },
  };
}

function resolvePanelBehaviorIds(behaviorIdsByType = {}) {
  return {
    portalId: behaviorIdsByType['xr.portal.flip'] || 'portal_flip',
    aliveId: behaviorIdsByType['xr.anim.unlit_alive'] || 'unlit_alive',
    tapId: behaviorIdsByType['xr.anim.tap_elastic'] || 'tap_elastic',
    audioId: behaviorIdsByType['xr.audio.spatial'] || 'spatial_sound',
  };
}

function isPanelManagedTrigger(trigger, behaviorIdsByType = {}) {
  const event = String(trigger?.event || '');
  const target = String(trigger?.targetBehavior || '');
  const action = String(trigger?.action || '');
  const { portalId, aliveId, tapId, audioId } = resolvePanelBehaviorIds(behaviorIdsByType);

  if (event === 'onPrimary:act_flip') {
    return target === '' || target === portalId;
  }
  if (event === 'onPrimary:act_audio') {
    return target === '' || target === audioId;
  }
  if (event === 'onTap' && target === aliveId && action === 'squashImpulse') return true;
  if (event === 'onTap' && target === tapId && action === 'playBounce') return true;
  if (event === 'onTap' && target === audioId && action === 'playSfx') return true;
  if (event === 'onPrimary:act_audio' && target === audioId && action === 'toggleSurroundMode') {
    return true;
  }
  if (
    event.startsWith('onFlipStateChanged:') &&
    target === audioId &&
    action === 'setBedPlaying'
  ) {
    return true;
  }
  return false;
}

function mergeUniqueByKey(items, keyFn) {
  const seen = new Set();
  const out = [];
  for (const item of items) {
    const key = keyFn(item);
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(item);
  }
  return out;
}

export function createDefaultDraftForModel(modelItem, compliance) {
  const stem = (modelItem?.stem || 'custom_prop').replace(/[^A-Za-z0-9_-]/g, '_');
  const rec = compliance?.recommendedBounds || { boundsX: 0.30, boundsY: 0.22, boundsZ: 0.30 };
  const assetRel = modelItem?.location === 'in_app' ? modelItem.id : `models/${modelItem?.name || `${stem}.glb`}`;

  const state = {
    bundleDir: `${stem}_portal`,
    id: `bundle_${stem}_portal`,
    title: modelItem?.meta?.displayName || stem,
    subtitle: '传送门 × 抽帧弹性 · ObjectionXR Studio 生成',
    accessLevel: 'FREE',
    style: 'PORTAL_DIORAMA',
    enabled: Object.fromEntries(XR_BEHAVIOR_CATALOG.map((b) => [b.type, false])),
    params: {},
    behaviorIdsByType: {},
    extraBehaviors: [],
    preservedPrimaryActions: [],
    preservedTriggers: [],
  };
  state.enabled['xr.model.glb'] = true;
  state.enabled['xr.portal.flip'] = true;
  state.enabled['xr.anim.unlit_alive'] = true;

  XR_BEHAVIOR_CATALOG.forEach((b) => {
    state.params[b.type] = {};
    b.knobs.forEach((k) => {
      state.params[b.type][k.key] = k.default;
    });
  });

  state.params['xr.model.glb'].asset = assetRel;
  state.params['xr.model.glb'].boundsX = rec.boundsX;
  state.params['xr.model.glb'].boundsY = rec.boundsY;
  state.params['xr.model.glb'].boundsZ = rec.boundsZ;
  return state;
}

export function loadDraftFromBundle(bundleItem) {
  const m = bundleItem?.manifest || {};
  const state = createDefaultDraftForModel(null, null);
  state.bundleDir = bundleItem?.bundleDir || 'custom_bundle';
  state.id = m.id || `bundle_${state.bundleDir}`;
  state.title = m.title || state.bundleDir;
  state.subtitle = m.subtitle || '';
  state.accessLevel = m.accessLevel || 'FREE';
  state.style = m.style || 'PORTAL_DIORAMA';

  Object.keys(state.enabled).forEach((k) => {
    state.enabled[k] = false;
  });
  state.behaviorIdsByType = {};
  state.extraBehaviors = [];
  const firstKnownSeen = new Set();
  (m.behaviors || []).forEach((b) => {
    const type = String(b.type || '');
    if (KNOWN_BEHAVIOR_TYPES.has(type) && !firstKnownSeen.has(type)) {
      firstKnownSeen.add(type);
      if (b.id) state.behaviorIdsByType[type] = String(b.id);
      state.enabled[type] = b.enabled !== false;
      state.params[type] = state.params[type] || {};
      const spec = XR_BEHAVIOR_CATALOG.find((entry) => entry.type === type);
      (spec?.knobs || []).forEach((k) => {
        if (!(k.key in state.params[type])) {
          state.params[type][k.key] = k.default;
        }
      });
      state.params[type] = { ...state.params[type], ...(b.params || {}) };
      return;
    }
    state.extraBehaviors.push(cloneBehavior(b));
  });

  state.preservedPrimaryActions = (m.primaryActions || []).filter(
    (a) => a && !PANEL_MANAGED_PRIMARY_IDS.has(String(a.id || '')),
  );
  state.preservedTriggers = (m.triggers || []).filter(
    (t) => t && !isPanelManagedTrigger(t, state.behaviorIdsByType),
  );
  return state;
}

export function buildManifestJson(draft) {
  const behaviors = [];
  const primaryActions = [];
  const triggers = [];
  const portalId = draft.behaviorIdsByType?.['xr.portal.flip'] || 'portal_flip';
  const aliveId = draft.behaviorIdsByType?.['xr.anim.unlit_alive'] || 'unlit_alive';
  const tapId = draft.behaviorIdsByType?.['xr.anim.tap_elastic'] || 'tap_elastic';
  const audioId = draft.behaviorIdsByType?.['xr.audio.spatial'] || 'spatial_sound';

  for (const spec of XR_BEHAVIOR_CATALOG) {
    if (!draft.enabled[spec.type]) continue;
    const p = { ...(draft.params[spec.type] || {}) };
    if (spec.type === 'xr.light.studio' && !String(p.iblAsset || '').trim()) {
      delete p.iblAsset;
    }
    if (spec.type === 'xr.model.glb' && draft.style === 'STANDALONE_MODEL' && p.posZ < -0.1) {
      // Keep user override if edited, otherwise default stays
    }
    const behaviorId = draft.behaviorIdsByType?.[spec.type] || spec.defaultId;
    behaviors.push({
      id: behaviorId,
      type: spec.type,
      enabled: true,
      params: p,
    });
  }

  for (const extra of draft.extraBehaviors || []) {
    behaviors.push(cloneBehavior(extra));
  }

  if (draft.enabled['xr.portal.flip']) {
    primaryActions.push({
      id: 'act_flip',
      label: '翻转传送门',
      event: 'onPrimary:act_flip',
      emphasized: true,
    });
    triggers.push({
      event: 'onPrimary:act_flip',
      targetBehavior: portalId,
      action: 'toggleFlip',
      args: {},
    });
  }

  if (draft.enabled['xr.anim.unlit_alive']) {
    triggers.push({
      event: 'onTap',
      targetBehavior: aliveId,
      action: 'squashImpulse',
      args: {},
    });
  } else if (draft.enabled['xr.anim.tap_elastic']) {
    triggers.push({
      event: 'onTap',
      targetBehavior: tapId,
      action: 'playBounce',
      args: {},
    });
  }

  if (draft.enabled['xr.audio.spatial']) {
    primaryActions.push({
      id: 'act_audio',
      label: '切换声场',
      event: 'onPrimary:act_audio',
      emphasized: false,
    });
    triggers.push({
      event: 'onTap',
      targetBehavior: audioId,
      action: 'playSfx',
      args: {},
    });
    triggers.push({
      event: 'onPrimary:act_audio',
      targetBehavior: audioId,
      action: 'toggleSurroundMode',
      args: {},
    });
    if (draft.enabled['xr.portal.flip']) {
      triggers.push({
        event: 'onFlipStateChanged:open',
        targetBehavior: audioId,
        action: 'setBedPlaying',
        args: { playing: true },
      });
      triggers.push({
        event: 'onFlipStateChanged:closed',
        targetBehavior: audioId,
        action: 'setBedPlaying',
        args: { playing: false },
      });
    }
  }

  const behaviorIdSet = new Set(behaviors.map((b) => String(b.id)));
  const preservedTriggers = (draft.preservedTriggers || []).filter((t) =>
    behaviorIdSet.has(String(t?.targetBehavior || '')),
  );

  const mergedPrimary = mergeUniqueByKey(
    [...(draft.preservedPrimaryActions || []), ...primaryActions],
    (a) => String(a.id || a.event || JSON.stringify(a)),
  );
  const mergedTriggers = mergeUniqueByKey(
    [...preservedTriggers, ...triggers],
    (t) => `${t.event}|${t.targetBehavior}|${t.action}`,
  );

  return {
    schemaVersion: 1,
    minEngineVersion: 1,
    id: draft.id.trim() || `bundle_${draft.bundleDir}`,
    title: draft.title.trim() || '未命名摆件',
    subtitle: draft.subtitle.trim(),
    accessLevel: draft.accessLevel,
    style: draft.style,
    primaryActions: mergedPrimary,
    behaviors,
    triggers: mergedTriggers,
  };
}

export function buildKotlinPropSpec(draft) {
  const m = draft.params['xr.model.glb'] || {};
  const asset = m.asset || 'models/example.glb';
  const id = (draft.bundleDir || 'custom_prop').replace(/[^A-Za-z0-9_]/g, '_');
  return `PropSpec(
    id = "${id}_hero",
    label = "${draft.title || id}",
    source = "asset://${asset}",
    dimensions = Vec3Data(${Number(m.boundsX ?? 0.3).toFixed(2)}f, ${Number(m.boundsY ?? 0.22).toFixed(2)}f, ${Number(m.boundsZ ?? 0.3).toFixed(2)}f),
    position = Vec3Data(0f, -0.02f, ${Number(m.posZ ?? -0.18).toFixed(2)}f),
    rotationDeg = Vec3Data(0f, ${Number(m.yawDeg ?? -24).toFixed(0)}f, 0f),
    scale = Vec3Data(${Number(m.scale ?? 1).toFixed(2)}f, ${Number(m.scale ?? 1).toFixed(2)}f, ${Number(m.scale ?? 1).toFixed(2)}f),
    interactable = true,
)`;
}

export function renderXrManifestPanel(container, state) {
  const { draft, activeModel, compliance, apiClient, codeTab, onDraftChange, onCodeTabChange, onSyncBundle, onPromoteModel, onApplyBounds } = state;
  const tapAndAliveConflict = draft.enabled['xr.anim.tap_elastic'] && draft.enabled['xr.anim.unlit_alive'];
  const manifestObj = buildManifestJson(draft);
  const manifestStr = JSON.stringify(manifestObj, null, 2);
  const kotlinStr = buildKotlinPropSpec(draft);
  const assetUriStr = [
    `Bundle Manifest: app/src/main/assets/artifacts/${draft.bundleDir}/manifest.json`,
    `Model Relative : ${draft.params['xr.model.glb']?.asset || ''}`,
    `Entity URI     : asset://${draft.params['xr.model.glb']?.asset || ''}`,
    activeModel?.inferredScripts?.length ? `Source Script  : ${activeModel.inferredScripts.join(', ')}` : 'Source Script  : (未关联)',
  ].join('\n');

  const codePreview = codeTab === 'kotlin' ? kotlinStr : codeTab === 'uri' ? assetUriStr : manifestStr;

  container.innerHTML = '';

  // 1. Bundle Meta card
  const metaCard = document.createElement('div');
  metaCard.className = 'panel-card';
  metaCard.innerHTML = `
    <div class="panel-card-title">
      <span>摆件包契约 (ArtifactManifest)</span>
      ${compliance ? `<button id="btn-fill-bounds" class="btn btn-sm">填入推荐包围盒</button>` : ''}
    </div>
    <label class="field-label">
      <span>Bundle 目录名 (app/src/main/assets/artifacts/&lt;id&gt;)</span>
      <input id="xr-bundle-dir" class="input" value="${escapeHtml(draft.bundleDir)}" />
    </label>
    <label class="field-label">
      <span>Manifest ID</span>
      <input id="xr-id" class="input" value="${escapeHtml(draft.id)}" />
    </label>
    <label class="field-label">
      <span>展示标题</span>
      <input id="xr-title" class="input" value="${escapeHtml(draft.title)}" />
    </label>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;">
      <label class="field-label">
        <span>呈现形态 (style)</span>
        <select id="xr-style" class="select">
          <option value="PORTAL_DIORAMA" ${draft.style === 'PORTAL_DIORAMA' ? 'selected' : ''}>PORTAL_DIORAMA</option>
          <option value="STANDALONE_MODEL" ${draft.style === 'STANDALONE_MODEL' ? 'selected' : ''}>STANDALONE_MODEL</option>
          <option value="FULLSPACE_STAGE" ${draft.style === 'FULLSPACE_STAGE' ? 'selected' : ''}>FULLSPACE_STAGE</option>
        </select>
      </label>
      <label class="field-label">
        <span>访问级别 (accessLevel)</span>
        <select id="xr-access" class="select">
          <option value="FREE" ${draft.accessLevel === 'FREE' ? 'selected' : ''}>FREE</option>
          <option value="LOCKED_PRO" ${draft.accessLevel === 'LOCKED_PRO' ? 'selected' : ''}>LOCKED_PRO</option>
        </select>
      </label>
    </div>
  `;
  container.appendChild(metaCard);

  metaCard.querySelector('#xr-bundle-dir').addEventListener('input', (e) => {
    draft.bundleDir = e.target.value;
    onDraftChange();
  });
  metaCard.querySelector('#xr-id').addEventListener('input', (e) => {
    draft.id = e.target.value;
    onDraftChange();
  });
  metaCard.querySelector('#xr-title').addEventListener('input', (e) => {
    draft.title = e.target.value;
    onDraftChange();
  });
  metaCard.querySelector('#xr-style').addEventListener('change', (e) => {
    draft.style = e.target.value;
    onDraftChange();
  });
  metaCard.querySelector('#xr-access').addEventListener('change', (e) => {
    draft.accessLevel = e.target.value;
    onDraftChange();
  });
  const fillBtn = metaCard.querySelector('#btn-fill-bounds');
  if (fillBtn) {
    fillBtn.addEventListener('click', () => onApplyBounds());
  }

  // 2. Mutual exclusion warning
  if (tapAndAliveConflict) {
    const warn = document.createElement('div');
    warn.className = 'warn-box';
    warn.textContent = '⚠ 互斥提醒：TapElasticBehavior 源码禁止与 xr.anim.unlit_alive 同时启用（二者均写入 MODEL_BOUNCE_PIVOT）。建议只保留其中一项。';
    container.appendChild(warn);
  }

  // 3. 7 XrBehavior Blocks
  const behCard = document.createElement('div');
  behCard.className = 'panel-card';
  behCard.innerHTML = `<div class="panel-card-title"><span>XrBehaviorRegistry 积木 (${XR_BEHAVIOR_CATALOG.length})</span></div>`;

  XR_BEHAVIOR_CATALOG.forEach((spec) => {
    const isOn = !!draft.enabled[spec.type];
    const box = document.createElement('div');
    box.className = 'behavior-box';
    const head = document.createElement('label');
    head.className = 'behavior-head';
    head.style.cursor = 'pointer';
    head.innerHTML = `<span>${spec.title}</span><input type="checkbox" ${isOn ? 'checked' : ''} />`;
    head.querySelector('input').addEventListener('change', (e) => {
      draft.enabled[spec.type] = e.target.checked;
      onDraftChange();
    });
    box.appendChild(head);

    if (isOn) {
      spec.knobs.forEach((k) => {
        const val = draft.params[spec.type][k.key];
        const row = document.createElement('div');
        row.className = 'knob-row';
        if (k.type === 'bool') {
          row.innerHTML = `
            <label class="knob-head" style="cursor:pointer;">
              <span>${k.label}</span>
              <input type="checkbox" ${val ? 'checked' : ''} />
            </label>
          `;
          row.querySelector('input').addEventListener('change', (e) => {
            draft.params[spec.type][k.key] = e.target.checked;
            onDraftChange();
          });
        } else if (k.type === 'enum') {
          const opts = (k.options || [])
            .map((o) => `<option value="${escapeHtml(o.key)}" ${String(val) === String(o.key) ? 'selected' : ''}>${escapeHtml(o.label)}</option>`)
            .join('');
          row.innerHTML = `
            <div class="knob-head"><span>${k.label}</span></div>
            <select class="select">${opts}</select>
          `;
          row.querySelector('select').addEventListener('change', (e) => {
            draft.params[spec.type][k.key] = e.target.value;
            onDraftChange();
          });
        } else if (k.type === 'string') {
          row.innerHTML = `
            <div class="knob-head"><span>${k.label}</span></div>
            <input class="input" value="${escapeHtml(String(val ?? ''))}" />
          `;
          row.querySelector('input').addEventListener('input', (e) => {
            draft.params[spec.type][k.key] = e.target.value;
            onDraftChange();
          });
        } else {
          row.innerHTML = `
            <div class="knob-head">
              <span>${k.label}</span>
              <span class="mono-line" data-val-badge>${Number(val).toFixed(k.step < 0.01 ? 3 : k.step < 1 ? 2 : 0)}</span>
            </div>
            <input type="range" min="${k.min}" max="${k.max}" step="${k.step}" value="${val}" />
          `;
          const range = row.querySelector('input');
          const badge = row.querySelector('[data-val-badge]');
          range.addEventListener('input', (e) => {
            const num = parseFloat(e.target.value);
            draft.params[spec.type][k.key] = num;
            badge.textContent = num.toFixed(k.step < 0.01 ? 3 : k.step < 1 ? 2 : 0);
            onDraftChange({ quiet: true });
          });
        }
        box.appendChild(row);
      });
    }
    behCard.appendChild(box);
  });
  container.appendChild(behCard);

  // 4. Code Output & Sync Actions
  const outCard = document.createElement('div');
  outCard.className = 'panel-card';
  outCard.innerHTML = `
    <div class="panel-card-title">
      <span>XR 引用代码输出</span>
      <div class="mode-switch">
        <button class="mode-btn ${codeTab === 'manifest' ? 'active' : ''}" data-ctab="manifest">manifest.json</button>
        <button class="mode-btn ${codeTab === 'kotlin' ? 'active' : ''}" data-ctab="kotlin">PropSpec</button>
        <button class="mode-btn ${codeTab === 'uri' ? 'active' : ''}" data-ctab="uri">URI</button>
      </div>
    </div>
    <pre id="xr-code-preview" class="code-block"></pre>
    <div style="display:flex;flex-wrap:wrap;gap:8px;">
      <button id="btn-copy-xr-code" class="btn btn-primary" style="flex:1;">复制当前引用代码</button>
      <button id="btn-sync-manifest" class="btn btn-amber" ${apiClient.isWritable() ? '' : 'disabled'}>写入 App Bundle</button>
    </div>
    ${activeModel && activeModel.location === 'preview_only'
      ? `<button id="btn-promote-glb" class="btn" ${apiClient.isWritable() ? '' : 'disabled'}>同步此预览 .glb 到 app/assets/models/</button>`
      : ''}
  `;
  outCard.querySelector('#xr-code-preview').textContent = codePreview;

  outCard.querySelectorAll('[data-ctab]').forEach((btn) => {
    btn.addEventListener('click', () => onCodeTabChange(btn.dataset.ctab));
  });
  outCard.querySelector('#btn-copy-xr-code').addEventListener('click', async () => {
    const latest = codeTab === 'kotlin'
      ? buildKotlinPropSpec(draft)
      : codeTab === 'uri'
        ? assetUriStr
        : JSON.stringify(buildManifestJson(draft), null, 2);
    await navigator.clipboard.writeText(latest);
    state.notify('已复制 XR 引用代码到剪贴板');
  });
  outCard.querySelector('#btn-sync-manifest').addEventListener('click', () => {
    onSyncBundle(draft.bundleDir, buildManifestJson(draft));
  });
  const promoteBtn = outCard.querySelector('#btn-promote-glb');
  if (promoteBtn) {
    promoteBtn.addEventListener('click', () => onPromoteModel(activeModel));
  }
  container.appendChild(outCard);
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}
