---
name: linux-apps
description: Fast recipes for specific apps on Nicolas's Linux PC - Chrome, Discord, Spotify/media, file manager, terminal, Obsidian, Steam, Claude desktop. Use together with hyprland-desktop when the task names one of these apps.
---

# App recipes (Linux)

Window classes on this PC: `google-chrome`, `discord`, `com.anthropic.Claude`, `foot` (terminal), `org.gnome.Calculator`.
Focus with `hyprctl dispatch 'hl.dsp.focus({ window = "class:<class>" })'`, then use ydotool keys (keycode table in hyprland-desktop).

## Chrome
Use the **fast-chrome** skill (browser relay) for anything on a website. Desktop-level actions only:
```bash
google-chrome-stable --new-window "https://example.com" &   # new window
```

## Discord (Electron: no AX, keyboard only)
- Jump to a channel or person: focus, then Ctrl+K `29:1 37:1 37:0 29:0`, type the name, Enter `28:1 28:0`.
- Write a message: paste it with `wl-copy` + Ctrl+V. **Only press Enter if the user said to send.**

## Spotify and any media player
Media keys: play/pause `ydotool key 164:1 164:0`, next `163:1 163:0`, previous `165:1 165:0` (playerctl is not installed). Search inside Spotify: focus it, Ctrl+L `29:1 38:1 38:0 29:0`, type, Enter.

## Files (file manager)
`xdg-open <folder>` opens the default file manager there. For file operations, prefer bash (linux-system) over clicking.

## Terminal (foot)
Run commands yourself with bash. Only open a terminal window when the user wants to see it: `hyprctl dispatch 'hl.dsp.exec_cmd("foot")'`.

## Obsidian
Open a note by URI: `xdg-open "obsidian://open?vault=nickflix&file=Home%20Server%2FBonsai%20LLM"`. Notes are plain markdown under `/mnt/DriveD/Documents/Obsidian/nickflix`, so read and edit them as files.

## Steam
`xdg-open steam://rungameid/<appid>` launches a game. `steam://open/downloads` opens the downloads page.

## Claude desktop app (class com.anthropic.Claude)
Do not type into it unless the user asks.
