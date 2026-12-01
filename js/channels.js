// ARKit channel definitions and the session file format.
// CHANNELS order matches FacialTest's FaceChannels.Names (recording schema). Never reorder.
export const CHANNELS = [
  'browDownLeft', 'browDownRight', 'browInnerUp', 'browOuterUpLeft', 'browOuterUpRight',
  'cheekPuff', 'cheekSquintLeft', 'cheekSquintRight',
  'eyeBlinkLeft', 'eyeBlinkRight', 'eyeLookDownLeft', 'eyeLookDownRight',
  'eyeLookInLeft', 'eyeLookInRight', 'eyeLookOutLeft', 'eyeLookOutRight',
  'eyeLookUpLeft', 'eyeLookUpRight', 'eyeSquintLeft', 'eyeSquintRight', 'eyeWideLeft', 'eyeWideRight',
  'jawForward', 'jawLeft', 'jawOpen', 'jawRight', 'mouthClose',
  'mouthDimpleLeft', 'mouthDimpleRight', 'mouthFrownLeft', 'mouthFrownRight', 'mouthFunnel',
  'mouthLeft', 'mouthLowerDownLeft', 'mouthLowerDownRight', 'mouthPressLeft', 'mouthPressRight',
  'mouthPucker', 'mouthRight', 'mouthRollLower', 'mouthRollUpper', 'mouthShrugLower', 'mouthShrugUpper',
  'mouthSmileLeft', 'mouthSmileRight', 'mouthStretchLeft', 'mouthStretchRight',
  'mouthUpperUpLeft', 'mouthUpperUpRight', 'noseSneerLeft', 'noseSneerRight', 'tongueOut',
];
const CHANNEL_SET = new Set(CHANNELS);

export const GROUPS = [
  { name: 'Brows', test: (n) => n.startsWith('brow') },
  { name: 'Eyes', test: (n) => n.startsWith('eye') },
  { name: 'Cheeks & nose', test: (n) => n.startsWith('cheek') || n.startsWith('nose') },
  { name: 'Jaw', test: (n) => n.startsWith('jaw') },
  { name: 'Mouth', test: (n) => n.startsWith('mouth') },
  { name: 'Tongue', test: (n) => n.startsWith('tongue') },
];

// Left/Right pairs that are mirror images of each other. Directional channels
// (jawLeft/jawRight, mouthLeft/mouthRight) and gaze (eyeLook*) are deliberately excluded.
const NOT_SYMMETRIC = /^(jaw|mouth)(Left|Right)$|^eyeLook/;
export function mirrorOf(name) {
  if (NOT_SYMMETRIC.test(name)) return null;
  if (name.endsWith('Left')) return name.slice(0, -4) + 'Right';
  if (name.endsWith('Right')) return name.slice(0, -5) + 'Left';
  return null;
}

// Swap every Left/Right channel (used if a detector reports sides from the camera's view).
export function swapSides(values) {
  const out = {};
  for (const c of CHANNELS) {
    let o = c;
    if (c.endsWith('Left')) o = c.slice(0, -4) + 'Right';
    else if (c.endsWith('Right')) o = c.slice(0, -5) + 'Left';
    out[o] = values[c];
  }
  return out;
}

export const FORMAT = 'arkit-expression-session';
export const FORMAT_VERSION = 2;
// Edited values may leave the standard ARKit 0-1 range: <0 reverses a shape, >1 exaggerates it.
export const VALUE_MIN = -1;
export const VALUE_MAX = 2;
const DECIMALS = 4;

export const clamp01 = (v) => Math.min(1, Math.max(0, v));
export const clampValue = (v) => Math.min(VALUE_MAX, Math.max(VALUE_MIN, v));
const round = (v) => Math.round(v * 10 ** DECIMALS) / 10 ** DECIMALS;
export const roundValue = round;

export function zeroValues() {
  const v = {}; for (const c of CHANNELS) v[c] = 0; return v;
}

export function normalizeValues(src, warnings, where) {
  const out = zeroValues();
  if (!src || typeof src !== 'object') return out;
  if (Array.isArray(src)) {
    if (src.length !== CHANNELS.length) warnings.push(`${where}: expected 52 values, found ${src.length}.`);
    CHANNELS.forEach((c, i) => { out[c] = fix(src[i], warnings, `${where}.${c}`); });
    return out;
  }
  for (const [k, raw] of Object.entries(src)) {
    if (!CHANNEL_SET.has(k)) { warnings.push(`${where}: unknown channel "${k}" ignored.`); continue; }
    out[k] = fix(raw, warnings, `${where}.${k}`);
  }
  return out;
}
function fix(raw, warnings, where) {
  const v = Number(raw);
  if (raw === null || raw === undefined || !Number.isFinite(v)) { warnings.push(`${where}: missing or not a number, set to 0.`); return 0; }
  if (v < VALUE_MIN || v > VALUE_MAX) warnings.push(`${where}: ${v} clamped to ${VALUE_MIN}..${VALUE_MAX}.`);
  return round(clampValue(v));
}

