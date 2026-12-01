// Webcam + MediaPipe Face Landmarker, single-frame. Images stay in memory and are wiped after detection.
import { FilesetResolver, FaceLandmarker } from '../vendor/mediapipe/vision_bundle.mjs';
import * as THREE from 'three';
import { CHANNELS, clamp01, roundValue, swapSides } from './channels.js';

const R2D = 180 / Math.PI;
// Whether MediaPipe's Left/Right names refer to the camera's view of an unmirrored frame (true)
// rather than the subject's own sides (false). Verified false with tasks-vision 0.10.21: on an
// unmirrored render of the avatar with only its own left eye closed, MediaPipe reported
// eyeBlinkLeft 0.60 vs eyeBlinkRight 0.15 (one-sided smile: mouthSmileLeft 0.14 vs 0.07).
export const MEDIAPIPE_SIDES_ARE_CAMERA_VIEW = false;

export class SnapshotCapture {
  constructor() { this.landmarker = null; this.stream = null; this.delegate = null; }

  async init() {
    if (this.landmarker) return;
    const wasm = new URL('../vendor/mediapipe/wasm', import.meta.url).href;
    const model = new URL('../models/face_landmarker.task', import.meta.url).href;
    const fileset = await FilesetResolver.forVisionTasks(wasm);
    const opts = (delegate) => ({
      baseOptions: { modelAssetPath: model, delegate },
      runningMode: 'IMAGE', numFaces: 1,
      outputFaceBlendshapes: true, outputFacialTransformationMatrixes: true,
      minFaceDetectionConfidence: 0.5, minFacePresenceConfidence: 0.5,
    });
    try { this.landmarker = await FaceLandmarker.createFromOptions(fileset, opts('GPU')); this.delegate = 'GPU'; }
    catch (e) { console.warn('GPU delegate unavailable, using CPU', e); this.landmarker = await FaceLandmarker.createFromOptions(fileset, opts('CPU')); this.delegate = 'CPU'; }
  }

  async startCamera(video) {
    if (!navigator.mediaDevices?.getUserMedia) throw new Error('This browser does not allow camera access on this page (HTTPS is required).');
    this.stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: 'user', width: { ideal: 1280 }, height: { ideal: 720 } }, audio: false,
    });
    video.srcObject = this.stream;
    await video.play();
  }

  stopCamera(video) {
    if (this.stream) for (const t of this.stream.getTracks()) t.stop();
    this.stream = null;
    if (video) { video.pause(); video.srcObject = null; }
  }

  get cameraOn() { return !!this.stream; }

  // Grab one frame from the live video, run detection, and wipe the pixels.
  captureFromVideo(video) {
    const w = video.videoWidth, h = video.videoHeight;
    if (!w || !h) throw new Error('Camera is not ready yet.');
    const canvas = document.createElement('canvas');
    canvas.width = w; canvas.height = h;
    const ctx = canvas.getContext('2d', { willReadFrequently: false });
    ctx.drawImage(video, 0, 0, w, h);
    try { return this.detect(canvas); }
    finally { ctx.clearRect(0, 0, w, h); canvas.width = 0; canvas.height = 0; }
  }

  // source: any CanvasImageSource with an unmirrored image of the subject.
  detect(source) {
    const r = this.landmarker.detect(source);
    const cats = r.faceBlendshapes?.[0]?.categories;
    if (!cats || !cats.length) return null;
    let values = {};
    for (const c of CHANNELS) values[c] = 0;
    for (const { categoryName, score } of cats) if (categoryName in values) values[categoryName] = roundValue(clamp01(score));
    if (MEDIAPIPE_SIDES_ARE_CAMERA_VIEW) values = swapSides(values);
    let head = null;
    const m = r.facialTransformationMatrixes?.[0]?.data;
    if (m && m.length === 16) {
      // Face-model -> camera transform. Canonical face: +X = subject's left, +Y up, +Z toward camera,
      // the same axes as the avatar, so the rotation is the head pose relative to facing the camera.
      const q = new THREE.Quaternion(); new THREE.Matrix4().fromArray(m).decompose(new THREE.Vector3(), q, new THREE.Vector3());
      const e = new THREE.Euler().setFromQuaternion(q, 'YXZ');
      head = { yaw: roundValue(e.y * R2D), pitch: roundValue(-e.x * R2D), roll: roundValue(-e.z * R2D) };
    }
    return { values, head };
  }
}
