<#
.SYNOPSIS
验证 Cloud Storage 生命周期规则是否已生效（M5/M7 验收证据）。

.DESCRIPTION
读取 bucket 的生命周期策略并检查：
1. 存在「1 天后删除」的规则；
2. 前缀只涵盖学生数据目录（uploads/、annotated/、jobs/、temp/）；
3. 未涵盖永久保存目录（exams/、papers/）。

使用 `gcloud storage`（非交互，避免 gsutil 在本机触发 re-auth 提示）。
输出可直接贴进 docs/STATUS.md 作为验收证据。

.EXAMPLE
pwsh scripts/verify_storage_lifecycle.ps1
#>

param(
    [string]$ProjectId = "officeomr-fe542"
)

$ErrorActionPreference = "Stop"
$bucket = "$ProjectId.firebasestorage.app"
$requiredPrefixes = @("uploads/", "annotated/", "jobs/", "temp/")
$forbiddenPrefixes = @("exams/", "papers/")

Write-Host "=== Storage Lifecycle Verification ==="
Write-Host "Bucket: gs://$bucket"
Write-Host ""

$bucketInfo = & gcloud storage buckets describe "gs://$bucket" --format=json 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "✗ 无法读取 bucket 信息：" -ForegroundColor Red
    Write-Host $bucketInfo
    exit 1
}

$policy = ($bucketInfo | ConvertFrom-Json).lifecycle_config | ConvertTo-Json -Depth 10
if (-not $policy) {
    Write-Host "✗ bucket 上没有任何生命周期规则（lifecycle_config 为空）" -ForegroundColor Red
    Write-Host "  请先执行: pwsh scripts/setup-storage-lifecycle.ps1"
    exit 1
}

Write-Host "--- 当前策略 ---"
Write-Host $policy
Write-Host ""

$failed = $false

foreach ($prefix in $requiredPrefixes) {
    if ($policy -match [regex]::Escape($prefix)) {
        Write-Host "✓ 包含必需前缀: $prefix"
    } else {
        Write-Host "✗ 缺少必需前缀: $prefix" -ForegroundColor Red
        $failed = $true
    }
}

foreach ($prefix in $forbiddenPrefixes) {
    if ($policy -match [regex]::Escape($prefix)) {
        Write-Host "✗ 不应包含永久保存前缀: $prefix" -ForegroundColor Red
        $failed = $true
    } else {
        Write-Host "✓ 未影响永久保存前缀: $prefix"
    }
}

if ($policy -match '"age"\s*:\s*1\b') {
    Write-Host "✓ 删除条件为 1 天（24 小时）"
} else {
    Write-Host "✗ 未找到 age=1 的删除条件" -ForegroundColor Red
    $failed = $true
}

Write-Host ""
if ($failed) {
    Write-Host "=== 验证失败：请先执行 pwsh scripts/setup-storage-lifecycle.ps1 ===" -ForegroundColor Red
    exit 1
}

Write-Host "=== 验证通过：生命周期规则已生效 ===" -ForegroundColor Green
Write-Host "（请把以上输出贴到 docs/STATUS.md 作为验收证据）"
