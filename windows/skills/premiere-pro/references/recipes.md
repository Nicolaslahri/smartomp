# Premiere recipes (complete scripts)

Save each as a `.jsx` file and `ppro run` it. Change the CAPITALISED values. All times in seconds.

## 1. YouTube Short (9:16, ~60 s) from a long video

**Step 1: find the moments from data, not by watching.**
- If there is a transcript/.srt: read it, pick 4-8 strong moments (hook first), note `[start, end]` from the timestamps.
- No transcript and whisper is installed: `whisper "C:/v/long.mp4" --model small --output_format srt --output_dir C:/tmp`.
- Otherwise: `ffmpeg -i C:/v/long.mp4 -af silencedetect=n=-32dB:d=0.6 -f null - 2>&1 | findstr silence_` → speech blocks between silences.
Keep the total around 50-58 s. Start with the strongest 3 s (the hook).

**Step 2: build it.**
```js
var src = P.must("SOURCE NAME");            // name as shown in `ppro info`
var r = P.verticalSeq("Short 01", src);     // 1080x1920, empty, active
var ranges = [[312.4, 318.0], [45.2, 53.9], [120.0, 131.5], [402.1, 410.0], [500.3, 512.8]];
var end = P.assemble(src, ranges, 0, 0);
var clips = P.clipsOn("video", 0);
for (var i = 0; i < clips.length; i++) {
  var c = clips[i];
  var sc = P.fill(c, r.srcW, r.srcH, 0);     // fill the vertical frame; xShift e.g. -0.15 keeps a speaker on the left in view
  if (i % 2 === 0)                            // slow push-in on every other clip, starting from the fill scale
    P.keys(c, "Motion", "Scale", [[0, sc], [c.end.seconds - c.start.seconds, sc * 1.08]], "ease");
}
return { duration: end, clips: clips.length };
```

**Step 3: titles and captions.** Hook title (HyperFrames, transparent, 1080x1920, 2.5 s) → `P.overlay("C:/gfx/hook.mov", 0, 1)`. Captions: render word-by-word captions with HyperFrames (caption preset) for the whole Short as one alpha `.mov` → `P.overlay(path, 0, 2)`.

**Step 4: check + export.** `ppro frame 1`, `ppro frame 20` (2 looks), then `P.export("C:/Users/USER/Videos/short01.mp4")` if asked.

## 2. Remove silences / jump cuts on a talking-head sequence
```powershell
ffmpeg -i "C:/v/talk.mp4" -af silencedetect=n=-32dB:d=0.5 -f null - 2>&1 | Select-String "silence_(start|end)"
```
Turn the pairs into a list and remove them **from the end backwards** (with 0.1 s padding so words are not clipped):
```js
var silences = [[12.30, 13.90], [27.05, 28.40], [61.0, 63.2]];   // from ffmpeg, sequence time
var pad = 0.1, removed = 0;
for (var i = silences.length - 1; i >= 0; i--) {
  var a = P.snap(silences[i][0] + pad), b = P.snap(silences[i][1] - pad);
  if (b - a > 0.2) { P.cutOut(a, b); removed += b - a; }
}
return { removed: P.r(removed) };
```
(`P.cutOut` razors V1+A1 and ripple-deletes. For more tracks pass `{video:[0,1], audio:[0,1]}`.)

## 3. Beat-synced punch zooms
Beat times from audio (`ffmpeg ... -af "astats"`, or the user gives BPM: beat = 60/BPM s).
```js
var bpm = 120, every = 2, start = 0.0, endT = 30;   // punch every 2nd beat
var beat = 60 / bpm, n = 0;
for (var t = start; t < endT; t += beat * every) {
  var c = P.clipAt("video", 0, t);
  if (c) { P.punch(c, t - c.start.seconds, 112); n++; }
}
return n;
```
Do not stack punches closer than 0.5 s on one clip.

## 4. Intro title + lower third
```js
var t1 = P.overlay("C:/gfx/intro.mov", 0, 1);          // HyperFrames, alpha
var lt = P.overlay("C:/gfx/lower-third.mov", 4, 2);    // name + role, 4 s in
P.fadeOut(lt, 0.3);
return [P.clipInfo(t1), P.clipInfo(lt)];
```
With a .mogrt instead:
```js
var t = P.mogrt("C:/Templates/LowerThird.mogrt", 4, 2);
var f = P.mogrtFields(t);           // first run: return f to see the field names
P.mogrtText(t, "Nicolas", "Name");
P.mogrtText(t, "Founder", "Title");
return P.mogrtFields(t);
```

## 5. B-roll over A-roll with fades
```js
P.addTracks(2);
var b = P.must("BROLL NAME");
var c = P.placeRange(b, 3.0, 7.0, 1, 15.0);   // 4 s of b-roll on V2 at 15 s
P.fadeIn(c, 0.25); P.fadeOut(c, 0.25);
P.pushIn(c, 100, 108);                          // gentle Ken Burns
return P.clipInfo(c, true);
```

## 6. Colour and look in one go
```js
var clips = P.clipsOn("video", 0);
for (var i = 0; i < clips.length; i++) P.effect(clips[i], "Lumetri Color", 0);
return clips.length + " clips have Lumetri Color";
```
List a component's params first: `return P.param(ti, "Lumetri Color", "?")` (the error lists every name).

## 7. Music bed under speech
```js
var m = P.must("MUSIC NAME");
var mc = P.placeRange(m, 0, P.r(P.seq().end / P.TICKS), 1, 0, "audio");  // A2, full length
P.gain(mc, -18);
return P.clipInfo(mc);
```
