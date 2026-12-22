/**
 * SceneBuilderEngine — Multi-Asset XR Environment Builder & Dual-Camera Roaming Engine
 * Supports:
 *  - Multi-GLB async loading with template caching + built-in architectural primitives
 *  - Interactive TransformControls (translate/rotate/scale), raycast click-to-place & surface snap
 *  - Dual camera roaming: Overview OrbitControls <-> First-Person Walk/Fly (drag-look & PointerLock + WASD)
 *  - Smooth viewpoint bookmark transitions + 1.65m human-height FPS avatar beacon in Overview mode
 */
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { TransformControls } from 'three/addons/controls/TransformControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

export const ENV_PRESETS = {
  gallery: {
    label: '暗调展厅',
    bg: '#101824',
    fogColor: '#101824',
    floorColor: '#172130',
    gridMajor: '#3a5570',
    gridMinor: '#223042',
    keyColor: '#fff1dc',
    skyColor: '#b9daf2',
    groundColor: '#253242',
    exposure: 1.05,
  },
  golden: {
    label: '黄金日落',
    bg: '#1c181d',
    fogColor: '#1f191d',
    floorColor: '#231e21',
    gridMajor: '#7a5c44',
    gridMinor: '#3b2e28',
    keyColor: '#ffcb88',
    skyColor: '#ffd4a6',
    groundColor: '#3a2c29',
    exposure: 1.1,
  },
  daylight: {
    label: '清透日光',
    bg: '#233142',
    fogColor: '#263547',
    floorColor: '#29384a',
    gridMajor: '#5c7c99',
    gridMinor: '#34485c',
    keyColor: '#ffffff',
    skyColor: '#dff1ff',
    groundColor: '#485868',
    exposure: 1.12,
  },
  glacier: {
    label: '极昼冰川',
    bg: '#0f2230',
    fogColor: '#122938',
    floorColor: '#163040',
    gridMajor: '#4fa8bd',
    gridMinor: '#22475a',
    keyColor: '#d9f7ff',
    skyColor: '#9be7f7',
    groundColor: '#1e394a',
    exposure: 1.08,
  },
  night: {
    label: '暗夜剧场',
    bg: '#070b11',
    fogColor: '#070b11',
    floorColor: '#0d131d',
    gridMajor: '#2d455e',
    gridMinor: '#172230',
    keyColor: '#c4dcff',
    skyColor: '#698bb0',
    groundColor: '#121822',
    exposure: 0.98,
  },
};

export const PRIMITIVE_SPECS = {
  pedestal: { label: '展台底座 (0.6×0.75m)', dims: [0.6, 0.75, 0.6] },
  table: { label: '长展桌 (1.6×0.75m)', dims: [1.6, 0.75, 0.8] },
  wall: { label: '隔断展墙 (3.0×2.6m)', dims: [3.0, 2.6, 0.16] },
  floor_pad: { label: '区域地台 (3.0×0.06m)', dims: [3.0, 0.06, 3.0] },
  pillar: { label: '空间立柱 (0.35×2.8m)', dims: [0.35, 2.8, 0.35] },
  arch: { label: '门框廊架 (2.2×2.4m)', dims: [2.2, 2.4, 0.25] },
};

const DEG2RAD = Math.PI / 180;
const RAD2DEG = 180 / Math.PI;

export class SceneBuilderEngine {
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
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.container.appendChild(this.renderer.domElement);

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color('#101824');
    this.scene.fog = new THREE.FogExp2('#101824', 0.012);

    const pmrem = new THREE.PMREMGenerator(this.renderer);
    this.envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    pmrem.dispose();
    this.scene.environment = this.envTex;

    // Single shared camera for seamless transitions between Orbit & FPS
    this.camera = new THREE.PerspectiveCamera(50, 1, 0.04, 300);
    this.camera.rotation.order = 'YXZ';
    this.camera.position.set(5.8, 4.4, 6.4);

    // Overview OrbitControls
    this.orbitControls = new OrbitControls(this.camera, this.renderer.domElement);
    this.orbitControls.enableDamping = true;
    this.orbitControls.dampingFactor = 0.08;
    this.orbitControls.maxPolarAngle = Math.PI * 0.495;
    this.orbitControls.minDistance = 0.25;
    this.orbitControls.maxDistance = 85;
    this.orbitControls.target.set(0, 0.8, -0.6);

    // TransformControls Gizmo
    this.transformControls = new TransformControls(this.camera, this.renderer.domElement);
    this.transformControls.setSize(0.75);
    this.transformGizmoHelper =
      typeof this.transformControls.getHelper === 'function'
        ? this.transformControls.getHelper()
        : this.transformControls;
    this.scene.add(this.transformGizmoHelper);

    // Lighting
    this.hemiLight = new THREE.HemisphereLight('#b9daf2', '#253242', 0.95);
    this.scene.add(this.hemiLight);

    this.keyLight = new THREE.DirectionalLight('#fff1dc', 2.2);
    this.keyLight.position.set(7, 11, 6);
    this.keyLight.castShadow = true;
    this.keyLight.shadow.mapSize.set(2048, 2048);
    this.keyLight.shadow.camera.near = 0.5;
    this.keyLight.shadow.camera.far = 45;
    const d = 10;
    this.keyLight.shadow.camera.left = -d;
    this.keyLight.shadow.camera.right = d;
    this.keyLight.shadow.camera.top = d;
    this.keyLight.shadow.camera.bottom = -d;
    this.keyLight.shadow.bias = -0.0005;
    this.scene.add(this.keyLight);

    this.rimLight = new THREE.DirectionalLight('#7cd8ec', 0.55);
    this.rimLight.position.set(-6, 5, -7);
    this.scene.add(this.rimLight);

    // Environment floor, grids & XR spatial guides
    this.envGroup = new THREE.Group();
    this.scene.add(this.envGroup);
    this.floorMesh = null;
    this.gridMajor = null;
    this.gridMinor = null;
    this.guideGroup = new THREE.Group();
    this.scene.add(this.guideGroup);

    // Items container & selection box
    this.itemsGroup = new THREE.Group();
    this.scene.add(this.itemsGroup);
    this.instanceObjects = new Map(); // uid -> { data, root, inner, loading }
    this.selectedUid = null;
    this.selectionBox = null;
    this.gizmoMode = 'translate'; // 'select' | 'translate' | 'rotate' | 'scale'

    // First-person avatar beacon visible in Overview mode
    this.fpsBeacon = this._buildFpsBeacon();
    this.scene.add(this.fpsBeacon);

    // Raycast placement reticle
    this.placementReticle = this._buildPlacementReticle();
    this.placementReticle.visible = false;
    this.scene.add(this.placementReticle);
    this.pendingPlacement = null; // { kind, assetId, primitiveType, label, autoFitScale, color }

