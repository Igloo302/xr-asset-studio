// Single-WebGL Offscreen 3D Thumbnail Queue Renderer

let _threePromise = null;
async function loadThreeDeps() {
  if (!_threePromise) {
    _threePromise = Promise.all([
      import('three'),
      import('three/addons/loaders/GLTFLoader.js'),
      import('three/addons/environments/RoomEnvironment.js'),
    ]);
  }
  return _threePromise;
}

const TEXTURE_MAP_KEYS = [
  'map',
  'normalMap',
  'roughnessMap',
  'metalnessMap',
  'emissiveMap',
  'aoMap',
  'alphaMap',
  'bumpMap',
  'displacementMap',
];

function disposeMaterialTextures(material) {
  if (!material) return;
  TEXTURE_MAP_KEYS.forEach((key) => {
    const tex = material[key];
    if (tex && typeof tex.dispose === 'function') tex.dispose();
  });
  if (typeof material.dispose === 'function') material.dispose();
}

function disposeSceneGraph(root) {
  root.traverse((obj) => {
    if (obj.geometry) obj.geometry.dispose();
    if (obj.material) {
      const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
      mats.forEach(disposeMaterialTextures);
    }
  });
}

export async function resizeDataUrlToSquarePng(dataUrl, size = 256) {
  const img = new Image();
  await new Promise((resolve, reject) => {
    img.onload = resolve;
    img.onerror = () => reject(new Error('Failed to decode screenshot'));
    img.src = dataUrl;
  });
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  const crop = Math.min(img.width, img.height);
  const sx = (img.width - crop) / 2;
  const sy = (img.height - crop) / 2;
  ctx.drawImage(img, sx, sy, crop, crop, 0, 0, size, size);
  return canvas.toDataURL('image/png');
}

export class ThumbnailQueueRenderer {
  constructor() {
    this._renderer = null;
    this._pmrem = null;
    this._envTex = null;
    this._cancelled = false;
    this._running = false;
  }

  cancel() {
    this._cancelled = true;
  }

  isRunning() {
    return this._running;
  }

  async _ensureRenderer() {
    const [THREE, { GLTFLoader }, { RoomEnvironment }] = await loadThreeDeps();
    if (!this._renderer) {
      const canvas = document.createElement('canvas');
      canvas.width = 256;
      canvas.height = 256;
      this._renderer = new THREE.WebGLRenderer({
        canvas,
        antialias: true,
        alpha: true,
        preserveDrawingBuffer: true,
      });
      this._renderer.setSize(256, 256, false);
      this._renderer.outputColorSpace = THREE.SRGBColorSpace;
      this._renderer.toneMapping = THREE.ACESFilmicToneMapping;
      this._renderer.toneMappingExposure = 1.1;
      this._pmrem = new THREE.PMREMGenerator(this._renderer);
      this._envTex = this._pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    }
    return { THREE, GLTFLoader };
  }

  async renderSingle(webUrl) {
    const { THREE, GLTFLoader } = await this._ensureRenderer();
    const loader = new GLTFLoader();
    const gltf = await loader.loadAsync(webUrl);
    const scene = new THREE.Scene();
    scene.environment = this._envTex;

    const hemi = new THREE.HemisphereLight(0xdbeafe, 0x0f172a, 0.85);
    const key = new THREE.DirectionalLight(0xfff7ed, 1.35);
    key.position.set(2.5, 4, 3);
    const fill = new THREE.DirectionalLight(0x93c5fd, 0.5);
    fill.position.set(-2.5, 2.5, 2);
    const rim = new THREE.DirectionalLight(0xffffff, 0.9);
    rim.position.set(-1.5, 3, -4);
    scene.add(hemi, key, fill, rim);

    const root = gltf.scene || gltf.scenes?.[0];
    if (!root) throw new Error('Empty GLB scene');
    scene.add(root);

    const box = new THREE.Box3().setFromObject(root);
    const center = new THREE.Vector3();
    const sphere = new THREE.Sphere();
    box.getCenter(center);
    box.getBoundingSphere(sphere);
    const radius = Math.max(sphere.radius, 0.001);

    const camera = new THREE.PerspectiveCamera(38, 1, radius * 0.005, radius * 80);
    const fovRad = (camera.fov * Math.PI) / 180;
    const dist = (radius / Math.sin(fovRad / 2)) * 1.12;
    camera.position.set(center.x + dist * 0.62, center.y + dist * 0.38, center.z + dist * 0.72);
    camera.lookAt(center);
    camera.updateProjectionMatrix();

    this._renderer.setClearColor(0x0b1220, 1);
    this._renderer.render(scene, camera);
    const dataUrl = this._renderer.domElement.toDataURL('image/png');

    disposeSceneGraph(root);

    return dataUrl;
  }

  async runQueue(items, { onProgress, onItemDone, onError } = {}) {
    if (this._running) return;
    this._running = true;
    this._cancelled = false;
    const total = items.length;
    try {
      for (let i = 0; i < total; i++) {
        if (this._cancelled) break;
        await new Promise((r) => setTimeout(r, 0));
        const item = items[i];
        onProgress?.(i + 1, total, item);
        try {
          const dataUrl = await this.renderSingle(item.webUrl);
          await onItemDone?.(item, dataUrl);
        } catch (err) {
          onError?.(item, err);
        }
      }
    } finally {
      this._running = false;
    }
  }
}