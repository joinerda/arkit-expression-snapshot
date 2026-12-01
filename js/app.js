import { CHANNELS, GROUPS, mirrorOf, zeroValues, clampValue, VALUE_MIN, VALUE_MAX, roundValue, newId, buildSessionJSON, parseSessionJSON } from './channels.js';
const SPAN = VALUE_MAX - VALUE_MIN;
const trackPos = (v) => `calc(7px + ${(v - VALUE_MIN) / SPAN} * (100% - 14px))`;
import { AvatarView } from './avatar.js';
import { SnapshotCapture } from './capture.js';

const AVATAR_URL = 'avatars/rocketbox_female_adult_02.glb';
const AVATAR_NAME = 'Microsoft Rocketbox Female_Adult_02 (MIT)';
const $ = (id) => document.getElementById(id);

const state = {
  session: { createdUtc: new Date().toISOString(), avatar: AVATAR_NAME, expressions: [] },
  selectedId: null,
  dirty: false,
  busy: false,
  present: false,
};
const CAT_NAMES = { POS: 'Positive', NEU: 'Neutral', NEG: 'Negative' };
const capture = new SnapshotCapture();
let avatar;
const sliderRows = new Map(); // channel -> {row, range, num, det}

// ---------- helpers ----------
function setStatus(msg, kind = '') { const el = $('status'); el.textContent = msg; el.className = `status ${kind}`; }
function selected() { return state.session.expressions.find((e) => e.id === state.selectedId) || null; }
function markDirty() { state.dirty = true; }
function nowIso() { return new Date().toISOString(); }
function fmtTime(iso) { try { return new Date(iso).toLocaleString(); } catch { return iso; } }
function isEdited(e) { return !!e.detected && CHANNELS.some((c) => Math.abs((e.values[c] ?? 0) - (e.detected[c] ?? 0)) > 1e-4); }
function nextDefaultLabel() { return `Snapshot ${state.session.expressions.length + 1}`; }

// ---------- sliders ----------
function buildSliders() {
  const host = $('sliders');
  host.innerHTML = '';
  for (const g of GROUPS) {
    const names = CHANNELS.filter(g.test);
    const title = document.createElement('div'); title.className = 'group-title'; title.textContent = g.name; title.dataset.group = g.name;
    host.appendChild(title);
    for (const c of names) {
      const row = document.createElement('div'); row.className = 'ch'; row.dataset.channel = c; row.dataset.group = g.name;
      const label = document.createElement('label'); label.textContent = c; label.title = `${c} — double-click to reset to detected value`;
      const track = document.createElement('div'); track.className = 'track';
      const range = document.createElement('input'); range.type = 'range'; range.min = VALUE_MIN; range.max = VALUE_MAX; range.step = 0.01; range.value = 0;
      range.setAttribute('aria-label', c);
      const det = document.createElement('div'); det.className = 'det'; det.hidden = true; det.title = 'Detected value';
      track.append(range, det);
      const num = document.createElement('input'); num.type = 'number'; num.min = VALUE_MIN; num.max = VALUE_MAX; num.step = 0.01; num.value = '0';
      num.setAttribute('aria-label', `${c} value`);
      row.append(label, track, num);
      host.appendChild(row);
      range.addEventListener('input', () => setChannel(c, Number(range.value)));
      num.addEventListener('change', () => setChannel(c, Number(num.value)));
      label.addEventListener('dblclick', () => { const e = selected(); if (e?.detected) setChannel(c, e.detected[c]); });
      sliderRows.set(c, { row, range, num, det });
    }
  }
}

function setChannel(c, v, { link = true } = {}) {
  const e = selected(); if (!e) return;
  v = Number.isFinite(v) ? roundValue(clampValue(v)) : 0;
  e.values[c] = v;
  const partner = mirrorOf(c);
  if (link && partner && $('linkChk').checked) e.values[partner] = v;
  e.modifiedUtc = nowIso();
  markDirty();
  refreshSliderValues([c, partner].filter(Boolean));
  avatar?.setValues(e.values);
  renderListItem(e);
}

