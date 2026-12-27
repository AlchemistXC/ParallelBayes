# Native Windows PowerShell 5.1+ / PowerShell 7. Scripts and evidence are immutable.
[CmdletBinding()]
param(
    [string]$ExpectedCommit,
    [string]$Python = 'D:\workspace\ParallelBayes\.venv-win-torch\Scripts\python.exe',
    [switch]$PlanOnly,
    [switch]$StorageOnly,
    [switch]$Resume,
    [switch]$RecheckOnly,
    [switch]$Detached,
    [switch]$Daytime,
    [switch]$Utf8Recovery,
    [Parameter(DontShow)][string]$ChildId
)
$ErrorActionPreference = 'Stop'
# Native failure codes are checked explicitly. Do not let caller preferences mask code 75.
$PSNativeCommandUseErrorActionPreference = $false
$native = [Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT
$baseDir = 'D:\PB21'
$sourceTree = "$baseDir\stage1-cuda1"
$priorTree = "$baseDir\phase2-priority26"
$middleTree = "$baseDir\phase2-middle16"
$oldTravelTree = "$baseDir\phase2-travel"
$stopReviewTree = "$baseDir\phase2-travel-stop-review"
$outputTree = $oldTravelTree
$rscript = 'D:\Tools\R-4.6.1\bin\Rscript.exe'
$driver = 'scripts/first_use_v21/travel.py'
$identity = 'prospective-first-use-v2.1/phase2-travel'
if ($Utf8Recovery) {
    if ($Daytime) { throw 'The UTF-8 recovery queue requires the original all-day schedule.' }
    $outputTree = "$baseDir\phase2-travel-utf8"
    $identity += '-utf8'
}
$logRoot = "$outputTree-logs"

function Assert-TravelStorage([bool]$Continuing, [bool]$ReadOnly) {
    $disk = Get-PSDrive -Name D -PSProvider FileSystem
    $volume = [IO.DriveInfo]::new('D')
    if ($null -eq $disk.Free -or $volume.DriveType -ne 'Fixed' -or $disk.Root -ne 'D:\') {
        throw 'Expected a readable local D: disk.'
    }
    $free = [math]::Min([int64]$disk.Free, [int64]$volume.AvailableFreeSpace)
    $required = if ($ReadOnly) { 0 } elseif ($Continuing) { 700GB } else { 1028GB }
    if ($free -le 0 -or $free -lt $required) {
        throw "STOP. D: free bytes $free. Required $required. Preserve all files."
    }
    Write-Host ("D: free {0:F2} GiB. Storage check passed." -f ($free / 1GB))
}

function Assert-TravelDirectory([string]$Path) {
    $item = Get-Item -LiteralPath $Path -Force
    if (-not $item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "Expected an ordinary directory: $Path"
    }
}

function Assert-TravelEvidence {
    $pins = @{
        "$sourceTree\SHA256.json" = '3fb0a2eb3801ca615e2a9cf50c736995fc9439788870b8757ae8cc9bc767ee5b'
        "$priorTree\SHA256.json" = '0da0aa275a3f34f69ba8a54703eec5396de2bc94e961a39f0371f9cffc087539'
        "$middleTree\SHA256.json" = '8f159405e12005f96e4d616a27c4bd10a42ad84fe6b32b22a51ce5ee20633c81'
        "$middleTree\identity.json" = '7543c138c19cb360c9b4996bfaa89d8866dd8509c4dd3d2e9a4c18d6961ef8fe'
    }
    $trees = @($baseDir, $sourceTree, $priorTree, $middleTree, $outputTree)
    if ($Utf8Recovery) {
        $trees += @($oldTravelTree, "$baseDir\phase2-travel-logs", $stopReviewTree)
        $pins["$stopReviewTree\STOP-zh.md"] = '987803e686642a290d8ade5b414b438d4a6cc9fb267c68660321216d60f0c50a'
    }
    foreach ($tree in $trees) {
        if ($tree -ne $outputTree -or (Test-Path -LiteralPath $tree)) { Assert-TravelDirectory $tree }
        if (Test-Path -LiteralPath "$tree\PAUSE") { throw "PAUSE in $tree. No further work." }
    }
    foreach ($file in $pins.Keys) {
        if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $pins[$file]) {
            throw "Prior identity or evidence changed: $file"
        }
    }
    # The controller verifies the actual trees, environment, CPU/CUDA and R before dispatch.
    $previous = (Get-Content -LiteralPath "$middleTree\identity.json" -Raw -Encoding UTF8 | ConvertFrom-Json).preflight
    if ($previous.executable -ne $Python -or $previous.rscript -ne $rscript -or
        -not (Test-Path -LiteralPath $rscript -PathType Leaf)) {
        throw 'Use the original Python and R installations from the sealed middle16 campaign.'
    }
}

