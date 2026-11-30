<#
Puts the transcript lab into a Yogurt checkout, on a new branch `transcript-lab`.

  powershell -ExecutionPolicy Bypass -File tools\apply.ps1 -Yogurt C:\path\to\yogurt

The checkout should be at the Yogurt version in patch\BASE_VERSION (or close to it). Build and run Yogurt as usual
afterwards. The lab stays off until transcript-lab.json exists (tools\write-config.ps1).
#>
param([Parameter(Mandatory)][string]$Yogurt, [string]$Branch = 'transcript-lab')
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$patch = Join-Path $repo 'patch\transcript-lab.patch'
$base = (Get-Content (Join-Path $repo 'patch\BASE') -TotalCount 1).Trim()

function Invoke-Git { & git.exe -C $Yogurt @args; if ($LASTEXITCODE) { throw "git $args failed" } }

if (& git -C $Yogurt status --porcelain) { throw "$Yogurt has uncommitted changes: commit or stash them first" }
& git -C $Yogurt rev-parse -q --verify "$base^{commit}" | Out-Null
if ($LASTEXITCODE) { Write-Host "The patch was made on Yogurt $base; this checkout doesn't have that commit. Trying anyway." -ForegroundColor Yellow }

Invoke-Git switch -c $Branch
& git -C $Yogurt am -3 $patch
if ($LASTEXITCODE) {
  Write-Host "The patch doesn't apply cleanly to this Yogurt version. Resolve the files git lists, then 'git am --continue'," -ForegroundColor Red
  Write-Host "or give up with 'git am --abort'. patch\HOOKS.md says what each change in Yogurt's own files is for." -ForegroundColor Red
  exit 1
}
Write-Host "Transcript lab applied on branch $Branch. Next: build Yogurt, then tools\write-config.ps1." -ForegroundColor Green