function refreshSliderValues(only = CHANNELS) {
  const e = selected();
  for (const c of only) {
    const r = sliderRows.get(c); if (!r) continue;
    const v = e ? (e.values[c] ?? 0) : 0;
    r.range.value = v;
    if (document.activeElement !== r.num) r.num.value = v.toFixed(2);
    const d = e?.detected ? e.detected[c] : null;
    r.det.hidden = d === null || d === undefined;
    if (!r.det.hidden) r.det.style.left = trackPos(d);
    r.num.classList.toggle('extended', v < 0 || v > 1);
    r.row.classList.toggle('changed', d !== null && d !== undefined && Math.abs(v - d) > 1e-4);
  }
}

function applyFilter() {
  const q = $('filterInput').value.trim().toLowerCase();
  const visibleGroups = new Set();
  for (const [c, r] of sliderRows) {
    const show = !q || c.toLowerCase().includes(q);
    r.row.hidden = !show; if (show) visibleGroups.add(r.row.dataset.group);
  }
  for (const t of $('sliders').querySelectorAll('.group-title')) t.hidden = !visibleGroups.has(t.dataset.group);
}

// ---------- snapshot list ----------
function renderList() {
  const ul = $('snapList'); ul.innerHTML = '';
  for (const e of state.session.expressions) ul.appendChild(makeListItem(e));
  $('snapCount').textContent = state.session.expressions.length;
  updateButtons();
}
function makeListItem(e) {
  const li = document.createElement('li'); li.dataset.id = e.id;
  li.classList.toggle('selected', e.id === state.selectedId);
  const name = document.createElement('span'); name.className = 'name'; name.textContent = e.label || '(unnamed)';
  const badge = document.createElement('span'); badge.className = 'badge';
  const sub = document.createElement('span'); sub.className = 'sub';
  fillListItem(e, name, badge, sub);
  li.append(name, badge, sub);
  li.addEventListener('click', () => select(e.id));
  return li;
}
function fillListItem(e, name, badge, sub) {
  if (state.present) {
    name.textContent = `Face ${state.session.expressions.indexOf(e) + 1}`;
    badge.textContent = ''; sub.textContent = '';
    return;
  }
  name.textContent = e.label || '(unnamed)';
  const edited = isEdited(e);
  badge.textContent = e.detected ? (edited ? 'edited' : 'detected') : e.source === 'manual' ? 'manual' : 'imported';
  badge.classList.toggle('edited', edited);
  sub.innerHTML = '';
  if (e.category) { const t = document.createElement('span'); t.className = `cat-tag cat-${e.category}`; t.textContent = CAT_NAMES[e.category]; sub.append(t, ' · '); }
  sub.append(fmtTime(e.createdUtc));
}
function renderListItem(e) {
  const li = $('snapList').querySelector(`li[data-id="${CSS.escape(e.id)}"]`);
  if (!li) return renderList();
  fillListItem(e, li.querySelector('.name'), li.querySelector('.badge'), li.querySelector('.sub'));
}

function select(id) {
  state.selectedId = id;
  for (const li of $('snapList').children) li.classList.toggle('selected', li.dataset.id === id);
  const e = selected();
  $('detail').hidden = !e; $('noSelection').hidden = !!e;
  $('sliders').classList.toggle('disabled', !e);
  $('presentBanner').textContent = e ? `Face ${state.session.expressions.indexOf(e) + 1} of ${state.session.expressions.length}` : '';
  if (e) {
    $('labelInput').value = e.label; $('notesInput').value = e.notes || ''; $('categorySelect').value = e.category || '';
    const head = e.head ? `head yaw ${e.head.yaw.toFixed(1)}°, pitch ${e.head.pitch.toFixed(1)}°, roll ${e.head.roll.toFixed(1)}°` : 'no head pose';
    $('metaLine').textContent = `Source: ${e.source} · created ${fmtTime(e.createdUtc)} · ${head}`;
    avatar?.setValues(e.values);
    avatar?.setHeadPose($('headPoseChk').checked ? e.head : null);
  } else {
    avatar?.setValues(zeroValues()); avatar?.setHeadPose(null);
  }
  refreshSliderValues();
  updateButtons();
}

