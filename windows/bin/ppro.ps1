# ppro: drive Adobe Premiere Pro through the smartomp bridge (http://127.0.0.1:7171).
#   ppro ping                      is Premiere + the bridge up?
#   ppro info [fx]                 project, bins, active sequence, every clip (JSON). Use instead of screenshots.
#   ppro run script.jsx            run an ExtendScript file (helpers: object P, see the premiere-pro skill)
#   ppro eval "return P.info();"   run inline ExtendScript
#   ppro frame <sec> [out.png]     save one frame of the active sequence as PNG (to look at the result)
#   ppro open project.prproj       open a project and wait until the bridge answers
#   ppro help                      list the P.* helpers
param([Parameter(Position = 0)][string]$Cmd = "usage",
      [Parameter(Position = 1, ValueFromRemainingArguments = $true)][string[]]$Rest)
$ErrorActionPreference = "Stop"
$U = "http://127.0.0.1:7171"
[Console]::OutputEncoding = [Text.Encoding]::UTF8

function Ping { try { (Invoke-WebRequest "$U/ping" -UseBasicParsing -TimeoutSec 3).Content } catch { $null } }
function Send([string]$code) {
  try {
    $r = Invoke-WebRequest "$U/eval" -Method Post -UseBasicParsing -TimeoutSec 1800 `
      -ContentType "text/plain; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes($code))
    $r.Content
  } catch {
    Write-Output ('{"ok":false,"error":"bridge not answering. Is Premiere open? If yes: Window > Extensions > smartomp bridge. (' + ($_.Exception.Message -replace '"', "'") + ')"}')
    exit 1
  }
}
function Q([string]$s) { '"' + ($s -replace '\\', '/' -replace '"', '\"') + '"' }

switch ($Cmd) {
  "ping"  { $p = Ping; if ($p) { $p } else { '{"ok":false,"error":"no bridge: Premiere closed, or open Window > Extensions > smartomp bridge"}'; exit 1 } }
  "info"  { Send ("return P.info(" + ($(if ($Rest -contains "fx") { "true" } else { "false" })) + ");") }
  "run"   { if (-not $Rest) { throw "usage: ppro run script.jsx" }; Send (Get-Content -Raw -Encoding UTF8 $Rest[0]) }
  "eval"  { Send ($Rest -join " ") }
  "help"  { Send "return P.help();" }
  "frame" {
    $sec = if ($Rest.Count -ge 1) { $Rest[0] } else { "0" }
    $out = if ($Rest.Count -ge 2) { $Rest[1] } else { Join-Path $env:TEMP ("ppro-frame-" + $sec + ".png") }
    Send ("return P.frame($sec, " + (Q $out) + ");")
  }
  "open"  {
    $f = (Resolve-Path $Rest[0]).Path
    Invoke-Item $f
    for ($i = 0; $i -lt 90; $i++) {
      Start-Sleep 2
      if (Ping) { $r = Send "return app.project.path;"; if ($r -match [regex]::Escape((Split-Path $f -Leaf))) { $r; exit 0 } }
    }
    '{"ok":false,"error":"Premiere did not open the project within 3 minutes (dialog waiting?)"}'; exit 1
  }
  default { Get-Content $PSCommandPath | Select-Object -Skip 1 -First 8 | ForEach-Object { $_ -replace '^# ?', '' } }
}
