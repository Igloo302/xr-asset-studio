/**
 * PICO emulator control panel (studio-rw).
 */

const DEFAULT_DEVICE = 'emulator-5554';

export function createEmulatorPanel({ apiClient, getActiveBundle, onCapture, onNotify }) {
  let deviceSerial = DEFAULT_DEVICE;
  let pollTimer = null;

  const root = document.createElement('div');
  root.className = 'emu-panel';
  root.innerHTML = `
    <p class="card-sub">
      控制本机 PICO 模拟器：一键 Debug 部署、空间实拍、日志配方回读与摆件热推送（Debug-only）。
    </p>
    <div id="emu-readonly-hint" class="banner-ro" style="display:none;margin-bottom:10px;">
      静态只读模式无法连接模拟器，请运行 <code>python3 tools/asset_studio_server.py</code>。
    </div>
    <label class="knob-row">
      <div class="knob-head"><span>设备序列号</span></div>
      <input id="emu-serial-input" class="input mono-line" value="${DEFAULT_DEVICE}" />
    </label>
    <div class="emu-actions">
      <button id="emu-btn-status" class="btn btn-sm">刷新状态</button>
      <button id="emu-btn-start" class="btn btn-sm">启动模拟器</button>
      <button id="emu-btn-deploy" class="btn btn-sm btn-primary">一键部署 Debug</button>
    </div>
    <div id="emu-status-line" class="mono-line card-sub">尚未检测</div>
    <div id="emu-deploy-log" class="mono-line" style="font-size:11px;max-height:120px;overflow:auto;"></div>
    <hr style="border-color:#1f3d48;margin:12px 0;" />
    <div class="emu-actions">
      <button id="emu-btn-capture" class="btn btn-sm btn-primary">空间实拍</button>
      <button id="emu-btn-logs" class="btn btn-sm">拉取日志 / 配方</button>
      <button id="emu-btn-hotpush" class="btn btn-sm">热推送当前摆件</button>
    </div>
    <div style="display:flex;gap:8px;margin:6px 0;">
      <button id="emu-btn-copy-recipes" class="btn btn-sm" type="button" disabled>复制 JSON</button>
    </div>
    <div id="emu-recipes" class="mono-line" style="font-size:11px;white-space:pre-wrap;"></div>
  `;

  const serialInput = root.querySelector('#emu-serial-input');
  const statusLine = root.querySelector('#emu-status-line');
  const deployLog = root.querySelector('#emu-deploy-log');
  const roHint = root.querySelector('#emu-readonly-hint');
  const recipesEl = root.querySelector('#emu-recipes');
  const copyRecipesBtn = root.querySelector('#emu-btn-copy-recipes');
  let lastRecipeJson = '';

  function syncReadonly() {
    const ro = !apiClient.isWritable();
    roHint.style.display = ro ? 'block' : 'none';
    root.querySelectorAll('button').forEach((btn) => {
      btn.disabled = ro;
    });
    serialInput.disabled = ro;
  }

  function currentSerial() {
    deviceSerial = (serialInput.value || DEFAULT_DEVICE).trim();
    return deviceSerial;
  }

  async function refreshStatus() {
    const data = await apiClient.emulatorStatus(currentSerial());
    const online = data.adbOnline ? '在线' : '离线';
    statusLine.textContent = `${data.device} · ADB ${online}`;
    return data;
  }

  function stopDeployPoll() {
    if (pollTimer) {
      clearInterval(pollTimer);
      pollTimer = null;
    }
  }

  function startDeployPoll(jobId) {
    stopDeployPoll();
    pollTimer = setInterval(async () => {
      try {
        const job = await apiClient.emulatorJob(jobId);
        deployLog.textContent = (job.logTail || []).join('\n');
        if (job.status === 'succeeded' || job.status === 'failed') {
          stopDeployPoll();
          onNotify?.(job.status === 'succeeded' ? '部署完成' : `部署失败: ${job.error || ''}`);
        }
      } catch (err) {
        stopDeployPoll();
        onNotify?.(`部署轮询失败: ${err.message}`);
      }
    }, 900);
  }

  root.querySelector('#emu-btn-status').addEventListener('click', async () => {
    try {
      await refreshStatus();
    } catch (err) {
      onNotify?.(`状态失败: ${err.message}`);
    }
  });

  root.querySelector('#emu-btn-start').addEventListener('click', async () => {
    try {
      await apiClient.emulatorStart(currentSerial());
      await refreshStatus();
      onNotify?.('已请求启动模拟器');
    } catch (err) {
      onNotify?.(`启动失败: ${err.message}`);
    }
  });

  root.querySelector('#emu-btn-deploy').addEventListener('click', async () => {
    try {
      const res = await apiClient.emulatorDeploy(currentSerial());
      deployLog.textContent = `job ${res.jobId} queued…`;
      startDeployPoll(res.jobId);
    } catch (err) {
      onNotify?.(`部署失败: ${err.message}`);
    }
  });

  root.querySelector('#emu-btn-capture').addEventListener('click', async () => {
    try {
      const res = await apiClient.emulatorCapture(currentSerial());
      onCapture?.(res);
      onNotify?.(`实拍完成 (${res.elapsedMs}ms)`);
    } catch (err) {
      onNotify?.(`实拍失败: ${err.message}`);
    }
  });

  root.querySelector('#emu-btn-logs').addEventListener('click', async () => {
    try {
      const res = await apiClient.emulatorLogs(currentSerial());
      const keys = Object.keys(res.recipes || {});
      lastRecipeJson = keys.length
        ? keys.map((k) => res.recipes[k]).join('\n\n')
        : '';
      copyRecipesBtn.disabled = !lastRecipeJson;
      recipesEl.textContent = keys.length
        ? keys.map((k) => `# ${k}\n${res.recipes[k]}`).join('\n\n')
        : '未找到最新 LookDev / RenderLab 配方（请先在右侧调试面板导出一次）';
    } catch (err) {
      onNotify?.(`日志失败: ${err.message}`);
    }
  });

  copyRecipesBtn.addEventListener('click', async () => {
    if (!lastRecipeJson) return;
    try {
      await navigator.clipboard.writeText(lastRecipeJson);
      onNotify?.('已复制 JSON 到剪贴板');
    } catch (err) {
      onNotify?.(`复制失败: ${err.message}`);
    }
  });

  root.querySelector('#emu-btn-hotpush').addEventListener('click', async () => {
    const bundle = getActiveBundle?.();
    if (!bundle?.bundleDir) {
      onNotify?.('请先在画廊选中带摆件包的模型');
      return;
    }
    try {
      const res = await apiClient.emulatorHotPush({
        device: currentSerial(),
        bundleId: bundle.bundleDir,
        autoCapture: true,
      });
      const skipped = (res.skipped || []).length;
      const pushed = (res.pushed || []).length;
      onNotify?.(`热推送 pushed=${pushed} skipped=${skipped} · ${res.reloadLogLine || ''}`);
      if (res.capture) onCapture?.(res.capture);
    } catch (err) {
      onNotify?.(`热推送失败: ${err.message}`);
    }
  });

  return {
    element: root,
    getDevice: () => currentSerial(),
    syncReadonly,
    refreshStatus,
    destroy() {
      stopDeployPoll();
    },
  };
}

export function ensureEmuPill() {
  let pill = document.getElementById('emu-pill');
  if (pill) return pill;
  const host = document.querySelector('.topbar-right');
  if (!host) return null;
  pill = document.createElement('span');
  pill.id = 'emu-pill';
  pill.className = 'pill pill-info';
  pill.textContent = 'PICO · 未检测';
  host.insertBefore(pill, host.firstChild);
  return pill;
}

export function setEmuPillLabel(text, tone = 'info') {
  const pill = ensureEmuPill();
  if (!pill) return;
  pill.textContent = text;
  pill.className = `pill pill-${tone}`;
}