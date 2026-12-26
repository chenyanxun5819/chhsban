# OfficeOMR 第二階段計畫書

草案 v0.2｜2026-11-18｜接續第一階段（M0–M8）。出卷與批改角色分離、班級、重複掃描等問題已與 Wes 討論定案。

## 0. 給 Copilot 的使用規則

- 開工前先讀：`.github/copilot-instructions.md`、`.instructions.md`（文件與腳本放置規則）、`docs/PLAN.md`、`docs/PLAN_PHASE2.md`（本文件）、`docs/PHASE1_HANDOVER.md`、`docs/DECISIONS.md`。本文件與 PLAN.md 衝突時以本文件為準，並記入 DECISIONS.md。
- 一次只做一個里程碑，完成後更新 `docs/STATUS.md` 並停下，等 Wes 驗收；不得自行擴大範圍。不確定的事寫入 `docs/OPEN_QUESTIONS.md`，不要自行決定。
- 所有指令用 PowerShell；座標只來自 `layout.json`，閾值放 `core/omr_core/config.default.yaml`，運營參數（含 `trialMode`、檔案大小上限）讀 `settings/global`，一律不得寫死。
- 每個新函式要有單元測試；修復的失敗案例加入 `core/tests/regression/`；`omr_core` 不得 import firebase / google 雲端庫；新增依賴先確認授權為 MIT/BSD/Apache 並記入 DECISIONS.md，不得使用 PyMuPDF。
- 答案紙版面（含姓名線、分數框、回印格）不得擅自更動，更動須記入 DECISIONS.md 並取得 Wes 同意。本文件的「回饋槽」就是上述的「回印格」。
- 日期一律用 `Get-Date` 或 `git log` 取得，不得推測。
- 產出的文件與註解用簡體中文，變數與函式名用英文；含中文的檔案用檔案編輯工具寫入，不得用終端重定向。
- 文件放 `docs/`：階段文件放 `docs/M9/` 至 `docs/M14/`，命名如 `M9_E2E_TEACHER_FLOW.md`，通用文件放 `docs/` 根目錄；生產腳本放 `scripts/`，臨時腳本與 log 放 `temp/`。
- STATUS.md 每個里程碑一節、新的在上，固定欄位：完成項、測試結果（附指令）、與計畫不同處（對應 D 編號）、需 Wes 決定。不得保留過期的「當前里程碑」標題。
- DECISIONS.md 編號自 D033 起，D033 保留給本計畫的範圍變更；M9 先修正重複的 D028。
- 部署以 git push 後的 CI/CD 為主，改完提醒 Wes commit 並 push；CI 驗證成功前（OPEN\_QUESTIONS Q3）可用備用腳本 `scripts/deploy_all_functions.ps1`（部署全部 functions，M9 須先實跑驗證），並在 STATUS.md 註明。

## 1. 目標與範圍

交付：評分、回印、題目分析報告（限單一老師自己的試卷）、重複掃描防護，並預留第三階段共用試卷所需的資料模型。

不做：答案紙加班級泡泡、多老師合併統計、亂序試卷、手寫辨識、學生名冊。

驗證策略：M9 做最低限度的真實掃描驗證（T100 與 T060 各一張手填卡，多種掃描設定，M12 開工前通過），M14 再用老師班級的真實掃描做正式驗證（M4）。M14 通過前，所有評分結果標示「試用版」（`settings/global.trialMode = true`）。

## 2. 已定決策

| 項目 | 決定 |
| --- | --- |
| 班級 | 不改答案紙；上傳批次可填班級標籤（batchLabel），報告可按批次篩選。答案紙上的手寫班級欄保留，不辨識 |
| 學號 | 校內唯一；成績唯一鍵 = `examId + studentId` |
| 出卷與批改 | 分成 `ownerUid`（出卷人）與 `gradedByUid`（批改人）；第二階段兩者相同 |
| 留存 | 學生成績 24 小時；本階段不永久保存任何統計；報告須在期限內下載，介面顯示剩餘時間 |
| 空白題 | 視為答錯，回印時印出正確答案 |
| ambiguous / multi | 狀態為待複核；老師複核前不計入答對題數、不能產生回印 |
| 成績表示 | 不設分數與滿分；以答對（或答錯）題數／總題數及百分比表示，總題數取自建卷時設定的題數 |
| 每日張數 | 按批改人計；重複掃描仍計入 |

