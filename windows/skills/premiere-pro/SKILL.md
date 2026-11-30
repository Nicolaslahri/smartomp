---
name: premiere-pro
description: Edit videos in Adobe Premiere Pro on Windows by SCRIPTING it through the smartomp bridge (`ppro` command) instead of clicking and screenshots - cuts, assembling Shorts, keyframed motion (push-ins, slides, punch zooms, fades), transitions, effects, captions from SRT, text and title animations (HyperFrames overlays or .mogrt templates), markers, frame checks and export. Use for ANY Premiere Pro task.
---

# Premiere Pro: script it, never click it

You control Premiere with **ExtendScript sent to a bridge running inside Premiere**. One call does what 30 clicks and 30 screenshots would. Screenshots fill your context fast (each costs thousands of tokens), so:

- **Read state with `ppro info`** (JSON: bins, clips, tracks, times). Never screenshot to find out what is in the project.
- **Look at results with `ppro frame <sec>`** (a single PNG of the sequence at that time), only when the look matters (titles, framing). At most 1-3 frames per task.
- **Never click the timeline, drag clips, or use the Effects panel by mouse.**

## 0. Check the bridge (once per task)
```
ppro ping
```
- `{"ok":true,...}` → go.
- Error → Premiere is closed (open the project: `ppro open "C:/path/project.prproj"`) or the bridge did not start: ask the user to open **Window > Extensions > smartomp bridge** once, then `ppro ping` again.
- Never hunt for workarounds: if the bridge is not answering after that, stop and report.

