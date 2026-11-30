---
name: windows-system
description: Fast system tasks on Nicolas's Windows laptop with PowerShell - find and manage files, disk space, processes, services, installed apps (winget), network, audio and media keys, settings pages, power, screenshots to file, the home server over SSH. Use for any non-GUI system job on Windows.
---

# Windows system recipes (PowerShell: run as `powershell -NoProfile -Command "..."`)

## Files
```powershell
Get-ChildItem $env:USERPROFILE -Recurse -Filter "*invoice*" -ErrorAction SilentlyContinue | Where-Object LastWriteTime -gt (Get-Date).AddDays(-7) | Select-Object -First 20 FullName
Select-String -Path "$env:USERPROFILE\Documents\*.txt" -Pattern "search text" -List | Select-Object -First 10 Path
Get-ChildItem "$env:USERPROFILE\Downloads" | Sort-Object LastWriteTime -Descending | Select-Object -First 10 Name, Length, LastWriteTime
Get-PSDrive -PSProvider FileSystem | Select-Object Name, @{n="FreeGB";e={[math]::Round($_.Free/1GB,1)}}, @{n="UsedGB";e={[math]::Round($_.Used/1GB,1)}}
Invoke-Item "$env:USERPROFILE\Downloads\file.pdf"          # open with default app
```
Delete = Recycle Bin, and always ask first:
```powershell
Add-Type -AssemblyName Microsoft.VisualBasic; [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile("C:\path\file.zip",'OnlyErrorDialogs','SendToRecycleBin')
```

## Processes and services
```powershell
Get-Process | Sort-Object CPU -Descending | Select-Object -First 10 Name, Id, CPU, @{n="MemMB";e={[math]::Round($_.WS/1MB)}}
Get-Service | Where-Object Status -eq Running | Select-Object -First 30 Name, DisplayName
```
Admin actions need an elevated shell. Never try to bypass UAC: give the user the command to run.

## Apps (winget): always ask before installing
```powershell
winget list --name "Premiere" ; winget search "obs studio" | Select-Object -First 8
# install: ask, then  winget install --id <Id> -e --accept-package-agreements
```

## Network
```powershell
Get-NetIPAddress -AddressFamily IPv4 | Where-Object IPAddress -notlike "169.*" | Select-Object InterfaceAlias, IPAddress
Test-NetConnection 192.168.0.62 -Port 8090 | Select-Object TcpTestSucceeded
```

## Audio and media keys
```powershell
$ws = New-Object -ComObject WScript.Shell; $ws.SendKeys([char]173)                              # mute toggle
$ws = New-Object -ComObject WScript.Shell; 1..5 | ForEach-Object { $ws.SendKeys([char]175) }      # volume up (2% each)
$ws = New-Object -ComObject WScript.Shell; 1..5 | ForEach-Object { $ws.SendKeys([char]174) }      # volume down
$ws = New-Object -ComObject WScript.Shell; $ws.SendKeys([char]179)                              # play/pause
$ws = New-Object -ComObject WScript.Shell; $ws.SendKeys([char]176)                              # next track
```

## Settings pages (opening is safe; changing anything needs a yes)
`Start-Process "ms-settings:display"`, `ms-settings:sound`, `ms-settings:network`, `ms-settings:bluetooth`, `ms-settings:windowsupdate`, `ms-settings:apps-volume`.

## Notifications and screenshots to a file
```powershell
Add-Type -AssemblyName System.Windows.Forms; $n = New-Object System.Windows.Forms.NotifyIcon; $n.Icon=[System.Drawing.SystemIcons]::Information; $n.Visible=$true; $n.ShowBalloonTip(4000,"NickFlix AI","Task finished",'Info')
Add-Type -AssemblyName System.Windows.Forms,System.Drawing; $b=[System.Windows.Forms.SystemInformation]::VirtualScreen; $bmp=New-Object System.Drawing.Bitmap $b.Width,$b.Height; [System.Drawing.Graphics]::FromImage($bmp).CopyFromScreen($b.Left,$b.Top,0,0,$bmp.Size); $bmp.Save("$env:USERPROFILE\Pictures\screen.png")
```

## Power (ask first)
`shutdown /s /t 60` (cancel with `shutdown /a`), `rundll32.exe powrprof.dll,SetSuspendState 0,1,0` (sleep).

## Home server
`ssh nickflix@192.168.0.62 "docker ps --format '{{.Names}} {{.Status}}'"` (the SSH key must be set up on this laptop first). Do not restart the `bonsai` or `qwen` containers: they are you.