function updateButtons() {
  const e = selected();
  $('dupBtn').disabled = !e; $('delBtn').disabled = !e;
  $('resetDetectedBtn').disabled = !e?.detected; $('zeroBtn').disabled = !e;
  const n = state.session.expressions.length;
  $('downloadBtn').disabled = n === 0;
  $('shuffleBtn').disabled = n < 2 || state.present;
  $('presentBtn').disabled = n === 0;
  $('presentBtn').textContent = state.present ? 'Exit presenting' : 'Present';
  $('captureBtn').disabled = !capture.cameraOn || state.busy;
  $('cameraBtn').textContent = capture.cameraOn ? 'Stop camera' : 'Start camera';
}

function shuffleOrder() {
  const list = state.session.expressions;
  for (let i = list.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [list[i], list[j]] = [list[j], list[i]]; }
  markDirty(); renderList(); select(list[0]?.id ?? null);
  setStatus('Order shuffled. Download JSON now to keep this order: when presenting, faces are numbered 1, 2, ... in this order.', 'warn');
}

function setPresent(on) {
  state.present = on;
  document.body.classList.toggle('presenting', on);
  if (on) {
    if ($('refSelect').value) { $('refSelect').value = ''; $('refSelect').dispatchEvent(new Event('change')); }
    if (capture.cameraOn) { capture.stopCamera($('video')); $('videoPlaceholder').hidden = false; }
    $('presentSaveHint').textContent = state.dirty
      ? 'Note: this order has not been downloaded yet. Download first so the Face numbers match your saved file.'
      : 'This order matches your last downloaded file.';
    if (!selected()) state.selectedId = state.session.expressions[0]?.id ?? null;
  }
  renderList(); select(state.selectedId);
  if (!on) setStatus('Presentation ended.');
}

function step(delta) {
  const list = state.session.expressions; if (!list.length) return;
  const i = list.findIndex((e) => e.id === state.selectedId);
  const j = Math.min(list.length - 1, Math.max(0, (i < 0 ? 0 : i + delta)));
  select(list[j].id);
  $('snapList').children[j]?.scrollIntoView({ block: 'nearest' });
}

function addExpression(e) {
  state.session.expressions.push(e); markDirty(); renderList(); select(e.id);
  const li = $('snapList').querySelector(`li[data-id="${CSS.escape(e.id)}"]`); li?.scrollIntoView({ block: 'nearest' });
}

// ---------- camera ----------
async function toggleCamera() {
  if (capture.cameraOn) { capture.stopCamera($('video')); $('videoPlaceholder').hidden = false; updateButtons(); return; }
  try {
    $('cameraBtn').disabled = true;
    setStatus('Loading face analysis model…');
    await capture.init();
    setStatus('Waiting for camera permission…');
    await capture.startCamera($('video'));
    $('videoPlaceholder').hidden = true;
    setStatus(`Camera on (face analysis on ${capture.delegate}). Hold the expression and press Capture.`);
  } catch (err) {
    console.error(err);
    setStatus(err.name === 'NotAllowedError' ? 'Camera permission was denied. Allow camera access for this site in the browser settings.' : `Camera error: ${err.message}`, 'error');
  } finally { $('cameraBtn').disabled = false; updateButtons(); }
}

async function countdownCapture() {
  if (!capture.cameraOn || state.busy) return;
  state.busy = true; updateButtons();
  const cd = $('countdown'); cd.hidden = false;
  try {
    for (let n = 3; n > 0; n--) { cd.textContent = n; await new Promise((r) => setTimeout(r, 1000)); }
    cd.textContent = ''; cd.classList.add('flash');
    const result = capture.captureFromVideo($('video'));
    await new Promise((r) => setTimeout(r, 120));
    cd.classList.remove('flash');
    if (!result) { setStatus('No face found. Face the camera with your whole face in view and good lighting, then try again.', 'warn'); return; }
    capture.stopCamera($('video')); $('videoPlaceholder').hidden = false;
    const t = nowIso();
    const label = $('nextLabel').value.trim() || nextDefaultLabel();
    addExpression({ id: newId(), label, notes: '', category: null, source: 'webcam', createdUtc: t, modifiedUtc: t,
      values: { ...result.values }, detected: { ...result.values }, head: result.head });
    $('nextLabel').value = '';
    setStatus('Captured. The camera is off and the frame was discarded. Adjust the sliders, or start the camera again for another snapshot.', 'ok');
  } catch (err) {
    console.error(err); setStatus(`Capture failed: ${err.message}`, 'error');
  } finally { cd.hidden = true; cd.classList.remove('flash'); state.busy = false; updateButtons(); }
}

