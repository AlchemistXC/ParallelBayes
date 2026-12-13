# Use -CudaRecovery for the 105/123 stop. Windows PowerShell 5.1. -PlanOnly prints the new inventory on either host.
# To pause after a task, create PAUSE in the new output directory.
# Keep the original 90 tasks, the boundary report and any partial ZIP intact.
[CmdletBinding()]
param(
    [string]$Python,
    [string]$Rscript = 'D:\Tools\R-4.6.1\bin\Rscript.exe',
    [string]$Original = 'D:\PB21\v21\output\first-use-v21-stage1',
    [string]$Boundary = 'D:\PB21\stage1-boundary-review',
    [string]$Output = 'D:\PB21\stage1-grid1',
    [switch]$CudaRecovery,
    [switch]$PlanOnly
)
$ErrorActionPreference = 'Stop'
$nativeWindows = [Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).ProviderPath
$driver = 'scripts/first_use_v21/grid_continue.py'
$transport = 'scripts/first_use_v21/grid_return.py'
if ($CudaRecovery) {
    $driver = 'scripts/first_use_v21/cuda_resume.py'
    if (-not $PSBoundParameters.ContainsKey('Original')) { $Original = 'D:\PB21\stage1-grid1' }
    if (-not $PSBoundParameters.ContainsKey('Boundary')) { $Boundary = 'D:\PB21\stage1-grid1-stop-review' }
    if (-not $PSBoundParameters.ContainsKey('Output')) { $Output = 'D:\PB21\stage1-cuda1' }
}


function Resolve-GridExecutable {
    param([string]$Path, [string]$Option)
    if (-not [IO.Path]::IsPathRooted($Path) -or
        ($nativeWindows -and $Path -notmatch '^[a-zA-Z]:[\\/]') -or
        -not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw "Pass an absolute path to an existing executable with -$Option."
    }
    return (Resolve-Path -LiteralPath $Path).ProviderPath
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
    foreach ($path in @($Original, $Boundary, $Output)) {
        if ($path -notmatch '^[a-zA-Z]:[\\/]' -or (Test-Path -LiteralPath $path -PathType Leaf)) {
            throw 'Use absolute local directory paths for -Original, -Boundary and -Output.'
        }
    }
    if (-not (Test-Path -LiteralPath $Original -PathType Container) -or
        -not (Test-Path -LiteralPath $Boundary -PathType Container)) {
        throw 'Both the paused source and boundary review must already exist.'
    }
    $Output = [IO.Path]::GetFullPath($Output).TrimEnd('\')
    if ($Output.Length -le 2) { throw 'Use a dedicated output directory.' }
    $archive = "$Output-private.zip"
    if (Test-Path -LiteralPath "$archive.partial") {
        throw "Preserve the interrupted archive for review: $archive.partial"
    }
    if ((Test-Path -LiteralPath $archive) -and
        (-not (Test-Path -LiteralPath $archive -PathType Leaf) -or
         -not (Test-Path -LiteralPath (Join-Path $Output 'SHA256.json') -PathType Leaf))) {
        throw 'An existing archive requires its sealed output directory. Preserve both for review.'
    }
    $Rscript = Resolve-GridExecutable $Rscript 'Rscript'
}
if (-not $Python) {
    if ($nativeWindows) {
        $Python = 'D:\workspace\ParallelBayes\.venv-win-torch\Scripts\python.exe'
    } else {
        $Python = (Get-Command python3 -CommandType Application | Select-Object -First 1).Source
    }
}
$Python = Resolve-GridExecutable $Python 'Python'

$variables = @('PYTHONNOUSERSITE', 'OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS',
               'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS', 'BLIS_NUM_THREADS')
if (-not $PlanOnly) { $variables += 'R_LIBS_USER' }
$previous = @{}
Push-Location -LiteralPath $root
try {
    foreach ($key in $variables) {
        $previous[$key] = [Environment]::GetEnvironmentVariable($key, 'Process')
        $value = if ($key -eq 'R_LIBS_USER') { 'D:/Tools/R-library-4.6' } else { '1' }
        [Environment]::SetEnvironmentVariable($key, $value, 'Process')
    }
    if ($PlanOnly) {
        & $Python -B $driver --plan
        $result = $LASTEXITCODE
    } else {
        $branch = & git branch --show-current
        if ($LASTEXITCODE -ne 0 -or $branch -cne 'codex/first-use-v21-windows') {
            throw 'Use the codex/first-use-v21-windows branch.'
        }
        $commit = & git rev-parse --verify HEAD
        $base = 'b93860977f7ada72cb7ab0460e83c50fa971505f'
        if ($CudaRecovery) { $base = 'd029c384b3d13f29b89542de9c4c4e018ce4fe25' }
        if ($LASTEXITCODE -ne 0 -or $commit -eq $base) { throw 'Expected a continuation commit.' }
        & git merge-base --is-ancestor $base HEAD
        if ($LASTEXITCODE -ne 0) { throw 'The checkout must include the paused Windows commit.' }
        $null = & git ls-files --error-unmatch -- handoff/prospective-first-use-v2.1/continue-grid.ps1 $driver $transport
        if ($LASTEXITCODE -ne 0) { throw 'The launcher, controller and return tool must be tracked.' }
        $changes = @(& git status --porcelain=v1 --untracked-files=all)
        if ($LASTEXITCODE -ne 0 -or $changes.Count -gt 0) {
            throw 'Use a clean checkout. Preserve any local edits.'
        }
        Write-Host "Branch $branch at $commit"
        Write-Host "Python $Python"
        Write-Host "Rscript $Rscript with R_LIBS_USER=$env:R_LIBS_USER"
        Write-Host "To pause after a task, create $Output\PAUSE in a second console."
        & $Python -B $driver --run --original $Original --boundary $Boundary --output $Output --rscript $Rscript
        $result = $LASTEXITCODE
        if ($result -eq 0) {
            if (Test-Path -LiteralPath $archive) {
                & $Python -B $transport $archive --check-root $Output
            } else {
                & $Python -B $transport $archive --root $Output
            }
            $result = $LASTEXITCODE
            if ($result -eq 0) { Write-Host "Verified private archive $archive. Stopped for review." }
        }
    }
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
if ($result -ne 0) { exit $result }
