# Session file format (`arkit-expression-session`, version 2)

A session file is the only thing the tool saves. It contains numbers and labels only. It never contains images.
See `example-session.json` for a real file produced by the test suite.

```jsonc
{
  "format": "arkit-expression-session",   // required, identifies the file
  "formatVersion": 2,                     // 2 = values may range -1..2 (version 1 files were 0..1 and still load)
  "tool": "ARKit Expression Snapshot (web)",
  "avatar": "Microsoft Rocketbox Female_Adult_02 (MIT)",  // preview rig only; values are rig-independent
  "sessionCreatedUtc": "2026-12-01T01:55:41.150Z",
  "savedUtc": "2026-12-01T01:55:50.558Z",
  "channelOrder": ["browDownLeft", "...", "tongueOut"],   // the 52 ARKit names, FacialTest FaceChannels order
  "valueRange": [-1, 2],                  // allowed range of "values"
  "standardRange": [0, 1],                // the normal ARKit range; "detected" is always inside it
  "headPoseConvention": "Degrees, subject's own frame ...",
  "expressions": [
    {
      "id": "mx41p96h-1-3nsg",           // stable within the file; kept across upload/download
      "label": "warm smile",
      "category": "POS",                 // intended category: POS | NEU | NEG | null (not set)
      "notes": "",                       // free-text comments (shown as "Comments" in the tool)
      "source": "webcam",                // webcam | manual | imported | facetake-import
      "createdUtc": "...", "modifiedUtc": "...",
      "values":   { "browDownLeft": 0.7, "...": 0.0 },   // FINAL values after slider edits: use these
      "detected": { "browDownLeft": 0.0046, "...": 0.0 }, // raw camera values, or null for manual snapshots
      "headPose": { "yaw": -0.57, "pitch": -2.89, "roll": 0.21 } // or null
    }
  ]
}
```

## Values

* `values` and `detected` are objects keyed by the 52 standard **ARKit blendshape names**
  (`ARFaceAnchor.BlendShapeLocation`), rounded to 4 decimals. All 52 keys are always present.
* `detected` is always in the standard **0–1** range.
* `values` may range from **−1 to 2**. Values above 1 exaggerate a shape linearly (2 = twice the sculpted
  displacement), and values below 0 apply it in reverse (−1 = the opposite displacement). On this rig, values above
  about 1.5 can show texture stretching (e.g. eyebrow hair smearing at browDown 2), so check extremes visually.
* In Unity, `SkinnedMeshRenderer.SetBlendShapeWeight` uses 0–100, so multiply by 100; −1..2 becomes −100..200.
  Keep values outside 0–100 unclamped: do **not** use FacialTest's `FaceAvatarDriver` formula
  `clamp01(value * gain) * 100`, which cuts everything back to 0–100. Also check that the project has not enabled the
  legacy blend-shape clamping player setting.
* **Left/Right** refer to the **subject's own** left and right, as in ARKit. `eyeBlinkLeft` is the subject's left eye,
  which appears on the right of an unmirrored photo.
* `detected` holds what MediaPipe Face Landmarker reported for the single captured frame. `values` starts as a copy
  and is what the user tuned. Comparing the two shows how much each expression was hand-edited.

## Order, category and comments

* The order of `expressions` is the order in the tool's list. **Shuffle order** randomises it. In **Present** mode the
  faces are shown as *Face 1, Face 2, …* in this order, so Face k is the k-th entry of a file downloaded after the
  shuffle.
* `category` is the creator's intended category, and `notes` holds their comments. Both are hidden in Present mode,
  along with labels and slider values. Both fields are optional; older files without `category` load as "not set".

## Head pose

Degrees, in the subject's own frame with camera mirroring removed. Euler order is intrinsic Y-X-Z:

| field | motion | positive direction |
|---|---|---|
| `yaw` | turn | toward the subject's left |
| `pitch` | nod | chin up |
| `roll` | tilt | toward the subject's left shoulder |

Avatar axes used by the tool: +X = avatar's left, +Y = up, +Z = forward (out of the face). Head pose is optional
context. MediaPipe estimates it from a single frame, so treat it as approximate.

## Loading rules (upload / resume)

* Unknown channel names are ignored and listed as warnings. Values outside −1..2 are clamped with a warning.
  Missing or non-numeric values become 0 with a warning.
* Files with a newer `formatVersion` are loaded, with a warning, and unknown fields are ignored.
* A FacialTest `FaceTake` JSON (`channels` + `frames[].weights`) can also be loaded. Each frame becomes one expression,
  head pose is not imported because iFacialMocap uses a different axis convention, and `detected` is left null.
* Downloading a loaded session without edits reproduces every expression exactly; the test suite checks this.
