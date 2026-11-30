# Premiere Pro bridge + `ppro` command only. One line in PowerShell:
#   irm https://raw.githubusercontent.com/Nicolaslahri/smartomp/main/install-premiere.ps1 | iex
$ErrorActionPreference = "Stop"
$Repo = "Nicolaslahri/smartomp"
$Agent = Join-Path $HOME ".omp\agent"
Write-Host "== Premiere bridge setup ==" -ForegroundColor Cyan
$tmp = Join-Path $env:TEMP "smartomp-ppro"
Remove-Item $tmp, "$tmp.zip" -Recurse -Force -ErrorAction SilentlyContinue
Invoke-WebRequest "https://github.com/$Repo/archive/refs/heads/main.zip" -OutFile "$tmp.zip" -UseBasicParsing
Expand-Archive "$tmp.zip" $tmp -Force
$src = Get-ChildItem $tmp | Select-Object -First 1

# skill
$sk = Join-Path $Agent "skills\premiere-pro"
Remove-Item $sk -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force (Split-Path $sk) | Out-Null
Copy-Item (Join-Path $src.FullName "windows\skills\premiere-pro") $sk -Recurse
Copy-Item (Join-Path $src.FullName "windows\AGENTS.md") (Join-Path $Agent "AGENTS.md") -Force
Write-Host "1/3 skill installed"

# bridge inside Premiere
$cep = Join-Path $env:APPDATA "Adobe\CEP\extensions\smartomp-bridge"
Remove-Item $cep -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force (Split-Path $cep) | Out-Null
Copy-Item (Join-Path $src.FullName "windows\premiere") $cep -Recurse
foreach ($v in 9..13) {
  $k = "HKCU:\Software\Adobe\CSXS.$v"
  New-Item -Path $k -Force | Out-Null
  Set-ItemProperty -Path $k -Name PlayerDebugMode -Value "1" -Type String
}
Write-Host "2/3 bridge installed in $cep"

# ppro command
$pbin = Join-Path $Agent "bin"; New-Item -ItemType Directory -Force $pbin | Out-Null
Copy-Item (Join-Path $src.FullName "windows\bin\ppro.ps1") (Join-Path $pbin "ppro.ps1") -Force
$bunbin = Join-Path $HOME ".bun\bin"; New-Item -ItemType Directory -Force $bunbin | Out-Null
"@echo off`r`npowershell -NoProfile -ExecutionPolicy Bypass -File ""$pbin\ppro.ps1"" %*" | Set-Content (Join-Path $bunbin "ppro.cmd") -Encoding ASCII
Write-Host "3/3 ppro command installed"
Write-Host "Done. Restart Premiere, open a NEW PowerShell, run:  ppro ping" -ForegroundColor Green
