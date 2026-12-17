# Native Windows PowerShell 5.1 or newer. Only the 16 W8/W16 qualifications.
[CmdletBinding()]
param(
    [string]$Python = 'D:\workspace\ParallelBayes\.venv-win-torch\Scripts\python.exe',
    [string]$Rscript = 'D:\Tools\R-4.6.1\bin\Rscript.exe',
    [string]$Source = 'D:\PB21\stage1-cuda1',
    [string]$Previous = 'D:\PB21\phase2-priority26',
    [string]$Output = 'D:\PB21\phase2-middle16',
    [switch]$PlanOnly,
    [switch]$StorageOnly
)
$ErrorActionPreference = 'Stop'
$native = [Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT
if ($native) {
    $disk = Get-PSDrive -Name D -PSProvider FileSystem
    if ($null -eq $disk.Free -or $disk.Free -lt 1028GB) {
        throw "STOP. D: needs at least 1028 GiB free. Reported bytes: $($disk.Free)"
    }
    Write-Host ("D: free {0:F2} GiB, minimum 1028 GiB. PASS" -f ($disk.Free / 1GB))
} elseif (-not $PlanOnly -or $StorageOnly) {
    throw 'Actual storage check and execution require native Windows 11 x64.'
}
if ($StorageOnly) { return }
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).ProviderPath
$driver = 'scripts/first_use_v21/middle.py'
if (-not [IO.Path]::IsPathRooted($Python) -or -not (Test-Path -LiteralPath $Python -PathType Leaf)) {
    throw 'Use the absolute path to the original Python with -Python.'
}
if (-not $PlanOnly) {
    if (-not [Environment]::Is64BitProcess -or $env:PROCESSOR_ARCHITECTURE -ne 'AMD64') {
        throw 'Only native x64 Windows PowerShell is supported.'
    }
    $os = Get-CimInstance -ClassName Win32_OperatingSystem
    if ($os.ProductType -ne 1 -or [int]$os.BuildNumber -lt 22000) { throw 'Expected Windows 11.' }
    if ($Previous -notmatch '^D:[\\/]' -or $Output -notmatch '^D:[\\/]' -or $Source -notmatch '^D:[\\/]' -or
        -not (Test-Path -LiteralPath $Previous -PathType Container) -or
        -not (Test-Path -LiteralPath $Source -PathType Container) -or
        -not [IO.Path]::IsPathRooted($Rscript) -or -not (Test-Path -LiteralPath $Rscript -PathType Leaf)) {
        throw 'Supply trusted absolute paths to the original Rscript and local D: evidence directories.'
    }
    $Output = [IO.Path]::GetFullPath($Output).TrimEnd('\')
    if ($Output.Length -le 2) { throw 'Use a dedicated output directory.' }
}
$savedEnvironment = @{}
Push-Location -LiteralPath $root
try {
    foreach ($key in @('PYTHONNOUSERSITE','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS',
                       'MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS','R_LIBS_USER')) {
        $savedEnvironment[$key] = [Environment]::GetEnvironmentVariable($key,'Process')
        $value = if ($key -eq 'R_LIBS_USER') { 'D:/Tools/R-library-4.6' } else { '1' }
        [Environment]::SetEnvironmentVariable($key,$value,'Process')
    }
    if ($PlanOnly) {
        & $Python -B $driver --plan
    } else {
        $branch = & git branch --show-current
        if ($LASTEXITCODE -ne 0 -or $branch -cne 'codex/first-use-v21-windows') { throw 'Wrong branch.' }
        $base = '7d13b7bb0c297284b1ad4da3482b7faf1f584626'
        $head = & git rev-parse --verify HEAD
        if ($LASTEXITCODE -ne 0 -or $head -eq $base) { throw 'Missing phase-two commit.' }
        & git merge-base --is-ancestor $base HEAD
        if ($LASTEXITCODE -ne 0) { throw 'Missing pinned priority26 ancestor.' }
        $null = & git ls-files --error-unmatch -- $driver handoff/prospective-first-use-v2.1/middle16.ps1
        if ($LASTEXITCODE -ne 0) { throw 'Untracked launcher or controller.' }
        $changes = @(& git status --porcelain=v1 --untracked-files=all)
        if ($LASTEXITCODE -ne 0 -or $changes.Count -gt 0) { throw 'A clean checkout is required.' }
        Write-Host "Executing $head, 16 tasks only. To pause, create $Output\PAUSE."
        $paths = @('--source', $Source, '--previous', $Previous, '--output', $Output, '--rscript', $Rscript)
        & $Python -B $driver --run @paths
        if ($LASTEXITCODE -eq 0) {
            Write-Host "Read-only NumPy and R replay. No further sampling."
            & $Python -B $driver --recheck @paths --report "${Output}-recheck.json"
        }
    }
    $statusCode = $LASTEXITCODE
} finally {
    foreach ($key in $savedEnvironment.Keys) {
        if ($null -eq $savedEnvironment[$key]) {
            Remove-Item -LiteralPath "Env:$key" -ErrorAction SilentlyContinue
        } else {
            [Environment]::SetEnvironmentVariable($key,$savedEnvironment[$key],'Process')
        }
    }
    Pop-Location
}
if ($statusCode -ne 0) { exit $statusCode }
