/**
 * Scene Builder Right-Drawer Panel — Environment Authoring, Transform Inspector & Viewpoint Bookmarks
 */
import { ENV_PRESETS, PRIMITIVE_SPECS } from './scene-builder.js';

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
    container.innerHTML = `<div class="empty-state">正在初始化环境数据...</div>`;
    return;
  }

  // 1. Scene Management Card
  const sceneCard = document.createElement('div');
  sceneCard.className = 'panel-card';
  sceneCard.innerHTML = `
    <div class="panel-card-title">
      <span>大环境工程 (${scenesDoc?.scenes?.length || 1})</span>
      <span class="pill ${apiClient.isWritable() ? 'pill-pass' : 'pill-ro'}">${apiClient.isWritable() ? 'RW 可存盘' : '仅导出 JSON'}</span>
    </div>
    <div style="display:flex;gap:6px;">
      <select id="sc-select" class="select" style="flex:1;">
        ${(scenesDoc?.scenes || []).map((s) => `<option value="${esc(s.id)}" ${s.id === activeScene.id ? 'selected' : ''}>${esc(s.name)} (${s.items?.length || 0})</option>`).join('')}
      </select>
      <button id="sc-new" class="btn btn-sm" title="新建空白大环境">+ 新建</button>
      <button id="sc-dup" class="btn btn-sm" title="复制当前环境">复制</button>
    </div>
    <div style="display:flex;gap:6px;align-items:center;">
      <input id="sc-name-input" class="input" style="flex:1;" value="${esc(activeScene.name)}" placeholder="环境名称..." />
      <button id="sc-rename-btn" class="btn btn-sm">改名</button>
      ${(scenesDoc?.scenes?.length || 0) > 1 ? `<button id="sc-del-btn" class="btn btn-sm" title="删除该环境">删</button>` : ''}
    </div>
    <div style="display:flex;gap:6px;flex-wrap:wrap;">
      <button id="sc-save-btn" class="btn btn-primary" style="flex:1;" ${apiClient.isWritable() ? '' : 'disabled'}>💾 保存环境到仓库</button>
      <button id="sc-export-btn" class="btn btn-sm">导出 JSON</button>
      <label class="btn btn-sm" style="cursor:pointer;">
        导入 JSON
        <input id="sc-import-input" type="file" accept=".json,application/json" style="display:none;" />
      </label>
    </div>
  `;
  sceneCard.querySelector('#sc-select').addEventListener('change', (e) => onSelectScene(e.target.value));
  sceneCard.querySelector('#sc-new').addEventListener('click', onNewScene);
  sceneCard.querySelector('#sc-dup').addEventListener('click', onDuplicateScene);
  sceneCard.querySelector('#sc-rename-btn').addEventListener('click', () => {
    const val = sceneCard.querySelector('#sc-name-input').value.trim();
    if (val) onRenameScene(val);
  });
  const delBtn = sceneCard.querySelector('#sc-del-btn');
  if (delBtn) delBtn.addEventListener('click', onDeleteScene);
  sceneCard.querySelector('#sc-save-btn').addEventListener('click', onSaveScenes);
  sceneCard.querySelector('#sc-export-btn').addEventListener('click', onExportJson);
  sceneCard.querySelector('#sc-import-input').addEventListener('change', (e) => {
    const f = e.target.files?.[0];
    if (f) onImportJson(f);
  });
  container.appendChild(sceneCard);

  const pico = activeScene.picoTarget || {};
  const sceneType = activeScene.sceneType || 'fullspace_scene';
  const budgetWarn = compilePreview?.warnings?.find((w) => w.includes('0.50')) || '';
  const picoCard = document.createElement('div');
  picoCard.className = 'panel-card';
  picoCard.innerHTML = `
    <div class="panel-card-title"><span>PICO 场景目标</span></div>
    <label class="field-label">场景类型
      <select id="pico-scene-type" class="select">
        <option value="fullspace_scene" ${sceneType === 'fullspace_scene' ? 'selected' : ''}>Full Space 大场景</option>
        <option value="shared_volume" ${sceneType === 'shared_volume' ? 'selected' : ''}>Shared Space Volume</option>
      </select>
    </label>
    <input id="pico-bundle-id" class="input" placeholder="bundleId" value="${esc(pico.bundleId || `studio_${activeScene.id}`)}" />
    <input id="pico-title" class="input" placeholder="标题" value="${esc(pico.title || activeScene.name)}" />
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
    ${budgetWarn ? `<div class="pill pill-warn">${esc(budgetWarn)}</div>` : ''}
  <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:8px;">
      <button id="pico-compile" class="btn btn-sm">查看清单</button>
      <button id="pico-hotpush" class="btn btn-sm btn-primary" ${apiClient.isWritable() ? '' : 'disabled'}>热推 PICO 预览</button>
      <button id="pico-export-glb" class="btn btn-sm" ${apiClient.isWritable() ? '' : 'disabled'}>Three.js 导出 GLB</button>
      <button id="pico-publish" class="btn btn-sm" ${apiClient.isWritable() ? '' : 'disabled'}>发布 App 场景包</button>
    </div>
    <div class="mono-line">${esc(hotPushStatus || '')}</div>
  `;
  const patchPico = () => {
    if (!onPicoTargetPatch) return;
    onPicoTargetPatch({
      sceneType: picoCard.querySelector('#pico-scene-type').value,
      picoTarget: {
        bundleId: picoCard.querySelector('#pico-bundle-id').value.trim(),
        title: picoCard.querySelector('#pico-title').value.trim(),
        volumeMode: picoCard.querySelector('#pico-volume-mode').value,
        stageStyle: picoCard.querySelector('#pico-stage-style').value,
        spawnPoint: pico.spawnPoint || [0, 0, 3.2],
        spawnYawDeg: pico.spawnYawDeg || 0,
        autoOrbit: pico.autoOrbit !== false,
      },
    });
  };
  picoCard.querySelectorAll('select,input').forEach((el) => el.addEventListener('change', patchPico));
  picoCard.querySelector('#pico-compile')?.addEventListener('click', () => onCompileScene?.());
  picoCard.querySelector('#pico-hotpush')?.addEventListener('click', () => onHotPushScene?.());
  picoCard.querySelector('#pico-publish')?.addEventListener('click', () => onPublishScene?.());
  picoCard.querySelector('#pico-export-glb')?.addEventListener('click', () => onExportGlb?.());
  container.appendChild(picoCard);

  // 2. Selected Instance Transform Inspector (Priority if selected)
  if (selectedItem) {
    const trCard = document.createElement('div');
    trCard.className = 'panel-card';
    trCard.style.borderColor = 'rgba(90, 216, 220, 0.45)';
    const p = selectedItem.position || [0, 0, 0];
    const r = selectedItem.rotationDeg || [0, 0, 0];
    const s = selectedItem.scale || [1, 1, 1];
    const sizeText = rawSizeMeters
      ? `原生 ${rawSizeMeters.map((v) => v.toFixed(2)).join('×')}m`
      : selectedItem.kind === 'primitive'
        ? PRIMITIVE_SPECS[selectedItem.primitiveType]?.label || '基础体'
        : selectedItem.assetId;

    trCard.innerHTML = `
      <div class="panel-card-title">
        <span>选中对象 · Transform</span>
        <span class="pill pill-info">${selectedItem.kind === 'model' ? 'GLB' : '基础体'}</span>
      </div>
      <div style="display:flex;gap:6px;align-items:center;">
        <input id="inst-label" class="input" style="flex:1;" value="${esc(selectedItem.label)}" />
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
        <span>缩放 Scale (支持等比或单轴)</span>
        <div class="xyz-grid">
          <label class="xyz-cell"><span>X</span><input id="scl-x" type="number" step="0.05" min="0.005" class="input" value="${s[0]}" /></label>
          <label class="xyz-cell"><span>Y</span><input id="scl-y" type="number" step="0.05" min="0.005" class="input" value="${s[1]}" /></label>
          <label class="xyz-cell"><span>Z</span><input id="scl-z" type="number" step="0.05" min="0.005" class="input" value="${s[2]}" /></label>
        </div>
        <div style="display:flex;gap:4px;margin-top:4px;flex-wrap:wrap;">
          <button class="btn btn-sm" data-uni-scale="0.25">0.25×</button>
          <button class="btn btn-sm" data-uni-scale="0.5">0.5×</button>
          <button class="btn btn-sm" data-uni-scale="1.0">1:1 原大</button>
          ${rawSizeMeters ? `<button id="inst-fit-table" class="btn btn-sm btn-primary">适配 0.45m</button>` : ''}
        </div>
      </div>

      ${selectedItem.kind === 'primitive' ? `
        <label class="field-label" style="flex-direction:row;align-items:center;justify-content:space-between;">
          <span>体块材质色</span>
          <input id="inst-color" type="color" value="${esc(selectedItem.color || '#2d3e52')}" style="width:46px;height:26px;border:none;background:transparent;cursor:pointer;" />
        </label>
      ` : ''}

      <div style="display:flex;gap:6px;flex-wrap:wrap;">
        <button id="inst-snap" class="btn btn-sm btn-primary">⬇ 落到表面/地面</button>
        <button id="inst-dup" class="btn btn-sm">复制实例</button>
        <button id="inst-vis" class="btn btn-sm">${selectedItem.visible !== false ? '隐藏' : '显示'}</button>
        <button id="inst-lock" class="btn btn-sm">${selectedItem.locked ? '🔓 解锁' : '🔒 锁定'}</button>
        <button id="inst-del" class="btn btn-sm" style="color:#fca5a5;">删除</button>
      </div>
    `;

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

    const fitBtn = trCard.querySelector('#inst-fit-table');
    if (fitBtn) fitBtn.addEventListener('click', () => onFitSelectedToTabletop(selectedUid));

    const colorInp = trCard.querySelector('#inst-color');
    if (colorInp) {
      colorInp.addEventListener('input', (e) => {
        onUpdateSelected(selectedUid, { color: e.target.value });
      });
    }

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

    container.appendChild(trCard);
  } else {
    const emptyTrCard = document.createElement('div');
    emptyTrCard.className = 'panel-card';
    emptyTrCard.innerHTML = `
      <div class="panel-card-title">
        <span>选中对象 · Transform</span>
        <span class="pill pill-ro">未选中</span>
      </div>
      <div class="empty-state" style="padding:14px 12px;text-align:left;line-height:1.55;">
        未选中任何场景实例。在 3D 画布点击模型/体块，或从左上「实例」列表点选后，可在此编辑 <b>位置 / 旋转 / 缩放</b> 与表面贴合。<br/>
        <span class="mono-line">快捷键：Q 选择 · W 移动 · E 旋转 · R 缩放 · F 聚焦 · V 切换第一人称</span>
      </div>
    `;
    container.appendChild(emptyTrCard);
  }

  // 3. Add Assets & Architectural Primitives Card
  const addCard = document.createElement('div');
  addCard.className = 'panel-card';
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

  addCard.innerHTML = `
    <div class="panel-card-title">
      <span>放入小素材与搭建体块</span>
      ${pendingPlacement ? `<button id="sc-cancel-place" class="btn btn-sm btn-amber">取消点选放置</button>` : ''}
    </div>
    ${bundles?.length ? `
    <label class="field-label"><span>从 App XR 摆件包快捷放入</span></label>
    <div style="display:flex;gap:6px;align-items:center;margin-bottom:8px;">
      <select id="sc-bundle-place-select" class="select" style="flex:1;">
        ${bundleOptions}
      </select>
      <button id="sc-bundle-place-btn" class="btn btn-sm btn-primary">+ 放入环境</button>
    </div>
    ` : ''}
    ${pendingPlacement ? `<div class="warn-box">放置模式已激活：请在中间 3D 画布中点击地面或展台表面放下 <b>${esc(pendingPlacement.label)}</b>（按 Esc 取消）。</div>` : ''}
  <div class="field-label">
      <span>选择仓库 .glb 素材（点选缩略图）</span>
      <div class="scene-model-picker" id="sc-model-picker">
        ${modelPicker || '<div class="empty-state">暂无可用 .glb 模型</div>'}
      </div>
      <input type="hidden" id="sc-add-model-select" value="${esc(defaultModelId)}" />
    </div>
    <div style="display:flex;gap:6px;align-items:center;">
      <select id="sc-add-scale-mode" class="select" style="flex:1;">
        <option value="fit_045">自动适配桌面大小 (0.45m)</option>
        <option value="native">保持 1:1 原生米制尺寸</option>
      </select>
      <button id="sc-add-model-center" class="btn btn-sm btn-primary" ${models?.length ? '' : 'disabled'}>+ 放入中央</button>
      <button id="sc-place-model-btn" class="btn btn-sm" ${models?.length ? '' : 'disabled'}>⌖ 点选放置</button>
    </div>

    <div class="field-label" style="margin-top:4px;">
      <span>环境搭建基础体（点击即加，右键/按钮可点选落位）</span>
      <div class="scene-chip-grid">
        ${Object.entries(PRIMITIVE_SPECS).map(([ptype, spec]) => `
          <div style="display:flex;gap:3px;">
            <button class="btn btn-sm" style="flex:1;justify-content:flex-start;" data-add-prim="${ptype}">+ ${esc(spec.label.split(' ')[0])}</button>
            <button class="btn btn-sm" title="在画布点选位置放置" data-place-prim="${ptype}">⌖</button>
          </div>
        `).join('')}
      </div>
    </div>
  `;

  const cancelBtn = addCard.querySelector('#sc-cancel-place');
  if (cancelBtn) cancelBtn.addEventListener('click', onCancelPlacement);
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
  container.appendChild(addCard);

  // 4. Environment Atmosphere & Room Scale Card
  const env = activeScene.environment || {};
  const envCard = document.createElement('div');
  envCard.className = 'panel-card';
  envCard.innerHTML = `
    <div class="panel-card-title">
      <span>大环境氛围与空间尺度</span>
    </div>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;">
      <label class="field-label">
        <span>光影与天幕预设</span>
        <select id="env-preset" class="select">
          ${Object.entries(ENV_PRESETS).map(([k, p]) => `<option value="${k}" ${env.preset === k ? 'selected' : ''}>${esc(p.label)}</option>`).join('')}
        </select>
      </label>
      <label class="field-label">
        <span>地面舞台范围</span>
        <select id="env-floor-size" class="select">
          ${[6, 12, 24, 48].map((sz) => `<option value="${sz}" ${Number(env.floorSize || 12) === sz ? 'selected' : ''}>${sz} × ${sz} m</option>`).join('')}
        </select>
      </label>
    </div>
    <label class="field-label">
      <span>XR 空间参考边界框</span>
      <select id="env-room-guide" class="select">
        <option value="none" ${env.roomGuide === 'none' ? 'selected' : ''}>无边界框</option>
        <option value="room_4m" ${env.roomGuide === 'room_4m' ? 'selected' : ''}>4 × 4 × 2.8m · PICO 客厅空间</option>
        <option value="room_8m" ${env.roomGuide === 'room_8m' ? 'selected' : ''}>8 × 8 × 3.5m · 展厅空间</option>
        <option value="portal_042" ${env.roomGuide === 'portal_042' ? 'selected' : ''}>0.42m · 微缩 Portal 参考框</option>
      </select>
    </label>
    <div style="display:flex;gap:14px;font-size:11.5px;color:#c2d9e8;">
      <label style="display:flex;align-items:center;gap:5px;cursor:pointer;">
        <input id="env-show-floor" type="checkbox" ${env.showFloor !== false ? 'checked' : ''} /> 显示地面
      </label>
      <label style="display:flex;align-items:center;gap:5px;cursor:pointer;">
        <input id="env-show-grid" type="checkbox" ${env.showGrid !== false ? 'checked' : ''} /> 显示米制网格
      </label>
    </div>
    <div class="knob-row">
      <div class="knob-head"><span>主光照强度</span><span class="mono-line">${Number(env.keyIntensity ?? 2.2).toFixed(1)}</span></div>
      <input id="env-key-int" type="range" min="0" max="4.5" step="0.1" value="${env.keyIntensity ?? 2.2}" />
    </div>
    <div class="knob-row">
      <div class="knob-head"><span>环境天光强度</span><span class="mono-line">${Number(env.ambientIntensity ?? 0.95).toFixed(2)}</span></div>
      <input id="env-amb-int" type="range" min="0" max="2.5" step="0.05" value="${env.ambientIntensity ?? 0.95}" />
    </div>
    <div class="knob-row">
      <div class="knob-head"><span>空间空气雾浓度</span><span class="mono-line">${Number(env.fogDensity ?? 0.012).toFixed(3)}</span></div>
      <input id="env-fog" type="range" min="0" max="0.06" step="0.002" value="${env.fogDensity ?? 0.012}" />
    </div>
  `;

  envCard.querySelector('#env-preset').addEventListener('change', (e) => onEnvChange({ preset: e.target.value }));
  envCard.querySelector('#env-floor-size').addEventListener('change', (e) => onEnvChange({ floorSize: Number(e.target.value) }));
  envCard.querySelector('#env-room-guide').addEventListener('change', (e) => onEnvChange({ roomGuide: e.target.value }));
  envCard.querySelector('#env-show-floor').addEventListener('change', (e) => onEnvChange({ showFloor: e.target.checked }));
  envCard.querySelector('#env-show-grid').addEventListener('change', (e) => onEnvChange({ showGrid: e.target.checked }));
  envCard.querySelector('#env-key-int').addEventListener('input', (e) => onEnvChange({ keyIntensity: parseFloat(e.target.value) }, true));
  envCard.querySelector('#env-amb-int').addEventListener('input', (e) => onEnvChange({ ambientIntensity: parseFloat(e.target.value) }, true));
  envCard.querySelector('#env-fog').addEventListener('input', (e) => onEnvChange({ fogDensity: parseFloat(e.target.value) }, true));
  container.appendChild(envCard);

  // 5. Camera Viewpoint Bookmarks Card
  const vps = activeScene.viewpoints || [];
  const vpCard = document.createElement('div');
  vpCard.className = 'panel-card';
  vpCard.innerHTML = `
    <div class="panel-card-title">
      <span>视角书签 · 多视角切换 (${vps.length})</span>
      <button id="vp-add-btn" class="btn btn-sm btn-primary">+ 记录当前视角</button>
    </div>
    <div class="card-sub">支持在「全局视角」或「第一人称」任意位置保存机位，点击即可平滑飞往该视角。</div>
    <div id="vp-list" style="display:flex;flex-direction:column;gap:6px;">
      ${vps.length ? vps.map((vp) => `
        <div class="vp-item">
          <div style="min-width:0;flex:1;">
            <div style="display:flex;align-items:center;gap:6px;">
              <span class="pill ${vp.mode === 'fps' ? 'pill-info' : 'pill-amber'}">${vp.mode === 'fps' ? '第一人称' : '全局'}</span>
              <span style="font-size:12px;font-weight:600;color:#e6f4fb;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${esc(vp.name)}</span>
            </div>
            <div class="mono-line" style="margin-top:2px;">pos [${vp.position.map((v) => Number(v).toFixed(1)).join(', ')}] · fov ${Math.round(vp.fov || 60)}°</div>
          </div>
          <div style="display:flex;gap:4px;">
            <button class="btn btn-sm btn-primary" data-vp-fly="${esc(vp.id)}">前往</button>
            <button class="btn btn-sm" title="用当前相机机位覆盖更新" data-vp-update="${esc(vp.id)}">更新</button>
            <button class="btn btn-sm" data-vp-del="${esc(vp.id)}">✕</button>
          </div>
        </div>
      `).join('') : `<div class="empty-state" style="padding:14px;">暂无保存的视角书签</div>`}
    </div>
  `;

  vpCard.querySelector('#vp-add-btn').addEventListener('click', () => {
    const label = window.prompt('为当前视角书签命名：', '');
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
  container.appendChild(vpCard);
}
