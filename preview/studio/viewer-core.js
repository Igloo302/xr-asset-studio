/**
 * StudioViewer — Modular Three.js 3D Inspector Engine
 * Features:
 *  - 7 LookDev presets (golden, daylight, unlit, wireframe, gaze-bloom, normals, clay)
 *  - XR Physical Stage Cages (Portal 0.36x0.36x0.34m + 0.42m Frame, Standalone 0.40m Volume + XYZ axes)
 *  - Native meters vs Normalized Portal-Fit preview scaling
 *  - Node hierarchy extraction, selection BoxHelper & isolate/highlight dimming
 *  - Shift+Click / Pick-mode 3D surface raycast pin with world/local coordinates & normal
 *  - Clean PNG snapshot export
 */
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

export class StudioViewer {
  constructor(containerEl, callbacks = {}) {
    this.container = containerEl;
    this.callbacks = callbacks;

    this.renderer = new THREE.WebGLRenderer({
      antialias: true,
      powerPreference: 'high-performance',
      preserveDrawingBuffer: true,
    });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.05;
    this.container.appendChild(this.renderer.domElement);

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color('#131b26');

    const pmrem = new THREE.PMREMGenerator(this.renderer);
    this.envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    pmrem.dispose();
    this.scene.environment = this.envTex;

    this.camera = new THREE.PerspectiveCamera(40, 1, 0.005, 200);
    this.camera.position.set(0.45, 0.36, 0.56);

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.07;

    this.keyLight = new THREE.DirectionalLight('#ffdfb0', 2.4);
    this.keyLight.position.set(1.5, 2.2, 1.8);
    this.scene.add(this.keyLight);

    this.fillLight = new THREE.HemisphereLight('#b8d8f0', '#384654', 1.1);
    this.scene.add(this.fillLight);

    this.grid = new THREE.GridHelper(1.2, 24, '#384c60', '#24303e');
    this.scene.add(this.grid);

    // XR Stage Cages
    this.cageGroup = this._buildStageCages();
    this.scene.add(this.cageGroup);
    this.cageMode = 'portal';
    this.setCageMode('portal');

    // Selection & Pick Pin visuals
    this.selectionBox = null;
    this.pickPin = this._buildPickPin();
    this.pickPin.visible = false;
    this.scene.add(this.pickPin);

    this.loader = new GLTFLoader();
    this.modelPivot = new THREE.Group();
    this.scene.add(this.modelPivot);

    this.currentModel = null;
    this.currentMaxDim = 1.0;
    this.rawBounds = { min: [0, 0, 0], max: [0, 0, 0], size: [0, 0, 0] };
    this.savedMaterials = new Map();
    this.gazeMaterials = new Map();
    this.nodeMap = new Map();
    this.selectedNodeUuid = null;
    this.isolateSelected = false;

    this.currentPreset = 'golden';
    this.scaleMode = 'normalized'; // 'normalized' | 'native'
    this.pickMode = false;

    this.GAZE_SHARED = {
      uGazeOrigin: { value: new THREE.Vector3(0, 0.15, 0) },
      uBloomRadius: { value: 0.0 },
      uBloomIntensity: { value: 0.0 },
      uTime: { value: 0.0 },
      uModelScale: { value: 1.0 },
    };
    this.gazeState = {
      active: false,
      lingerTimer: 0.0,
      progress: 0.0,
      intensity: 0.0,
      targetOrigin: new THREE.Vector3(0, 0.15, 0),
      locked: false,
      manualProgress: 1.0,
    };

    this.raycaster = new THREE.Raycaster();
    this.ndc = new THREE.Vector2();
    this._pointerDownPos = { x: 0, y: 0 };

    this._bindEvents();
    this.resize();

    this.clock = new THREE.Clock();
    this._rafId = 0;
    this._animate();
  }

