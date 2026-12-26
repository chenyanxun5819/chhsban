# Storage 生命周期规则配置 - 手动指南
# 因为 gcloud/gsutil CLI 在某些环境限制下难以使用，提供 Console 配置方案

## 现状
- **计划**: 将 Storage 中的学生数据（`uploads/`、`annotated/`、`jobs/`、`temp/` 路径）从 7 天改为 24 小时保留
- **状态**: ✅ **已于 2026-11-17 套用并验证**（见下方「验证步骤」与 `docs/STATUS.md`）
- **套用方式**: `pwsh scripts/setup-storage-lifecycle.ps1`（内部用 `gcloud storage buckets update`）
- **验证方式**: `pwsh scripts/verify_storage_lifecycle.ps1`

## 方案 A：通过 Google Cloud Console（推荐，最可靠）

### 步骤

1. **打开 Google Cloud Console**
   - 访问: https://console.cloud.google.com/
   - 项目: `officeomr-fe542`

2. **导航到 Cloud Storage**
   - 左侧菜单 → Cloud Storage → 存储桶
   - 或直接搜索: "Cloud Storage"

3. **打开存储桶设置**
   - 找到: `officeomr-fe542.firebasestorage.app`
   - 点击存储桶名称进入

4. **配置生命周期规则**
   - 选择标签页: **生命周期**（Lifecycle）
   - 点击 **添加规则**（Add rule）

5. **创建第一条规则：删除 jobs/ 路径**
   - **操作类型**: 删除对象（Delete objects）
   - **条件**:
     - ✅ 对象年龄（Age）: **1 天**
     - ✅ 对象名称前缀（Object name prefix）: 输入 `jobs/`
     - ❌ 其他条件保持未选
   - 点击 **创建**

6. **创建第二条规则：删除 temp/ 路径**
   - 重复步骤 5，但改为:
     - **操作类型**: 删除对象
     - **条件**:
       - ✅ 对象年龄: **1 天**
       - ✅ 对象名称前缀: 输入 `temp/`

7. **验证**
   - 在"生命周期"标签页应该看到 2 条规则
   - 规则应显示为: "Delete objects with age >= 1 days"，前缀为 "jobs/" 和 "temp/"

## 方案 B：通过 Firebase Console

1. **打开 Firebase Console**
   - 访问: https://console.firebase.google.com/
   - 项目: `officeomr-fe542`

2. **导航到 Storage**
   - 左侧菜单 → 构建 → Storage

3. **打开"规则"标签页**
   - 选择 **规则**（Rules）

4. **更新规则**
   - 虽然 Storage Rules 和生命周期规则是分开的，但可以在此确认访问权限设置正确
   - 生命周期规则仍需通过 Google Cloud Console 配置

## 方案 C：使用 Terraform（适合 IaC）

如果后续希望代码化管理，可在 Terraform 中配置：

```hcl
# terraform/storage.tf

resource "google_storage_bucket" "officeomr" {
  name   = "officeomr-fe542.firebasestorage.app"
  project = "officeomr-fe542"

  lifecycle_rule {
    action {
      type = "Delete"
    }
    condition {
      age        = 1  # 1 天
      prefix_match = ["jobs/", "temp/"]
    }
  }

  lifecycle_rule {
    action {
      type = "Delete"
    }
    condition {
      age        = 1
      prefix_match = ["temp/"]
    }
  }
}
```

**注意**: 目前项目未使用 Terraform，这只是备选方案。

## 预期行为

配置后:
- ✅ 所有 `jobs/` 下的文件在创建后 24 小时后自动删除
- ✅ 所有 `temp/` 下的文件在创建后 24 小时后自动删除
- ✅ `papers/` 路径不受影响（永久保存试卷库）
- ⏱️ 规则在 1-2 分钟内生效
- 🔄 删除异步执行，可能需要数小时完成全部旧文件

## 验证步骤

配置后，可以通过以下方式验证:

1. **Google Cloud Console 验证**
   ```
   • 打开 Cloud Storage → 存储桶
   • 选择 officeomr-fe542.firebasestorage.app
   • 进入"生命周期"标签页
   • 应显示 2 条规则，分别针对 jobs/ 和 temp/
   ```

2. **CLI 命令验证（建议，可留档）**
   ```powershell
   # 直接验证（会检查前缀是否只涵盖学生数据目录）
   pwsh scripts/verify_storage_lifecycle.ps1

   # 或手动读取策略
   gcloud storage buckets describe gs://officeomr-fe542.firebasestorage.app --format=json
   ```
   应输出类似（字段名为 `lifecycle_config`）:
   ```json
   {
     "lifecycle_config": {
       "rule": [
         {
           "action": { "type": "Delete" },
           "condition": {
             "age": 1,
             "matchesPrefix": ["uploads/", "annotated/", "jobs/", "temp/"]
           }
         }
       ]
     }
   }
   ```
   > 注意：`gcloud storage buckets update --lifecycle-file` 的 JSON 只接受
   > `{"rule": [...]}` 形式；若用 `gsutil lifecycle set`，则需包成
   > `{"lifecycle": {"rule": [...]}}`。本机 `gsutil` 会触发交互式 re-auth，
   > 因此脚本统一使用 `gcloud storage`。
   > 另：正确 bucket 是 `officeomr-fe542.firebasestorage.app`，
   > 本项目**不存在** `officeomr-fe542.appspot.com` bucket。

3. **Cloud Console 自动监控**
   - Console 会在规则页面显示规则应用的统计信息
   - 显示已删除文件数（需要等待一段时间）

## 相关文档

- [Firebase Storage 生命周期规则](https://cloud.google.com/storage/docs/lifecycle)
- [Google Cloud Storage 管理对象生命周期](https://cloud.google.com/storage/docs/managing-lifecycles)
- [OfficeOMR PLAN.md 第 9.3 节](../PLAN.md)（成本防护和生命周期规则说明）

## 记录

- **设置日期**: 2026-11-17（实际套用与验证：2026-11-17）
- **改动**: 7 天 → 1 天（24 小时）；前缀扩为 `uploads/`、`annotated/`、`jobs/`、`temp/`
- **原因**: 符合 PLAN.md 隐私保护原则（studentDataRetentionHours=24，仅作兜底）
- **状态**: ✅ 已生效（`lifecycle_config` 回显见 `docs/STATUS.md`）
- **相关里程碑**: M7
- **相关决策**: D031