    // GLB template cache
    this.loader = new GLTFLoader();
    this.glbTemplateCache = new Map(); // url -> Promise<{ scene, size, center, minY }>
    this._activeLoads = 0;

    // Camera & Roaming state
    this.cameraMode = 'orbit'; // 'orbit' | 'fps'
    this.fpsSubMode = 'walk'; // 'walk' | 'fly'
    this.orbitFov = 50;
    this.fpsFov = 72;
    this.fpsEyeHeight = 1.65;
    this.fpsMoveSpeed = 3.2;
    this.fpsState = {
      pos: new THREE.Vector3(0, 1.65, 3.8),
      yawRad: 0,
      pitchRad: -0.1,
    };

    // Input & drag-look state
    this.keys = new Set();
    this._isDraggingLook = false;
    this._lastLookPos = { x: 0, y: 0 };
    this._pointerDownPos = { x: 0, y: 0 };
    this._raycaster = new THREE.Raycaster();
    this._ndc = new THREE.Vector2();
    this._activeSceneData = null;

    // Smooth camera fly-to tween
    this._flyTween = null;

    this._envConfig = {
      preset: 'gallery',
      floorSize: 12,
      showGrid: true,
      showFloor: true,
      roomGuide: 'room_8m',
      ambientIntensity: 0.95,
      keyIntensity: 2.2,
      fogDensity: 0.012,
    };

    this._rebuildFloorAndGrid();
    this._bindEvents();
    this.resize();

