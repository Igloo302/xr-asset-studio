/**
 * ObjectionXR Studio — Main SPA Controller
 */
import { StudioApiClient } from './api-client.js';
import { StudioViewer } from './viewer-core.js';
import { evaluateXrCompliance } from './xr-compliance.js';
import {
  createDefaultDraftForModel,
  loadDraftFromBundle,
  renderXrManifestPanel,
} from './xr-manifest-panel.js';
import { renderAgentBridgePanel } from './agent-bridge.js';
import { SceneBuilderEngine, PRIMITIVE_SPECS } from './scene-builder.js';
import { renderScenePanel } from './scene-panel.js';
import {
  behaviorsToSceneItems,
  buildSceneFromBundle,
  collectBundlePlaceables,
  computeGroupPlacementOffset,
  placeableCentroid,
} from './bundle-scene-bridge.js';
import {
  ASSET_TYPE_SPECS,
  PIPELINE_STAGES,
  SOURCE_PIPELINES,
  COLOR_MOOD_PRESETS,
  getTypeSpec,
  getStageSpec,
  suggestFilenameClient,
} from './asset-taxonomy.js';
import { ThumbnailQueueRenderer, resizeDataUrlToSquarePng } from './thumbnail-renderer.js';
import { exportAuditReport, openOrganizeImpactModal, openCollectionsModal } from './organize-modals.js';
import { createEmulatorPanel, setEmuPillLabel } from './emulator-panel.js';

const apiClient = new StudioApiClient();
const thumbRenderer = new ThumbnailQueueRenderer();

const state = {
  catalog: null,
  inboxTasks: [],
  scenesDoc: null,
  sceneLoadedId: null,
  sceneSelectedUid: null,
  sceneOverlayTab: 'items', // 'items' | 'vps'
  sceneOverlayCollapsed: false,
  scenePendingPlacement: null,
  category: 'all',
  search: '',
  centerMode: 'gallery', // 'gallery' | 'viewer' | 'compare' | 'scene'
  drawerTab: 'inspect',  // 'inspect' | 'xr' | 'scene' | 'pico' | 'agent'
  activeModel: null,
  activeBundle: null,
  activeCompareShot: null,
  liveStats: null,
  compliance: null,
  treeNodes: [],
  nodeSearch: '',
  selection: null,
  snapshotPath: '',
  xrDraft: null,
  xrCodeTab: 'manifest',
  agentTemplateId: 'script_edit',
  agentNotes: '',
  inboxFilter: 'all',
  // Asset Organization System v2
  viewMode: 'grid',
  smartFolder: null,
  filterAssetType: 'all',
  filterStage: 'all',
  filterSource: 'all',
  filterNaming: 'all',
  filterXr: 'all',
  filterRating: 'all',
  filterCollection: 'all',
  sortBy: 'name',
  batchMode: false,
  selectedIds: new Set(),
  thumbProgress: '',
  autoThumbStarted: false,
  sceneCompilePreview: null,
  sceneHotPushStatus: '',
  filtersOpen: null,
  nodeTreeOpen: false,
  viewerRailTab: 'models', // 'models' | 'tree'
  viewerModelFilter: '',
  viewerLoadedModelId: null,
  metaExtraOpen: false,
  exportingGlb: false,
};

let viewer = null;
let sceneBuilder = null;
let emulatorPanel = null;
const EMU_DEVICE_DEFAULT = 'emulator-5554';

// DOM refs
const el = {
  connPill: document.getElementById('conn-pill'),
  branchLabel: document.getElementById('branch-label'),
  roBanner: document.getElementById('ro-banner'),
  hotToast: document.getElementById('hot-toast'),
  searchInput: document.getElementById('search-input'),
  railNav: document.getElementById('rail-nav'),
  railGalleryPane: document.getElementById('rail-gallery-pane'),
  railViewerPane: document.getElementById('rail-viewer-pane'),
  railScenePane: document.getElementById('rail-scene-pane'),
  viewerActiveModelBar: document.getElementById('viewer-active-model-bar'),
  viewerModelFilter: document.getElementById('viewer-model-filter'),
  viewerModelList: document.getElementById('viewer-model-list'),
  railVwTabModels: document.getElementById('rail-vw-tab-models'),
  railVwTabTree: document.getElementById('rail-vw-tab-tree'),
  railViewerModels: document.getElementById('rail-viewer-models'),
  railViewerTree: document.getElementById('rail-viewer-tree'),
  galleryView: document.getElementById('gallery-view'),
  viewerStage: document.getElementById('viewer-stage'),
  canvasHost: document.getElementById('viewer-canvas-host'),
  comparePane: document.getElementById('compare-pane'),
  compareSelect: document.getElementById('compare-shot-select'),
  compareImg: document.getElementById('compare-shot-img'),
  sceneStage: document.getElementById('scene-stage'),
  sceneCanvasHost: document.getElementById('scene-canvas-host'),
  sceneOverlayTree: document.getElementById('scene-overlay-tree'),
  sceneOverlayBody: document.getElementById('scene-overlay-body'),
  sceneLoadingBadge: document.getElementById('scene-loading-badge'),
  sceneHudInfo: document.getElementById('scene-hud-info'),
  sceneCamTelemetry: document.getElementById('scene-cam-telemetry'),
  sceneOrbitTools: document.getElementById('scene-orbit-tools'),
  sceneFpsTools: document.getElementById('scene-fps-tools'),
  fpsOverlay: document.getElementById('fps-overlay'),
  fpsCrosshair: document.getElementById('fps-crosshair'),
  fpsLockPill: document.getElementById('fps-lock-pill'),
  fpsEyeSlider: document.getElementById('fps-eye-slider'),
  fpsEyeVal: document.getElementById('fps-eye-val'),
  fpsFovSlider: document.getElementById('fps-fov-slider'),
  fpsFovVal: document.getElementById('fps-fov-val'),
  fpsSpeedSlider: document.getElementById('fps-speed-slider'),
  fpsSpeedVal: document.getElementById('fps-speed-val'),
  drawerBody: document.getElementById('drawer-body'),
  nodeTreeList: document.getElementById('node-tree-list'),
  nodeFilterInput: document.getElementById('node-filter-input'),
  loadingBadge: document.getElementById('viewer-loading-badge'),
  organizeModal: document.getElementById('organize-modal'),
  collectionsModal: document.getElementById('collections-modal'),
  batchBar: document.getElementById('batch-bar'),
  pickInfo: document.getElementById('viewer-pick-info'),
  gazeOverlay: document.getElementById('gaze-overlay'),
  gazeHint: document.getElementById('gaze-hint'),
  gazeLockChk: document.getElementById('gaze-lock-chk'),
  gazeRadiusSlider: document.getElementById('gaze-radius-slider'),
  toastMsg: document.getElementById('toast-msg'),
  stageModal: document.getElementById('stage-modal'),
  stageTitle: document.getElementById('stage-title'),
  stageExternal: document.getElementById('stage-external'),
  stageFrame: document.getElementById('stage-frame'),
  lightboxModal: document.getElementById('lightbox-modal'),
  lightboxTitle: document.getElementById('lightbox-title'),
  lightboxImg: document.getElementById('lightbox-img'),
};

function notify(msg, isError = false) {
  el.toastMsg.className = `pill ${isError ? 'pill-fail' : 'pill-info'}`;
  el.toastMsg.textContent = msg;
  el.toastMsg.title = msg;
  el.toastMsg.style.display = 'inline-block';
  clearTimeout(notify._t);
  notify._t = setTimeout(() => {
    el.toastMsg.style.display = 'none';
  }, 2600);
}

