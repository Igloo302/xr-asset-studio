/**
 * StudioApiClient — Communicates with tools/asset_studio_server.py in `studio-rw` mode,
 * and gracefully falls back to static `catalog.json` + `studio-meta.json` in `static-ro` mode.
 */
export class StudioApiClient {
  constructor() {
    this.mode = 'static-ro';
    this.repoName = 'ObjectionXR';
    this.branch = 'unknown';
    this.fingerprint = null;
    this._pollTimer = null;
  }

  async detectMode() {
    try {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), 1400);
      const res = await fetch('/api/health', { cache: 'no-store', signal: controller.signal });
      clearTimeout(timer);
      if (!res.ok) {
        this.mode = 'static-ro';
        return { mode: this.mode };
      }
      const data = await res.json();
      if (data && data.ok && data.mode === 'studio-rw') {
        this.mode = 'studio-rw';
        this.repoName = data.repoName || this.repoName;
        this.branch = data.branch || this.branch;
        this.fingerprint = data.fingerprint || null;
        return data;
      }
    } catch (_) {
      // Static python3 -m http.server or GitHub Pages fallback
    }
    this.mode = 'static-ro';
    return { mode: this.mode };
  }

  isWritable() {
    return this.mode === 'studio-rw';
  }

  async loadCatalog() {
    if (this.mode === 'studio-rw') {
      const res = await fetch('/api/catalog', { cache: 'no-store' });
      if (!res.ok) throw new Error(`GET /api/catalog failed: ${res.status}`);
      const catalog = await res.json();
      this.fingerprint = catalog.fingerprint || this.fingerprint;
      return catalog;
    }

    // Static fallback mode
    const catRes = await fetch('./catalog.json', { cache: 'no-store' });
    if (!catRes.ok) {
      throw new Error('静态模式缺少 preview/catalog.json，请先运行 python3 tools/asset_studio_server.py --export-catalog');
    }
    const catalog = await catRes.json();

    try {
      const metaRes = await fetch('./studio-meta.json', { cache: 'no-store' });
      if (metaRes.ok) {
        const metaDoc = await metaRes.json();
        const assets = (metaDoc && metaDoc.assets) || {};
        if (Array.isArray(metaDoc.collections)) {
          catalog.collections = metaDoc.collections;
        }
        ['models', 'bundles', 'prototypes', 'generators', 'concepts', 'screenshots', 'resources'].forEach((cat) => {
          (catalog[cat] || []).forEach((item) => {
            if (assets[item.id]) {
              const merged = { ...(item.meta || {}), ...assets[item.id] };
              item.meta = merged;
              if (merged.thumbnailUrl && !item.thumbnailUrl) {
                item.thumbnailUrl = merged.thumbnailUrl;
              }
            }
          });
        });
      }
    } catch (_) {
      // Optional studio-meta.json
    }

    this._syncStaticThumbnailInheritance(catalog);
    return catalog;
  }

  async loadInbox() {
    const url = this.mode === 'studio-rw' ? '/api/inbox' : './agent-inbox.json';
    try {
      const res = await fetch(url, { cache: 'no-store' });
      if (!res.ok) return { schemaVersion: 1, tasks: [] };
      const doc = await res.json();
      return { schemaVersion: 1, tasks: Array.isArray(doc.tasks) ? doc.tasks : [] };
    } catch (_) {
      return { schemaVersion: 1, tasks: [] };
    }
  }

  async loadScenes() {
    const url = this.mode === 'studio-rw' ? '/api/scenes' : './studio-scenes.json';
    const res = await fetch(url, { cache: 'no-store' });
    if (!res.ok) {
      if (this.mode !== 'studio-rw' && res.status === 404) return null;
      const errDoc = await res.json().catch(() => ({}));
      throw new Error(errDoc.error || `HTTP ${res.status}`);
    }
    const doc = await res.json();
    if (doc && Array.isArray(doc.scenes) && doc.scenes.length) {
      return doc;
    }
    return null;
  }

  async exportGlb() {
    return this._postJson('/api/export-glb', {});
  }

  async _getJson(url) {
    const res = await fetch(url, { cache: 'no-store' });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data.ok === false) {
      const err = new Error(data.error || `HTTP ${res.status}`);
      err.status = res.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  async _postJson(url, payload, method = 'POST') {
    if (!this.isWritable()) {
      throw new Error('当前处于静态只读模式，请运行 python3 tools/asset_studio_server.py 以启用磁盘写入');
    }
    const res = await fetch(url, {
      method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data.ok === false) {
      const err = new Error(data.error || `HTTP ${res.status}`);
      err.status = res.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  saveMeta(assetId, meta) {
    return this._postJson('/api/meta', { assetId, meta });
  }

  createTask(taskPayload) {
    return this._postJson('/api/inbox', taskPayload);
  }

  updateTask(taskId, patch) {
    return this._postJson(`/api/inbox/${encodeURIComponent(taskId)}`, patch, 'PATCH');
  }

  saveSnapshot(assetId, imageBase64) {
    return this._postJson('/api/snapshot', { assetId, imageBase64 });
  }

  saveManifest(bundleDir, manifest) {
    return this._postJson('/api/manifest', { bundleDir, manifest });
  }

  promoteModel(sourcePath, targetName) {
    return this._postJson('/api/promote', { sourcePath, targetName });
  }

  saveScenes(scenesDoc) {
    return this._postJson('/api/scenes', scenesDoc);
  }

  saveCollections(collections) {
    return this._postJson('/api/collections', { collections });
  }

  batchUpdateMeta(assetIds, patch) {
    return this._postJson('/api/meta/batch', { assetIds, patch });
  }

  _syncStaticThumbnailInheritance(catalog) {
    const models = catalog.models || [];
    const byId = Object.fromEntries(models.map((m) => [m.id, m]));
    const byName = Object.fromEntries(models.filter((m) => m.thumbnailUrl).map((m) => [m.name, m.thumbnailUrl]));

    (catalog.bundles || []).forEach((b) => {
      if (!b.thumbnailUrl && b.referencedModel && byId[b.referencedModel]?.thumbnailUrl) {
        b.thumbnailUrl = byId[b.referencedModel].thumbnailUrl;
        b.thumbnailInheritedFrom = b.referencedModel;
      }
    });

    (catalog.generators || []).forEach((g) => {
      if (g.thumbnailUrl) return;
      for (const out of g.outputGlbs || []) {
        if (byName[out]) {
          g.thumbnailUrl = byName[out];
          g.thumbnailInheritedFrom = out;
          break;
        }
      }
    });

    (catalog.concepts || []).forEach((c) => {
      if (!c.thumbnailUrl && c.kind === 'image' && c.webUrl) c.thumbnailUrl = c.webUrl;
    });

    (catalog.screenshots || []).forEach((s) => {
      if (!s.thumbnailUrl && s.webUrl) s.thumbnailUrl = s.webUrl;
    });
  }

  async saveThumbnail(assetId, imageBase64) {
    const data = await this._postJson('/api/thumbnail', { assetId, imageBase64 });
    if (data.fingerprint) this.fingerprint = data.fingerprint;
    return data;
  }

  previewOrganizeImpact(items) {
    return this._postJson('/api/organize/impact', { items });
  }

  applyOrganize(items) {
    return this._postJson('/api/organize/apply', { items });
  }

  emulatorStatus(device) {
    return this._getJson(`/api/emulator/status?device=${encodeURIComponent(device)}`);
  }

  emulatorJob(jobId) {
    return this._getJson(`/api/emulator/jobs/${encodeURIComponent(jobId)}`);
  }

  emulatorLogs(device, lines = 400) {
    return this._getJson(
      `/api/emulator/logs?device=${encodeURIComponent(device)}&lines=${encodeURIComponent(lines)}`,
    );
  }

  emulatorStart(device) {
    return this._postJson('/api/emulator/start', { device });
  }

  emulatorDeploy(device) {
    return this._postJson('/api/emulator/deploy', { device });
  }

  emulatorCapture(device, opts = {}) {
    return this._postJson('/api/emulator/capture', { device, ...opts });
  }

  emulatorHotPush(payload) {
    return this._postJson('/api/emulator/hot-push', payload);
  }

  sceneCompile(sceneId) {
    return this._postJson(`/api/scenes/${encodeURIComponent(sceneId)}/compile`, {});
  }

  scenePublish(sceneId) {
    return this._postJson(`/api/scenes/${encodeURIComponent(sceneId)}/publish`, {});
  }

  sceneHotPush(sceneId, payload) {
    return this._postJson(`/api/scenes/${encodeURIComponent(sceneId)}/hot-push`, payload);
  }

  startPolling(onFingerprintChanged, intervalMs = 2000) {
    this.stopPolling();
    if (!this.isWritable()) return;
    this._pollTimer = setInterval(async () => {
      try {
        const res = await fetch('/api/health', { cache: 'no-store' });
        if (!res.ok) return;
        const data = await res.json();
        if (data.fingerprint && this.fingerprint && data.fingerprint !== this.fingerprint) {
          onFingerprintChanged(data);
        }
      } catch (_) {
        // Ignore transient poll glitches
      }
    }, intervalMs);
  }

  stopPolling() {
    if (this._pollTimer) {
      clearInterval(this._pollTimer);
      this._pollTimer = null;
    }
  }
}