  _buildStageCages() {
    const group = new THREE.Group();

    const makeBoxLines = (w, h, d, color, yOffset = 0, zOffset = 0) => {
      const geo = new THREE.BoxGeometry(w, h, d);
      const edges = new THREE.EdgesGeometry(geo);
      geo.dispose();
      const mat = new THREE.LineBasicMaterial({ color, transparent: true, opacity: 0.85 });
      const lines = new THREE.LineSegments(edges, mat);
      lines.position.set(0, yOffset, zOffset);
      return lines;
    };

    // Portal Cavity (0.36 x 0.36 x 0.34m) + 0.42m Frame
    const portalGroup = new THREE.Group();
    portalGroup.name = 'cage_portal';
    portalGroup.add(makeBoxLines(0.36, 0.36, 0.34, '#5ad8dc', 0.18, 0));
    portalGroup.add(makeBoxLines(0.42, 0.42, 0.024, '#f5d89a', 0.21, 0.17));
    group.add(portalGroup);

    // Standalone Volume (0.40 x 0.40 x 0.40m / 720dp safe zone)
    const standaloneGroup = new THREE.Group();
    standaloneGroup.name = 'cage_standalone';
    standaloneGroup.add(makeBoxLines(0.40, 0.40, 0.40, '#6ee7b7', 0.20, 0));
    group.add(standaloneGroup);

    // Coordinate Axes (+X red, +Y green, +Z blue front)
    const axes = new THREE.AxesHelper(0.24);
    axes.position.set(-0.22, 0.002, 0.22);
    group.add(axes);

    return group;
  }

  _buildPickPin() {
    const g = new THREE.Group();
    const head = new THREE.Mesh(
      new THREE.SphereGeometry(0.008, 16, 16),
      new THREE.MeshBasicMaterial({ color: '#ff5e7e' })
    );
    const ring = new THREE.Mesh(
      new THREE.RingGeometry(0.011, 0.015, 24),
      new THREE.MeshBasicMaterial({ color: '#ffe082', side: THREE.DoubleSide })
    );
    ring.rotation.x = -Math.PI / 2;
    g.add(head);
    g.add(ring);
    return g;
  }

  _bindEvents() {
    const dom = this.renderer.domElement;

    this._onResize = () => this.resize();
    window.addEventListener('resize', this._onResize);
    if (typeof ResizeObserver !== 'undefined') {
      this._ro = new ResizeObserver(() => this.resize());
      this._ro.observe(this.container);
    }

    dom.addEventListener('pointerdown', (e) => {
      this._pointerDownPos = { x: e.clientX, y: e.clientY };
    });

    dom.addEventListener('pointerup', (e) => {
      const dist = Math.hypot(e.clientX - this._pointerDownPos.x, e.clientY - this._pointerDownPos.y);
      if (dist > 5) return;
      if ((this.pickMode || e.shiftKey) && this.currentModel) {
        this._handleRaycastPick(e);
      }
    });

    dom.addEventListener('pointermove', (e) => {
      if (this.currentPreset !== 'gaze-bloom' || !this.currentModel) return;
      const rect = dom.getBoundingClientRect();
      this.ndc.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      this.ndc.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
      this.raycaster.setFromCamera(this.ndc, this.camera);
      const hits = this.raycaster.intersectObject(this.currentModel, true);
      if (hits.length > 0) {
        if (!this.gazeState.active && this.gazeState.progress < 0.06) {
          this.GAZE_SHARED.uGazeOrigin.value.copy(hits[0].point);
        }
        this.gazeState.targetOrigin.copy(hits[0].point);
        this.gazeState.active = true;
      } else {
        this.gazeState.active = false;
      }
    });

    dom.addEventListener('pointerleave', () => {
      this.gazeState.active = false;
    });
  }

  _handleRaycastPick(event) {
    const rect = this.renderer.domElement.getBoundingClientRect();
    this.ndc.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
    this.ndc.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
    this.raycaster.setFromCamera(this.ndc, this.camera);
    const hits = this.raycaster.intersectObject(this.currentModel, true);
    if (!hits.length) return;

    const hit = hits[0];
    this.pickPin.position.copy(hit.point);
    this.pickPin.visible = true;

    const localPt = this.currentModel.worldToLocal(hit.point.clone());
    const normal = hit.face ? hit.face.normal.clone().normalize() : new THREE.Vector3(0, 1, 0);
    const nodeName = hit.object.name || hit.object.parent?.name || 'mesh';

    this.selectNode(hit.object.uuid);

    if (this.callbacks.onSurfacePick) {
      this.callbacks.onSurfacePick({
        nodeName,
        nodeUuid: hit.object.uuid,
        worldPoint: [
          Number(hit.point.x.toFixed(4)),
          Number(hit.point.y.toFixed(4)),
          Number(hit.point.z.toFixed(4)),
        ],
        localPoint: [
          Number(localPt.x.toFixed(4)),
          Number(localPt.y.toFixed(4)),
          Number(localPt.z.toFixed(4)),
        ],
        normal: [
          Number(normal.x.toFixed(3)),
          Number(normal.y.toFixed(3)),
          Number(normal.z.toFixed(3)),
        ],
        cameraPose: {
          pos: [
            Number(this.camera.position.x.toFixed(3)),
            Number(this.camera.position.y.toFixed(3)),
            Number(this.camera.position.z.toFixed(3)),
          ],
          target: [
            Number(this.controls.target.x.toFixed(3)),
            Number(this.controls.target.y.toFixed(3)),
            Number(this.controls.target.z.toFixed(3)),
          ],
        },
      });
    }
  }

