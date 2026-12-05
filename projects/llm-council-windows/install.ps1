param(
    [switch]$ApproveHermesInstall
)
$ErrorActionPreference = 'Stop'
if (-not $ApproveHermesInstall) {
    throw 'No files were changed. Review the target paths, then rerun with -ApproveHermesInstall to authorize changes under %USERPROFILE%\.hermes.'
}
$Source = $PSScriptRoot
$HermesRoot = Join-Path $env:USERPROFILE '.hermes'
$Target = Join-Path $HermesRoot 'council-pro'
$SkillDir = Join-Path $HermesRoot 'skills\council-pro'
$Stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$BackupRoot = Join-Path $HermesRoot "backups\council-pro-$Stamp"

Write-Host 'Approved Hermes installation. Target paths:' -ForegroundColor Cyan
Write-Host "  Project: $Target"
Write-Host "  Skill:   $(Join-Path $SkillDir 'SKILL.md')"
if ((Test-Path $Target) -or (Test-Path $SkillDir)) {
    New-Item -ItemType Directory -Force -Path $BackupRoot | Out-Null
    if (Test-Path $Target) { Copy-Item -LiteralPath $Target -Destination (Join-Path $BackupRoot 'project') -Recurse -Force }
    if (Test-Path $SkillDir) { Copy-Item -LiteralPath $SkillDir -Destination (Join-Path $BackupRoot 'skill') -Recurse -Force }
    Write-Host "Backup created: $BackupRoot" -ForegroundColor Yellow
}
New-Item -ItemType Directory -Force -Path $Target | Out-Null
New-Item -ItemType Directory -Force -Path $SkillDir | Out-Null
Get-ChildItem -LiteralPath $Source -Force | Where-Object {
    $_.Name -notin @('.env', '.venv', 'data', '__pycache__') -and $_.Name -ne 'install.ps1'
} | ForEach-Object {
    Copy-Item -LiteralPath $_.FullName -Destination $Target -Recurse -Force
}
if (-not (Test-Path (Join-Path $Target '.env'))) {
    Copy-Item (Join-Path $Source '.env.example') (Join-Path $Target '.env')
    Write-Host 'Created .env template. Confirm model aliases before running.' -ForegroundColor Yellow
} else {
    Write-Host 'Existing .env preserved.' -ForegroundColor Green
}
Copy-Item (Join-Path $Source 'SKILL.md') (Join-Path $SkillDir 'SKILL.md') -Force
$Python = Get-Command py -ErrorAction SilentlyContinue
if (-not $Python) { throw 'Python launcher (py) not found. Install Python 3.11+ and rerun.' }
Push-Location $Target
try {
    if (-not (Test-Path '.venv\Scripts\python.exe')) { py -3 -m venv .venv }
    & '.\.venv\Scripts\python.exe' -m pip install --upgrade pip
    & '.\.venv\Scripts\python.exe' -m pip install -r requirements.txt
    & '.\.venv\Scripts\python.exe' council.py --dry-run
} finally { Pop-Location }
Write-Host "Installed project: $Target" -ForegroundColor Green
Write-Host "Installed Hermes skill: $SkillDir\SKILL.md" -ForegroundColor Green
Write-Host 'Next: edit .env, then run council.py --check.' -ForegroundColor Cyan
