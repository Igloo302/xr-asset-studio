import fs from 'fs';
import path from 'path';
import * as THREE from 'three';
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';
import { PNG } from 'pngjs';

if (typeof globalThis.FileReader === 'undefined') {
  globalThis.FileReader = class FileReader {
    readAsArrayBuffer(blob) {
      blob.arrayBuffer().then((buf) => {
        this.result = buf;
        if (this.onloadend) this.onloadend({ target: this });
        if (this.onload) this.onload({ target: this });
      });
    }
    readAsDataURL(blob) {
      blob.arrayBuffer().then((buf) => {
        const b64 = Buffer.from(buf).toString('base64');
        this.result = `data:${blob.type || 'application/octet-stream'};base64,${b64}`;
        if (this.onloadend) this.onloadend({ target: this });
        if (this.onload) this.onload({ target: this });
      });
    }
  };
}

const CLIMATE = (2026 - 1920) / 160; // 0.6625

function hash2JS(x, y) {
  const s = Math.sin(x * 127.1 + y * 311.7) * 43758.5453123;
  return s - Math.floor(s);
}
function noise2JS(x, y) {
  const ix = Math.floor(x), iy = Math.floor(y);
  const fx = x - ix, fy = y - iy;
  const ux = fx * fx * (3 - 2 * fx), uy = fy * fy * (3 - 2 * fy);
  return THREE.MathUtils.lerp(
    THREE.MathUtils.lerp(hash2JS(ix, iy), hash2JS(ix + 1, iy), ux),
    THREE.MathUtils.lerp(hash2JS(ix, iy + 1), hash2JS(ix + 1, iy + 1), ux),
    uy
  );
}
function fbm2JS(x, y) {
  let v = 0, a = 0.5;
  for (let i = 0; i < 4; i++) {
    v += a * noise2JS(x, y);
    const nx = x * 0.8 + y * 0.6;
    const ny = -x * 0.6 + y * 0.8;
    x = nx * 2.05; y = ny * 2.05;
    a *= 0.5;
  }
  return v;
}
function evalTerrainHeightJS(x, z, climate = CLIMATE) {
  const r = Math.hypot(x, z);
  const mask = Math.max(0, 1 - THREE.MathUtils.smoothstep(r, 0.085, 0.135));
  const mainPeak = Math.exp(-((x + 0.028) * (x + 0.028) + (z + 0.026) * (z + 0.026)) / 0.0024) * 0.118;
  const ridgePeak = Math.exp(-((x - 0.042) * (x - 0.042) + (z + 0.018) * (z + 0.018)) / 0.0018) * 0.074;
  const bearShelf = Math.exp(-((x - 0.046) * (x - 0.046) + (z - 0.032) * (z - 0.032)) / 0.0015) * 0.032;
  const penguinShelf = Math.exp(-((x + 0.042) * (x + 0.042) + (z - 0.040) * (z - 0.040)) / 0.0014) * 0.024;
  const lakeBowl = Math.exp(-((x - 0.004) * (x - 0.004) + (z - 0.024) * (z - 0.024)) / 0.0022) * 0.042;
  const detail = (fbm2JS(x * 22.0 + 3.1, z * 22.0 + 1.7) - 0.5) * 0.022;
  const meltScale = THREE.MathUtils.lerp(1.12, 0.66, climate);
  const raw = (mainPeak + ridgePeak + bearShelf + penguinShelf + detail * 0.7) * meltScale - lakeBowl;
  return (raw * mask - 0.010 * (1 - mask));
}

function createPngTexture(width, height, pixelFn) {
  const png = new PNG({ width, height });
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const [r, g, b, a] = pixelFn(x, y, width, height);
      const idx = (width * y + x) << 2;
      png.data[idx] = Math.max(0, Math.min(255, Math.round(r * 255)));
      png.data[idx + 1] = Math.max(0, Math.min(255, Math.round(g * 255)));
      png.data[idx + 2] = Math.max(0, Math.min(255, Math.round(b * 255)));
      png.data[idx + 3] = Math.max(0, Math.min(255, Math.round(a * 255)));
    }
  }
  const pngBuffer = PNG.sync.write(png);
  const tex = new THREE.DataTexture(new Uint8Array(png.data), width, height, THREE.RGBAFormat);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.flipY = false;
  tex.needsUpdate = true;
  tex.userData._pngBuffer = pngBuffer;
  return tex;
}

function makeGroupedMesh(geo, materials, bucketFn) {
  const nonIndexed = geo.index ? geo.toNonIndexed() : geo.clone();
  nonIndexed.computeVertexNormals();
  const pos = nonIndexed.attributes.position;
  const norm = nonIndexed.attributes.normal;
  const triCount = pos.count / 3;
  const buckets = materials.map(() => ({ pos: [], norm: [], uv: [] }));
  const uvAttr = nonIndexed.attributes.uv;
  const p = new THREE.Vector3(), n = new THREE.Vector3();

  for (let t = 0; t < triCount; t++) {
    const i0 = t * 3, i1 = i0 + 1, i2 = i0 + 2;
    p.set(
      (pos.getX(i0) + pos.getX(i1) + pos.getX(i2)) / 3,
      (pos.getY(i0) + pos.getY(i1) + pos.getY(i2)) / 3,
      (pos.getZ(i0) + pos.getZ(i1) + pos.getZ(i2)) / 3
    );
    n.set(
      (norm.getX(i0) + norm.getX(i1) + norm.getX(i2)) / 3,
      (norm.getY(i0) + norm.getY(i1) + norm.getY(i2)) / 3,
      (norm.getZ(i0) + norm.getZ(i1) + norm.getZ(i2)) / 3
    ).normalize();
    const bIdx = Math.max(0, Math.min(materials.length - 1, bucketFn(p, n)));
    const b = buckets[bIdx];
    for (const vi of [i0, i1, i2]) {
      b.pos.push(pos.getX(vi), pos.getY(vi), pos.getZ(vi));
      b.norm.push(norm.getX(vi), norm.getY(vi), norm.getZ(vi));
      if (uvAttr) b.uv.push(uvAttr.getX(vi), uvAttr.getY(vi));
      else b.uv.push(0.5, 0.5);
    }
  }

  const group = new THREE.Group();
  buckets.forEach((b, idx) => {
    if (b.pos.length === 0) return;
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(b.pos, 3));
    g.setAttribute('normal', new THREE.Float32BufferAttribute(b.norm, 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute(b.uv, 2));
    group.add(new THREE.Mesh(g, materials[idx]));
  });
  return group;
}

