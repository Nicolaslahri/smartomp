/* smartomp Premiere helper library (ExtendScript, ES3). Loaded into Premiere by the bridge.
 * Everything lives on the global object P. Times are SECONDS (numbers) unless noted.
 * Track indexes are 0-based: V1 = 0, V2 = 1, A1 = 0.
 * Paths: use forward slashes, e.g. "C:/Users/me/Videos/clip.mp4".
 */
var P = P || {};
P.__v = 1;
P.TICKS = 254016000000; // ticks per second

/* ---------- JSON (ExtendScript has no JSON) ---------- */
P.json = function (v) {
  function esc(s) {
    return '"' + String(s).replace(/[\\"\u0000-\u001f\u2028\u2029]/g, function (c) {
      var m = { '"': '\\"', "\\": "\\\\", "\n": "\\n", "\r": "\\r", "\t": "\\t" };
      return m[c] || "\\u" + ("0000" + c.charCodeAt(0).toString(16)).slice(-4);
    }) + '"';
  }
  function enc(x, d) {
    if (d > 12) return '"…"';
    if (x === null || x === undefined) return "null";
    var t = typeof x;
    if (t === "number") return isFinite(x) ? String(x) : "null";
    if (t === "boolean") return String(x);
    if (t === "string") return esc(x);
    if (t === "function") return "null";
    if (x instanceof Array) {
      var a = [];
      for (var i = 0; i < x.length; i++) a.push(enc(x[i], d + 1));
      return "[" + a.join(",") + "]";
    }
    var isTime = false; try { isTime = x.ticks !== undefined && x.seconds !== undefined; } catch (e) {}
    if (isTime) return String(Math.round(x.seconds * 1000) / 1000); // Time object -> seconds
    var o = [];
    for (var k in x) { if (x.hasOwnProperty && !x.hasOwnProperty(k)) continue; try { o.push(esc(k) + ":" + enc(x[k], d + 1)); } catch (e) {} }
    return "{" + o.join(",") + "}";
  }
  return enc(v, 0);
};
P.parse = function (s) { return eval("(" + s + ")"); };

/* ---------- time ---------- */
P.r = function (s) { return Math.round(s * 1000) / 1000; };
P.time = function (sec) { var t = new Time(); t.seconds = sec; return t; };
P.ticks = function (sec) { return String(Math.round(sec * P.TICKS)); };
/** Timecode string for the active sequence (QE functions need it). */
P.tc = function (sec, seq) {
  seq = seq || P.seq();
  var s = seq.getSettings();
  return P.time(sec).getFormatted(s.videoFrameRate, s.videoDisplayFormat);
};
P.fps = function (seq) { seq = seq || P.seq(); return 1 / seq.getSettings().videoFrameRate.seconds; };
/** Snap seconds to the sequence frame grid. */
P.snap = function (sec, seq) { var f = P.fps(seq); return Math.round(sec * f) / f; };