## 3. 資料模型調整

- `exams` 新增：`ownerUid`、`graders`（陣列，本階段恆為空）、`subject`、`grade`。總題數沿用建卷時已設定的 `questionCount`，不另設分數或滿分。
- `examResults`：文件 ID 改為 `{examId}_{studentId}`；新增 `ownerUid`、`gradedByUid`、`batchId`、`batchLabel`、`scanSeq`（掃描順序，回印用）、`correctCount`（答對題數）、`totalCount`（總題數，等於試卷的 `questionCount`）、`gradeStatus`（graded / pending\_review / conflict / needs\_id）、`reviewItems`、`teacherOverrides`（記錄誰、何時、改了哪題）。答錯題數 = 總題數 − 答對題數（空白算答錯）；百分比在顯示時換算，不另存。舊成績 24 小時內自然過期，不需遷移。
- QR 載荷加 `v:2`；驗證改為呼叫唯一的 `canGradeExam(exam, uid)`（目前僅回傳 `uid == ownerUid`，第三階段只改此函式）。舊版 v1 QR 仍須接受。
- 統計一律以次數儲存；百分比只在顯示時由次數換算。

## 4. 里程碑

### M9 — 收尾與地基（最低驗證須在 M12 開工前通過，M10、M11 可先開工）

1. 整理文件（依 `.instructions.md` 歸位）：依 git log 重寫 `docs/STATUS.md` 日期與結構；修正 D028 重複；M8 定義統一；真實樣本數更正為現有 2 張（`regression_samples/`）；補建 `docs/M7/`、`docs/M8/` 並把對應階段文件歸位。STATUS.md 須整份整理完（不只最上面一段），舊內容的錯誤日期與過期標題都要修正。
2. 登記範圍變更：把本計畫書存為 `docs/PLAN_PHASE2.md`；在 `docs/DECISIONS.md` 記 D033「第二階段範圍變更」，列出與 PLAN.md 第 1.3 節「不做」清單衝突的項目；把第 7 節待確認事項寫入 `docs/OPEN_QUESTIONS.md`（Q4 起）。另提出 `.github/copilot-instructions.md` 的修改草案，經 Wes 確認後才改：先讀 PLAN.md 與 PLAN\_PHASE2.md、加上「文件與腳本放置規則見根目錄 `.instructions.md`」、填入部署段落尚未填的「觸發分支」（見 `.github/workflows/deploy.yml`）。
3. CI：GitHub secret `FIREBASE_SERVICE_ACCOUNT` 已由 Wes 更新完成；Copilot 看不到 secret，不要再要求 Wes 確認。Copilot 只驗證結果：推送後確認 GitHub Actions 的部署是否成功，並用 `gcloud run revisions list --service=recognize-sheet --region=us-central1 --project=officeomr-fe542` 確認出現新 revision。若仍失敗，把失敗步驟的錯誤訊息寫入 `docs/OPEN_QUESTIONS.md` 的 Q3，再請 Wes 貼 Actions 頁面的錯誤畫面。部署腳本已整合為 `scripts/deploy_all_functions.ps1`（部署全部 functions），CI 驗證成功前作為手動備用，使用時須在 STATUS.md 註明。
4. 教師端生產環境端到端：寫 `docs/M9/M9_E2E_TEACHER_FLOW.md`，只描述目前系統實際的流程與預期結果（建卷、下載專屬卷、輸入答案、上傳、看結果、刪除），不得把本計畫 M10–M12 才會做的功能（v2 QR、答對題數統計、gradeStatus、回印）寫成現況；由 Wes 實跑並記錄。
5. 最低限度小驗證：Wes 只手填 2 張卡（T100、T060 各 1 張），由不同的人用不同的筆（鉛筆、原子筆）填，題目填成 A、B、C、D、E 循環（標準答案已知，不需手動輸入真值），並故意留空 2 題、塗淺 2 題、雙塗 1 題、擦改 1 題。每張卡用不同掃描設定多掃幾次（200 與 300 dpi、稍微放歪、彩色與灰階）。Copilot 自動比對循環答案，逐份回報四類題數、標記氣泡的最低填充率、needs\_review 原因，並附標註圖，輸出 log 放 `temp/test/`，結論寫入 `docs/M9/M9_SMALL_VALIDATION.md`。T100 是氣泡最小的版型（Ø1.9mm），必須有一次真實驗證。此項須在 M12 開工前通過，M10、M11 不受影響，可先開工。若顯示氣泡大小、間距或定位符有問題，先由 Wes 決定是否改版面（須記入 DECISIONS.md 並取得 Wes 同意）。
6. 確認 `layout.json` 含回印格與分數框座標；重新產生含 `qrcode` 鍵的 layout（只補鍵，不得改動版面本身）並更新測試。
7. 記錄 Python runtime 差異（D018）並加入 3.11 相容性測試，待 Wes 決定是否統一。

