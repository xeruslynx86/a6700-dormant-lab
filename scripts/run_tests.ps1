$ErrorActionPreference = "Stop"
$LabRoot = Split-Path -Parent $PSScriptRoot
$ParentRoot = Split-Path -Parent $LabRoot
Set-Location $LabRoot

$Python = Join-Path $LabRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    $Python = Join-Path $ParentRoot ".venv\Scripts\python.exe"
}

$LabSrc = Join-Path $LabRoot "src"
$ParentSrc = Join-Path $ParentRoot "src"
if (Test-Path $ParentSrc) {
    $env:PYTHONPATH = "$LabSrc;$ParentSrc"
} else {
    $env:PYTHONPATH = "$LabSrc"
}

& $Python -m pytest -q