/* ---------- project ---------- */
P.seq = function () {
  var s = app.project.activeSequence;
  if (!s) throw new Error("No active sequence. Open one with P.openSeq(name) or create one with P.newSeq(name, item).");
  return s;
};
P.walk = function (fn, bin) {
  bin = bin || app.project.rootItem;
  for (var i = 0; i < bin.children.numItems; i++) {
    var c = bin.children[i];
    if (fn(c) === true) return c;
    if (c.type === ProjectItemType.BIN) { var r = P.walk(fn, c); if (r) return r; }
  }
  return null;
};
/** Find a project item by exact name, else first case-insensitive "contains" match. */
P.find = function (name) {
  var exact = P.walk(function (c) { return c.name === name; });
  if (exact) return exact;
  var n = String(name).toLowerCase();
  return P.walk(function (c) { return c.name.toLowerCase().indexOf(n) >= 0 && c.type !== ProjectItemType.BIN; });
};
P.must = function (name) { var it = P.find(name); if (!it) throw new Error("Project item not found: " + name); return it; };
P.bin = function (name) {
  var b = P.walk(function (c) { return c.type === ProjectItemType.BIN && c.name === name; });
  return b || app.project.rootItem.createBin(name);
};
/** Import files (array of paths) into a bin; returns the new project items. */
P.importFiles = function (paths, binName) {
  if (!(paths instanceof Array)) paths = [paths];
  var bin = binName ? P.bin(binName) : app.project.rootItem;
  var before = {};
  for (var i = 0; i < bin.children.numItems; i++) before[bin.children[i].nodeId] = true;
  app.project.importFiles(paths, true, bin, false);
  var out = [];
  for (var j = 0; j < bin.children.numItems; j++) if (!before[bin.children[j].nodeId]) out.push(bin.children[j]);
  return out;
};
P.duration = function (item) {
  try { return P.r(item.getOutPoint().seconds - item.getInPoint().seconds); } catch (e) { return null; }
};
P.openSeq = function (name) {
  for (var i = 0; i < app.project.sequences.numSequences; i++) {
    var s = app.project.sequences[i];
    if (s.name === name) { app.project.openSequence(s.sequenceID); return s; }
  }
  throw new Error("Sequence not found: " + name);
};
/** New sequence that matches a clip's settings (no dialog). Returns the sequence (it becomes active). */
P.newSeq = function (name, item) {
  var s = app.project.createNewSequenceFromClips(name, [item], app.project.rootItem);
  // createNewSequenceFromClips also places the clip; empty the tracks so we start clean
  P.clearSeq(s);
  app.project.openSequence(s.sequenceID);
  return s;
};
/** New VERTICAL sequence (default 1080x1920) for Shorts/Reels, made from a clip's settings.
 *  Returns {seq, srcW, srcH}; use P.fill(ti, r.srcW, r.srcH) on each placed clip to fill the frame. */
P.verticalSeq = function (name, item, w, h) {
  var s = P.newSeq(name, item), st = s.getSettings();
  var srcW = st.videoFrameWidth, srcH = st.videoFrameHeight;
  st.videoFrameWidth = w || 1080; st.videoFrameHeight = h || 1920;
  s.setSettings(st);
  return { seq: s, srcW: srcW, srcH: srcH };
};
/** Scale a clip so it fills the sequence frame (crop the sides). xShift -0.5..0.5 moves the crop left/right. */
P.fill = function (ti, srcW, srcH, xShift) {
  var st = P.seq().getSettings();
  var sc = Math.max(st.videoFrameWidth / srcW, st.videoFrameHeight / srcH) * 100;
  P.motion(ti, { scale: Math.round(sc * 10) / 10, position: [0.5 + (xShift || 0), 0.5] });
  return sc;
};
P.clearSeq = function (seq) {
  seq = seq || P.seq();
  var groups = [seq.videoTracks, seq.audioTracks];
  for (var g = 0; g < 2; g++)
    for (var t = 0; t < groups[g].numTracks; t++) {
      var cl = groups[g][t].clips;
      for (var c = cl.numItems - 1; c >= 0; c--) cl[c].remove(false, false);
    }
};
P.save = function () { app.project.save(); return app.project.path; };
/** Save, then copy the .prproj next to itself as a backup. Run before big edits. */
P.backup = function () {
  app.project.save();
  var f = new File(app.project.path);
  var stamp = new Date().getTime();
  var dst = f.fsName.replace(/\.prproj$/i, ".bak-" + stamp + ".prproj");
  f.copy(dst);
  return dst;
};

