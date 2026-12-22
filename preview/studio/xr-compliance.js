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
      label: '文件体积预算',
      status: 'pass',
      value: `${sizeMB.toFixed(2)} MB`,
      detail: '符合单摆件 ≤ 4.0 MB 轻量化标准',
    });
  } else if (sizeMB <= 6.0) {
    checks.push({
      key: 'size',
      label: '文件体积预算',
      status: 'warn',
      value: `${sizeMB.toFixed(2)} MB`,
      detail: '处于 4.0–6.0 MB 警戒区，建议检查贴图分辨率',
    });
  } else {
    checks.push({
      key: 'size',
      label: '文件体积预算',
      status: 'fail',
      value: `${sizeMB.toFixed(2)} MB`,
      detail: '超过 6.0 MB 上限，建议压缩贴图或精简网格后再入包',
    });
  }

  // 2. Triangle Count Budget
  const passTri = isModularKit ? 4000 : 15000;
  const warnTri = isModularKit ? 8000 : 30000;
  if (trianglesCount <= passTri) {
    checks.push({
      key: 'tris',
      label: isModularKit ? '模块件面数 (≤4k)' : '主摆件面数 (≤15k)',
      status: 'pass',
      value: `${Math.round(trianglesCount).toLocaleString()} tris`,
      detail: `在 ${passTri.toLocaleString()} 面流畅渲染预算内`,
    });
  } else if (trianglesCount <= warnTri) {
    checks.push({
      key: 'tris',
      label: '三角面数预算',
      status: 'warn',
      value: `${Math.round(trianglesCount).toLocaleString()} tris`,
      detail: `高于推荐 ${passTri.toLocaleString()} 面，注意模拟器多灯开销`,
    });
  } else {
    checks.push({
      key: 'tris',
      label: '三角面数预算',
      status: 'fail',
      value: `${Math.round(trianglesCount).toLocaleString()} tris`,
      detail: `超出 ${warnTri.toLocaleString()} 面阈值，建议做 Decimate 减面`,
    });
  }

  // 3. Texture Format (WebP block)
  checks.push({
    key: 'texture',
    label: '贴图格式兼容',
    status: hasWebP ? 'fail' : 'pass',
    value: hasWebP ? '含 WebP' : 'PNG / JPEG / 纯色',
    detail: hasWebP
      ? '检测到 image/webp，PICO / Filament 部分版本可能解码异常，建议转为 PNG'
      : '无 WebP 风险贴图',
  });

  // 4. Pivot & Floor Alignment
  const minY = Number(boundsMin[1] ?? 0);
  const maxY = Number(boundsMax[1] ?? 0);
  const midY = (minY + maxY) * 0.5;
  const spanY = Math.max(0.0001, sizeMeters[1] ?? (maxY - minY));
  let pivotDetail = '';
  let pivotStatus = 'pass';
  if (Math.abs(minY) <= Math.max(0.015, spanY * 0.06)) {
    pivotDetail = `底面贴地对齐 (min.y=${minY.toFixed(3)}m)`;
  } else if (Math.abs(midY) <= Math.max(0.02, spanY * 0.08)) {
    pivotDetail = `几何居中 Pivot (center.y=${midY.toFixed(3)}m)`;
  } else if (Math.abs(maxY) <= 0.015) {
    pivotStatus = 'warn';
    pivotDetail = `顶面对齐 (max.y=${maxY.toFixed(3)}m)，注意摆件悬浮高度`;
  } else {
    pivotStatus = 'warn';
    pivotDetail = `Pivot 偏离地面/中心 (min.y=${minY.toFixed(3)}m)，建议使用 posZ/posY 微调`;
  }
  checks.push({
    key: 'pivot',
    label: '轴心点 Pivot 对齐',
    status: pivotStatus,
    value: `minY ${minY.toFixed(3)}m`,
    detail: pivotDetail,
  });

  // 5. Material Hint (Unlit / DoubleSided)
  checks.push({
    key: 'material',
    label: '材质管线特征',
    status: 'pass',
    value: hasUnlit ? 'KHR_materials_unlit' : 'Standard PBR',
    detail: hasDoubleSided
      ? '包含 doubleSided 双面材质，适合薄片雪枝/叶片'
      : '常规单面裁剪，渲染开销友好',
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
    label: '原生米制尺度适配',
    status: nativeFitsPortal ? 'pass' : 'warn',
    value: `${sx.toFixed(2)}×${sy.toFixed(2)}×${sz.toFixed(2)}m`,
    detail: nativeFitsPortal
      ? '原生尺寸可直接放入 0.36m 传送门'
      : `将由 GlbModelBehavior 按 bounds(${recommendedBounds.boundsX}, ${recommendedBounds.boundsY}, ${recommendedBounds.boundsZ}) 自动缩放`,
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
