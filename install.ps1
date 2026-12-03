# NickFlix AI installer for Windows. One line in PowerShell:
#   irm https://raw.githubusercontent.com/Nicolaslahri/smartomp/main/install.ps1 | iex
# Installs oh-my-pi (omp), the Windows + common skills, ground rules, the NickFlix model entry and a `nickflix` command.
# No API key needed: the server answers on the home network and Tailscale only.
$ErrorActionPreference = "Stop"
$Repo = "Nicolaslahri/smartomp"
$Agent = Join-Path $HOME ".omp\agent"
Write-Host "== NickFlix AI setup ==" -ForegroundColor Cyan

# 1. Bun (runtime for omp)
if (-not (Get-Command bun -ErrorAction SilentlyContinue)) {
  Write-Host "Installing Bun..."
  powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://bun.sh/install.ps1 | iex"
  $env:Path = "$HOME\.bun\bin;$env:Path"
}
# 2. oh-my-pi (install or update to latest)
Write-Host "Installing/updating oh-my-pi (omp)..."
bun install -g @oh-my-pi/pi-coding-agent@latest
$env:Path = "$HOME\.bun\bin;$env:Path"

# 3. Skills + ground rules from the repo
$tmp = Join-Path $env:TEMP "smartomp"
Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
Invoke-WebRequest "https://github.com/$Repo/archive/refs/heads/main.zip" -OutFile "$tmp.zip"
Expand-Archive "$tmp.zip" $tmp -Force
$src = Get-ChildItem $tmp | Select-Object -First 1
New-Item -ItemType Directory -Force (Join-Path $Agent "skills") | Out-Null
foreach ($d in @("common\skills", "windows\skills")) {
  Get-ChildItem (Join-Path $src.FullName $d) -Directory | ForEach-Object {
    $dst = Join-Path $Agent "skills\$($_.Name)"; Remove-Item $dst -Recurse -Force -ErrorAction SilentlyContinue
    Copy-Item $_.FullName $dst -Recurse
  }
}
Copy-Item (Join-Path $src.FullName "windows\AGENTS.md") (Join-Path $Agent "AGENTS.md") -Force
# HyperFrames motion-graphics skills (HeyGen, Apache-2.0): only the skills folder, file by file
$tree = Invoke-RestMethod "https://api.github.com/repos/heygen-com/hyperframes/git/trees/main?recursive=1"
foreach ($s in @("hyperframes","hyperframes-cli","hyperframes-registry","media-use")) {
  $dst = Join-Path $Agent "skills\$s"; Remove-Item $dst -Recurse -Force -ErrorAction SilentlyContinue
  $tree.tree | Where-Object { $_.type -eq "blob" -and $_.path -like "skills/$s/*" } | ForEach-Object {
    $out = Join-Path $Agent ($_.path -replace "^skills/","skills\" -replace "/","\")
    New-Item -ItemType Directory -Force (Split-Path $out) | Out-Null
    Invoke-WebRequest "https://raw.githubusercontent.com/heygen-com/hyperframes/main/$($_.path)" -OutFile $out -UseBasicParsing
  }
}
[Environment]::SetEnvironmentVariable("HYPERFRAMES_NO_TELEMETRY","1","User"); $env:HYPERFRAMES_NO_TELEMETRY = "1"
# llama.cpp vision cannot decode WebP: make omp send PNG/JPEG
[Environment]::SetEnvironmentVariable("OMP_NO_WEBP","1","User"); $env:OMP_NO_WEBP = "1"
Write-Host "Skills and rules installed."

# 4. Model entry (server address + key)
$models = Join-Path $Agent "models.yml"
if (-not ((Test-Path $models) -and (Select-String -Path $models -Pattern "^\s+nickflix:" -Quiet))) {
  $base = $null
  foreach ($h in @("192.168.0.62", "100.90.21.7")) {
    try { Invoke-WebRequest "http://${h}:8090/health" -TimeoutSec 3 -UseBasicParsing | Out-Null; $base = "http://${h}:8090/v1"; break } catch {}
  }
  if (-not $base) { $base = "http://100.90.21.7:8090/v1"; Write-Host "Server not reachable right now; using the Tailscale address." -ForegroundColor Yellow }
  $key = "local"   # the server needs no key on the home network / Tailscale (since 2026-11-30)
  if (-not (Test-Path $models)) { "providers:" | Set-Content $models -Encoding UTF8 }
@"
  nickflix:
    baseUrl: $base
    api: openai-completions
    apiKey: $key
    models:
      - id: qwen3.8-27b
        name: NickFlix AI
        contextWindow: 98304
        maxTokens: 16384
        reasoning: false
        input: [text, image]
      - id: qwen-uncensored
        name: Qwen 27B uncensored (server, both GPUs)
        contextWindow: 65536
        maxTokens: 16384
        reasoning: false
        input: [text]
"@ | Add-Content $models -Encoding UTF8
  Write-Host "Model entry added ($base)."
} else { Write-Host "Model entry already present." }
# The main PC's model (added 2026-12-03): added on its own so machines installed earlier get it too
if (-not (Select-String -Path $models -Pattern "^\s+nickflix-pc:" -Quiet)) {
  $m = Select-String -Path $models -Pattern "baseUrl:\s*(http://[0-9.]+:8090/v1)" | Select-Object -First 1
  $pcbase = if ($m) { $m.Matches[0].Groups[1].Value } else { "http://100.90.21.7:8090/v1" }
@"
  # Looped Qwen3.8-Flash-Next on the main PC's RTX 4090, through the same server address. Answers only while the main PC serves it.
  nickflix-pc:
    baseUrl: $pcbase
    api: openai-completions
    apiKey: local
    models:
      - id: qwen3.8-flash-next
        name: Flash Next (main PC)
        contextWindow: 262144
        maxTokens: 16384
        reasoning: false
        input: [text, image]
"@ | Add-Content $models -Encoding UTF8
  Write-Host "Main PC model entry added ($pcbase)."
}

# 5. Browser relay + computer use
Write-Host "Configuring omp (browser relay, computer use)..."
omp config set browser.relay true | Out-Null
omp config set computer.enabled true | Out-Null
$j = Start-Job { omp browser-relay install }
if (-not (Wait-Job $j -Timeout 60)) { Stop-Job $j; Write-Host "browser relay install timed out, skipped (run later: omp browser-relay install)" -ForegroundColor Yellow }
Remove-Job $j -Force -ErrorAction SilentlyContinue
# plain `omp` uses the server model too
# Windows PowerShell 5.1 strips double quotes from native-command arguments: escape them there
$roles = '{"default":"nickflix/qwen3.8-27b","smol":"nickflix/qwen3.8-27b","slow":"nickflix/qwen3.8-27b","plan":"nickflix/qwen3.8-27b"}'
$order = '["nickflix"]'
if ($PSVersionTable.PSVersion.Major -lt 7) { $roles = $roles -replace '"', '\"'; $order = $order -replace '"', '\"' }
omp config set modelRoles $roles | Out-Null
omp config set modelProviderOrder $order | Out-Null

# 6. `nickflix` command
$cmd = Join-Path "$HOME\.bun\bin" "nickflix.cmd"
# Ask the central model manager for NickFlix AI first (it refuses to cut off someone else's request).
"@echo off`r`ncurl.exe -s -m 10 -X POST ""https://data.shizuka.in/api/model?to=bonsai"" >nul 2>&1`r`nomp --model nickflix/qwen3.8-27b --tools read,edit,write,bash,grep,glob,eval,todo %*" | Set-Content $cmd -Encoding ASCII
$f = Join-Path "$HOME\.bun\bin" "flashnext.cmd"
"@echo off`r`nomp --model nickflix-pc/qwen3.8-flash-next --tools read,edit,write,bash,grep,glob,eval,todo %*" | Set-Content $f -Encoding ASCII
$q = Join-Path "$HOME\.bun\bin" "qwen-ai.cmd"
"@echo off`r`necho Switching the server to the uncensored Qwen (central model manager)...`r`ncurl.exe -s -m 10 -X POST ""https://data.shizuka.in/api/model?to=qwen""`r`necho.`r`nomp --model nickflix/qwen-uncensored --tools read,edit,write,bash,grep,glob,eval,todo %*" | Set-Content $q -Encoding ASCII
# 7. Premiere Pro bridge (scripts run inside Premiere, no screenshots) + `ppro` command
$cep = Join-Path $env:APPDATA "Adobe\CEP\extensions\smartomp-bridge"
Remove-Item $cep -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force (Split-Path $cep) | Out-Null
Copy-Item (Join-Path $src.FullName "windows\premiere") $cep -Recurse
foreach ($v in 9..13) {   # allow unsigned CEP extensions (needed for our own local bridge)
  $k = "HKCU:\Software\Adobe\CSXS.$v"
  New-Item -Path $k -Force | Out-Null
  Set-ItemProperty -Path $k -Name PlayerDebugMode -Value "1" -Type String
}
$pbin = Join-Path $Agent "bin"; New-Item -ItemType Directory -Force $pbin | Out-Null
Copy-Item (Join-Path $src.FullName "windows\bin\ppro.ps1") (Join-Path $pbin "ppro.ps1") -Force
"@echo off`r`npowershell -NoProfile -ExecutionPolicy Bypass -File ""$pbin\ppro.ps1"" %*" | Set-Content (Join-Path "$HOME\.bun\bin" "ppro.cmd") -Encoding ASCII
Write-Host "Premiere bridge installed (restart Premiere once; check with: ppro ping)."

$upd = Join-Path "$HOME\.bun\bin" "smartomp-update.cmd"
"@echo off`r`npowershell -NoProfile -ExecutionPolicy Bypass -Command ""irm https://raw.githubusercontent.com/$Repo/main/install.ps1 | iex""" | Set-Content $upd -Encoding ASCII
Write-Host ""
Write-Host "Update later with:  smartomp-update"
Write-Host "Done. Open a NEW terminal and run:  nickflix" -ForegroundColor Green
Write-Host "One-time Chrome step: chrome://extensions > Developer mode > Load unpacked > $HOME\.omp\browser-relay\extension"
