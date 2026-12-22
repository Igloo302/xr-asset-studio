/**
 * Agent Bridge — Scenario Prompt Composer & agent-inbox.json Task Queue
 */

export const PROMPT_TEMPLATES = [
  { id: 'script_edit', label: '1. 修改 Python 生成脚本' },
  { id: 'ai_3d_gen', label: '2. AI 3D 生成 / 重生成' },
  { id: 'xr_manifest', label: '3. 调整 XR 积木与 Manifest' },
  { id: 'pico_verify', label: '4. PICO 模拟器渲染核验' },
  { id: 'asset_refactor', label: '5. 规范命名与 Kotlin 引用迁移' },
];

export function composeAgentPrompt({
  templateId,
  activeModel,
  activeBundle,
  selection,
  snapshotPath,
  userNotes,
  draftManifest,
}) {
  const assetPath = activeModel?.repoPath || activeBundle?.repoPath || 'app/src/main/assets/models/fruit_tv_room.glb';
  const scriptPath = activeModel?.inferredScripts?.[0] || activeModel?.meta?.sourceScript || 'tools/gen_<asset>.py';
  const sizeStr = activeModel?.inspect?.sizeMeters
    ? `${activeModel.inspect.sizeMeters.map((v) => Number(v).toFixed(3)).join(' x ')} m`
    : '未知';
  const trisStr = activeModel?.inspect?.trianglesCount
    ? `${Math.round(activeModel.inspect.trianglesCount).toLocaleString()} tris`
    : '未知';
  const selBlock = selection
    ? `- 3D 拾取节点: \`${selection.nodeName}\`\n- 局部坐标 (m): [${selection.localPoint.join(', ')}]\n- 表面法线: [${selection.normal.join(', ')}]`
    : '- 3D 拾取节点: (未拾取，可在 3D 视口按 Shift+Click 拾取局部坐标)';
  const snapBlock = snapshotPath ? `- 参考视口截图: \`@${snapshotPath}\`` : '';
  const intent = userNotes?.trim() || '请按当前需求优化该资产并保持 XR 轻量预算。';

  if (templateId === 'script_edit') {
    if (templateId === 'asset_refactor') {
    const canonical = activeModel?.meta?.canonicalName || activeModel?.namingAudit?.suggestedFilename || 'prop_asset.glb';
    return [
      `请将已实装资产 \`@${assetPath}\` 规范重命名为 \`${canonical}\` 并同步迁移 Kotlin / Manifest 引用：`,
      '',
      '### 迁移要求',
      `- 原路径: \`${assetPath}\` (ID: \`${activeModel?.id || ''}\`)`,
      `- 目标规范名: \`${canonical}\``,
      `- 影响面说明: ${intent}`,
      '',
      '请在独立 Worktree 中完成文件重命名、Kotlin 硬编码引用更新与 `./gradlew :app:testDebugUnitTest` 验证。',
    ].join('\n');
  }

  return [
      `请修改程序化生成脚本 \`@${scriptPath}\` 来更新资产 \`@${assetPath}\`：`,
      '',
      '### 资产上下文',
      `- 目标资产: \`${assetPath}\``,
      `- 当前尺寸 / 面数: ${sizeStr} · ${trisStr}`,
      selBlock,
      snapBlock,
      '',
      '### 修改要求',
      intent,
      '',
      '完成后请重新生成 .glb，并运行 `python3 tools/asset_studio_server.py --export-catalog` 刷新索引。',
    ].filter(Boolean).join('\n');
  }

  if (templateId === 'ai_3d_gen') {
    const desc = activeModel?.meta?.description || activeModel?.meta?.displayName || activeModel?.name || '微缩空间摆件';
    if (templateId === 'asset_refactor') {
    const canonical = activeModel?.meta?.canonicalName || activeModel?.namingAudit?.suggestedFilename || 'prop_asset.glb';
    return [
      `请将已实装资产 \`@${assetPath}\` 规范重命名为 \`${canonical}\` 并同步迁移 Kotlin / Manifest 引用：`,
      '',
      '### 迁移要求',
      `- 原路径: \`${assetPath}\` (ID: \`${activeModel?.id || ''}\`)`,
      `- 目标规范名: \`${canonical}\``,
      `- 影响面说明: ${intent}`,
      '',
      '请在独立 Worktree 中完成文件重命名、Kotlin 硬编码引用更新与 `./gradlew :app:testDebugUnitTest` 验证。',
    ].join('\n');
  }

  return [
      `请使用 AI 3D（\`pico-cli tool exec pico-sgs-cli-cn\` / Rodin / Tripo）生成或重生成摆件资产：`,
      '',
      '### 空间资产规格（对齐 docs/concepts/iceberg/3d-generation-prompts.md & docs/design-system.md）',
      '- 坐标系与朝向: **Y-up、正面朝 +Z、单位米**',
      '- 物理尺度: 主摆件最长边 ≤ 0.30m（适配 0.36×0.36×0.34m Portal 洞穴 / 720dp Volumetric 容器）',
      '- 预算与材质: 面数 ≤ 15,000 tris（模块件 ≤ 4,000 tris），文件体积 ≤ 4.0 MB，推荐 `KHR_materials_unlit` 或低金属高粗糙 PBR，严禁使用 WebP 贴图',
      `- 资产描述: ${desc}`,
      snapBlock,
      '',
      '### 本次调整重点',
      intent,
    ].filter(Boolean).join('\n');
  }

  if (templateId === 'xr_manifest') {
    const bundlePath = `app/src/main/assets/artifacts/${draftManifest?.bundleDir || activeBundle?.bundleDir || 'fruit_tv_portal'}/manifest.json`;
    const enabledBehaviors = draftManifest
      ? Object.entries(draftManifest.enabled || {}).filter(([, v]) => v).map(([k]) => k).join(', ')
      : 'xr.model.glb, xr.portal.flip';
    if (templateId === 'asset_refactor') {
    const canonical = activeModel?.meta?.canonicalName || activeModel?.namingAudit?.suggestedFilename || 'prop_asset.glb';
    return [
      `请将已实装资产 \`@${assetPath}\` 规范重命名为 \`${canonical}\` 并同步迁移 Kotlin / Manifest 引用：`,
      '',
      '### 迁移要求',
      `- 原路径: \`${assetPath}\` (ID: \`${activeModel?.id || ''}\`)`,
      `- 目标规范名: \`${canonical}\``,
      `- 影响面说明: ${intent}`,
      '',
      '请在独立 Worktree 中完成文件重命名、Kotlin 硬编码引用更新与 `./gradlew :app:testDebugUnitTest` 验证。',
    ].join('\n');
  }

  return [
      `请更新 XR 摆件包契约 \`@${bundlePath}\`（遵循 \`ArtifactManifestCodec.kt\` 与 \`diorama/xrkit/*.kt\`）：`,
      '',
      `- Style: \`${draftManifest?.style || 'PORTAL_DIORAMA'}\``,
      `- 启用积木: \`${enabledBehaviors}\``,
      `- 关联模型: \`@${assetPath}\``,
      selBlock,
      '',
      '### 交互调整需求',
      intent,
      '',
      '修改后请运行 `./gradlew :app:testDebugUnitTest` 校验 `ArtifactManifestCodecTest` 全绿。',
    ].filter(Boolean).join('\n');
  }

  if (templateId === 'asset_refactor') {
    const canonical = activeModel?.meta?.canonicalName || activeModel?.namingAudit?.suggestedFilename || 'prop_asset.glb';
    return [
      `请将已实装资产 \`@${assetPath}\` 规范重命名为 \`${canonical}\` 并同步迁移 Kotlin / Manifest 引用：`,
      '',
      '### 迁移要求',
      `- 原路径: \`${assetPath}\` (ID: \`${activeModel?.id || ''}\`)`,
      `- 目标规范名: \`${canonical}\``,
      `- 影响面说明: ${intent}`,
      '',
      '请在独立 Worktree 中完成文件重命名、Kotlin 硬编码引用更新与 `./gradlew :app:testDebugUnitTest` 验证。',
    ].join('\n');
  }

  return [
    `请在 PICO 模拟器上验证资产 \`@${assetPath}\` 的实际空间渲染效果（遵循 \`app/AGENTS.md\` §3）：`,
    '',
    '1. 确认设备/模拟器在线：`pico-cli device list` / `pico-cli emulator status`',
    '2. 构建并安装 Debug APK：`./gradlew :app:assembleDebug` && `pico-cli app install app/build/outputs/apk/debug/app-debug.apk --replace`',
    '3. 启动并抓取空间截图至临时目录：`pico-cli app launch com.pico.contest.objectionxr` && `pico-cli capture screenshot --spatial --size 1920x1080 --out screenshots/_tmp/verify-studio-asset.png`',
    '4. 检查警告日志与四态：`pico-cli log --lines 100 --level W`',
    '',
    `### 重点核验项`,
    intent,
  ].join('\n');
}

