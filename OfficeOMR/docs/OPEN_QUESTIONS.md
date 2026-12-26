# OPEN QUESTIONS

- Q1（M5 验收阻塞）— ✅ 已解决（2026-11-17，D029）：
  - `recognize_sheet` 已改为以 `allowedUsers/{email}`（`active` + `orgId`）为准，`users/{uid}` 仅作回退。
  - 教师 token 现在可正常调用；本机以真实 ID Token 跑 `verify_m5_e2e.ps1` 已通过逐位一致验收。

- Q2（Storage 生命周期验收证据）— ✅ 已解决（2026-11-17，D031）：
  - 正确 bucket 是 `officeomr-fe542.firebasestorage.app`（不存在 `.appspot.com` bucket）。
  - 规则已套用并验证：`age = 1`、前缀 `uploads/`、`annotated/`、`jobs/`、`temp/`。
  - 证据可由 `pwsh scripts/verify_storage_lifecycle.ps1` 随时重现（见 STATUS.md 回显）。

- Q3（CI/CD Cloud Functions 部署）— ✅ **Callable 部署证据已核对**（2026-11-30 更新）：
  - 全部服务清单由 `gcloud run services list --region=us-central1 --project=officeomr-fe542` 取得；相关三项 revision：
    ```
    SERVICE                 REVISION                        DEPLOYED
    downloadexamsheetpdf    downloadexamsheetpdf-00023-dog  2026-11-26 07:31:19 UTC
    recognizeexamsheet      recognizeexamsheet-00023-luq    2026-11-26 07:31:19 UTC
    recognize-sheet         recognize-sheet-00011-zon       2026-11-19 03:15:28 UTC
    ```
  - `downloadexamsheetpdf-00023` 晚于 11-25 的 D044（`86fb3b7`）与 D045（`cbbf095`），包含题数限制与未使用栏不印表头。
  - `recognizeexamsheet-00023` 晚于 D044，包含从 Firestore 读取 `questionCount` 并传入识别的修改。
  - `recognize-sheet-00011` 是旧独立 HTTP 服务，部署于 11-19，不包含 D044/D045；网页当前识别流程使用 `recognizeexamsheet`，不能拿旧服务 revision 判断 callable 状态。
  - 对应 GitHub Actions run `45775623263` 成功，完成部署步骤；run 中 `Deploy functions and rules` 成功于 2026-11-26 07:31:36 UTC。
  - 最新 run `46358358740` 在 2026-11-30 成功执行 Python 3.11 pytest 与 Functions/rules 部署；此次函数源码未变，因此 Cloud Run 最新 revision 仍为 00023。

- Q4（M9 范围变更与 `.github/copilot-instructions.md` 修改）— ⏳ **待 Wes 确认修改内容**（2026-11-25 更新）：
  
  **建议修改清单**（贴出 diff）：
  ```diff
  .github/copilot-instructions.md
  
  --- a/.github/copilot-instructions.md
  +++ b/.github/copilot-instructions.md
  @@ -1,6 +1,8 @@
   # Copilot 工作规则 —— OfficeOMR 项目
   
  -  - 先读 `docs/PLAN.md` 与 `docs/PLAN_PHASE2.md`（第二阶段）。一次只做一个里程碑；完成后更新 `docs/STATUS.md` 并停止。
  +  - 当前阶段：先读 `docs/PLAN_PHASE2.md`（第二阶段，优先）和 `docs/PLAN.md`（第一阶段参考）。一次只做一个里程碑；完成后更新 `docs/STATUS.md` 并停止。
     - 若不确定，先写入 `docs/OPEN_QUESTIONS.md`，不要自行决定；任何偏离计划的修改都必须记录在 `docs/DECISIONS.md`。
  +  - 文件与脚本放置规则见根目录 `.instructions.md`。
  
  ## 部署
  -  - 部署方式：git push 后由 CI/CD 自动部署，不需要询问部署方式，也不要手动执行部署指令。
  -  - 触发分支：`master`、`main`（见 `.github/workflows/deploy.yml`）
  +  - 部署方式：git push 到 `master` 后由 CI/CD 自动部署，不需要询问部署方式，也不要手动执行部署指令。
  +  - 触发分支：`master`（见 `.github/workflows/deploy.yml`；`main` 分支已停用）
     - 前端：静态文件，无 build 步骤，部署到 Firebase Hosting（`officeomr-fe542.web.app`）
  -  - 后端：Cloud Function `recognize_sheet` 及 M10+ 新增函数（Python 3.11，gen2，`us-central1`，project `officeomr-fe542`）
  +  - 后端：Cloud Functions（Python 3.11，gen2，`us-central1`，project `officeomr-fe542`）
  +    - M5–M8 callable：`recognize_sheet` 入口调用相关 callable（callables_m5.py 等）
  +    - M6–M7 callable：`downloadExamSheetPdf()`、`recognizeExamSheet()` 等独立 callable
  +    - M10+ 新增 callable：`createExamBatch()`、`updateBatchStatus()` 等（新函数）
     - `scripts/deploy.ps1` 只是手动部署 functions 的备用脚本；CI 验证成功前可用 `scripts/deploy_all_functions.ps1` 做手动备用。
  ```
  
  **差异说明**：
  1. **阶段优先级**：从「并列 PLAN.md 和 PLAN_PHASE2.md」改为「以 PLAN_PHASE2.md 为主，PLAN.md 为参考」
  2. **触发分支**：确认仅 `master`，明确 `main` 已停用（与 `deploy.yml` 实际内容一致）
  3. **后端 callable 细节**：补充说明 M6–M7 callable 的部署路径与 M10+ 新增函数
  
  **待 Wes 确认**：修改后的内容是否可接受？确认后将更新到仓库。

- Q5（Python runtime 相容性测试 — D018）— ⏳ **待 Wes 决定**（M9 受控项目）：
  - 第一阶段目前 Cloud Function 使用 Python 3.11（D018 决定），本机开发为 3.13.2。
  - 已在 `.github/workflows/deploy.yml` 加入部署前 Python 3.11 `core/tests` 与 `sheetgen/tests` 步骤；实际 CI 结果写入 STATUS.md。
  - 首次 run `46357747470` 因测试环境缺少 `pdfplumber` 而失败，后续部署步骤全部跳过。
  - 第二次 run `46357936147` 为 199 通过、1 失败、1 跳过；唯一失败是 PDF 大小比例代理断言，已改为直接检查表头字符数。
  - 第三次 run `46358358740` 为 **200 通过、1 跳过、6 个子测试通过**；测试成功后 Hosting、Functions 与 rules 部署均继续执行并成功。
  - 仍待 Wes 决定：长期只验证 Cloud Functions 的 3.11，或保留 3.11 CI 加 3.13 本机双版本。

- Q6（layout.json qrcode 鍵）— ✅ **按计划书关闭**（2026-11-25）：
  - 计划书（PLAN_PHASE2.md §4 M9 第 6 项）未明确要求 `qrcode` 鍵。
  - 实际 QR 码从整页图像解码，不依赖 layout.json 的坐标。
  - 决议：不补 `qrcode` 鍵，该项解决。

- Q7（Sharp MX-M564N 扫描参数文档化）— ⏳ **待 Wes 提供**（来源：PLAN.md §12.3 E1，M9 受控验证）：
  - 第一阶段计划（PLAN.md §12.3 E1）要求记录扫描设定指南，但尚未实行真实扫描。
  - M9 小验证时（第 5 项），需依据 Sharp 实机的真实测试结果补充 `docs/SCAN_GUIDE.md`。
  - 该项为 M9 合格门槛之一（需通过真实样本验证后补完）。

