# ARKit Expression Snapshot (web)

**Live:** <https://joinerda.github.io/arkit-expression-snapshot/>

A browser tool for defining **ARKit facial-expression values** (the 52 standard blendshapes) for virtual
interviewers. Take a single webcam snapshot, see it on a realistic avatar, adjust the values with sliders, and
download the session as JSON. You can load the JSON later to keep working.

## Privacy

* The camera frame is analysed **in the browser** by MediaPipe Face Landmarker. It is drawn to an off-screen canvas,
  wiped right after detection, and the camera is switched off after each capture.
* Nothing is uploaded: the page makes no requests beyond its own static files. The test suite checks for zero
  off-origin and zero non-GET requests.
* Nothing is stored in the browser (no localStorage, IndexedDB or cache use). A session lives in page memory until
  you download it; reloading the page discards it, with a warning if there are unsaved changes.
* The downloaded JSON contains numbers and labels only.

## Use

1. **Start camera** (allow access) → hold the expression → **Capture (3 s)**. The snapshot appears in the list with
   the detected values, and the camera turns off.
2. Adjust the 52 sliders, which are grouped by face region. Each runs from **−1 to 2**: the blue band is the standard
   ARKit 0–1, values above 1 exaggerate a shape and values below 0 reverse it, and orange numbers are outside 0–1.
   A green tick marks the detected value; double-click a channel name to return to it. **Link L/R** moves symmetric pairs together (it never links jawLeft/Right,
   mouthLeft/Right or gaze).
3. Select any earlier snapshot to view and edit it. Use **Duplicate** to make variants and **New blank snapshot**
   to build an expression by hand.
4. **Download JSON** when done. **Load JSON…** (or drag-and-drop) restores a session to continue editing.
5. **Intended category** (Positive / Neutral / Negative) and **Comments** are separate from the label. **Shuffle order**
   randomises the list. **Present** shows the faces as *Face 1, 2, …* with labels, categories, comments and slider
   values hidden; use the arrow keys to step through and Esc to exit. Download after shuffling so the saved file
   matches the Face numbers.
6. **Reference** shows the rig's artist-made FACS sculpts (e.g. AU04 Brow Lowerer) for comparison. It only changes
   the view; the reference is never exported.

File format: [`docs/session-format.md`](docs/session-format.md).

## Avatar

Microsoft Rocketbox `Female_Adult_02` (MIT licence), converted from `Female_Adult_02_facial.fbx` to an optimised GLB
(3.3 MB):

* the 52 ARKit morphs renamed to the standard names, plus 16 FACS action-unit sculpts kept as references;
* morph-normal deltas computed from the deformed geometry (the FBX has none);
* the colour, normal, specular→roughness and eyelash/hair opacity textures from Microsoft's repository, as WebP;
* centimetres → metres, arms lowered from the T-pose, meshopt compression.

**Known limitation:** this rig's ARKit sculpts are subtle, with roughly 0.5–0.7 cm maximum displacement for browDown,
mouthFrown, noseSneer and mouthSmile. Its FACS AU04 brow lowerer, for comparison, moves 2.3 cm. The preview applies values as they are, with no hidden
gain. To strengthen a shape, raise its value above 1 (up to 2); the exported number then carries that gain to the
simulation rig. Judge
values with that in mind and confirm them on the simulation rig.

## Run locally

Double-click `serve-local.command` (or run `python3 -m http.server 8000` in this folder) and open
<http://localhost:8000>. The camera works on `localhost` and on HTTPS sites (e.g. GitHub Pages), but not on plain-HTTP
LAN addresses.

## Deploy (GitHub Pages)

The site is static and lives at the repository root. In the repo, go to **Settings → Pages → Build and deployment →
Deploy from a branch → `main` / `(root)`**. `.nojekyll` makes Pages serve the `vendor/` files untouched. Pushing to
`main` redeploys within about a minute.

## Repository layout

| path | contents |
|---|---|
| `index.html`, `css/`, `js/` | the app (`app.js` UI/state, `avatar.js` three.js viewer, `capture.js` webcam+MediaPipe, `channels.js` channel list and file format) |
| `vendor/` | three.js r170 and MediaPipe tasks-vision 0.10.21, self-hosted (no CDN) |
| `models/face_landmarker.task` | MediaPipe face landmarker + blendshape model (float16 v1) |
| `avatars/` | the optimised avatar GLB |
| `tools/avatar/` | reproducible avatar build: `convert.html` (FBX→GLB in a browser), `prepare_textures.py`, `finalize_rocketbox.mjs` (gltf-transform) |
| `tools/tests/` | Playwright tests: fake-webcam UI flow, upload/download round trip, privacy audit, detection conventions, expression renders |
| `licenses/` | third-party licences |

## Licences

Microsoft Rocketbox avatar: MIT. three.js: MIT. MediaPipe: Apache-2.0. meshoptimizer: MIT. See `licenses/`.
