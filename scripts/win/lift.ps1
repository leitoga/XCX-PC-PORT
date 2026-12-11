$ErrorActionPreference = "Stop"
$ROOT = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$VPY = Join-Path $ROOT ".venv\Scripts\python.exe"
if (-not (Test-Path $VPY)) { $VPY = "python" }
& $VPY (Join-Path $PSScriptRoot "lift_win.py") @args
exit $LASTEXITCODE
