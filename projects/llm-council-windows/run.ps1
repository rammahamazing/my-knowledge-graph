param(
    [ValidateSet('auto','single','chain','parallel','review')][string]$Mode = 'auto',
    [int]$Budget = 0,
    [int]$MaxOutput = 1000,
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$Task
)
$ErrorActionPreference = 'Stop'
$Python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $Python)) { throw 'Virtual environment missing. Run install.ps1 first.' }
if (-not $Task -or ($Task -join ' ').Trim().Length -eq 0) { throw 'Pass task text after the options.' }
& $Python (Join-Path $PSScriptRoot 'council.py') --mode $Mode --budget $Budget --max-output $MaxOutput ($Task -join ' ')
exit $LASTEXITCODE
