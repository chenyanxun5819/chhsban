Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $root

Write-Host "[OfficeOMR] Deploying all function entry points..." -ForegroundColor Cyan

$deployRecognize = Join-Path $PSScriptRoot 'deploy.ps1'
$deployM7 = Join-Path $PSScriptRoot 'DEPLOY_M7_FUNCTIONS.ps1'

if (-not (Test-Path $deployRecognize)) {
    throw "Missing script: $deployRecognize"
}

if (-not (Test-Path $deployM7)) {
    throw "Missing script: $deployM7"
}

& $deployRecognize
if ($LASTEXITCODE -ne 0) { throw "recognize_sheet deploy failed" }

& $deployM7
if ($LASTEXITCODE -ne 0) { throw "M7 functions deploy failed" }

Write-Host "[OfficeOMR] Completed: recognize_sheet + M7 callables deployed." -ForegroundColor Green