  resize() {
    const width = Math.max(100, this.container.clientWidth || 640);
    const height = Math.max(100, this.container.clientHeight || 480);
    this.camera.aspect = width / height;
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(width, height, false);
  }

  setCageMode(mode) {
    this.cageMode = mode;
    const portal = this.cageGroup.getObjectByName('cage_portal');
    const standalone = this.cageGroup.getObjectByName('cage_standalone');
    if (portal) portal.visible = mode === 'portal' || mode === 'both';
    if (standalone) standalone.visible = mode === 'standalone' || mode === 'both';
  }

  setPickMode(enabled) {
    this.pickMode = !!enabled;
    this.renderer.domElement.style.cursor = this.pickMode ? 'crosshair' : 'grab';
  }

  setScaleMode(mode) {
    this.scaleMode = mode === 'native' ? 'native' : 'normalized';
    this._applyScaleAndFrame();
  }

  setIsolateSelected(enabled) {
    this.isolateSelected = !!enabled;
    this._refreshNodeHighlight();
  }

  setGazeLocked(locked, manualProgress = 1.0) {
    this.gazeState.locked = !!locked;
    this.gazeState.manualProgress = Number(manualProgress);
  }

  _disposeCurrentModel() {
    if (this.selectionBox) {
      this.scene.remove(this.selectionBox);
      this.selectionBox.dispose();
      this.selectionBox = null;
    }
    this.pickPin.visible = false;
    this.selectedNodeUuid = null;
    this.nodeMap.clear();
    this.savedMaterials.clear();
    this.gazeMaterials.forEach((gm) => gm.dispose());
    this.gazeMaterials.clear();

    if (this.currentModel) {
      this.modelPivot.remove(this.currentModel);
      this.currentModel.traverse((obj) => {
        if (obj.isMesh) {
          obj.geometry?.dispose();
          const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
          mats.forEach((m) => {
            if (!m) return;
            for (const val of Object.values(m)) {
              if (val && val.isTexture) val.dispose();
            }
            m.dispose?.();
          });
        }
      });
      this.currentModel = null;
    }
  }

  loadModel(url, displayName = '') {
    if (this.callbacks.onLoading) this.callbacks.onLoading(true, displayName);
    this.loader.load(
      url,
      (gltf) => {
        this._disposeCurrentModel();
        const root = gltf.scene;
        root.updateMatrixWorld(true);

        const box = new THREE.Box3().setFromObject(root);
        const size = new THREE.Vector3();
        const center = new THREE.Vector3();
        box.getSize(size);
        box.getCenter(center);

        this.rawBounds = {
          min: [box.min.x, box.min.y, box.min.z],
          max: [box.max.x, box.max.y, box.max.z],
          size: [size.x, size.y, size.z],
        };

        // Align center X/Z to 0 and bottom Y to 0 inside modelPivot
        root.position.set(-center.x, -box.min.y, -center.z);
        this.modelPivot.add(root);
        this.currentModel = root;

        let tris = 0;
        let meshes = 0;
        let hasUnlit = false;
        let hasDoubleSided = false;
        const treeNodes = [];

        const walkTree = (obj, depth) => {
          this.nodeMap.set(obj.uuid, obj);
          let objTris = 0;
          if (obj.isMesh) {
            meshes++;
            this.savedMaterials.set(obj, obj.material);
            const mat = Array.isArray(obj.material) ? obj.material[0] : obj.material;
            if (mat) {
              if (mat.isMeshBasicMaterial) hasUnlit = true;
              if (mat.side === THREE.DoubleSide) hasDoubleSided = true;
            }
            const g = obj.geometry;
            if (g.index) objTris = Math.round(g.index.count / 3);
            else if (g.attributes.position) objTris = Math.round(g.attributes.position.count / 3);
            tris += objTris;
          }
          treeNodes.push({
            uuid: obj.uuid,
            name: obj.name || (obj.isMesh ? `mesh_${meshes}` : 'group'),
            depth,
            isMesh: !!obj.isMesh,
            tris: objTris,
          });
          (obj.children || []).forEach((c) => walkTree(c, depth + 1));
        };
        walkTree(root, 0);

        this._applyScaleAndFrame();
        this.applyPreset(this.currentPreset);

        if (this.callbacks.onLoading) this.callbacks.onLoading(false, displayName);
        if (this.callbacks.onLoaded) {
          this.callbacks.onLoaded({
            displayName,
            trianglesCount: tris,
            meshesCount: meshes,
            hasUnlit,
            hasDoubleSided,
            sizeMeters: this.rawBounds.size,
            boundsMin: this.rawBounds.min,
            boundsMax: this.rawBounds.max,
            treeNodes,
          });
        }
      },
      undefined,
      (err) => {
        if (this.callbacks.onLoading) this.callbacks.onLoading(false, displayName);
        if (this.callbacks.onError) this.callbacks.onError(err?.message || 'GLB 加载失败');
      }
    );
  }