function escapeHtml(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

const ICON_PATHS = {
  layers: '<path d="m12 3 8 4.5-8 4.5-8-4.5L12 3Z"/><path d="m4 12 8 4.5 8-4.5"/><path d="m4 16.5 8 4.5 8-4.5"/>',
  package: '<path d="M12 3 20 7.5v9L12 21 4 16.5v-9L12 3Z"/><path d="M12 12v9M4 7.5 12 12l8-4.5"/>',
  cube: '<path d="M12 3 20 7.5v9L12 21 4 16.5v-9L12 3Z"/><path d="M12 12 4 7.5M12 12l8-4.5M12 12v9"/>',
  blocks: '<rect x="3.5" y="3.5" width="7" height="7" rx="1.3"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.3"/><path d="M13.5 6.5h7M6.5 13.5v7"/>',
  monitor: '<rect x="3" y="4" width="18" height="12.5" rx="2"/><path d="M9 20.5h6M12 16.5v4"/>',
  code: '<path d="m9 8-4.5 4L9 16M15 8l4.5 4L15 16"/>',
  image: '<rect x="3" y="4.5" width="18" height="15" rx="2"/><circle cx="8.5" cy="9.5" r="1.5"/><path d="m4 17 4.5-4.5 3.5 3.5 3-3L20 18"/>',
  inbox: '<path d="M3.5 12.5h4l1.5 2.5h6l1.5-2.5h4"/><path d="M4.6 6.2 3.5 12.5v5A1.5 1.5 0 0 0 5 19h14a1.5 1.5 0 0 0 1.5-1.5v-5l-1.1-6.3A1.5 1.5 0 0 0 17.9 5H6.1a1.5 1.5 0 0 0-1.5 1.2Z"/>',
  download: '<path d="M12 4v11"/><path d="m7.5 10.5 4.5 4.5 4.5-4.5"/><path d="M4 19.5h16"/>',
  tag: '<path d="M4 4h7.6L20 12.4 12.4 20 4 11.6V4Z"/><circle cx="8" cy="8" r="1.3"/>',
  activity: '<path d="M3 12h3.5l2.5-6 4 12 2.5-6H21"/>',
  unlink: '<path d="M9.5 14.5 7 17a3.5 3.5 0 0 1-5-5l2.5-2.5"/><path d="m14.5 9.5 2.5-2.5a3.5 3.5 0 0 1 5 5L19.5 14.5"/><path d="M4 4l16 16"/>',
  star: '<path d="m12 4 2.4 5 5.6.8-4 3.9.9 5.5-4.9-2.6-4.9 2.6.9-5.5-4-3.9L9.6 9 12 4Z"/>',
  refresh: '<path d="M20.5 12a8.5 8.5 0 1 1-2.5-6"/><path d="M20.5 4v4.5H16"/>',
  external: '<path d="M14 4h6v6"/><path d="M20 4 11 13"/><path d="M18 14.5V19a1.5 1.5 0 0 1-1.5 1.5H5A1.5 1.5 0 0 1 3.5 19V7.5A1.5 1.5 0 0 1 5 6h4.5"/>',
  play: '<path d="M8 5.5 18.5 12 8 18.5V5.5Z"/>',
  copy: '<rect x="8.5" y="8.5" width="11" height="11" rx="2"/><path d="M15.5 5.5A1.5 1.5 0 0 0 14 4H5.5A1.5 1.5 0 0 0 4 5.5V14a1.5 1.5 0 0 0 1.5 1.5"/>',
  folder: '<path d="M3.5 6.5A1.5 1.5 0 0 1 5 5h4l2 2.5h8a1.5 1.5 0 0 1 1.5 1.5v8A1.5 1.5 0 0 1 19 20.5H5A1.5 1.5 0 0 1 3.5 19V6.5Z"/>',
};

function uiIcon(name, cls = '') {
  const path = ICON_PATHS[name];
  if (!path) return '';
  return `<svg class="ui-icon ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${path}</svg>`;
}

function cardBodyHtml({ title, subtitle, subtitleTitle, badge, metric, metricTitle, action }) {
  const sub = subtitle || '';
  const metricText = metric || '';
  const footHtml = (metricText || action)
    ? `
    <div class="asset-card-foot">
      <span class="card-metric" title="${escapeHtml(metricTitle || metricText)}">${escapeHtml(metricText)}</span>
      <div class="card-actions">${action || ''}</div>
    </div>`
    : '';
  return `
    <div class="asset-card-body">
      <div class="asset-card-title-row">
        <h3 class="card-title" title="${escapeHtml(title || '')}">${escapeHtml(title || '')}</h3>
        ${badge || ''}
      </div>
      <p class="card-sub" title="${escapeHtml(subtitleTitle || sub)}">${escapeHtml(sub)}</p>
    </div>${footHtml}
  `;
}

function thumbUrlWithVersion(url) {
  if (!url) return '';
  if (url.startsWith('data:')) return url;
  const sep = url.includes('?') ? '&' : '?';
  return `${url}${sep}v=${Date.now()}`;
}

function catalogItemById(assetId) {
  if (!state.catalog || !assetId) return null;
  const lists = ['models', 'bundles', 'prototypes', 'generators', 'concepts', 'screenshots', 'resources'];
  for (const key of lists) {
    const hit = (state.catalog[key] || []).find((x) => x.id === assetId);
    if (hit) return hit;
  }
  return null;
}

function buildCardThumbHtml(item, opts = {}) {
  const typeSpec = getTypeSpec(item.assetType || 'hero_prop');
  const ext = (item.name && item.name.includes('.')) ? item.name.split('.').pop() : '';
  const showCb = opts.showCheckbox !== false && state.batchMode;
  const cbHtml = showCb
    ? `<input type="checkbox" class="card-select-cb" ${state.selectedIds.has(item.id) ? 'checked' : ''} />`
    : '';
  const canRegen = !!item.webUrl && item.category === 'models';
  const regenHtml = canRegen
    ? `<button type="button" class="card-thumb-regen" title="重新渲染缩略图" aria-label="重新渲染缩略图">${uiIcon('refresh')}</button>`
    : '';
  const wrapClass = opts.compact ? 'card-thumb-wrap card-thumb-wrap--compact' : 'card-thumb-wrap';

  if (item.thumbnailUrl) {
    const src = thumbUrlWithVersion(item.thumbnailUrl);
    return `<div class="${wrapClass}" data-asset-id="${escapeHtml(item.id)}">${cbHtml}<img class="card-thumb-img" src="${escapeHtml(src)}" alt="${escapeHtml(item.name || item.id)}" loading="lazy" />${regenHtml}</div>`;
  }
  const typeColor = typeSpec.color || '#94a3b8';
  return `<div class="${wrapClass}" data-asset-id="${escapeHtml(item.id)}">${cbHtml}<div class="card-thumb-fallback"><span class="card-thumb-type" style="color:${typeColor}">${escapeHtml(typeSpec.short)}</span>${ext ? `<span class="card-thumb-ext">.${escapeHtml(ext)}</span>` : ''}</div>${regenHtml}</div>`;
}

function replaceThumbWrapWithFallback(wrap, item) {
  if (!wrap || wrap.querySelector('.card-thumb-fallback')) return;
  const typeSpec = getTypeSpec(item?.assetType || 'hero_prop');
  const ext = item?.name?.includes('.') ? item.name.split('.').pop() : '';
  const typeColor = typeSpec.color || '#94a3b8';
  wrap.querySelector('.card-thumb-img')?.remove();
  const fallbackEl = document.createElement('div');
  fallbackEl.className = 'card-thumb-fallback';
  fallbackEl.innerHTML = `<span class="card-thumb-type" style="color:${typeColor}">${escapeHtml(typeSpec.short)}</span>${ext ? `<span class="card-thumb-ext">.${escapeHtml(ext)}</span>` : ''}`;
  const regen = wrap.querySelector('.card-thumb-regen');
  wrap.insertBefore(fallbackEl, regen || null);
}

function wireCardThumbEvents(root, handlers = {}) {
  if (!root) return;
  root.querySelectorAll('.card-thumb-img').forEach((img) => {
    if (img.dataset.wired === '1') return;
    img.dataset.wired = '1';
    img.addEventListener('error', () => {
      const wrap = img.closest('.card-thumb-wrap');
      const item = catalogItemById(wrap?.dataset?.assetId);
      replaceThumbWrapWithFallback(wrap, item);
      notify(`缩略图加载失败，已回退占位: ${item?.name || wrap?.dataset?.assetId || '未知资产'}`);
    });
  });

  root.querySelectorAll('.card-thumb-regen').forEach((btn) => {
    if (btn.dataset.wired === '1') return;
    btn.dataset.wired = '1';
    btn.addEventListener('click', async (e) => {
      e.stopPropagation();
      const wrap = btn.closest('.card-thumb-wrap');
      const item = catalogItemById(wrap?.dataset?.assetId);
      if (item) await regenerateOneThumbnail(item);
      handlers.onRegen?.(item);
    });
  });

  root.querySelectorAll('.card-select-cb').forEach((cb) => {
    if (cb.dataset.wired === '1') return;
    cb.dataset.wired = '1';
    cb.addEventListener('click', (e) => {
      e.stopPropagation();
      const wrap = cb.closest('.card-thumb-wrap');
      const id = wrap?.dataset?.assetId;
      if (!id) return;
      if (cb.checked) state.selectedIds.add(id);
      else state.selectedIds.delete(id);
      renderBatchBar();
    });
  });
}

function thumbDependentAssetIds(modelAssetId) {
  const ids = [modelAssetId];
  const model = catalogItemById(modelAssetId);
  for (const b of state.catalog?.bundles || []) {
    if (b.referencedModel === modelAssetId) ids.push(b.id);
  }
  if (model?.name) {
    for (const g of state.catalog?.generators || []) {
      if ((g.outputGlbs || []).includes(model.name)) ids.push(g.id);
    }
  }
  return [...new Set(ids)];
}

function wireSceneModelPickImg(img) {
  if (!img || img.dataset.wired === '1') return;
  img.dataset.wired = '1';
  img.addEventListener('error', () => {
    const fb = document.createElement('span');
    fb.className = 'scene-model-pick-fallback';
    fb.textContent = (img.alt || '?').slice(0, 2);
    img.replaceWith(fb);
  });
}

function updateSceneModelPickThumb(assetId, thumbnailUrl) {
  if (!assetId || !thumbnailUrl) return;
  const src = thumbUrlWithVersion(thumbnailUrl);
  document.querySelectorAll('.scene-model-pick').forEach((btn) => {
    if (btn.dataset.modelId !== assetId) return;
    let img = btn.querySelector('.scene-model-pick-img');
    const fb = btn.querySelector('.scene-model-pick-fallback');
    if (fb) {
      img = document.createElement('img');
      img.className = 'scene-model-pick-img';
      img.alt = btn.getAttribute('title') || assetId;
      img.loading = 'lazy';
      fb.replaceWith(img);
      img.dataset.wired = '0';
    }
    if (img) {
      img.src = src;
      wireSceneModelPickImg(img);
    }
  });
}

function patchCardThumbWrap(wrap, assetId, thumbnailUrl) {
  const src = thumbUrlWithVersion(thumbnailUrl);
  let img = wrap.querySelector('.card-thumb-img');
  wrap.querySelector('.card-thumb-fallback')?.remove();
  if (!img) {
    const regen = wrap.querySelector('.card-thumb-regen');
    img = document.createElement('img');
    img.className = 'card-thumb-img';
    img.alt = assetId;
    img.loading = 'lazy';
    wrap.insertBefore(img, regen || null);
    img.dataset.wired = '0';
  }
  img.src = src;
  wireCardThumbEvents(wrap);
}

function updateThumbInDom(assetId, thumbnailUrl) {
  if (!assetId || !thumbnailUrl) return;
  for (const id of thumbDependentAssetIds(assetId)) {
    document.querySelectorAll('.card-thumb-wrap[data-asset-id]').forEach((wrap) => {
      if (wrap.dataset.assetId !== id) return;
      patchCardThumbWrap(wrap, id, thumbnailUrl);
    });
    const item = catalogItemById(id);
    if (item) item.thumbnailUrl = thumbnailUrl;
  }
  updateSceneModelPickThumb(assetId, thumbnailUrl);
}

function updateThumbProgressUi() {
  const btn = document.getElementById('org-gen-thumbs');
  if (!btn) return;
  if (state.thumbProgress) {
    btn.textContent = `${state.thumbProgress} (点击取消)`;
  } else {
    btn.textContent = '补全缩略图';
  }
}

function formatTrisShort(n) {
  const val = Number(n) || 0;
  if (!val) return '— 面';
  if (val >= 1000) {
    const k = val / 1000;
    return `${k >= 10 ? Math.round(k) : k.toFixed(1)}k 面`;
  }
  return `${Math.round(val)} 面`;
}

function summarizeComplianceBadge(comp) {
  if (!comp) return { text: '未检测', cls: '' };
  if (comp.overall === 'pass') return { text: '预算合格', cls: 'status-badge--pass' };
  const checks = comp.checks || [];
  if (comp.overall === 'fail') {
    if (checks.some((c) => c.key === 'texture' && c.status === 'fail')) return { text: '含 WebP 贴图', cls: 'status-badge--fail' };
    if (checks.some((c) => c.key === 'tris' && c.status === 'fail')) return { text: '超面数预算', cls: 'status-badge--fail' };
    if (checks.some((c) => c.key === 'size' && c.status === 'fail')) return { text: '超体积预算', cls: 'status-badge--fail' };
    return { text: '超出预算', cls: 'status-badge--fail' };
  }
  if (checks.some((c) => c.key === 'tris' && c.status === 'warn')) return { text: '面数偏高', cls: 'status-badge--warn' };
  if (checks.some((c) => c.key === 'size' && c.status === 'warn')) return { text: '体积偏大', cls: 'status-badge--warn' };
  if (checks.some((c) => c.key === 'pivot' && c.status === 'warn')) return { text: 'Pivot 偏移', cls: 'status-badge--warn' };
  if (checks.some((c) => c.key === 'scale' && c.status === 'warn')) return { text: '需按框缩放', cls: 'status-badge--warn' };
  return { text: '有告警', cls: 'status-badge--warn' };
}

function ensureViewer() {
  if (viewer) return viewer;
  viewer = new StudioViewer(el.canvasHost, {
    onLoading: (loading, name) => {
      el.loadingBadge.style.display = loading ? 'block' : 'none';
      if (loading) el.loadingBadge.textContent = `正在加载 ${name || '模型'}...`;
    },
    onLoaded: (stats) => {
      state.liveStats = stats;
      state.treeNodes = stats.treeNodes || [];
      const baseInspect = state.activeModel?.inspect || {};
      state.compliance = evaluateXrCompliance({
        fileSizeBytes: baseInspect.fileSizeBytes || 0,
        trianglesCount: stats.trianglesCount || baseInspect.trianglesCount || 0,
        hasWebP: !!baseInspect.hasWebP,
        hasUnlit: stats.hasUnlit || !!baseInspect.hasUnlit,
        hasDoubleSided: stats.hasDoubleSided || !!baseInspect.hasDoubleSided,
        boundsMin: stats.boundsMin,
        boundsMax: stats.boundsMax,
        sizeMeters: stats.sizeMeters,
        isModularKit: state.activeModel?.bucket === 'modular_kit',
      });
      renderNodeTree();
      renderDrawer();
    },
    onError: (msg) => {
      notify(`模型加载失败: ${msg}`);
    },
    onNodeSelected: (node) => {
      renderNodeTree();
      if (node) {
        el.pickInfo.textContent = `选中节点: ${node.name} (Shift+点击表面可拾取坐标)`;
      }
    },
    onSurfacePick: (pick) => {
      state.selection = pick;
      el.pickInfo.textContent = `已拾取 ${pick.nodeName} @ [${pick.localPoint.join(', ')}]`;
      if (state.drawerTab === 'agent') {
        renderDrawer();
      }
    },
    onGazeHint: (hint) => {
      el.gazeHint.textContent = hint;
    },
  });
  return viewer;
}

function renderConnectionUi() {
  if (apiClient.isWritable()) {
    el.connPill.className = 'pill pill-rw';
    el.connPill.textContent = '本地读写';
    el.connPill.title = '已连接本地 Studio 服务 (127.0.0.1)，修改可直接写入仓库';
    el.roBanner.classList.remove('visible');
  } else {
    el.connPill.className = 'pill pill-ro';
    el.connPill.textContent = '只读预览';
    el.connPill.title = '当前读取静态 preview/catalog.json，可浏览与复制代码，不支持写入磁盘';
    el.roBanner.classList.add('visible');
  }
  el.branchLabel.textContent = `${state.catalog?.repoName || 'ObjectionXR'} · ${state.catalog?.branch || apiClient.branch}`;
}

function renderRail() {
  const c = state.catalog?.counts || {};
  const totalCount =
    (c.models || 0) +
    (c.bundles || 0) +
    (c.prototypes || 0) +
    (c.generators || 0) +
    (c.concepts || 0) +
    (c.screenshots || 0) +
    (c.resources || 0);
  const items = [
    { id: 'all', label: '全部资产', icon: 'layers', count: totalCount },
    { id: 'bundles', label: 'XR 资产包', icon: 'package', count: c.bundles || 0 },
    { id: 'models', label: '3D 模型 (.glb)', icon: 'cube', count: c.models || 0 },
    { id: 'modular_kit', label: '模块件 (Kit)', icon: 'blocks', count: c.modularKit || 0 },
    { id: 'prototypes', label: 'WebGL 原型', icon: 'monitor', count: c.prototypes || 0 },
    { id: 'generators', label: '程序化脚本', icon: 'code', count: c.generators || 0 },
    { id: 'concepts', label: '参考图与截图', icon: 'image', count: (c.concepts || 0) + (c.screenshots || 0) },
  ];

  el.railNav.innerHTML = `<div class="rail-group-title">资产库</div>`;
  items.forEach((it) => {
    const btn = document.createElement('button');
    const isEmpty = it.id !== 'all' && !it.count;
    btn.className = `rail-item ${state.category === it.id && !state.smartFolder && state.filterCollection === 'all' ? 'active' : ''} ${isEmpty ? 'is-empty' : ''}`;
    btn.innerHTML = `${uiIcon(it.icon)}<span class="rail-item-label">${it.label}</span><span class="rail-count">${it.count}</span>`;
    btn.addEventListener('click', () => {
      state.category = it.id;
      state.smartFolder = null;
      state.filterCollection = 'all';
      setCenterMode('gallery');
      renderRail();
      renderGallery();
    });
    el.railNav.appendChild(btn);
  });

  // Quick Views (Smart Folders)
  const smartFolders = [
    { id: 'xr_issues', label: '预算告警', icon: 'activity', count: c.xrIssues || 0 },
    { id: 'naming_warn', label: '命名待修', icon: 'tag', count: c.namingWarn || 0 },
    { id: 'orphans', label: '未被引用', icon: 'unlink', count: c.orphans || 0 },
    { id: 'unorganized', label: '未归类', icon: 'download', count: c.unorganized || 0 },
    { id: 'top_rated', label: '高分精选', icon: 'star', count: '' },
  ];
  const sfTitle = document.createElement('div');
  sfTitle.className = 'rail-section-title';
  sfTitle.innerHTML = '<span>快捷视图</span>';
  el.railNav.appendChild(sfTitle);

  smartFolders.forEach((sf) => {
    const btn = document.createElement('button');
    const isEmpty = sf.count === 0;
    btn.className = `rail-item ${state.smartFolder === sf.id ? 'active' : ''} ${isEmpty ? 'is-empty' : ''}`;
    btn.innerHTML = `${uiIcon(sf.icon)}<span class="rail-item-label">${sf.label}</span>${sf.count !== '' ? `<span class="rail-count">${sf.count}</span>` : ''}`;
    btn.addEventListener('click', () => {
      state.smartFolder = state.smartFolder === sf.id ? null : sf.id;
      state.category = 'all';
      state.filterCollection = 'all';
      setCenterMode('gallery');
      renderRail();
      renderGallery();
    });
    el.railNav.appendChild(btn);
  });

  // Asset Collections
  const cols = state.catalog?.collections || [];
  const colTitle = document.createElement('div');
  colTitle.className = 'rail-section-title';
  colTitle.innerHTML = `<span>资产合集</span>${apiClient.isWritable() ? '<button class="rail-mini-btn" id="btn-manage-cols">管理</button>' : ''}`;
  el.railNav.appendChild(colTitle);

  if (!cols.length) {
    const hint = document.createElement('div');
    hint.className = 'rail-empty';
    hint.textContent = '暂无资产合集';
    el.railNav.appendChild(hint);
  }

  cols.forEach((col) => {
    const btn = document.createElement('button');
    btn.className = `rail-item ${state.filterCollection === col.id ? 'active' : ''}`;
    btn.innerHTML = `<i class="col-dot" style="background:${escapeHtml(col.color || 'var(--accent)')}"></i><span class="rail-item-label">${escapeHtml(col.name)}</span>`;
    btn.addEventListener('click', () => {
      state.filterCollection = state.filterCollection === col.id ? 'all' : col.id;
      state.smartFolder = null;
      state.category = 'all';
      setCenterMode('gallery');
      renderRail();
      renderGallery();
    });
    el.railNav.appendChild(btn);
  });

  document.getElementById('btn-manage-cols')?.addEventListener('click', () => {
    openCollectionsModal(el.collectionsModal, state.catalog?.collections || [], {
      onSave: async (updatedCols) => {
        try {
          await apiClient.saveCollections(updatedCols);
          notify('资产合集已保存');
          await reloadAll();
        } catch (err) {
          notify(`保存合集失败: ${err.message}`);
        }
      },
    });
  });
}

function renderViewerRail() {
  const isTree = state.viewerRailTab === 'tree';
  state.nodeTreeOpen = isTree;
  el.railVwTabModels?.classList.toggle('active', !isTree);
  el.railVwTabModels?.setAttribute('aria-selected', isTree ? 'false' : 'true');
  el.railVwTabTree?.classList.toggle('active', isTree);
  el.railVwTabTree?.setAttribute('aria-selected', isTree ? 'true' : 'false');
  el.railViewerModels?.classList.toggle('active', !isTree);
  el.railViewerTree?.classList.toggle('active', isTree);

  const nodeTreeBtn = document.getElementById('btn-toggle-node-tree');
  nodeTreeBtn?.setAttribute('aria-expanded', isTree ? 'true' : 'false');
  nodeTreeBtn?.classList.toggle('btn-primary', isTree);

  if (el.viewerActiveModelBar) {
    const m = state.activeModel;
    if (m) {
      const insp = m.inspect || {};
      const sizeStr = insp.fileSizeMB != null ? `${Number(insp.fileSizeMB).toFixed(2)} MB` : '—';
      const trisStr = formatTrisShort(state.liveStats?.trianglesCount || insp.trianglesCount);
      el.viewerActiveModelBar.innerHTML = `
        <div class="rail-active-name" title="${escapeHtml(m.meta?.displayName || m.name)}">${escapeHtml(m.meta?.displayName || m.name)}</div>
        <div class="rail-active-meta mono-line">${escapeHtml(sizeStr)} · ${escapeHtml(trisStr)}</div>
      `;
    } else {
      el.viewerActiveModelBar.innerHTML = `
        <div class="rail-active-name">未选中模型</div>
        <div class="rail-active-meta mono-line">从资产库选择 .glb 预览</div>
      `;
    }
  }

  if (!el.viewerModelList) return;
  const q = state.viewerModelFilter.trim().toLowerCase();
  const models = (state.catalog?.models || []).filter((m) => {
    if (!q) return true;
    return `${m.name} ${m.meta?.displayName || ''} ${m.id}`.toLowerCase().includes(q);
  });
  el.viewerModelList.innerHTML = '';
  if (!models.length) {
    el.viewerModelList.innerHTML = `<div class="rail-empty">无匹配模型</div>`;
    return;
  }
  models.forEach((m) => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = `rail-model-item ${state.activeModel?.id === m.id ? 'active' : ''}`;
    const label = m.meta?.displayName || m.name;
    const sub = `${m.inspect?.fileSizeMB != null ? Number(m.inspect.fileSizeMB).toFixed(1) + ' MB · ' : ''}${formatTrisShort(m.inspect?.trianglesCount)}`;
    const thumbHtml = m.thumbnailUrl
      ? `<img class="rail-model-thumb" src="${escapeHtml(thumbUrlWithVersion(m.thumbnailUrl))}" alt="" loading="lazy" />`
      : `<span class="rail-model-thumb-fb">${escapeHtml((m.name || 'GL').slice(0, 2))}</span>`;
    btn.innerHTML = `${thumbHtml}<span class="rail-model-text"><span class="rail-model-name">${escapeHtml(label)}</span><span class="rail-model-sub">${escapeHtml(sub)}</span></span>`;
    btn.addEventListener('click', () => selectModel(m, true));
    el.viewerModelList.appendChild(btn);
  });
}

function loadActiveModelIntoViewer(force = false) {
  const m = state.activeModel;
  if (!m?.webUrl) return;
  if (!force && state.viewerLoadedModelId === m.id) return;
  const v = ensureViewer();
  const preset = m.meta?.preferredPreset || 'golden';
  v.applyPreset(preset);
  syncPresetButtons(preset);
  state.viewerLoadedModelId = m.id;
  v.loadModel(m.webUrl, m.meta?.displayName || m.name);
}

function setCenterMode(mode) {
  state.centerMode = mode;
  document.querySelectorAll('[data-center-mode]').forEach((b) => {
    b.classList.toggle('active', b.dataset.centerMode === mode);
  });
  const showViewer = mode === 'viewer' || mode === 'compare';
  const showScene = mode === 'scene';
  if (!showScene && sceneBuilder) {
    sceneBuilder.exitPointerLock();
  }
  el.galleryView.style.display = showViewer || showScene ? 'none' : 'block';
  el.viewerStage.classList.toggle('active', showViewer);
  el.comparePane.classList.toggle('visible', mode === 'compare');
  el.sceneStage.classList.toggle('active', showScene);

  el.railGalleryPane?.classList.toggle('active', !showViewer && !showScene);
  el.railViewerPane?.classList.toggle('active', showViewer);
  el.railScenePane?.classList.toggle('active', showScene);

  if (showViewer) {
    if (state.drawerTab === 'scene') {
      state.drawerTab = 'inspect';
      renderDrawerTabs();
    }
    const v = ensureViewer();
    loadActiveModelIntoViewer();
    renderViewerRail();
    renderNodeTree();
    renderDrawer();
    requestAnimationFrame(() => v.resize());
    if (mode === 'compare') refreshCompareScreenshots();
  } else if (showScene) {
    if (state.drawerTab !== 'scene') {
      state.drawerTab = 'scene';
      renderDrawerTabs();
    }
    const sb = ensureSceneBuilder();
    requestAnimationFrame(() => sb.resize());
    const activeSc = getActiveScene();
    if (activeSc && state.sceneLoadedId !== activeSc.id) {
      loadActiveSceneIntoEngine();
    }
    renderSceneOverlay();
    renderDrawer();
  } else {
    if (state.drawerTab === 'scene') {
      state.drawerTab = 'inspect';
      renderDrawerTabs();
    }
    renderDrawer();
  }
}