const matPainterly = (hex, roughness = 0.72, emissiveLift = 0.42, extra = {}) =>
  new THREE.MeshStandardMaterial({
    color: hex,
    emissive: hex,
    emissiveIntensity: emissiveLift,
    roughness,
    metalness: 0.0,
    ...extra,
  });

function buildDesktopScene() {
  const desktopGroup = new THREE.Group();
  desktopGroup.name = 'desktop_glacier_diorama';

  // 1. glacier_main_peak (smooth radial grid)
  {
    const rings = 48, segs = 96, maxR = 0.122;
    const positions = [], uvs = [], indices = [];
    for (let ir = 0; ir <= rings; ir++) {
      const r = (ir / rings) * maxR;
      for (let is = 0; is <= segs; is++) {
        const ang = (is / segs) * Math.PI * 2;
        const x = Math.cos(ang) * r;
        const z = Math.sin(ang) * r;
        const y = evalTerrainHeightJS(x, z, CLIMATE);
        positions.push(x, y, z);
        uvs.push((x + maxR) / (maxR * 2), (z + maxR) / (maxR * 2));
      }
    }
    const stride = segs + 1;
    for (let ir = 0; ir < rings; ir++) {
      for (let is = 0; is < segs; is++) {
        const a = ir * stride + is;
        const b = a + 1;
        const c = a + stride;
        const d = c + 1;
        indices.push(a, c, b, b, c, d);
      }
    }
    const terrainGeo = new THREE.BufferGeometry();
    terrainGeo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
    terrainGeo.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
    terrainGeo.setIndex(indices);
    terrainGeo.computeVertexNormals();

    const L = new THREE.Vector3(-0.62, 0.76, 0.38).normalize();
    const terrainTex = createPngTexture(512, 512, (px, py, w, h) => {
      const x = (px / (w - 1)) * (maxR * 2) - maxR;
      const z = (py / (h - 1)) * (maxR * 2) - maxR;
      const rDist = Math.hypot(x, z);
      const eps = 0.0028;
      const y0 = evalTerrainHeightJS(x, z, CLIMATE);
      const hx = evalTerrainHeightJS(x + eps, z, CLIMATE);
      const hz = evalTerrainHeightJS(x, z + eps, CLIMATE);
      const N = new THREE.Vector3(y0 - hx, eps, y0 - hz).normalize();
      const ndl = Math.max(0, N.dot(L));
      const grain = fbm2JS(x * 55 + 2.3, z * 55 + 1.1);
      const snowCover = THREE.MathUtils.smoothstep(N.y + (grain - 0.5) * 0.14 - CLIMATE * 0.10, 0.38, 0.74);

      const iceR = THREE.MathUtils.lerp(0.68, 0.84, 0.35 + ndl * 0.65);
      const iceG = THREE.MathUtils.lerp(0.90, 0.96, 0.35 + ndl * 0.65);
      const iceB = THREE.MathUtils.lerp(0.93, 0.98, 0.35 + ndl * 0.65);

      const snowR = THREE.MathUtils.lerp(0.91, 0.99, 0.35 + ndl * 0.65);
      const snowG = THREE.MathUtils.lerp(0.95, 0.99, 0.35 + ndl * 0.65);
      const snowB = THREE.MathUtils.lerp(0.97, 0.98, 0.35 + ndl * 0.65);

      let r = THREE.MathUtils.lerp(iceR, snowR, snowCover);
      let g = THREE.MathUtils.lerp(iceG, snowG, snowCover);
      let b = THREE.MathUtils.lerp(iceB, snowB, snowCover);

      const wetShore = 1.0 - THREE.MathUtils.smoothstep(y0, -0.006, 0.014);
      r = THREE.MathUtils.lerp(r, 0.72, wetShore * 0.40);
      g = THREE.MathUtils.lerp(g, 0.90, wetShore * 0.40);
      b = THREE.MathUtils.lerp(b, 0.93, wetShore * 0.40);

      const edgeAlpha = 1.0 - THREE.MathUtils.smoothstep(rDist, maxR - 0.009, maxR);
      return [r, g, b, edgeAlpha];
    });

    const terrainMesh = new THREE.Mesh(
      terrainGeo,
      new THREE.MeshStandardMaterial({
        map: terrainTex,
        emissive: '#ffffff',
        emissiveIntensity: 0.48,
        roughness: 0.78,
        metalness: 0.0,
        transparent: true,
        side: THREE.DoubleSide,
      })
    );
    terrainMesh.userData._emissiveMapSameAsBase = true;
    terrainMesh.name = 'glacier_main_peak';
    desktopGroup.add(terrainMesh);
  }

  // 2. underwater_ice_root
  {
    const geo = new THREE.CylinderGeometry(0.118, 0.010, 0.128, 64, 20, false);
    geo.translate(0, -0.068, 0);
    const pos = geo.attributes.position;
    const xzScale = THREE.MathUtils.lerp(1.06, 0.72, CLIMATE);
    const yScale = THREE.MathUtils.lerp(1.06, 0.74, CLIMATE);
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i), y = pos.getY(i), z = pos.getZ(i);
      const ang = Math.atan2(z, x);
      const wave = 1.0 + 0.12 * Math.sin(ang * 3.0 + y * 28.0) + 0.07 * Math.cos(ang * 5.0 - y * 36.0);
      pos.setXYZ(i, x * wave * xzScale, y * yScale, z * wave * xzScale);
    }
    geo.computeVertexNormals();
    const rootTex = createPngTexture(32, 128, (_px, py, _w, h) => {
      const depth = py / (h - 1);
      const r = THREE.MathUtils.lerp(0.76, 0.62, depth);
      const g = THREE.MathUtils.lerp(0.92, 0.86, depth);
      const b = THREE.MathUtils.lerp(0.96, 0.93, depth);
      return [r, g, b, 0.88];
    });
    const mesh = new THREE.Mesh(
      geo,
      new THREE.MeshStandardMaterial({
        map: rootTex,
        emissive: '#ffffff',
        emissiveIntensity: 0.42,
        roughness: 0.45,
        metalness: 0.0,
        transparent: true,
        opacity: 0.86,
      })
    );
    mesh.userData._emissiveMapSameAsBase = true;
    mesh.name = 'underwater_ice_root';
    desktopGroup.add(mesh);
  }

  // 3. ice_lake_water (softer outer edge foam without bright ring)
  {
    const lakeGeo = new THREE.CircleGeometry(0.118, 64);
    lakeGeo.rotateX(-Math.PI / 2);
    const lakeTex = createPngTexture(256, 256, (px, py, w, h) => {
      const lx = ((px / (w - 1)) * 2 - 1) * 0.118;
      const lz = ((py / (h - 1)) * 2 - 1) * 0.118;
      const ux = lx * 42.0, uz = lz * 42.0;
      const c1 = Math.sin(ux + Math.sin(uz * 0.9)) * Math.cos(uz);
      const c2 = Math.cos(ux * 1.3) * Math.sin(uz * 1.2);
      const caustic = THREE.MathUtils.smoothstep((c1 + c2) * 0.25 + 0.5, 0.35, 0.95);
      const radial = Math.hypot(lx, lz);
      const foam = THREE.MathUtils.smoothstep(radial, 0.085, 0.114) * (0.45 + 0.25 * Math.sin(Math.atan2(lz, lx) * 14.0));
      let r = THREE.MathUtils.lerp(0.64, 0.78, caustic * 0.65);
      let g = THREE.MathUtils.lerp(0.88, 0.95, caustic * 0.65);
      let b = THREE.MathUtils.lerp(0.92, 0.96, caustic * 0.65);
      r = THREE.MathUtils.lerp(r, 0.92, foam * 0.40);
      g = THREE.MathUtils.lerp(g, 0.97, foam * 0.40);
      b = THREE.MathUtils.lerp(b, 0.98, foam * 0.40);
      const alpha = (1.0 - THREE.MathUtils.smoothstep(radial, 0.104, 0.118)) * 0.76;
      return [r, g, b, alpha];
    });
    const lakeMesh = new THREE.Mesh(
      lakeGeo,
      new THREE.MeshStandardMaterial({
        map: lakeTex,
        emissive: '#ffffff',
        emissiveIntensity: 0.40,
        roughness: 0.22,
        metalness: 0.0,
        transparent: true,
      })
    );
    lakeMesh.userData._emissiveMapSameAsBase = true;
    lakeMesh.name = 'ice_lake_water';
    lakeMesh.position.y = THREE.MathUtils.lerp(-0.008, 0.012, CLIMATE);
    desktopGroup.add(lakeMesh);
  }

  // 4. floating_floes
  {
    const floesGroup = new THREE.Group();
    floesGroup.name = 'floating_floes';
    const floeMat = matPainterly('#f4f9fa', 0.65, 0.50);
    [
      [-0.025, 0.002, 0.070, 0.016, 0.2],
      [0.032, 0.002, 0.064, 0.013, -0.5],
      [0.068, 0.002, 0.006, 0.014, 0.8],
    ].forEach(([x, y, z, s, rot], idx) => {
      const fg = new THREE.CylinderGeometry(s, s * 0.82, 0.007, 7);
      const fm = new THREE.Mesh(fg, floeMat);
      fm.name = `floating_floe_${idx}`;
      fm.position.set(x, y, z);
      fm.rotation.y = rot;
      floesGroup.add(fm);
    });
    desktopGroup.add(floesGroup);
  }

  // 5. baby_penguin
  {
    const root = new THREE.Group();
    root.name = 'baby_penguin';
    const mBack = matPainterly('#6b839b', 0.72, 0.40);
    const mBelly = matPainterly('#fbf8f1', 0.72, 0.52);
    const mOrange = matPainterly('#f0b65a', 0.55, 0.45);
    const mEye = matPainterly('#232028', 0.25, 0.05);
    const mDot = matPainterly('#ffffff', 0.2, 0.8);

    const bodyPts = [
      new THREE.Vector2(0.000, 0.0008), new THREE.Vector2(0.0095, 0.0018),
      new THREE.Vector2(0.0145, 0.0055), new THREE.Vector2(0.0172, 0.0110),
      new THREE.Vector2(0.0176, 0.0168), new THREE.Vector2(0.0162, 0.0225),
      new THREE.Vector2(0.0144, 0.0272), new THREE.Vector2(0.0132, 0.0305),
      new THREE.Vector2(0.000, 0.0315),
    ];
    const bodyGeo = new THREE.LatheGeometry(bodyPts, 32);
    bodyGeo.rotateY(-Math.PI / 2);
    const bodyGroup = makeGroupedMesh(bodyGeo, [mBack, mBelly], (p) => (p.z > 0.003 && Math.abs(p.x) < 0.0125 ? 1 : 0));
    bodyGroup.name = 'penguin_body';
    root.add(bodyGroup);

    [-1, 1].forEach((side) => {
      const footGeo = new THREE.SphereGeometry(0.0046, 14, 10);
      footGeo.scale(0.95, 0.34, 1.38);
      const foot = new THREE.Mesh(footGeo, mOrange);
      foot.position.set(side * 0.0068, 0.0016, 0.0065);
      foot.rotation.y = side * -0.18;
      bodyGroup.add(foot);
    });

    const headGroup = new THREE.Group();
    headGroup.name = 'penguin_head';
    headGroup.position.set(0, 0.028, 0);
    const headPts = [
      new THREE.Vector2(0.000, -0.002), new THREE.Vector2(0.0132, -0.0005),
      new THREE.Vector2(0.0146, 0.0055), new THREE.Vector2(0.0144, 0.0110),
      new THREE.Vector2(0.0124, 0.0165), new THREE.Vector2(0.0082, 0.0205),
      new THREE.Vector2(0.0035, 0.0222), new THREE.Vector2(0.000, 0.0226),
    ];
    const headGeo = new THREE.LatheGeometry(headPts, 32);
    headGeo.rotateY(-Math.PI / 2);
    headGroup.add(makeGroupedMesh(headGeo, [mBack, mBelly], (p) => (p.z > 0.004 && p.y < 0.015 ? 1 : 0)));

    [-1, 1].forEach((side) => {
      const eye = new THREE.Mesh(new THREE.SphereGeometry(0.0018, 12, 10), mEye);
      eye.position.set(side * 0.0066, 0.010, 0.0124);
      headGroup.add(eye);
      const dot = new THREE.Mesh(new THREE.SphereGeometry(0.00055, 8, 8), mDot);
      dot.position.set(side * 0.0062, 0.0106, 0.0140);
      headGroup.add(dot);
    });

    const beakGeo = new THREE.ConeGeometry(0.0028, 0.0046, 14);
    beakGeo.rotateX(Math.PI / 2);
    beakGeo.scale(1.15, 0.78, 1.0);
    const beak = new THREE.Mesh(beakGeo, mOrange);
    beak.position.set(0, 0.0085, 0.0155);
    headGroup.add(beak);
    root.add(headGroup);

    [-1, 1].forEach((side) => {
      const wingPivot = new THREE.Group();
      wingPivot.name = side < 0 ? 'penguin_wing_l' : 'penguin_wing_r';
      wingPivot.position.set(side * 0.0145, 0.0235, 0.001);
      const wingGeo = new THREE.SphereGeometry(0.0064, 14, 10);
      wingGeo.scale(0.45, 1.45, 0.72);
      wingGeo.translate(side * 0.0018, -0.007, 0);
      const wingMesh = new THREE.Mesh(wingGeo, mBack);
      wingMesh.rotation.z = side * 0.42;
      wingPivot.add(wingMesh);
      root.add(wingPivot);
    });

    const box = new THREE.Box3().setFromObject(root);
    root.scale.setScalar(0.048 / (box.max.y - box.min.y));
    root.updateMatrixWorld(true);
    const scaledBox = new THREE.Box3().setFromObject(root);
    const penguinX = -0.042, penguinZ = 0.040;
    const penguinBaseY = evalTerrainHeightJS(penguinX, penguinZ, CLIMATE) - 0.002;
    root.position.set(penguinX, penguinBaseY - scaledBox.min.y, penguinZ);
    root.rotation.y = 0.42;
    desktopGroup.add(root);
  }

  // 6. polar_bear_cub
  {
    const root = new THREE.Group();
    root.name = 'polar_bear_cub';
    const mFur = matPainterly('#fcf9f2', 0.78, 0.56);
    const mSnout = matPainterly('#ffffff', 0.72, 0.58);
    const mDark = matPainterly('#332c32', 0.28, 0.05);

    const torsoGeo = new THREE.SphereGeometry(0.019, 22, 16);
    torsoGeo.scale(0.98, 1.08, 1.06);
    torsoGeo.translate(0, 0.0185, -0.002);
    root.add(new THREE.Mesh(torsoGeo, mFur));

    [-1, 1].forEach((side) => {
      const legGeo = new THREE.CapsuleGeometry(0.0058, 0.014, 6, 12);
      legGeo.translate(0, 0.009, 0);
      const leg = new THREE.Mesh(legGeo, mFur);
      leg.position.set(side * 0.0095, 0.002, 0.0110);
      leg.rotation.x = 0.12;
      root.add(leg);

      const hindGeo = new THREE.SphereGeometry(0.0085, 14, 10);
      hindGeo.scale(0.82, 0.82, 1.32);
      const hind = new THREE.Mesh(hindGeo, mFur);
      hind.position.set(side * 0.0155, 0.0072, 0.005);
      hind.rotation.y = side * 0.36;
      root.add(hind);
    });

    const headGroup = new THREE.Group();
    headGroup.name = 'bear_head';
    headGroup.position.set(0, 0.0315, 0.003);

    const headGeo = new THREE.SphereGeometry(0.0168, 22, 16);
    headGeo.scale(1.06, 0.96, 1.04);
    headGeo.translate(0, 0.0115, 0.002);
    headGroup.add(new THREE.Mesh(headGeo, mFur));

    const snoutGeo = new THREE.SphereGeometry(0.0080, 16, 12);
    snoutGeo.scale(1.06, 0.85, 1.06);
    const snout = new THREE.Mesh(snoutGeo, mSnout);
    snout.position.set(0, 0.0085, 0.0150);
    headGroup.add(snout);

    const noseGeo = new THREE.SphereGeometry(0.0025, 10, 10);
    noseGeo.scale(1.25, 0.9, 0.85);
    const nose = new THREE.Mesh(noseGeo, mDark);
    nose.position.set(0, 0.0108, 0.0226);
    headGroup.add(nose);

    [-1, 1].forEach((side) => {
      const eye = new THREE.Mesh(new THREE.SphereGeometry(0.0017, 10, 10), mDark);
      eye.position.set(side * 0.0075, 0.0132, 0.0165);
      headGroup.add(eye);

      const earGeo = new THREE.SphereGeometry(0.0046, 12, 10);
      earGeo.scale(1.0, 1.0, 0.62);
      const ear = new THREE.Mesh(earGeo, mFur);
      ear.position.set(side * 0.0128, 0.0238, -0.001);
      ear.rotation.z = side * -0.35;
      headGroup.add(ear);
    });
    root.add(headGroup);

    const box = new THREE.Box3().setFromObject(root);
    root.scale.setScalar(0.056 / (box.max.y - box.min.y));
    root.updateMatrixWorld(true);
    const scaledBox = new THREE.Box3().setFromObject(root);
    const bearX = 0.046, bearZ = 0.032;
    const bearBaseY = evalTerrainHeightJS(bearX, bearZ, CLIMATE) - 0.002;
    root.position.set(bearX, bearBaseY - scaledBox.min.y, bearZ);
    root.rotation.y = -0.45;
    desktopGroup.add(root);
  }

  // 7. lighthouse_cottage + ultra-soft feathered beam cone
  {
    const lh = new THREE.Group();
    lh.name = 'lighthouse_cottage';
    const lhX = 0.042, lhZ = -0.016;
    const lhBaseY = evalTerrainHeightJS(lhX, lhZ, CLIMATE) - 0.002;
    lh.position.set(lhX, lhBaseY, lhZ);
    lh.rotation.y = -0.32;

    const towerGeo = new THREE.CylinderGeometry(0.0042, 0.0062, 0.032, 18, 10);
    towerGeo.translate(0, 0.016, 0);
    lh.add(
      makeGroupedMesh(
        towerGeo,
        [matPainterly('#faf6ee', 0.65, 0.50), matPainterly('#d9685c', 0.65, 0.42)],
        (p) => (Math.floor((p.y / 0.032) * 5) % 2 === 0 ? 0 : 1)
      )
    );

    const lanternRoomGeo = new THREE.CylinderGeometry(0.0048, 0.0048, 0.0055, 16);
    lanternRoomGeo.translate(0, 0.0345, 0);
    lh.add(new THREE.Mesh(lanternRoomGeo, matPainterly('#ffebb2', 0.3, 0.85)));

    const capGeo = new THREE.ConeGeometry(0.0058, 0.0065, 16);
    capGeo.translate(0, 0.0405, 0);
    lh.add(new THREE.Mesh(capGeo, matPainterly('#455b70', 0.6, 0.30)));

    const beaconPivot = new THREE.Group();
    beaconPivot.name = 'beacon_pivot';
    beaconPivot.position.set(0, 0.0345, 0);
    const beamConeGeo = new THREE.ConeGeometry(0.022, 0.085, 24, 1, true);
    beamConeGeo.translate(0, -0.0425, 0);
    beamConeGeo.rotateX(Math.PI / 2);

    // Smooth fade to zero well before the far rim so there's no hard cutoff arc
    const beamTex = createPngTexture(32, 128, (_px, py, _w, h) => {
      const v = 1.0 - py / (h - 1); // 1 near tip -> 0 at far open edge
      const fade = Math.pow(Math.max(0, (v - 0.12) / 0.88), 2.4) * 0.28;
      return [1.0, 0.96, 0.80, fade];
    });
    const beamMesh = new THREE.Mesh(
      beamConeGeo,
      new THREE.MeshStandardMaterial({
        map: beamTex,
        emissive: '#fff4cc',
        emissiveIntensity: 0.8,
        transparent: true,
        side: THREE.DoubleSide,
        roughness: 1.0,
        depthWrite: false,
      })
    );
    beamMesh.userData._emissiveMapSameAsBase = true;
    beamMesh.name = 'beacon_beam';
    beaconPivot.add(beamMesh);
    lh.add(beaconPivot);

    const cottageGeo = new THREE.BoxGeometry(0.016, 0.011, 0.014);
    cottageGeo.translate(0.011, 0.0055, 0.004);
    lh.add(new THREE.Mesh(cottageGeo, matPainterly('#efe6d8', 0.72, 0.48)));

    const roofGeo = new THREE.ConeGeometry(0.0135, 0.009, 4);
    roofGeo.rotateY(Math.PI / 4);
    roofGeo.translate(0.011, 0.0155, 0.004);
    lh.add(makeGroupedMesh(roofGeo, [matPainterly('#7d6555', 0.7, 0.35), matPainterly('#fbf9f3', 0.7, 0.55)], (_p, n) => (n.y > 0.4 ? 1 : 0)));

    const chimneyGeo = new THREE.CylinderGeometry(0.0014, 0.0016, 0.007, 8);
    chimneyGeo.translate(0.015, 0.0185, 0.001);
    lh.add(new THREE.Mesh(chimneyGeo, matPainterly('#8b7266', 0.72, 0.35)));

    const winGroup = new THREE.Group();
    winGroup.name = 'warm_windows';
    const winMat = matPainterly('#ffcf6e', 0.25, 1.1);
    [[-0.002, 0.0055, 0.0112], [0.014, 0.0055, 0.0112]].forEach(([wx, wy, wz]) => {
      const wMesh = new THREE.Mesh(new THREE.BoxGeometry(0.0036, 0.0042, 0.0008), winMat);
      wMesh.position.set(wx + 0.007, wy, wz);
      winGroup.add(wMesh);
    });
    lh.add(winGroup);
    desktopGroup.add(lh);
  }

  // 8. pier_and_boat
  {
    const pier = new THREE.Group();
    pier.name = 'pier_and_boat';
    pier.position.set(0.006, 0.0, 0.064);
    const mWoodA = matPainterly('#a68262', 0.72, 0.38);
    const mWoodB = matPainterly('#bc9876', 0.72, 0.38);
    const mPost = matPainterly('#806046', 0.75, 0.35);

    for (let i = 0; i < 6; i++) {
      const plankGeo = new THREE.BoxGeometry(0.015, 0.0016, 0.0036);
      plankGeo.translate(0, 0.004, -i * 0.0045);
      pier.add(new THREE.Mesh(plankGeo, i % 2 === 0 ? mWoodA : mWoodB));
    }
    [[-0.0065, -0.002], [0.0065, -0.002], [-0.0065, -0.022], [0.0065, -0.022]].forEach(([px, pz]) => {
      const postGeo = new THREE.CylinderGeometry(0.0011, 0.0012, 0.014, 8);
      postGeo.translate(px, 0.002, pz);
      pier.add(new THREE.Mesh(postGeo, mPost));
    });

    const pierLantern = new THREE.Mesh(new THREE.SphereGeometry(0.0022, 10, 10), matPainterly('#ffd478', 0.2, 1.2));
    pierLantern.name = 'pier_lantern';
    pierLantern.position.set(0.0065, 0.011, -0.022);
    pier.add(pierLantern);

    const boatGroup = new THREE.Group();
    boatGroup.name = 'boat_group';
    boatGroup.position.set(-0.016, 0.005, -0.018);
    boatGroup.rotation.y = 0.28;
    const hullGeo = new THREE.SphereGeometry(0.0085, 14, 10);
    hullGeo.scale(0.55, 0.34, 1.55);
    boatGroup.add(makeGroupedMesh(hullGeo, [matPainterly('#8c684a', 0.7, 0.35), matPainterly('#d4aa7c', 0.65, 0.40)], (p) => (p.y > 0.001 ? 1 : 0)));
    pier.add(boatGroup);
    desktopGroup.add(pier);
  }

  // 9. snow_pines
  {
    const pines = new THREE.Group();
    pines.name = 'snow_pines';
    const mTrunk = matPainterly('#725846', 0.78, 0.35);
    const mNeedle = matPainterly('#3d705f', 0.72, 0.36);
    const mSnow = matPainterly('#faf8f2', 0.72, 0.55);
    [[0.060, -0.012, 1.0], [0.024, -0.024, 0.85], [0.058, 0.004, 0.75]].forEach(([px, pz, sc]) => {
      const py = evalTerrainHeightJS(px, pz, CLIMATE) - 0.001;
      const tree = new THREE.Group();
      tree.position.set(px, py, pz);
      tree.scale.setScalar(sc);
      const trunkGeo = new THREE.CylinderGeometry(0.001, 0.0014, 0.006, 6);
      trunkGeo.translate(0, 0.003, 0);
      tree.add(new THREE.Mesh(trunkGeo, mTrunk));
      [0.008, 0.013, 0.018].forEach((cy, tier) => {
        const coneGeo = new THREE.ConeGeometry(0.0068 - tier * 0.0016, 0.0085, 8);
        coneGeo.translate(0, cy, 0);
        tree.add(makeGroupedMesh(coneGeo, [mNeedle, mSnow], (_p, n) => (n.y > 0.45 ? 1 : 0)));
      });
      pines.add(tree);
    });
    desktopGroup.add(pines);
  }

  // 10. ice_waterfall
  {
    const wfGeo = new THREE.PlaneGeometry(0.040, 0.135, 18, 28);
    const wfPos = wfGeo.attributes.position;
    for (let i = 0; i < wfPos.count; i++) {
      const x = wfPos.getX(i), y = wfPos.getY(i);
      const t = 1.0 - (y + 0.0675) / 0.135;
      const curveZ = Math.sin(Math.min(1, t * 2.2) * Math.PI * 0.5) * 0.020;
      wfPos.setXYZ(i, x * (1.0 - t * 0.25), -t * 0.135, curveZ);
    }
    wfGeo.computeVertexNormals();

    const wfTex = createPngTexture(128, 256, (px, py, w, h) => {
      const u = px / (w - 1);
      const v = 1.0 - py / (h - 1);
      const s1 = fbm2JS(u * 18.0 + 1.3, v * 6.0);
      const s2 = fbm2JS(u * 34.0 + 3.7, v * 10.0);
      const streaks = s1 * 0.6 + s2 * 0.4;
      const sideFade = THREE.MathUtils.smoothstep(u, 0.0, 0.26) * (1.0 - THREE.MathUtils.smoothstep(u, 0.74, 1.0));
      const topFade = 1.0 - THREE.MathUtils.smoothstep(v, 0.90, 1.0);
      const bottomFade = THREE.MathUtils.smoothstep(v, 0.04, 0.62);
      const r = THREE.MathUtils.lerp(0.80, 1.0, streaks * 0.85);
      const g = THREE.MathUtils.lerp(0.94, 1.0, streaks * 0.85);
      const b = THREE.MathUtils.lerp(0.97, 0.99, streaks * 0.85);
      const alpha = (0.18 + streaks * 0.62) * sideFade * bottomFade * (0.35 + 0.65 * topFade);
      return [r, g, b, alpha];
    });

    const wfMesh = new THREE.Mesh(
      wfGeo,
      new THREE.MeshStandardMaterial({
        map: wfTex,
        emissive: '#ffffff',
        emissiveIntensity: 0.65,
        roughness: 0.4,
        metalness: 0.0,
        transparent: true,
        depthWrite: false,
        side: THREE.DoubleSide,
      })
    );
    wfMesh.userData._emissiveMapSameAsBase = true;
    wfMesh.name = 'ice_waterfall';
    wfMesh.position.set(-0.044, -0.002, 0.072);
    wfMesh.rotation.y = -0.35;
    desktopGroup.add(wfMesh);
  }

  // 11. snow_blossoms
  {
    const blossoms = new THREE.Group();
    blossoms.name = 'snow_blossoms';
    const bMat = matPainterly('#ffffff', 0.3, 0.72);
    for (let i = 0; i < 12; i++) {
      const bg = new THREE.Group();
      const bx = 0.008 + ((i * 37) % 100) / 100 * 0.048;
      const bz = -0.040 + ((i * 53) % 100) / 100 * 0.026;
      const by = evalTerrainHeightJS(bx, bz, CLIMATE) + 0.001;
      bg.position.set(bx, by, bz);
      const stemH = 0.011 + (i % 4) * 0.002;
      const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.00035, 0.0005, stemH, 5), bMat);
      stem.position.y = stemH * 0.5;
      bg.add(stem);
      const star = new THREE.Group();
      star.position.y = stemH;
      for (let arm = 0; arm < 6; arm++) {
        const bar = new THREE.Mesh(new THREE.BoxGeometry(0.0007, 0.0055, 0.0005), bMat);
        bar.rotation.z = (arm * Math.PI) / 3;
        bar.position.set(-Math.sin(bar.rotation.z) * 0.0027, Math.cos(bar.rotation.z) * 0.0027, 0);
        star.add(bar);
      }
      bg.add(star);
      blossoms.add(bg);
    }
    desktopGroup.add(blossoms);
  }

  // 12. lake_fish
  {
    const fishGroup = new THREE.Group();
    fishGroup.name = 'lake_fish';
    const fishMat = matPainterly('#8ff8ea', 0.25, 0.85);
    const waterY = THREE.MathUtils.lerp(-0.008, 0.012, CLIMATE);
    for (let i = 0; i < 4; i++) {
      const fGeo = new THREE.SphereGeometry(0.0022, 8, 6);
      fGeo.scale(0.55, 0.65, 1.8);
      const fm = new THREE.Mesh(fGeo, fishMat);
      fm.name = `lake_fish_${i}`;
      const r = 0.024 + i * 0.007;
      const ang = i * 1.57;
      fm.position.set(0.004 + Math.cos(ang) * r, waterY - 0.012, 0.024 + Math.sin(ang) * r);
      fm.rotation.y = -ang;
      fishGroup.add(fm);
    }
    desktopGroup.add(fishGroup);
  }

  return desktopGroup;
}