  _applyScaleAndFrame() {
    if (!this.currentModel) return;
    const [sx, sy, sz] = this.rawBounds.size;
    const maxSpan = Math.max(sx, sy, sz, 0.0001);

    let scaleFactor = 1.0;
    if (this.scaleMode === 'normalized') {
      scaleFactor = Math.min(
        0.30 / Math.max(sx, 0.0001),
        0.24 / Math.max(sy, 0.0001),
        0.30 / Math.max(sz, 0.0001)
      );
    }
    this.modelPivot.scale.setScalar(scaleFactor);
    this.modelPivot.updateMatrixWorld(true);

    const viewBox = new THREE.Box3().setFromObject(this.modelPivot);
    const viewSize = new THREE.Vector3();
    viewBox.getSize(viewSize);
    const viewMax = Math.max(viewSize.x, viewSize.y, viewSize.z, 0.12);

    this.currentMaxDim = viewMax;
    this.GAZE_SHARED.uModelScale.value = viewMax;
    this.GAZE_SHARED.uGazeOrigin.value.set(0, viewSize.y * 0.45, 0);
    this.gazeState.targetOrigin.set(0, viewSize.y * 0.45, 0);

    const dist = Math.max(0.42, Math.max(viewMax, 0.38) * 1.85);
    this.camera.position.set(dist * 0.72, dist * 0.56, dist * 0.90);
    this.controls.target.set(0, Math.max(0.12, viewSize.y * 0.48), 0);
    this.controls.update();

    if (this.selectionBox) {
      this.selectionBox.update();
    }
    // Keep reference to maxSpan to avoid unused variable
    void maxSpan;
  }

  selectNode(uuid) {
    this.selectedNodeUuid = uuid || null;
    if (this.selectionBox) {
      this.scene.remove(this.selectionBox);
      this.selectionBox.dispose();
      this.selectionBox = null;
    }
    const obj = uuid ? this.nodeMap.get(uuid) : null;
    if (obj) {
      this.selectionBox = new THREE.BoxHelper(obj, '#5ad8dc');
      this.scene.add(this.selectionBox);
    }
    this._refreshNodeHighlight();
    if (this.callbacks.onNodeSelected) {
      this.callbacks.onNodeSelected(obj ? { uuid: obj.uuid, name: obj.name || 'node' } : null);
    }
  }

  _refreshNodeHighlight() {
    if (!this.currentModel) return;
    const selectedObj = this.selectedNodeUuid ? this.nodeMap.get(this.selectedNodeUuid) : null;
    const selectedSet = new Set();
    if (selectedObj) {
      selectedObj.traverse((c) => selectedSet.add(c.uuid));
    }

    this.currentModel.traverse((obj) => {
      if (!obj.isMesh) return;
      const mat = obj.material;
      if (!mat) return;
      if (this.isolateSelected && selectedObj) {
        const isTarget = selectedSet.has(obj.uuid);
        obj.visible = isTarget;
      } else {
        obj.visible = true;
      }
    });
  }