function normalizeCompareShotUrl(res) {
  if (!res) return '';
  if (res.webUrl) return res.webUrl;
  if (res.path) return `../${res.path}`;
  const raw = res.previewUrl || '';
  if (raw.startsWith('../')) return raw;
  if (raw.startsWith('/')) return `..${raw}`;
  return raw;
}

function compareImgSrc(webUrl) {
  if (!webUrl) return '';
  const sep = webUrl.includes('?') ? '&' : '?';
  return `${webUrl}${sep}t=${Date.now()}`;
}

function getSelectedEmuDeviceSerial() {
  const input = document.getElementById('emu-serial-input');
  const value = input?.value?.trim();
  return value || EMU_DEVICE_DEFAULT;
}

async function handleEmuCaptureResult(res) {
  if (!res) return;
  const url = normalizeCompareShotUrl(res);
  if (url) {
    state.activeCompareShot = url;
    await reloadAll();
    if (state.centerMode === 'compare') refreshCompareScreenshots();
  }
}

async function captureFromComparePane() {
  if (!apiClient.isWritable()) {
    notify('静态只读模式无法实拍，请启动 asset_studio_server');
    return;
  }
  try {
    const res = await apiClient.emulatorCapture(getSelectedEmuDeviceSerial());
    await handleEmuCaptureResult(res);
    notify(`实拍完成 (${res.elapsedMs}ms)`);
  } catch (err) {
    notify(`实拍失败: ${err.message}`);
  }
}

function refreshCompareScreenshots() {
  const shots = [...(state.catalog?.screenshots || []), ...(state.catalog?.tmpSnapshots || [])];
  el.compareSelect.innerHTML = '';
  if (!shots.length) {
    el.compareSelect.innerHTML = '<option value="">暂无截图</option>';
    el.compareImg.src = '';
    return;
  }
  const stem = (state.activeModel?.stem || '').toLowerCase();
  let matched = shots.find((s) => stem && s.name.toLowerCase().includes(stem.split('_')[0]));
  if (!matched) matched = shots[0];
  const wanted = state.activeCompareShot || matched.webUrl;
  const hasWanted = shots.some((s) => s.webUrl === wanted);
  state.activeCompareShot = hasWanted ? wanted : matched.webUrl;

  shots.forEach((s) => {
    const opt = document.createElement('option');
    opt.value = s.webUrl;
    opt.textContent = s.repoPath;
    if (s.webUrl === state.activeCompareShot) opt.selected = true;
    el.compareSelect.appendChild(opt);
  });
  el.compareImg.src = compareImgSrc(el.compareSelect.value);
}

function selectModel(modelItem, openViewer = true) {
  state.activeModel = modelItem;
  state.selection = null;
  state.snapshotPath = '';
  const linkedBundle = (state.catalog?.bundles || []).find(
    (b) => b.bundleId === modelItem.linkedBundleId || b.referencedModel === modelItem.id
  );
  state.activeBundle = linkedBundle || null;

  const inspect = modelItem.inspect || {};
  state.compliance = evaluateXrCompliance({
    fileSizeBytes: inspect.fileSizeBytes || 0,
    trianglesCount: inspect.trianglesCount || 0,
    hasWebP: !!inspect.hasWebP,
    hasUnlit: !!inspect.hasUnlit,
    hasDoubleSided: !!inspect.hasDoubleSided,
    boundsMin: inspect.boundsMin || [0, 0, 0],
    boundsMax: inspect.boundsMax || [0, 0, 0],
    sizeMeters: inspect.sizeMeters || [0, 0, 0],
    isModularKit: modelItem.bucket === 'modular_kit',
  });

  state.xrDraft = linkedBundle
    ? loadDraftFromBundle(linkedBundle)
    : createDefaultDraftForModel(modelItem, state.compliance);

  if (openViewer) {
    state.viewerLoadedModelId = null;
    setCenterMode(state.centerMode === 'compare' ? 'compare' : 'viewer');
  }
  renderViewerRail();
  renderGallery();
  renderDrawer();
}

function selectBundle(bundleItem) {
  state.activeBundle = bundleItem;
  state.xrDraft = loadDraftFromBundle(bundleItem);
  const linkedModel = (state.catalog?.models || []).find(
    (m) => m.id === bundleItem.referencedModel || m.linkedBundleId === bundleItem.bundleId
  );
  if (linkedModel) {
    selectModel(linkedModel, true);
  } else {
    renderDrawer();
  }
  state.drawerTab = 'xr';
  renderDrawerTabs();
  renderDrawer();
}

function matchesQuery(text) {
  const q = state.search.trim().toLowerCase();
  if (!q) return true;
  return String(text || '').toLowerCase().includes(q);
}

function getAllCatalogItems() {
  if (!state.catalog) return [];
  return [
    ...(state.catalog.models || []),
    ...(state.catalog.bundles || []),
    ...(state.catalog.prototypes || []),
    ...(state.catalog.generators || []),
    ...(state.catalog.concepts || []),
    ...(state.catalog.screenshots || []),
    ...(state.catalog.resources || []),
  ];
}

function getItemXrStatus(it) {
  const insp = it?.inspect;
  if (!insp) return 'none';
  const warns = insp.xrWarnings || [];
  if (warns.some((w) => w.severity === 'error')) return 'fail';
  const b = insp.xrBudget || {};
  if (b.sizeStatus === 'fail' || b.trisStatus === 'fail' || b.webpWarning) return 'fail';
  if (warns.some((w) => w.severity === 'warn') || b.sizeStatus === 'warn' || b.trisStatus === 'warn') return 'warn';
  return 'pass';
}

function applyOrgFilters(items) {
  let out = items.filter((it) => {
    const m = it.meta || {};
    if (state.filterAssetType !== 'all' && it.assetType !== state.filterAssetType) return false;
    if (state.filterStage !== 'all' && (m.pipelineStage || 'inbox') !== state.filterStage) return false;
    if (state.filterSource !== 'all' && (m.sourcePipeline || 'unknown') !== state.filterSource) return false;
    if (state.filterNaming !== 'all' && (it.namingAudit?.status || 'warn') !== state.filterNaming) return false;
    if (state.filterXr !== 'all' && getItemXrStatus(it) !== state.filterXr) return false;
    if (state.filterRating !== 'all' && (Number(m.rating) || 0) < Number(state.filterRating)) return false;
    if (state.filterCollection !== 'all' && !(m.collections || []).includes(state.filterCollection)) return false;

    if (state.smartFolder === 'unorganized') {
      const stage = m.pipelineStage || 'inbox';
      if (stage !== 'inbox' && (it.completeness?.score ?? 100) >= 60) return false;
    } else if (state.smartFolder === 'naming_warn') {
      if (it.namingAudit?.status !== 'warn') return false;
    } else if (state.smartFolder === 'xr_issues') {
      const xrSt = getItemXrStatus(it);
      if (xrSt !== 'warn' && xrSt !== 'fail') return false;
    } else if (state.smartFolder === 'orphans') {
      if (!it.isOrphan) return false;
    } else if (state.smartFolder === 'top_rated') {
      if ((m.rating || 0) < 4) return false;
    }
    return matchesQuery(`${it.id} ${it.name} ${m.displayName || ''} ${m.canonicalName || ''} ${(m.styleTags || []).join(' ')}`);
  });

  out = [...out].sort((a, b) => {
    if (state.sortBy === 'size') return (b.inspect?.fileSizeBytes || b.sizeBytes || 0) - (a.inspect?.fileSizeBytes || a.sizeBytes || 0);
    if (state.sortBy === 'tris') return (b.inspect?.trianglesCount || 0) - (a.inspect?.trianglesCount || 0);
    if (state.sortBy === 'completeness') return (b.completeness?.score || 0) - (a.completeness?.score || 0);
    if (state.sortBy === 'rating') return (b.meta?.rating || 0) - (a.meta?.rating || 0);
    return String(a.name || a.id).localeCompare(String(b.name || b.id));
  });
  return out;
}

function renderBatchBar() {
  const bar = el.batchBar;
  if (!bar) return;
  const count = state.selectedIds.size;
  if (count === 0) {
    bar.classList.add('hidden');
    bar.innerHTML = '';
    return;
  }
  bar.classList.remove('hidden');
  const stageOpts = PIPELINE_STAGES.map((s) => `<option value="${s.id}">${s.label}</option>`).join('');
  const typeOpts = Object.entries(ASSET_TYPE_SPECS)
    .map(([k, v]) => `<option value="${k}">${v.label}</option>`)
    .join('');
  const colOpts = (state.catalog?.collections || [])
    .map((c) => `<option value="${escapeHtml(c.id)}">${escapeHtml(c.name)}</option>`)
    .join('');

  bar.innerHTML = `
    <span style="font-size:12px;font-weight:700;color:#7dd3fc;">已选 ${count} 项</span>
    <select id="batch-stage" class="org-select"><option value="">批量改阶段...</option>${stageOpts}</select>
    <select id="batch-type" class="org-select"><option value="">批量改类型...</option>${typeOpts}</select>
    ${colOpts ? `<select id="batch-col" class="org-select"><option value="">加入集合...</option>${colOpts}</select>` : ''}
    <input id="batch-tags-input" class="org-select batch-tag-input" type="text" placeholder="批量标签 (逗号)..." />
    <button class="btn btn-sm" id="batch-tags-btn" ${!apiClient.isWritable() ? 'disabled' : ''}>加标签</button>
    <button class="btn btn-sm" id="batch-organize-btn" ${!apiClient.isWritable() ? 'disabled' : ''}>规范命名预览</button>
    <button class="btn btn-sm" id="batch-thumb-btn" ${!apiClient.isWritable() ? 'disabled' : ''}>生成缩略图</button>
    <button class="btn btn-sm" id="batch-export-csv">导出 CSV</button>
    <button class="btn btn-sm" id="batch-clear-btn">取消全选</button>
  `;

  const ids = Array.from(state.selectedIds);
  const runBatch = async (patch, msg) => {
    try {
      await apiClient.batchUpdateMeta(ids, patch);
      notify(msg);
      await reloadAll();
    } catch (err) {
      notify(`批量更新失败: ${err.message}`);
    }
  };

  bar.querySelector('#batch-stage')?.addEventListener('change', (e) => {
    if (e.target.value) runBatch({ pipelineStage: e.target.value }, `已更新 ${ids.length} 项阶段`);
  });
  bar.querySelector('#batch-type')?.addEventListener('change', (e) => {
    if (e.target.value) runBatch({ assetType: e.target.value }, `已更新 ${ids.length} 项类型`);
  });
  bar.querySelector('#batch-col')?.addEventListener('change', (e) => {
    if (e.target.value) runBatch({ addCollections: [e.target.value] }, `已加入集合`);
  });
  bar.querySelector('#batch-tags-btn')?.addEventListener('click', () => {
    const raw = bar.querySelector('#batch-tags-input')?.value || '';
    const tags = raw.split(',').map((s) => s.trim()).filter(Boolean);
    if (!tags.length) return notify('请输入要添加的标签（逗号分隔）');
    runBatch({ addTags: tags }, `已为 ${ids.length} 项添加标签`);
  });
  bar.querySelector('#batch-organize-btn')?.addEventListener('click', async () => {
    const selectedItems = getAllCatalogItems().filter((it) => state.selectedIds.has(it.id));
    if (!selectedItems.length) return;
    const reqItems = selectedItems.map((it) => {
      const aType = it.meta?.assetType || it.assetType || 'hero_prop';
      const targetFilename =
        it.meta?.canonicalName ||
        it.namingAudit?.suggestedFilename ||
        suggestFilenameClient(it.name || it.id, aType);
      return { assetId: it.id, targetFilename, assetType: aType };
    });
    try {
      const res = await apiClient.previewOrganizeImpact(reqItems);
      openOrganizeImpactModal(el.organizeModal, res.impacts || [], {
        onConfirmApply: async (movableImpacts) => {
          const applyItems = (movableImpacts || [])
            .filter((imp) => imp.canApplyDiskMove)
            .map((imp) => ({
              assetId: imp.assetId,
              targetFilename: imp.targetFilename,
              assetType: imp.assetType,
            }));
          if (!applyItems.length) return;
          const applyRes = await apiClient.applyOrganize(applyItems);
          state.selectedIds.clear();
          notify(`已规范归档 ${applyRes.applied?.length || applyItems.length} 项资产`);
          await reloadAll();
        },
        onUseCanonicalAndInbox: async (lockedImpacts) => {
          const targets = lockedImpacts || [];
          for (const imp of targets) {
            await apiClient.saveMeta(imp.assetId, {
              canonicalName: imp.targetFilename,
              assetType: imp.assetType,
            });
            await apiClient.createTask({
              targetAssetId: imp.assetId,
              targetKind: 'asset_refactor',
              prompt: `请将 ${imp.assetId} 规范重命名为 ${imp.targetFilename} 并同步更新 Kotlin 引用。`,
            });
          }
          notify(`已为 ${targets.length} 项锁定资产写入 canonicalName 并派发迁移任务`);
          await reloadAll();
        },
      });
    } catch (err) {
      notify(`批量影响面预检失败: ${err.message}`);
    }
  });
  bar.querySelector('#batch-clear-btn')?.addEventListener('click', () => {
    state.selectedIds.clear();
    renderBatchBar();
    renderGallery();
  });
  bar.querySelector('#batch-export-csv')?.addEventListener('click', () => {
    const selectedItems = getAllCatalogItems().filter((it) => state.selectedIds.has(it.id));
    exportAuditReport(selectedItems, 'csv');
  });
  bar.querySelector('#batch-thumb-btn')?.addEventListener('click', async () => {
    const models = (state.catalog?.models || []).filter((m) => state.selectedIds.has(m.id));
    if (!models.length) return notify('请先选择至少一个 GLB 模型');
    await runThumbnailQueue(models);
  });
}

async function regenerateOneThumbnail(item) {
  if (!item?.webUrl) return;
  if (thumbRenderer.isRunning()) {
    notify('队列正在渲染中，请稍候或先取消当前队列');
    return;
  }
  await runThumbnailQueue([{ ...item, category: 'models' }], { silent: true, skipReload: true });
}

function collectAutoThumbCandidates() {
  return (state.catalog?.models || []).filter((m) => m.webUrl && !m.thumbnailUrl);
}

async function maybeStartAutoThumbQueue() {
  if (state.autoThumbStarted) return;
  const missing = collectAutoThumbCandidates();
  if (!missing.length) return;
  state.autoThumbStarted = true;
  await runThumbnailQueue(missing, { silent: true, skipReload: true, auto: true });
}

async function runThumbnailQueue(models, opts = {}) {
  const { silent = false, skipReload = false, auto = false } = opts;
  if (!models.length) return;

  if (thumbRenderer.isRunning()) {
    thumbRenderer.cancel();
    state.thumbProgress = '';
    updateThumbProgressUi();
    return;
  }

  const writable = apiClient.isWritable();

  await thumbRenderer.runQueue(models, {
    onProgress: (idx, total, item) => {
      state.thumbProgress = auto
        ? `后台补全缩略图 ${idx}/${total}: ${item.name}`
        : `正在渲染缩略图 ${idx}/${total}: ${item.name}`;
      updateThumbProgressUi();
    },
    onItemDone: async (item, dataUrl) => {
      if (writable) {
        const res = await apiClient.saveThumbnail(item.id, dataUrl);
        updateThumbInDom(item.id, res.thumbnailUrl || `./thumbnails/${item.stem || 'thumb'}.png`);
      } else {
        item.thumbnailUrl = dataUrl;
        updateThumbInDom(item.id, dataUrl);
      }
    },
    onError: (item, err) => {
      notify(`缩略图失败 (${item.name}): ${err.message}`);
    },
  });

  state.thumbProgress = '';
  updateThumbProgressUi();
  if (!silent) {
    notify(writable ? '3D 缩略图队列渲染完成' : '3D 缩略图已生成（静态模式仅本次会话可见）');
  }
  if (writable && !skipReload) {
    state.catalog = await apiClient.loadCatalog();
    renderRail();
  }
}

function countActiveFilters() {
  return [
    state.filterAssetType,
    state.filterStage,
    state.filterSource,
    state.filterNaming,
    state.filterXr,
    state.filterRating,
  ].filter((v) => v !== 'all').length;
}

