/**
 * Scene Builder Right-Drawer Panel — Environment Authoring, Transform Inspector & Viewpoint Bookmarks
 */
import { ENV_PRESETS, PRIMITIVE_SPECS } from './scene-builder.js';

const ICONS = {
  save: '<path d="M4.5 4.5h11L19.5 8.5v11A1.5 1.5 0 0 1 18 21H4.5A1.5 1.5 0 0 1 3 19.5v-13A1.5 1.5 0 0 1 4.5 4.5Z"/><path d="M7.5 4.5v5h7v-5M7.5 21v-6h9v6"/>',
  crosshair: '<path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3"/><circle cx="12" cy="12" r="4.5"/><circle cx="12" cy="12" r="1"/>',
  arrowDown: '<path d="M12 4v14"/><path d="m6.5 12.5 5.5 5.5 5.5-5.5"/>',
  lock: '<rect x="6" y="10.5" width="12" height="9" rx="2"/><path d="M8.5 10.5V8a3.5 3.5 0 0 1 7 0v2.5"/>',
  unlock: '<rect x="6" y="10.5" width="12" height="9" rx="2"/><path d="M8.5 10.5V8a3.5 3.5 0 0 1 6.4-2"/>',
  close: '<path d="m6 6 12 12M18 6 6 18"/>'
};

function icon(name, cls = '') {
  const path = ICONS[name];
  if (!path) return '';
  return `<svg class="ui-icon ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${path}</svg>`;
}