// ---------- session file ----------
function download() {
  const json = buildSessionJSON(state.session);
  const blob = new Blob([json], { type: 'application/json' });
  const d = new Date(); const pad = (n) => String(n).padStart(2, '0');
  const name = `arkit-expressions-${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}-${pad(d.getHours())}${pad(d.getMinutes())}.json`;
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  state.dirty = false;
  setStatus(`Downloaded ${name} (${state.session.expressions.length} expressions).`, 'ok');
}

async function loadFile(file) {
  if (!file) return;
  if (file.size > 20 * 1024 * 1024) { setStatus('File is larger than 20 MB; not a session file.', 'error'); return; }
  let parsed;
  try { parsed = parseSessionJSON(await file.text()); }
  catch (err) { setStatus(`Could not load ${file.name}: ${err.message}`, 'error'); return; }
  if (state.session.expressions.length && state.dirty &&
      !confirm('The current session has changes that have not been downloaded. Replace it with the loaded file?')) return;
  state.session = { createdUtc: parsed.createdUtc, avatar: AVATAR_NAME, expressions: parsed.expressions };
  state.dirty = false;
  renderList(); select(parsed.expressions[0]?.id ?? null);
  const w = parsed.warnings;
  setStatus(`Loaded ${parsed.expressions.length} expressions from ${file.name}.` +
    (w.length ? `\n${w.length} warning(s):\n${w.slice(0, 6).join('\n')}${w.length > 6 ? '\n…' : ''}` : ''), w.length ? 'warn' : 'ok');
  if (w.length) console.warn('Session load warnings', w);
}

function newSession() {
  if (state.session.expressions.length && state.dirty && !confirm('Discard the current session? It has changes that have not been downloaded.')) return;
  state.session = { createdUtc: nowIso(), avatar: AVATAR_NAME, expressions: [] };
  state.dirty = false; renderList(); select(null); setStatus('New session started.');
}