/**
 * Converts a cloned desktopGroup into the exact Web Demo Dormant Frosted Ice-Glass Shell:
 * - Maps every vertex UV.v strictly from `worldPos.y` (so horizontal contour lines match
 *   `abs(sin(worldPos.y * 210.0))` with ZERO diagonal/grid artifacts!)
 * - Uses luminous pale frosted ice-jade (#8CBFD3 -> #BCE1EE) + soft white horizontal bands
 *   + glossy specular (roughness 0.14) + soft translucent lake/waterfall with NO grid lines.
 */
function convertSceneToWorldYGlassShell(rootGroup) {
  rootGroup.updateMatrixWorld(true);

  const Y_MIN = -0.11;
  const Y_MAX = 0.14;

  // 1D-vertical (16x512) luminous frosted ice-jade + crisp horizontal contour lines matching Image 2
  const worldYContourTex = createPngTexture(16, 512, (_px, py, _w, h) => {
    const v = py / (h - 1); // 0 bottom -> 1 top
    const worldY = Y_MIN + v * (Y_MAX - Y_MIN);
    const contourWave = Math.abs(Math.sin(worldY * 210.0));
    const contour = THREE.MathUtils.smoothstep(contourWave, 0.945, 0.992);
    // Pale frosted ice-jade base (bright & translucent, matching Web Demo Image 2)
    let r = THREE.MathUtils.lerp(0.58, 0.72, v);
    let g = THREE.MathUtils.lerp(0.79, 0.88, v);
    let b = THREE.MathUtils.lerp(0.87, 0.94, v);
    // Subtle lavender-cyan hint at lower root
    if (worldY < -0.02) {
      const violet = 0.5 + 0.5 * Math.sin(worldY * 45.0);
      r = THREE.MathUtils.lerp(r, 0.74, violet * 0.22);
      b = THREE.MathUtils.lerp(b, 0.96, violet * 0.22);
    }
    // Crisp milky-cyan horizontal contour lines
    r = THREE.MathUtils.lerp(r, 0.93, contour * 0.85);
    g = THREE.MathUtils.lerp(g, 0.99, contour * 0.85);
    b = THREE.MathUtils.lerp(b, 1.00, contour * 0.85);
    const alpha = THREE.MathUtils.clamp(0.76 + contour * 0.20, 0.76, 0.96);
    return [r, g, b, alpha];
  });

  // Clean frosted ice-jade glass material with world-Y contours
  const glassContourMat = new THREE.MeshStandardMaterial({
    map: worldYContourTex,
    emissive: '#ffffff',
    emissiveIntensity: 0.46,
    roughness: 0.14,
    metalness: 0.04,
    transparent: true,
    side: THREE.DoubleSide,
  });

  // Clean smooth frosted glass material (no contours) for flat lake surface
  const glassLakeMat = new THREE.MeshStandardMaterial({
    color: '#a2cde0',
    emissive: '#a8d6e8',
    emissiveIntensity: 0.45,
    roughness: 0.12,
    metalness: 0.04,
    transparent: true,
    opacity: 0.68,
  });

  // Ultra-subtle mist glass for dormant waterfall (no grid!)
  const glassWaterfallMat = new THREE.MeshStandardMaterial({
    color: '#b4e2f0',
    emissive: '#c8eef8',
    emissiveIntensity: 0.40,
    roughness: 0.2,
    metalness: 0.0,
    transparent: true,
    opacity: 0.14,
    depthWrite: false,
    side: THREE.DoubleSide,
  });

  const tmpPos = new THREE.Vector3();

  rootGroup.traverse((obj) => {
    if (!obj.isMesh) return;
    // Check ancestor zone name
    let zoneName = obj.name;
    let p = obj.parent;
    while (p && p !== rootGroup) {
      if (p.name && [
        'glacier_main_peak', 'underwater_ice_root', 'ice_lake_water', 'floating_floes',
        'baby_penguin', 'polar_bear_cub', 'lighthouse_cottage', 'pier_and_boat',
        'snow_pines', 'ice_waterfall', 'snow_blossoms', 'lake_fish',
      ].includes(p.name)) {
        zoneName = p.name;
        break;
      }
      p = p.parent;
    }

    if (zoneName === 'ice_lake_water') {
      obj.material = glassLakeMat;
      return;
    }
    if (zoneName === 'ice_waterfall') {
      obj.material = glassWaterfallMat;
      return;
    }

    // Rewrite UV.v from worldPos.y so every horizontal contour line is 100% level in 3D space!
    const geo = obj.geometry.clone();
    const posAttr = geo.attributes.position;
    const uvs = new Float32Array(posAttr.count * 2);
    for (let i = 0; i < posAttr.count; i++) {
      tmpPos.fromBufferAttribute(posAttr, i).applyMatrix4(obj.matrixWorld);
      const v = THREE.MathUtils.clamp((tmpPos.y - Y_MIN) / (Y_MAX - Y_MIN), 0.0, 1.0);
      uvs[i * 2] = 0.5;
      uvs[i * 2 + 1] = v;
    }
    geo.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
    obj.geometry = geo;
    obj.material = glassContourMat;
    obj.userData._emissiveMapSameAsBase = true;
  });

  return rootGroup;
}

