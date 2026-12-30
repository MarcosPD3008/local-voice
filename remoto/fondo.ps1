# Lanza <script>.ps1 [arg] de esta carpeta separado de la conexion SSH, para que siga aunque se corte.
# Escribe logs\<script>-<arg>.log. Uso: fondo.ps1 <script> [arg]
param([string]$n, [string]$a = '')
$d = $PSScriptRoot
New-Item -ItemType Directory -Force "$d\logs" | Out-Null
[string]$c = "cmd /c powershell -NoProfile -ExecutionPolicy Bypass -File `"$d\$n.ps1`" $a > `"$d\logs\$n-$a.log`" 2>&1"
(Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine=$c}).ReturnValue