// ---------- wiring ----------
function wire() {
  $('cameraBtn').addEventListener('click', toggleCamera);
  $('captureBtn').addEventListener('click', countdownCapture);
  $('blankBtn').addEventListener('click', () => {
    const t = nowIso();
    addExpression({ id: newId(), label: $('nextLabel').value.trim() || nextDefaultLabel(), notes: '', category: null, source: 'manual',
      createdUtc: t, modifiedUtc: t, values: zeroValues(), detected: null, head: null });
    $('nextLabel').value = '';
  });
  $('dupBtn').addEventListener('click', () => {
    const e = selected(); if (!e) return; const t = nowIso();
    addExpression({ ...structuredClone(e), id: newId(), label: `${e.label} copy`, createdUtc: t, modifiedUtc: t });
  });
  $('delBtn').addEventListener('click', () => {
    const e = selected(); if (!e || !confirm(`Delete "${e.label}"?`)) return;
    const list = state.session.expressions; const i = list.indexOf(e); list.splice(i, 1); markDirty();
    renderList(); select(list[Math.min(i, list.length - 1)]?.id ?? null);
  });
  $('labelInput').addEventListener('input', () => { const e = selected(); if (!e) return; e.label = $('labelInput').value; e.modifiedUtc = nowIso(); markDirty(); renderListItem(e); });
  $('notesInput').addEventListener('input', () => { const e = selected(); if (!e) return; e.notes = $('notesInput').value; e.modifiedUtc = nowIso(); markDirty(); });
  $('categorySelect').addEventListener('change', () => { const e = selected(); if (!e) return; e.category = $('categorySelect').value || null; e.modifiedUtc = nowIso(); markDirty(); renderListItem(e); });
  $('shuffleBtn').addEventListener('click', shuffleOrder);
  $('presentBtn').addEventListener('click', () => setPresent(!state.present));
  $('exitPresentBtn').addEventListener('click', () => setPresent(false));
  window.addEventListener('keydown', (ev) => {
    const tag = (ev.target?.tagName || '').toLowerCase();
    if (['input', 'textarea', 'select'].includes(tag) || ev.metaKey || ev.ctrlKey || ev.altKey) return;
    if (ev.key === 'ArrowDown' || ev.key === 'ArrowRight') { ev.preventDefault(); step(1); }
    else if (ev.key === 'ArrowUp' || ev.key === 'ArrowLeft') { ev.preventDefault(); step(-1); }
    else if (ev.key === 'Escape' && state.present) setPresent(false);
  });
  $('resetDetectedBtn').addEventListener('click', () => { const e = selected(); if (!e?.detected) return; e.values = { ...e.detected }; e.modifiedUtc = nowIso(); markDirty(); select(e.id); renderListItem(e); });
  $('zeroBtn').addEventListener('click', () => { const e = selected(); if (!e) return; e.values = zeroValues(); e.modifiedUtc = nowIso(); markDirty(); select(e.id); renderListItem(e); });
  $('filterInput').addEventListener('input', applyFilter);
  $('downloadBtn').addEventListener('click', download);
  $('loadBtn').addEventListener('click', () => $('fileInput').click());
  $('fileInput').addEventListener('change', async () => { await loadFile($('fileInput').files[0]); $('fileInput').value = ''; });
  $('newSessionBtn').addEventListener('click', newSession);
  $('viewFace').addEventListener('click', () => { avatar?.frame('face'); $('viewFace').classList.add('active'); $('viewBust').classList.remove('active'); });
  $('viewBust').addEventListener('click', () => { avatar?.frame('bust'); $('viewBust').classList.add('active'); $('viewFace').classList.remove('active'); });
  $('headPoseChk').addEventListener('change', () => avatar?.setHeadPose($('headPoseChk').checked ? selected()?.head ?? null : null));
  const refChanged = () => {
    const name = $('refSelect').value; $('refAmount').disabled = !name; $('refBanner').hidden = !name;
    avatar?.setReference(name || null, Number($('refAmount').value));
  };
  $('refSelect').addEventListener('change', refChanged);
  $('refAmount').addEventListener('input', refChanged);

  let dragDepth = 0;
  window.addEventListener('dragenter', (ev) => { if ([...ev.dataTransfer.types].includes('Files')) { dragDepth++; $('dropOverlay').hidden = false; } });
  window.addEventListener('dragleave', () => { dragDepth = Math.max(0, dragDepth - 1); if (!dragDepth) $('dropOverlay').hidden = true; });
  window.addEventListener('dragover', (ev) => ev.preventDefault());
  window.addEventListener('drop', (ev) => { ev.preventDefault(); dragDepth = 0; $('dropOverlay').hidden = true; loadFile(ev.dataTransfer.files[0]); });
  window.addEventListener('beforeunload', (ev) => { if (state.dirty && state.session.expressions.length) { ev.preventDefault(); ev.returnValue = ''; } });
}

async function main() {
  buildSliders(); wire(); renderList(); select(null);
  avatar = new AvatarView($('viewer'), { preserveDrawingBuffer: new URLSearchParams(location.search).has('test') });
  try {
    const info = await avatar.load(AVATAR_URL, (f) => { $('loadPct').textContent = Number.isFinite(f) ? `${Math.round(f * 100)}%` : ''; });
    $('loading').hidden = true;
    for (const n of info.references) { const o = document.createElement('option'); o.value = n; o.textContent = n; $('refSelect').appendChild(o); }
    if (info.mapped < CHANNELS.length) setStatus(`Avatar has ${info.mapped}/52 ARKit shapes.`, 'warn');
    select(state.selectedId);
    window.__app = { state, avatar, capture, info, select, setChannel, loadFile, buildSessionJSON: () => buildSessionJSON(state.session), addExpression, setPresent, shuffleOrder };
  } catch (err) {
    console.error(err); $('loading').textContent = `Avatar failed to load: ${err.message}`;
  }
}
main();
