// Modals for Rename/Archive Impact Preview, Virtual Collections, and Audit Report Export

function escapeHtml(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

export function exportAuditReport(items, format = 'json') {
  const rows = items.map((it) => ({
    id: it.id,
    name: it.name,
    category: it.category || 'models',
    assetType: it.assetType || '',
    pipelineStage: it.meta?.pipelineStage || 'inbox',
    sourcePipeline: it.meta?.sourcePipeline || 'unknown',
    canonicalName: it.meta?.canonicalName || '',
    namingStatus: it.namingAudit?.status || 'warn',
    suggestedFilename: it.namingAudit?.suggestedFilename || '',
    completeness: it.completeness?.score ?? 0,
    rating: it.meta?.rating ?? 0,
    isOrphan: Boolean(it.isOrphan),
    collections: (it.meta?.collections || []).join(';'),
    styleTags: (it.meta?.styleTags || []).join(';'),
  }));

  let content = '';
  let mime = 'application/json';
  let ext = 'json';
  if (format === 'csv') {
    const headers = Object.keys(rows[0] || { id: '' });
    const esc = (v) => `"${String(v ?? '').replace(/"/g, '""')}"`;
    content = [headers.join(','), ...rows.map((r) => headers.map((h) => esc(r[h])).join(','))].join('\n');
    mime = 'text/csv;charset=utf-8';
    ext = 'csv';
  } else {
    content = JSON.stringify({ exportedAt: new Date().toISOString(), count: rows.length, assets: rows }, null, 2);
  }

  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `objectionxr-asset-audit-${new Date().toISOString().slice(0, 10)}.${ext}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function openOrganizeImpactModal(modalEl, impacts, { onConfirmApply, onUseCanonicalAndInbox, onClose }) {
  if (!modalEl) return;
  const lockedImpacts = impacts.filter((imp) => imp.kotlinLocked);
  const movableImpacts = impacts.filter((imp) => imp.canApplyDiskMove);
  const hasLocked = lockedImpacts.length > 0;
  const canMoveAny = movableImpacts.length > 0;

  const rowsHtml = impacts
    .map((imp) => {
      const lockHtml = imp.kotlinLocked
        ? `<div class="impact-lock-warn">被 Kotlin 硬编码引用（${(imp.kotlinRefs || []).length} 处）：${(imp.kotlinRefs || [])
            .slice(0, 3)
            .map((r) => `<code>${escapeHtml(r.file)}:${Number(r.line)}</code>`)
            .join(', ')}</div>`
        : imp.canApplyDiskMove
        ? `<div class="impact-ok">可安全移动/重命名至 <code>${escapeHtml(imp.proposedRepoPath)}</code></div>`
        : `<div class="impact-warn">非 <code>preview/assets/</code> 路径，仅建议写入 <code>canonicalName</code></div>`;

      const syncRefs = [
        ...(imp.sceneRefs || []).map((s) => `Scene: ${s.sceneName || s.sceneId}`),
        ...(imp.manifestRefs || []).map((m) => `Manifest: ${m.bundleId}`),
      ];
      const syncHtml = syncRefs.length
        ? `<div class="impact-sync">联动更新：${syncRefs.map((r) => escapeHtml(r)).join(' · ')}</div>`
        : '';

      return `
        <div class="impact-row">
          <div class="impact-title"><code>${escapeHtml(imp.assetId)}</code> → <code>${escapeHtml(imp.targetFilename)}</code></div>
          ${lockHtml}
          ${syncHtml}
        </div>
      `;
    })
    .join('');

  const applyLabel = hasLocked
    ? `仅对可移动项执行归档 (${movableImpacts.length})`
    : `确认执行重命名与归档 (${movableImpacts.length})`;

  modalEl.innerHTML = `
    <div class="studio-modal-backdrop">
      <div class="studio-modal-card">
        <div class="studio-modal-header">
          <h3>规范重命名与物理归档 · 影响面预检</h3>
          <button class="btn-icon" data-action="close" aria-label="关闭"><svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18"/></svg></button>
        </div>
        <div class="studio-modal-body">${rowsHtml}</div>
        <div class="studio-modal-footer">
          <button class="btn-ghost" data-action="close">取消</button>
          ${
            hasLocked
              ? `<button class="btn-secondary" data-action="canonical-inbox">写入 canonicalName + 派发迁移任务 (${lockedImpacts.length})</button>`
              : ''
          }
          ${
            canMoveAny
              ? `<button class="btn-primary" data-action="confirm-apply">${escapeHtml(applyLabel)}</button>`
              : ''
          }
        </div>
      </div>
    </div>
  `;
  modalEl.classList.remove('hidden');

  modalEl.querySelectorAll('[data-action="close"]').forEach((btn) => {
    btn.addEventListener('click', () => {
      modalEl.classList.add('hidden');
      onClose?.();
    });
  });
  modalEl.querySelector('[data-action="canonical-inbox"]')?.addEventListener('click', async () => {
    await onUseCanonicalAndInbox?.(lockedImpacts);
    modalEl.classList.add('hidden');
  });
  modalEl.querySelector('[data-action="confirm-apply"]')?.addEventListener('click', async () => {
    await onConfirmApply?.(movableImpacts);
    modalEl.classList.add('hidden');
  });
}

export function openCollectionsModal(modalEl, collections, { onSave, onClose }) {
  if (!modalEl) return;
  let draft = collections.map((c) => ({ ...c }));

  const render = () => {
    const listHtml = draft
      .map(
        (c, idx) => `
      <div class="col-edit-row" data-idx="${idx}">
        <input type="color" class="col-color-input" value="${escapeHtml(c.color || '#4cc9f0')}" data-field="color" />
        <input type="text" class="col-name-input" value="${escapeHtml(c.name || '')}" placeholder="集合名称" data-field="name" />
        <input type="text" class="col-desc-input" value="${escapeHtml(c.description || '')}" placeholder="说明" data-field="description" />
        <button class="btn-danger-sm" data-remove="${idx}">删除</button>
      </div>
    `
      )
      .join('');

    modalEl.innerHTML = `
      <div class="studio-modal-backdrop">
        <div class="studio-modal-card">
          <div class="studio-modal-header">
            <h3>管理虚拟集合 (Collections)</h3>
            <button class="btn-icon" data-action="close" aria-label="关闭"><svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18"/></svg></button>
          </div>
          <div class="studio-modal-body">
            <div class="col-edit-list">${listHtml || '<div class="muted">暂无虚拟集合</div>'}</div>
            <button class="btn-secondary" data-action="add-col" style="margin-top:10px;">+ 新增集合</button>
          </div>
          <div class="studio-modal-footer">
            <button class="btn-ghost" data-action="close">取消</button>
            <button class="btn-primary" data-action="save-cols">保存集合</button>
          </div>
        </div>
      </div>
    `;

    modalEl.querySelectorAll('.col-edit-row input').forEach((inp) => {
      inp.addEventListener('input', (e) => {
        const idx = Number(e.target.closest('.col-edit-row').dataset.idx);
        draft[idx][e.target.dataset.field] = e.target.value;
      });
    });
    modalEl.querySelectorAll('[data-remove]').forEach((btn) => {
      btn.addEventListener('click', (e) => {
        const idx = Number(e.target.dataset.remove);
        draft.splice(idx, 1);
        render();
      });
    });
    modalEl.querySelector('[data-action="add-col"]')?.addEventListener('click', () => {
      draft.push({ id: `col_${Date.now().toString(36)}`, name: '新集合', color: '#4cc9f0', description: '' });
      render();
    });
    modalEl.querySelectorAll('[data-action="close"]').forEach((btn) => {
      btn.addEventListener('click', () => {
        modalEl.classList.add('hidden');
        onClose?.();
      });
    });
    modalEl.querySelector('[data-action="save-cols"]')?.addEventListener('click', async () => {
      await onSave?.(draft);
      modalEl.classList.add('hidden');
    });
  };

  modalEl.classList.remove('hidden');
  render();
}