/* ---------- reading the timeline ---------- */
P.clipInfo = function (ti, withFx) {
  var o = { name: ti.name, start: P.r(ti.start.seconds), end: P.r(ti.end.seconds),
            "in": P.r(ti.inPoint.seconds), out: P.r(ti.outPoint.seconds) };
  try { if (ti.projectItem) o.media = ti.projectItem.name; } catch (e) {}
  try { if (ti.isMGT && ti.isMGT()) o.mogrt = true; } catch (e) {}
  if (withFx) {
    o.fx = [];
    for (var i = 0; i < ti.components.numItems; i++) o.fx.push(ti.components[i].displayName);
  }
  return o;
};
/** Summary of the project and the active sequence. Cheap: call this instead of taking screenshots. */
P.info = function (withFx) {
  var out = { project: app.project.name, path: app.project.path, sequences: [], bins: {} };
  for (var i = 0; i < app.project.sequences.numSequences; i++) out.sequences.push(app.project.sequences[i].name);
  P.walk(function (c) {
    if (c.type === ProjectItemType.BIN) return;
    var key = c.treePath ? c.treePath.replace(/\\[^\\]*$/, "") : "root";
    (out.bins[key] = out.bins[key] || []).push({ name: c.name, dur: P.duration(c), path: (c.getMediaPath && c.getMediaPath()) || null });
  });
  var s = app.project.activeSequence;
  if (s) {
    var st = s.getSettings();
    var seq = { name: s.name, w: st.videoFrameWidth, h: st.videoFrameHeight, fps: P.r(1 / st.videoFrameRate.seconds),
                duration: P.r(s.end / P.TICKS), playhead: P.r(s.getPlayerPosition().seconds), video: [], audio: [] };
    for (var v = 0; v < s.videoTracks.numTracks; v++) {
      var vc = []; for (var j = 0; j < s.videoTracks[v].clips.numItems; j++) vc.push(P.clipInfo(s.videoTracks[v].clips[j], withFx));
      seq.video.push(vc);
    }
    for (var a = 0; a < s.audioTracks.numTracks; a++) {
      var ac = []; for (var k = 0; k < s.audioTracks[a].clips.numItems; k++) ac.push(P.clipInfo(s.audioTracks[a].clips[k], false));
      seq.audio.push(ac);
    }
    out.active = seq;
  }
  return out;
};
P.track = function (kind, idx, seq) {
  seq = seq || P.seq();
  var tr = kind === "audio" ? seq.audioTracks : seq.videoTracks;
  if (idx >= tr.numTracks) throw new Error(kind + " track " + (idx + 1) + " does not exist (" + tr.numTracks + " tracks). Add tracks with P.addTracks().");
  return tr[idx];
};
/** Make sure the sequence has at least nVideo video tracks and nAudio audio tracks. */
P.addTracks = function (nVideo, nAudio) {
  app.enableQE();
  var q = qe.project.getActiveSequence(), s = P.seq();
  var addV = Math.max(0, nVideo - s.videoTracks.numTracks), addA = Math.max(0, (nAudio || 0) - s.audioTracks.numTracks);
  if (addV || addA) q.addTracks(addV, s.videoTracks.numTracks, addA, 1, s.audioTracks.numTracks, 0, 0);
  return { video: s.videoTracks.numTracks, audio: s.audioTracks.numTracks };
};
/** The track item on a track that starts at `sec` (within half a frame), or the one under `sec`. */
P.clipAt = function (kind, idx, sec) {
  var cl = P.track(kind, idx).clips, under = null;
  for (var i = 0; i < cl.numItems; i++) {
    var c = cl[i];
    if (Math.abs(c.start.seconds - sec) < 0.02) return c;
    if (c.start.seconds <= sec && c.end.seconds > sec) under = c;
  }
  return under;
};
P.clipsOn = function (kind, idx) {
  var cl = P.track(kind, idx).clips, out = [];
  for (var i = 0; i < cl.numItems; i++) out.push(cl[i]);
  return out;
};

