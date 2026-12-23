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


# Extract exactly two functions from the tracked launcher. Test guards and executable
# are replaced in a separate shell, so this never enters the Windows launch path.
HARNESS = r"""
$ErrorActionPreference = 'Stop'
$errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile(
    $env:TRAVEL_PS, [ref]$null, [ref]$errors)
if ($errors) { throw $errors }
foreach ($item in $ast.EndBlock.Statements) {
    if ($item -is [System.Management.Automation.Language.FunctionDefinitionAst] -and
        $item.Name -in 'Write-TravelRecord','Invoke-TravelStage') {
        . ([scriptblock]::Create($item.Extent.Text))
    }
}
function Assert-TravelStorage { $script:guards++ }
function Assert-TravelEvidence { $script:guards++ }
function Assert-TravelCheckout { $script:guards++ }
function Start-Sleep { param($Seconds) }
$guards = 0
$Python = $env:TRAVEL_PY
$driver = 'sim.py'
$logs = (Get-Location).Path
$ExpectedCommit = 'a' * 40
$identity = 'fixture'
$sourceTree = 'source'
$priorTree = 'previous'
$middleTree = 'middle'
$outputTree = 'out'
$rscript = 'r'
$Resume = $false
$Daytime = $true
$result = Invoke-TravelStage $env:TRAVEL_STAGE
if ($result -isnot [int]) { throw 'Lost native exit code' }
Write-TravelRecord 'exit' @{exit_code=$result; guards=$guards}
exit $result
"""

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
def test_native_code_capture_and_retry_policy(tmp_path, stage, codes):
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
        },
    )
    assert result.returncode == codes[-1], result.stderr
    receipt = json.loads((tmp_path / "exit.json").read_text())
    assert receipt["exit_code"] == codes[-1]
    assert receipt["guards"] == len(codes) * 3
    assert len(list(tmp_path.glob("invocation*.json"))) == len(codes)
    for i, code in enumerate(codes):
        args = json.loads((tmp_path / f"invocation{i}.json").read_text())
        assert args[0] == f"--{stage}"
        assert ("--resume" in args) == (stage == "run" and i > 0)
        assert ("--daytime" in args) == (stage == "run")
        assert ("--report" in args) == (stage == "recheck")
        assert (
            json.loads((tmp_path / f"{stage}-{i + 1}.json").read_text())["exit_code"]
            == code
        )
