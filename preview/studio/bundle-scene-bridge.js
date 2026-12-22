/**
 * Bridge XR Artifact bundles ↔ Studio scene items (place in env / import as scene).
 */

const STUDIO_LIGHT_TO_ENV_PRESET = {
  neutral_inspect: 'gallery',
  golden_mini: 'golden',
  studio_3pt: 'daylight',
  high_contrast_rim: 'glacier',
  unlit_original: 'gallery',
};

function num(raw, fallback = 0) {
  const v = Number(raw);
  return Number.isFinite(v) ? v : fallback;
}

export function resolveCatalogAssetId(models, assetRel) {
  const clean = String(assetRel || '').trim();
  if (!clean) return null;
  const list = models || [];
  let hit = list.find((m) => m.id === clean);
  if (hit) return hit.id;
  const base = clean.split('/').pop();
  hit = list.find(
    (m) => m.id === `models/${base}` || m.id.endsWith(`/${base}`) || m.name === base,
  );
  return hit?.id || (clean.startsWith('models/') || clean.startsWith('preview/') ? clean : `models/${base}`);
}

export function collectBundlePlaceables(manifest, referencedModel) {
  const behaviors = (manifest?.behaviors || []).filter(
    (b) => b && b.enabled !== false && (b.type === 'xr.model.glb' || b.type === 'xr.prim.block'),
  );
  if (behaviors.length) return behaviors;
  if (referencedModel) {
    return [{
      id: 'bundle_fallback_model',
      type: 'xr.model.glb',
      enabled: true,
      params: {
        asset: referencedModel,
        posX: 0,
        posY: 0,
        posZ: 0,
        pitchDeg: 0,
        yawDeg: 0,
        rollDeg: 0,
        scale: 1,
        scaleX: 1,
        scaleY: 1,
        scaleZ: 1,
        visible: true,
      },
    }];
  }
  return [];
}

export function placeableCentroid(placeables) {
  const pts = placeables.map((b) => {
    const p = b.params || {};
    return [num(p.posX, 0), num(p.posY, 0), num(p.posZ, 0)];
  });
  if (!pts.length) return [0, 0, 0];
  const sum = pts.reduce((acc, v) => [acc[0] + v[0], acc[1] + v[1], acc[2] + v[2]], [0, 0, 0]);
  return [sum[0] / pts.length, sum[1] / pts.length, sum[2] / pts.length];
}

export function computeGroupPlacementOffset(existingItemCount, centroid) {
  const offsetIdx = existingItemCount % 6;
  const target = [
    Number(((offsetIdx - 2.5) * 0.45).toFixed(3)),
    0,
    Number((((existingItemCount || 0) % 3) * 0.45).toFixed(3)),
  ];
  return [
    Number((target[0] - centroid[0]).toFixed(3)),
    Number((target[1] - centroid[1]).toFixed(3)),
    Number((target[2] - centroid[2]).toFixed(3)),
  ];
}

export function behaviorsToSceneItems(placeables, models, groupOffset, bundleLabel = '摆件包') {
  const items = [];
  const ox = groupOffset[0] || 0;
  const oy = groupOffset[1] || 0;
  const oz = groupOffset[2] || 0;
  const ts = Date.now();

  placeables.forEach((b, idx) => {
    const p = b.params || {};
    const uid = `bundle_${ts}_${idx}_${Math.floor(Math.random() * 1000)}`;
    const rot = [num(p.pitchDeg, 0), num(p.yawDeg, 0), num(p.rollDeg, 0)];
    const scaleUnified = num(p.scale, 1);
    const scale = [
      num(p.scaleX, scaleUnified),
      num(p.scaleY, scaleUnified),
      num(p.scaleZ, scaleUnified),
    ];
    const position = [
      Number((num(p.posX, 0) + ox).toFixed(3)),
      Number((num(p.posY, 0) + oy).toFixed(3)),
      Number((num(p.posZ, 0) + oz).toFixed(3)),
    ];

    if (b.type === 'xr.prim.block') {
      items.push({
        uid,
        kind: 'primitive',
        primitiveType: String(p.primitiveType || 'pedestal'),
        color: String(p.colorHex || '#3b4b63'),
        label: b.id || `${bundleLabel}·体块`,
        position,
        rotationDeg: rot,
        scale,
        visible: p.visible !== false,
        locked: false,
      });
      return;
    }

    const assetId = resolveCatalogAssetId(models, p.asset);
    if (!assetId) return;
    items.push({
      uid,
      kind: 'model',
      assetId,
      label: b.id || bundleLabel,
      position,
      rotationDeg: rot,
      scale,
      visible: p.visible !== false,
      locked: false,
    });
  });
  return items;
}

export function buildSceneFromBundle(bundle, models) {
  const m = bundle.manifest || {};
  const style = String(m.style || 'PORTAL_DIORAMA');
  const sceneType = style === 'FULLSPACE_STAGE' ? 'fullspace_scene' : 'shared_volume';
  const volumeMode = style === 'PORTAL_DIORAMA' ? 'portal' : 'standalone';

  const stageBeh = (m.behaviors || []).find((b) => b?.type === 'xr.stage.config' && b.enabled !== false);
  const stageP = stageBeh?.params || {};
  const lightBeh = (m.behaviors || []).find((b) => b?.type === 'xr.light.studio' && b.enabled !== false);
  const lightP = lightBeh?.params || {};

  const envPreset = String(stageP.envPreset || STUDIO_LIGHT_TO_ENV_PRESET[lightP.preset] || 'gallery');
  const keyIntensity = num(lightP.keyIntensity, 1400) / 650;
  const ambientIntensity = num(lightP.envLightingScale, 0.45);
  const floorSize = num(stageP.floorSize, 12);
  const spawnPoint = [
    num(stageP.spawnX, 0),
    num(stageP.spawnY, 0),
    num(stageP.spawnZ, sceneType === 'fullspace_scene' ? 3.2 : 0),
  ];
  const spawnYawDeg = num(stageP.spawnYawDeg, 0);
  const stageStyle = String(stageP.stageStyle || 'mixed');
  const autoOrbit = (m.behaviors || []).some((b) => b?.type === 'xr.anim.drag_orbit' && b.enabled !== false);

  const placeables = collectBundlePlaceables(m, bundle.referencedModel);
  const items = behaviorsToSceneItems(placeables, models, [0, 0, 0], m.title || bundle.bundleDir);

  const id = `scene_import_${Date.now()}`;
  const title = m.title || bundle.bundleDir || '导入场景';
  return {
    id,
    name: `${title}（自摆件包导入）`,
    sceneType,
    picoTarget: {
      bundleId: m.id || bundle.bundleId || `studio_${id}`,
      title,
      subtitle: m.subtitle || '',
      volumeMode,
      stageStyle: stageStyle === 'full' ? 'full' : 'mixed',
      spawnPoint,
      spawnYawDeg,
      autoOrbit,
    },
    environment: {
      preset: envPreset,
      floorSize,
      showGrid: true,
      showFloor: stageP.showFloor !== false,
      roomGuide: sceneType === 'shared_volume' ? 'room_8m' : 'none',
      ambientIntensity,
      keyIntensity,
      fogDensity: 0.012,
    },
    items,
    viewpoints: [
      {
        id: `vp_${Date.now()}`,
        name: '全局俯瞰',
        mode: 'orbit',
        position: [5.5, 4.2, 6.0],
        target: [0, 0.6, 0],
        yawDeg: -42,
        pitchDeg: -26,
        fov: 50,
        eyeHeight: 1.65,
      },
    ],
  };
}