function valuesOut(v) {
  const o = {}; for (const c of CHANNELS) o[c] = round(clampValue(v[c] ?? 0)); return o;
}

export const HEAD_POSE_CONVENTION =
  "Degrees, subject's own frame (camera mirroring removed), intrinsic Y-X-Z order: " +
  "yaw = turn (+ toward subject's left), pitch = nod (+ chin up), roll = tilt (+ toward subject's left shoulder).";

export function buildSessionJSON(session) {
  const doc = {
    format: FORMAT,
    formatVersion: FORMAT_VERSION,
    tool: 'ARKit Expression Snapshot (web)',
    avatar: session.avatar,
    sessionCreatedUtc: session.createdUtc,
    savedUtc: new Date().toISOString(),
    channelOrder: CHANNELS,
    valueRange: [VALUE_MIN, VALUE_MAX],
    standardRange: [0, 1],
    headPoseConvention: HEAD_POSE_CONVENTION,
    expressions: session.expressions.map((e) => ({
      id: e.id,
      label: e.label,
      category: e.category || null,     // intended category: POS | NEU | NEG | null
      notes: e.notes || '',             // free-text comments
      source: e.source,
      createdUtc: e.createdUtc,
      modifiedUtc: e.modifiedUtc,
      values: valuesOut(e.values),
      detected: e.detected ? valuesOut(e.detected) : null,
      headPose: e.head ? { yaw: round(e.head.yaw), pitch: round(e.head.pitch), roll: round(e.head.roll) } : null,
    })),
  };
  return JSON.stringify(doc, null, 2);
}

const CATEGORY_ALIASES = { POS: 'POS', POSITIVE: 'POS', NEU: 'NEU', NEUTRAL: 'NEU', NEG: 'NEG', NEGATIVE: 'NEG' };
function normalizeCategory(raw, warnings, where) {
  if (raw === null || raw === undefined || raw === '') return null;
  const c = CATEGORY_ALIASES[String(raw).trim().toUpperCase()];
  if (!c) warnings.push(`${where}: unknown category "${raw}" ignored.`);
  return c || null;
}

let idCounter = 0;
export function newId() {
  idCounter += 1;
  return `${Date.now().toString(36)}-${idCounter.toString(36)}-${Math.random().toString(36).slice(2, 6)}`;
}

// Accepts this tool's session format and, for convenience, FacialTest FaceTake JSON.
export function parseSessionJSON(text) {
  const warnings = [];
  let doc;
  try { doc = JSON.parse(text); } catch (e) { throw new Error(`Not valid JSON: ${e.message}`); }
  if (!doc || typeof doc !== 'object') throw new Error('File does not contain a JSON object.');
  const now = new Date().toISOString();
  if (doc.format === FORMAT) {
    if (doc.formatVersion > FORMAT_VERSION) warnings.push(`File format version ${doc.formatVersion} is newer than this tool (${FORMAT_VERSION}); unknown fields are ignored.`);
    if (!Array.isArray(doc.expressions)) throw new Error('Session has no "expressions" list.');
    const seen = new Set();
    const expressions = doc.expressions.map((e, i) => {
      const where = `expression ${i + 1}`;
      let id = typeof e.id === 'string' && e.id ? e.id : newId();
      if (seen.has(id)) id = newId();
      seen.add(id);
      const hp = e.headPose;
      const head = hp && ['pitch', 'yaw', 'roll'].every((k) => Number.isFinite(Number(hp[k])))
        ? { yaw: Number(hp.yaw), pitch: Number(hp.pitch), roll: Number(hp.roll) } : null;
      return {
        id, label: String(e.label ?? `Expression ${i + 1}`), notes: String(e.notes ?? ''), category: normalizeCategory(e.category, warnings, where),
        source: String(e.source ?? 'imported'),
        createdUtc: e.createdUtc || now, modifiedUtc: e.modifiedUtc || e.createdUtc || now,
        values: normalizeValues(e.values, warnings, where),
        detected: e.detected ? normalizeValues(e.detected, warnings, `${where} (detected)`) : null,
        head,
      };
    });
    return { createdUtc: doc.sessionCreatedUtc || now, expressions, warnings };
  }
  if (Array.isArray(doc.frames) && Array.isArray(doc.channels)) {
    // FacialTest FaceTake: frames[].weights follow doc.channels order.
    const expressions = doc.frames.map((f, i) => {
      const obj = {};
      doc.channels.forEach((c, k) => { obj[c] = f.weights?.[k] ?? 0; });
      const where = `frame ${i + 1}`;
      return {
        id: newId(), category: null, label: doc.frames.length > 1 ? `${doc.label || 'FaceTake'} #${i + 1}` : (doc.label || 'FaceTake'),
        notes: 'Imported from FacialTest snapshot (head pose not imported: different axis convention)',
        source: 'facetake-import', createdUtc: doc.createdUtc || now, modifiedUtc: now,
        values: normalizeValues(obj, warnings, where), detected: null, head: null,
      };
    });
    return { createdUtc: now, expressions, warnings };
  }
  throw new Error(`Unrecognized file. Expected "format": "${FORMAT}".`);
}