/* ---------- editing ---------- */
/** Put a whole project item on video track `v` at `at` seconds (overwrite). Linked audio goes to the same-index audio track. */
P.place = function (item, v, at, insert) {
  if (typeof item === "string") item = P.must(item);
  var tr = P.track("video", v || 0);
  if (insert) tr.insertClip(item, at); else tr.overwriteClip(item, at);
  return P.clipAt("video", v || 0, at);
};
/** Put a RANGE of a source clip (srcIn..srcOut seconds of the media) at `at` on video track v. Main editing primitive. */
P.placeRange = function (item, srcIn, srcOut, v, at, kind) {
  if (typeof item === "string") item = P.must(item);
  kind = kind || "video";
  item.setInPoint(srcIn, 4);
  item.setOutPoint(srcOut, 4);
  try { P.track(kind, v || 0).overwriteClip(item, at); }
  finally { try { item.clearInPoint(4); item.clearOutPoint(4); } catch (e) {} }
  return P.clipAt(kind, v || 0, at);
};
/** Lay ranges back to back: ranges = [[srcIn, srcOut], ...] from one source. Returns the end time. */
P.assemble = function (item, ranges, v, start) {
  var t = start || 0;
  for (var i = 0; i < ranges.length; i++) {
    P.placeRange(item, ranges[i][0], ranges[i][1], v || 0, t);
    t = P.snap(t + (ranges[i][1] - ranges[i][0]));
  }
  return P.r(t);
};
/** Cut every clip on the given tracks at `sec` (QE razor). tracks = {video:[0,1], audio:[0]}; default V1+A1. */
P.razor = function (sec, tracks) {
  app.enableQE();
  var q = qe.project.getActiveSequence(), tc = P.tc(sec);
  tracks = tracks || { video: [0], audio: [0] };
  var i;
  for (i = 0; i < (tracks.video || []).length; i++) q.getVideoTrackAt(tracks.video[i]).razor(tc);
  for (i = 0; i < (tracks.audio || []).length; i++) q.getAudioTrackAt(tracks.audio[i]).razor(tc);
  return tc;
};
P.remove = function (ti, ripple) { ti.remove(!!ripple, true); };
/** Remove [from, to] seconds on V1/A1 (razor both ends, delete the middle with ripple). */
P.cutOut = function (from, to, tracks) {
  tracks = tracks || { video: [0], audio: [0] };
  P.razor(from, tracks); P.razor(to, tracks);
  var kinds = ["video", "audio"];
  for (var k = 0; k < 2; k++) {
    var list = tracks[kinds[k]] || [];
    for (var i = 0; i < list.length; i++) {
      var c = P.clipAt(kinds[k], list[i], from);
      if (c && Math.abs(c.start.seconds - from) < 0.05) c.remove(true, true);
    }
  }
};

/* ---------- effects, motion, keyframes ---------- */
P.comp = function (ti, name) {
  for (var i = 0; i < ti.components.numItems; i++) {
    var c = ti.components[i];
    if (c.displayName === name || c.matchName === name) return c;
  }
  throw new Error("Component '" + name + "' not on clip " + ti.name + ". Has: " + P.clipInfo(ti, true).fx.join(", "));
};
P.param = function (ti, comp, param) {
  var c = P.comp(ti, comp);
  for (var i = 0; i < c.properties.numItems; i++) if (c.properties[i].displayName === param) return c.properties[i];
  var names = []; for (var j = 0; j < c.properties.numItems; j++) names.push(c.properties[j].displayName);
  throw new Error("Param '" + param + "' not in " + comp + ". Has: " + names.join(", "));
};
/** Static values. m = {scale:110, position:[0.5,0.5] (0..1 of frame), rotation:0, anchor:[0.5,0.5], opacity:100}. */
P.motion = function (ti, m) {
  if (m.scale !== undefined) P.param(ti, "Motion", "Scale").setValue(m.scale, true);
  if (m.position !== undefined) P.param(ti, "Motion", "Position").setValue(m.position, true);
  if (m.rotation !== undefined) P.param(ti, "Motion", "Rotation").setValue(m.rotation, true);
  if (m.anchor !== undefined) P.param(ti, "Motion", "Anchor Point").setValue(m.anchor, true);
  if (m.opacity !== undefined) P.param(ti, "Opacity", "Opacity").setValue(m.opacity, true);
};
/** Keyframes. keys = [[secFromClipStart, value], ...]. ease: "linear" | "ease" (bezier) | "hold".
 *  e.g. P.keys(c, "Motion", "Scale", [[0,100],[2,115]], "ease")  -> slow push-in. */