  applyPreset(preset) {
    this.currentPreset = preset;
    if (preset === 'golden') {
      this.keyLight.color.set('#ffdfb0');
      this.keyLight.intensity = 2.4;
      this.fillLight.intensity = 1.1;
      this.scene.environment = this.envTex;
      this.scene.background.set('#131b26');
    } else if (preset === 'daylight') {
      this.keyLight.color.set('#ffffff');
      this.keyLight.intensity = 2.0;
      this.fillLight.intensity = 1.3;
      this.scene.environment = this.envTex;
      this.scene.background.set('#1f2835');
    } else if (preset === 'gaze-bloom') {
      this.keyLight.intensity = 0.0;
      this.fillLight.intensity = 0.0;
      this.scene.environment = null;
      this.scene.background.set('#151e29');
    } else if (preset === 'clay') {
      this.keyLight.color.set('#fff5e6');
      this.keyLight.intensity = 2.2;
      this.fillLight.intensity = 0.9;
      this.scene.environment = this.envTex;
      this.scene.background.set('#171e28');
    } else {
      this.keyLight.intensity = 0.0;
      this.fillLight.intensity = 0.0;
      this.scene.environment = null;
      this.scene.background.set('#121720');
    }

    if (!this.currentModel) return;

    this.currentModel.traverse((obj) => {
      if (!obj.isMesh) return;
      const orig = this.savedMaterials.get(obj);
      if (!orig) return;
      if (preset === 'unlit') {
        obj.material = new THREE.MeshBasicMaterial({
          color: orig.color ? orig.color.clone() : new THREE.Color('#ffffff'),
          map: orig.map || null,
          vertexColors: !!orig.vertexColors,
          transparent: !!orig.transparent,
          opacity: orig.opacity ?? 1,
          side: orig.side ?? THREE.FrontSide,
        });
      } else if (preset === 'wireframe') {
        obj.material = new THREE.MeshBasicMaterial({ color: '#6ee8f2', wireframe: true });
      } else if (preset === 'normals') {
        obj.material = new THREE.MeshNormalMaterial({ side: orig.side ?? THREE.FrontSide });
      } else if (preset === 'clay') {
        obj.material = new THREE.MeshStandardMaterial({
          color: '#cfd8e3',
          roughness: 0.86,
          metalness: 0.02,
          side: orig.side ?? THREE.FrontSide,
        });
      } else if (preset === 'gaze-bloom') {
        let gm = this.gazeMaterials.get(obj);
        if (!gm) {
          gm = this._createUniversalGazeMaterial(orig, !!obj.geometry?.attributes?.color);
          this.gazeMaterials.set(obj, gm);
        }
        obj.material = gm;
      } else {
        obj.material = orig;
      }
    });
  }