    this.clock = new THREE.Clock();
    this._rafId = 0;
    this._hudTick = 0;
    this._animate();
  }

  _buildFpsBeacon() {
    const g = new THREE.Group();
    const ring = new THREE.Mesh(
      new THREE.RingGeometry(0.18, 0.24, 28),
      new THREE.MeshBasicMaterial({ color: '#5ad8dc', side: THREE.DoubleSide, transparent: true, opacity: 0.85 })
    );
    ring.rotation.x = -Math.PI / 2;
    ring.position.y = 0.015;
    g.add(ring);

    const pole = new THREE.Mesh(
      new THREE.CylinderGeometry(0.025, 0.04, 1.55, 12),
      new THREE.MeshBasicMaterial({ color: '#5ad8dc', transparent: true, opacity: 0.35 })
    );
    pole.position.y = 0.775;
    g.add(pole);

    const head = new THREE.Mesh(
      new THREE.SphereGeometry(0.11, 16, 12),
      new THREE.MeshBasicMaterial({ color: '#8ef5f7', transparent: true, opacity: 0.8 })
    );
    head.position.y = 1.65;
    g.add(head);

    // Facing cone (-Z forward)
    const cone = new THREE.Mesh(
      new THREE.ConeGeometry(0.09, 0.28, 12),
      new THREE.MeshBasicMaterial({ color: '#f5d89a', transparent: true, opacity: 0.85 })
    );
    cone.rotation.x = -Math.PI / 2;
    cone.position.set(0, 1.65, -0.22);
    g.add(cone);

    return g;
  }

  _buildPlacementReticle() {
    const g = new THREE.Group();
    const outer = new THREE.Mesh(
      new THREE.RingGeometry(0.18, 0.22, 32),
      new THREE.MeshBasicMaterial({ color: '#6ee7b7', side: THREE.DoubleSide, transparent: true, opacity: 0.9 })
    );
    outer.rotation.x = -Math.PI / 2;
    outer.position.y = 0.008;
    const dot = new THREE.Mesh(
      new THREE.CircleGeometry(0.04, 16),
      new THREE.MeshBasicMaterial({ color: '#6ee7b7', side: THREE.DoubleSide })
    );
    dot.rotation.x = -Math.PI / 2;
    dot.position.y = 0.01;
    g.add(outer, dot);
    return g;
  }

  _rebuildFloorAndGrid() {
    while (this.envGroup.children.length) {
      const ch = this.envGroup.children.pop();
      ch.geometry?.dispose();
      ch.material?.dispose?.();
    }

    const size = Math.max(4, Math.min(80, Number(this._envConfig.floorSize) || 12));
    const preset = ENV_PRESETS[this._envConfig.preset] || ENV_PRESETS.gallery;

    const floorGeo = new THREE.PlaneGeometry(size, size);
    const floorMat = new THREE.MeshStandardMaterial({
      color: preset.floorColor,
      roughness: 0.88,
      metalness: 0.08,
    });
    this.floorMesh = new THREE.Mesh(floorGeo, floorMat);
    this.floorMesh.rotation.x = -Math.PI / 2;
    this.floorMesh.receiveShadow = true;
    this.floorMesh.visible = !!this._envConfig.showFloor;
    this.floorMesh.name = '__env_floor__';
    this.envGroup.add(this.floorMesh);

    const divisions = Math.max(4, Math.round(size));
    this.gridMajor = new THREE.GridHelper(size, divisions, preset.gridMajor, preset.gridMinor);
    this.gridMajor.position.y = 0.002;
    this.gridMajor.visible = !!this._envConfig.showGrid;
    this.envGroup.add(this.gridMajor);

    this._rebuildRoomGuide();
  }

  _rebuildRoomGuide() {
    while (this.guideGroup.children.length) {
      const ch = this.guideGroup.children.pop();
      ch.geometry?.dispose();
      ch.material?.dispose?.();
    }
    const mode = this._envConfig.roomGuide || 'none';
    if (mode === 'none') return;

    const addWireBox = (w, h, d, color, y = h / 2, z = 0) => {
      const geo = new THREE.BoxGeometry(w, h, d);
      const edges = new THREE.EdgesGeometry(geo);
      geo.dispose();
      const lines = new THREE.LineSegments(
        edges,
        new THREE.LineBasicMaterial({ color, transparent: true, opacity: 0.55 })
      );
      lines.position.set(0, y, z);
      this.guideGroup.add(lines);
    };

    if (mode === 'room_4m') {
      addWireBox(4.0, 2.8, 4.0, '#5ad8dc');
    } else if (mode === 'room_8m') {
      addWireBox(8.0, 3.5, 8.0, '#5ad8dc');
    } else if (mode === 'portal_042') {
      addWireBox(0.42, 0.42, 0.024, '#f5d89a', 0.21, 0.17);
      addWireBox(0.36, 0.36, 0.34, '#5ad8dc', 0.18, 0);
    }
  }

  _bindEvents() {
    const dom = this.renderer.domElement;

    this._onResize = () => this.resize();
    window.addEventListener('resize', this._onResize);
    if (typeof ResizeObserver !== 'undefined') {
      this._ro = new ResizeObserver(() => this.resize());
      this._ro.observe(this.container);
    }

    this.transformControls.addEventListener('dragging-changed', (event) => {
      if (this.cameraMode === 'orbit') {
        this.orbitControls.enabled = !event.value;
      }
      if (!event.value && this.selectedUid) {
        this._syncObjectToData(this.selectedUid);
        if (this.callbacks.onTransformChanged) {
          this.callbacks.onTransformChanged(this.selectedUid, this.getInstanceData(this.selectedUid));
        }
      }
    });

    this.transformControls.addEventListener('objectChange', () => {
      if (this.selectedUid) {
        if (this.selectionBox) this.selectionBox.update();
        this._syncObjectToData(this.selectedUid);
        if (this.callbacks.onTransformLive) {
          this.callbacks.onTransformLive(this.selectedUid, this.getInstanceData(this.selectedUid));
        }
      }
    });

    dom.addEventListener('pointerdown', (e) => {
      this._pointerDownPos = { x: e.clientX, y: e.clientY };
      if (this.cameraMode === 'fps' && e.button === 0 && document.pointerLockElement !== dom) {
        this._isDraggingLook = true;
        this._lastLookPos = { x: e.clientX, y: e.clientY };
      }
    });

    window.addEventListener('pointerup', (e) => {
      this._isDraggingLook = false;
      if (e.target !== dom) return;
      const dist = Math.hypot(e.clientX - this._pointerDownPos.x, e.clientY - this._pointerDownPos.y);
      if (dist > 5) return;
      if (this.transformControls.dragging) return;
      if (document.pointerLockElement === dom) return;

      if (this.pendingPlacement) {
        this._placeAtPointer(e);
        return;
      }
      if (e.button === 0) {
        this._pickInstanceAtPointer(e);
      }
    });

    dom.addEventListener('pointermove', (e) => {
      if (this.cameraMode === 'fps') {
        if (document.pointerLockElement === dom) {
          this._applyLookDelta(e.movementX || 0, e.movementY || 0);
        } else if (this._isDraggingLook) {
          const dx = e.clientX - this._lastLookPos.x;
          const dy = e.clientY - this._lastLookPos.y;
          this._lastLookPos = { x: e.clientX, y: e.clientY };
          this._applyLookDelta(dx, dy);
        }
      }

      if (this.pendingPlacement) {
        const hit = this._raycastPlacementSurface(e);
        if (hit) {
          this.placementReticle.position.copy(hit.point);
          this.placementReticle.visible = true;
        } else {
          this.placementReticle.visible = false;
        }
      }
    });

    dom.addEventListener('dblclick', () => {
      if (this.cameraMode === 'fps' && document.pointerLockElement !== dom) {
        this.requestPointerLock();
      }
    });

    this._onPointerLockChange = () => {
      const locked = document.pointerLockElement === dom;
      if (this.callbacks.onPointerLockChange) {
        this.callbacks.onPointerLockChange(locked);
      }
    };
    document.addEventListener('pointerlockchange', this._onPointerLockChange);

    this._onKeyDown = (e) => {
      if (!this.isVisible()) return;
      const tag = e.target?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || e.target?.isContentEditable) {
        return;
      }
      const code = e.code;
      this.keys.add(code);

      if (code === 'KeyV') {
        e.preventDefault();
        this.setCameraMode(this.cameraMode === 'orbit' ? 'fps' : 'orbit');
        return;
      }

      if (this.cameraMode === 'orbit') {
        if (code === 'KeyW') this.setGizmoMode('translate');
        else if (code === 'KeyE') this.setGizmoMode('rotate');
        else if (code === 'KeyR') this.setGizmoMode('scale');
        else if (code === 'KeyQ') this.setGizmoMode('select');
        else if (code === 'KeyF' && this.selectedUid) {
          e.preventDefault();
          this.focusInstance(this.selectedUid);
        } else if ((code === 'Delete' || code === 'Backspace') && this.selectedUid) {
          e.preventDefault();
          if (this.callbacks.onDeleteRequested) {
            this.callbacks.onDeleteRequested(this.selectedUid);
          }
        }
      }

      if (code === 'Escape' && this.pendingPlacement) {
        this.cancelPlacement();
      }
    };

    this._onKeyUp = (e) => {
      this.keys.delete(e.code);
    };

    window.addEventListener('keydown', this._onKeyDown);
    window.addEventListener('keyup', this._onKeyUp);
  }

  isVisible() {
    return this.container.offsetParent !== null;
  }

  resize() {
    const width = Math.max(100, this.container.clientWidth || 640);
    const height = Math.max(100, this.container.clientHeight || 480);
    this.camera.aspect = width / height;
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(width, height, false);
  }

  requestPointerLock() {
    const dom = this.renderer.domElement;
    if (dom.requestPointerLock) {
      dom.requestPointerLock();
    }
  }

  exitPointerLock() {
    if (document.pointerLockElement === this.renderer.domElement && document.exitPointerLock) {
      document.exitPointerLock();
    }
  }

  _applyLookDelta(dx, dy) {
    const sensitivity = 0.0026;
    this.fpsState.yawRad -= dx * sensitivity;
    this.fpsState.pitchRad = Math.max(
      -1.52,
      Math.min(1.52, this.fpsState.pitchRad - dy * sensitivity)
    );
  }

  // -------------------------------------------------------------------------
  // Scene Loading & Environment Configuration
  // -------------------------------------------------------------------------

  applyEnvironmentConfig(cfg) {
    this._envConfig = { ...this._envConfig, ...(cfg || {}) };
    const preset = ENV_PRESETS[this._envConfig.preset] || ENV_PRESETS.gallery;

    this.scene.background.set(preset.bg);
    const fogDensity = Math.max(0, Number(this._envConfig.fogDensity ?? 0.012));
    this.scene.fog = fogDensity > 0.0005 ? new THREE.FogExp2(preset.fogColor, fogDensity) : null;

    this.renderer.toneMappingExposure = preset.exposure;
    this.keyLight.color.set(preset.keyColor);
    this.keyLight.intensity = Number(this._envConfig.keyIntensity ?? 2.2);
    this.hemiLight.color.set(preset.skyColor);
    this.hemiLight.groundColor.set(preset.groundColor);
    this.hemiLight.intensity = Number(this._envConfig.ambientIntensity ?? 0.95);

    this._rebuildFloorAndGrid();
  }

  async loadScene(sceneData, resolveAssetUrl) {
    this._activeSceneData = sceneData;
    this._resolveAssetUrl = resolveAssetUrl;
    this.selectInstance(null);

    // Clear existing items
    for (const uid of [...this.instanceObjects.keys()]) {
      this._removeInstanceObject(uid);
    }

    this.applyEnvironmentConfig(sceneData?.environment || {});
    this._sceneType = sceneData?.sceneType || 'fullspace_scene';
    this._applySceneTypeViewport();

    const items = Array.isArray(sceneData?.items) ? sceneData.items : [];
    await Promise.all(items.map((item) => this.spawnInstance(item, resolveAssetUrl)));

    // Apply initial viewpoint if present
    const vps = Array.isArray(sceneData?.viewpoints) ? sceneData.viewpoints : [];
    if (vps.length > 0) {
      this.applyViewpointImmediate(vps[0]);
    } else {
      this.setCameraMode('orbit');
      this.resetOverviewCamera();
    }
  }

  async spawnInstance(itemData, resolveAssetUrl) {
    const resolver = resolveAssetUrl || this._resolveAssetUrl;
    const uid = itemData.uid;
    if (this.instanceObjects.has(uid)) {
      this._removeInstanceObject(uid);
    }

    const root = new THREE.Group();
    root.name = `instance_${uid}`;
    root.userData.instanceUid = uid;
    this._applyTransformToObject(root, itemData);
    root.visible = itemData.visible !== false;
    this.itemsGroup.add(root);

    const record = { data: itemData, root, inner: null, loading: itemData.kind === 'model' };
    this.instanceObjects.set(uid, record);

    if (itemData.kind === 'primitive') {
      const inner = this._buildPrimitiveMesh(itemData.primitiveType || 'pedestal', itemData.color || '#2d3e52');
      inner.traverse((obj) => {
        obj.userData.instanceUid = uid;
      });
      root.add(inner);
      record.inner = inner;
      record.loading = false;
      return record;
    }

    const url = resolver ? resolver(itemData.assetId) : `../app/src/main/assets/${itemData.assetId}`;
    this._setLoadingCount(1);
    try {
      const tpl = await this._loadGlbTemplate(url);
      if (!this.instanceObjects.has(uid)) return record; // deleted while loading
      const clone = tpl.scene.clone(true);

      // Wrapper aligning bottom-center to local (0, 0, 0)
      const inner = new THREE.Group();
      clone.position.set(-tpl.center.x, -tpl.minY, -tpl.center.z);
      clone.traverse((obj) => {
        obj.userData.instanceUid = uid;
        if (obj.isMesh) {
          obj.castShadow = true;
          obj.receiveShadow = true;
        }
      });
      inner.add(clone);
      root.add(inner);
      record.inner = inner;
      record.loading = false;
      record.rawSize = [tpl.size.x, tpl.size.y, tpl.size.z];

      if (this.selectedUid === uid && this.selectionBox) {
        this.selectionBox.update();
      }
      if (this.callbacks.onInstanceLoaded) {
        this.callbacks.onInstanceLoaded(uid, record);
      }
    } catch (err) {
      record.loading = false;
      // Fallback placeholder box on load failure
      const placeholder = this._buildErrorPlaceholder();
      placeholder.traverse((obj) => {
        obj.userData.instanceUid = uid;
      });
      root.add(placeholder);
      record.inner = placeholder;
      if (this.callbacks.onError) {
        this.callbacks.onError(`资产 ${itemData.assetId} 加载失败: ${err?.message || err}`);
      }
    } finally {
      this._setLoadingCount(-1);
    }
    return record;
  }

  _setLoadingCount(delta) {
    this._activeLoads = Math.max(0, this._activeLoads + delta);
    if (this.callbacks.onLoadingChange) {
      this.callbacks.onLoadingChange(this._activeLoads > 0, this._activeLoads);
    }
  }

  _loadGlbTemplate(url) {
    if (this.glbTemplateCache.has(url)) {
      return this.glbTemplateCache.get(url);
    }
    const promise = new Promise((resolve, reject) => {
      this.loader.load(
        url,
        (gltf) => {
          const scene = gltf.scene;
          scene.updateMatrixWorld(true);
          const box = new THREE.Box3().setFromObject(scene);
          const size = new THREE.Vector3();
          const center = new THREE.Vector3();
          box.getSize(size);
          box.getCenter(center);
          resolve({
            scene,
            size,
            center,
            minY: Number.isFinite(box.min.y) ? box.min.y : 0,
          });
        },
        undefined,
        (err) => {
          this.glbTemplateCache.delete(url);
          reject(err);
        }
      );
    });
    this.glbTemplateCache.set(url, promise);
    return promise;
  }

  _applySceneTypeViewport() {
    const isVolume = this._sceneType === 'shared_volume';
    if (this.orbitControls) {
      this.orbitControls.minDistance = isVolume ? 0.12 : 0.25;
      this.orbitControls.maxDistance = isVolume ? 2.6 : 85;
    }
    if (this.camera) {
      if (isVolume) {
        this.camera.position.set(0.85, 0.72, 1.05);
        this.orbitControls?.target?.set?.(0, 0.35, -0.1);
      }
    }
    this._rebuildFloorAndGrid();
    if (this._sceneTypeGuides) {
      this.guideGroup.remove(this._sceneTypeGuides);
    }
    this._sceneTypeGuides = new THREE.Group();
    this.guideGroup.add(this._sceneTypeGuides);
    if (isVolume) {
      const box = new THREE.BoxGeometry(0.42, 0.42, 0.42);
      const edges = new THREE.EdgesGeometry(box);
      const line = new THREE.LineSegments(
        edges,
        new THREE.LineBasicMaterial({ color: '#f9c74f', transparent: true, opacity: 0.85 }),
      );
      line.position.set(0, 0.21, 0);
      this._sceneTypeGuides.add(line);
    } else {
      const spawn = new THREE.Mesh(
        new THREE.ConeGeometry(0.18, 0.42, 12),
        new THREE.MeshBasicMaterial({ color: '#5ad8dc' }),
      );
      spawn.position.set(0, 0.21, 0);
      this._sceneTypeGuides.add(spawn);
    }
  }

  _buildPrimitiveMesh(ptype, colorHex) {
    const group = new THREE.Group();
    const mat = new THREE.MeshStandardMaterial({
      color: colorHex || '#2d3e52',
      roughness: 0.72,
      metalness: 0.14,
    });
    const trimMat = new THREE.MeshStandardMaterial({
      color: '#5ad8dc',
      roughness: 0.45,
      metalness: 0.25,
      emissive: '#10353a',
      emissiveIntensity: 0.35,
    });

    const addPart = (geo, material, x, y, z, isPrimary = true) => {
      const m = new THREE.Mesh(geo, material);
      m.position.set(x, y, z);
      m.castShadow = true;
      m.receiveShadow = true;
      m.userData.isPrimaryColor = isPrimary;
      group.add(m);
      return m;
    };

    if (ptype === 'pedestal') {
      addPart(new THREE.BoxGeometry(0.60, 0.72, 0.60), mat, 0, 0.36, 0, true);
      addPart(new THREE.BoxGeometry(0.64, 0.03, 0.64), trimMat, 0, 0.735, 0, false);
    } else if (ptype === 'table') {
      addPart(new THREE.BoxGeometry(1.60, 0.06, 0.80), mat, 0, 0.72, 0, true);
      for (const lx of [-0.70, 0.70]) {
        for (const lz of [-0.30, 0.30]) {
          addPart(new THREE.BoxGeometry(0.06, 0.69, 0.06), mat, lx, 0.345, lz, true);
        }
      }
    } else if (ptype === 'wall') {
      addPart(new THREE.BoxGeometry(3.0, 2.6, 0.16), mat, 0, 1.3, 0, true);
      addPart(new THREE.BoxGeometry(3.02, 0.08, 0.18), trimMat, 0, 0.04, 0, false);
    } else if (ptype === 'floor_pad') {
      addPart(new THREE.BoxGeometry(3.0, 0.06, 3.0), mat, 0, 0.03, 0, true);
    } else if (ptype === 'pillar') {
      addPart(new THREE.BoxGeometry(0.35, 2.8, 0.35), mat, 0, 1.4, 0, true);
      addPart(new THREE.BoxGeometry(0.42, 0.08, 0.42), trimMat, 0, 0.04, 0, false);
    } else if (ptype === 'arch') {
      addPart(new THREE.BoxGeometry(0.24, 2.2, 0.25), mat, -0.98, 1.1, 0, true);
      addPart(new THREE.BoxGeometry(0.24, 2.2, 0.25), mat, 0.98, 1.1, 0, true);
      addPart(new THREE.BoxGeometry(2.2, 0.22, 0.27), trimMat, 0, 2.29, 0, false);
    } else {
      addPart(new THREE.BoxGeometry(0.6, 0.6, 0.6), mat, 0, 0.3, 0, true);
    }
    return group;
  }

  _buildErrorPlaceholder() {
    const mesh = new THREE.Mesh(
      new THREE.BoxGeometry(0.35, 0.35, 0.35),
      new THREE.MeshBasicMaterial({ color: '#fca5a5', wireframe: true })
    );
    mesh.position.y = 0.175;
    return mesh;
  }

  _removeInstanceObject(uid) {
    const rec = this.instanceObjects.get(uid);
    if (!rec) return;
    if (this.selectedUid === uid) {
      this.selectInstance(null);
    }
    this.itemsGroup.remove(rec.root);
    if (rec.data.kind === 'primitive') {
      rec.root.traverse((obj) => {
        if (obj.isMesh) {
          obj.geometry?.dispose();
          obj.material?.dispose?.();
        }
      });
    }
    this.instanceObjects.delete(uid);
  }

  removeInstance(uid) {
    this._removeInstanceObject(uid);
  }

  updateInstanceTransform(uid, itemData) {
    const rec = this.instanceObjects.get(uid);
    if (!rec) return;
    rec.data = itemData;
    this._applyTransformToObject(rec.root, itemData);
    rec.root.visible = itemData.visible !== false;
    if (itemData.kind === 'primitive' && rec.inner) {
      const wantColor = itemData.color || '#2d3e52';
      rec.root.traverse((obj) => {
        if (obj.isMesh && obj.userData.isPrimaryColor && obj.material) {
          obj.material.color.set(wantColor);
        }
      });
    }
    if (this.selectedUid === uid) {
      if (itemData.locked || this.gizmoMode === 'select' || this.cameraMode === 'fps') {
        this.transformControls.detach();
      } else {
        this.transformControls.attach(rec.root);
      }
      if (this.selectionBox) this.selectionBox.update();
    }
  }

  _applyTransformToObject(obj, data) {
    const p = data.position || [0, 0, 0];
    const r = data.rotationDeg || [0, 0, 0];
    const s = data.scale || [1, 1, 1];
    obj.position.set(p[0], p[1], p[2]);
    obj.rotation.set(r[0] * DEG2RAD, r[1] * DEG2RAD, r[2] * DEG2RAD);
    obj.scale.set(s[0], s[1], s[2]);
    obj.updateMatrixWorld(true);
  }

  _syncObjectToData(uid) {
    const rec = this.instanceObjects.get(uid);
    if (!rec) return;
    const o = rec.root;
    rec.data.position = [
      Number(o.position.x.toFixed(3)),
      Number(o.position.y.toFixed(3)),
      Number(o.position.z.toFixed(3)),
    ];
    rec.data.rotationDeg = [
      Number((o.rotation.x * RAD2DEG).toFixed(1)),
      Number((o.rotation.y * RAD2DEG).toFixed(1)),
      Number((o.rotation.z * RAD2DEG).toFixed(1)),
    ];
    rec.data.scale = [
      Number(o.scale.x.toFixed(3)),
      Number(o.scale.y.toFixed(3)),
      Number(o.scale.z.toFixed(3)),
    ];
  }

  getInstanceData(uid) {
    return this.instanceObjects.get(uid)?.data || null;
  }

  // -------------------------------------------------------------------------
  // Selection, Gizmo, Placement & Surface Snap
  // -------------------------------------------------------------------------

  selectInstance(uid) {
    this.selectedUid = uid || null;
    if (this.selectionBox) {
      this.scene.remove(this.selectionBox);
      this.selectionBox.dispose();
      this.selectionBox = null;
    }
    this.transformControls.detach();

    const rec = uid ? this.instanceObjects.get(uid) : null;
    if (rec) {
      this.selectionBox = new THREE.BoxHelper(rec.root, '#5ad8dc');
      this.scene.add(this.selectionBox);
      if (this.cameraMode === 'orbit' && this.gizmoMode !== 'select' && !rec.data.locked) {
        this.transformControls.attach(rec.root);
      }
    }

    if (this.callbacks.onSelectionChanged) {
      this.callbacks.onSelectionChanged(uid, rec?.data || null);
    }
  }

  setGizmoMode(mode) {
    this.gizmoMode = mode;
    if (mode === 'translate' || mode === 'rotate' || mode === 'scale') {
      this.transformControls.setMode(mode);
    }
    const rec = this.selectedUid ? this.instanceObjects.get(this.selectedUid) : null;
    if (rec && this.cameraMode === 'orbit' && mode !== 'select' && !rec.data.locked) {
      this.transformControls.attach(rec.root);
    } else {
      this.transformControls.detach();
    }
    if (this.callbacks.onGizmoModeChanged) {
      this.callbacks.onGizmoModeChanged(mode);
    }
  }

  beginPlacement(spec) {
    this.pendingPlacement = spec;
    this.renderer.domElement.style.cursor = 'crosshair';
  }

  cancelPlacement() {
    this.pendingPlacement = null;
    this.placementReticle.visible = false;
    this.renderer.domElement.style.cursor = this.cameraMode === 'fps' ? 'grab' : 'default';
    if (this.callbacks.onPlacementCancelled) {
      this.callbacks.onPlacementCancelled();
    }
  }

  _raycastPlacementSurface(event) {
    const rect = this.renderer.domElement.getBoundingClientRect();
    this._ndc.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
    this._ndc.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
    this._raycaster.setFromCamera(this._ndc, this.camera);

    const targets = [...this.itemsGroup.children];
    if (this.floorMesh && this.floorMesh.visible) targets.push(this.floorMesh);
    const hits = this._raycaster.intersectObjects(targets, true);
    if (hits.length > 0) return hits[0];

    // Fallback plane y=0
    const plane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
    const pt = new THREE.Vector3();
    if (this._raycaster.ray.intersectPlane(plane, pt)) {
      return { point: pt };
    }
    return null;
  }

  _placeAtPointer(event) {
    const hit = this._raycastPlacementSurface(event);
    const spec = this.pendingPlacement;
    this.cancelPlacement();
    if (!hit || !spec) return;
    const pos = [
      Number(hit.point.x.toFixed(3)),
      Number(Math.max(0, hit.point.y).toFixed(3)),
      Number(hit.point.z.toFixed(3)),
    ];
    if (this.callbacks.onPlacementConfirm) {
      this.callbacks.onPlacementConfirm(spec, pos);
    }
  }

  _pickInstanceAtPointer(event) {
    const rect = this.renderer.domElement.getBoundingClientRect();
    this._ndc.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
    this._ndc.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
    this._raycaster.setFromCamera(this._ndc, this.camera);
    const hits = this._raycaster.intersectObjects(this.itemsGroup.children, true);
    if (!hits.length) {
      this.selectInstance(null);
      return;
    }
    let cur = hits[0].object;
    while (cur && !cur.userData.instanceUid) {
      cur = cur.parent;
    }
    this.selectInstance(cur?.userData?.instanceUid || null);
  }

  snapSelectedToSupport() {
    if (!this.selectedUid) return null;
    const rec = this.instanceObjects.get(this.selectedUid);
    if (!rec) return null;

    const prevVis = rec.root.visible;
    rec.root.visible = false;
    const targets = this.itemsGroup.children.filter((c) => c !== rec.root && c.visible);
    if (this.floorMesh) targets.push(this.floorMesh);

    const origin = new THREE.Vector3(rec.root.position.x, Math.max(rec.root.position.y + 0.08, 12.0), rec.root.position.z);
    this._raycaster.set(origin, new THREE.Vector3(0, -1, 0));
    const hits = this._raycaster.intersectObjects(targets, true);
    rec.root.visible = prevVis;

    // Pick highest surface strictly below or near current top, or floor y=0
    let targetY = 0.0;
    const curY = rec.root.position.y;
    for (const h of hits) {
      if (h.point.y <= curY + 0.5) {
        targetY = Math.max(0, h.point.y);
        break;
      }
    }
    rec.root.position.y = Number(targetY.toFixed(3));
    this._syncObjectToData(this.selectedUid);
    if (this.selectionBox) this.selectionBox.update();
    return rec.data;
  }

  focusInstance(uid) {
    const rec = this.instanceObjects.get(uid);
    if (!rec) return;
    const box = new THREE.Box3().setFromObject(rec.root);
    const center = new THREE.Vector3();
    const size = new THREE.Vector3();
    box.getCenter(center);
    box.getSize(size);
    const span = Math.max(size.x, size.y, size.z, 0.5);
    const dist = Math.max(1.2, span * 2.2);

    this.flyToViewpoint({
      mode: 'orbit',
      position: [center.x + dist * 0.65, center.y + dist * 0.45, center.z + dist * 0.78],
      target: [center.x, center.y, center.z],
      fov: this.orbitFov,
    });
  }

  // -------------------------------------------------------------------------
  // Dual Camera System: Orbit Overview <-> First-Person Roaming
  // -------------------------------------------------------------------------

  setCameraMode(mode) {
    const next = mode === 'fps' ? 'fps' : 'orbit';
    if (next === this.cameraMode) return;

    if (next === 'fps') {
      // Position FPS sensibly: if an instance is selected, stand 1.9m in front looking at it;
      // otherwise use the scene's first FPS entry viewpoint (or default entry pose).
      if (this.selectedUid && this.instanceObjects.has(this.selectedUid)) {
        const rec = this.instanceObjects.get(this.selectedUid);
        const target = new THREE.Vector3(rec.root.position.x, rec.root.position.y + 0.55, rec.root.position.z);
        const dirToCam = new THREE.Vector3().subVectors(this.camera.position, target);
        dirToCam.y = 0;
        if (dirToCam.lengthSq() < 0.01) dirToCam.set(0, 0, 1);
        dirToCam.normalize();
        const stand = target.clone().addScaledVector(dirToCam, 1.9);
        stand.y = this.fpsEyeHeight;
        this.fpsState.pos.copy(stand);
        this._lookFpsAt(target);
      } else {
        const entryVp = (this._activeSceneData?.viewpoints || []).find((v) => v.mode === 'fps');
        if (entryVp) {
          this.fpsEyeHeight = Math.max(0.2, Math.min(3.0, Number(entryVp.eyeHeight || 1.65)));
          this.fpsFov = Math.max(30, Math.min(110, Number(entryVp.fov || 72)));
          this.fpsState.pos.set(entryVp.position[0], entryVp.position[1], entryVp.position[2]);
          this.fpsState.yawRad = (entryVp.yawDeg || 0) * DEG2RAD;
          this.fpsState.pitchRad = (entryVp.pitchDeg || 0) * DEG2RAD;
        } else {
          this.fpsState.pos.set(0, this.fpsEyeHeight, 3.8);
          this._lookFpsAt(new THREE.Vector3(0, 1.0, 0));
        }
      }

      this.cameraMode = 'fps';
      this.orbitControls.enabled = false;
      this.transformControls.detach();
      this.fpsBeacon.visible = false;
      this.camera.fov = this.fpsFov;
      this.camera.updateProjectionMatrix();
      this._syncCameraFromFps();
      this.renderer.domElement.style.cursor = 'grab';
    } else {
      this.exitPointerLock();
      this.cameraMode = 'orbit';
      this.orbitControls.enabled = true;
      this.camera.fov = this.orbitFov;
      this.camera.updateProjectionMatrix();

      // Pull back smoothly from current FPS gaze to an overview angle
      const lookDir = new THREE.Vector3(0, 0, -1).applyEuler(
        new THREE.Euler(this.fpsState.pitchRad * 0.4, this.fpsState.yawRad, 0, 'YXZ')
      );
      const target = this.fpsState.pos.clone().addScaledVector(lookDir, 2.6);
      target.y = Math.max(0.4, target.y * 0.6);
      this.orbitControls.target.copy(target);
      this.camera.position.copy(this.fpsState.pos).addScaledVector(lookDir, -2.5).add(new THREE.Vector3(0, 2.0, 0));
      this.orbitControls.update();

      this._updateFpsBeacon();
      this.fpsBeacon.visible = true;
      if (this.selectedUid) this.selectInstance(this.selectedUid);
      this.renderer.domElement.style.cursor = this.pendingPlacement ? 'crosshair' : 'default';
    }

    if (this.callbacks.onCameraModeChanged) {
      this.callbacks.onCameraModeChanged(this.cameraMode, this.fpsSubMode);
    }
  }

  setFpsSubMode(subMode) {
    this.fpsSubMode = subMode === 'fly' ? 'fly' : 'walk';
    if (this.fpsSubMode === 'walk' && this.cameraMode === 'fps') {
      this.fpsState.pos.y = this.fpsEyeHeight;
    }
    if (this.callbacks.onCameraModeChanged) {
      this.callbacks.onCameraModeChanged(this.cameraMode, this.fpsSubMode);
    }
  }

  setFpsEyeHeight(heightM) {
    this.fpsEyeHeight = Math.max(0.2, Math.min(3.0, Number(heightM) || 1.65));
    if (this.cameraMode === 'fps' && this.fpsSubMode === 'walk') {
      this.fpsState.pos.y = this.fpsEyeHeight;
      this._syncCameraFromFps();
    }
    this._updateFpsBeacon();
  }

  setFpsFov(fov) {
    this.fpsFov = Math.max(30, Math.min(110, Number(fov) || 72));
    if (this.cameraMode === 'fps') {
      this.camera.fov = this.fpsFov;
      this.camera.updateProjectionMatrix();
    }
  }

  setFpsMoveSpeed(speed) {
    this.fpsMoveSpeed = Math.max(0.4, Math.min(18.0, Number(speed) || 3.2));
  }

  _lookFpsAt(targetVec) {
    const dir = new THREE.Vector3().subVectors(targetVec, this.fpsState.pos).normalize();
    this.fpsState.yawRad = Math.atan2(-dir.x, -dir.z);
    this.fpsState.pitchRad = Math.asin(Math.max(-0.96, Math.min(0.96, dir.y)));
  }

  _syncCameraFromFps() {
    this.camera.position.copy(this.fpsState.pos);
    this.camera.rotation.set(this.fpsState.pitchRad, this.fpsState.yawRad, 0, 'YXZ');
  }

  _updateFpsBeacon() {
    this.fpsBeacon.position.set(this.fpsState.pos.x, 0, this.fpsState.pos.z);
    this.fpsBeacon.rotation.y = this.fpsState.yawRad;
  }

  resetOverviewCamera() {
    this.flyToViewpoint({
      mode: 'orbit',
      position: [5.8, 4.4, 6.4],
      target: [0, 0.8, -0.6],
      fov: 50,
    });
  }

  captureCurrentViewpoint(name) {
    if (this.cameraMode === 'fps') {
      const lookDir = new THREE.Vector3(0, 0, -1).applyEuler(
        new THREE.Euler(this.fpsState.pitchRad, this.fpsState.yawRad, 0, 'YXZ')
      );
      const tgt = this.fpsState.pos.clone().addScaledVector(lookDir, 2.5);
      return {
        id: `vp_${Date.now()}`,
        name: name || '第一人称视角',
        mode: 'fps',
        position: [
          Number(this.fpsState.pos.x.toFixed(3)),
          Number(this.fpsState.pos.y.toFixed(3)),
          Number(this.fpsState.pos.z.toFixed(3)),
        ],
        target: [
          Number(tgt.x.toFixed(3)),
          Number(tgt.y.toFixed(3)),
          Number(tgt.z.toFixed(3)),
        ],
        yawDeg: Number((this.fpsState.yawRad * RAD2DEG).toFixed(1)),
        pitchDeg: Number((this.fpsState.pitchRad * RAD2DEG).toFixed(1)),
        fov: Number(this.fpsFov.toFixed(1)),
        eyeHeight: Number(this.fpsEyeHeight.toFixed(2)),
      };
    }

    const fwd = new THREE.Vector3();
    this.camera.getWorldDirection(fwd);
    const yawDeg = Math.atan2(-fwd.x, -fwd.z) * RAD2DEG;
    const pitchDeg = Math.asin(Math.max(-0.95, Math.min(0.95, fwd.y))) * RAD2DEG;
    return {
      id: `vp_${Date.now()}`,
      name: name || '全局视角',
      mode: 'orbit',
      position: [
        Number(this.camera.position.x.toFixed(3)),
        Number(this.camera.position.y.toFixed(3)),
        Number(this.camera.position.z.toFixed(3)),
      ],
      target: [
        Number(this.orbitControls.target.x.toFixed(3)),
        Number(this.orbitControls.target.y.toFixed(3)),
        Number(this.orbitControls.target.z.toFixed(3)),
      ],
      yawDeg: Number(yawDeg.toFixed(1)),
      pitchDeg: Number(pitchDeg.toFixed(1)),
      fov: Number(this.orbitFov.toFixed(1)),
      eyeHeight: Number(this.fpsEyeHeight.toFixed(2)),
    };
  }

  applyViewpointImmediate(vp) {
    if (!vp) return;
    this._flyTween = null;
    if (vp.mode === 'fps') {
      this.cameraMode = 'fps';
      this.orbitControls.enabled = false;
      this.transformControls.detach();
      this.fpsBeacon.visible = false;
      this.fpsEyeHeight = Number(vp.eyeHeight || 1.65);
      this.fpsFov = Number(vp.fov || 72);
      this.fpsState.pos.set(vp.position[0], vp.position[1], vp.position[2]);
      this.fpsState.yawRad = (vp.yawDeg || 0) * DEG2RAD;
      this.fpsState.pitchRad = (vp.pitchDeg || 0) * DEG2RAD;
      this.camera.fov = this.fpsFov;
      this.camera.updateProjectionMatrix();
      this._syncCameraFromFps();
    } else {
      this.exitPointerLock();
      this.cameraMode = 'orbit';
      this.orbitControls.enabled = true;
      this.orbitFov = Number(vp.fov || 50);
      this.camera.fov = this.orbitFov;
      this.camera.updateProjectionMatrix();
      this.camera.position.set(vp.position[0], vp.position[1], vp.position[2]);
      const t = vp.target || [0, 0.8, 0];
      this.orbitControls.target.set(t[0], t[1], t[2]);
      this.orbitControls.update();
      this._updateFpsBeacon();
      this.fpsBeacon.visible = true;
      if (this.selectedUid) this.selectInstance(this.selectedUid);
    }
    if (this.callbacks.onCameraModeChanged) {
      this.callbacks.onCameraModeChanged(this.cameraMode, this.fpsSubMode);
    }
  }

  flyToViewpoint(vp) {
    if (!vp) return;
    this.exitPointerLock();
    const startPos = this.camera.position.clone();
    const startQuat = this.camera.quaternion.clone();
    const startFov = this.camera.fov;

    const endPos = new THREE.Vector3(vp.position[0], vp.position[1], vp.position[2]);
    let endQuat = new THREE.Quaternion();
    const endFov = Number(vp.fov || (vp.mode === 'fps' ? 72 : 50));

    if (vp.mode === 'fps') {
      const euler = new THREE.Euler((vp.pitchDeg || 0) * DEG2RAD, (vp.yawDeg || 0) * DEG2RAD, 0, 'YXZ');
      endQuat.setFromEuler(euler);
    } else {
      const m = new THREE.Matrix4().lookAt(
        endPos,
        new THREE.Vector3(...(vp.target || [0, 0.8, 0])),
        new THREE.Vector3(0, 1, 0)
      );
      endQuat.setFromRotationMatrix(m);
    }

    this.orbitControls.enabled = false;
    this._flyTween = {
      elapsed: 0,
      duration: 0.42,
      startPos,
      endPos,
      startQuat,
      endQuat,
      startFov,
      endFov,
      targetVp: vp,
    };
  }

  capturePngDataUrl() {
    const prevBox = this.selectionBox ? this.selectionBox.visible : false;
    const prevGizmo = this.transformGizmoHelper.visible;
    if (this.selectionBox) this.selectionBox.visible = false;
    this.transformGizmoHelper.visible = false;
    this.renderer.render(this.scene, this.camera);
    const dataUrl = this.renderer.domElement.toDataURL('image/png');
    if (this.selectionBox) this.selectionBox.visible = prevBox;
    this.transformGizmoHelper.visible = prevGizmo;
    return dataUrl;
  }

  // -------------------------------------------------------------------------
  // Animation & Per-Frame Update
  // -------------------------------------------------------------------------

  _animate() {
    this._rafId = requestAnimationFrame(() => this._animate());
    const dt = Math.min(this.clock.getDelta(), 0.05);

    if (this._flyTween) {
      const tw = this._flyTween;
      tw.elapsed += dt;
      const rawT = Math.min(1, tw.elapsed / tw.duration);
      const t = 1 - Math.pow(1 - rawT, 3);
      this.camera.position.lerpVectors(tw.startPos, tw.endPos, t);
      this.camera.quaternion.slerpQuaternions(tw.startQuat, tw.endQuat, t);
      this.camera.fov = tw.startFov + (tw.endFov - tw.startFov) * t;
      this.camera.updateProjectionMatrix();
      if (rawT >= 1) {
        const vp = tw.targetVp;
        this._flyTween = null;
        this.applyViewpointImmediate(vp);
      }
      this.renderer.render(this.scene, this.camera);
      return;
    }

    if (this.cameraMode === 'fps') {
      this._stepFpsMovement(dt);
      this._syncCameraFromFps();
    } else {
      this.orbitControls.update();
    }

    this._hudTick += dt;
    if (this._hudTick >= 0.1 && this.callbacks.onCameraTelemetry) {
      this._hudTick = 0;
      const pos = this.camera.position;
      this.callbacks.onCameraTelemetry({
        mode: this.cameraMode,
        subMode: this.fpsSubMode,
        pos: [pos.x.toFixed(2), pos.y.toFixed(2), pos.z.toFixed(2)],
        eyeHeight: this.fpsEyeHeight.toFixed(2),
        fov: Math.round(this.camera.fov),
      });
    }

    this.renderer.render(this.scene, this.camera);
  }

  _stepFpsMovement(dt) {
    if (!this.isVisible()) return;
    let moveForward = 0;
    let moveRight = 0;
    let moveUp = 0;

    if (this.keys.has('KeyW') || this.keys.has('ArrowUp')) moveForward += 1;
    if (this.keys.has('KeyS') || this.keys.has('ArrowDown')) moveForward -= 1;
    if (this.keys.has('KeyD') || this.keys.has('ArrowRight')) moveRight += 1;
    if (this.keys.has('KeyA') || this.keys.has('ArrowLeft')) moveRight -= 1;

    if (this.fpsSubMode === 'fly') {
      if (this.keys.has('Space') || this.keys.has('KeyE')) moveUp += 1;
      if (this.keys.has('KeyC') || this.keys.has('KeyQ')) moveUp -= 1;
    }

    if (moveForward === 0 && moveRight === 0 && moveUp === 0) return;

    const sprint = this.keys.has('ShiftLeft') || this.keys.has('ShiftRight') ? 2.4 : 1.0;
    const speed = this.fpsMoveSpeed * sprint * dt;

    const dir = new THREE.Vector3();
    if (this.fpsSubMode === 'fly') {
      const lookQuat = new THREE.Quaternion().setFromEuler(
        new THREE.Euler(this.fpsState.pitchRad, this.fpsState.yawRad, 0, 'YXZ')
      );
      const fwd = new THREE.Vector3(0, 0, -1).applyQuaternion(lookQuat);
      const right = new THREE.Vector3(1, 0, 0).applyQuaternion(lookQuat);
      dir.addScaledVector(fwd, moveForward).addScaledVector(right, moveRight);
      dir.y += moveUp;
    } else {
      const sinY = Math.sin(this.fpsState.yawRad);
      const cosY = Math.cos(this.fpsState.yawRad);
      const fwd = new THREE.Vector3(-sinY, 0, -cosY);
      const right = new THREE.Vector3(cosY, 0, -sinY);
      dir.addScaledVector(fwd, moveForward).addScaledVector(right, moveRight);
    }

    if (dir.lengthSq() > 0.0001) {
      dir.normalize().multiplyScalar(speed);
      this.fpsState.pos.add(dir);
      if (this.fpsSubMode === 'walk') {
        this.fpsState.pos.y = this.fpsEyeHeight;
      } else {
        this.fpsState.pos.y = Math.max(0.1, Math.min(60, this.fpsState.pos.y));
      }
    }
  }
}
