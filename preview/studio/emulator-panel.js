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
    <section class="panel-card">
      <div class="panel-card-title"><span>设备连接与安装 (ADB)</span></div>
      <p class="card-sub">
        管理本机 PICO 模拟器：检测 ADB 状态、启动模拟器并安装 Debug 安装包。
      </p>
      <div id="emu-readonly-hint" class="banner-ro">
        当前为只读预览模式，无法连接模拟器；请运行 <code>python3 tools/asset_studio_server.py</code>。
      </div>
      <label class="field-label">
        <span>设备序列号</span>
        <input id="emu-serial-input" class="input mono-line" value="${DEFAULT_DEVICE}" />
      </label>
      <div class="emu-actions">
        <button id="emu-btn-status" class="btn btn-sm">检测连接</button>
        <button id="emu-btn-start" class="btn btn-sm">启动模拟器</button>
        <button id="emu-btn-deploy" class="btn btn-sm btn-primary">安装 Debug 包</button>
      </div>
      <div id="emu-status-line" class="emu-status-line">尚未检测</div>
      <pre id="emu-deploy-log" class="emu-log"></pre>
    </section>
    <section class="panel-card">
      <div class="panel-card-title"><span>真机调试与热更 (Live Preview)</span></div>
      <div class="emu-actions">
        <button id="emu-btn-capture" class="btn btn-sm btn-primary">截取头显画面</button>
        <button id="emu-btn-hotpush" class="btn btn-sm">热更当前资产</button>
        <button id="emu-btn-logs" class="btn btn-sm">读取渲染参数</button>
      </div>
      <div class="button-row">
        <button id="emu-btn-copy-recipes" class="btn btn-sm" type="button" disabled>复制参数 JSON</button>
      </div>
      <pre id="emu-recipes" class="emu-log"></pre>
    </section>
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
    roHint.classList.toggle('visible', ro);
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
      onNotify?.('请先在资产库选中包含 XR 资产包的模型');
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
  pill = document.createElement('button');
  pill.type = 'button';
  pill.id = 'emu-pill';
  pill.className = 'pill pill-info emu-pill-btn';
  pill.textContent = 'PICO 未检测';
  pill.title = '点击打开真机调试面板';
  host.insertBefore(pill, host.firstChild);
  return pill;
}

export function setEmuPillLabel(text, tone = 'info', title = '') {
  const pill = ensureEmuPill();
  if (!pill) return;
  pill.textContent = text;
  pill.className = `pill pill-${tone} emu-pill-btn`;
  if (title) pill.title = title;
}