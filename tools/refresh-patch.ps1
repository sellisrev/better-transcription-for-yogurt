<#
Moves the patch onto a newer Yogurt: applies it to the given commit in a throwaway worktree, runs the lab's tests and
the typecheck there, and writes the refreshed patch\transcript-lab.patch, BASE and BASE_VERSION.

  powershell -ExecutionPolicy Bypass -File tools\refresh-patch.ps1 -Yogurt C:\path\to\yogurt [-Onto upstream/main]

Look at what changed upstream (dependencies and the lockfile in particular) before running it: it installs the new
version's packages. On a conflict it stops and leaves the worktree: resolve there, 'git am --continue', then run again
with -Continue. The worktree is at a short path because the native build breaks past Windows' 260-character limit.
#>
param([Parameter(Mandatory)][string]$Yogurt, [string]$Onto = 'upstream/main', [string]$Worktree = "$env:SystemDrive\ytl",
      [switch]$Continue, [switch]$SkipTests)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$patch = Join-Path $repo 'patch\transcript-lab.patch'

function Run($what, $cmd) {
  Write-Host "== $what" -ForegroundColor Cyan
  cmd /c "$cmd 2>&1"
  if ($LASTEXITCODE) { throw "$what failed (worktree kept at $Worktree)" }
}

if (-not $Continue) {
  if (Test-Path $Worktree) { throw "$Worktree exists: remove it (git -C $Yogurt worktree remove --force $Worktree) or pass -Continue" }
  Run 'worktree' "git -C `"$Yogurt`" worktree add --detach `"$Worktree`" $Onto"
  cmd /c "git -C `"$Worktree`" am -3 `"$patch`" 2>&1"
  if ($LASTEXITCODE) {
    Write-Host "Conflicts in $Worktree. Resolve them (patch\HOOKS.md: take Yogurt's side, put the hooks back), 'git am --continue', then rerun with -Continue." -ForegroundColor Red
    exit 1
  }
}
$count = (cmd /c "git -C `"$Worktree`" rev-list --count $Onto..HEAD").Trim()
if ($count -ne '1') { throw "expected exactly one commit on top of $Onto in $Worktree, found $count" }

if (-not $SkipTests) {
  Run 'install (frozen lockfile)' "cd /d `"$Worktree`" && corepack pnpm install --frozen-lockfile"
  Run 'lab tests' "cd /d `"$Worktree`" && corepack pnpm -C app exec vitest run test/labCombine.test.ts test/labWindows.test.ts test/labStore.test.ts test/labRun.test.ts test/transcriptView.test.ts test/transcriptFind.test.ts test/transcriptFindControls.test.ts"
  Run 'typecheck' "cd /d `"$Worktree`" && corepack pnpm -C app run typecheck"
}

# the patch is public: it carries this repo's own (noreply) identity, never the author of the Yogurt clone it came from
$name = (cmd /c "git -C `"$repo`" config user.name").Trim(); $email = (cmd /c "git -C `"$repo`" config user.email").Trim()
if (-not $email -or $email -notmatch 'noreply') { throw "set a noreply git identity in $repo first (git config user.email ...@users.noreply.github.com)" }
cmd /c "git -C `"$Worktree`" -c user.name=`"$name`" -c user.email=$email commit -q --amend --no-edit --reset-author"
if ($LASTEXITCODE) { throw 'could not set the patch author' }
cmd /c "git -C `"$Worktree`" format-patch -1 HEAD --stdout > `"$patch`""
if ($LASTEXITCODE) { throw 'format-patch failed' }
(cmd /c "git -C `"$Worktree`" rev-parse HEAD~1").Trim() | Out-File -Encoding ascii (Join-Path $repo 'patch\BASE')
(Get-Content (Join-Path $Worktree 'app\package.json') -Raw | ConvertFrom-Json).version | Out-File -Encoding ascii (Join-Path $repo 'patch\BASE_VERSION')
cmd /c "git -C `"$Yogurt`" worktree remove --force `"$Worktree`""
Write-Host "Patch refreshed onto $Onto. Review 'git diff' in $repo, then commit and push." -ForegroundColor Green