export function renderAgentBridgePanel(container, state) {
  const {
    apiClient,
    activeModel,
    activeBundle,
    selection,
    snapshotPath,
    inboxTasks,
    templateId,
    userNotes,
    inboxFilter,
    draftManifest,
    onTemplateChange,
    onNotesChange,
    onCaptureSnapshot,
    onCreateTask,
    onUpdateTask,
    onFilterChange,
    onReloadTaskAsset,
    notify,
  } = state;

  const promptText = composeAgentPrompt({
    templateId,
    activeModel,
    activeBundle,
    selection,
    snapshotPath,
    userNotes,
    draftManifest,
  });

  container.innerHTML = '';

  // 1. Prompt Composer Card
  const composer = document.createElement('div');
  composer.className = 'panel-card';
  composer.innerHTML = `
    <div class="panel-card-title">
      <span>Agent 协作 Prompt 组装器</span>
      <button id="btn-snap-now" class="btn btn-sm" ${apiClient.isWritable() && activeModel ? '' : 'disabled'}>📷 截取 3D 视角</button>
    </div>
    <label class="field-label">
      <span>协作场景模板</span>
      <select id="agent-tpl-select" class="select">
        ${PROMPT_TEMPLATES.map((t) => `<option value="${t.id}" ${t.id === templateId ? 'selected' : ''}>${t.label}</option>`).join('')}
      </select>
    </label>
    ${selection
      ? `<div class="audit-row"><span>已拾取节点: <code>${escapeHtml(selection.nodeName)}</code></span><span class="mono-line">[${selection.localPoint.join(', ')}]</span></div>`
      : `<div class="card-sub">提示：在 3D 视口开启「3D 拾取」或按住 <b>Shift+点击</b> 模型表面，可注入精确节点与坐标。</div>`}
    ${snapshotPath ? `<div class="audit-row"><span>已附着快照</span><span class="mono-line">${escapeHtml(snapshotPath)}</span></div>` : ''}
    <label class="field-label">
      <span>补充修改意图</span>
      <textarea id="agent-notes-input" class="textarea" placeholder="描述你想让 Agent 调整的造型、材质、尺度或交互行为...">${escapeHtml(userNotes || '')}</textarea>
    </label>
    <pre id="agent-prompt-preview" class="code-block"></pre>
    <div style="display:flex;gap:8px;flex-wrap:wrap;">
      <button id="btn-copy-prompt" class="btn btn-primary" style="flex:1;">复制富上下文 Prompt</button>
      <button id="btn-submit-inbox" class="btn btn-amber" ${apiClient.isWritable() ? '' : 'disabled'}>投递到 Inbox</button>
    </div>
  `;
  composer.querySelector('#agent-prompt-preview').textContent = promptText;

  composer.querySelector('#agent-tpl-select').addEventListener('change', (e) => onTemplateChange(e.target.value));
  composer.querySelector('#agent-notes-input').addEventListener('input', (e) => onNotesChange(e.target.value));
  composer.querySelector('#btn-snap-now').addEventListener('click', () => onCaptureSnapshot());
  composer.querySelector('#btn-copy-prompt').addEventListener('click', async () => {
    const latest = composeAgentPrompt({
      templateId,
      activeModel,
      activeBundle,
      selection,
      snapshotPath,
      userNotes: composer.querySelector('#agent-notes-input').value,
      draftManifest,
    });
    await navigator.clipboard.writeText(latest);
    notify('已复制 Agent Prompt 到剪贴板');
  });
  composer.querySelector('#btn-submit-inbox').addEventListener('click', () => {
    const latest = composeAgentPrompt({
      templateId,
      activeModel,
      activeBundle,
      selection,
      snapshotPath,
      userNotes: composer.querySelector('#agent-notes-input').value,
      draftManifest,
    });
    onCreateTask({
      targetAssetId: activeModel?.id || activeBundle?.id || '',
      targetKind: templateId,
      sourceScript: activeModel?.inferredScripts?.[0] || activeModel?.meta?.sourceScript || '',
      linkedBundleId: activeModel?.linkedBundleId || activeBundle?.bundleId || '',
      selection: selection || null,
      snapshotPath: snapshotPath || '',
      prompt: latest,
    });
  });
  container.appendChild(composer);

  // 2. Agent Inbox Queue
  const inboxCard = document.createElement('div');
  inboxCard.className = 'panel-card';
  const filteredTasks = (inboxTasks || []).filter((t) => inboxFilter === 'all' || t.status === inboxFilter);
  inboxCard.innerHTML = `
    <div class="panel-card-title">
      <span>Agent 任务收件箱 (${filteredTasks.length})</span>
      <select id="inbox-filter-select" class="select" style="width:auto;padding:3px 8px;font-size:11px;">
        <option value="all" ${inboxFilter === 'all' ? 'selected' : ''}>全部</option>
        <option value="pending" ${inboxFilter === 'pending' ? 'selected' : ''}>pending</option>
        <option value="in_progress" ${inboxFilter === 'in_progress' ? 'selected' : ''}>in_progress</option>
        <option value="done" ${inboxFilter === 'done' ? 'selected' : ''}>done</option>
        <option value="dismissed" ${inboxFilter === 'dismissed' ? 'selected' : ''}>dismissed</option>
      </select>
    </div>
    <div id="inbox-list" style="display:flex;flex-direction:column;gap:8px;"></div>
  `;
  inboxCard.querySelector('#inbox-filter-select').addEventListener('change', (e) => onFilterChange(e.target.value));
  const listEl = inboxCard.querySelector('#inbox-list');

  if (!filteredTasks.length) {
    const empty = document.createElement('div');
    empty.className = 'empty-state';
    empty.textContent = '暂无任务记录。组装 Prompt 后点击「投递到 Inbox」即可派单给任意 Agent 会话。';
    listEl.appendChild(empty);
  } else {
    filteredTasks.forEach((task) => {
      const item = document.createElement('div');
      item.className = 'task-item';
      const badgeCls = task.status === 'done' ? 'pill-pass' : task.status === 'pending' ? 'pill-warn' : 'pill-info';
      item.innerHTML = `
        <div class="card-top">
          <span class="mono-line">${escapeHtml(task.id)}</span>
          <span class="pill ${badgeCls}">${escapeHtml(task.status)}</span>
        </div>
        <div class="mono-line">${escapeHtml(task.targetAssetId || '(全局任务)')}</div>
        <div class="card-sub" style="max-height:56px;overflow:hidden;">${escapeHtml(task.prompt)}</div>
        <div style="display:flex;flex-wrap:wrap;gap:6px;">
          <button class="btn btn-sm" data-claim>复制领单指令</button>
          ${task.targetAssetId ? `<button class="btn btn-sm" data-reload>定位资产</button>` : ''}
          ${task.status !== 'done' && apiClient.isWritable() ? `<button class="btn btn-sm btn-primary" data-done>标记完成</button>` : ''}
          ${task.status !== 'dismissed' && apiClient.isWritable() ? `<button class="btn btn-sm" data-dismiss>忽略</button>` : ''}
        </div>
      `;
      item.querySelector('[data-claim]').addEventListener('click', async () => {
        const claimCmd = `请读取 preview/agent-inbox.json 中任务 ${task.id} 并执行修改，完成后回写 status=done 与 resolutionNote。`;
        await navigator.clipboard.writeText(claimCmd);
        notify(`已复制领单指令：${task.id}`);
      });
      const reloadBtn = item.querySelector('[data-reload]');
      if (reloadBtn) reloadBtn.addEventListener('click', () => onReloadTaskAsset(task.targetAssetId));
      const doneBtn = item.querySelector('[data-done]');
      if (doneBtn) doneBtn.addEventListener('click', () => onUpdateTask(task.id, { status: 'done' }));
      const disBtn = item.querySelector('[data-dismiss]');
      if (disBtn) disBtn.addEventListener('click', () => onUpdateTask(task.id, { status: 'dismissed' }));
      listEl.appendChild(item);
    });
  }

  container.appendChild(inboxCard);
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}