### M10 — 資料模型與重複防護

依第 3 節調整資料與 callable；上傳介面加「班級／批次標籤」欄。重複掃描規則（以「不存在才建立」寫入，防並行重複）：

| 情況 | 處理 |
| --- | --- |
| 同學號、答案完全相同 | 標為重複，不重複計入，提示老師 |
| 同學號、答案不同 | 標為衝突，老師選「保留舊的」或「用新的取代」 |
| 學號不完整或位數不符 | 標為 needs\_id，老師手動補學號 |

驗收：同一 PDF 上傳兩次，成績筆數不變；兩個並行上傳同學號只留一筆；非出卷人被拒；v1 QR 仍可識別；Emulator 規則測試涵蓋新欄位（擴充 `npm run test:rules:m7`）。

### M11 — 評分與複核

- 新增 `omr_core/grading.py`（純函式、不依賴 Firebase）：依標準答案逐題判對錯，輸出答對題數、總題數與每題結果，不設分數或配分；狀態對應第 2 節。
- 教師端：成績列表顯示「答對題數／總題數」與百分比，以及批次標籤；待複核題以標註圖顯示，老師可指定該題答案，並記入 `teacherOverrides`。
- 驗收：單元測試涵蓋 single / blank / multi / ambiguous（空白算答錯）；未複核完畢的成績不顯示答對題數；介面顯示「試用版」。

### M12 — 回印

輸出兩種 PDF，系統只產生檔案供下載，不直接列印；列印由老師自行操作。

| 格式 | 內容 | 用途 |
| --- | --- | --- |
| 套印版 | 其餘全部空白，只在回饋槽印出答錯題的正確答案，在分數框印出答對題數／總題數 | 疊印在老師手上的原始紙卷，須對位 |
| 完整版 | 學生答案卡掃描圖，直接加上答錯題的正確答案與答對題數／總題數 | 直接給學生或存檔，不需再印在紙卷上 |

