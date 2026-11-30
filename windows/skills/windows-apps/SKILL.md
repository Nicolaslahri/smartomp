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
Use the **premiere-pro** skill: Premiere is scripted through the smartomp bridge (`ppro ping`, `ppro info`, `ppro run script.jsx`). Never click the timeline or screenshot to learn the project.
