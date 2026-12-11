$ErrorActionPreference = "Stop"
& python (Join-Path $PSScriptRoot "compile_win.py") @args
exit $LASTEXITCODE
