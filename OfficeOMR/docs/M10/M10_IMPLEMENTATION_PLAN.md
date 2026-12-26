# M10 — 资料模型与重複防护 实现计划

**开始日期**: 2026-11-19  
**目标完成**: 本周内  

## 任务清单

### 1. 数据模型调整

#### 1.1 `exams` 集合新增字段
- [ ] `ownerUid` - 出卷人 UID
- [ ] `graders` - 批改人数组（本阶段恆为空）
- [ ] `subject` - 科目
- [ ] `grade` - 年级
- 保留字段：`questionCount`（总题数）

#### 1.2 `examResults` 集合结构重组
当前文档ID: 随机生成  
新文档ID: `{examId}_{studentId}`

新增字段：
- [ ] `ownerUid` - 出卷人 UID
- [ ] `gradedByUid` - 批改人 UID
- [ ] `batchId` - 批次 ID（同一上傳批次的標誌）
- [ ] `batchLabel` - 批次標籤（用戶輸入的班級/標籤）
- [ ] `scanSeq` - 掃描順序（回印用）
- [ ] `correctCount` - 答對題數
- [ ] `totalCount` - 總題數
- [ ] `gradeStatus` - 狀態：graded / pending_review / conflict / needs_id
- [ ] `reviewItems` - 待複核題目
- [ ] `teacherOverrides` - 教師覆蓋記錄

现有字段保留：
- `examId`, `studentId`, `recognizedAnswers`, `recognizedConfidences`, `createdAt`, `expiresAt`

### 2. QR编码升级

- [ ] 添加 `v:2` 到 QR 负载
- [ ] 保持 v1 QR 兼容性
- [ ] 更新QR验证逻辑调用 `canGradeExam(exam, uid)`

### 3. 重複防護邏輯

| 情況 | 標識 | 處理 |
| --- | --- | --- |
| 同學號、答案完全相同 | duplicate | 標為重複，不重複計入，提示老師 |
| 同學號、答案不同 | conflict | 標為衝突，老師選「保留舊的」或「用新的取代」 |
| 學號不完整或位數不符 | needs_id | 標為 needs_id，老師手動補學號 |

實現位置：`functions/callables_m10.py` 中的核心邏輯

### 4. 上傳介面改進

前端 `web/` 相關修改：
- [ ] 加班級/批次標籤輸入欄（上傳表單）
- [ ] 批次ID自動生成（同一次上傳）
- [ ] 顯示上傳進度中的批次標籤

### 5. 測試与验收

#### 5.1 Firestore 規則測試
- [ ] 擴充 `npm run test:rules:m7` 覆蓋新欄位
- [ ] `allowedUsers`, `exams`, `examResults` 權限檢查
- [ ] 新增 `gradeStatus`, `batchLabel` 等欄位的讀寫權限

#### 5.2 功能測試
- [ ] 同一 PDF 上傳兩次，成績筆數不變（重複防護）
- [ ] 兩個並行上傳同學號，只留一筆（並行防護）
- [ ] 非出卷人被拒（ownership 檢查）
- [ ] v1 QR 仍可識別（向後相容）
- [ ] 學號不完整時標為 needs_id

#### 5.3 單元測試
- [ ] `core/tests/test_m10_*.py` 新增測試
- [ ] `functions/tests/test_m10_*.py` 新增測試

### 6. 文檔與記錄

- [ ] 創建 `docs/M10/M10_DATA_MODEL_CHANGES.md`（詳細說明）
- [ ] 在 `docs/DECISIONS.md` 中記入 D033–D040（新決定）
- [ ] 在 `docs/STATUS.md` 中更新進度

## 技術細節

### 文檔ID衝突解決
當 `{examId}_{studentId}` 已存在時（重複或衝突）：
- 完全相同答案：skip，回傳 "duplicate"
- 不同答案：呼叫事務性邏輯（稍後 M11）處理衝突

### batchId 生成
- 一次上傳（單一 Cloud Function 調用）生成一個 batchId（UUID）
- 同一批次內所有頁面共用 batchId
- 用於後續報告篩選和重複檢查

### scanSeq 與頁序
- `scanSeq`: 0, 1, 2, ... （上傳的第 N 頁）
- 回印時按此順序輸出
- 與 PDF/batch 中的頁序一致

## 已知约束

1. 文檔 ID 格式：`{examId}_{studentId}` 中不允許 `_` 字符
   - examId 使用 UUID 或 alphanumeric（無下劃線）
   - studentId 由老師上傳卷時定義（通常是學號，1-20 位數字）

2. 並行衝突預防
   - 使用 Firestore 事務性寫入（set 或 update）
   - 若文檔已存在，read-then-write 會自動 conflict
   - 後續 M11 中由教師複核決定保留哪一筆

3. 向後相容性
   - 舊 v1 QR 仍須支援（無 `v:2`）
   - 舊 `examResults` 文檔 ID（隨機）仍須能讀取
   - 新上傳使用新格式，舊資料保留原樣

## 下一步（M11 起）

- 複核與教師覆蓋邏輯（`gradeStatus` 與 `teacherOverrides`）
- 評分頁面顯示待複核題
- 衝突解決 UI（舊 vs 新）