function renderOrgToolbar(container) {
  const bar = document.createElement('div');
  bar.className = 'org-toolbar';

  const typeOpts = Object.entries(ASSET_TYPE_SPECS)
    .map(([k, v]) => `<option value="${k}" ${state.filterAssetType === k ? 'selected' : ''}>${v.short}</option>`)
    .join('');
  const stageOpts = PIPELINE_STAGES.map(
    (s) => `<option value="${s.id}" ${state.filterStage === s.id ? 'selected' : ''}>${s.label}</option>`
  ).join('');
  const srcOpts = SOURCE_PIPELINES.map(
    (s) => `<option value="${s.id}" ${state.filterSource === s.id ? 'selected' : ''}>${s.label}</option>`
  ).join('');

  const activeCount = countActiveFilters();
  const trayOpen = state.filtersOpen ?? activeCount > 0;

  bar.innerHTML = `
    <div class="org-toolbar-main">
      <div class="view-switcher">
        <button data-view="grid" class="${state.viewMode === 'grid' ? 'active' : ''}">网格</button>
        <button data-view="table" class="${state.viewMode === 'table' ? 'active' : ''}">列表</button>
        <button data-view="kanban" class="${state.viewMode === 'kanban' ? 'active' : ''}">阶段看板</button>
      </div>
      <select id="org-sort-by" class="org-select">
        <option value="name" ${state.sortBy === 'name' ? 'selected' : ''}>排序: 名称</option>
        <option value="completeness" ${state.sortBy === 'completeness' ? 'selected' : ''}>排序: 完整度</option>
        <option value="rating" ${state.sortBy === 'rating' ? 'selected' : ''}>排序: 评分</option>
        <option value="tris" ${state.sortBy === 'tris' ? 'selected' : ''}>排序: 三角面数</option>
        <option value="size" ${state.sortBy === 'size' ? 'selected' : ''}>排序: 文件体积</option>
      </select>
      <button class="btn btn-sm" id="org-filter-toggle" aria-expanded="${trayOpen ? 'true' : 'false'}">
        筛选${activeCount ? ` <span class="filter-count">${activeCount}</span>` : ''}
      </button>
      <div class="org-toolbar-actions">
        <button class="btn btn-sm ${state.batchMode ? 'active' : ''}" id="org-batch-toggle">批量编辑</button>
        <button class="btn btn-sm" id="org-gen-thumbs">
          ${state.thumbProgress ? escapeHtml(state.thumbProgress) + ' (点击取消)' : '补全缩略图'}
        </button>
        <button class="btn btn-sm" id="org-export-json">导出清单</button>
      </div>
    </div>
    <div class="org-filter-tray" id="org-filter-tray" ${trayOpen ? '' : 'hidden'}>
      <select id="org-filter-type" class="org-select"><option value="all" ${state.filterAssetType === 'all' ? 'selected' : ''}>资产类型</option>${typeOpts}</select>
      <select id="org-filter-stage" class="org-select"><option value="all" ${state.filterStage === 'all' ? 'selected' : ''}>制作阶段</option>${stageOpts}</select>
      <select id="org-filter-source" class="org-select"><option value="all" ${state.filterSource === 'all' ? 'selected' : ''}>制作管线</option>${srcOpts}</select>
      <select id="org-filter-naming" class="org-select">
        <option value="all" ${state.filterNaming === 'all' ? 'selected' : ''}>命名规范</option>
        <option value="pass" ${state.filterNaming === 'pass' ? 'selected' : ''}>规范</option>
        <option value="warn" ${state.filterNaming === 'warn' ? 'selected' : ''}>待修</option>
      </select>
      <select id="org-filter-xr" class="org-select">
        <option value="all" ${state.filterXr === 'all' ? 'selected' : ''}>性能预算</option>
        <option value="pass" ${state.filterXr === 'pass' ? 'selected' : ''}>合格</option>
        <option value="warn" ${state.filterXr === 'warn' ? 'selected' : ''}>告警</option>
        <option value="fail" ${state.filterXr === 'fail' ? 'selected' : ''}>超标</option>
      </select>
      <select id="org-filter-rating" class="org-select">
        <option value="all" ${state.filterRating === 'all' ? 'selected' : ''}>评分筛选</option>
        <option value="5" ${state.filterRating === '5' ? 'selected' : ''}>5 分精选</option>
        <option value="4" ${state.filterRating === '4' ? 'selected' : ''}>4 分及以上</option>
        <option value="3" ${state.filterRating === '3' ? 'selected' : ''}>3 分及以上</option>
      </select>
      <button class="btn btn-sm btn-ghost" id="org-filter-reset">重置筛选</button>
    </div>
  `;

  bar.querySelector('#org-filter-toggle')?.addEventListener('click', () => {
    state.filtersOpen = !trayOpen;
    renderGallery();
  });
  bar.querySelector('#org-filter-reset')?.addEventListener('click', () => {
    state.filterAssetType = 'all';
    state.filterStage = 'all';
    state.filterSource = 'all';
    state.filterNaming = 'all';
    state.filterXr = 'all';
    state.filterRating = 'all';
    state.filtersOpen = null;
    renderGallery();
  });
  bar.querySelector('#org-filter-type')?.addEventListener('change', (e) => {
    state.filterAssetType = e.target.value;
    renderGallery();
  });
  bar.querySelector('#org-filter-stage')?.addEventListener('change', (e) => {
    state.filterStage = e.target.value;
    renderGallery();
  });
  bar.querySelector('#org-filter-source')?.addEventListener('change', (e) => {
    state.filterSource = e.target.value;
    renderGallery();
  });
  bar.querySelector('#org-filter-naming')?.addEventListener('change', (e) => {
    state.filterNaming = e.target.value;
    renderGallery();
  });
  bar.querySelector('#org-filter-xr')?.addEventListener('change', (e) => {
    state.filterXr = e.target.value;
    renderGallery();
  });
  bar.querySelector('#org-filter-rating')?.addEventListener('change', (e) => {
    state.filterRating = e.target.value;
    renderGallery();
  });
  bar.querySelector('#org-sort-by')?.addEventListener('change', (e) => {
    state.sortBy = e.target.value;
    renderGallery();
  });
  bar.querySelectorAll('.view-switcher button').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.viewMode = btn.dataset.view;
      renderGallery();
    });
  });
  bar.querySelector('#org-batch-toggle')?.addEventListener('click', () => {
    state.batchMode = !state.batchMode;
    if (!state.batchMode) state.selectedIds.clear();
    renderBatchBar();
    renderGallery();
  });
  bar.querySelector('#org-gen-thumbs')?.addEventListener('click', () => {
    const models = (state.catalog?.models || []).filter((m) => !m.thumbnailUrl);
    runThumbnailQueue(models.length ? models : state.catalog?.models || []);
  });
  bar.querySelector('#org-export-json')?.addEventListener('click', () => {
    exportAuditReport(applyOrgFilters(getAllCatalogItems()), 'json');
  });

  container.appendChild(bar);
}

function renderTableView(container, items) {
  const wrap = document.createElement('div');
  wrap.className = 'gallery-table-wrap';
  const rows = items
    .map((it) => {
      const typeSpec = getTypeSpec(it.assetType);
      const stageSpec = getStageSpec(it.meta?.pipelineStage || 'inbox');
      const score = it.completeness?.score ?? 0;
      const namingOk = it.namingAudit?.status === 'pass';
      const thumbCell = buildCardThumbHtml(it, { showCheckbox: false, compact: true });
      return `
        <tr data-id="${escapeHtml(it.id)}">
          <td class="table-thumb-cell">${thumbCell}</td>
          <td><code>${escapeHtml(it.name || it.id)}</code></td>
          <td>${escapeHtml(it.meta?.displayName || '-')}</td>
          <td><span class="pill" style="color:${typeSpec.color}">${typeSpec.short}</span></td>
          <td><span class="pill" style="color:${stageSpec.color}">${stageSpec.label}</span></td>
          <td><span class="pill ${namingOk ? 'naming-badge-pass' : 'naming-badge-warn'}">${namingOk ? '规范' : '待修'}</span></td>
          <td>${score}%</td>
          <td>${it.meta?.rating ? `${Number(it.meta.rating)} 分` : '—'}</td>
        </tr>
      `;
    })
    .join('');
  wrap.innerHTML = `
    <table class="gallery-table">
      <thead>
        <tr><th>缩略图</th><th>文件名</th><th>展示名</th><th>类型</th><th>阶段</th><th>命名</th><th>完整度</th><th>评分</th></tr>
      </thead>
      <tbody>${rows || '<tr><td colspan="8" class="empty-state">无匹配资产</td></tr>'}</tbody>
    </table>
  `;
  wireCardThumbEvents(wrap);
  wrap.querySelectorAll('tbody tr[data-id]').forEach((tr) => {
    tr.addEventListener('click', () => {
      const target = items.find((x) => x.id === tr.dataset.id);
      if (target?.category === 'models') selectModel(target, true);
      else if (target?.category === 'bundles') selectBundle(target);
    });
  });
  container.appendChild(wrap);
}

function renderKanbanView(container, items) {
  const board = document.createElement('div');
  board.className = 'kanban-board';
  PIPELINE_STAGES.forEach((stage) => {
    const colItems = items.filter((it) => (it.meta?.pipelineStage || 'inbox') === stage.id);
    const col = document.createElement('div');
    col.className = 'kanban-col';
    col.innerHTML = `
      <div class="kanban-col-header">
        <span style="color:${stage.color}">${stage.label}</span>
        <span class="rail-count">${colItems.length}</span>
      </div>
    `;
    colItems.forEach((it) => {
      const card = document.createElement('div');
      card.className = 'kanban-card';
      card.innerHTML = `
        ${buildCardThumbHtml(it, { showCheckbox: false, compact: true })}
        <div class="kanban-card-title-inline">${escapeHtml(it.meta?.displayName || it.name || it.id)}</div>
        <div class="kanban-card-meta-inline">${escapeHtml(getTypeSpec(it.assetType).short)} · ${it.completeness?.score ?? 0}%</div>
      `;
      wireCardThumbEvents(card);
      card.addEventListener('click', () => {
        if (it.category === 'models') selectModel(it, true);
        else if (it.category === 'bundles') selectBundle(it);
      });
      col.appendChild(card);
    });
    board.appendChild(col);
  });
  container.appendChild(board);
}

function renderGallery() {
  if (!state.catalog) return;
  const cat = state.category;
  const container = el.galleryView;
  container.innerHTML = '';

  renderOrgToolbar(container);
  renderBatchBar();

  const hasOrgFilter =
    state.smartFolder ||
    state.filterAssetType !== 'all' ||
    state.filterStage !== 'all' ||
    state.filterSource !== 'all' ||
    state.filterNaming !== 'all' ||
    state.filterXr !== 'all' ||
    state.filterRating !== 'all' ||
    state.filterCollection !== 'all';

  if (state.viewMode === 'table') {
    const filtered = applyOrgFilters(getAllCatalogItems());
    renderTableView(container, filtered);
    return;
  }
  if (state.viewMode === 'kanban') {
    const filtered = applyOrgFilters(getAllCatalogItems());
    renderKanbanView(container, filtered);
    return;
  }
  if (hasOrgFilter) {
    const filtered = applyOrgFilters(getAllCatalogItems());
    const sec = document.createElement('section');
    sec.innerHTML = `<div class="section-header"><h2 class="section-title">筛选结果 (${filtered.length})</h2><button class="btn btn-sm" id="btn-reset-org-filters">重置筛选</button></div>`;
    const grid = document.createElement('div');
    grid.className = 'asset-grid';
    if (!filtered.length) {
      grid.innerHTML = `<div class="empty-state">当前筛选条件下无匹配资产</div>`;
    }
    filtered.forEach((it) => {
      const card = document.createElement('article');
      card.className = `asset-card ${state.activeModel?.id === it.id ? 'selected' : ''}`;
      const namingOk = it.namingAudit?.status === 'pass';
      const stageLabel = getStageSpec(it.meta?.pipelineStage || 'inbox').label;
      card.innerHTML = `
        ${buildCardThumbHtml(it)}
        ${cardBodyHtml({
          title: it.meta?.displayName || it.name || it.id,
          subtitle: it.repoPath || it.id,
          badge: `<span class="status-badge ${namingOk ? 'status-badge--pass' : 'status-badge--warn'}">${namingOk ? '规范' : '待规范'}</span>`,
          metric: `${getTypeSpec(it.assetType).short} · ${stageLabel} · ${it.completeness?.score ?? 0}%`,
          metricTitle: it.repoPath || it.id,
        })}
      `;
      wireCardThumbEvents(card);
      card.addEventListener('click', () => {
        if (it.category === 'models') selectModel(it, true);
        else if (it.category === 'bundles') selectBundle(it);
      });
      grid.appendChild(card);
    });
    sec.appendChild(grid);
    container.appendChild(sec);
    sec.querySelector('#btn-reset-org-filters')?.addEventListener('click', () => {
      state.smartFolder = null;
      state.filterAssetType = 'all';
      state.filterStage = 'all';
      state.filterSource = 'all';
      state.filterNaming = 'all';
      state.filterXr = 'all';
      state.filterRating = 'all';
      state.filterCollection = 'all';
      state.filtersOpen = null;
      renderRail();
      renderGallery();
    });
    return;
  }

  const showSection = (id) => cat === 'all' || cat === id;

  // 1. XR Bundles
  if (showSection('bundles')) {
    const bundles = (state.catalog.bundles || []).filter((b) =>
      matchesQuery(`${b.bundleDir} ${b.bundleId} ${b.manifest?.title} ${b.referencedModel}`)
    );
    if (bundles.length || cat === 'bundles') {
      const sec = document.createElement('section');
      sec.innerHTML = `<div class="section-header"><h2 class="section-title">XR 资产包 (${bundles.length})</h2></div>`;
      const grid = document.createElement('div');
      grid.className = 'asset-grid';
      if (!bundles.length) {
        grid.innerHTML = `<div class="empty-state">未匹配到 XR 资产包</div>`;
      }
      bundles.forEach((b) => {
        const card = document.createElement('article');
        card.className = `asset-card ${state.activeBundle?.id === b.id ? 'selected' : ''}`;
        const m = b.manifest || {};
        const behCount = (m.behaviors || []).length;
        const bundleItem = { ...b, assetType: b.assetType || 'bundle', category: 'bundles', name: m.title || b.bundleDir };
        const accessLabel = m.accessLevel || 'FREE';
        card.innerHTML = `
          ${buildCardThumbHtml(bundleItem, { showCheckbox: false })}
          ${cardBodyHtml({
            title: m.title || b.bundleDir,
            subtitle: m.subtitle || b.repoPath,
            badge: `<span class="status-badge ${m.accessLevel === 'LOCKED_PRO' ? 'status-badge--warn' : 'status-badge--pass'}">${escapeHtml(accessLabel)}</span>`,
            metric: `${m.style || 'BUNDLE'} · ${behCount} 个组件`,
            metricTitle: b.referencedModel ? `${m.style || 'BUNDLE'} · ${behCount} 个组件 · ${b.referencedModel}` : '',
            action: `<button class="btn btn-sm" data-bundle-import>新建场景</button><button class="btn btn-sm btn-primary" data-bundle-place>放入场景</button>`,
          })}
        `;
        wireCardThumbEvents(card);
        card.querySelector('[data-bundle-place]')?.addEventListener('click', async (e) => {
          e.stopPropagation();
          await placeBundleInEnvironment(b);
        });
        card.querySelector('[data-bundle-import]')?.addEventListener('click', async (e) => {
          e.stopPropagation();
          await importBundleAsScene(b);
        });
        card.addEventListener('click', () => selectBundle(b));
        grid.appendChild(card);
      });
      sec.appendChild(grid);
      container.appendChild(sec);
    }
  }

  // 2. GLB Models & Modular Kit
  if (showSection('models') || showSection('modular_kit')) {
    const models = (state.catalog.models || []).filter((m) => {
      if (cat === 'modular_kit' && m.bucket !== 'modular_kit') return false;
      const metaText = `${m.meta?.displayName || ''} ${m.meta?.description || ''} ${(m.meta?.styleTags || []).join(' ')}`;
      return matchesQuery(`${m.id} ${m.name} ${metaText} ${(m.inferredScripts || []).join(' ')}`);
    });
    if (models.length || cat === 'models' || cat === 'modular_kit') {
      const sec = document.createElement('section');
      sec.style.marginTop = '20px';
      sec.innerHTML = `<div class="section-header"><h2 class="section-title">3D 模型 (${models.length})</h2></div>`;
      const grid = document.createElement('div');
      grid.className = 'asset-grid';
      if (!models.length) {
        grid.innerHTML = `<div class="empty-state">${cat === 'modular_kit' ? '当前工作区暂无模块件 (.glb)' : '未匹配到 3D 模型'}</div>`;
      }
      models.forEach((m) => {
        const ins = m.inspect || {};
        const comp = evaluateXrCompliance({
          fileSizeBytes: ins.fileSizeBytes || 0,
          trianglesCount: ins.trianglesCount || 0,
          hasWebP: !!ins.hasWebP,
          hasUnlit: !!ins.hasUnlit,
          hasDoubleSided: !!ins.hasDoubleSided,
          boundsMin: ins.boundsMin || [0, 0, 0],
          boundsMax: ins.boundsMax || [0, 0, 0],
          sizeMeters: ins.sizeMeters || [0, 0, 0],
          isModularKit: m.bucket === 'modular_kit',
        });
        const badgeInfo = summarizeComplianceBadge(comp);
        const card = document.createElement('article');
        card.className = `asset-card ${state.activeModel?.id === m.id ? 'selected' : ''}`;
        const dims = ins.sizeMeters ? ins.sizeMeters.map((v) => Number(v).toFixed(2)).join('×') + 'm' : '待检视';
        const modelItem = { ...m, assetType: m.assetType || 'hero_prop', category: 'models' };
        const sizeText = ins.fileSizeMB != null ? `${Number(ins.fileSizeMB).toFixed(2)} MB` : '— MB';
        const trisText = formatTrisShort(ins.trianglesCount);
        const metricParts = [sizeText, trisText, dims];
        if (ins.hasUnlit) metricParts.push('Unlit');
        card.innerHTML = `
          ${buildCardThumbHtml(modelItem, { showCheckbox: false })}
          ${cardBodyHtml({
            title: m.meta?.displayName || m.name,
            subtitle: m.meta?.description || m.repoPath,
            badge: `<span class="status-badge ${badgeInfo.cls}">${escapeHtml(badgeInfo.text)}</span>`,
            metric: metricParts.join(' · '),
            metricTitle: `${m.repoPath || m.name} · ${m.location === 'in_app' ? '已接入 App' : '仅在预览库'}`,
            action: `<button class="btn btn-sm btn-ghost" data-send-scene title="放入场景编辑器">放入场景</button>`,
          })}
        `;
        wireCardThumbEvents(card);
        card.querySelector('[data-send-scene]').addEventListener('click', async (e) => {
          e.stopPropagation();
          setCenterMode('scene');
          await addModelToScene(m.id, true);
        });
        card.addEventListener('click', () => selectModel(m, true));
        grid.appendChild(card);
      });
      sec.appendChild(grid);
      container.appendChild(sec);
    }
  }

  // 3. WebGL Prototypes
  if (showSection('prototypes')) {
    const protos = (state.catalog.prototypes || []).filter((p) =>
      matchesQuery(`${p.name} ${p.title} ${p.repoPath}`)
    );
    if (protos.length || cat === 'prototypes') {
      const sec = document.createElement('section');
      sec.style.marginTop = '20px';
      sec.innerHTML = `<div class="section-header"><h2 class="section-title">WebGL 原型 (${protos.length})</h2></div>`;
      const grid = document.createElement('div');
      grid.className = 'asset-grid';
      protos.forEach((p) => {
        const card = document.createElement('article');
        card.className = 'asset-card';
        const protoItem = { ...p, assetType: p.assetType || 'fx_shader', category: 'prototypes', name: p.name || p.title };
        card.innerHTML = `
          ${buildCardThumbHtml(protoItem, { showCheckbox: false })}
          ${cardBodyHtml({
            title: p.title,
            subtitle: p.name || p.repoPath,
            badge: `<span class="status-badge status-badge--info">${p.isLegacyViewer ? '独立视口' : 'WebGL 原型'}</span>`,
            metric: p.repoPath || p.name,
            action: `<button class="btn btn-sm" data-embed>预览</button><a class="btn btn-sm btn-primary" href="${escapeHtml(p.webUrl)}" target="_blank" rel="noopener">新窗口</a>`,
          })}
        `;
        wireCardThumbEvents(card);
        card.querySelector('[data-embed]').addEventListener('click', (e) => {
          e.stopPropagation();
          el.stageTitle.textContent = p.title;
          el.stageExternal.href = p.webUrl;
          el.stageFrame.src = p.webUrl;
          el.stageModal.classList.add('open');
        });
        grid.appendChild(card);
      });
      sec.appendChild(grid);
      container.appendChild(sec);
    }
  }

  // 4. Python Generators
  if (showSection('generators')) {
    const gens = (state.catalog.generators || []).filter((g) =>
      matchesQuery(`${g.name} ${g.path} ${g.summary} ${(g.outputGlbs || []).join(' ')}`)
    );
    if (gens.length || cat === 'generators') {
      const sec = document.createElement('section');
      sec.style.marginTop = '20px';
      sec.innerHTML = `<div class="section-header"><h2 class="section-title">程序化脚本 (${gens.length})</h2></div>`;
      const grid = document.createElement('div');
      grid.className = 'asset-grid';
      if (!gens.length) {
        grid.innerHTML = `<div class="empty-state">当前目录暂无 tools/gen_*.py 生成脚本（已启用动态发现，新增脚本后将自动收录）</div>`;
      }
      gens.forEach((g) => {
        const card = document.createElement('article');
        card.className = 'asset-card';
        const genItem = { ...g, assetType: g.assetType || 'generator', category: 'generators', name: g.name };
        const outputs = (g.outputGlbs || []).join(', ');
        card.innerHTML = `
          ${buildCardThumbHtml(genItem, { showCheckbox: false })}
          ${cardBodyHtml({
            title: g.name,
            subtitle: g.summary || g.path,
            badge: `<span class="status-badge status-badge--info">脚本</span>`,
            metric: outputs || g.path,
            metricTitle: outputs ? `${g.path} → ${outputs}` : g.path,
          })}
        `;
        wireCardThumbEvents(card);
        grid.appendChild(card);
      });
      sec.appendChild(grid);
      container.appendChild(sec);
    }
  }

  // 5. Concepts & Screenshots
  if (showSection('concepts')) {
    const concepts = (state.catalog.concepts || []).filter((c) => matchesQuery(`${c.name} ${c.repoPath}`));
    const shots = (state.catalog.screenshots || []).filter((s) => matchesQuery(`${s.name} ${s.repoPath}`));
    const sec = document.createElement('section');
    sec.style.marginTop = '20px';
    sec.innerHTML = `<div class="section-header"><h2 class="section-title">参考图 (${concepts.length}) &amp; 实拍截图 (${shots.length})</h2></div>`;
    const grid = document.createElement('div');
    grid.className = 'asset-grid';

    concepts.filter((c) => c.kind === 'image').forEach((c) => {
      const card = document.createElement('article');
      card.className = 'asset-card';
      const conceptItem = { ...c, assetType: c.assetType || 'concept', category: 'concepts', thumbnailUrl: c.thumbnailUrl || c.webUrl };
      card.innerHTML = `
        ${buildCardThumbHtml(conceptItem, { showCheckbox: false })}
        ${cardBodyHtml({
          title: c.name,
          subtitle: c.repoPath || c.name,
          badge: `<span class="status-badge status-badge--warn">参考图</span>`,
        })}
      `;
      wireCardThumbEvents(card);
      card.addEventListener('click', () => openLightbox(c.name, c.webUrl));
      grid.appendChild(card);
    });

    shots.forEach((s) => {
      const card = document.createElement('article');
      card.className = 'asset-card';
      const shotItem = { ...s, assetType: s.assetType || 'screenshot', category: 'screenshots', thumbnailUrl: s.thumbnailUrl || s.webUrl };
      card.innerHTML = `
        ${buildCardThumbHtml(shotItem, { showCheckbox: false })}
        ${cardBodyHtml({
          title: s.name,
          subtitle: s.repoPath || s.name,
          badge: `<span class="status-badge status-badge--info">实拍图</span>`,
        })}
      `;
      wireCardThumbEvents(card);
      card.addEventListener('click', () => openLightbox(s.name, s.webUrl));
      grid.appendChild(card);
    });

    sec.appendChild(grid);
    container.appendChild(sec);
  }
}