  _createUniversalGazeMaterial(orig, hasVertexColor) {
    const dummyTex = new THREE.DataTexture(new Uint8Array([255, 255, 255, 255]), 1, 1);
    dummyTex.needsUpdate = true;
    return new THREE.ShaderMaterial({
      transparent: true,
      side: orig.side ?? THREE.FrontSide,
      uniforms: {
        uGazeOrigin: this.GAZE_SHARED.uGazeOrigin,
        uBloomRadius: this.GAZE_SHARED.uBloomRadius,
        uBloomIntensity: this.GAZE_SHARED.uBloomIntensity,
        uTime: this.GAZE_SHARED.uTime,
        uModelScale: this.GAZE_SHARED.uModelScale,
        uColor: { value: orig.color ? orig.color.clone() : new THREE.Color('#ffffff') },
        uMap: { value: orig.map || dummyTex },
        uHasMap: { value: orig.map ? 1.0 : 0.0 },
        uOpacity: { value: orig.opacity ?? 1.0 },
        uUseVertexColor: { value: orig.vertexColors && hasVertexColor ? 1.0 : 0.0 },
      },
      vertexShader: /* glsl */ `
        varying vec3 vWorldPos;
        varying vec3 vNormalW;
        varying vec3 vViewDir;
        varying vec2 vUv;
        varying vec3 vVtxColor;
        void main() {
          vUv = uv;
          #ifdef USE_COLOR
            vVtxColor = color;
          #else
            vVtxColor = vec3(1.0);
          #endif
          vec4 wp = modelMatrix * vec4(position, 1.0);
          vWorldPos = wp.xyz;
          vNormalW = normalize(mat3(modelMatrix) * normal);
          vViewDir = normalize(cameraPosition - wp.xyz);
          gl_Position = projectionMatrix * viewMatrix * wp;
        }
      `,
      fragmentShader: /* glsl */ `
        uniform vec3 uGazeOrigin;
        uniform float uBloomRadius;
        uniform float uBloomIntensity;
        uniform float uTime;
        uniform float uModelScale;
        uniform vec3 uColor;
        uniform sampler2D uMap;
        uniform float uHasMap;
        uniform float uOpacity;
        uniform float uUseVertexColor;

        varying vec3 vWorldPos;
        varying vec3 vNormalW;
        varying vec3 vViewDir;
        varying vec2 vUv;
        varying vec3 vVtxColor;

        float hash31(vec3 p) {
          p = fract(p * 0.1031);
          p += dot(p, p.yzx + 33.33);
          return fract((p.x + p.y) * p.z);
        }

        float noise3D(vec3 p) {
          vec3 i = floor(p);
          vec3 f = fract(p);
          f = f * f * (3.0 - 2.0 * f);
          float n000 = hash31(i + vec3(0.0, 0.0, 0.0));
          float n100 = hash31(i + vec3(1.0, 0.0, 0.0));
          float n010 = hash31(i + vec3(0.0, 1.0, 0.0));
          float n110 = hash31(i + vec3(1.0, 1.0, 0.0));
          float n001 = hash31(i + vec3(0.0, 0.0, 1.0));
          float n101 = hash31(i + vec3(1.0, 0.0, 1.0));
          float n011 = hash31(i + vec3(0.0, 1.0, 1.0));
          float n111 = hash31(i + vec3(1.0, 1.0, 1.0));
          return mix(
            mix(mix(n000, n100, f.x), mix(n010, n110, f.x), f.y),
            mix(mix(n001, n101, f.x), mix(n011, n111, f.x), f.y),
            f.z
          );
        }

        float fbm3D(vec3 p) {
          float v = 0.0, a = 0.5;
          for (int i = 0; i < 3; i++) {
            v += a * noise3D(p);
            p = p * 2.04 + vec3(13.1, 7.7, 5.3);
            a *= 0.5;
          }
          return v;
        }

        void main() {
          vec3 N = normalize(vNormalW);
          vec3 V = normalize(vViewDir);
          float scale = max(0.05, uModelScale);

          float d = length(vWorldPos - uGazeOrigin);
          float nScale = 5.2 / scale;
          float noiseOffset = (fbm3D(vWorldPos * nScale + vec3(0.0, uTime * 0.14, 0.0)) * 0.16
                            + fbm3D(vWorldPos * nScale * 2.4) * 0.055) * scale;
          float radiusGate = smoothstep(0.0, 0.04 * scale, uBloomRadius);
          float bloomMask = clamp((1.0 - smoothstep(uBloomRadius - 0.11 * scale, uBloomRadius + 0.06 * scale, d + noiseOffset)) * uBloomIntensity * radiusGate, 0.0, 1.0);

          float ndv = abs(dot(N, V));
          float fresnel = pow(1.0 - ndv, 2.8);
          float contour = smoothstep(0.94, 0.99, abs(sin(vWorldPos.y * (60.0 / scale))));
          float shimmer = 0.82 + 0.18 * sin(vWorldPos.y * (18.0 / scale) - uTime * 1.9);

          vec3 glassCol = mix(vec3(0.07, 0.21, 0.30), vec3(0.16, 0.44, 0.56), smoothstep(0.85, 0.25, ndv));
          vec3 dispRim = mix(vec3(0.32, 0.88, 0.98), vec3(0.66, 0.58, 0.98), 0.5 + 0.5 * sin(vWorldPos.y * (12.0 / scale) + fresnel * 3.2));
          glassCol = mix(glassCol, dispRim, fresnel * 0.88);
          glassCol = mix(glassCol, vec3(0.42, 0.94, 1.0), contour * 0.68 * shimmer);

          vec3 L = normalize(vec3(0.6, 0.9, 0.7));
          vec3 H = normalize(L + V);
          float specSharp = pow(max(0.0, dot(N, H)), 64.0);
          float specSoft = pow(max(0.0, dot(N, H)), 12.0);
          glassCol += vec3(0.98, 1.0, 1.0) * (specSharp * 0.68 + specSoft * 0.22);
          float glassAlpha = clamp(0.82 + fresnel * 0.14 + specSharp * 0.06, 0.82, 0.96);

          vec4 texSample = uHasMap > 0.5 ? texture2D(uMap, vUv) : vec4(1.0);
          vec3 baseNatural = uColor * texSample.rgb * mix(vec3(1.0), vVtxColor, uUseVertexColor);
          float ndl = max(0.0, dot(N, normalize(vec3(0.6, 0.85, 0.7))));
          float fillL = max(0.0, dot(N, normalize(vec3(-0.7, 0.3, -0.5))));
          vec3 paintedCol = baseNatural * (0.70 + ndl * 0.34 + fillL * 0.12) + vec3(0.98, 0.96, 0.90) * fresnel * 0.08;
          float paintedAlpha = uOpacity * texSample.a;

          float inBand = smoothstep(0.08, 0.20, bloomMask) * (1.0 - smoothstep(0.74, 0.88, bloomMask));
          float wetEdge = sin(clamp(bloomMask, 0.0, 1.0) * 3.14159265) * inBand;
          vec3 wetTint = mix(vec3(0.14, 0.92, 0.84), vec3(1.02, 0.86, 0.46), 0.34 + 0.34 * sin((d / scale) * 18.0 - uTime * 2.2));

          vec3 finalCol = mix(glassCol, paintedCol, bloomMask);
          finalCol = mix(finalCol, wetTint, wetEdge * 0.62);
          finalCol += vec3(0.55, 0.98, 1.0) * (contour * wetEdge * 0.65);
          float finalAlpha = max(mix(glassAlpha, paintedAlpha, bloomMask), wetEdge * 0.90);

          gl_FragColor = vec4(finalCol, finalAlpha);
          #include <colorspace_fragment>
        }
      `,
      vertexColors: !!(orig.vertexColors && hasVertexColor),
    });
  }

