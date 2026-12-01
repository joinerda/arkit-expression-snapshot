// three.js avatar viewer: loads the GLB, drives ARKit morph targets, optional head pose.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { CHANNELS, clampValue } from './channels.js';

const ARKIT = new Set(CHANNELS);
const D2R = Math.PI / 180;

export class AvatarView {
  constructor(container, { preserveDrawingBuffer = false } = {}) {
    this.container = container;
    this.renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.0;
    container.appendChild(this.renderer.domElement);

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x2b2f36);
    const pmrem = new THREE.PMREMGenerator(this.renderer);
    this.scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    this.scene.environmentIntensity = 0.55;
    const key = new THREE.DirectionalLight(0xfff4e8, 2.2); key.position.set(0.8, 1.6, 1.6);
    const fill = new THREE.DirectionalLight(0xe8f0ff, 0.6); fill.position.set(-1.2, 1.0, 0.8);
    const rim = new THREE.DirectionalLight(0xffffff, 0.8); rim.position.set(0, 1.8, -1.5);
    this.scene.add(key, fill, rim, new THREE.HemisphereLight(0xffffff, 0x404040, 0.25));

    this.camera = new THREE.PerspectiveCamera(20, 1, 0.01, 50);
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = false;
    this.controls.minDistance = 0.25; this.controls.maxDistance = 4;
    this.controls.addEventListener('change', () => this.requestRender());

    this.bindings = new Map(); // channel -> [{mesh, index}]
    this.referenceNames = [];
    this.values = {};
    this.reference = null; // {name, amount}
    this.head = null; this.headPose = null;
    this.needsRender = true;
    this.resizeObserver = new ResizeObserver(() => this.resize());
    this.resizeObserver.observe(container);
    this.resize();
    const loop = () => { if (this.needsRender) { this.needsRender = false; this.renderer.render(this.scene, this.camera); } this.raf = requestAnimationFrame(loop); };
    loop();
  }

  requestRender() { this.needsRender = true; }

  resize() {
    const w = Math.max(1, this.container.clientWidth), h = Math.max(1, this.container.clientHeight);
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h; this.camera.updateProjectionMatrix();
    this.requestRender();
  }

  async load(url, onProgress) {
    const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
    const gltf = await loader.loadAsync(url, (e) => onProgress?.(e.total ? e.loaded / e.total : NaN));
    this.root = gltf.scene;
    this.scene.add(this.root);
    // Single-frame rest pose shipped with the model (out of the bind pose).
    const clip = gltf.animations.find((a) => a.name === 'Default') || gltf.animations[0];
    if (clip) { const mixer = new THREE.AnimationMixer(this.root); mixer.clipAction(clip).play(); mixer.setTime(0); }

    const morphMeshes = [];
    this.root.traverse((o) => {
      if (!o.isMesh) return;
      o.frustumCulled = false;
      if (o.material) { o.material.vertexColors = false; o.material.needsUpdate = true; }
      if (o.morphTargetDictionary) morphMeshes.push(o);
    });
    const refs = new Set();
    for (const mesh of morphMeshes) {
      for (const [name, index] of Object.entries(mesh.morphTargetDictionary)) {
        if (ARKIT.has(name)) {
          if (!this.bindings.has(name)) this.bindings.set(name, []);
          this.bindings.get(name).push({ mesh, index });
        } else refs.add(name);
      }
    }
    this.referenceNames = [...refs];
    this.refBindings = new Map();
    for (const mesh of morphMeshes) for (const n of this.referenceNames) {
      const index = mesh.morphTargetDictionary[n];
      if (index !== undefined) { if (!this.refBindings.has(n)) this.refBindings.set(n, []); this.refBindings.get(n).push({ mesh, index }); }
    }
    this.mappedCount = this.bindings.size;
    this.root.updateMatrixWorld(true);
    this.head = this.findHeadBone(morphMeshes[0]);
    if (this.head) {
      this.headRest = this.head.quaternion.clone();
      this.root.updateMatrixWorld(true);
      // Rotation of the head bone's parent relative to the avatar root (used to express pose in avatar space).
      const parentWorld = new THREE.Quaternion(); this.head.parent.getWorldQuaternion(parentWorld);
      const rootWorld = new THREE.Quaternion(); this.root.getWorldQuaternion(rootWorld);
      this.parentInRoot = rootWorld.clone().invert().multiply(parentWorld);
    }
    this.frame('face');
    this.apply();
    return { mapped: this.mappedCount, references: this.referenceNames, head: this.head?.name ?? null };
  }

  // The head bone is the head-named skeleton bone carrying the most skin weight on the face mesh.
  findHeadBone(mesh) {
    if (!mesh?.isSkinnedMesh) return null;
    const bones = mesh.skeleton.bones;
    const idx = mesh.geometry.getAttribute('skinIndex'), wt = mesh.geometry.getAttribute('skinWeight');
    const total = new Float64Array(bones.length);
    for (let i = 0; i < idx.count; i++) for (let k = 0; k < 4; k++) total[idx.getComponent(i, k)] += wt.getComponent(i, k);
    let best = -1, bestW = 0;
    bones.forEach((b, i) => { if (/(^|[-_.])(head|spine\.006)$/i.test(b.name) && total[i] > bestW) { best = i; bestW = total[i]; } });
    return best >= 0 ? bones[best] : null;
  }

  frame(mode = 'face') {
    if (!this.root) return;
    const target = new THREE.Vector3();
    if (this.head) {
      this.head.getWorldPosition(target);
      target.y += 0.07;
    } else {
      const box = new THREE.Box3().setFromObject(this.root); box.getCenter(target); target.y = box.max.y - 0.12;
    }
    const height = mode === 'face' ? 0.32 : 0.75;
    if (mode !== 'face') target.y -= 0.18;
    const dist = height / (2 * Math.tan((this.camera.fov * D2R) / 2));
    this.camera.position.set(target.x, target.y + 0.01, target.z + dist);
    this.controls.target.copy(target);
    this.controls.update();
    this.requestRender();
  }

  setValues(values) { this.values = values; this.apply(); }
  setReference(name, amount) { this.reference = name ? { name, amount } : null; this.apply(); }
  setHeadPose(pose) { this.headPose = pose; this.apply(); }

  apply() {
    const showRef = !!this.reference;
    for (const [name, list] of this.bindings) {
      const v = showRef ? 0 : clampValue(this.values[name] ?? 0); // linear: 2 = double the sculpt, -1 = reversed
      for (const b of list) b.mesh.morphTargetInfluences[b.index] = v;
    }
    if (this.refBindings) for (const [name, list] of this.refBindings) {
      const v = showRef && this.reference.name === name ? this.reference.amount : 0;
      for (const b of list) b.mesh.morphTargetInfluences[b.index] = v;
    }
    if (this.head) {
      const p = this.headPose;
      if (p) {
        // Avatar space: +X = avatar's left, +Y up, +Z forward. See HEAD_POSE_CONVENTION.
        const q = new THREE.Quaternion().setFromEuler(new THREE.Euler(-p.pitch * D2R, p.yaw * D2R, -p.roll * D2R, 'YXZ'));
        const local = this.parentInRoot.clone().invert().multiply(q).multiply(this.parentInRoot);
        this.head.quaternion.copy(local).multiply(this.headRest);
      } else this.head.quaternion.copy(this.headRest);
    }
    this.requestRender();
  }

  snapshotCanvas() { this.renderer.render(this.scene, this.camera); return this.renderer.domElement; }
}