function exportGroupToGlb(group, outPath) {
  return new Promise((resolve, reject) => {
    const exporter = new GLTFExporter();
    const pngMap = new Map();
    const texKeyByBuf = new Map();

    group.traverse((obj) => {
      if (obj.isMesh) {
        const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
        mats.forEach((m) => {
          if (m && m.map && m.map.userData && m.map.userData._pngBuffer) {
            const buf = m.map.userData._pngBuffer;
            let key = texKeyByBuf.get(buf);
            if (!key) {
              key = `tex_${pngMap.size}`;
              pngMap.set(key, buf);
              texKeyByBuf.set(buf, key);
            }
            m.userData._texKey = key;
            if (obj.userData._emissiveMapSameAsBase) {
              m.userData._emissiveTexKey = key;
            }
            m.map = null;
          }
        });
      }
    });

    exporter.parse(
      group,
      (gltf) => {
        const binChunks = [];
        let byteOffset = 0;
        const align4 = (n) => (n + 3) & ~3;

        if (gltf.buffers && gltf.buffers.length > 0) {
          const uri = gltf.buffers[0].uri;
          const b64 = uri.split(',')[1];
          const raw = Buffer.from(b64, 'base64');
          binChunks.push(raw);
          byteOffset = align4(raw.length);
          if (byteOffset > raw.length) binChunks.push(Buffer.alloc(byteOffset - raw.length));
          delete gltf.buffers[0].uri;
        }

        gltf.images = gltf.images || [];
        gltf.textures = gltf.textures || [];
        gltf.samplers = gltf.samplers || [{ magFilter: 9729, minFilter: 9987, wrapS: 33071, wrapT: 33071 }];

        const texIndexByKey = new Map();
        for (const [key, pngBuf] of pngMap.entries()) {
          const bvIdx = gltf.bufferViews.length;
          gltf.bufferViews.push({ buffer: 0, byteOffset, byteLength: pngBuf.length });
          binChunks.push(pngBuf);
          const padded = align4(pngBuf.length);
          if (padded > pngBuf.length) binChunks.push(Buffer.alloc(padded - pngBuf.length));
          byteOffset += padded;

          const imgIdx = gltf.images.length;
          gltf.images.push({ bufferView: bvIdx, mimeType: 'image/png', name: key });
          const texIdx = gltf.textures.length;
          gltf.textures.push({ sampler: 0, source: imgIdx });
          texIndexByKey.set(key, texIdx);
        }

        (gltf.materials || []).forEach((mat) => {
          const key = mat.extras && mat.extras._texKey;
          if (key && texIndexByKey.has(key)) {
            mat.pbrMetallicRoughness = mat.pbrMetallicRoughness || {};
            mat.pbrMetallicRoughness.baseColorTexture = { index: texIndexByKey.get(key) };
            mat.pbrMetallicRoughness.baseColorFactor = [1, 1, 1, 1];
            if (mat.extras._emissiveTexKey) {
              mat.emissiveTexture = { index: texIndexByKey.get(mat.extras._emissiveTexKey) };
              delete mat.extras._emissiveTexKey;
            }
            delete mat.extras._texKey;
            if (Object.keys(mat.extras).length === 0) delete mat.extras;
          }
        });

        const binBuf = Buffer.concat(binChunks);
        gltf.buffers[0].byteLength = binBuf.length;

        let jsonBuf = Buffer.from(JSON.stringify(gltf), 'utf8');
        const jsonPad = align4(jsonBuf.length) - jsonBuf.length;
        if (jsonPad > 0) jsonBuf = Buffer.concat([jsonBuf, Buffer.alloc(jsonPad, 0x20)]);

        const totalLen = 12 + 8 + jsonBuf.length + 8 + binBuf.length;
        const header = Buffer.alloc(12);
        header.writeUInt32LE(0x46546c67, 0);
        header.writeUInt32LE(2, 4);
        header.writeUInt32LE(totalLen, 8);

        const jsonHeader = Buffer.alloc(8);
        jsonHeader.writeUInt32LE(jsonBuf.length, 0);
        jsonHeader.writeUInt32LE(0x4e4f534a, 4);

        const binHeader = Buffer.alloc(8);
        binHeader.writeUInt32LE(binBuf.length, 0);
        binHeader.writeUInt32LE(0x004e4942, 4);

        const glb = Buffer.concat([header, jsonHeader, jsonBuf, binHeader, binBuf]);
        fs.mkdirSync(path.dirname(outPath), { recursive: true });
        fs.writeFileSync(outPath, glb);
        console.log(`Exported -> ${path.basename(outPath)} (${(glb.length / 1024).toFixed(1)} KB, nodes=${gltf.nodes.length}, textures=${gltf.textures.length})`);
        resolve();
      },
      reject,
      { binary: false }
    );
  });
}

const outDir = process.argv[2];
const colorScene = buildDesktopScene();
await exportGroupToGlb(colorScene, path.join(outDir, 'gaze_bloom_glacier_desktop.glb'));

const glassScene = convertSceneToWorldYGlassShell(buildDesktopScene());
await exportGroupToGlb(glassScene, path.join(outDir, 'gaze_bloom_glacier_glass.glb'));
