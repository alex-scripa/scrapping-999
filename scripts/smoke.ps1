$ErrorActionPreference = 'Stop'
& D:/Miniconda3/python.exe -B "$PSScriptRoot/smoke.py" @args
exit $LASTEXITCODE
