# Handoff — ARKit Expression Snapshot (web)

## Goal

Web successor to the FacialTest Unity lab. The tool takes one webcam snapshot (no motion capture), maps it to
52 ARKit values on a realistic avatar, lets the user adjust them, and downloads a session JSON that can be
re-uploaded later. Images are never kept. The values feed virtual interviewers in a Unity psychology-experiment
simulation; the Unity loader and rig will be written separately.

## Decisions

* **three.js static site, not Unity WebGL.** The webcam/MediaPipe code has to be JavaScript either way. The preview's
  exact look is not critical (the ARKit values are what matter), the users are a lab team on laptops, and a static
  site needs no editor rebuilds.
* **Avatar: Microsoft Rocketbox Female_Adult_02**, the realistic one labelled "Rocketbox" in FacialTest. The CGTrader
  Business Woman was converted first (8.9 MB GLB) but dropped because it is stylized. Its compression script is kept
  as `tools/avatar/retired_business_woman_compress.mjs`.
* **No hidden preview gain.** Instead, edited values may range from −1 to 2 (format version 2), so any gain is
  explicit and travels in the exported numbers. Detected values stay 0–1. FACS sculpts are a view-only reference.
  The Unity loader must not clamp to 0–100.
* **Standard output:** ARKit names, values −1..2 (standard 0–1), final values plus the raw detected values, and optional head pose
  (`docs/session-format.md`).

## Verified (headless Chromium 159, SwiftShader WebGL, fake webcam fed a rendered avatar face)

* `tools/tests/test_flow.py`: 28/28 checks. Capture creates a snapshot and turns the camera off; slider edits,
  Link L/R (directional channels excluded), blank/duplicate/delete, and selecting an earlier snapshot all work;
  download has the correct schema with 52 values each and no image data; upload → download round trip is exact;
  edits after upload are saved; invalid JSON is rejected; unknown channels and out-of-range values produce warnings
  and are clamped; FaceTake import works; nothing is written to browser storage; no off-origin and no non-GET
  requests.
* `tools/tests/test_extended.py`: 8/8. −0.5 and 1.8 are accepted and reach the morphs unchanged; entries beyond
  −1..2 are clamped; out-of-range numbers are highlighted; JSON v2 keeps extended values exactly through download →
  upload → download; version 1 files load without warnings.
* `tools/tests/test_prompt.py`: loading a file, starting a new session, or leaving the page with unsaved edits
  each asks first.
* `tools/tests/test_detect.py`: MediaPipe's Left/Right names follow the subject's own sides. A render with the
  avatar's left eye closed gave eyeBlinkLeft 0.60 vs eyeBlinkRight 0.15. Head pose round trip:
  yaw +20° → 19.4°, roll +15° → 15.0°, pitch +15° → 11.2° (baseline −2.4°).
* `tools/tests/test_maxcmp.py`: Rocketbox ARKit morphs reach about 0.5–0.7 cm maximum displacement
  (browDown 0.55, mouthFrown 0.56, noseSneer 0.66, mouthSmile 0.51); FACS AU04 reaches 2.28 cm.

## Deployed

<https://joinerda.github.io/arkit-expression-snapshot/> (GitHub Pages, deploy from `main` / root).
`tools/tests/test_live.py` loaded the live site, with all 17 files served 200 and no page errors, and completed a fake-webcam capture.
The fine-grained token used for pushing has Contents write but not Pages permission; Pages was enabled in the repo settings.

## Not yet verified

* A **real human face** on a real webcam. The detection tests used renders of the avatar, whose weak morphs give
  low scores.
* **Safari** (cannot be automated in the build sandbox) and real-GPU frame rate and memory on the MacBook Air.

## Rebuilding the avatar

1. Copy `Female_Adult_02_facial.fbx` and the seven `f002_*.tga` textures from Microsoft-Rocketbox
   (`Assets/Avatars/Adults/Female_Adult_02/Textures`) into `tools/avatar/rocketbox/` and `rocketbox/gh/`.
2. Serve `tools/avatar/` together with a three.js r170 `vendor/` folder and `js/channels.js`, open `convert.html`;
   it POSTs `rocketbox_raw.glb`. `tests/run_convert.py` automates this with Playwright request interception.
3. `python prepare_textures.py <tga dir> <out dir>`, then `node finalize_rocketbox.mjs` (needs `@gltf-transform/*` 4.x
   and `meshoptimizer`).

## Test harness notes

The tests run Playwright's headless Chromium with `--single-process`. The site is served through request
interception at `https://app.test` (a secure origin, so getUserMedia works), and the fake webcam uses
`--use-file-for-fake-video-capture` with a `.y4m` built by `make_y4m.py`. On a normal machine a plain local server
works as well.
