# Session file format (`arkit-expression-session`, version 1)

A session file is the only thing the tool saves. It contains numbers and labels only. It never contains images.
See `example-session.json` for a real file produced by the test suite.

```jsonc
{
  "format": "arkit-expression-session",   // required, identifies the file
  "formatVersion": 1,
  "tool": "ARKit Expression Snapshot (web)",
  "avatar": "Microsoft Rocketbox Female_Adult_02 (MIT)",  // preview rig only; values are rig-independent
  "sessionCreatedUtc": "2026-12-01T01:55:41.150Z",
  "savedUtc": "2026-12-01T01:55:50.558Z",
  "channelOrder": ["browDownLeft", "...", "tongueOut"],   // the 52 ARKit names, FacialTest FaceChannels order
  "valueRange": [0, 1],
  "headPoseConvention": "Degrees, subject's own frame ...",
  "expressions": [
    {
      "id": "mx41p96h-1-3nsg",           // stable within the file; kept across upload/download
      "label": "warm smile",
      "notes": "",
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
  (`ARFaceAnchor.BlendShapeLocation`), each in **0–1**, rounded to 4 decimals. All 52 keys are always present.
* In Unity, `SkinnedMeshRenderer.SetBlendShapeWeight` uses 0–100, so multiply by 100. This matches FacialTest's
  `FaceAvatarDriver`: `clamp01(value * gain) * 100`.
* **Left/Right** refer to the **subject's own** left and right, as in ARKit. `eyeBlinkLeft` is the subject's left eye,
  which appears on the right of an unmirrored photo.
* `detected` holds what MediaPipe Face Landmarker reported for the single captured frame. `values` starts as a copy
  and is what the user tuned. Comparing the two shows how much each expression was hand-edited.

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

* Unknown channel names are ignored and listed as warnings. Values outside 0–1 are clamped with a warning.
  Missing or non-numeric values become 0 with a warning.
* Files with a newer `formatVersion` are loaded, with a warning, and unknown fields are ignored.
* A FacialTest `FaceTake` JSON (`channels` + `frames[].weights`) can also be loaded. Each frame becomes one expression,
  head pose is not imported because iFacialMocap uses a different axis convention, and `detected` is left null.
* Downloading a loaded session without edits reproduces every expression exactly; the test suite checks this.