function openLightbox(title, src) {
  el.lightboxTitle.textContent = title;
  el.lightboxImg.src = src;
  el.lightboxModal.classList.add('open');
}

function readableNodeName(node, index) {
  const raw = String(node?.name ?? '').trim();
  if (raw) return raw;
  return node?.isMesh ? `mesh_${index}` : '(unnamed node)';
}

function renderNodeTree() {
  const q = state.nodeSearch.trim().toLowerCase();
  const all = state.treeNodes || [];
  const nodes = all
    .map((n, i) => ({ node: n, label: readableNodeName(n, i) }))
    .filter(({ label }) => !q || label.toLowerCase().includes(q));
  el.nodeTreeList.innerHTML = '';
  if (!nodes.length) {
    el.nodeTreeList.innerHTML = `<div class="card-sub">暂无节点</div>`;
    return;
  }
  nodes.slice(0, 150).forEach(({ node: n, label }) => {
    const btn = document.createElement('button');
    btn.className = `node-item ${n.isMesh ? 'is-mesh' : ''} ${viewer?.selectedNodeUuid === n.uuid ? 'active' : ''}`;
    btn.style.paddingLeft = `${6 + Math.min(n.depth || 0, 6) * 10}px`;
    btn.title = label;
    const nameEl = document.createElement('span');
    nameEl.className = 'node-name';
    nameEl.textContent = label;
    btn.appendChild(nameEl);
    if (n.tris) {
      const trisEl = document.createElement('span');
      trisEl.className = 'node-tris';
      trisEl.textContent = String(n.tris);
      btn.appendChild(trisEl);
    }
    btn.addEventListener('click', () => {
      viewer?.selectNode(viewer?.selectedNodeUuid === n.uuid ? null : n.uuid);
    });
    el.nodeTreeList.appendChild(btn);
  });
}

function renderDrawerTabs() {
  const pendingCount = state.inboxTasks.length
    ? state.inboxTasks.filter((t) => t.status === 'pending').length
    : (state.catalog?.counts?.inboxPending || 0);
  document.querySelectorAll('[data-drawer-tab]').forEach((b) => {
    const tabId = b.dataset.drawerTab;
    b.classList.toggle('active', tabId === state.drawerTab);
    if (tabId === 'agent') {
      const baseLabel = 'AI 派单';
      b.innerHTML = pendingCount > 0
        ? `${baseLabel}<span class="drawer-tab-badge" title="${pendingCount} 个待处理任务">${pendingCount}</span>`
        : baseLabel;
    }
  });
}