  capturePngDataUrl() {
    this.controls.update();
    this.renderer.render(this.scene, this.camera);
    return this.renderer.domElement.toDataURL('image/png');
  }

  _animate() {
    this._rafId = requestAnimationFrame(() => this._animate());
    const dt = Math.min(this.clock.getDelta(), 0.05);
    this.GAZE_SHARED.uTime.value += dt;

    if (this.currentPreset === 'gaze-bloom') {
      const maxRadius = this.currentMaxDim * 1.45;
      this.GAZE_SHARED.uGazeOrigin.value.lerp(this.gazeState.targetOrigin, 1 - Math.exp(-dt * 2.8));
      let hint = '';
      if (this.gazeState.locked) {
        this.gazeState.progress = this.gazeState.manualProgress;
        this.gazeState.intensity = this.gazeState.manualProgress > 0.005 ? 1.0 : 0.0;
        hint = `手动锁定半径 · ${Math.round(this.gazeState.progress * 100)}%`;
      } else if (this.gazeState.active) {
        this.gazeState.lingerTimer = 1.2;
        this.gazeState.progress = Math.min(1.0, this.gazeState.progress + dt / 1.3);
        this.gazeState.intensity = Math.min(1.0, this.gazeState.intensity + dt * 2.5);
        hint = `凝视水彩晕染中 · ${Math.round(this.gazeState.progress * 100)}%`;
      } else if (this.gazeState.lingerTimer > 0) {
        this.gazeState.lingerTimer = Math.max(0, this.gazeState.lingerTimer - dt);
        hint = `余韵停留 · ${this.gazeState.lingerTimer.toFixed(1)}s`;
      } else if (this.gazeState.progress > 0.001) {
        this.gazeState.progress = Math.max(0, this.gazeState.progress - dt / 2.0);
        if (this.gazeState.progress < 0.15) this.gazeState.intensity = Math.max(0, this.gazeState.progress / 0.15);
        hint = '水彩退潮 · 回归厚壁琉璃';
      } else {
        this.gazeState.progress = 0;
        this.gazeState.intensity = 0;
        hint = '悬停模型触发水彩晕染 · 移开 1.2s 退回琉璃';
      }
      const eased = 1.0 - Math.pow(1.0 - this.gazeState.progress, 3);
      this.GAZE_SHARED.uBloomRadius.value = eased * maxRadius;
      this.GAZE_SHARED.uBloomIntensity.value = this.gazeState.intensity;
      if (this.callbacks.onGazeHint) this.callbacks.onGazeHint(hint);
    }

    this.controls.update();
    this.renderer.render(this.scene, this.camera);
  }
}