P.keys = function (ti, comp, param, keys, ease) {
  var p = P.param(ti, comp, param);
  p.setTimeVarying(true);
  var mode = { linear: 0, hold: 4, ease: 5 }[ease || "ease"];
  for (var i = 0; i < keys.length; i++) {
    var t = P.time(ti.inPoint.seconds + keys[i][0]); // key times are in the clip's media time
    p.addKey(t);
    p.setValueAtKey(t, keys[i][1], true);
    try { p.setInterpolationTypeAtKey(t, mode, true); } catch (e) {}
  }
};
/** Common moves (secs from clip start). */
P.pushIn = function (ti, from, to, dur) { P.keys(ti, "Motion", "Scale", [[0, from || 100], [dur || (ti.end.seconds - ti.start.seconds), to || 112]], "ease"); };
P.fadeIn = function (ti, dur) { P.keys(ti, "Opacity", "Opacity", [[0, 0], [dur || 0.5, 100]], "linear"); };
P.fadeOut = function (ti, dur) { var L = ti.end.seconds - ti.start.seconds; P.keys(ti, "Opacity", "Opacity", [[L - (dur || 0.5), 100], [L, 0]], "linear"); };
/** Slide in from a side: dir "left"|"right"|"up"|"down", over dur seconds, ending at the centre (or `end`). */
P.slideIn = function (ti, dir, dur, end) {
  end = end || [0.5, 0.5];
  var off = { left: [-0.6, 0], right: [0.6, 0], up: [0, -0.6], down: [0, 0.6] }[dir || "left"];
  P.keys(ti, "Motion", "Position", [[0, [end[0] + off[0], end[1] + off[1]]], [dur || 0.6, end]], "ease");
};
/** Punch zoom: quick scale bump at secFromStart (for beats / emphasis). */
P.punch = function (ti, at, amount) {
  var a = amount || 115;
  P.keys(ti, "Motion", "Scale", [[Math.max(0, at - 0.01), 100], [at + 0.08, a], [at + 0.4, 100]], "ease");
};

function _qeItem(kind, idx, ti) {
  app.enableQE();
  var q = qe.project.getActiveSequence();
  var tr = kind === "audio" ? q.getAudioTrackAt(idx) : q.getVideoTrackAt(idx);
  var want = ti.start.seconds, best = null;
  for (var i = 0; i < tr.numItems; i++) {
    var it = tr.getItemAt(i);
    if (!it || it.type === "Empty") continue;
    var st = it.start && (it.start.secs !== undefined ? it.start.secs : parseFloat(it.start.seconds));
    if (st !== undefined && Math.abs(st - want) < 0.05) return it;
    if (it.name === ti.name && !best) best = it;
  }
  if (!best) throw new Error("QE could not find clip " + ti.name + " at " + want + "s");
  return best;
}
/** Add a video effect by its English name (as in the Effects panel), e.g. "Gaussian Blur", "Lumetri Color", "Ultra Key". */
P.effect = function (ti, name, v) {
  var fx = qe.project.getVideoEffectByName(name);
  if (!fx) throw new Error("Effect not found: " + name);
  _qeItem("video", v || 0, ti).addVideoEffect(fx);
  return P.comp(ti, name);
};
P.audioEffect = function (ti, name, a) {
  app.enableQE();
  var fx = qe.project.getAudioEffectByName(name);
  if (!fx) throw new Error("Audio effect not found: " + name);
  _qeItem("audio", a || 0, ti).addAudioEffect(fx);
};
/** Transition on a clip: name like "Cross Dissolve", "Dip to Black", "Film Dissolve"; atEnd = put it on the clip's end. */
P.transition = function (ti, name, atEnd, v, frames) {
  app.enableQE();
  var tr = qe.project.getVideoTransitionByName(name);
  if (!tr) throw new Error("Transition not found: " + name);
  var q = _qeItem("video", v || 0, ti);
  var durTc = P.tc((frames || 15) / P.fps());
  try { q.addTransition(tr, !atEnd, durTc); } catch (e) { q.addTransition(tr, !atEnd); }
};
/** Audio level in dB on a clip (A track). */
P.gain = function (ti, db) {
  var p = P.param(ti, "Volume", "Level");
  // Premiere stores level as a linear-ish factor; this conversion matches the UI dB value
  p.setValue(Math.pow(10, (db - 15) / 20), true);
};

