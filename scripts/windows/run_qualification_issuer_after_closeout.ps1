param(
    [Parameter(Mandatory)][string]$Root,
    [Parameter(Mandatory)][string]$Commit,
    [Parameter(Mandatory)][string]$Record,
    [Parameter(Mandatory)][string]$Python,
    [Parameter(Mandatory)][string]$HostLock
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONUTF8 = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'

$Evidence = Join-Path $Root 'output'
$Checkout = Join-Path $Record 'source'
$Delivery = Join-Path $Record 'delivery'
$Command = Join-Path $Record 'command.json'
$Outcome = Join-Path $Record 'exit.json'
$WaitRecord = Join-Path $Record 'predecessors.json'
$Started = Get-Date -Format o
$ExitCode = 1
$Details = $null

function Write-NewJson([string]$Path, $RecordValue) {
    $json = ConvertTo-Json -InputObject $RecordValue -Depth 12
    $stream = [IO.File]::Open($Path, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write)
    try {
        $data = [Text.UTF8Encoding]::new($false).GetBytes($json + "`n")
        $stream.Write($data, 0, $data.Length)
    } finally {
        $stream.Dispose()
    }
}

function Wait-RegisteredController([string]$Name) {
    $receipt = Get-Content -LiteralPath (Join-Path $Evidence $Name) -Raw | ConvertFrom-Json
    $process = Get-Process -Id $receipt.pid -ErrorAction SilentlyContinue
    if (!$process) {
        return @{name=$Name; pid=$receipt.pid; state='absent_when_observed'; observed=(Get-Date -Format o)}
    }
    $null = $process.Handle
    $native = Get-CimInstance Win32_Process -Filter "ProcessId=$($receipt.pid)"
    $created = [datetimeoffset]$receipt.creation_time
    $delta = [math]::Abs(($process.StartTime.ToUniversalTime() - $created.UtcDateTime).TotalMilliseconds)
    if (!$native -or $delta -gt 10 -or $native.CommandLine -cne $receipt.native_command_line) {
        throw "Unknown ownership of active predecessor $Name"
    }
    $observed = Get-Date -Format o
    $marker = Join-Path $Record ($Name.Replace('-launch-01.json', '-wait.json'))
    Write-NewJson $marker @{name=$Name; pid=$receipt.pid; state='matching_handle_opened';
                           creation_time=$receipt.creation_time; observed=$observed}
    $process.WaitForExit()
    return @{name=$Name; pid=$receipt.pid; state='confirmed_then_waited'; creation_time=$receipt.creation_time;
             observed=$observed; ended_observation=(Get-Date -Format o)}
}

function CheckedGit([string]$WorkingTree, [string[]]$GitArgs) {
    $message = & git -C $WorkingTree @GitArgs 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw "Git command failed: $($GitArgs[0]) $($message -join ' ')"
    }
    return $message
}

if ((Test-Path -LiteralPath $Outcome) -or (Test-Path -LiteralPath $Command) -or
    (Test-Path -LiteralPath $WaitRecord) -or (Test-Path -LiteralPath $Checkout) -or
    (Test-Path -LiteralPath $Delivery)) {
    throw 'Existing issuer evidence requires a fresh attempt directory'
}

try {
    $predecessors = @('qualification-bounded-return-launch-01.json',
                      'qualification-r-readback-launch-01.json', 'qualification-closeout-launch-01.json')
    $waits = foreach ($name in $predecessors) { Wait-RegisteredController $name }
    Write-NewJson $WaitRecord @($waits)
    foreach ($name in 'qualification-closeout-exit-01.json', 'qualification-r-readback-exit-01.json') {
        $exit = Get-Content -LiteralPath (Join-Path $Evidence $name) -Raw | ConvertFrom-Json
        if ($exit.exit_code -ne 0) { throw "Predecessor did not close successfully: $name" }
    }

    CheckedGit $Root @('worktree','add','--detach',$Checkout,$Commit) | Out-Null
    $head = CheckedGit $Checkout @('rev-parse','HEAD')
    if ($head.Trim() -cne $Commit -or (CheckedGit $Checkout @('status','--porcelain'))) {
        throw 'Issuer source is not the registered clean checkout'
    }
    New-Item -ItemType Directory -Path $Delivery | Out-Null
    $receiptPath = Join-Path $Delivery 'windows_qualification.json'
    $arguments = @('-B','scripts/prospective_plan/issue_windows_qualification.py','--evidence-output',$Evidence,
                   '--host-lock',$HostLock,'--output',$receiptPath)
    Set-Location -LiteralPath $Checkout
    Write-NewJson $Command @{exe=$Python; argv=$arguments; cwd=$Checkout; commit=$Commit; started=(Get-Date -Format o)}
    & $Python @arguments 1> (Join-Path $Record 'issuer.stdout') 2> (Join-Path $Record 'issuer.stderr')
    $InvokedExit = $LASTEXITCODE
    if ($InvokedExit -ne 0) {
        $ExitCode = $InvokedExit
        throw "Issuer returned $InvokedExit. Preserve issuer stdout and stderr."
    }
    $receipt = Get-Content -LiteralPath $receiptPath -Raw | ConvertFrom-Json
    if ($receipt.status -cne 'passed' -or $receipt.formal_held_out_calls -ne 0 -or $receipt.accounted -ne 880) {
        throw 'Unexpected qualification receipt fields'
    }

    $bundlePath = Join-Path $Delivery 'qualification-issuer-source.bundle'
    $base = (Get-Content -LiteralPath (Join-Path $Evidence 'qualification-bounded-return-launch-01.json') -Raw |
             ConvertFrom-Json).source_commit
    CheckedGit $Checkout @('bundle','create',$bundlePath,'HEAD',"^$base") | Out-Null
    CheckedGit $Checkout @('bundle','verify',$bundlePath) | Set-Content -LiteralPath (Join-Path $Delivery 'source-bundle-verify.txt') -Encoding utf8
    if ((CheckedGit $Checkout @('bundle','list-heads',$bundlePath)).Trim() -cne "$Commit HEAD") {
        throw 'Unexpected source bundle head'
    }
    $assets = foreach ($file in Get-ChildItem -LiteralPath $Delivery -File) {
        @{file=$file.Name; bytes=$file.Length; sha256=(Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()}
    }
    Write-NewJson (Join-Path $Delivery 'DELIVERY-SHA256.json') @{
        identity='prospective-first-use-v1'; issuer_commit=$Commit; source_bundle_prerequisite=$base;
        ledger_sha256=$receipt.ledger_sha256; assets=@($assets); formal_held_out_calls=0; new_sampler_calls=0;
        mac_replay_verified=$false
    }
    $ExitCode = 0
} catch {
    $Details = $_.ToString()
    Write-Output $Details
} finally {
    Write-NewJson $Outcome @{exit_code=$ExitCode; error=$Details; started=$Started; finished=(Get-Date -Format o);
                             source_commit=$Commit; formal_held_out_calls=0; new_sampler_calls=0}
}
exit $ExitCode
