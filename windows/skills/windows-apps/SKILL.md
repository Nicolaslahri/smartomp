---
name: windows-apps
description: Fast recipes for specific apps on Nicolas's Windows laptop - Chrome, File Explorer, Notepad, Office, WhatsApp/Discord, Spotify, Adobe Premiere Pro. Use together with windows-desktop when the task names one of these apps.
---

# App recipes (Windows)

## Chrome
Use **fast-chrome** (browser relay) for anything on a website. New window only: `Start-Process chrome "--new-window https://example.com"`.

## File Explorer
Open a folder: `Invoke-Item "$env:USERPROFILE\Downloads"`. Select a file in Explorer: `explorer.exe /select,"C:\path\file.mp4"`. For file operations use PowerShell (windows-system), not clicking.

## Notepad, Office (Word, Excel)
Notepad exposes a full UI Automation tree: `find({ role: "edit" })` then `type` / `value`.
Office: prefer editing files directly (docx/xlsx via scripts) over driving the UI. To open: `Invoke-Item file.docx`.

## WhatsApp desktop / Discord
- Focus with `AppActivate("WhatsApp")` or `AppActivate("Discord")`.
- Discord quick switcher: `^k`, type the name, `{ENTER}`.
- Write the message via clipboard + `^v`. **Only press Enter if the user said to send.**

## Spotify
Media keys (windows-system). Search: focus Spotify, `^l`, type, `{ENTER}`.

## Adobe Premiere Pro
- Script it, don't click it. Premiere is driven through its scripting API (ExtendScript/UXP), using a Premiere MCP plugin when one is installed. Clicking timelines is unreliable.
- Without the plugin, do only simple UI steps: open a project with `Invoke-Item project.prproj`, use menus through `win.menu.select([...])`, and export with the user's preset.
- For cuts, subtitles and silence removal, prefer ffmpeg/auto-editor scripts on the media files, then import the result.
