---
name: hyprland-desktop
description: Control any desktop app on Nicolas's Linux PC (Hyprland 0.57 on Wayland). Covers listing, launching, focusing and closing windows, typing, key shortcuts, clipboard, and reading what an app shows through accessibility (AX). Tested 2026-11-30. Use for any task in a desktop app that is not a website.
---

# Hyprland desktop (Linux): tested recipes

What works on this PC (tested): Hyprland 0.57 uses **Lua dispatchers**. omp's `computer` helpers can READ windows through accessibility (`ax`, `find`, `apps.list`, `apps.open`), but omp **cannot** take screenshots or send input on Wayland (`capture:false, input:false`). So:
- **ACT** with `hyprctl` (launch, focus, close) and `ydotool` (keys, typing).
- **READ** with `hyprctl ... -j` (which windows exist) and omp AX (what the app shows: text, values, buttons).
- Pressing buttons via AX (`el.press()`) is unreliable on GTK apps. Prefer keyboard input.

## 1. Which windows are open
```bash
hyprctl clients -j | python3 -c 'import sys,json;[print(c["class"],"|",c["title"][:70],"| ws",c["workspace"]["name"]) for c in json.load(sys.stdin)]'
hyprctl activewindow -j | python3 -c 'import sys,json;c=json.load(sys.stdin);print(c["class"],"|",c["title"])'
```

## 2. Launch an app and wait for its window (one bash call)
```bash
hyprctl dispatch 'hl.dsp.exec_cmd("gnome-calculator")'
for i in $(seq 80); do hyprctl clients -j | grep -q '"class": "org.gnome.Calculator"' && break; sleep 0.1; done
```
- Unsure of the command? Find the app's .desktop entry: `grep -il "^Name=.*calc" /usr/share/applications/*.desktop ~/.local/share/applications/*.desktop`, then `gtk-launch <file-without-.desktop>`.
- The class to wait for is in the .desktop file (`StartupWMClass=`). Otherwise, check `hyprctl clients -j` once after launching.

## 3. Focus a window (RE2 regex on class or title)
```bash
hyprctl dispatch 'hl.dsp.focus({ window = "class:org.gnome.Calculator" })'
hyprctl dispatch 'hl.dsp.focus({ window = "title:.*WhatsApp.*" })'
hyprctl dispatch 'hl.dsp.focus({ workspace = "3" })'
```

## 4. Type and press keys (always focus first, in the same command)
```bash
hyprctl dispatch 'hl.dsp.focus({ window = "class:org.gnome.Calculator" })' && sleep 0.25 && ydotool type --key-delay 6 -- "7*6" && ydotool key 28:1 28:0
```
Long or unicode text: put it on the clipboard and paste, which is faster and safe for any characters.
```bash
printf '%s' "any long text, emojis ok" | wl-copy && hyprctl dispatch 'hl.dsp.focus({ window = "class:discord" })' && sleep 0.25 && ydotool key 29:1 47:1 47:0 29:0
```
ydotool keycodes (`CODE:1` = down, `CODE:0` = up; hold modifiers around a key):

| key | code | key | code | key | code |
|---|---|---|---|---|---|
| Esc | 1 | Enter | 28 | Tab | 15 |
| Backspace | 14 | Space | 57 | Delete | 111 |
| Ctrl | 29 | Shift | 42 | Alt | 56 |
| Super | 125 | Up | 103 | Down | 108 |
| Left | 105 | Right | 106 | Home / End | 102 / 107 |
| PgUp / PgDn | 104 / 109 | F1..F10 | 59..68 | F11 / F12 | 87 / 88 |
| A | 30 | C | 46 | F | 33 |
| L | 38 | N | 49 | S | 31 |
| T | 20 | V | 47 | W | 17 |
| Z | 44 | K | 37 | Play/Pause | 164 |
| Next track | 163 | Prev track | 165 | Vol up / down | 115 / 114 |

Common chords: Ctrl+A `29:1 30:1 30:0 29:0`, Ctrl+S `29:1 31:1 31:0 29:0`, Ctrl+F `29:1 33:1 33:0 29:0`, Ctrl+L `29:1 38:1 38:0 29:0`, Ctrl+T `29:1 20:1 20:0 29:0`, Ctrl+Shift+T `29:1 42:1 20:1 20:0 42:0 29:0`, Alt+Tab `56:1 15:1 15:0 56:0`.
Never press Enter in a chat app unless the user asked you to send.

## 5. Read what an app shows (omp eval, JavaScript)
Works for apps that expose accessibility: GTK and GNOME apps, most Qt apps, LibreOffice. Chrome, Electron and Discord expose nothing unless started with accessibility flags.
```js
const win = await computer.window({ app: "gnome-calculator" });           // app = .desktop id or binary name
const t = await win.ax({ maxDepth: 14, all: true });                      // ONE string, one node per line
console.log(t.split("\n").filter(l => /textbox|statictext|button/i.test(l)).slice(0, 40).join("\n"));
const [field] = await win.find({ role: "textbox" }); console.log(await field?.value());
```
Tested: typing `7*6` Enter with ydotool, then reading AX, shows `textbox: "42"`.
Find apps: `await computer.apps.list({ query: "calc" })`. This returns the id, path, `running` and pid.

## 6. Close: ONLY the window the user named
```bash
hyprctl dispatch 'hl.dsp.window.close({ window = "class:org.gnome.Calculator" })'
```
- Tested: a selector that matches nothing closes nothing.
- **NEVER** call `hl.dsp.window.close()` or `kill` without `window = ...`, because that closes the ACTIVE window. Never "test" close commands.

## 7. Windows, workspaces and layout
```bash
hyprctl dispatch 'hl.dsp.window.move({ window = "class:foot", workspace = "4" })'
hyprctl dispatch 'hl.dsp.focus({ workspace = "4" })'
hyprctl dispatch 'hl.dsp.workspace.toggle_special("magic")'
```

## Speed rules
- One bash call per phase: launch + wait, or focus + type + Enter. Then one AX read to verify.
- Do not take screenshots to "look". You cannot see them, and they do not work on Wayland. Read with AX or `hyprctl -j`.
