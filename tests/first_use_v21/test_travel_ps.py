"""Exercise the actual PowerShell retry loop with a disposable non-sampler process."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
LAUNCHER = ROOT / "handoff/prospective-first-use-v2.1/travel.ps1"
LOCAL = ROOT / "output/pwsh-test/pwsh"
PWSH = shutil.which("pwsh") or (str(LOCAL) if LOCAL.is_file() else None)
with_pwsh = pytest.mark.skipif(
    PWSH is None, reason="No PowerShell 7 for portable launcher tests"
)


def test_launcher_invariants():
    src = LAUNCHER.read_text(encoding="ascii")
    assert "1028GB" in src and "700GB" in src
    assert src.index("Assert-TravelStorage $Resume") < src.index("Push-Location")
    assert "$head -cne $ExpectedCommit" in src
    assert "Get-FileHash" in src
    assert "SetThreadExecutionState(2147483648)" in src
    assert "Write-TravelRecord 'exit'" in src
    assert "if ($Daytime) { $opts += '-Daytime' }" in src
    assert "if ($Utf8Recovery) { $opts += '-Utf8Recovery' }" in src
    assert "987803e686642a290d8ade5b414b438d4a6cc9fb267c68660321216d60f0c50a" in src
    assert "df3973519a434520c0ecb0738bb5218777920d12" in src
    for forbidden in (
        "Invoke-Expression",
        "Remove-Item",
        "git pull",
        "Set-ExecutionPolicy",
    ):
        assert forbidden not in src


@with_pwsh
@pytest.mark.skipif(sys.platform == "win32", reason="Non-Windows refusal path")
def test_no_windows_dispatch_outside_windows():
    check = subprocess.run(
        [PWSH, "-NoProfile", "-NonInteractive", "-File", str(LAUNCHER), "-Detached"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert check.returncode and "Only -PlanOnly" in check.stderr


# Execute only the launcher's path setup and function definitions. No native dispatch.
SETUP = r"""
$ErrorActionPreference = 'Stop'
$Utf8Recovery = $env:TRAVEL_RECOVERY -eq '1'
$Daytime = -not $Utf8Recovery
$errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile(
    $env:TRAVEL_PS, [ref]$null, [ref]$errors)
if ($errors) { throw $errors }
$setup = $true
foreach ($item in $ast.EndBlock.Statements) {
    if ($item -is [System.Management.Automation.Language.FunctionDefinitionAst]) {
        $setup = $false
    } elseif (-not $setup) { break }
    . ([scriptblock]::Create($item.Extent.Text))
}
"""

HARNESS = (
    SETUP
    + r"""
function Assert-TravelStorage { $script:guards++ }
function Assert-TravelEvidence { $script:guards++ }
function Assert-TravelCheckout { $script:guards++ }
function Start-Sleep { param($Seconds) }
$guards = 0
$Python = $env:TRAVEL_PY
$driver = 'sim.py'
$logs = (Get-Location).Path
$ExpectedCommit = 'a' * 40
$rscript = 'r'
$Resume = $false
$result = Invoke-TravelStage $env:TRAVEL_STAGE
if ($result -isnot [int]) { throw 'Lost native exit code' }
Write-TravelRecord 'exit' @{exit_code=$result; guards=$guards; log_root=$logRoot}
exit $result
"""
)

DUMMY = """
import json, os, sys
from pathlib import Path
seq = json.loads(os.environ["TRAVEL_SEQUENCE"])
i = len(list(Path.cwd().glob("invocation*.json")))
with Path(f"invocation{i}.json").open("x") as fp:
    json.dump(sys.argv[1:], fp)