function esc(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function thumbUrlWithVersion(url) {
  if (!url) return '';
  if (url.startsWith('data:')) return url;
  const sep = url.includes('?') ? '&' : '?';
  return `${url}${sep}v=${Date.now()}`;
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

const uiState = { sceneFilesOpen: false, picoCfgOpen: false, envOpen: false, vpOpen: false };

function sectionHtml({ id, title, open, body }) {
  return `
    <details class="panel-section" id="${id}" ${open ? 'open' : ''}>
      <summary>
        <span class="summary-label">${title}</span>
      </summary>
      <div class="panel-section-body">${body}</div>
    </details>
  `;
}

export function renderScenePanel(container, ctx) {
  const {
    scenesDoc,
    activeScene,
    models,
    bundles,
    selectedUid,
    selectedItem,
    rawSizeMeters,
    pendingPlacement,
    exportingGlb,
    apiClient,
    onSelectScene,
    onNewScene,
    onDuplicateScene,
    onRenameScene,
    onDeleteScene,
    onSaveScenes,
    onExportJson,
    onImportJson,
    onPlaceBundleInEnvironment,
    onAddModel,
    onBeginPlaceModel,
    onAddPrimitive,
    onBeginPlacePrimitive,
    onCancelPlacement,
    onUpdateSelected,
    onSnapSelected,
    onFitSelectedToTabletop,
    onDuplicateSelected,
    onDeleteSelected,
    onFocusSelected,
    onEnvChange,
    onCaptureViewpoint,
    onFlyToViewpoint,
    onUpdateViewpoint,
    onDeleteViewpoint,
    onPicoTargetPatch,
    onCompileScene,
    onPublishScene,
    onHotPushScene,
    onExportGlb,
    compilePreview,
    hotPushStatus,
  } = ctx;

  container.innerHTML = '';

  if (!activeScene) {
    container.innerHTML = `<div class="empty-state">正在初始化场景数据…</div>`;
    return;
  }

  const writable = apiClient.isWritable();

  /* 1. 场景文件 bar + collapsed rename/JSON details */
  const pico = activeScene.picoTarget || {};
  const sceneType = activeScene.sceneType || 'fullspace_scene';
  const budgetWarn = compilePreview?.warnings?.find((w) => w.includes('0.50')) || '';

  const sceneFileBar = `
    <div class="field-row">
      <select id="sc-select" class="select">
        ${(scenesDoc?.scenes || []).map((s) => `<option value="${esc(s.id)}" ${s.id === activeScene.id ? 'selected' : ''}>${esc(s.name)} (${s.items?.length || 0})</option>`).join('')}
      </select>
      <button id="sc-new" class="btn btn-sm" title="新建空白场景">新建</button>
      <button id="sc-save-btn" class="btn btn-sm btn-primary" ${writable ? '' : 'disabled'}>${icon('save')} 保存</button>
    </div>
  `;

  const sceneFilesMoreBody = `
    <div class="field-row">
      <input id="sc-name-input" class="input" value="${esc(activeScene.name)}" placeholder="场景名称…" />
      <button id="sc-rename-btn" class="btn btn-sm">重命名</button>
    </div>
    <div class="button-row">
      <button id="sc-dup" class="btn btn-sm" title="复制当前场景">复制副本</button>
      ${(scenesDoc?.scenes?.length || 0) > 1 ? `<button id="sc-del-btn" class="btn btn-sm btn-danger-sm" title="删除当前场景">删除场景</button>` : ''}
      <button id="sc-export-btn" class="btn btn-sm">导出 JSON</button>
      <label class="btn btn-sm">
        导入 JSON
        <input id="sc-import-input" type="file" accept=".json,application/json" hidden />
      </label>
    </div>
  `;

  const projectCard = document.createElement('div');
  projectCard.className = 'panel-card';
  projectCard.innerHTML = `
    <div class="panel-card-title">
      <span class="detail-heading">场景文件</span>
      <span class="status-badge ${writable ? 'status-badge--pass' : 'status-badge--warn'}">${writable ? '本地可写' : '仅导出 JSON'}</span>
    </div>
    <div class="panel-section-body">${sceneFileBar}</div>
    ${sectionHtml({
      id: 'pn-scene-files',
      title: '重命名与 JSON 导入/导出',
      open: uiState.sceneFilesOpen,
      body: sceneFilesMoreBody,
    })}
  `;
  container.appendChild(projectCard);

  const q = (sel) => projectCard.querySelector(sel);
  q('#sc-select').addEventListener('change', (e) => onSelectScene(e.target.value));
  q('#sc-new').addEventListener('click', onNewScene);
  q('#sc-dup').addEventListener('click', onDuplicateScene);
  q('#sc-rename-btn').addEventListener('click', () => {
    const val = q('#sc-name-input').value.trim();
    if (val) onRenameScene(val);
  });
  q('#sc-del-btn')?.addEventListener('click', onDeleteScene);
  q('#sc-save-btn').addEventListener('click', onSaveScenes);
  q('#sc-export-btn').addEventListener('click', onExportJson);
  q('#sc-import-input').addEventListener('change', (e) => {
    const f = e.target.files?.[0];
    if (f) onImportJson(f);
  });
  const sceneFilesDetails = q('#pn-scene-files');
  sceneFilesDetails?.addEventListener('toggle', () => { uiState.sceneFilesOpen = sceneFilesDetails.open; });

  /* 2. Transform 属性 */
  if (selectedItem) {
    const p = selectedItem.position || [0, 0, 0];
    const r = selectedItem.rotationDeg || [0, 0, 0];
    const s = selectedItem.scale || [1, 1, 1];
    const sizeText = rawSizeMeters
      ? `原尺寸 ${rawSizeMeters.map((v) => Number(v).toFixed(2)).join('×')}m`
      : selectedItem.kind === 'primitive'
        ? PRIMITIVE_SPECS[selectedItem.primitiveType]?.label || '白盒体块'
        : selectedItem.assetId;

    const trBody = `
      <div class="field-row">
        <input id="inst-label" class="input" value="${esc(selectedItem.label)}" />
        <button id="inst-focus" class="btn btn-sm" title="聚焦视角 (F)">聚焦</button>
      </div>
      <div class="mono-line">${esc(sizeText)}</div>

      <div class="field-label">
        <span>位置 Position (m)</span>
        <div class="xyz-grid">
          <label class="xyz-cell"><span>X</span><input id="pos-x" type="number" step="0.05" class="input" value="${p[0]}" /></label>
          <label class="xyz-cell"><span>Y</span><input id="pos-y" type="number" step="0.05" class="input" value="${p[1]}" /></label>
          <label class="xyz-cell"><span>Z</span><input id="pos-z" type="number" step="0.05" class="input" value="${p[2]}" /></label>
        </div>
      </div>

      <div class="field-label">
        <span>旋转 Rotation (°)</span>
        <div class="xyz-grid">
          <label class="xyz-cell"><span>X</span><input id="rot-x" type="number" step="5" class="input" value="${r[0]}" /></label>
          <label class="xyz-cell"><span>Y</span><input id="rot-y" type="number" step="5" class="input" value="${r[1]}" /></label>
          <label class="xyz-cell"><span>Z</span><input id="rot-z" type="number" step="5" class="input" value="${r[2]}" /></label>
        </div>
      </div>

      <div class="field-label">
        <span>缩放 Scale（支持等比或单轴）</span>
        <div class="xyz-grid">
          <label class="xyz-cell"><span>X</span><input id="scl-x" type="number" step="0.05" min="0.005" class="input" value="${s[0]}" /></label>
          <label class="xyz-cell"><span>Y</span><input id="scl-y" type="number" step="0.05" min="0.005" class="input" value="${s[1]}" /></label>
          <label class="xyz-cell"><span>Z</span><input id="scl-z" type="number" step="0.05" min="0.005" class="input" value="${s[2]}" /></label>
        </div>
        <div class="button-row">
          <button class="btn btn-sm" data-uni-scale="0.25">0.25×</button>
          <button class="btn btn-sm" data-uni-scale="0.5">0.5×</button>
          <button class="btn btn-sm" data-uni-scale="1.0">1:1 原大</button>
          ${rawSizeMeters ? `<button id="inst-fit-table" class="btn btn-sm btn-primary">适配 0.45m</button>` : ''}
        </div>
      </div>

      ${selectedItem.kind === 'primitive' ? `
        <label class="field-label primitive-color-row">
          <span>体块材质色</span>
          <input id="inst-color" type="color" class="primitive-color-input" value="${esc(selectedItem.color || '#2d3e52')}" />
        </label>
      ` : ''}

      <div class="button-row">
        <button id="inst-snap" class="btn btn-sm btn-primary">${icon('arrowDown')} 贴合表面</button>
        <button id="inst-dup" class="btn btn-sm">复制</button>
        <button id="inst-vis" class="btn btn-sm">${selectedItem.visible !== false ? '隐藏' : '显示'}</button>
        <button id="inst-lock" class="btn btn-sm">${selectedItem.locked ? `${icon('unlock')} 解锁` : `${icon('lock')} 锁定`}</button>
        <button id="inst-del" class="btn btn-sm btn-danger-sm">删除</button>
      </div>
    `;

    const trCard = document.createElement('div');
    trCard.className = 'panel-card';
    trCard.innerHTML = `
      <div class="panel-card-title">
        <span class="detail-heading">Transform 属性</span>
        <span class="status-badge status-badge--info">${selectedItem.kind === 'model' ? 'GLB' : '白盒'}</span>
      </div>
      <div class="panel-section-body">${trBody}</div>
    `;
    container.appendChild(trCard);

    const readVec = (prefix) => [
      parseFloat(trCard.querySelector(`#${prefix}-x`).value) || 0,
      parseFloat(trCard.querySelector(`#${prefix}-y`).value) || 0,
      parseFloat(trCard.querySelector(`#${prefix}-z`).value) || 0,
    ];

    ['pos', 'rot', 'scl'].forEach((prefix) => {
      ['x', 'y', 'z'].forEach((ax) => {
        trCard.querySelector(`#${prefix}-${ax}`).addEventListener('change', () => {
          onUpdateSelected(selectedUid, {
            position: readVec('pos'),
            rotationDeg: readVec('rot'),
            scale: readVec('scl').map((v) => Math.max(0.005, v)),
          });
        });
      });
    });

    trCard.querySelector('#inst-label').addEventListener('change', (e) => {
      onUpdateSelected(selectedUid, { label: e.target.value.trim() || selectedItem.label });
    });

    trCard.querySelectorAll('[data-uni-scale]').forEach((b) => {
      b.addEventListener('click', () => {
        const sc = parseFloat(b.dataset.uniScale);
        onUpdateSelected(selectedUid, { scale: [sc, sc, sc] });
      });
    });

    trCard.querySelector('#inst-fit-table')?.addEventListener('click', () => onFitSelectedToTabletop(selectedUid));

    trCard.querySelector('#inst-color')?.addEventListener('input', (e) => {
      onUpdateSelected(selectedUid, { color: e.target.value });
    });

    trCard.querySelector('#inst-focus').addEventListener('click', () => onFocusSelected(selectedUid));
    trCard.querySelector('#inst-snap').addEventListener('click', () => onSnapSelected(selectedUid));
    trCard.querySelector('#inst-dup').addEventListener('click', () => onDuplicateSelected(selectedUid));
    trCard.querySelector('#inst-vis').addEventListener('click', () => {
      onUpdateSelected(selectedUid, { visible: selectedItem.visible === false });
    });
    trCard.querySelector('#inst-lock').addEventListener('click', () => {
      onUpdateSelected(selectedUid, { locked: !selectedItem.locked });
    });
    trCard.querySelector('#inst-del').addEventListener('click', () => onDeleteSelected(selectedUid));
  } else {
    const hintCard = document.createElement('div');
    hintCard.className = 'panel-card';
    hintCard.innerHTML = `
      <div class="panel-card-title">
        <span class="detail-heading">Transform 属性</span>
        <span class="status-badge">未选中</span>
      </div>
      <div class="card-sub">点击画布中的物体，或从左侧「场景大纲」选择后即可调整位置 / 旋转 / 缩放。</div>
      <div class="mono-line">Q 选择 · W 移动 · E 旋转 · R 缩放 · F 聚焦 · V 切换视角</div>
    `;
    container.appendChild(hintCard);
  }

  /* 3. 添加到场景 */
  const defaultModelId = models?.[0]?.id || '';
  const modelPicker = (models || [])
    .map((m) => {
      const label = esc(m.meta?.displayName || m.name);
      const thumb = m.thumbnailUrl
        ? `<img class="scene-model-pick-img" src="${esc(thumbUrlWithVersion(m.thumbnailUrl))}" alt="${label}" loading="lazy" />`
        : `<span class="scene-model-pick-fallback">${esc((m.name || '?').slice(0, 2))}</span>`;
      return `<button type="button" class="scene-model-pick ${m.id === defaultModelId ? 'active' : ''}" data-model-id="${esc(m.id)}" title="${label}">${thumb}</button>`;
    })
    .join('');

  const bundleOptions = (bundles || []).map((b) => {
    const title = b.manifest?.title || b.bundleDir || b.id;
    return `<option value="${esc(b.id)}">${esc(title)}</option>`;
  }).join('');

  const addBody = `
    ${pendingPlacement ? `<div class="warn-box">放置模式已开启：请在画布中点击地面或物体表面放下 <b>${esc(pendingPlacement.label)}</b>（Esc 取消）。</div>` : ''}
    <div class="field-label">
      <span>GLB 模型缩略图</span>
      <div class="scene-model-picker" id="sc-model-picker">
        ${modelPicker || '<div class="empty-state">暂无可用 .glb 模型</div>'}
      </div>
      <input type="hidden" id="sc-add-model-select" value="${esc(defaultModelId)}" />
    </div>
    <div class="field-row">
      <select id="sc-add-scale-mode" class="select">
        <option value="fit_045">自动适配 0.45m</option>
        <option value="native">1:1 原尺寸</option>
      </select>
      <button id="sc-add-model-center" class="btn btn-sm btn-primary" ${models?.length ? '' : 'disabled'}>放入中央</button>
      <button id="sc-place-model-btn" class="btn btn-sm" ${models?.length ? '' : 'disabled'} title="在画布点选位置放置">${icon('crosshair')} 画布点选</button>
    </div>

    ${bundles?.length ? `
      <div class="field-label"><span>XR 资产包</span></div>
      <div class="field-row">
        <select id="sc-bundle-place-select" class="select">${bundleOptions}</select>
        <button id="sc-bundle-place-btn" class="btn btn-sm">放入</button>
      </div>
    ` : ''}

    <div class="group-title">白盒体块</div>
    <div class="scene-chip-grid">
      ${Object.entries(PRIMITIVE_SPECS).map(([ptype, spec]) => `
        <div>
          <button class="btn btn-sm" data-add-prim="${ptype}">+ ${esc(spec.label.split(' ')[0])}</button>
          <button class="btn btn-sm btn-ghost" title="在画布点选位置放置" aria-label="点选放置 ${esc(spec.label)}" data-place-prim="${ptype}">${icon('crosshair')}</button>
        </div>
      `).join('')}
    </div>
  `;

  const addCard = document.createElement('div');
  addCard.className = 'panel-card';
  addCard.innerHTML = `
    <div class="panel-card-title">
      <span class="detail-heading">添加到场景</span>
      ${pendingPlacement ? '<button id="sc-cancel-place" class="btn btn-sm btn-amber">取消放置</button>' : ''}
    </div>
    <div class="panel-section-body">${addBody}</div>
  `;
  container.appendChild(addCard);

  addCard.querySelector('#sc-cancel-place')?.addEventListener('click', onCancelPlacement);
  addCard.querySelector('#sc-bundle-place-btn')?.addEventListener('click', () => {
    const pickId = addCard.querySelector('#sc-bundle-place-select')?.value;
    const bundle = (bundles || []).find((b) => b.id === pickId);
    if (bundle) onPlaceBundleInEnvironment?.(bundle);
  });

  addCard.querySelectorAll('.scene-model-pick-img').forEach(wireSceneModelPickImg);

  addCard.querySelectorAll('.scene-model-pick').forEach((btn) => {
    btn.addEventListener('click', () => {
      addCard.querySelectorAll('.scene-model-pick').forEach((b) => b.classList.remove('active'));
      btn.classList.add('active');
      const hidden = addCard.querySelector('#sc-add-model-select');
      if (hidden) hidden.value = btn.dataset.modelId || '';
    });
  });

  const getModelSpec = () => {
    const id = addCard.querySelector('#sc-add-model-select')?.value;
    const autoFit = addCard.querySelector('#sc-add-scale-mode').value === 'fit_045';
    return { assetId: id, autoFit };
  };
  addCard.querySelector('#sc-add-model-center').addEventListener('click', () => {
    const { assetId, autoFit } = getModelSpec();
    if (assetId) onAddModel(assetId, autoFit);
  });
  addCard.querySelector('#sc-place-model-btn').addEventListener('click', () => {
    const { assetId, autoFit } = getModelSpec();
    if (assetId) onBeginPlaceModel(assetId, autoFit);
  });
  addCard.querySelectorAll('[data-add-prim]').forEach((b) => {
    b.addEventListener('click', () => onAddPrimitive(b.dataset.addPrim));
  });
  addCard.querySelectorAll('[data-place-prim]').forEach((b) => {
    b.addEventListener('click', () => onBeginPlacePrimitive(b.dataset.placePrim));
  });

  /* 4. 真机预览与导出 */
  const deliveryBody = `
    <div class="delivery-actions">
      <button id="pico-hotpush" class="btn btn-sm ${writable ? 'btn-primary' : ''}" ${writable ? '' : 'disabled'}>热推到 PICO</button>
      <button id="pico-export-glb" class="btn btn-sm" ${writable && !exportingGlb ? '' : 'disabled'}>${exportingGlb ? '导出 GLB 中…' : '导出 GLB'}</button>
      <button id="pico-compile" class="btn btn-sm">预览 Manifest</button>
      <button id="pico-publish" class="btn btn-sm" ${writable ? '' : 'disabled'}>打包到 App</button>
    </div>
    ${hotPushStatus ? `<div class="status-line">${esc(hotPushStatus)}</div>` : ''}
    ${budgetWarn ? `<div class="warn-box">${esc(budgetWarn)}</div>` : ''}
  `;

  const picoCfgBody = `
    <label class="field-label">场景模式
      <select id="pico-scene-type" class="select">
        <option value="fullspace_scene" ${sceneType === 'fullspace_scene' ? 'selected' : ''}>Full Space 全空间</option>
        <option value="shared_volume" ${sceneType === 'shared_volume' ? 'selected' : ''}>Shared Space 共享容器</option>
      </select>
    </label>
    <label class="field-label">Bundle ID
      <input id="pico-bundle-id" class="input" placeholder="bundleId" value="${esc(pico.bundleId || `studio_${activeScene.id}`)}" />
    </label>
    <label class="field-label">标题
      <input id="pico-title" class="input" placeholder="标题" value="${esc(pico.title || activeScene.name)}" />
    </label>
    <div class="field-grid-2">
      <label class="field-label">Volume 模式
        <select id="pico-volume-mode" class="select">
          <option value="standalone" ${(pico.volumeMode || 'standalone') === 'standalone' ? 'selected' : ''}>standalone</option>
          <option value="portal" ${pico.volumeMode === 'portal' ? 'selected' : ''}>portal</option>
        </select>
      </label>
      <label class="field-label">Stage 风格
        <select id="pico-stage-style" class="select">
          <option value="mixed" ${(pico.stageStyle || 'mixed') === 'mixed' ? 'selected' : ''}>mixed</option>
          <option value="full" ${pico.stageStyle === 'full' ? 'selected' : ''}>full</option>
        </select>
      </label>
    </div>
  `;

  const deliveryCard = document.createElement('div');
  deliveryCard.className = 'panel-card';
  deliveryCard.innerHTML = `
    <div class="panel-card-title">
      <span class="detail-heading">真机预览与导出</span>
    </div>
    <div class="panel-section-body">${deliveryBody}</div>
    ${sectionHtml({
      id: 'pn-pico-cfg',
      title: `PICO 空间参数${budgetWarn ? ' <span class="filter-count">!</span>' : ''}`,
      open: uiState.picoCfgOpen,
      body: picoCfgBody,
    })}
  `;
  container.appendChild(deliveryCard);

  const dq = (sel) => deliveryCard.querySelector(sel);
  dq('#pico-compile')?.addEventListener('click', () => onCompileScene?.());
  dq('#pico-hotpush')?.addEventListener('click', () => onHotPushScene?.());
  dq('#pico-publish')?.addEventListener('click', () => onPublishScene?.());
  dq('#pico-export-glb')?.addEventListener('click', () => {
    if (exportingGlb) return;
    onExportGlb?.();
  });

  const picoCfg = dq('#pn-pico-cfg');
  picoCfg?.addEventListener('toggle', () => { uiState.picoCfgOpen = picoCfg.open; });

  const patchPico = () => {
    if (!onPicoTargetPatch) return;
    onPicoTargetPatch({
      sceneType: dq('#pico-scene-type').value,
      picoTarget: {
        bundleId: dq('#pico-bundle-id').value.trim(),
        title: dq('#pico-title').value.trim(),
        volumeMode: dq('#pico-volume-mode').value,
        stageStyle: dq('#pico-stage-style').value,
        spawnPoint: pico.spawnPoint || [0, 0, 3.2],
        spawnYawDeg: pico.spawnYawDeg || 0,
        autoOrbit: pico.autoOrbit !== false,
      },
    });
  };
  picoCfg?.querySelectorAll('select,input').forEach((el) => el.addEventListener('change', patchPico));

  /* 5. 灯光与参考空间（默认折叠） */
  const env = activeScene.environment || {};
  const envBody = `
    <div class="field-grid-2">
      <label class="field-label">光影与天幕预设
        <select id="env-preset" class="select">
          ${Object.entries(ENV_PRESETS).map(([k, p]) => `<option value="${k}" ${env.preset === k ? 'selected' : ''}>${esc(p.label)}</option>`).join('')}
        </select>
      </label>
      <label class="field-label">地面尺寸
        <select id="env-floor-size" class="select">
          ${[6, 12, 24, 48].map((sz) => `<option value="${sz}" ${Number(env.floorSize || 12) === sz ? 'selected' : ''}>${sz} × ${sz} m</option>`).join('')}
        </select>
      </label>
    </div>
    <label class="field-label">XR 空间参考框
      <select id="env-room-guide" class="select">
        <option value="none" ${env.roomGuide === 'none' ? 'selected' : ''}>关闭参考框</option>
        <option value="room_4m" ${env.roomGuide === 'room_4m' ? 'selected' : ''}>4 × 4 × 2.8m · 客厅空间</option>
        <option value="room_8m" ${env.roomGuide === 'room_8m' ? 'selected' : ''}>8 × 8 × 3.5m · 展厅空间</option>
        <option value="portal_042" ${env.roomGuide === 'portal_042' ? 'selected' : ''}>0.42m · Portal 参考框</option>
      </select>
    </label>
    <div class="switch-row">
      <label class="switch-item"><input id="env-show-floor" type="checkbox" ${env.showFloor !== false ? 'checked' : ''} /> 显示地面</label>
      <label class="switch-item"><input id="env-show-grid" type="checkbox" ${env.showGrid !== false ? 'checked' : ''} /> 显示网格</label>
    </div>
    <div class="knob-row">
      <div class="knob-head"><span>主光强度</span><span class="mono-line">${Number(env.keyIntensity ?? 2.2).toFixed(1)}</span></div>
      <input id="env-key-int" type="range" min="0" max="4.5" step="0.1" value="${env.keyIntensity ?? 2.2}" />
    </div>
    <div class="knob-row">
      <div class="knob-head"><span>环境光强度</span><span class="mono-line">${Number(env.ambientIntensity ?? 0.95).toFixed(2)}</span></div>
      <input id="env-amb-int" type="range" min="0" max="2.5" step="0.05" value="${env.ambientIntensity ?? 0.95}" />
    </div>
    <div class="knob-row">
      <div class="knob-head"><span>雾效浓度</span><span class="mono-line">${Number(env.fogDensity ?? 0.012).toFixed(3)}</span></div>
      <input id="env-fog" type="range" min="0" max="0.06" step="0.002" value="${env.fogDensity ?? 0.012}" />
    </div>
  `;

  const envCard = document.createElement('div');
  envCard.className = 'panel-card';
  envCard.innerHTML = sectionHtml({
    id: 'pn-env',
    title: '灯光与参考空间',
    open: uiState.envOpen,
    body: envBody,
  });
  container.appendChild(envCard);

  const envDetails = envCard.querySelector('#pn-env');
  envDetails.addEventListener('toggle', () => { uiState.envOpen = envDetails.open; });
  envCard.querySelector('#env-preset').addEventListener('change', (e) => onEnvChange({ preset: e.target.value }));
  envCard.querySelector('#env-floor-size').addEventListener('change', (e) => onEnvChange({ floorSize: Number(e.target.value) }));
  envCard.querySelector('#env-room-guide').addEventListener('change', (e) => onEnvChange({ roomGuide: e.target.value }));
  envCard.querySelector('#env-show-floor').addEventListener('change', (e) => onEnvChange({ showFloor: e.target.checked }));
  envCard.querySelector('#env-show-grid').addEventListener('change', (e) => onEnvChange({ showGrid: e.target.checked }));
  envCard.querySelector('#env-key-int').addEventListener('input', (e) => onEnvChange({ keyIntensity: parseFloat(e.target.value) }, true));
  envCard.querySelector('#env-amb-int').addEventListener('input', (e) => onEnvChange({ ambientIntensity: parseFloat(e.target.value) }, true));
  envCard.querySelector('#env-fog').addEventListener('input', (e) => onEnvChange({ fogDensity: parseFloat(e.target.value) }, true));

  /* 6. 机位书签（默认折叠） */
  const vps = activeScene.viewpoints || [];
  const vpOpen = uiState.vpOpen === true;
  const vpBody = `
    <div class="button-row">
      <button id="vp-add-btn" class="btn btn-sm btn-primary" type="button">+ 记录当前机位</button>
    </div>
    <div id="vp-list" class="vp-list">
      ${vps.length ? vps.map((vp) => `
        <div class="vp-item">
          <div class="vp-main">
            <div class="vp-title">
              <span class="status-badge ${vp.mode === 'fps' ? 'status-badge--info' : ''}">${vp.mode === 'fps' ? '第一人称' : '轨道'}</span>
              <span class="vp-name">${esc(vp.name)}</span>
            </div>
            <div class="mono-line">pos [${vp.position.map((v) => Number(v).toFixed(1)).join(', ')}] · fov ${Math.round(vp.fov || 60)}°</div>
          </div>
          <div class="vp-actions">
            <button class="btn btn-sm btn-primary" data-vp-fly="${esc(vp.id)}">跳转</button>
            <button class="btn btn-sm" title="用当前机位覆盖更新" data-vp-update="${esc(vp.id)}">更新</button>
            <button class="btn btn-sm btn-ghost" title="删除机位" aria-label="删除机位" data-vp-del="${esc(vp.id)}">${icon('close')}</button>
          </div>
        </div>
      `).join('') : `<div class="empty-state">暂无机位书签</div>`}
    </div>
  `;

  const vpCard = document.createElement('div');
  vpCard.className = 'panel-card';
  vpCard.innerHTML = sectionHtml({
    id: 'pn-vps',
    title: `机位书签 <span class="mono-line">${vps.length}</span>`,
    open: vpOpen,
    body: vpBody,
  });
  container.appendChild(vpCard);

  const vpDetails = vpCard.querySelector('#pn-vps');
  vpDetails.addEventListener('toggle', () => { uiState.vpOpen = vpDetails.open; });

  vpCard.querySelector('#vp-add-btn').addEventListener('click', () => {
    const label = window.prompt('为当前机位书签命名：', '');
    if (label !== null) onCaptureViewpoint(label.trim());
  });
  vpCard.querySelectorAll('[data-vp-fly]').forEach((b) => {
    b.addEventListener('click', () => onFlyToViewpoint(b.dataset.vpFly));
  });
  vpCard.querySelectorAll('[data-vp-update]').forEach((b) => {
    b.addEventListener('click', () => onUpdateViewpoint(b.dataset.vpUpdate));
  });
  vpCard.querySelectorAll('[data-vp-del]').forEach((b) => {
    b.addEventListener('click', () => onDeleteViewpoint(b.dataset.vpDel));
  });
}