function renderDrawer() {
  const body = el.drawerBody;
  if (state.drawerTab === 'xr') {
    if (!state.xrDraft) {
      body.innerHTML = `<div class="empty-state">请先从资产库选择任意 3D 模型或 XR 资产包。</div>`;
      return;
    }
    renderXrManifestPanel(body, {
      draft: state.xrDraft,
      activeModel: state.activeModel,
      compliance: state.compliance,
      apiClient,
      codeTab: state.xrCodeTab,
      notify,
      onDraftChange: (opts) => {
        if (opts?.quiet) {
          const pre = body.querySelector('#xr-code-preview');
          if (pre) {
            import('./xr-manifest-panel.js').then((mod) => {
              pre.textContent = state.xrCodeTab === 'kotlin'
                ? mod.buildKotlinPropSpec(state.xrDraft)
                : JSON.stringify(mod.buildManifestJson(state.xrDraft), null, 2);
            });
          }
        } else {
          renderDrawer();
        }
      },
      onCodeTabChange: (tab) => {
        state.xrCodeTab = tab;
        renderDrawer();
      },
      onApplyBounds: () => {
        if (!state.compliance?.recommendedBounds || !state.xrDraft) return;
        const r = state.compliance.recommendedBounds;
        state.xrDraft.params['xr.model.glb'].boundsX = r.boundsX;
        state.xrDraft.params['xr.model.glb'].boundsY = r.boundsY;
        state.xrDraft.params['xr.model.glb'].boundsZ = r.boundsZ;
        notify(`已填入推荐包围盒 ${r.boundsX} × ${r.boundsY} × ${r.boundsZ} m`);
        renderDrawer();
      },
      onSyncBundle: async (bundleDir, manifest) => {
        if (!window.confirm(`确认写入 app/src/main/assets/artifacts/${bundleDir}/manifest.json 吗？`)) return;
        try {
          const res = await apiClient.saveManifest(bundleDir, manifest);
          notify(res.warnings?.length ? `已写入 ${res.path}（含提醒）` : `已写入 ${res.path}`);
          await reloadAll();
        } catch (err) {
          notify(`写入失败: ${err.message}`);
        }
      },
      onPromoteModel: async (modelItem) => {
        if (!window.confirm(`确认复制 ${modelItem.repoPath} 到 app/src/main/assets/models/${modelItem.name} 吗？`)) return;
        try {
          const res = await apiClient.promoteModel(modelItem.repoPath, modelItem.name);
          notify(`已同步至 ${res.path}`);
          await reloadAll();
        } catch (err) {
          notify(`同步失败: ${err.message}`);
        }
      },
    });
    return;
  }

  if (state.drawerTab === 'pico') {
    if (!emulatorPanel) {
      emulatorPanel = createEmulatorPanel({
        apiClient,
        getActiveBundle: () => state.activeBundle,
        onCapture: (res) => { handleEmuCaptureResult(res); },
        onNotify: (msg) => notify(msg),
      });
    }
    emulatorPanel.syncReadonly();
    body.innerHTML = '';
    body.appendChild(emulatorPanel.element);
    return;
  }

  if (state.drawerTab === 'agent') {
    renderAgentBridgePanel(body, {
      apiClient,
      activeModel: state.activeModel,
      activeBundle: state.activeBundle,
      selection: state.selection,
      snapshotPath: state.snapshotPath,
      inboxTasks: state.inboxTasks,
      templateId: state.agentTemplateId,
      userNotes: state.agentNotes,
      inboxFilter: state.inboxFilter,
      draftManifest: state.xrDraft,
      notify,
      onTemplateChange: (tpl) => {
        state.agentTemplateId = tpl;
        renderDrawer();
      },
      onNotesChange: (val) => {
        state.agentNotes = val;
        const pre = body.querySelector('#agent-prompt-preview');
        if (pre) {
          import('./agent-bridge.js').then((mod) => {
            pre.textContent = mod.composeAgentPrompt({
              templateId: state.agentTemplateId,
              activeModel: state.activeModel,
              activeBundle: state.activeBundle,
              selection: state.selection,
              snapshotPath: state.snapshotPath,
              userNotes: state.agentNotes,
              draftManifest: state.xrDraft,
            });
          });
        }
      },
      onCaptureSnapshot: async () => {
        try {
          const v = ensureViewer();
          const dataUrl = v.capturePngDataUrl();
          const res = await apiClient.saveSnapshot(state.activeModel?.stem || 'viewport', dataUrl);
          state.snapshotPath = res.path;
          notify(`快照已保存: ${res.path}`);
          renderDrawer();
        } catch (err) {
          notify(`快照保存失败: ${err.message}`);
        }
      },
      onCreateTask: async (payload) => {
        try {
          const res = await apiClient.createTask(payload);
          notify(`已创建 Agent 任务 ${res.task.id}`);
          await reloadInbox();
          renderDrawer();
        } catch (err) {
          notify(`创建任务失败: ${err.message}`);
        }
      },
      onUpdateTask: async (taskId, patch) => {
        try {
          await apiClient.updateTask(taskId, patch);
          await reloadInbox();
          renderDrawer();
        } catch (err) {
          notify(`更新任务失败: ${err.message}`);
        }
      },
      onFilterChange: (f) => {
        state.inboxFilter = f;
        renderDrawer();
      },
      onReloadTaskAsset: (assetId) => {
        const m = (state.catalog?.models || []).find((x) => x.id === assetId);
        if (m) selectModel(m, true);
      },
    });
    return;
  }

  if (state.drawerTab === 'scene') {
    const activeScene = getActiveScene();
    const selectedItem = activeScene?.items?.find((it) => it.uid === state.sceneSelectedUid) || null;
    const rec = state.sceneSelectedUid ? sceneBuilder?.instanceObjects?.get(state.sceneSelectedUid) : null;
    const rawSizeMeters = rec?.rawSize || (selectedItem?.kind === 'model'
      ? state.catalog?.models?.find((m) => m.id === selectedItem.assetId)?.inspect?.sizeMeters
      : null);
    renderScenePanel(body, {
      scenesDoc: state.scenesDoc,
      activeScene,
      models: state.catalog?.models || [],
      bundles: state.catalog?.bundles || [],
      selectedUid: state.sceneSelectedUid,
      selectedItem,
      rawSizeMeters,
      pendingPlacement: state.scenePendingPlacement,
      exportingGlb: state.exportingGlb,
      apiClient,
      onSelectScene: async (sceneId) => {
        if (!state.scenesDoc) return;
        state.scenesDoc.activeSceneId = sceneId;
        state.sceneSelectedUid = null;
        if (state.centerMode !== 'scene') setCenterMode('scene');
        await loadActiveSceneIntoEngine();
        renderSceneOverlay();
        renderDrawer();
      },
      onNewScene: async () => {
        const id = `scene_${Date.now()}`;
        const sc = {
          id,
          name: `新建大环境 ${(state.scenesDoc?.scenes?.length || 0) + 1}`,
          sceneType: 'fullspace_scene',
          picoTarget: {
            bundleId: `studio_${id}`,
            title: `新建大环境 ${(state.scenesDoc?.scenes?.length || 0) + 1}`,
            subtitle: 'Studio 全空间大场景',
            volumeMode: 'standalone',
            stageStyle: 'mixed',
            spawnPoint: [0, 0, 3.2],
            spawnYawDeg: 0,
            autoOrbit: true,
          },
          environment: {
            preset: 'gallery',
            floorSize: 12,
            showGrid: true,
            showFloor: true,
            roomGuide: 'room_8m',
            ambientIntensity: 0.95,
            keyIntensity: 2.2,
            fogDensity: 0.012,
          },
          items: [],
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
        state.scenesDoc.scenes.push(sc);
        state.scenesDoc.activeSceneId = id;
        state.sceneSelectedUid = null;
        await loadActiveSceneIntoEngine();
        renderSceneOverlay();
        renderDrawer();
        notify('已新建空白大环境');
      },
      onDuplicateScene: async () => {
        const cur = getActiveScene();
        if (!cur) return;
        const copy = JSON.parse(JSON.stringify(cur));
        copy.id = `scene_${Date.now()}`;
        copy.name = `${cur.name} 副本`;
        state.scenesDoc.scenes.push(copy);
        state.scenesDoc.activeSceneId = copy.id;
        await loadActiveSceneIntoEngine();
        renderSceneOverlay();
        renderDrawer();
        notify('已复制当前大环境');
      },
      onRenameScene: (newName) => {
        const cur = getActiveScene();
        if (!cur) return;
        cur.name = newName;
        renderDrawer();
        notify(`环境已重命名为「${newName}」`);
      },
      onDeleteScene: async () => {
        if (!state.scenesDoc || state.scenesDoc.scenes.length <= 1) return;
        const cur = getActiveScene();
        if (!cur || !window.confirm(`确定删除环境「${cur.name}」吗？`)) return;
        state.scenesDoc.scenes = state.scenesDoc.scenes.filter((s) => s.id !== cur.id);
        state.scenesDoc.activeSceneId = state.scenesDoc.scenes[0].id;
        state.sceneSelectedUid = null;
        await loadActiveSceneIntoEngine();
        renderSceneOverlay();
        renderDrawer();
        notify('已删除环境');
      },
      onSaveScenes: () => saveScenesToServer(),
      compilePreview: state.sceneCompilePreview,
      hotPushStatus: state.sceneHotPushStatus,
      onPicoTargetPatch: (patch) => {
        const cur = getActiveScene();
        if (!cur) return;
        if (patch.sceneType) cur.sceneType = patch.sceneType;
        if (patch.picoTarget) cur.picoTarget = { ...(cur.picoTarget || {}), ...patch.picoTarget };
        loadActiveSceneIntoEngine();
        renderDrawer();
      },
      onCompileScene: async () => {
        const cur = getActiveScene();
        if (!cur) return;
        try {
          await saveScenesToServer();
          const res = await apiClient.sceneCompile(cur.id);
          state.sceneCompilePreview = res;
          notify(`Manifest 已生成：${res.manifest?.behaviors?.length || 0} 个组件`);
          renderDrawer();
        } catch (err) {
          notify(`编译失败：${err.message}`, true);
        }
      },
      onPublishScene: async () => {
        const cur = getActiveScene();
        if (!cur) return;
        try {
          await saveScenesToServer();
          const res = await apiClient.scenePublish(cur.id);
          state.sceneHotPushStatus = `已发布至 ${res.path}`;
          notify('App 场景包已发布');
          state.catalog = await apiClient.loadCatalog();
          renderDrawer();
        } catch (err) {
          notify(`发布失败：${err.message}`, true);
        }
      },
      onExportGlb: async () => {
        if (state.exportingGlb) return;
        state.exportingGlb = true;
        state.sceneHotPushStatus = 'Three.js 导出 GLB 中…';
        renderDrawer();
        try {
          const res = await apiClient.exportGlb();
          const names = (res.files || []).map((f) => `${f.name} (${f.sizeKb} KB)`).join(', ');
          state.sceneHotPushStatus = `导出完成: ${names || '0 files'}`;
          notify('GLB 导出完成', false);
          try {
            state.catalog = await apiClient.loadCatalog();
            renderRail();
            renderGallery();
          } catch (_) {
            // 导出成功后即使目录刷新暂时失败，也保留导出完成状态
          }
        } catch (err) {
          state.sceneHotPushStatus = `导出失败: ${err.message}`;
          notify(`GLB 导出失败: ${err.message}`, true);
        } finally {
          state.exportingGlb = false;
          renderDrawer();
        }
      },
      onHotPushScene: async () => {
        const cur = getActiveScene();
        if (!cur) return;
        const device = emulatorPanel?.getDevice?.() || EMU_DEVICE_DEFAULT;
        try {
          await saveScenesToServer();
          state.sceneHotPushStatus = '热推中…';
          renderDrawer();
          const res = await apiClient.sceneHotPush(cur.id, { device, autoCapture: true });
          const line = res.hotPush?.reloadLogLine || res.hotPush?.error || '';
          state.sceneHotPushStatus = res.ok ? `LIVE_RELOAD_OK ${line}` : `失败：${line}`;
          if (res.ok && res.hotPush?.capture) {
            handleEmuCaptureResult(res.hotPush.capture);
          }
          notify(res.ok ? '热推成功' : '热推失败', !res.ok);
          renderDrawer();
        } catch (err) {
          state.sceneHotPushStatus = `失败：${err.message}`;
          notify(`热推失败：${err.message}`, true);
          renderDrawer();
        }
      },
      onExportJson: () => exportActiveSceneJson(),
      onImportJson: (file) => importSceneJson(file),
      onPlaceBundleInEnvironment: (bundle) => placeBundleInEnvironment(bundle),
      onAddModel: (assetId, autoFit) => addModelToScene(assetId, autoFit),
      onBeginPlaceModel: (assetId, autoFit) => {
        const m = (state.catalog?.models || []).find((x) => x.id === assetId);
        const spec = {
          kind: 'model',
          assetId,
          autoFit,
          label: m?.meta?.displayName || m?.stem || assetId,
        };
        state.scenePendingPlacement = spec;
        ensureSceneBuilder().beginPlacement(spec);
        if (state.centerMode !== 'scene') setCenterMode('scene');
        renderDrawer();
      },
      onAddPrimitive: (ptype) => addPrimitiveToScene(ptype),
      onBeginPlacePrimitive: (ptype) => {
        const spec = {
          kind: 'primitive',
          primitiveType: ptype,
          label: PRIMITIVE_SPECS[ptype]?.label?.split(' ')[0] || ptype,
        };
        state.scenePendingPlacement = spec;
        ensureSceneBuilder().beginPlacement(spec);
        if (state.centerMode !== 'scene') setCenterMode('scene');
        renderDrawer();
      },
      onCancelPlacement: () => {
        state.scenePendingPlacement = null;
        sceneBuilder?.cancelPlacement();
        renderDrawer();
      },
      onUpdateSelected: (uid, patch) => updateSceneItem(uid, patch),
      onSnapSelected: (uid) => {
        const sb = ensureSceneBuilder();
        sb.selectInstance(uid);
        const updated = sb.snapSelectedToSupport();
        if (updated) {
          syncEngineItemBack(uid, updated);
          renderDrawer();
          notify(`已贴合表面 y=${updated.position[1]}m`);
        }
      },
      onFitSelectedToTabletop: (uid) => fitSelectedToTabletop(uid),
      onDuplicateSelected: (uid) => duplicateSceneItem(uid),
      onDeleteSelected: (uid) => deleteSceneItem(uid),
      onFocusSelected: (uid) => ensureSceneBuilder().focusInstance(uid),
      onEnvChange: (patch, quiet = false) => {
        const sc = getActiveScene();
        if (!sc) return;
        sc.environment = { ...sc.environment, ...patch };
        ensureSceneBuilder().applyEnvironmentConfig(sc.environment);
        if (!quiet) renderDrawer();
      },
      onCaptureViewpoint: (name) => {
        const sc = getActiveScene();
        if (!sc) return;
        const sb = ensureSceneBuilder();
        const vp = sb.captureCurrentViewpoint(name || `${sb.cameraMode === 'fps' ? '第一人称' : '全局'}视角 ${(sc.viewpoints?.length || 0) + 1}`);
        sc.viewpoints = sc.viewpoints || [];
        sc.viewpoints.push(vp);
        renderSceneOverlay();
        renderDrawer();
        notify(`已记录视角书签「${vp.name}」`);
      },
      onFlyToViewpoint: (vpId) => {
        const sc = getActiveScene();
        const vp = sc?.viewpoints?.find((v) => v.id === vpId);
        if (vp) {
          if (state.centerMode !== 'scene') setCenterMode('scene');
          ensureSceneBuilder().flyToViewpoint(vp);
        }
      },
      onUpdateViewpoint: (vpId) => {
        const sc = getActiveScene();
        const idx = sc?.viewpoints?.findIndex((v) => v.id === vpId);
        if (idx === undefined || idx < 0) return;
        const old = sc.viewpoints[idx];
        const fresh = ensureSceneBuilder().captureCurrentViewpoint(old.name);
        fresh.id = old.id;
        sc.viewpoints[idx] = fresh;
        renderSceneOverlay();
        renderDrawer();
        notify(`已更新视角书签「${fresh.name}」`);
      },
      onDeleteViewpoint: (vpId) => {
        const sc = getActiveScene();
        if (!sc) return;
        sc.viewpoints = (sc.viewpoints || []).filter((v) => v.id !== vpId);
        renderSceneOverlay();
        renderDrawer();
      },
    });
    return;
  }

  // Default tab: 'inspect' (Header + Compliance + Metadata Editor)
  if (!state.activeModel) {
    body.innerHTML = `<div class="empty-state">点击任意 <code>.glb</code> 模型或 XR 资产包，即可查看属性、XR 规范检查与网格层级。</div>`;
    return;
  }

  const m = state.activeModel;
  const meta = m.meta || {};
  const comp = state.compliance;
  const badgeInfo = summarizeComplianceBadge(comp);

  body.innerHTML = '';

  // 1. Selected Asset Header Card
  const headerCard = document.createElement('div');
  headerCard.className = 'panel-card asset-header-card';
  headerCard.innerHTML = `
    <div class="asset-header-top">
      <div class="panel-card-title">
        <h3 class="asset-header-name" title="${escapeHtml(meta.displayName || m.name)}">${escapeHtml(meta.displayName || m.name)}</h3>
        <span class="status-badge ${badgeInfo.cls}">${escapeHtml(badgeInfo.text)}</span>
      </div>
      <div class="asset-header-path">${escapeHtml(m.repoPath || m.id)}</div>
    </div>
    <div class="quick-action-row">
      ${state.centerMode === 'gallery' ? `<button id="insp-open-viewer" class="btn btn-sm btn-primary">在 3D 视口查看</button>` : ''}
      <button id="insp-place-scene" class="btn btn-sm ${state.centerMode === 'gallery' ? '' : 'btn-primary'}" ${m.location === 'local_blob' ? 'disabled' : ''}>放入场景</button>
      <button id="insp-send-agent" class="btn btn-sm">AI 派单</button>
    </div>
  `;
  headerCard.querySelector('#insp-open-viewer')?.addEventListener('click', () => {
    selectModel(m, true);
  });
  headerCard.querySelector('#insp-place-scene')?.addEventListener('click', async () => {
    setCenterMode('scene');
    await addModelToScene(m.id, true);
  });
  headerCard.querySelector('#insp-send-agent')?.addEventListener('click', () => {
    state.drawerTab = 'agent';
    renderDrawerTabs();
    renderDrawer();
  });
  body.appendChild(headerCard);

  // 2. XR Compliance Card
  const compCard = document.createElement('div');
  compCard.className = 'panel-card';
  const insp = m.inspect || {};
  const sizeMetric = insp.fileSizeMB != null ? `${Number(insp.fileSizeMB).toFixed(2)} MB` : '—';
  const trisMetric = formatTrisShort(state.liveStats?.trianglesCount || insp.trianglesCount);
  const boundsMetric = insp.sizeMeters && insp.sizeMeters.length
    ? `${insp.sizeMeters.map((v) => Number(v).toFixed(2)).join('×')} m`
    : '—';
  const stageMetric = getStageSpec(meta.pipelineStage || 'inbox').label;
  const passCount = comp.checks.filter((c) => c.status === 'pass').length;
  compCard.innerHTML = `
    <div class="panel-card-title">
      <span>XR 规范检查</span>
      <span class="mono-line">${passCount}/${comp.checks.length} 项通过</span>
    </div>
    <div class="metric-strip">
      <div class="metric-cell"><span class="metric-label">体积</span><span class="metric-value">${escapeHtml(sizeMetric)}</span></div>
      <div class="metric-cell"><span class="metric-label">三角面</span><span class="metric-value">${escapeHtml(trisMetric)}</span></div>
      <div class="metric-cell"><span class="metric-label">尺寸 (m)</span><span class="metric-value">${escapeHtml(boundsMetric)}</span></div>
      <div class="metric-cell"><span class="metric-label">阶段</span><span class="metric-value">${escapeHtml(stageMetric)}</span></div>
    </div>
    <div>
      ${comp.checks.map((c) => `
        <div class="audit-row">
          <div>
            <div class="audit-row-label">${escapeHtml(c.label)}</div>
            <div class="card-sub">${escapeHtml(c.detail)}</div>
          </div>
          <span class="status-badge ${c.status === 'pass' ? 'status-badge--pass' : c.status === 'warn' ? 'status-badge--warn' : 'status-badge--fail'}">${escapeHtml(c.value)}</span>
        </div>
      `).join('')}
    </div>
  `;
  body.appendChild(compCard);

  // 3. Asset Properties (4 core fields + collapsible archive/collection/rename section)
  const metaCard = document.createElement('div');
  metaCard.className = 'panel-card';
  metaCard.innerHTML = `
    <div class="panel-card-title">
      <span>资产属性</span>
      <span class="mono-line">${escapeHtml(m.id)}</span>
    </div>
    <label class="field-label">
      <span>展示名称</span>
      <input id="meta-display-name" class="input" value="${escapeHtml(meta.displayName || m.stem)}" />
    </label>
    <label class="field-label">
      <span>说明备注</span>
      <textarea id="meta-desc" class="textarea" placeholder="简要描述该资产的用途、外观特征或注意事项…">${escapeHtml(meta.description || '')}</textarea>
    </label>
    <div class="field-grid-2">
      <label class="field-label">
        <span>资产类型</span>
        <select id="meta-asset-type" class="input">
          ${Object.entries(ASSET_TYPE_SPECS).map(([k, v]) => `<option value="${k}" ${(meta.assetType || m.assetType) === k ? 'selected' : ''}>${v.label}</option>`).join('')}
        </select>
      </label>
      <label class="field-label">
        <span>制作阶段</span>
        <select id="meta-stage" class="input">
          ${PIPELINE_STAGES.map((s) => `<option value="${s.id}" ${(meta.pipelineStage || 'inbox') === s.id ? 'selected' : ''}>${s.label}</option>`).join('')}
        </select>
      </label>
    </div>
    <div class="button-row">
      <button id="btn-save-meta" class="btn btn-primary" ${apiClient.isWritable() && m.location !== 'local_blob' ? '' : 'disabled'}>保存属性</button>
    </div>
    <details id="pn-meta-extra" class="panel-section" ${state.metaExtraOpen ? 'open' : ''}>
      <summary><span class="summary-label">归档、合集与规范重命名</span></summary>
      <div class="panel-section-body">
        <label class="field-label">
          <span>标签 (逗号分隔)</span>
          <input id="meta-tags" class="input" value="${escapeHtml((meta.styleTags || []).join(', '))}" />
        </label>
        <label class="field-label">
          <span>关联脚本</span>
          <input id="meta-script" class="input" value="${escapeHtml(meta.sourceScript || (m.inferredScripts || [])[0] || '')}" />
        </label>
        <label class="field-label">
          <span>制作备注 / LookDev 建议</span>
          <textarea id="meta-notes" class="textarea">${escapeHtml(meta.notes || '')}</textarea>
        </label>
        <div class="field-grid-2">
          <label class="field-label">
            <span>制作管线</span>
            <select id="meta-source-pipeline" class="input">
              ${SOURCE_PIPELINES.map((s) => `<option value="${s.id}" ${(meta.sourcePipeline || 'unknown') === s.id ? 'selected' : ''}>${s.label}</option>`).join('')}
            </select>
          </label>
          <label class="field-label">
            <span>评分 (0-5)</span>
            <input id="meta-rating" type="number" min="0" max="5" class="input" value="${Number(meta.rating || 0)}" />
          </label>
        </div>
        <label class="field-label">
          <span>色调情绪</span>
          <select id="meta-color-mood" class="input">
            ${COLOR_MOOD_PRESETS.map((c) => `<option value="${escapeHtml(c.id)}" ${(meta.colorMood || '') === c.id ? 'selected' : ''}>${escapeHtml(c.label)}</option>`).join('')}
          </select>
        </label>
        <div class="field-label">
          <span>所属合集</span>
          <div class="meta-collections-group">
            ${(state.catalog?.collections || []).length
              ? (state.catalog.collections || []).map((col) => {
                  const checked = (meta.collections || []).includes(col.id) ? 'checked' : '';
                  return `<label class="meta-col-chip"><input type="checkbox" class="meta-col-cb" value="${escapeHtml(col.id)}" ${checked} /><i class="col-dot" style="background:${escapeHtml(col.color || 'var(--accent)')}"></i><span>${escapeHtml(col.name)}</span></label>`;
                }).join('')
              : '<span class="card-sub">暂无资产合集，可在资产库左侧创建</span>'}
          </div>
        </div>
        <label class="field-label">
          <span>规范文件名 (canonicalName)</span>
          <input id="meta-canonical" class="input" value="${escapeHtml(meta.canonicalName || m.namingAudit?.suggestedFilename || '')}" />
        </label>
        <div class="completeness-bar"><div class="completeness-fill" style="width:${m.completeness?.score ?? 0}%"></div></div>
        <div class="completeness-label">资料完整度: ${m.completeness?.score ?? 0}%</div>
        <div class="button-row">
          <button id="btn-organize-rename" class="btn btn-sm" ${apiClient.isWritable() && m.location !== 'local_blob' ? '' : 'disabled'}>规范重命名 / 归档</button>
        </div>
      </div>
    </details>
  `;
  const metaExtraDetails = metaCard.querySelector('#pn-meta-extra');
  metaExtraDetails?.addEventListener('toggle', () => { state.metaExtraOpen = metaExtraDetails.open; });

  metaCard.querySelector('#btn-save-meta').addEventListener('click', async () => {
    const selectedCols = Array.from(metaCard.querySelectorAll('.meta-col-cb:checked')).map((cb) => cb.value);
    const updated = {
      displayName: metaCard.querySelector('#meta-display-name').value.trim(),
      description: metaCard.querySelector('#meta-desc').value.trim(),
      styleTags: metaCard.querySelector('#meta-tags').value.split(',').map((s) => s.trim()).filter(Boolean),
      sourceScript: metaCard.querySelector('#meta-script').value.trim(),
      notes: metaCard.querySelector('#meta-notes').value.trim(),
      assetType: metaCard.querySelector('#meta-asset-type').value,
      pipelineStage: metaCard.querySelector('#meta-stage').value,
      sourcePipeline: metaCard.querySelector('#meta-source-pipeline').value,
      rating: Math.max(0, Math.min(5, Number(metaCard.querySelector('#meta-rating').value) || 0)),
      colorMood: metaCard.querySelector('#meta-color-mood').value,
      collections: selectedCols,
      canonicalName: metaCard.querySelector('#meta-canonical').value.trim(),
      status: m.location,
      preferredPreset: viewer?.currentPreset || meta.preferredPreset || 'golden',
    };
    try {
      await apiClient.saveMeta(m.id, updated);
      m.meta = { ...m.meta, ...updated };
      notify('已保存资产属性到 preview/studio-meta.json');
      await reloadAll();
    } catch (err) {
      notify(`保存失败: ${err.message}`);
    }
  });
  metaCard.querySelector('#btn-organize-rename')?.addEventListener('click', async () => {
    const targetFilename = metaCard.querySelector('#meta-canonical').value.trim() || suggestFilenameClient(m.name, metaCard.querySelector('#meta-asset-type').value);
    const assetType = metaCard.querySelector('#meta-asset-type').value;
    try {
      const res = await apiClient.previewOrganizeImpact([{ assetId: m.id, targetFilename, assetType }]);
      openOrganizeImpactModal(el.organizeModal, res.impacts || [], {
        onConfirmApply: async () => {
          const applyRes = await apiClient.applyOrganize([{ assetId: m.id, targetFilename, assetType }]);
          notify(`已归档至 ${applyRes.applied?.[0]?.to || targetFilename}`);
          await reloadAll();
        },
        onUseCanonicalAndInbox: async () => {
          await apiClient.saveMeta(m.id, { canonicalName: targetFilename, assetType });
          await apiClient.createTask({
            targetAssetId: m.id,
            targetKind: 'asset_refactor',
            prompt: `请将 ${m.repoPath} 重命名为 ${targetFilename} 并更新 Kotlin 引用。`,
          });
          notify('已写入规范文件名并加入任务队列');
          await reloadAll();
        },
      });
    } catch (err) {
      notify(`影响面预检失败: ${err.message}`);
    }
  });
  body.appendChild(metaCard);

  // 4. Related Scripts & References Card
  if (Array.isArray(m.relations) && m.relations.length) {
    const relCard = document.createElement('div');
    relCard.className = 'panel-card';
    relCard.innerHTML = `
      <div class="panel-card-title">
        <span>关联脚本与引用</span>
        <span class="mono-line">${m.relations.length}</span>
      </div>
      <div class="lineage-list">${m.relations
        .map((r) => `<div class="lineage-chip"><span>${escapeHtml(r.label)}</span><span class="status-badge">${escapeHtml(r.type)}</span></div>`)
        .join('')}</div>`;
    body.appendChild(relCard);
  }
}

function syncPresetButtons(preset) {
  document.querySelectorAll('[data-preset]').forEach((b) => {
    b.classList.toggle('active', b.dataset.preset === preset);
  });
  el.gazeOverlay.classList.toggle('visible', preset === 'gaze-bloom');
}

async function reloadInbox() {
  const doc = await apiClient.loadInbox();
  state.inboxTasks = doc.tasks || [];
  if (state.catalog?.counts) {
    state.catalog.counts.inboxPending = state.inboxTasks.filter((t) => t.status === 'pending').length;
    renderRail();
  }
  renderDrawerTabs();
}

function buildFallbackScenesDoc() {
  return {
    schemaVersion: 1,
    activeSceneId: 'scene_default',
    scenes: [
      {
        id: 'scene_default',
        name: '微缩空间默认大环境',
        environment: {
          preset: 'gallery',
          floorSize: 12,
          showGrid: true,
          showFloor: true,
          roomGuide: 'room_8m',
          ambientIntensity: 0.95,
          keyIntensity: 2.2,
          fogDensity: 0.012,
        },
        items: [],
        viewpoints: [
          {
            id: 'vp_overview',
            name: '全局俯瞰',
            mode: 'orbit',
            position: [5.8, 4.4, 6.4],
            target: [0, 0.8, -0.6],
            yawDeg: -40,
            pitchDeg: -26,
            fov: 50,
            eyeHeight: 1.65,
          },
        ],
      },
    ],
  };
}

function getActiveScene() {
  if (!state.scenesDoc?.scenes?.length) return null;
  return state.scenesDoc.scenes.find((s) => s.id === state.scenesDoc.activeSceneId) || state.scenesDoc.scenes[0];
}

function resolveModelWebUrl(assetId) {
  const m = (state.catalog?.models || []).find((x) => x.id === assetId);
  if (m?.webUrl) return m.webUrl;
  if (typeof assetId !== 'string' || !assetId.trim() || assetId.startsWith('/') || assetId.includes('\\') || assetId.includes(':')) {
    return '';
  }
  const segs = assetId.split('/');
  if (segs.some((s) => !s || s === '.' || s === '..')) return '';
  return `../app/src/main/assets/${segs.join('/')}`;
}

function ensureSceneBuilder() {
  if (sceneBuilder) return sceneBuilder;
  sceneBuilder = new SceneBuilderEngine(el.sceneCanvasHost, {
    onLoadingChange: (loading, count) => {
      el.sceneLoadingBadge.style.display = loading ? 'block' : 'none';
      if (loading) el.sceneLoadingBadge.textContent = `正在装载环境资产 (${count})...`;
    },
    onError: (msg) => notify(msg),
    onSelectionChanged: (uid) => {
      state.sceneSelectedUid = uid;
      renderSceneOverlay();
      if (state.drawerTab === 'scene') renderDrawer();
    },
    onTransformLive: (uid, updatedData) => {
      syncEngineItemBack(uid, updatedData);
      if (state.drawerTab === 'scene') {
        const setVal = (id, val) => {
          const inp = el.drawerBody.querySelector(id);
          if (inp && document.activeElement !== inp) inp.value = val;
        };
        setVal('#pos-x', updatedData.position[0]);
        setVal('#pos-y', updatedData.position[1]);
        setVal('#pos-z', updatedData.position[2]);
        setVal('#rot-x', updatedData.rotationDeg[0]);
        setVal('#rot-y', updatedData.rotationDeg[1]);
        setVal('#rot-z', updatedData.rotationDeg[2]);
        setVal('#scl-x', updatedData.scale[0]);
        setVal('#scl-y', updatedData.scale[1]);
        setVal('#scl-z', updatedData.scale[2]);
      }
    },
    onTransformChanged: (uid, updatedData) => {
      syncEngineItemBack(uid, updatedData);
      if (state.drawerTab === 'scene') renderDrawer();
    },
    onGizmoModeChanged: (mode) => {
      document.querySelectorAll('[data-gizmo]').forEach((b) => {
        const active = b.dataset.gizmo === mode;
        b.classList.toggle('active', active);
        b.classList.toggle('btn-primary', active);
      });
    },
    onCameraModeChanged: (camMode, subMode) => syncSceneCameraUi(camMode, subMode),
    onPointerLockChange: (locked) => {
      el.fpsLockPill.textContent = locked ? '鼠标已锁定 (Esc 释放)' : '拖拽环视';
      el.fpsLockPill.className = `pill ${locked ? 'pill-pass' : 'pill-info'}`;
    },
    onCameraTelemetry: (t) => {
      el.sceneCamTelemetry.textContent = `${t.mode === 'fps' ? `FPS/${t.subMode.toUpperCase()}` : 'ORBIT'} · [${t.pos.join(', ')}] · FOV ${t.fov}°`;
    },
    onPlacementConfirm: async (spec, pos) => {
      state.scenePendingPlacement = null;
      if (spec.kind === 'model') {
        await addModelToScene(spec.assetId, spec.autoFit, pos);
      } else {
        await addPrimitiveToScene(spec.primitiveType, pos);
      }
    },
    onPlacementCancelled: () => {
      state.scenePendingPlacement = null;
      if (state.drawerTab === 'scene') renderDrawer();
    },
    onDeleteRequested: (uid) => deleteSceneItem(uid),
    onInstanceLoaded: () => {
      if (state.drawerTab === 'scene') renderDrawer();
    },
  });
  return sceneBuilder;
}

function syncSceneCameraUi(camMode, subMode) {
  const isFps = camMode === 'fps';
  document.getElementById('btn-cam-orbit').classList.toggle('active', !isFps);
  document.getElementById('btn-cam-fps').classList.toggle('active', isFps);
  el.sceneOrbitTools.style.display = isFps ? 'none' : 'flex';
  el.sceneFpsTools.style.display = isFps ? 'flex' : 'none';
  el.fpsOverlay.classList.toggle('visible', isFps);
  el.fpsCrosshair.classList.toggle('visible', isFps);
  document.querySelectorAll('[data-fps-sub]').forEach((b) => {
    const active = b.dataset.fpsSub === subMode;
    b.classList.toggle('active', active);
    b.classList.toggle('btn-primary', active);
  });
  if (sceneBuilder) {
    el.fpsEyeSlider.value = sceneBuilder.fpsEyeHeight.toFixed(2);
    el.fpsEyeVal.textContent = `${sceneBuilder.fpsEyeHeight.toFixed(2)}m`;
    el.fpsFovSlider.value = Math.round(sceneBuilder.fpsFov);
    el.fpsFovVal.textContent = `${Math.round(sceneBuilder.fpsFov)}°`;
  }
  el.sceneHudInfo.textContent = isFps
    ? 'WASD 移动 · 拖拽/双击环视 · Shift 加速 · V 切轨道视角'
    : '左键旋转 · 右键平移 · 滚轮缩放 · 点击选中 · V 切第一人称';
}

function syncEngineItemBack(uid, updatedData) {
  const sc = getActiveScene();
  if (!sc || !updatedData) return;
  const idx = sc.items.findIndex((it) => it.uid === uid);
  if (idx >= 0) {
    sc.items[idx] = { ...sc.items[idx], ...updatedData };
  }
}

async function loadActiveSceneIntoEngine() {
  const sc = getActiveScene();
  if (!sc) return;
  state.sceneLoadedId = sc.id;
  const sb = ensureSceneBuilder();
  await sb.loadScene(sc, resolveModelWebUrl);
  syncSceneCameraUi(sb.cameraMode, sb.fpsSubMode);
  renderSceneOverlay();
}

function computeModelFitScale(modelItem, targetMeters = 0.45) {
  const dims = modelItem?.inspect?.sizeMeters;
  if (!dims || !dims.length) return 1.0;
  const maxDim = Math.max(Number(dims[0]) || 0, Number(dims[1]) || 0, Number(dims[2]) || 0);
  if (maxDim <= 0.001) return 1.0;
  return Number((targetMeters / maxDim).toFixed(4));
}

async function addModelToScene(assetId, autoFit = true, position = null) {
  const sc = getActiveScene();
  if (!sc) return;
  const m = (state.catalog?.models || []).find((x) => x.id === assetId);
  const sVal = autoFit ? computeModelFitScale(m, 0.45) : 1.0;
  const offsetIdx = (sc.items?.length || 0) % 6;
  const spawnPos = position || [
    Number(((offsetIdx - 2.5) * 0.45).toFixed(2)),
    0,
    Number((((sc.items?.length || 0) % 3) * 0.45).toFixed(2)),
  ];
  const item = {
    uid: `inst_${Date.now()}_${Math.floor(Math.random() * 1000)}`,
    kind: 'model',
    assetId,
    label: m?.meta?.displayName || m?.stem || assetId,
    position: spawnPos,
    rotationDeg: [0, 0, 0],
    scale: [sVal, sVal, sVal],
    visible: true,
    locked: false,
  };
  sc.items.push(item);
  const sb = ensureSceneBuilder();
  await sb.spawnInstance(item, resolveModelWebUrl);
  sb.selectInstance(item.uid);
  renderSceneOverlay();
  renderDrawer();
  notify(`已将「${item.label}」放入环境`);
}

async function ensureScenesDocLoaded() {
  if (!state.scenesDoc) {
    try {
      state.scenesDoc = (await apiClient.loadScenes()) || buildFallbackScenesDoc();
    } catch {
      state.scenesDoc = buildFallbackScenesDoc();
    }
  }
}

async function placeBundleInEnvironment(bundle) {
  const placeables = collectBundlePlaceables(bundle?.manifest, bundle?.referencedModel);
  if (!placeables.length) {
    notify('该 XR 资产包没有可放入场景的 GLB 模型或白盒体块', true);
    return;
  }
  await ensureScenesDocLoaded();
  setCenterMode('scene');
  const sc = getActiveScene();
  if (!sc) return;
  await loadActiveSceneIntoEngine();
  const models = state.catalog?.models || [];
  const centroid = placeableCentroid(placeables);
  const groupOffset = computeGroupPlacementOffset(sc.items?.length || 0, centroid);
  const label = bundle?.manifest?.title || bundle?.bundleDir || 'XR 资产包';
  const newItems = behaviorsToSceneItems(placeables, models, groupOffset, label);
  if (!newItems.length) {
    notify('无法将 XR 资产包模型映射到 catalog.models 的 assetId', true);
    return;
  }
  const sb = ensureSceneBuilder();
  let lastUid = null;
  for (const item of newItems) {
    sc.items.push(item);
    await sb.spawnInstance(item, resolveModelWebUrl);
    lastUid = item.uid;
  }
  if (lastUid) sb.selectInstance(lastUid);
  state.sceneSelectedUid = lastUid;
  renderSceneOverlay();
  renderDrawer();
  notify(`已将「${label}」的 ${newItems.length} 个元素放入当前场景`);
}

async function importBundleAsScene(bundle) {
  if (!bundle?.manifest) {
    notify('XR 资产包 manifest 无效', true);
    return;
  }
  await ensureScenesDocLoaded();
  const scene = buildSceneFromBundle(bundle, state.catalog?.models || []);
  state.scenesDoc.scenes.push(scene);
  state.scenesDoc.activeSceneId = scene.id;
  state.sceneSelectedUid = null;
  state.sceneCompilePreview = null;
  state.sceneHotPushStatus = '';
  setCenterMode('scene');
  await loadActiveSceneIntoEngine();
  renderSceneOverlay();
  renderDrawer();
  notify(`已将「${scene.name}」导入为新大环境（${scene.items.length} 个实例）`);
}

async function addPrimitiveToScene(primitiveType, position = null) {
  const sc = getActiveScene();
  if (!sc) return;
  const spec = PRIMITIVE_SPECS[primitiveType];
  const item = {
    uid: `prim_${Date.now()}_${Math.floor(Math.random() * 1000)}`,
    kind: 'primitive',
    primitiveType,
    color: '#2d3e52',
    label: spec?.label?.split(' ')[0] || primitiveType,
    position: position || [0, 0, 0],
    rotationDeg: [0, 0, 0],
    scale: [1, 1, 1],
    visible: true,
    locked: false,
  };
  sc.items.push(item);
  const sb = ensureSceneBuilder();
  await sb.spawnInstance(item, resolveModelWebUrl);
  sb.selectInstance(item.uid);
  renderSceneOverlay();
  renderDrawer();
  notify(`已添加「${item.label}」`);
}

function updateSceneItem(uid, patch) {
  const sc = getActiveScene();
  const idx = sc?.items?.findIndex((it) => it.uid === uid);
  if (idx === undefined || idx < 0) return;
  sc.items[idx] = { ...sc.items[idx], ...patch };
  ensureSceneBuilder().updateInstanceTransform(uid, sc.items[idx]);
  renderSceneOverlay();
  renderDrawer();
}

async function duplicateSceneItem(uid) {
  const sc = getActiveScene();
  const orig = sc?.items?.find((it) => it.uid === uid);
  if (!orig) return;
  const copy = JSON.parse(JSON.stringify(orig));
  copy.uid = `inst_${Date.now()}_${Math.floor(Math.random() * 1000)}`;
  copy.label = `${orig.label} 副本`;
  copy.position = [
    Number((copy.position[0] + 0.4).toFixed(3)),
    copy.position[1],
    Number((copy.position[2] + 0.4).toFixed(3)),
  ];
  sc.items.push(copy);
  const sb = ensureSceneBuilder();
  await sb.spawnInstance(copy, resolveModelWebUrl);
  sb.selectInstance(copy.uid);
  renderSceneOverlay();
  renderDrawer();
}

function deleteSceneItem(uid) {
  const sc = getActiveScene();
  if (!sc) return;
  sc.items = sc.items.filter((it) => it.uid !== uid);
  if (state.sceneSelectedUid === uid) state.sceneSelectedUid = null;
  ensureSceneBuilder().removeInstance(uid);
  renderSceneOverlay();
  renderDrawer();
}

function fitSelectedToTabletop(uid) {
  const sc = getActiveScene();
  const item = sc?.items?.find((it) => it.uid === uid);
  if (!item || item.kind !== 'model') return;
  const rec = sceneBuilder?.instanceObjects?.get(uid);
  const dims = rec?.rawSize || state.catalog?.models?.find((m) => m.id === item.assetId)?.inspect?.sizeMeters;
  if (!dims) return;
  const maxDim = Math.max(Number(dims[0]) || 0, Number(dims[1]) || 0, Number(dims[2]) || 0, 0.001);
  const s = Number((0.45 / maxDim).toFixed(4));
  updateSceneItem(uid, { scale: [s, s, s] });
  notify(`已等比缩放适配至 0.45m (scale=${s})`);
}

function renderSceneOverlay() {
  const body = el.sceneOverlayBody;
  if (!body) return;
  const isItems = state.sceneOverlayTab === 'items';
  const itemsTab = el.sceneOverlayTree?.querySelector('#sc-ov-tab-items');
  const vpsTab = el.sceneOverlayTree?.querySelector('#sc-ov-tab-vps');
  itemsTab?.classList.toggle('active', isItems);
  itemsTab?.setAttribute('aria-selected', isItems ? 'true' : 'false');
  vpsTab?.classList.toggle('active', !isItems);
  vpsTab?.setAttribute('aria-selected', isItems ? 'false' : 'true');
  body.style.display = 'flex';

  const sc = getActiveScene();
  if (!sc) {
    body.innerHTML = `<div class="card-sub">暂无场景</div>`;
    return;
  }

  body.innerHTML = '';
  if (state.sceneOverlayTab === 'vps') {
    const vps = sc.viewpoints || [];
    if (!vps.length) {
      body.innerHTML = `<div class="card-sub">暂无机位书签</div>`;
      return;
    }
    vps.forEach((vp) => {
      const btn = document.createElement('button');
      btn.className = 'node-item';
      btn.innerHTML = `${uiIcon(vp.mode === 'fps' ? 'monitor' : 'layers')}<span class="node-name">${escapeHtml(vp.name)}</span>`;
      btn.addEventListener('click', () => ensureSceneBuilder().flyToViewpoint(vp));
      body.appendChild(btn);
    });
    return;
  }

  const items = sc.items || [];
  if (!items.length) {
    body.innerHTML = `<div class="card-sub">空场景 · 从右侧添加到场景</div>`;
    return;
  }
  items.forEach((it) => {
    const btn = document.createElement('button');
    btn.className = `node-item ${state.sceneSelectedUid === it.uid ? 'active' : ''}`;
    btn.innerHTML = `${uiIcon(it.kind === 'model' ? 'cube' : 'blocks')}<span class="node-name">${escapeHtml(it.label)}${it.visible === false ? ' (隐)' : ''}</span>`;
    btn.addEventListener('click', () => {
      const sb = ensureSceneBuilder();
      sb.selectInstance(state.sceneSelectedUid === it.uid ? null : it.uid);
    });
    body.appendChild(btn);
  });
}

async function saveScenesToServer() {
  if (!state.scenesDoc) return;
  try {
    const res = await apiClient.saveScenes(state.scenesDoc);
    state.scenesDoc = res.scenesDoc || state.scenesDoc;
    notify(`已保存大环境至 ${res.path}`);
  } catch (err) {
    notify(`保存失败: ${err.message}`);
  }
}

function exportActiveSceneJson() {
  const sc = getActiveScene();
  if (!sc) return;
  const blob = new Blob([JSON.stringify(sc, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `${sc.id || 'scene'}.json`;
  a.click();
  URL.revokeObjectURL(url);
  notify(`已导出 ${a.download}`);
}

function importSceneJson(file) {
  const reader = new FileReader();
  reader.onload = async () => {
    try {
      const parsed = JSON.parse(String(reader.result || '{}'));
      const incoming = Array.isArray(parsed.scenes) ? parsed.scenes[0] : parsed;
      if (!incoming || !Array.isArray(incoming.items)) {
        throw new Error('JSON 缺少 items 数组');
      }
      incoming.id = `scene_${Date.now()}`;
      incoming.name = incoming.name || file.name.replace(/\.json$/i, '');
      state.scenesDoc.scenes.push(incoming);
      state.scenesDoc.activeSceneId = incoming.id;
      await loadActiveSceneIntoEngine();
      renderSceneOverlay();
      renderDrawer();
      notify(`已导入大环境「${incoming.name}」`);
    } catch (err) {
      notify(`导入 JSON 失败: ${err.message}`);
    }
  };
  reader.readAsText(file);
}

async function reloadAll() {
  state.catalog = await apiClient.loadCatalog();
  await reloadInbox();
  if (!state.scenesDoc) {
    try {
      state.scenesDoc = (await apiClient.loadScenes()) || buildFallbackScenesDoc();
    } catch (err) {
      notify(`加载环境配置失败，已回退默认沙盘: ${err.message}`);
      state.scenesDoc = buildFallbackScenesDoc();
    }
  }
  renderConnectionUi();
  renderRail();
  renderGallery();
  if (!state.activeModel && state.catalog.models?.length) {
    selectModel(state.catalog.models[0], false);
  }
}

function bindGlobalControls() {
  el.searchInput.addEventListener('input', (e) => {
    state.search = e.target.value;
    renderGallery();
  });

  document.querySelectorAll('[data-center-mode]').forEach((btn) => {
    btn.addEventListener('click', () => {
      if ((btn.dataset.centerMode === 'viewer' || btn.dataset.centerMode === 'compare') && !state.activeModel && state.catalog?.models?.length) {
        selectModel(state.catalog.models[0], true);
      }
      setCenterMode(btn.dataset.centerMode);
    });
  });

  document.querySelectorAll('[data-drawer-tab]').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.drawerTab = btn.dataset.drawerTab;
      renderDrawerTabs();
      renderDrawer();
    });
  });

  const compareCaptureBtn = document.getElementById('compare-emu-capture');
  if (compareCaptureBtn) {
    compareCaptureBtn.addEventListener('click', () => { captureFromComparePane(); });
  }

  document.querySelectorAll('[data-preset]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const p = btn.dataset.preset;
      syncPresetButtons(p);
      ensureViewer().applyPreset(p);
    });
  });

  document.getElementById('cage-select').addEventListener('change', (e) => {
    ensureViewer().setCageMode(e.target.value);
  });
  document.getElementById('scale-mode-select').addEventListener('change', (e) => {
    ensureViewer().setScaleMode(e.target.value);
  });

  const pickBtn = document.getElementById('btn-pick-mode');
  pickBtn.addEventListener('click', () => {
    const next = !ensureViewer().pickMode;
    ensureViewer().setPickMode(next);
    pickBtn.classList.toggle('btn-primary', next);
  });

  const isoBtn = document.getElementById('btn-isolate-node');
  isoBtn.addEventListener('click', () => {
    const next = !ensureViewer().isolateSelected;
    ensureViewer().setIsolateSelected(next);
    isoBtn.classList.toggle('btn-primary', next);
  });

  const nodeTreeBtn = document.getElementById('btn-toggle-node-tree');
  nodeTreeBtn?.addEventListener('click', () => {
    state.viewerRailTab = state.viewerRailTab === 'tree' ? 'models' : 'tree';
    renderViewerRail();
  });
  document.getElementById('btn-close-node-tree')?.addEventListener('click', () => {
    state.viewerRailTab = 'models';
    renderViewerRail();
  });

  document.getElementById('btn-viewer-back-gallery')?.addEventListener('click', () => setCenterMode('gallery'));
  document.getElementById('btn-scene-back-gallery')?.addEventListener('click', () => setCenterMode('gallery'));
  el.railVwTabModels?.addEventListener('click', () => {
    state.viewerRailTab = 'models';
    renderViewerRail();
  });
  el.railVwTabTree?.addEventListener('click', () => {
    state.viewerRailTab = 'tree';
    renderViewerRail();
    renderNodeTree();
  });
  el.viewerModelFilter?.addEventListener('input', (e) => {
    state.viewerModelFilter = e.target.value;
    renderViewerRail();
  });

  const workspaceEl = document.querySelector('.workspace');
  const drawerToggleBtn = document.getElementById('btn-toggle-drawer');
  drawerToggleBtn?.addEventListener('click', () => {
    const collapsed = workspaceEl.classList.toggle('drawer-collapsed');
    drawerToggleBtn.setAttribute('aria-expanded', collapsed ? 'false' : 'true');
    requestAnimationFrame(() => {
      viewer?.resize();
      sceneBuilder?.resize();
    });
  });

  document.getElementById('emu-pill')?.addEventListener('click', () => {
    if (workspaceEl?.classList.contains('drawer-collapsed')) {
      workspaceEl.classList.remove('drawer-collapsed');
      drawerToggleBtn?.setAttribute('aria-expanded', 'true');
      requestAnimationFrame(() => {
        viewer?.resize();
        sceneBuilder?.resize();
      });
    }
    state.drawerTab = 'pico';
    renderDrawerTabs();
    renderDrawer();
  });

  document.getElementById('btn-viewer-snap').addEventListener('click', async () => {
    if (!apiClient.isWritable()) {
      notify('静态只读模式下不支持直接写盘保存快照');
      return;
    }
    try {
      const dataUrl = ensureViewer().capturePngDataUrl();
      const res = await apiClient.saveSnapshot(state.activeModel?.stem || 'viewport', dataUrl);
      state.snapshotPath = res.path;
      state.drawerTab = 'agent';
      renderDrawerTabs();
      renderDrawer();
      notify(`快照已存盘: ${res.path}`);
    } catch (err) {
      notify(`快照失败: ${err.message}`);
    }
  });

  document.getElementById('btn-viewer-set-thumb')?.addEventListener('click', async () => {
    if (!state.activeModel?.id) {
      notify('请先在画廊中选择 GLB 模型');
      return;
    }
    try {
      const raw = ensureViewer().capturePngDataUrl();
      const dataUrl = await resizeDataUrlToSquarePng(raw, 256);
      if (state.activeModel.location === 'local_blob') {
        state.activeModel.thumbnailUrl = dataUrl;
        updateThumbInDom(state.activeModel.id, dataUrl);
        notify('已设为缩略图（本地文件仅本次浏览器会话可见）');
        return;
      }
      if (apiClient.isWritable()) {
        const res = await apiClient.saveThumbnail(state.activeModel.id, dataUrl);
        state.activeModel.thumbnailUrl = res.thumbnailUrl;
        updateThumbInDom(state.activeModel.id, res.thumbnailUrl);
        notify('已设为模型缩略图并写入仓库');
      } else {
        state.activeModel.thumbnailUrl = dataUrl;
        updateThumbInDom(state.activeModel.id, dataUrl);
        notify('已生成缩略图（静态只读模式仅本次会话可见）');
      }
    } catch (err) {
      notify(`设为缩略图失败: ${err.message}`);
    }
  });

  el.nodeFilterInput.addEventListener('input', (e) => {
    state.nodeSearch = e.target.value;
    renderNodeTree();
  });

  el.gazeLockChk.addEventListener('change', () => {
    const locked = el.gazeLockChk.checked;
    el.gazeRadiusSlider.style.display = locked ? 'block' : 'none';
    ensureViewer().setGazeLocked(locked, parseFloat(el.gazeRadiusSlider.value) / 100);
  });
  el.gazeRadiusSlider.addEventListener('input', (e) => {
    ensureViewer().setGazeLocked(el.gazeLockChk.checked, parseFloat(e.target.value) / 100);
  });

  el.compareSelect.addEventListener('change', () => {
    state.activeCompareShot = el.compareSelect.value;
    el.compareImg.src = compareImgSrc(state.activeCompareShot);
  });

  const localGlbInput = document.getElementById('local-glb-input');
  const localGlbLabel = localGlbInput?.closest('.rail-upload');
  localGlbLabel?.addEventListener('click', (e) => {
    if (e.target === localGlbInput) return;
    e.preventDefault();
    localGlbInput.click();
  });

  localGlbInput.addEventListener('change', (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const blobUrl = URL.createObjectURL(file);
    selectModel({
      id: `local/${file.name}`,
      name: file.name,
      stem: file.name.replace(/\.glb$/i, ''),
      repoPath: file.name,
      webUrl: blobUrl,
      location: 'local_blob',
      bucket: 'models',
      inspect: { fileSizeBytes: file.size, fileSizeMB: Number((file.size / (1024 * 1024)).toFixed(3)) },
      meta: { displayName: file.name },
    }, true);
  });

  el.hotToast.addEventListener('click', async () => {
    el.hotToast.classList.remove('visible');
    await reloadAll();
    notify('已热刷新最新仓库资产');
  });

  document.getElementById('stage-close').addEventListener('click', () => {
    el.stageModal.classList.remove('open');
    el.stageFrame.src = 'about:blank';
  });
  document.getElementById('lightbox-close').addEventListener('click', () => {
    el.lightboxModal.classList.remove('open');
  });
  window.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      if (el.stageModal.classList.contains('open')) {
        el.stageModal.classList.remove('open');
        el.stageFrame.src = 'about:blank';
      }
      el.lightboxModal.classList.remove('open');
    }
  });

  // Scene Builder Controls
  document.getElementById('btn-cam-orbit').addEventListener('click', () => {
    ensureSceneBuilder().setCameraMode('orbit');
  });
  document.getElementById('btn-cam-fps').addEventListener('click', () => {
    ensureSceneBuilder().setCameraMode('fps');
  });

  document.querySelectorAll('[data-gizmo]').forEach((btn) => {
    btn.addEventListener('click', () => {
      ensureSceneBuilder().setGizmoMode(btn.dataset.gizmo);
    });
  });

  document.getElementById('btn-scene-snap').addEventListener('click', () => {
    if (!state.sceneSelectedUid) {
      notify('请先在场景中选中一个物体');
      return;
    }
    const updated = ensureSceneBuilder().snapSelectedToSupport();
    if (updated) {
      syncEngineItemBack(state.sceneSelectedUid, updated);
      renderDrawer();
      notify(`已贴合表面 y=${updated.position[1]}m`);
    }
  });

  document.getElementById('btn-scene-focus').addEventListener('click', () => {
    if (!state.sceneSelectedUid) {
      notify('请先在场景中选中一个物体');
      return;
    }
    ensureSceneBuilder().focusInstance(state.sceneSelectedUid);
  });

  document.querySelectorAll('[data-fps-sub]').forEach((btn) => {
    btn.addEventListener('click', () => {
      ensureSceneBuilder().setFpsSubMode(btn.dataset.fpsSub);
    });
  });

  document.querySelectorAll('[data-eye-preset]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const h = parseFloat(btn.dataset.eyePreset);
      el.fpsEyeSlider.value = h;
      el.fpsEyeVal.textContent = `${h.toFixed(2)}m`;
      ensureSceneBuilder().setFpsEyeHeight(h);
      document.querySelectorAll('[data-eye-preset]').forEach((b) => {
        const match = b === btn;
        b.classList.toggle('active', match);
        b.classList.toggle('btn-primary', match);
      });
    });
  });

  document.getElementById('btn-fps-lock').addEventListener('click', () => {
    ensureSceneBuilder().requestPointerLock();
  });

  document.getElementById('btn-scene-reset-cam').addEventListener('click', () => {
    ensureSceneBuilder().resetOverviewCamera();
  });

  document.getElementById('btn-scene-save').addEventListener('click', () => saveScenesToServer());

  document.getElementById('btn-scene-snap-img').addEventListener('click', async () => {
    if (!apiClient.isWritable()) {
      notify('静态只读模式下不支持直接写盘保存快照');
      return;
    }
    try {
      const dataUrl = ensureSceneBuilder().capturePngDataUrl();
      const sc = getActiveScene();
      const res = await apiClient.saveSnapshot(`scene-${sc?.id || 'env'}`, dataUrl);
      state.snapshotPath = res.path;
      notify(`环境快照已存盘: ${res.path}`);
    } catch (err) {
      notify(`快照失败: ${err.message}`);
    }
  });

  el.fpsEyeSlider.addEventListener('input', (e) => {
    const h = parseFloat(e.target.value);
    el.fpsEyeVal.textContent = `${h.toFixed(2)}m`;
    ensureSceneBuilder().setFpsEyeHeight(h);
  });
  el.fpsFovSlider.addEventListener('input', (e) => {
    const fov = parseFloat(e.target.value);
    el.fpsFovVal.textContent = `${Math.round(fov)}°`;
    ensureSceneBuilder().setFpsFov(fov);
  });
  el.fpsSpeedSlider.addEventListener('input', (e) => {
    const sp = parseFloat(e.target.value);
    el.fpsSpeedVal.textContent = sp.toFixed(1);
    ensureSceneBuilder().setFpsMoveSpeed(sp);
  });

  document.getElementById('sc-ov-tab-items').addEventListener('click', () => {
    state.sceneOverlayTab = 'items';
    renderSceneOverlay();
  });
  document.getElementById('sc-ov-tab-vps').addEventListener('click', () => {
    state.sceneOverlayTab = 'vps';
    renderSceneOverlay();
  });
  document.getElementById('sc-ov-collapse')?.addEventListener('click', (e) => {
    state.sceneOverlayCollapsed = !state.sceneOverlayCollapsed;
    e.currentTarget.textContent = state.sceneOverlayCollapsed ? '展开' : '收起';
    renderSceneOverlay();
  });
}

async function init() {
  bindGlobalControls();
  await apiClient.detectMode();
  const emuPill = document.getElementById('emu-pill');
  if (emuPill) emuPill.style.display = apiClient.isWritable() ? 'inline-flex' : 'none';
  try {
    await reloadAll();
    maybeStartAutoThumbQueue();
  } catch (err) {
    el.galleryView.innerHTML = `<div class="warn-box">${escapeHtml(err.message)}</div>`;
  }
  if (apiClient.isWritable()) {
    try {
      const st = await apiClient.emulatorStatus(EMU_DEVICE_DEFAULT);
      setEmuPillLabel(
        st.adbOnline ? 'PICO 在线' : 'PICO 离线',
        st.adbOnline ? 'pass' : 'warn',
        `设备 ${st.device} · ${st.adbOnline ? 'ADB 已连接' : 'ADB 未连接'}（点击打开真机面板）`,
      );
    } catch (_) {
      setEmuPillLabel('PICO 未连接', 'warn', '点击打开真机调试面板');
    }
  }
  apiClient.startPolling(() => {
    el.hotToast.classList.add('visible');
  }, 2000);
}

init();
