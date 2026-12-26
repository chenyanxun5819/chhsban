# OfficeOMR 第一階段交接文檔（PHASE1_HANDOVER）

> 生成日期：2026-11-18
> 目標：按 PLAN.md 與實際 git log 進行盤點，整理 M0–M7 + Step A，並更新 STATUS.md 的錯誤日期。
> 規則：不確定的事項一律寫「不確定」；不推測；只記錄能由 repo / git log / code 證明的事實。

## 1. 里程碑對照表

| 里程碑 | PLAN.md 原定內容 | 實際完成內容 | 完成日期（以 git log 為準） | 驗收狀態 |
|---|---|---|---|---|
| M0 | 建立基礎目錄、README、依賴、環境設定、測試入口、規範文件 | 已完成：repo 架構、README、pyproject、.gitignore、docs/*、基本測試 | 2026-11-03 14:45 UTC+8 | ✅ 通過 |
| M1 | 生成答案紙 PDF + layout.json + preview.png | 已完成：sheetgen 版型、模板 T100/T060、JSON 序列化、PDF/PNG 輸出、樣本輸出 | 2026-11-03 15:30 UTC+8 | ✅ 通過 |
| M2 | 識別核心：detect / warp / score / decide / pipeline 等 8 模組 | 已完成：8 個核心模組、CLI、14/14 測試通過 | 2026-11-04 10:15 UTC+8 | ✅ 通過 |
| M3 | 合成測試與評估框架，支援多 DPI / PDF 多頁 | 已完成：合成樣本生成、評估、DPI 適應、PDF 讀取 | 2026-11-04（實際提交紀錄為 2026-11-04 以後的 M3 工作日誌） | ✅ 通過 |
| M4 | 30 張真實掃描樣本驗證 | 未做；`eval/real/` 目前为空，無真實樣本 | 不確定 | ❌ 未完成 |
| M5 | 本地 + 雲端最小版識別，部署 Function、認證與 Storage | 已完成：recognize_sheet、Firestore/Storage rules、web 端點、Step A E2E 驗證 | 2026-11-17（修正/驗證提交） | ✅ 通過（Step A） |
| M6 | 管理系統：組織、教師、系統設定、用量統計 | 已完成：`admin.html` / `admin.js`，組織管理、教師 CRUD、設定編輯、用量看板 | 2026-11-11 14:34:33 +0800（git log） | ✅ 通過 |
| M7 | 教師端流程：建卷→下載專屬卷→輸入答案→上傳識別→查結果 | 已實作 M7 教師 workflow、QR、answer key、Storage lifecycle，並完成 Step A 驗收 | 2026-11-12 起，Step A 於 2026-11-17 完成 | ⚠️ 部分通過 |
| Step A | M5/M7 前置驗收：Python tests + rules tests + E2E | 已完成：M7 tests、Firestore Emulator tests、M5 E2E 未授權與本地一致性檢查 | 2026-11-17 | ✅ 通過 |
| M8 | 總結 / 交接 | 目前定義為「盤點、決策、問題與下一步交接」；尚未形成獨立正式里程碑文件 | 不確定 | 🟡 目前為交接文檔 |

### 1.1 與 PLAN.md 不一致之處
- M4：PLAN.md 要求至少 30 張真實掃描樣本，實際上目前未做，且 `eval/real/` 为空。
- M5/M7 修正事項被記錄到 `docs/DECISIONS.md`：
  - D029：`recognize_sheet` 授權來源改為 `allowedUsers/{email}`
  - D030：補回 `LayoutConfig.from_dict()`
  - D031：Storage lifecycle 正式生效
  - D032：部署腳本設定 `STORAGE_BUCKET`
- M6/M7 的教師端流程、中間資料模型與 QR 分流，是對原 PLAN 更早落地的實作；這些變更已在決策文件中記錄。
- `STATUS.md` 內存在未同步的日期與過於樂觀的未來日期，與 git log 實際提交日期不一致。

### 1.2 M8 目前的定義
- 依 repo 內文件看，M8 目前定義為「階段總結 + 交接」而不是單一功能里程碑。
- 目前它的實際內容是：回顧里程碑、整理決策、列出待確認事項、匯總資料模型與部署狀態、記錄已知問題。
- 也就是：M8 目前更像「交接 / 總結文檔」而非新增功能開發階段。

## 2. 決策清單（整理 DECISIONS.md）

### 2.1 目前發現的重複/不一致
- `DECISIONS.md` 中 `D028` 出現重複。
- `D023` 在檔案中缺失，實際上在內容中有「D023: 识别端解码延后到 M7」的記錄，但未形成獨立 clean numbering。
- 需要將原始重複條目合併，保留一個有效編號；其餘列為重複或修正紀錄。

### 2.2 新舊編號對照（已整理）
| 舊編號（原始） | 新編號（修正建議） | 說明 |
|---|---|---|
| D001 | D001 | 無變更 |
| D002 | D002 | 無變更 |
| D003 | D003 | 無變更 |
| D004 | D004 | 無變更 |
| D005 | D005 | 無變更 |
| D006 | D006 | 無變更 |
| D007 | D007 | 無變更 |
| D008 | D008 | 無變更 |
| D009 | D009 | 無變更 |
| D010 | D010 | 無變更 |
| D011 | D011 | 無變更 |
| D012 | D012 | 無變更 |
| D013 | D013 | 無變更 |
| D014 | D014 | 無變更 |
| D015 | D015 | 無變更 |
| D016 | D016 | 無變更 |
| D017 | D017 | 無變更 |
| D018 | D018 | 無變更 |
| D019 | D019 | 無變更 |
| D020 | D020 | 無變更 |
| D021 | D021 | 無變更 |
| D022 | D022 | 無變更 |
| 既有 D023（缺失/分散） | D023 | 應補一個完整條目 |
| D028（首個） | D028 | 保留實際有效條目 |
| D028（重複第 2 次） | D028-dup | 合併後不保留為正式編號 |
| D029 | D029 | 無變更 |
| D030 | D030 | 無變更 |
| D031 | D031 | 無變更 |
| D032 | D032 | 無變更 |

### 2.3 重要決策摘要
- D029：`recognize_sheet` 改用 `allowedUsers/{email}` 授權。
- D030：補回 `LayoutConfig.from_dict()`，修正 layout 反序列化問題。
- D031：Storage lifecycle 正式套用，僅限學生資料前綴。
- D032：部署腳本明確設定 `STORAGE_BUCKET`，避免寫入錯 bucket。
- D024–D025：教師端按試卷條列化，進一步導入 QR 歸屬校驗。

## 3. 待確認事項（OPEN_QUESTIONS.md 全文）

### 3.1 全文
- Q1（M5 驗收阻塞）— ✅ 已解決（2026-11-17，D029）
  - `recognize_sheet` 已改為以 `allowedUsers/{email}`（`active` + `orgId`）為準，`users/{uid}` 僅作回退。
  - 教師 token 可正常呼叫；本機以真實 ID Token 跑 `verify_m5_e2e.ps1` 已通過逐位一致驗收。

- Q2（Storage lifecycle 驗收證據）— ✅ 已解決（2026-11-17，D031）
  - 正確 bucket 是 `officeomr-fe542.firebasestorage.app`（不存在 `.appspot.com` bucket）。
  - 規則已套用並驗證：`age = 1`、前綴 `uploads/`、`annotated/`、`jobs/`、`temp/`。
  - 證據可由 `pwsh scripts/verify_storage_lifecycle.ps1` 重現。

- Q3（CI/CD 未部署 Cloud Functions）— ⏳ 需要 Wes 處理（2026-11-17 發現）
  - 現象：2026-11-17 共 6 次 push 到 master，但 Cloud Run 上沒有新 revision；`recognize-sheet` 仍停在舊容器；其他 M7 函數也停在手動部署結果。
  - 高可能原因：GitHub Action secret `FIREBASE_SERVICE_ACCOUNT` 是已撤銷的服務帳號金鑰。
  - 需要重新更新 secret，確認 `Deploy OfficeOMR (Firebase)` 成功，或手動執行 `pwsh scripts/deploy.ps1`。

### 3.2 已解決 / 未解決
- 已解決：Q1、Q2
- 未解決：Q3

## 4. M4 真實樣本驗證

### 4.1 目前狀態
- 真實掃描樣本數量：0 張
- `eval/real/` 目录目前为 empty
- 因此 M4 真實樣本驗證：未做

### 4.2 可確認項目
- `single / blank / multi / ambiguous` 數量：不確定
- 最低填充率分布：不確定
- 當前 `t_mark / t_blank / t_other`：已知值在 config 中為 `t_mark=0.30`, `t_blank=0.15`, `t_other=0.25`，但這是暫定設定，不是 30 張真實樣本校正結果

### 4.3 結論
- 目前不能宣稱 M4 已完成；依照 PLAN.md，M4 按要求需用 30 張真實掃描樣本驗證，現在未做。

## 5. 資料模型

### 5.1 Firestore 集合
| 集合 | 欄位（摘要） | 型別 | 範例 |
|---|---|---|---|
| `exams` | `examId`, `uid`, `orgId`, `name`, `subject`, `questionCount`, `optionCount`, `templateId`, `status`, `answerKey`, `createdAt` | string / number / array / timestamp | exam doc |
| `examResults` | `examId`, `studentId`, `answers[]`, `summary`, `quality`, `status`, `expiresAt` | object / array / map / timestamp | result doc |
| `allowedUsers` | `email`, `orgId`, `role`, `active`, `uid`, `dailyQuotaOverride`, `createdAt` | string / boolean / number / timestamp | allowed user doc |
| `orgs` | `name`, `code`, `active`, `studentId`, `optionCount`, `allowedTemplates`, `defaultTemplate` | string / boolean / object | org doc |
| `settings/global` | `defaultDailySheetsPerUser`, `studentDataRetentionHours`, `maxExamPerTeacher`, `maxFileMB`, `maxPagesPerUpload` | number | global settings doc |
| `usage` | `uid`, `date`, `sheets`, `lastUpdated` | string / number / timestamp | usage record |
| `jobs` | `uid`, `orgId`, `templateId`, `status`, `result`, `answerKey`, `pages`, `expiresAt` | string / number / object / timestamp | job record |

### 5.2 去識別化範例文件

`settings/global` 範例：
```json
{
  "defaultDailySheetsPerUser": 100,
  "studentDataRetentionHours": 24,
  "maxExamsPerTeacher": 200,
  "maxPaperFileMB": 10,
  "maxPagesPerUpload": 10,
  "maxFileMB": 15
}
```

`orgs/{orgId}` 範例：
```json
{
  "name": "某中學",
  "code": "school01",
  "active": true,
  "studentId": {
    "digits": 5,
    "charset": "numeric",
    "prefix": ""
  },
  "optionCount": 5,
  "allowedTemplates": ["T100-A4-v1", "T060-A4-v1"],
  "defaultTemplate": "T100-A4-v1",
  "dailySheetsPerUser": null,
  "createdAt": "2026-11-02T10:00:00Z"
}
```

`allowedUsers/{email}` 範例：
```json
{
  "email": "teacher@example.com",
  "orgId": "org-001",
  "role": "teacher",
  "active": true,
  "uid": "firebase-user-123",
  "dailyQuotaOverride": null,
  "createdAt": "2026-11-02T10:00:00Z"
}
```

`examResults/{resultId}` 範例：
```json
{
  "uid": "teacher_uid_001",
  "orgId": "org-001",
  "examId": "exam_20261118_001",
  "studentId": "10203",
  "status": "ok",
  "answers": [
    {"q": 1, "choices": ["A"], "status": "single"},
    {"q": 2, "choices": ["C"], "status": "single"}
  ],
  "summary": {"single": 96, "blank": 2, "multi": 1, "ambiguous": 1},
  "quality": {"fiducial_rms_px": 0.8, "skew_deg": 0.4, "rotated_180": false},
  "createdAt": "2026-11-18T09:05:00Z",
  "expiresAt": "2026-11-19T09:05:00Z"
}
```

### 5.3 firestore.rules / storage.rules 重點權限
- `settings/global`
  - `super_admin` 可讀寫；教師只讀
- `orgs/{orgId}`
  - `super_admin` 可讀寫；教師只讀自己的 org
- `allowedUsers/{email}`
  - 僅 `super_admin` 可讀寫
- `jobs/{jobId}`
  - teacher 只讀/使用自己的 data；寫入由 Functions 控制
- `usage`
  - 客戶端不可直接讀寫
- `storage.rules`
  - 學生資料前綴遵循 retention / lifecycle，僅 authorized users 可存取
  - `uploads/`, `annotated/`, `jobs/`, `temp/` 受 lifecycle 1 天刪除規則

## 6. 介面清單（callable + HTTP）

### 6.1 `functions/main.py`
- `recognize_sheet(request)`
  - 參數：POST 表單 / `Authorization: Bearer <token>` / template / image / PDF
  - 回傳：結果 JSON、`job_id`、`status`、`annotated_image_url`、`expires_at`
  - 權限：需要 token，且同時通過 `allowedUsers` / legacy `users` 白名單
  - 配額：讀取 `settings/global.defaultDailySheetsPerUser`

- `health_check(request)`
  - 參數：無
  - 回傳：健康狀態
  - 權限：不要求 login

### 6.2 `functions/callables_m6.py`
- `claimAccess`
  - 參數：登入後的 Auth state / email
  - 回傳：role / orgId / status
  - 權限：Google 登入 + approved email

- `approveTeacher`, `revokeTeacher`, `setUserActive`, `upsertOrg`, `updateGlobalSettings`
  - 皆需 `super_admin` 驗證

### 6.3 `functions/callables_m7.py`
- `createExamRecord`, `listExamRecords`, `setExamAnswerKey`, `recognizeAndGradeSheet`, `downloadExamSheetPdf`, `getExamResults`, `uploadAnswerKeyByImage`, `uploadAnswerKeyManually`
  - 參數與回傳依 exam / teacher context 而定
  - 權限：teacher 自己的 org / exam
  - 配額：識別流程會讀取 `usage` / `settings/global`

### 6.4 識別結果 JSON 範例
```json
{
  "schema_version": "1.0",
  "template_id": "T100-A4-v1",
  "status": "ok",
  "student_id": {
    "value": "10203"
  },
  "qr_code": {
    "template_id": "T100-A4-v1",
    "id_digits": 5,
    "option_count": 5
  },
  "answers": [
    {"q": 1, "choices": ["A"], "status": "single"},
    {"q": 2, "choices": ["C"], "status": "single"}
  ],
  "summary": {"single": 96, "blank": 2, "multi": 1, "ambiguous": 1},
  "quality": {
    "fiducial_rms_px": 0.8,
    "skew_deg": 0.4,
    "rotated_180": false
  }
}
```

## 7. 目前部署與環境

### 7.1 CI 沒有部署 functions 的原因與現況
- 目前已確認：GitHub Actions 沒有成功部署新 function，主因高度可能是 GitHub secret `FIREBASE_SERVICE_ACCOUNT` 已失效或為過期的金鑰。
- 目前狀態：`recognize-sheet` 未能從 CI 產生新 revision；實務上的過渡方式是 `pwsh scripts/deploy.ps1`。
- 這一點已在 `OPEN_QUESTIONS.md` 記錄為 Q3。

### 7.2 手動部署步驟
```powershell
cd D:\chhsban\OfficeOMR
pwsh scripts/deploy.ps1
```

### 7.3 Python runtime 與本機版本差異
- 本機開發環境：Python 3.13.x
- 雲端 Functions runtime：Python 3.11（gen2）
- 這是實際存在的版本差異；目前已知未因版本差異導致大規模崩潰，但仍需注意兼容性。

### 7.4 機密檔案清單（只列檔名 + 是否在 .gitignore）
- `officeomr-fe542-0cbe395f27f8.json` — 是，已在 .gitignore
- `functions/officeomr-fe542-key.json` — 是，已在 .gitignore
- `functions/github-deployer-key.json` — 是，已在 .gitignore
- `.env` — 是，已在 .gitignore
- `serviceAccount*.json` — 是，已在 .gitignore
- `firebase-debug.log` — 是，已在 .gitignore

## 8. 實測紀錄

### 8.1 教師端完整流程是否已在生產環境實測？
- 結論：不確定（沒有明確的完整生產端到端實測紀錄）
- 目前可確認的是：
  - M5 API 驗證已實作、已跑通
  - 未授權 401/403 行為已驗證
  - Storage lifecycle 設定已驗證
- 但「教師端完整流程：建卷 → 下載專屬卷 → 輸入答案 → 上傳識別 → 查看結果」目前沒有明確的生產實測證據，不能宣稱已做過。

### 8.2 已知測試日期與結果
- 2026-11-17：M5 E2E 驗證、Storage lifecycle 驗證、未授權拒絕驗證
- 2026-11-16：教師端流程的 QR / exam-scoped 工作流修正與實作
- 2026-11-11：M6 backend 相關 commit 與 admin pages

### 8.3 結論
- 完整的教師端 production E2E 未測過，需由真人操作或正式驗證流程補足。

## 9. 已知問題與技術債

### 9.1 `layout.json` 缺 qrcode 鍵
- 問題：`layout.json` 在實際資料中缺少 `qrcode` 欄位。
- 影響：實際版面定義不完全，未來 QR 內容與版型應該一起持久化。
- 狀態：已知問題，未完全修正。

### 9.2 答案圖片識別（教師端「圖片識別答案」）準確度與限制
- 目前已知：
  - 合成資料有效，M2/M3 階段通過
  - 真實樣本驗證尚未完成，因此實際準確率不確定
- 限制：
  - 光學噪音、掃描偏斜、濃淡差異、裁切偏差會影響結果
  - `ambiguous` / `multi` / `blank` 判定下限仍需要 M4 真實樣本驗證
- 結論：目前「圖片識別答案」可說有合成資料驗證，但實際真實樣本準確度仍不確定。

### 9.3 其他技術債
- `STATUS.md` 中有大量歷史日期錯誤，需以 git log 修正。
- `DECISIONS.md` 有重複 D028 ，需合併清理。
- `M4` 未驗證，無法得到真實準確率。
- CI/CD 自動部署仍未恢復，依賴手動部屬是暫時性解法。

## 10. 總結
- M0–M3、M5–M7（部分）、Step A 皆有實際提交與驗證證據。
- M4 仍未做，不能宣稱驗證完成。
- `status.md` 需要根據 git log 修正錯誤日期；主因為歷史文件中的未來日期早於真正提交日期。
- M8 目前是交接 / 總結階段，並非正式功能里程碑。
- 最重要的正式待辦事項仍然是：
  1. 對 30 張真實掃描樣本驗證 M4
  2. 修正 CI/CD secret，恢復自動部署
  3. 補齊教師端完整 production E2E

---

本文件已依照要求整理，並保留《不確定就寫不確定》的原則。
