# Offline bootstrap. Only runs the exact commit bundled with this handoff.
[CmdletBinding()]
param(
    [string]$Python,
    [string]$Rscript,
    [string]$Workspace,
    [string]$Output,
    [switch]$PlanOnly
)
$ErrorActionPreference = 'Stop'
if (-not $PlanOnly -and [Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) {
    throw 'Production phase 1 requires native Windows.'
}
$meta = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'release.json') -Raw | ConvertFrom-Json
$bundle = Join-Path $PSScriptRoot 'source.bundle'
if ($meta.branch -ne 'codex/first-use-v2-design' -or $meta.commit -notmatch '^[a-f0-9]{40}$' -or
    (Get-FileHash -LiteralPath $bundle -Algorithm SHA256).Hash -ne $meta.bundle_sha256) {
    throw 'Unexpected source bundle. Do not use this copy.'
}
if (-not $Workspace) { $Workspace = Join-Path $PSScriptRoot 'v21' }
$Workspace = [IO.Path]::GetFullPath($Workspace)
if (-not (Test-Path -LiteralPath $Workspace)) {
    & git clone -q --branch $meta.branch --single-branch -- $bundle $Workspace
    if ($LASTEXITCODE -ne 0) { throw 'Offline clone failed. Preserve the partial checkout.' }
}
if (-not (Test-Path -LiteralPath (Join-Path $Workspace '.git'))) {
    throw 'Destination already exists outside a separate v2.1 checkout.'
}
$head = & git -C $Workspace rev-parse --verify HEAD
if ($LASTEXITCODE -ne 0 -or $head -ne $meta.commit) {
    throw 'Existing checkout differs from the handoff commit. Use a new workspace.'
}
$changes = @(& git -C $Workspace status --porcelain=v1 --untracked-files=all)
if ($LASTEXITCODE -ne 0 -or $changes.Count -gt 0) {
    throw 'Checkout has local changes. Preserve it and use a fresh destination.'
}
Write-Host "Verified v2.1 commit $head"
$start = Join-Path $Workspace 'handoff/prospective-first-use-v2.1/start.ps1'
& $start -Python $Python -Rscript $Rscript -Output $Output -PlanOnly:$PlanOnly
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