function Assert-TravelCheckout {
    $origin = & git remote get-url origin
    if ($LASTEXITCODE -ne 0 -or $origin -cne 'https://github.com/AlchemistXC/ParallelBayes.git') {
        throw 'Unexpected origin URL.'
    }
    $branch = & git branch --show-current
    if ($LASTEXITCODE -ne 0 -or $branch -cne 'codex/first-use-v21-windows') { throw 'Wrong branch.' }
    $head = & git rev-parse --verify HEAD
    if ($LASTEXITCODE -ne 0 -or $head -cne $ExpectedCommit) { throw 'Unexpected HEAD.' }
    & git merge-base --is-ancestor f8ba82b231613186cbe23e6f95d188be999a95b3 HEAD
    if ($LASTEXITCODE -ne 0) { throw 'Missing middle16 ancestor.' }
    if ($Utf8Recovery) {
        & git merge-base --is-ancestor df3973519a434520c0ecb0738bb5218777920d12 HEAD
        if ($LASTEXITCODE -ne 0) { throw 'Missing original travel commit.' }
    }
    $null = & git ls-files --error-unmatch -- $driver handoff/prospective-first-use-v2.1/travel.ps1
    if ($LASTEXITCODE -ne 0) { throw 'Untracked launch code.' }
    $changes = @(& git status --porcelain=v1 --untracked-files=all)
    if ($LASTEXITCODE -ne 0 -or $changes.Count) { throw 'Use the clean, pinned checkout.' }
}

function Write-TravelRecord([string]$Name, [hashtable]$Fields) {
    $Fields['at'] = [DateTimeOffset]::Now.ToString('o')
    $Fields['pid'] = $PID
    $Fields['commit'] = $ExpectedCommit
    $Fields['identity'] = $identity
    $record = Join-Path $logs "$Name.json"
    $bytes = [Text.Encoding]::UTF8.GetBytes(($Fields | ConvertTo-Json -Depth 5))
    $stream = [IO.File]::Open("$record.tmp", 'CreateNew', 'Write', 'None')
    try {
        $stream.Write($bytes, 0, $bytes.Length)
        $stream.Flush($true)
    } finally { $stream.Dispose() }
    [IO.File]::Move("$record.tmp", $record)
}

function Invoke-TravelStage([string]$Stage) {
    # Only a controller-certified transient exit allows a retry. Unknown exits always stop.
    for ($attempt = 1; $attempt -le 3; $attempt++) {
        $continuing = $Resume -or $attempt -gt 1
        Assert-TravelStorage $continuing ($Stage -eq 'recheck')
        Assert-TravelCheckout
        Assert-TravelEvidence
        $arguments = @('--source', $sourceTree, '--previous', $priorTree, '--middle', $middleTree,
                       '--output', $outputTree, '--rscript', $rscript)
        if ($Utf8Recovery) { $arguments += '--utf8-recovery' }
        if ($Stage -eq 'recheck') { $arguments += @('--report', "$outputTree-recheck.json") }
        else {
            if ($continuing) { $arguments += '--resume' }
            if ($Daytime) { $arguments += '--daytime' }
        }
        Write-Host "Starting $Stage attempt $attempt."
        & $Python -B -u $driver "--$Stage" @arguments | Out-Host
        $code = $LASTEXITCODE
        if ($null -eq $code) { throw "Missing $Stage exit code." }
        Write-TravelRecord "$Stage-$attempt" @{stage=$Stage; attempt=$attempt; exit_code=$code}
        if ($code -ne 75 -or $attempt -eq 3) { return $code }
        Write-Host 'Transient interruption. Preserving evidence and rechecking all guards before retry.'
        Start-Sleep -Seconds (30 * $attempt)
    }
}

if (($PlanOnly -and ($StorageOnly -or $Resume -or $RecheckOnly -or $Detached -or $ChildId)) -or
    ($StorageOnly -and ($RecheckOnly -or $Detached -or $ChildId)) -or
    ($RecheckOnly -and $Resume) -or ($ChildId -and ($Detached -or $ChildId -cnotmatch '^[a-f0-9]{32}$'))) {
    throw 'Invalid combination of launch modes.'
}
if ($native) {
    Assert-TravelStorage $Resume $RecheckOnly
} elseif (-not $PlanOnly) {
    throw 'Only -PlanOnly may run outside native Windows 11 x64.'
}
if ($StorageOnly) { return }
if (-not [IO.Path]::IsPathRooted($Python) -or -not (Test-Path -LiteralPath $Python -PathType Leaf)) {
    throw 'Supply the absolute path to a working Python executable.'
}
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).ProviderPath
if ($PlanOnly) {
    $planArgs = @('--plan')
    if ($Utf8Recovery) { $planArgs += '--utf8-recovery' }
    & $Python -B (Join-Path $root $driver) @planArgs
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    return
}
if ($ExpectedCommit -cnotmatch '^[0-9a-f]{40}$' -or $root -ne "$baseDir\v21-travel") {
    throw 'Use D:\PB21\v21-travel and -ExpectedCommit with the complete handoff SHA.'
}
if (-not [Environment]::Is64BitProcess -or $env:PROCESSOR_ARCHITECTURE -ne 'AMD64') {
    throw 'Use native x64 PowerShell.'
}
$os = Get-CimInstance -ClassName Win32_OperatingSystem
if ($os.ProductType -ne 1 -or [int]$os.BuildNumber -lt 22000) { throw 'Expected Windows 11.' }

