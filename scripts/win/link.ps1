$ErrorActionPreference = "Stop"
& python (Join-Path $PSScriptRoot "link_win.py") @args
exit $LASTEXITCODE
