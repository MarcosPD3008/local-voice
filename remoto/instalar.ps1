# Baja a esta carpeta el motor audio.cpp (Windows, Vulkan) y los modelos Higgs v3 y Fish S2 Pro: unos 11 GB.
# Se puede relanzar: retoma las descargas donde quedaron.
$ErrorActionPreference = 'Continue'
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force motor, modelos, refs, rondas, salidas, logs | Out-Null
$base = 'https://huggingface.co/audio-cpp/audio.cpp-gguf/resolve/main'
$bajar = @(
  @('motor.zip', 'https://github.com/0xShug0/audio.cpp/releases/download/v0.9.9/audio-v0.9.9-bin-windows-x64-vulkan.zip'),
  @('modelos\higgs-audio-v3-tts-4b-q8_0.gguf', "$base/Higgs-Audio-v3-TTS-4B-GGUF/higgs-audio-v3-tts-4b-q8_0.gguf"),
  @('modelos\fish-audio-s2-pro-q8_0.gguf', "$base/Fish-Audio-S2-Pro-GGUF/fish-audio-s2-pro-q8_0.gguf")
)
foreach ($b in $bajar) {
  "BAJANDO $($b[0])"
  curl.exe -L --fail --retry 5 --retry-delay 5 -C - -s -S -o $b[0] $b[1]
  "  codigo $LASTEXITCODE, $([math]::Round((Get-Item $b[0]).Length/1MB)) MB"
  if ($b[0] -eq 'motor.zip' -and -not (Get-ChildItem motor -Recurse -Filter audiocpp_cli.exe)) {
    Expand-Archive motor.zip -DestinationPath motor -Force
    "  motor: " + (Get-ChildItem motor -Recurse -Filter *.exe | ForEach-Object Name) -join ', '
  }
}
"FIN"