print("non-sampler standard output")
sys.exit(seq[i])
"""


@with_pwsh
@pytest.mark.parametrize("recovery", [False, True])
@pytest.mark.parametrize(
    "stage,codes",
    [
        ("run", [0]),
        ("run", [3]),
        ("run", [1]),
        ("run", [75, 0]),
        ("run", [75, 75, 75]),
        ("recheck", [75, 0]),
    ],
)
def test_native_code_capture_and_retry_policy(tmp_path, stage, codes, recovery):
    (tmp_path / "sim.py").write_text(DUMMY, encoding="ascii")
    result = subprocess.run(
        [PWSH, "-NoProfile", "-NonInteractive", "-Command", HARNESS],
        cwd=tmp_path,
        check=False,
        capture_output=True,
        text=True,
        env={
            **os.environ,
            "TRAVEL_PS": str(LAUNCHER),
            "TRAVEL_PY": sys.executable,
            "TRAVEL_SEQUENCE": json.dumps(codes),
            "TRAVEL_STAGE": stage,
            "TRAVEL_RECOVERY": str(int(recovery)),
        },
    )
    assert result.returncode == codes[-1], result.stderr
    receipt = json.loads((tmp_path / "exit.json").read_text())
    assert receipt["exit_code"] == codes[-1]
    tree = "phase2-travel-utf8" if recovery else "phase2-travel"
    output = rf"D:\PB21\{tree}"
    assert receipt["identity"] == f"prospective-first-use-v2.1/{tree}"
    assert receipt["log_root"] == f"{output}-logs"
    assert receipt["guards"] == len(codes) * 3
    assert len(list(tmp_path.glob("invocation*.json"))) == len(codes)
    for i, code in enumerate(codes):
        args = json.loads((tmp_path / f"invocation{i}.json").read_text())
        assert args[0] == f"--{stage}"
        assert ("--resume" in args) == (stage == "run" and i > 0)
        assert ("--utf8-recovery" in args) == recovery
        assert args[args.index("--output") + 1] == output
        assert ("--daytime" in args) == (stage == "run" and not recovery)
        assert ("--report" in args) == (stage == "recheck")
        if stage == "recheck":
            assert args[args.index("--report") + 1] == f"{output}-recheck.json"
        assert (
            json.loads((tmp_path / f"{stage}-{i + 1}.json").read_text())["exit_code"]
            == code
        )


@with_pwsh
@pytest.mark.skipif(sys.platform == "win32", reason="Portable plan skips disk guard")
def test_recovery_plan_and_schedule(tmp_path):
    launcher = tmp_path / LAUNCHER.relative_to(ROOT)
    launcher.parent.mkdir(parents=True)
    shutil.copyfile(LAUNCHER, launcher)
    driver = tmp_path / "scripts/first_use_v21/travel.py"
    driver.parent.mkdir(parents=True)
    driver.write_text("import sys, json; print(json.dumps(sys.argv[1:]))")
    cmd = [
        PWSH,
        "-NoProfile",
        "-NonInteractive",
        "-File",
        str(launcher),
        "-PlanOnly",
        "-Python",
        sys.executable,
    ]
    for extra, expected in [
        ([], ["--plan"]),
        (["-Utf8Recovery"], ["--plan", "--utf8-recovery"]),
    ]:
        assert json.loads(subprocess.check_output(cmd + extra)) == expected
    check = subprocess.run(
        cmd + ["-Utf8Recovery", "-Daytime"], capture_output=True, check=False
    )
    assert check.returncode and b"all-day schedule" in check.stderr


@with_pwsh
@pytest.mark.parametrize(
    "marker", ["phase2-travel", "phase2-travel-logs", "phase2-travel-utf8", ""]
)
def test_recovery_pause_and_report_pin(marker):
    guards = (
        SETUP
        + r"""
function Assert-TravelDirectory { param($Path) }
function Test-Path {
    param($LiteralPath)
    return ($LiteralPath -eq "$baseDir\$env:TRAVEL_MARKER\PAUSE")
}
function Get-FileHash {
    param($LiteralPath, $Algorithm)
    if ($LiteralPath -eq "$stopReviewTree\STOP-zh.md") { return @{Hash='0' * 64} }
    return @{Hash=$pins[$LiteralPath]}
}
try { Assert-TravelEvidence } catch { Write-Output $_.Exception.Message; exit 0 }
throw 'Failure to block recovery'
"""
    )
    message = subprocess.check_output(
        [PWSH, "-NoProfile", "-NonInteractive", "-Command", guards],
        text=True,
        env={
            **os.environ,
            "TRAVEL_PS": str(LAUNCHER),
            "TRAVEL_RECOVERY": "1",
            "TRAVEL_MARKER": marker,
        },
    )
    if marker:
        assert rf"PAUSE in D:\PB21\{marker}." in message
    else:
        assert "evidence changed" in message
        assert r"D:\PB21\phase2-travel-stop-review\STOP-zh.md" in message


@with_pwsh
def test_detached_recovery_child_arguments():
    detached = (
        SETUP
        + r"""
$Detached = $Resume = $true
$session = 'b' * 32
$ExpectedCommit = 'c' * 40
function Start-Process {
    param($FilePath, $ArgumentList)
    ConvertTo-Json -InputObject $ArgumentList
    exit 0
}
$block = $ast.Find({
    param($node)
    $node -is [System.Management.Automation.Language.IfStatementAst] -and
        $node.Clauses[0].Item1.Extent.Text -eq '$Detached'
}, $true)
. ([scriptblock]::Create($block.Extent.Text))
throw 'No child launch'
"""
    )
    args = json.loads(
        subprocess.check_output(
            [PWSH, "-NoProfile", "-NonInteractive", "-Command", detached],
            env={**os.environ, "TRAVEL_PS": str(LAUNCHER), "TRAVEL_RECOVERY": "1"},
        )
    )
    assert "-Resume" in args and "-Utf8Recovery" in args
    assert "-Daytime" not in args and "-Detached" not in args
    assert args[args.index("-ChildId") + 1] == "b" * 32
    assert args[args.index("-ExpectedCommit") + 1] == "c" * 40
