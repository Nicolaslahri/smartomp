# Premiere scripting reference (what the helpers wrap)

Read this only when a `P.*` helper does not cover the need. Source of the helpers: `%APPDATA%/Adobe/CEP/extensions/smartomp-bridge/host/lib.jsx`.

## Units
- `Time` objects: `.seconds`, `.ticks` (string). 254016000000 ticks = 1 s. `P.time(sec)`, `P.ticks(sec)`.
- QE functions want a timecode string in the sequence format: `P.tc(sec)`.
- Sequence `.end` is a ticks string: seconds = `seq.end / P.TICKS`.

## Objects
- `app.project`: `.rootItem`, `.sequences`, `.activeSequence`, `.path`, `.save()`, `.importFiles(paths, suppressUI, bin, asNumberedStills)`, `.createNewSequenceFromClips(name, [items], bin)`, `.openSequence(sequenceID)`.
- `ProjectItem`: `.name`, `.type` (`ProjectItemType.CLIP/BIN/ROOT/FILE`), `.children`, `.treePath`, `.nodeId`, `.getMediaPath()`, `.setInPoint(sec, 4)`, `.setOutPoint(sec, 4)` (4 = all media types), `.clearInPoint(4)`, `.createBin(name)`.
- `Sequence`: `.videoTracks[i]`, `.audioTracks[i]`, `.getSettings()` / `.setSettings(s)` (`videoFrameWidth`, `videoFrameHeight`, `videoFrameRate` (Time per frame), `videoDisplayFormat`), `.getPlayerPosition()`, `.setPlayerPosition(ticks)`, `.markers.createMarker(sec)`, `.setInPoint(sec)`, `.setOutPoint(sec)`, `.importMGT(path, ticks, vIdx, aIdx)`, `.createCaptionTrack(item, startSec, Sequence.CAPTION_FORMAT_SUBTITLE)`, `.exportAsMediaDirect(out, epr, app.encoder.ENCODE_ENTIRE|ENCODE_IN_TO_OUT|ENCODE_WORKAREA)`, `.clone()`.
- `Track`: `.clips[i]`, `.insertClip(item, sec)`, `.overwriteClip(item, sec)`, `.setMute(1)`.
- `TrackItem`: `.name`, `.start`, `.end`, `.inPoint`, `.outPoint` (Time), `.projectItem`, `.components[i]`, `.remove(ripple, alignToVideo)`, `.setSelected(bool, updateUI)`, `.getMGTComponent()`, `.isMGT()`.
- `Component`: `.displayName`, `.matchName`, `.properties[i]`.
- `ComponentParam`: `.displayName`, `.getValue()`, `.setValue(v, true)`, `.setTimeVarying(bool)`, `.addKey(time)`, `.setValueAtKey(time, v, true)`, `.setInterpolationTypeAtKey(time, mode, true)` (0 linear, 4 hold, 5 bezier), `.getKeys()`, `.removeKeyRange(a, b, true)`.
  - Keyframe times are in the clip's **media time**: `ti.inPoint.seconds + offsetFromClipStart` (`P.keys` does this).
  - Motion: `Position` / `Anchor Point` are `[x, y]` as 0..1 of the frame; `Scale` 100 = 100 %; `Rotation` degrees. Opacity component: `Opacity` 0..100.
  - Audio `Volume` > `Level`: linear value; `P.gain(ti, dB)` converts.

## QE DOM (unofficial, but the only way for razor/effects/transitions)
`app.enableQE()` then `qe.project.getActiveSequence()`:
- `.getVideoTrackAt(i)` / `.getAudioTrackAt(i)` → `.razor(tc)`, `.numItems`, `.getItemAt(i)` (includes "Empty" gaps).
- QE item: `.addVideoEffect(qe.project.getVideoEffectByName(name))`, `.addAudioEffect(...)`, `.addTransition(qe.project.getVideoTransitionByName(name), atStart, durationTc)`.
- `.addTracks(nV, afterV, nA, audioType, afterA, nSubmix, submixType)`.
- `.exportFramePNG(tc, pathWithoutExtension)`.
Effect and transition names are the English names in the Effects panel.

## Known issues
- Some Premiere versions (v26) ignore `setValue` on Essential Graphics/mogrt text, or do not refresh the monitor. Use HyperFrames overlays for text instead.
- `TrackItem.start`/`.end` setters are unreliable: move clips by placing them again (`P.placeRange`) instead.
- Any open modal dialog makes every script fail with "EvalScript error".
- ExtendScript is ES3: no `let/const`, arrow functions, template strings, `Array.prototype.map/forEach/indexOf` on Premiere collections (use `for` loops).
