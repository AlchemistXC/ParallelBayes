# Run this script in PowerShell. -PlanOnly prints the inventory without sampling.
# For a cooperative stop, open a second console and create an empty file named
# PAUSE in the output directory. Wait for the current task to finish. Remove
# only the PAUSE marker, then repeat the same launch command to resume.
[CmdletBinding()]
param(
    [string]$Python,
    [string]$Rscript,
    [string]$Output,
    [switch]$PlanOnly
)
$ErrorActionPreference = 'Stop'
$nativeWindows = [Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).ProviderPath

function Resolve-PhaseOneExecutable {
    param([string]$ExplicitPath, [string[]]$Candidates, [string]$CommandName, [string]$Option)
    if ($ExplicitPath) {
        if (-not [IO.Path]::IsPathRooted($ExplicitPath) -or
            ($nativeWindows -and $ExplicitPath -notmatch '^[a-zA-Z]:[\\/]') -or
            -not (Test-Path -LiteralPath $ExplicitPath -PathType Leaf)) {
            throw "Pass an absolute path to an existing executable with -$Option."
        }
        return (Resolve-Path -LiteralPath $ExplicitPath).ProviderPath
    }
    foreach ($candidate in $Candidates) {
        if ($candidate -and (Test-Path -LiteralPath $candidate -PathType Leaf)) {
            return (Resolve-Path -LiteralPath $candidate).ProviderPath
        }
    }
    $found = Get-Command -Name $CommandName -CommandType Application -ErrorAction SilentlyContinue |
        Where-Object { $_.Source -notmatch '[\\/]WindowsApps[\\/]' } | Select-Object -First 1
    if ($found) { return $found.Source }
    throw "Cannot find $CommandName. Specify -$Option with its absolute path."
}

if (-not $PlanOnly) {
    if (-not $nativeWindows -or -not [Environment]::Is64BitProcess -or
        $env:PROCESSOR_ARCHITECTURE -ne 'AMD64') {
        throw 'Use 64-bit PowerShell on native x64 Windows 11.'
    }
    $os = Get-CimInstance -ClassName Win32_OperatingSystem
    if ($os.ProductType -ne 1 -or [int]$os.BuildNumber -lt 22000) {
        throw 'The Windows 11 workstation is required.'
    }
    if (-not $Output) { $Output = Join-Path $root 'output/first-use-v21-stage1' }
    if ($Output -notmatch '^[a-zA-Z]:[\\/]' -or (Test-Path -LiteralPath $Output -PathType Leaf)) {
        throw 'Use an absolute local directory path for -Output.'
    }
    $Output = [IO.Path]::GetFullPath($Output)
    $Rscript = Resolve-PhaseOneExecutable $Rscript @(
        'D:\Tools\R-4.6.1\bin\Rscript.exe'
        'C:\Program Files\R\R-4.6.1\bin\Rscript.exe'
    ) 'Rscript.exe' 'Rscript'
}
if ($nativeWindows) {
    $candidates = @((Join-Path $root '.venv-win-torch/Scripts/python.exe'))
    if ($env:VIRTUAL_ENV) { $candidates += Join-Path $env:VIRTUAL_ENV 'Scripts/python.exe' }
    $candidates += 'D:\workspace\ParallelBayes\.venv-win-torch\Scripts\python.exe'
    $Python = Resolve-PhaseOneExecutable $Python $candidates 'python.exe' 'Python'
} else {
    $Python = Resolve-PhaseOneExecutable $Python @((Join-Path $root '.venv/bin/python')) 'python3' 'Python'
}

$variables = @('PYTHONNOUSERSITE', 'OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS',
               'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS', 'BLIS_NUM_THREADS')
$previous = @{}
Push-Location -LiteralPath $root
try {
    foreach ($key in $variables) {
        $previous[$key] = [Environment]::GetEnvironmentVariable($key, 'Process')
        [Environment]::SetEnvironmentVariable($key, '1', 'Process')
    }
    if ($PlanOnly) {
        & $Python -B scripts/first_use_v21/phase1.py --plan
    } else {
        $branch = & git branch --show-current
        if ($LASTEXITCODE -ne 0 -or $branch -notlike 'codex/?*') {
            throw 'Use a named codex/ development branch for v2.1.'
        }
        $commit = & git rev-parse --verify HEAD
        if ($LASTEXITCODE -ne 0) { throw 'Cannot resolve the v2.1 Git commit.' }
        $null = & git ls-files --error-unmatch -- handoff/prospective-first-use-v2.1/start.ps1 scripts/first_use_v21/phase1.py
        if ($LASTEXITCODE -ne 0) { throw 'The launcher and phase-one driver must be tracked.' }
        $changes = @(& git status --porcelain=v1 --untracked-files=all)
        if ($LASTEXITCODE -ne 0 -or $changes.Count -gt 0) {
            throw 'Use a clean v2.1 checkout. Preserve any local edits in their original checkout.'
        }
        & $Python -B -c "import sys; sys.exit(0 if sys.platform == 'win32' and sys.maxsize > 2**32 else 1)"
        if ($LASTEXITCODE -ne 0) { throw 'Native 64-bit Windows Python is required.' }
        Write-Host "Branch $branch at $commit"
        Write-Host "Python $Python"
        Write-Host "Rscript $Rscript"
        Write-Host "Output $Output"
        Write-Host "To pause after a task, create a PAUSE file in that directory from a second console."
        & $Python -B scripts/first_use_v21/phase1.py --run --rscript $Rscript --output $Output
    }
    $phaseExit = $LASTEXITCODE
} finally {
    foreach ($key in $previous.Keys) {
        if ($null -eq $previous[$key]) {
            Remove-Item -LiteralPath "Env:$key" -ErrorAction SilentlyContinue
        } else {
            [Environment]::SetEnvironmentVariable($key, $previous[$key], 'Process')
        }
    }
    Pop-Location
}
if ($phaseExit -ne 0) { exit $phaseExit }
