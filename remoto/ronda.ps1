# Genera las tomas de una tanda. Uso: ronda.ps1 <nombre>
# Lee rondas\<nombre>.json = { cli, tomas: [ { id, args[] } ] } y corre el motor una vez por toma
# con esos argumentos tal cual. Las rutas de los argumentos son relativas a esta carpeta.
param([string]$n)
Set-Location $PSScriptRoot
$tanda = Get-Content "rondas\$n.json" -Raw -Encoding UTF8 | ConvertFrom-Json
New-Item -ItemType Directory -Force "salidas\$n" | Out-Null
[Console]::OutputEncoding = [Text.Encoding]::UTF8
foreach ($t in $tanda.tomas) {
  [string[]]$a = $t.args
  "TOMA $($t.id)"
  $r = Measure-Command { & (Join-Path $PSScriptRoot $tanda.cli) @a 2>&1 | Select-Object -Last 6 | ForEach-Object { "   $_" } | Out-Host }
  "   -> $([math]::Round($r.TotalSeconds)) s, existe=$(Test-Path "salidas\$n\$($t.id).wav")"
}
"FIN"