Push-Location -LiteralPath $root
try {
    Assert-TravelDirectory $root
    Assert-TravelCheckout
    Assert-TravelEvidence
    if ($Resume -or $RecheckOnly) {
        Assert-TravelDirectory $outputTree
    } else {
        foreach ($path in @($outputTree, "$outputTree-private", "$outputTree-recheck.json", "$outputTree-private.zip",
                            "$outputTree-private.zip.partial")) {
            if (Test-Path -LiteralPath $path) { throw "Preserve existing $path. Verify before explicit -Resume." }
        }
    }
    if (-not (Test-Path -LiteralPath $logRoot)) { $null = [IO.Directory]::CreateDirectory($logRoot) }
    Assert-TravelDirectory $logRoot
    if ($ChildId) {
        $logs = Join-Path $logRoot $ChildId
        Assert-TravelDirectory $logs
    } else {
        $session = [guid]::NewGuid().ToString('N')
        $logs = Join-Path $logRoot $session
        $null = New-Item -Path $logs -ItemType Directory
        Write-Host "Session directory: $logs"
        Write-TravelRecord 'launch' @{resume=[bool]$Resume; recheck_only=[bool]$RecheckOnly; daytime=[bool]$Daytime; detached=[bool]$Detached}
    }
    if ($Detached) {
        $shell = if ($PSVersionTable.PSEdition -eq 'Core') { 'pwsh.exe' } else { 'powershell.exe' }
        $opts = @('-NoLogo', '-NoProfile', '-NonInteractive', '-File', $PSCommandPath,
                  '-ExpectedCommit', $ExpectedCommit, '-ChildId', $session)
        if ($Resume) { $opts += '-Resume' }
        if ($Utf8Recovery) { $opts += '-Utf8Recovery' }
        if ($Daytime) { $opts += '-Daytime' }
        if ($RecheckOnly) { $opts += '-RecheckOnly' }
        $process = Start-Process -FilePath (Join-Path $PSHOME $shell) -ArgumentList $opts -WorkingDirectory $root -PassThru -WindowStyle Hidden -RedirectStandardOutput "$logs\stdout.log" -RedirectStandardError "$logs\stderr.log"
        Write-TravelRecord 'child' @{child_pid=$process.Id}
        Write-Host "Supervisor started, PID $($process.Id). Verify exit.json, never infer completion from this launch."
        return
    }
    $saved = @{}
    $awake = $false
    $result = 1
    $action = 'setup'
    $problem = $null
    try {
        Write-TravelRecord 'start' @{resume=[bool]$Resume; recheck_only=[bool]$RecheckOnly; daytime=[bool]$Daytime}
        foreach ($key in @('PYTHONNOUSERSITE','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS',
                           'MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS','R_LIBS_USER')) {
            $saved[$key] = [Environment]::GetEnvironmentVariable($key,'Process')
            $value = if ($key -eq 'R_LIBS_USER') { 'D:/Tools/R-library-4.6' } else { '1' }
            [Environment]::SetEnvironmentVariable($key,$value,'Process')
        }
        # Request system availability for this thread only. Leave display, lock and OS policy alone.
        if (-not ('PB21.TravelPower' -as [type])) {
            Add-Type -Namespace PB21 -Name TravelPower -MemberDefinition '
                [System.Runtime.InteropServices.DllImport("kernel32.dll")]
                public static extern uint SetThreadExecutionState(uint flags);'
        }
        $awake = [PB21.TravelPower]::SetThreadExecutionState(2147483649) -ne 0
        if (-not $awake) { throw 'Could not request temporary system availability.' }
        if (-not $RecheckOnly) {
            $action = 'run'
            $outcome = Invoke-TravelStage $action
            if ($outcome -isnot [int]) { throw 'Missing or invalid run result.' }
            $result = $outcome
        }
        if ($RecheckOnly -or $result -eq 0) {
            $action = 'recheck'
            $result = 1
            $outcome = Invoke-TravelStage $action
            if ($outcome -isnot [int]) { throw 'Missing or invalid replay result.' }
            $result = $outcome
        }
    } catch {
        $result = 1
        $problem = $_.Exception.Message
        [Console]::Error.WriteLine($problem)
    } finally {
        if ($awake) { $null = [PB21.TravelPower]::SetThreadExecutionState(2147483648) }
        foreach ($key in $saved.Keys) {
            [Environment]::SetEnvironmentVariable($key,$saved[$key],'Process')
        }
        Write-TravelRecord 'exit' @{stage=$action; exit_code=$result; error=$problem}
    }
    exit $result
} finally { Pop-Location }
