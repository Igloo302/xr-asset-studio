/**
 * Deterministic XR Asset Compliance Auditor
 * Aligned with docs/design-system.md (0.36x0.36x0.34m portal, 0.42m frame, 720dp container)
 * and GlbModelBehavior.kt bounds/pivot conventions.
 */

export function evaluateXrCompliance(metrics) {
  const {
    fileSizeBytes = 0,
    trianglesCount = 0,
    hasWebP = false,
    hasUnlit = false,
    hasDoubleSided = false,
    boundsMin = [0, 0, 0],
    boundsMax = [0, 0, 0],
    sizeMeters = [0, 0, 0],
    isModularKit = false,
  } = metrics || {};

  const sizeMB = fileSizeBytes / (1024 * 1024);
  const checks = [];

  // 1. File Size Budget (<= 4 MB pass, 4..6 MB warn, > 6 MB fail)
  if (sizeMB <= 4.0) {
    checks.push({
      key: 'size',
      label: '文件体积 (≤ 4 MB)',
      status: 'pass',
      value: `${sizeMB.toFixed(2)} MB`,
      detail: '符合单资产 ≤ 4.0 MB 预算',
    });
  } else if (sizeMB <= 6.0) {
    checks.push({
      key: 'size',
      label: '文件体积 (≤ 4 MB)',
      status: 'warn',
      value: `${sizeMB.toFixed(2)} MB`,
      detail: '处于 4.0–6.0 MB 告警区，建议压缩贴图',
    });
  } else {
    checks.push({
      key: 'size',
      label: '文件体积 (≤ 4 MB)',
      status: 'fail',
      value: `${sizeMB.toFixed(2)} MB`,
      detail: '超过 6.0 MB 上限，建议压缩贴图或减面后导出',
    });
  }

  // 2. Triangle Count Budget
  const passTri = isModularKit ? 4000 : 15000;
  const warnTri = isModularKit ? 8000 : 30000;
  if (trianglesCount <= passTri) {
    checks.push({
      key: 'tris',
      label: isModularKit ? '三角面数预算 (≤ 4k)' : '三角面数预算 (≤ 15k)',
      status: 'pass',
      value: `${Math.round(trianglesCount).toLocaleString()} tris`,
      detail: `位于 ${passTri.toLocaleString()} 面流畅渲染预算内`,
    });
  } else if (trianglesCount <= warnTri) {
    checks.push({
      key: 'tris',
      label: '三角面数预算',
      status: 'warn',
      value: `${Math.round(trianglesCount).toLocaleString()} tris`,
      detail: `高于推荐 ${passTri.toLocaleString()} 面，注意多光源开销`,
    });
  } else {
    checks.push({
      key: 'tris',
      label: '三角面数预算',
      status: 'fail',
      value: `${Math.round(trianglesCount).toLocaleString()} tris`,
      detail: `超出 ${warnTri.toLocaleString()} 面阈值，建议减面 (Decimate)`,
    });
  }

  // 3. Texture Format (WebP block)
  checks.push({
    key: 'texture',
    label: '贴图格式 (禁 WebP)',
    status: hasWebP ? 'fail' : 'pass',
    value: hasWebP ? '含 WebP' : 'PNG / JPEG / 纯色',
    detail: hasWebP
      ? '检测到 image/webp，PICO / Filament 部分版本解码异常，请转为 PNG'
      : '无 WebP 贴图风险',
  });

  // 4. Pivot & Floor Alignment
  const minY = Number(boundsMin[1] ?? 0);
  const maxY = Number(boundsMax[1] ?? 0);
  const midY = (minY + maxY) * 0.5;
  const spanY = Math.max(0.0001, sizeMeters[1] ?? (maxY - minY));
  let pivotDetail = '';
  let pivotStatus = 'pass';
  if (Math.abs(minY) <= Math.max(0.015, spanY * 0.06)) {
    pivotDetail = `底面贴地 (min.y=${minY.toFixed(3)}m)`;
  } else if (Math.abs(midY) <= Math.max(0.02, spanY * 0.08)) {
    pivotDetail = `中心对齐 (center.y=${midY.toFixed(3)}m)`;
  } else if (Math.abs(maxY) <= 0.015) {
    pivotStatus = 'warn';
    pivotDetail = `顶面对齐 (max.y=${maxY.toFixed(3)}m)，注意摆放高度`;
  } else {
    pivotStatus = 'warn';
    pivotDetail = `轴心点 (Pivot) 偏离地面或中心 (min.y=${minY.toFixed(3)}m)`;
  }
  checks.push({
    key: 'pivot',
    label: '轴心点 (Pivot)',
    status: pivotStatus,
    value: `minY ${minY.toFixed(3)}m`,
    detail: pivotDetail,
  });

  // 5. Material Hint (Unlit / DoubleSided)
  checks.push({
    key: 'material',
    label: '材质着色 (Shader)',
    status: 'pass',
    value: hasUnlit ? 'Unlit' : 'Standard PBR',
    detail: hasDoubleSided
      ? '含双面材质 (doubleSided)，适合叶片等薄片网格'
      : '单面剔除，渲染开销友好',
  });

  // 6. Recommended Portal Cavity Bounds (0.30 x 0.24 x 0.30 m safe cavity)
  const sx = Math.max(0.0001, Number(sizeMeters[0] ?? 0));
  const sy = Math.max(0.0001, Number(sizeMeters[1] ?? 0));
  const sz = Math.max(0.0001, Number(sizeMeters[2] ?? 0));
  const maxSpan = Math.max(sx, sy, sz);
  const fitRatio = Math.min(0.30 / sx, 0.24 / sy, 0.30 / sz);
  const recommendedBounds = {
    boundsX: Number(Math.max(0.04, sx * fitRatio).toFixed(3)),
    boundsY: Number(Math.max(0.04, sy * fitRatio).toFixed(3)),
    boundsZ: Number(Math.max(0.04, sz * fitRatio).toFixed(3)),
  };

  const nativeFitsPortal = sx <= 0.36 && sy <= 0.34 && sz <= 0.36 && maxSpan >= 0.03;
  checks.push({
    key: 'scale',
    label: '米制尺寸 (Bounds)',
    status: nativeFitsPortal ? 'pass' : 'warn',
    value: `${sx.toFixed(2)}×${sy.toFixed(2)}×${sz.toFixed(2)}m`,
    detail: nativeFitsPortal
      ? '原生尺寸可放入 Portal 空间 (0.36m)'
      : `运行时将按 bounds(${recommendedBounds.boundsX}, ${recommendedBounds.boundsY}, ${recommendedBounds.boundsZ}) 自动缩放`,
  });

  const overall = checks.some((c) => c.status === 'fail')
    ? 'fail'
    : checks.some((c) => c.status === 'warn')
      ? 'warn'
      : 'pass';

  return {
    overall,
    checks,
    recommendedBounds,
    fitScaleFactor: Number(fitRatio.toFixed(4)),
  };
}