- 套印版由 `sheetgen/overlay.py`、完整版由 `sheetgen/annotated.py` 產生（放在 sheetgen，因為 PDF 輸出所需的依賴在那裡）；兩者都依 `layout.json` 的回饋槽（回印格）與分數框座標，只對答錯題（含空白題）印出正確答案。若分數框容不下「答對題數／總題數」，不得自行改版面，寫入 `docs/OPEN_QUESTIONS.md` 由 Wes 決定。
- 頁序與掃描順序（`scanSeq`）一致；套印版對無結果或待處理的頁面輸出空白頁，確保紙疊對位。有任何待複核或衝突時，兩種格式都不允許產生。
- 完整版以 `jobs/{jobId}/image.png` 為底圖；Copilot 須先確認該圖是原始掃描還是透視校正後的圖像，若是原始掃描，改為另存校正後圖像，使版面座標可直接套用。圖檔與成績同樣受 24 小時保留限制，兩種格式都只能在期限內產生，介面顯示剩餘時間。
- 校正頁（套印版用）：印出對位測試圈；老師可設定 X／Y 偏移（mm），存於瀏覽器本機設定。
- 驗收：套印版疊在原答案紙預覽上，所有字母落在回饋槽圓內，頁數 = 掃描頁數，加偏移後位置正確；完整版每頁字母與數字位置和套印版一致，頁數 = 已評分頁數，檔案大小在 `settings/global` 的限制內（圖像以 JPEG 壓縮）。Wes 需用學校 Sharp 影印機實測套印版的進紙對位。

### M13 — 題目分析報告

- 新增 `omr_core/analysis.py`（純函式），統計結構以次數儲存。
- 整卷：人數、答對題數的平均、標準差、中位數、最高、最低，答對百分比每 10% 一級的分布，以及 KR-20 信度。
- 每題：答對與答錯人數及答對率（空白算答錯）、A–E 選答人數、空白與多選人數、鑑別度（高低各 27%；人數少於 config 門檻時顯示「—」）。
- 輸出 PDF 與 XLSX（新增依賴須先確認授權為 MIT/BSD/Apache，不得使用 PyMuPDF）；可按批次篩選；格式盡量對照 Comsys IAGM600FC，Wes 須在開工前提供樣本，未提供則先用通用格式。
- 驗收：以合成資料手算對照；批次篩選結果正確；報告在 24 小時內可下載。

### M14 — 正式驗證與收尾

- 真實掃描改取自老師班級：請老師提供他們從影印機掃出的 PDF（須徵得同意，學號與姓名妥善處理，不放到公開位置），在 Wes 本機用 `tools/recognize` 識別；累計 30 張以上，涵蓋淺塗、擦改、雙塗、歪斜、不同掃描解析度，以及 T060、T100 兩種版型。真值用半自動工具 `tools/label_real.py`（識別結果加標註圖，由人逐題確認）建立；每個參與的班級另外隨機抽 5 張人工核對。因成績與掃描圖 24 小時後自動刪除，驗證資料須在本機另存。
- 指標沿用 PLAN.md §8.4：題目準確率 ≥99.5%、靜默錯誤率 ≤0.05%、複核率 ≤3%、學號準確率 ≥99%。PLAN.md §10 對 M4 寫的最低門檻為 ≥95%，兩者如有衝突，列出來由 Wes 決定。
- 產出 `docs/M14/M14_M4_REPORT.md`；通過後定案 `t_mark`、關閉 `trialMode`；不通過則只調整 config 或版面並重測（改版面須取得 Wes 同意）。
- 另寫第二階段總結 `docs/M14/M14_PHASE2_SUMMARY.md` 與第三階段交接文件 `docs/PHASE2_HANDOVER.md`，並依 `.instructions.md` 把臨時腳本移到 `temp/archive/M14/`。

## 5. 每個里程碑的回報格式

完成後 Copilot 須列出：改動的檔案、執行過的測試指令與結果、與本計畫的差異、需要 Wes 決定的事。不得自行宣稱「已驗收」。階段完成時依 .instructions.md 整理：工作文件放 docs/MX/，臨時腳本移到 temp/archive/MX/。

## 6. 第三階段大綱（本階段不做）

出卷人邀請同校老師為批改人；批改人提交不含學號的班級統計；合併報告；統計資料的保留原則由 Wes 決定；答案紙班級泡泡（組織可選）；亂序試卷與試卷封面。

## 7. 待 Wes 確認或提供

1. Comsys IAGM600FC 樣本（M13 前）。
2. T100 與 T060 各一張手填卡（M9，M12 開工前須完成）。GitHub secret 已更新，不需再確認。
3. Python runtime 是否統一（D018）。
4. 回印實測使用的印表機與進紙方向（M12）。
