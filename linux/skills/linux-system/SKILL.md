---
name: linux-system
description: Fast system tasks on Nicolas's CachyOS (Arch) PC - find and manage files, disk space, processes, services, packages, network, audio, media, notifications, open files and URLs, screenshots to file, the home server over SSH. Use for any non-GUI system job on Linux.
---

# Linux system recipes (bash). The login shell is fish, but run these with bash.

## Files
```bash
find ~ -iname "*invoice*" -newermt "-7 days" 2>/dev/null | head -20      # by name and age
grep -rIl --exclude-dir={.git,node_modules} "search text" ~/Documents | head  # by content
du -sh ~/Downloads/* 2>/dev/null | sort -h | tail -10                     # biggest items
df -h / /mnt/DriveD                                                       # free space
ls -lt ~/Downloads | head -10                                             # newest downloads
xdg-open ~/Downloads/file.pdf                                             # open with default app
gio trash ~/Downloads/old.zip                                             # delete = move to trash (ask first)
```
Big drives: `/mnt/DriveD` (projects, Obsidian at `/mnt/DriveD/Documents/Obsidian/nickflix`).

## Processes and services
```bash
ps -eo pid,comm,%cpu,%mem --sort=-%cpu | head -10
pgrep -af <name>
systemctl --user status <unit> ; systemctl --user restart <unit>   # user services need no password
```
System services and packages need `sudo`. **Never type a password.** Give the user the exact command to run instead.

## Packages (Arch / CachyOS), always ask before installing
```bash
pacman -Qs <name>          # installed?
pacman -Ss <name> | head   # in the repos?
# install: tell the user to run  sudo pacman -S <name>   (or paru -S <name> for AUR)
```

## Network
```bash
ip -br addr ; ping -c2 1.1.1.1 ; tailscale status | head
curl -s -o /dev/null -w '%{http_code}\n' https://example.com
```

## Audio, media, notifications
```bash
wpctl get-volume @DEFAULT_AUDIO_SINK@ ; wpctl set-volume @DEFAULT_AUDIO_SINK@ 35% ; wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle
ydotool key 164:1 164:0     # media play/pause   (playerctl is NOT installed; media keys work everywhere)
ydotool key 163:1 163:0     # next track
ydotool key 165:1 165:0     # previous track
notify-send "NickFlix AI" "Task finished"
```

## Screenshots to a file (only when the user wants an image file)
```bash
grim ~/Pictures/screen-$(date +%F-%H%M%S).png
grim -g "$(hyprctl activewindow -j | python3 -c 'import sys,json;c=json.load(sys.stdin);print(f"{c[\"at\"][0]},{c[\"at\"][1]} {c[\"size\"][0]}x{c[\"size\"][1]}")')" ~/Pictures/window.png
```

## Clipboard
```bash
wl-paste ; printf '%s' "text" | wl-copy
```

## Home server (Debian, Docker): ssh nickflix@192.168.0.62
```bash
ssh nickflix@192.168.0.62 'docker ps --format "{{.Names}}\t{{.Status}}" | head -50'
ssh nickflix@192.168.0.62 'df -h /mnt/storage; uptime'
```
Its own model runs there. Do not restart the `bonsai` or `qwen` containers: they are you.
