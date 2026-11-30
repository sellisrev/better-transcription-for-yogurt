<#
Writes Yogurt's transcript-lab.json (Windows: %APPDATA%\Yogurt), which turns the lab on.

  powershell -ExecutionPolicy Bypass -File tools\write-config.ps1 -Models C:\AI\models\audio -Engines C:\AI\engines

-Models:  the folder models\get-models.sh downloaded into.
-Engines: the folder engines\build-windows.cmd built into.
ffmpeg is looked up on PATH unless -Ffmpeg is given. An existing file is kept unless -Force.
Delete the file to turn the lab off.
#>
param([Parameter(Mandatory)][string]$Models, [Parameter(Mandatory)][string]$Engines, [string]$Ffmpeg,
      [string]$Out = (Join-Path $env:APPDATA 'Yogurt\transcript-lab.json'), [switch]$Force)
$ErrorActionPreference = 'Stop'
if ((Test-Path $Out) -and -not $Force) { throw "$Out exists; pass -Force to replace it" }
if (-not $Ffmpeg) { $Ffmpeg = (Get-Command ffmpeg -ErrorAction Stop).Source }

$cfg = Get-Content (Join-Path (Split-Path -Parent $PSScriptRoot) 'config\transcript-lab.example.json') -Raw | ConvertFrom-Json
$cfg.ffmpeg = $Ffmpeg
$cfg.engines.transcribe = Join-Path $Engines 'transcribe.cpp\build\bin\transcribe-cli.exe'
$cfg.engines.nemo = Join-Path $Engines 'NeMo-Speech.cpp\build-vulkan\bin\nemo-speech.exe'
foreach ($m in $cfg.models) { $m.path = Join-Path $Models $m.path }

$missing = @($cfg.ffmpeg, $cfg.engines.transcribe, $cfg.engines.nemo) + @($cfg.models | ForEach-Object path) | Where-Object { -not (Test-Path $_) }
if ($missing) { throw "Not found:`n  $($missing -join "`n  ")" }

New-Item -ItemType Directory -Force (Split-Path -Parent $Out) | Out-Null
[IO.File]::WriteAllText($Out, ($cfg | ConvertTo-Json -Depth 6))
Write-Host "Wrote $Out. Yogurt reads it at start; restart Yogurt." -ForegroundColor Green
