---
name: motion-graphics
description: House rules for making motion-graphics videos (explainers, promos, YouTube Shorts, title cards, animated text) with HyperFrames on Nicolas's machines - project folder, formats, quality bar, the fast loop, and verification. Read this FIRST, then the hyperframes and hyperframes-cli skills.
---

# Motion graphics with HyperFrames: house rules

HyperFrames writes the video as HTML + GSAP animations and renders it frame by frame to MP4 (headless Chrome + FFmpeg).
The upstream skills `hyperframes`, `hyperframes-cli`, `hyperframes-registry` and `media-use` hold the full contract. Follow them, with these overrides.

## Overrides (always)
- **No telemetry, no account.** Skip every "usage note": never run `events`, `usage`, `feedback` or `auth`. `HYPERFRAMES_NO_TELEMETRY=1` is set by the launchers. Also run `npx hyperframes telemetry disable` once if `telemetry status` says enabled.
- **No cloud.** Render locally (`render`), never `cloud`, `lambda`, `cloudrun`, `share` or `publish`.
- **No paid HeyGen media** (avatars, HeyGen TTS). Free sources only, see `media-use`.
- Run the CLI as `npx hyperframes <cmd>` inside the project folder.

## Where and what
- Projects live in `~/Videos/motion/<short-name>/` (Linux) or `%USERPROFILE%\Videos\motion\<short-name>\` (Windows). Create it with `npx hyperframes init <dir> --skip-skills`.
- Formats: YouTube/landscape 1920x1080, **Shorts/Reels/TikTok 1080x1920**, square 1080x1080. 30 fps unless asked.
- The final file goes in the project folder as `final.mp4`. Tell the user the full path.

## Quality bar ("crazy good looking")
- One strong idea per scene, big readable type (at least 64 px on 1080 wide), a clear visual hierarchy, and a consistent 2-3 colour palette with one accent.
- Motion with intent: eased entrances (power3/expo), stagger 0.04-0.08 s, at least one camera-like move (scale or parallax) per scene, no linear tweens on hero elements.
- Depth: layered backgrounds (gradients, glows, particles drawn deterministically from a seeded random), soft shadows, light bloom via layered radial gradients (not CSS filters on footage).
- Pacing: a new beat every 2-4 s, a title hook in the first 1.5 s, and an end card with the message.
- Check the registry (`hyperframes-registry`) for ready effects, transitions and caption styles before hand-writing them.

## Stay out of rabbit holes (learned 2026-11-30)
- Keep every scene in ONE composition (`index.html`) unless the video is longer than about 45 s. Text that is invisible inside separate sub-composition files was the main failure on the first long test.
- Max 3 attempts per bug. After that, **rewrite that scene more simply**. Never read HyperFrames or GSAP source code in node_modules, and never debug the renderer.
- Prefer registry blocks (`npx hyperframes catalog` / `add`) for effects over hand-written ones.
- Build a 10-15 s version first, render a draft, then extend it to the full length.

## The fast loop
1. Plan the scenes in 5-8 lines (time, visual, text, motion). Don't ask questions unless the request is ambiguous.
2. Write `index.html` and the scene compositions in ONE go.
3. `npx hyperframes lint`, then `npx hyperframes check --json`. Fix every error.
4. `npx hyperframes snapshot --at <midpoint of each scene>` and LOOK at the PNGs (you can see images). Fix layout and contrast problems you see.
5. `npx hyperframes render --quality draft -o draft.mp4` while iterating, then `--quality delivery -o final.mp4` once it looks right.
6. Verify: `ffprobe -v error -show_entries format=duration:stream=width,height -of csv=p=0 final.mp4` matches the planned duration and size.
7. Report in 2-3 lines: the path, the length, and what is in it.