/* ---------- text and graphics ---------- */
/** Insert a Motion Graphics template (.mogrt) at `at` seconds on video track v. Returns the track item. */
P.mogrt = function (path, at, v) {
  var s = P.seq();
  var ti = s.importMGT(path, P.ticks(at), v || 1, 0);
  return ti || P.clipAt("video", v || 1, at);
};
/** List a mogrt's editable fields: [{name, value}]. */
P.mogrtFields = function (ti) {
  var c = ti.getMGTComponent(), out = [];
  for (var i = 0; i < c.properties.numItems; i++) {
    var v; try { v = c.properties[i].getValue(); } catch (e) { v = null; }
    out.push({ name: c.properties[i].displayName, value: v });
  }
  return out;
};
/** Set a mogrt text field. field = display name (default: first field whose name contains "text"). */
P.mogrtText = function (ti, text, field) {
  var c = ti.getMGTComponent();
  for (var i = 0; i < c.properties.numItems; i++) {
    var p = c.properties[i], n = p.displayName.toLowerCase();
    if (field ? p.displayName === field : n.indexOf("text") >= 0) {
      var cur = p.getValue();
      if (typeof cur === "string" && cur.charAt(0) === "{") {
        var o = P.parse(cur); o.textEditValue = text; p.setValue(P.json(o), true);
      } else p.setValue(text, true);
      return p.getValue();
    }
  }
  throw new Error("No text field" + (field ? " '" + field + "'" : "") + " in mogrt. Fields: " + P.json(P.mogrtFields(ti)));
};
/** Overlay a rendered graphic (HyperFrames .mov/.webm with alpha, PNG, etc.) at `at` on track v (default V2). */
P.overlay = function (path, at, v) {
  var items = P.importFiles([path], "smartomp graphics");
  if (!items.length) items = [P.must(new File(path).name)];
  v = v === undefined ? 1 : v;
  P.addTracks(v + 1);
  return P.place(items[0], v, at);
};
/** Burn-in-free captions from an .srt (a real caption track the user can restyle). */
P.captions = function (srtPath, at) {
  var item = P.importFiles([srtPath], "smartomp captions")[0] || P.must(new File(srtPath).name);
  return P.seq().createCaptionTrack(item, at || 0, Sequence.CAPTION_FORMAT_SUBTITLE);
};

/* ---------- markers, frames, export ---------- */
P.marker = function (sec, name, comment) {
  var m = P.seq().markers.createMarker(sec);
  if (name) m.name = name; if (comment) m.comments = comment;
  return m;
};
P.playhead = function (sec) { P.seq().setPlayerPosition(P.ticks(sec)); };
/** Save one frame of the sequence as PNG: a cheap way to look at the result. */
P.frame = function (sec, pngPath) {
  app.enableQE();
  qe.project.getActiveSequence().exportFramePNG(P.tc(sec), pngPath.replace(/\.png$/i, ""));
  return pngPath;
};
P.findPreset = function (name) {
  if ($.global.__ompPreset && $.global.__ompPreset[name]) return $.global.__ompPreset[name];
  var root = new Folder(app.path), hit = null;
  function look(f, d) {
    if (hit || d > 7) return;
    var list = f.getFiles();
    for (var i = 0; i < list.length && !hit; i++) {
      if (list[i] instanceof Folder) look(list[i], d + 1);
      else if (list[i].name === name || decodeURI(list[i].name) === name) hit = list[i].fsName;
    }
  }
  look(root, 0);
  if (!hit) throw new Error("Export preset not found: " + name + " (searched " + root.fsName + ")");
  ($.global.__ompPreset = $.global.__ompPreset || {})[name] = hit;
  return hit;
};
/** Export the active sequence. preset = .epr path, or a preset file name (default H.264 "Match Source - High bitrate.epr").
 *  range: "all" | "inout" | "work". Blocks until done (exportAsMediaDirect). */
P.export = function (outPath, preset, range) {
  var pr = preset && /[\\\/]/.test(preset) ? preset : P.findPreset(preset || "Match Source - High bitrate.epr");
  var r = { all: app.encoder.ENCODE_ENTIRE, inout: app.encoder.ENCODE_IN_TO_OUT, work: app.encoder.ENCODE_WORKAREA }[range || "all"];
  var res = P.seq().exportAsMediaDirect(outPath, pr, r);
  return { out: outPath, preset: pr, result: res };
};
P.inOut = function (a, b) { var s = P.seq(); s.setInPoint(a); s.setOutPoint(b); };

/* ---------- help ---------- */
P.help = function () {
  var out = [];
  for (var k in P) if (typeof P[k] === "function") out.push(k);
  return out.sort().join(" ");
};