## 1. The commands
| Command | What |
|---|---|
| `ppro info` / `ppro info fx` | project + active sequence as JSON (`fx` also lists each clip's effects) |
| `ppro run C:/tmp/edit.jsx` | run a script file (best for anything over 3 lines) |
| `ppro eval "return P.info().active.duration;"` | run a one-liner |
| `ppro frame 12.5` | PNG of the sequence at 12.5 s (path printed) → view it with your image reading |
| `ppro help` | list all `P.*` helpers |

Scripts are ExtendScript (old JavaScript, ES3): `var` only, no arrow functions, no `let`/`const`, no template strings, no `JSON` (use `P.json`). **`return` a value** to see it. Errors come back as `{"ok":false,"error":"...","line":N}`: fix that line and rerun, do not rewrite everything.

Write scripts to a file (`C:/Users/<you>/AppData/Local/Temp/edit.jsx`) and `ppro run` it. Use **forward slashes** in all paths.

## 2. Workflow (follow it)
1. `ppro ping`, then `ppro info`. Read the JSON: sources, durations, sequence size/fps.
2. **Before big edits:** `ppro eval "return P.backup();"` (saves + copies the .prproj).
3. Plan the edit as data (lists of `[srcIn, srcOut]` ranges, title times, effects) in your head or a note.
4. Write ONE script per phase (assemble → motion/effects → titles/captions → audio), `ppro run` it.
5. `ppro info` to check times; `ppro frame` 1-3 key moments if visuals matter.
6. `ppro eval "return P.save();"`. Export only if asked (section 7).
7. Report in 1-3 lines: what was done, sequence name, output path.

## 3. Helper library `P` (always loaded)
Times are **seconds**; tracks are **0-based** (V1 = 0, V2 = 1, A1 = 0). Full reference: `references/api.md`.

| Need | Call |
|---|---|
| find an item | `P.find("interview")` (exact name, else contains), `P.must(name)` throws if missing |
| import | `P.importFiles(["C:/v/a.mp4","C:/v/b.mp4"], "Footage")` → items |
| new sequence | `P.newSeq("Short 01", item)` (matches clip settings, empty, becomes active) |
| open sequence | `P.openSeq("Main")` |
| place whole clip | `P.place(item, v, atSec)` → track item |
| place part of a clip | `P.placeRange(item, srcIn, srcOut, v, atSec)` → track item |
| back-to-back ranges | `P.assemble(item, [[12,18.5],[40,47],[63.2,70]], 0, 0)` → end time |
| cut / remove | `P.razor(sec)`, `P.cutOut(from, to)` (ripple delete), `P.remove(ti, ripple)` |
| clips on a track | `P.clipsOn("video", 0)`, `P.clipAt("video", 0, sec)` |
| more tracks | `P.addTracks(4, 2)` (at least 4 video, 2 audio) |
| static motion | `P.motion(ti, {scale:120, position:[0.5,0.4], rotation:0, opacity:100})` (position is 0..1 of frame) |
| keyframes | `P.keys(ti, "Motion", "Scale", [[0,100],[3,115]], "ease")` (secs from clip start; ease/linear/hold) |
| ready-made moves | `P.pushIn(ti, 100, 112)`, `P.slideIn(ti, "left", 0.6)`, `P.punch(ti, 1.2, 118)`, `P.fadeIn(ti, .5)`, `P.fadeOut(ti, .5)` |
| effect | `P.effect(ti, "Gaussian Blur", v)` then `P.param(ti,"Gaussian Blur","Blurriness").setValue(30,true)` |
| transition | `P.transition(ti, "Cross Dissolve", atEnd, v, frames)` (also "Dip to Black", "Film Dissolve") |
| audio level | `P.gain(audioTi, -6)` (dB) |
| text/graphic overlay | `P.overlay("C:/gfx/title.mov", atSec, 1)` (V2) |
| .mogrt title | `var t = P.mogrt("C:/m/lower-third.mogrt", 2, 1); P.mogrtText(t, "Hello");` |
| captions | `P.captions("C:/v/subs.srt", 0)` |
| marker | `P.marker(5, "Hook", "best line")` |
| look | `P.frame(sec, "C:/tmp/f.png")` |
| export | `P.export("C:/out/short.mp4")` (H.264 Match Source High bitrate), `P.inOut(a,b)` + range `"inout"` |

## 4. Text and title animations (the good way)
Premiere cannot create text layers from scripts, so titles come from one of these. **Default to A.**

**A. HyperFrames overlay (any animation you can imagine).**
1. Make the title as a HyperFrames composition (skills **motion-graphics** → **hyperframes**), same width/height/fps as the sequence (`ppro info` → `active.w/h/fps`), **transparent background** (no body/bg colour), only as long as the title (2-5 s).
2. Render with alpha: `npx hyperframes render --format mov -o C:/gfx/title1.mov` (MOV/WebM carry transparency).
3. `P.overlay("C:/gfx/title1.mov", atSec, 1)` puts it on V2 over the video. Several titles → V2, V3...
4. `ppro frame <atSec+1>` once to check placement.
Good for: kinetic typography, word-by-word captions, lower thirds, logo stings, counters, callouts, progress bars, emoji pops.

**B. Motion Graphics template (.mogrt).** For the user's own templates or Premiere's built-in ones (find them: `Get-ChildItem "C:/Program Files/Adobe" -Recurse -Filter *.mogrt | Select -First 40 FullName`).
`var t = P.mogrt(path, atSec, 1); return P.mogrtFields(t);` → see the fields → `P.mogrtText(t, "Text", "Field name")`.
Changing mogrt text by script is buggy in some Premiere versions (v26 included): if `P.mogrtText` returns the old text or the frame shows the old text, switch to A.

**C. Captions / subtitles.** Make an `.srt` (from a transcript, or whisper if installed) and `P.captions(srt, 0)`. For styled, animated "Shorts captions" use A instead (HyperFrames caption presets).

**D. Simple animated text without HyperFrames:** a PNG with transparency (any tool) + `P.overlay` + `P.slideIn` / `P.fadeIn` / `P.punch` keyframes on it.

## 5. Recipes
See `references/recipes.md` for complete scripts:
- YouTube Short (9:16) from a long video: pick moments, assemble, reframe, push-ins, titles, captions, export.
- Jump cuts / remove silences (ffmpeg silencedetect → `P.cutOut` from the end backwards).
- Beat-synced punch zooms.
- Lower third + intro title.
- B-roll over A-roll with fades.

## 6. Rules
- **Work from the end backwards** when removing ranges (earlier times stay valid).
- Snap times to frames: `P.snap(sec)`.
- One sequence per deliverable; name it clearly ("Short 01 - Hook").
- Do not delete project items or media files. Do not overwrite the user's sequences: duplicate first (`app.project.activeSequence.clone()`) or build a new one.
- Find source moments from **data**, not by watching: transcript (whisper / existing .srt), `ffmpeg silencedetect`, scene detection (`ffmpeg -vf "select='gt(scene,0.35)',showinfo"`), audio peaks. ffmpeg is fine for analysis; the edit itself happens in Premiere.
- If a helper throws, read the error (it lists available names), fix that one call.
- Premiere must not have a modal dialog open (export settings, save prompts): scripts fail with "EvalScript error". Ask the user to close it.

## 7. Export
`P.export("C:/Users/<you>/Videos/short01.mp4")` renders inside Premiere and blocks until done (can take minutes: tell the user first). Different format: pass a full `.epr` path, or a preset file name Premiere ships (`P.findPreset("YouTube 1080p Full HD.epr")`).
