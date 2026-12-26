# Storage 生命周期规则设置脚本 - M7
# 将 Storage 中学生数据的保留期从 7 天改为 24 小时
# 符合 PLAN.md 中的隐私保护原则

Write-Host "╔════════════════════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║   Cloud Storage 生命周期规则配置 - 24 小时自动删除    ║" -ForegroundColor Cyan
Write-Host "╚════════════════════════════════════════════════════════╝" -ForegroundColor Cyan

$PROJECT_ID = "officeomr-fe542"
$BUCKET = "$PROJECT_ID.firebasestorage.app"

Write-Host "`n📋 配置信息:" -ForegroundColor Yellow
Write-Host "   项目 ID: $PROJECT_ID"
Write-Host "   Bucket: $BUCKET"
Write-Host "   规则: uploads/、annotated/、jobs/、temp/ 目录 1 天后删除"
Write-Host "        exams/、papers/ 目录保留（试卷库永久保存）"

# ============================================================
# 1. 检查 gsutil 和 gcloud 认证
# ============================================================

Write-Host "`n🔐 第 1 步：检查认证..." -ForegroundColor Yellow

Write-Host "  ✓ 检查 gcloud CLI..." -NoNewline
$gcloudVersion = gcloud --version 2>&1 | Select-Object -First 1
if ($LASTEXITCODE -eq 0) {
    Write-Host " OK" -ForegroundColor Green
    Write-Host "    $gcloudVersion" -ForegroundColor Gray
} else {
    Write-Host " ❌ 未找到 gcloud CLI" -ForegroundColor Red
    Write-Host "    请先安装 Google Cloud SDK" -ForegroundColor Red
    exit 1
}

Write-Host "  ✓ 检查当前项目..." -NoNewline
$currentProject = gcloud config get-value project 2>&1
if ($currentProject -eq $PROJECT_ID) {
    Write-Host " OK ($currentProject)" -ForegroundColor Green
} else {
    Write-Host " 切换到 $PROJECT_ID..." -ForegroundColor Yellow
    gcloud config set project $PROJECT_ID 2>&1 | Out-Null
    if ($LASTEXITCODE -eq 0) {
        Write-Host " ✅ 已切换" -ForegroundColor Green
    } else {
        Write-Host " ❌ 切换失败" -ForegroundColor Red
        exit 1
    }
}

# ============================================================
# 2. 创建生命周期配置 JSON 文件
# ============================================================

Write-Host "`n📝 第 2 步：创建生命周期配置..." -ForegroundColor Yellow

$lifecycleConfig = @{
    rule = @(
        @{
            action = @{
                type = "Delete"
            }
            condition = @{
                age        = 1
                matchesPrefix = @("uploads/", "annotated/", "jobs/", "temp/")
            }
        }
    )
} | ConvertTo-Json -Depth 10

Write-Host "  ✓ 生成配置内容..." -NoNewline

# 写入临时文件
$tempFile = "$env:TEMP\storage_lifecycle.json"
$lifecycleConfig | Out-File -Encoding UTF8 -FilePath $tempFile

Write-Host " OK" -ForegroundColor Green
Write-Host "    配置文件: $tempFile" -ForegroundColor Gray

# 显示配置内容
Write-Host "`n  配置详情:" -ForegroundColor Gray
$lifecycleConfig | Write-Host -ForegroundColor Gray

# ============================================================
# 3. 应用生命周期规则
# ============================================================

Write-Host "`n⚙️  第 3 步：应用生命周期规则..." -ForegroundColor Yellow

Write-Host "  ✓ 更新 $BUCKET 的生命周期规则..." -NoNewline

# 使用 gcloud storage buckets update（非交互，CI/脚本友好）。
# 注意：此命令的 lifecycle 文件只接受 {"rule": [...]} 形式，
# 不接受 gsutil lifecycle set 的 {"lifecycle": {"rule": [...]}} 包装。
$output = & gcloud storage buckets update `
    --lifecycle-file=$tempFile `
    "gs://$BUCKET" 2>&1
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host " ✅" -ForegroundColor Green
    } else {
        Write-Host " ❌" -ForegroundColor Red
        Write-Host "    gsutil 输出: $output" -ForegroundColor Gray
        Write-Host "    请改用 Google Cloud Console → Cloud Storage → 生命周期 手动配置" -ForegroundColor Yellow
        exit 1
    }

# ============================================================
# 4. 验证生命周期规则
# ============================================================

Write-Host "`n✅ 第 4 步：验证生命周期规则..." -ForegroundColor Yellow

Write-Host "  ✓ 读取已应用的规则..." -NoNewline

try {
    $bucketInfo = & gcloud storage buckets describe "gs://$BUCKET" --format=json 2>&1 | ConvertFrom-Json
    $policyJson = $bucketInfo.lifecycle_config | ConvertTo-Json -Depth 10
    
    if ($policyJson -match 'matchesPrefix') {
        Write-Host " ✅" -ForegroundColor Green
        Write-Host "`n  当前生命周期配置:" -ForegroundColor Gray
        $policyJson | Write-Host -ForegroundColor Gray
    } else {
        Write-Host " ❌ 未读到生命周期规则" -ForegroundColor Red
        Write-Host "    gsutil 输出: $policyJson" -ForegroundColor Gray
        exit 1
    }
}
catch {
    Write-Host " ⚠️  (无法读取，请通过 Console 验证)" -ForegroundColor Yellow
    Write-Host "    错误: $_" -ForegroundColor Gray
}

# ============================================================
# 5. 清理临时文件
# ============================================================

Write-Host "`n🧹 第 5 步：清理临时文件..." -ForegroundColor Yellow

if (Test-Path $tempFile) {
    Remove-Item $tempFile -Force
    Write-Host "  ✓ 临时配置文件已删除" -ForegroundColor Green
}

# ============================================================
# 6. 显示总结
# ============================================================

Write-Host @"

╔════════════════════════════════════════════════════════╗
║                  配置完成总结                         ║
╚════════════════════════════════════════════════════════╝

✅ 已配置:
   • uploads/、annotated/、jobs/、temp/: 1 天后自动删除
   • exams/、papers/: 保留（试卷库永久保存）

📊 生命周期规则说明:
   • 匹配前缀 "uploads/"、"annotated/"、"jobs/"、"temp/" 的所有对象
   • 创建后 1 天（24 小时）自动删除
   • 符合 PLAN.md 9.3 / 9.4 节（studentDataRetentionHours=24，仅作兜底）
   • 对 "exams/"、"papers/" 路径无影响（永久保存试卷库）

🔍 验证方式:
   gcloud storage buckets describe gs://$BUCKET --format=json
   # 或直接执行: pwsh scripts/verify_storage_lifecycle.ps1

📝 下一步:
   1. 确保 Cloud Scheduler 配置了每小时清理任务
   2. 验证 Firestore 规则中学生数据自动删除逻辑
   3. 在 M7 教师流程中显示"数据将在 24 小时后自动删除"提示

⏰ 注意:
   • 规则在 1-2 分钟内生效
   • 现有的旧数据在创建后 24 小时后才会被删除
   • 删除操作异步执行，可能需要数小时完成

"@ -ForegroundColor Green

Write-Host "✨ Storage 生命周期配置完成！" -ForegroundColor Green
