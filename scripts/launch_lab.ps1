$ErrorActionPreference = "Stop"
$LabRoot = Split-Path -Parent $PSScriptRoot
$ParentRoot = Split-Path -Parent $LabRoot
Set-Location $LabRoot

$Python = Join-Path $LabRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    $ParentPython = Join-Path $ParentRoot ".venv\Scripts\python.exe"
    if (Test-Path $ParentPython) {
        $Python = $ParentPython
    } else {
        python -m venv (Join-Path $LabRoot ".venv")
        $Python = Join-Path $LabRoot ".venv\Scripts\python.exe"
        & $Python -m pip install -q -e .
    }
}

$LabSrc = Join-Path $LabRoot "src"
$ParentSrc = Join-Path $ParentRoot "src"
if (Test-Path $ParentSrc) {
    $env:PYTHONPATH = "$LabSrc;$ParentSrc"
} else {
    $env:PYTHONPATH = "$LabSrc"
}

$env:PYTHONUNBUFFERED = "1"
& $Python -u -m dormant_lab.gui
