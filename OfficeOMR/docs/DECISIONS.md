# DECISIONS

## 2026-12-11 - D056: T060/T100 答案格改为胶囊形

- **确认日期**：2026-12-11
- **变更范围**：T060-A4-v1 与 T100-A4-v1 的答案涂黑格统一改为胶囊形。
- **尺寸**：格宽 4.4 mm，格高 2.5 mm，左右半圆圆角半径 1.25 mm。
- **坐标不变**：每格中心 `cx/cy`、欄距、列距保持原值；题号、回印圆圈位置不变。
- **未改动**：学号格、回印圆圈、四角定位方块、QR code、姓名／班级／学号栏、分数框。
- **PDF 实量**：T060 300 个答案胶囊、T100 500 个答案胶囊，向量曲线外框均量得 4.4 × 2.5 mm。
- **辨识取样**：取胶囊内区四边内缩 0.4 mm，外框不进入取样。
- **门槛校准**：合成 PDF 胶囊内区空白最高分数 0.017，完全填涂最低分数 1.0。
  - `t_blank`：0.15 → 0.10
  - `t_mark`：保持 0.30
  - `t_other`：0.25 → 0.20
- **相依同步**：`sheetgen/layout.py`、`sheetgen/builder.py`、`core/omr_core/score.py`、合成标记绘制、layout JSON 与 `functions/` 副本同步。

## 2026-12-11 - D055: T060/T100 答案涂黑格高度统一

- **确认日期**：2026-12-11
- **变更范围**：仅调整 T060-A4-v1 与 T100-A4-v1 的答案涂黑格尺寸与辨识取样区域。
- **旧值**：
  - T100：格宽 4.6 mm，格高 2.8 mm，格内等面积半径 2.025 mm，列距 7.56 mm。
  - T060：格宽 5.0 mm，格高 3.0 mm，格内等面积半径 2.185 mm，列距 9.45 mm。
- **新值**：
  - T100：格宽 4.6 mm，格高 3.0 mm，格内等面积半径按 4.6×3.0 mm 更新为 2.096 mm，列距保持 7.56 mm。
  - T060：格宽 5.0 mm，格高 3.0 mm，格内等面积半径保持 2.185 mm，列距保持 9.45 mm。
- **决策原因**：用户确认高于最小限制时统一采用 3 mm 下限；T060 原本已是 3 mm，保持不变；T100 的高度从 2.8 mm 调整为 3.0 mm，以满足最小高度限制。
- **垂直中心**：每题的 `bubbles[].cy` 与回印格中心保持不变；题号与回印圆继续使用原中心。
- **文字**：格内浅灰 A-E 字母采用 4.5 pt 并保持水平置中；必要时仍在格内完整显示。
- **相依同步**：版面生成器、layout.json、core 辨识取样、Functions 副本与回印位置必须同步。

## 2026-11-25 — D040: M9 第 6 项 Layout 中是否需补充 qrcode 鍵

### D040: QR 码坐标与 layout.json 鍵的评估决策

**背景**: M9 第 6 项要求"确保 layout.json 含回印格与分数框座标；补充 qrcode 鍵"。上一轮回报中引用了 D040，但未明确说明其来龙去脉。

**现状分析**:
1. **QR 码生成**: `downloadExamSheetPdf()` 调用 `build_exam_qr_payload()`，实际生成 `OEX1|examId={examId}|uid={uid}|template={template}|opt={optionCount}|q={questionCount}`；`generate_pdf()` 将传入的 `qr_data` 原样交给 `_generate_qrcode_image()`。
2. **QR 码识别**: `decode_qr_payload_from_image()` 取得整页 QR 字符串，`parse_exam_qr_payload()` 只解析 OEX1 的 `key=value|…` 格式。**不依赖 layout 坐标**。
3. **计划书要求**: PLAN_PHASE2.md §4 M9 第 6 项明确说：「确保 layout.json 含回印格与分数框座标」；**未提及 qrcode 鍵**。

**决策**:
- **结论**: 不需补充 `qrcode` 鍵到 layout.json
- **原因**: QR 码识别采用图像解码（Pyzbar），不依赖坐标预设；生成端已用 `layout.qrCodeRegion` 检索坐标（若存在）
- **验证**: D041 已确认 layout 中含有 `feedbackSlot`、`scoreBox` 等必要坐标，测试 7/7 通过
- **Q6 状态**: ✅ 按计划书关闭（不补 qrcode 鍵）

**相关文件**:
- 计划书: `docs/PLAN_PHASE2.md` §4 M9 第 6 项
- 实现: `sheetgen/sheetgen/layout.py::load_layout_for_exam()`
- 测试: `sheetgen/tests/test_m9_step6_layout.py`

---

## 2026-11-25 — D046: M9 第 8(d) 项 — t_mark 与 t_blank 余裕量测

### D046: 答案框填充分数与阈值的余裕确认

- **测试内容**:
  - 对 T060 和 T100 各 4 选项和 5 选项的"空白格"和"带字母的答案框"进行填充量测
  - 验证 100% 填充的答案框的填充分数与 `t_mark` 阈值的关系
  - 以及空白格（无标记）与 `t_blank` 阈值的关系
  - 测试文件：`core/tests/test_m9_d_tmark_margin.py`

- **量测结果**:
  
  | 情景 | 模板 | 选项数 | 平均灰度 | 计算分数 | 相关阈值 | 阈值 | 余裕 |
  |------|------|--------|----------|---------|---------|------|------|
  | **完全填充** | T060 | 4 选项 | 1.0 | 0.9959 | t_mark | 0.30 | 0.6959 (232.0%) |
  | | T060 | 5 选项 | 1.0 | 0.9959 | t_mark | 0.30 | 0.6959 (232.0%) |
  | | T100 | 4 选项 | 1.2 | 0.9952 | t_mark | 0.30 | 0.6952 (231.7%) |
  | | T100 | 5 选项 | 1.2 | 0.9952 | t_mark | 0.30 | 0.6952 (231.7%) |
  | **空白格** | T060 | 4 选项 | 220.4 | 0.082 | t_blank | 0.15 | 0.068 (45.3%) |
  | | T060 | 5 选项 | 220.0 | 0.078 | t_blank | 0.15 | 0.072 (48.0%) |
  | | T100 | 4 选项 | 215.9 | 0.102 | t_blank | 0.15 | 0.048 (32.0%) |
  | | T100 | 5 选项 | 216.4 | 0.098 | t_blank | 0.15 | 0.052 (34.7%) |

- **参数定义**:
  - `t_mark = 0.30`: 判定"有标记/已填充"的阈值。填充分数 ≥ 0.30 认为是"标记"，< 0.30 认为是"无标记"。
  - `t_blank = 0.15`: 判定"空白格"的阈值。空白格分数 < 0.15 认为是"无标记"，≥ 0.15 认为有意外标记（需警告）。

- **结论**:
  - **完全填充答案框**：平均填充分数约为 0.995（接近 1.0），远高于 `t_mark=0.30` 的阈值，绝对余裕约 0.695
  - **空白格**（带字母选项）：平均分数约 0.08–0.10，远低于 `t_blank=0.15` 的阈值，余裕 **32–48%**
  - 此双层余裕足够应对手写填充的自然变化
  - **建议保留** `t_mark=0.30` 和 `t_blank=0.15` 不变

- **测试方法**:
  - 使用 `render_blank_sheet()` + `draw_mark(fill_ratio=1.0)` 合成标准填充的答题纸
  - 在填充区域内采样灰度值，计算填充分数 = (255 - mean_gray) / 255
  - 断言所有场景下 filled_score > t_mark 且 blank_score < t_blank

- **相关文件**:
  - `core/tests/test_m9_d_tmark_margin.py`（新增 4 个测试，4/4 通过）
  - 提交：`5cc695b` M9 第 8(d) 项：t_mark 余裕量测完成（2026-11-25）

- **与计划的差异**:
  - 计划书（PLAN_PHASE2.md §4 M9 第 8 项）第 (d) 分项要求量测 t_mark 余裕
  - 本报告完成了该量测，确认足够的安全距离
  - **Wes 确认状态**: 待 Wes 确认 D046 的合成量测数据；已确认的网页 PDF 结果属于 D045，不是本条量测结论。

---

## 2026-11-25 — D045: M9 版面修复 — 未使用的栏不印表头

### D045: 题数限制后的表头修正

- **问题描述**:
  - 当生成 30 题的 T060 或 90 题的 T100 PDF 时，第三栏（及以后）没有题目
  - 但选项表头（A B C D E）仍会被印出来，造成视觉混乱
  - 根本原因：表头绘制逻辑遍历所有题目，不受 `question_count` 限制

- **版面修改**:
  - 修改位置：`sheetgen/sheetgen/builder.py:207–230`
  - 修改内容：表头绘制时也考虑 `question_count` 限制
    - 若指定 `question_count=30`，表头只在前 30 题所在的栏印出
    - 其余栏（第三栏及以后）不印表头
  - 实现方法：
    ```python
    # 确定哪些栏有题目（受 question_count 限制）
    questions_for_header = layout.questions
    if question_count is not None:
        questions_for_header = [q for q in layout.questions if q.q <= question_count]
    
    # 只在这些栏绘制表头
    for q in questions_for_header:
        ...
    ```

- **修复验证**:
  - 新增单元测试（`core/tests/test_m9_pdf_structure_validation.py` commit `d365996`）
  - 测试结果：✅ 验证通过（生成 30 题 T060，检查第三栏不印表头）
  - 生成的 PDF 已由 Wes 从网页下载验证，确认题数、选项数、表头都正确

- **与计划的差异**:
  - 计划书（PLAN_PHASE2.md）未明确提出此问题
  - 属于"版面清理"范畴，不影响功能
  - **Wes 已确认**: 该修改可接受，PDF 质量正确 ✅

- **相关文件**:
  - `sheetgen/sheetgen/builder.py`（第 207–230 行修改）
  - 提交：`cbbf095` refactor(sheetgen): D045 - 题数限制后不印表头（2026-11-25）

---

## 2026-11-25 — D044: M9 步骤 A - 题数接线修复 (`questionCount` 传递完整性)

### D044: 题数接线修复 — 从 Firestore 到 PDF 生成

- **问题描述**:
  - Wes 建立了 30 题（`数学初二小考`，T060）与 90 题（`初三历史小考`，T100）的试卷
  - 下载的专属卷仍印满 60 题与 100 题，题数选项未生效
  - 根本原因：`downloadExamSheetPdf()` callable 未从 Firestore 读取 `questionCount`，直接用前端传来的值或默认值

- **修复方案**:
  1. **`downloadExamSheetPdf()`** （`functions/callables_m7.py:1465–1476`）
     - 从 Firestore 读取 exam_data 中的 `questionCount`
     - 传给 `generate_pdf(question_count=...)`
     ```python
     question_count = int(exam_data.get("questionCount") or 0)
     pdf_bytes = generate_pdf(
         layout=layout,
         school_name=school_name,
         exam_name=exam_name,
         subject_name=subject_name,
         qr_data=qr_data,
         question_count=question_count if question_count > 0 else None,
     )
     ```

  2. **`recognizeExamSheet()`** （`functions/callables_m7.py:1291–1299`）
     - 从 exam_data 中读取 `questionCount`
     - 传给 `recognize_sheet_image(question_count=...)`

  3. **`recognizeAndGradeSheet()`** （`functions/callables_m7.py:1915–1945`）
     - 从 Firestore 读取 `exam.questionCount`
     - 传给 `recognize_sheet_image(question_count=...)`

  4. **`generate_pdf()`** （`sheetgen/builder.py:90–110`）
     - 新增可选参数 `question_count=None`
     - 若指定，只印前 q 题，其余题列不绘制
     - 若为 None，印全部题目（向后相容）

  5. **版型选择保持自动化** （`pick_template_by_question_count()`）
     - ≤60 题 → T060-A4-v1
     - 61–100 题 → T100-A4-v1

- **验证方式**:
  - 新增 23 个回归测试（`core/tests/regression/test_m9_a_question_count_fix.py`）
    - 参数化测试：question_count = 10, 30, 60, 90, 100 各场景
    - 验证 PDF 大小随题数增加而增加
    - 验证版型选择与题数一致
    - 验证 QR 码包含 `questionCount` 信息
  - 结果：✅ 23/23 通过

- **相关文件**:
  - `functions/callables_m7.py`（主修复位置，三个 callable）
  - `functions/sheetgen/builder.py`（generate_pdf 参数扩展）
  - `core/tests/regression/test_m9_a_question_count_fix.py`（新增测试）
  - `core/tests/test_m9_question_count_wiring.py`（接线验证）

- **部署状态**: `downloadexamsheetpdf-00023-dog` 与 `recognizeexamsheet-00023-luq` 于 2026-11-26 07:31:19 UTC 上线，晚于 commit `86fb3b7`，包含 D044。

---

## 2026-11-24 — D043: M9 第 8 項 (d)(e) 實作完成 — 空白格底色與多餘作答警告

### D043(d): 空白格底色量測與 `t_mark` 阈值验证
- **決策**:
  - M9 第 8 項 (d) 原定由 Wes 在手填卡驗證時確認。現在提前完成量測，結果如下：
  - **T060（4 選項）**: 空白格平均灰度 220.4，填涂分數 0.082
  - **T100（5 選項）**: 空白格平均灰度 215.9，填涂分數 0.102
  - 當前配置 `t_blank = 0.15`，空白格得分均遠低於此阈值
  - **余裕分析**:
    - T060: 0.082 vs 0.15，余裕 0.068（45%）
    - T100: 0.102 vs 0.15，余裕 0.048（32%）
  - **結論**: 阈值配置安全，可用於手填卡驗證。答案紙印有選項字母（淺灰色）後，底色穩定度無明顯變化。
- **驗證方式**:
  - 新增測試 `core/tests/test_m9_b_blank_color_measure.py`，對兩個模板進行量測
  - 測試通過，量測結果見上述數字
- **不需調整**: `config.default.yaml` 中的 `t_blank` 與 `t_mark` 保持現狀
- **相關檔案**:
  - `core/tests/test_m9_b_blank_color_measure.py`（新建測試）
  - `core/omr_core/config.default.yaml`（無改動）

### D043(e): 多餘作答警告實作 (`question_count` 參數與 `warning` 欄位)
- **決策**:
  - M9 第 9 項原定為「清理」；但第 8 項 (e) 多餘作答警告屬識別邏輯，提前納入 M9。
  - 實作位置：`omr_core/pipeline.py` 與 `omr_core/schema.py`
  - **新增 `recognize()` 參數**: `question_count: int = None`，代表試卷的預期題數
  - **新增 `Answer.warning` 欄位**: 可選字串，取值 `'excess_answer'` 表示超過預期題數的作答
  - **識別邏輯**:
    - 若 `question_count` 已設定，對每道題檢查：
      - 題號 `q > question_count` 且 `status` 為 `single|multi|ambiguous`（即學生有實際作答）→ 設 `warning='excess_answer'`
      - 題號 `q > question_count` 但 `status='blank'`（無標記）→ 不設警告
      - 題號 `q <= question_count` → 不設警告，不管 status 是什麼
    - 若 `question_count=None` → 不檢查，不設警告
  - **不影響成績**: 即便設了警告，答案狀態（status）與分數（scores）保持不變；警告僅用於前端提示
- **驗證方式**:
  - 新增 4 個單元測試（`core/tests/regression/test_m9_b_excess_answer.py`）：
    - 驗證 `recognize()` 接受 `question_count` 參數
    - 驗證 `Answer` 有可選 `warning` 欄位，預設 `None`
    - 驗證識別結果中可包含 `warning='excess_answer'`
    - 驗證 `question_count=None` 時不產生警告
  - 所有測試通過（4/4）
  - 與 M9 步驟 A 的 23 個回歸測試合計 27/27 通過
- **呼叫方式**:
  - Callable `recognizeAndGradeSheet`（M7）需傳入 `question_count` 參數：
    ```python
    result = pipeline.recognize(
        image_bytes=pdf_bytes,
        layout=layout,
        question_count=exam_data['questionCount']  # 從 Firestore 讀取
    )
    ```
  - 若未從 Firestore 讀取 `questionCount`，可傳 `None`（向後相容）
- **相關檔案**:
  - `core/omr_core/schema.py`（第 33–39 行，新增 `Answer.warning` 欄位）
  - `core/omr_core/pipeline.py`（第 37 行新增 `question_count` 參數，第 218–243 行新增檢測邏輯）
  - `core/tests/regression/test_m9_b_excess_answer.py`（新建測試）

---

## 2026-11-24 — D041–D042: M9 第 6、8 項技術實現決策

### D041: M9 第 6 項 — 動態 Layout 生成與座標一致性（`load_layout_for_exam()`）
- **決策**: 
  - 新增 `sheetgen/sheetgen/layout.py::load_layout_for_exam(template_id, option_count, id_digits)` 函數，取代靜態 layout 文件。
  - 答案紙產生、識別、回印三個環節一律只呼叫此函數動態產生 layout，確保座標一致。
  - 支援 T060（60 題）與 T100（100 題）各 2 種版型（4 選項、5 選項）。
  - Layout 包含：答題區（questions）、回印格（feedbackSlot）、分數框（scoreBox）、學號區、QR 碼區等座標。
- **驗證方式**: 
  - 新增 7 個單元測試（`sheetgen/tests/test_m9_step6_layout.py`），確認 T060/T100 × 4/5 選項的座標差異為 0。
  - 測試涵蓋：回印格存在、分數框存在、座標位置、T060 與 T100 的題數邊界。
  - 測試結果：✅ 全部通過（見執行指令與結果）。
- **不涉及的項目**: QR 碼字段不需補充（QR 是從整頁解碼，不依賴 layout 的 `qrcode` 鍵）。
- **相關檔案**: 
  - `sheetgen/sheetgen/layout.py`（第 486–499 行新增函數）
  - `sheetgen/tests/test_m9_step6_layout.py`（新建測試）

### D042: M9 第 8 項 — 答案紙更新（題數限制 + 選項字母印制）
- **決策**:
  - (a) **題數選版型**：維持現狀，`pick_template_by_question_count`（≤60 用 T060，61–100 用 T100），所有座標不變。
  - (b) **`question_count` 參數**：`generate_pdf` 新增可選參數 `question_count=None`，只印前 q 題，其餘題列不畫。若不指定則印全部題目（向後相容）。
  - (c) **選項字母印制**：每個答案框內印出選項字母（A–E；4 選項則 A–D）：
    - 顏色：淺灰色（`setFillGray(0.6)`）
    - 字體：Helvetica 細字（5pt）
    - 位置：居中到框內，微調 `cy - 0.3mm` 垂直居中
    - T100 框只有 4.6 × 2.8mm，T060 為 5.0 × 3.0mm，字體大小必須很小
  - (d) **有字母時空白格底色**：量測待進行（需 Wes 在手填卡驗證時確認，見 M9 第 5 項）
  - (e) **多餘作答警告**：識別時第 q 題之後的列若被塗黑，顯示「多餘作答」警告，不影響成績（實作位置在識別模組 `omr_core/`，M11–M12 時做）
- **驗證方式**:
  - 新增 7 個單元測試（`sheetgen/tests/test_m9_step8_answer_sheet.py`），確認：
    - `question_count` 參數正常工作
    - 邊界條件（0、負數、超過最大題數）
    - 選項字母印制在框內（灰色、細字）
    - 分數框、學號框、QR 碼區保留
  - 測試結果：✅ 全部通過（見執行指令與結果）
- **相關檔案**:
  - `sheetgen/sheetgen/builder.py`（第 101 行新增 `question_count` 參數，第 228–262 行新增過濾與字母印制邏輯）
  - `sheetgen/tests/test_m9_step8_answer_sheet.py`（新建測試）

---

## 2026-11-23 — D039: Python Runtime 版本差異與相容性策略（M9 D018 補充）

### D039: Python 3.11 vs 3.13.2 相容性評估
- **決策**:
  - 第一階段 Cloud Function 使用 **Python 3.11**（見 D018，2026-11-02 Wes 決定）。
  - 本機開發環境當前為 **Python 3.13.2**（見 D001，2026-11-05 決定）。
  - M9 建議：統一選擇一個版本作為「認證版本」（即 CI 與 Cloud Function 共用的版本）。
- **相容性評估**:
  - 部署环境与 CI 的目标 runtime 是 3.11；本机当前为 3.13.2。
  - 已加入部署前 Python 3.11 pytest，实际结果由 CI 记录；在结果出现前不得宣称兼容。
  - `docs/PYTHON_311_COMPAT.md` 只记录项目 metadata、官方规范与 PowerShell 指令。
  - CI 首次 run `46357747470` 在收集测试时因缺少 `pdfplumber` 失败；部署步骤均被跳过，证明测试门生效。`pdfplumber` 仅用于 PDF 结构测试、许可证 MIT，下一次 CI run 前补入安装。
  - 第二次 run `46357936147` 已执行测试，结果为 199 通过、1 失败、1 跳过；唯一失败是 Python 版本不同导致 PDF 文件大小比例从本机预期的 0.80–0.95 变为 0.68。该断言属于无效的文件大小代理，已改为直接断言 PDF 内表头字符数：完整 T060 为 12 个，仅一栏为 4 个。
  - 第三次 run `46358358740` 在 Python 3.11.18 上通过：200 个测试通过、1 个跳过、6 个子测试通过；测试步骤之后 Hosting、Functions 与 rules 部署均成功。
- **選項與建議**:
  1. **選項 A：保持分離**（現狀）— 本機繼續 3.13.2，Cloud Function 保持 3.11（需 M11–M13 新增相容性測試）。
  2. **選項 B：統一為 3.11** — 本機改為 3.11（符合生產環境，降低測試複雜度，但本地開發較落後）。
  3. **選項 C：升級 Cloud Function** — 改為 3.12 或 3.13（最新穩定，但需評估外部依賴是否全部支援）。
- **待 Wes 決定**:
  1. M11–M13 是否要求 `tox.ini` 多版本測試（3.11 + 當前本機版本）？
  2. 或維持現狀：只在本機與 CI 上跑一份測試，但明確文檔化版本配置。
  3. 長期而言，是否考慮升級 Cloud Function 到 3.12/3.13（見 Q5）？
- **相關檔案**: `cloud.yaml`（Cloud Function runtime）、`core/pyproject.toml`（本地 Python 要求）、`functions/requirements.txt`（依賴鎖定）。

## 2026-11-23 — D033: 第二阶段范围变更（M9 范围调整）

### D033: 第二阶段与第一阶段的项目冲突与新增决策

**背景**: PLAN_PHASE2.md 与 PLAN.md §1.3「不做」清单中，第二阶段有新增实作的项目，同时有与第一阶段不衝突的项目。本决策统一记录这两类差异。

#### (1) 新增实作的项目（原属"不做"）：
  1. ✅ 重複扫描防护（M10）— 计划书新增
  2. ✅ 回印版 PDF 生成（M12）— 计划书新增
  3. ✅ 答对/答错题数统计（M11）— 计划书新增
  4. ✅ 题目分析报告（M13）— 计划书新增

#### (2) 确认仍保留为"不做"的项目：
  - 手写辨识、乱序试卷、学生名冊、多老师合併统计

#### (3) 删除的承诺（本阶段不实行）：
  - 试卷与标准答案永久保存：不是本阶段实现范围；成绩、扫描图与临时文件按计划书 24 小时保留。现行 48 小时是实现差异，另列待 Wes 确认。

**原因**: 第二阶段是第一阶段的自然延伸，使用同一套 OfficeOMR 核心；新增功能均依赖第一阶段的基础（QR、版面、识别准确度）。第一阶段不涉及统计保存，第二阶段也暂不做永久化。

**相关 Q**: Q4–Q7 中各待确认项已记入 `docs/OPEN_QUESTIONS.md`

---

## 2026-11-19 — D050–D054: M10 数据模型与重複防護决策

### D050: 文档 ID 改为 `{examId}_{studentId}` 格式
- **决策**: `examResults` 集合的文档 ID 从随机 UUID 改为 `{examId}_{studentId}` 格式。
- **原因**:
  - 实现一对一映射，同一学号/试卷组合只有一个成绩文档，防止并行重复。
  - Firestore 事务性 `set()` 自动序列化并发请求，后到达的请求会读到前者的结果。
  - 便于上报（成绩的唯一键 = `examId + studentId`）、索引与查询。
- **约束**: `examId` 和 `studentId` 中不得包含下划线 `_`；若 `studentId` 为空（needs_id 状态），使用临时随机 ID，待老师补充后需要重新存储。

### D051: QR 编码升级与当前实现差异
- **计划目标**: M10 改为 OEX2（保留 `key=value`、以 `|` 分隔、移除 `uid`）；遇到旧 OEX1 时提示重新下载。
- **当前生产路径**:
  - `build_exam_qr_payload()` 生成 `OEX1|examId={examId}|uid={uid}|template={template}|opt={optionCount}|q={questionCount}`。
  - `generate_pdf()` 将此字符串原样传给 `_generate_qrcode_image()`。
  - `parse_exam_qr_payload()` 只接受 OEX1。
- **额外现况**: `callables_m10.py::parseQRPayload()` 另行支持 `v:2|key=value` 与无前缀 v1，但此函数尚未接线到当前下载/识别路径。
- **状态**: M10 差异待 Wes 决定；未经确认不得继续实现迁移。

### D052: gradeStatus 状态定义与转移
- **决策**: 四种状态 `graded` / `pending_review` / `conflict` / `needs_id`；状态在存储时确定，不在读取时计算。
- **原因**:
  - 保留教师的中间决定（如「暂不处理这次冲突」），便于后续复核。
  - 简化权限检查：只有 `gradeStatus == "graded"` 时才显示答对题数与产生回印。
- **转移规则**:
  - 识别时：学号无效 → `needs_id`；有疑义题 → `pending_review`；正常 → `graded`。
  - 重複检查：答案相同不写文档；答案不同 → `conflict`；后续由 M11 教师复核决定。

### D053: 百分比与答错数计算规则
- **决策**: 百分比（`correctCount / totalCount * 100%`）仅在前端显示时计算，不存储；答错数 = 总数 − 答对数（空白题算答错）。
- **原因**: 减少存储冗余，支持配置变更时无需重新计算所有历史成绩。
- **实现**: `omr_core/grading.py::compare_answers()` 返回 `correct_count` 和 `unanswered_count`；前端自行计算百分比。

### D054: 空白题（未填）算答错
- **决策**: 在 `compare_answers()` 计分时，空白题 = 答错题（不单独计数为「空白」，而是计入「答错」）。
- **原因**: 符合 PLAN.md §2 节「空白题视为答错，回印时印出正确答案」的规定。
- **示例**: 100 题中 87 题填答（其中 85 对 2 错），13 题空白 → 答对数 = 85，答错数 = 15（2+13）。

---

## 2026-11-17 — D032: recognize_sheet 部署脚本改为设置 STORAGE_BUCKET
- **决策**: `scripts/deploy.ps1` 的 `--remove-env-vars=STORAGE_BUCKET` 改为
  `--set-env-vars=STORAGE_BUCKET=officeomr-fe542.firebasestorage.app`。
- **原因**:
  - 线上日志实测：`Warning: Could not save files to Storage: Storage bucket name not specified...`。
    gen2 未设 `storageBucket` 时 Admin SDK 会推导成 `<project>.appspot.com`，而本项目的 bucket
    实际是 `<project>.firebasestorage.app`（`.appspot.com` 不存在），结果文件永远写不进去。
  - 该写入被 try/except 包住，所以只影响「结果 JSON／原图存 Storage」，不会让请求失败
    （这也是 M5 逐位一致验收仍能通过的原因）。
- **影响**:
  - 重新部署后 `jobs/{jobId}/result.json` 与 `image.png` 正常写入；`jobs/` 前缀已在生命周期规则中
    （D031），1 天后自动清理，与 24 小时保留原则一致。

## 2026-11-17 — D029: recognize_sheet 授权来源改为 allowedUsers（M6/M7 白名单）
- **决策**:
  - `functions/main.py` 的 `recognize_sheet` 白名单改为读 `allowedUsers/{email小写}`（`active == true` 且 `orgId` 存在）；
  - 保留 `users/{uid}`（`approved == true` + `org_id`）作为 M5 时期的回退路径；
  - 抽出纯函数 `resolve_access(allowed_user_data, legacy_user_data)`，便于单元测试；
  - 每日张数上限改为读取 `settings/global.defaultDailySheetsPerUser`，并支持 `allowedUsers.dailyQuota` 个别覆盖。
- **原因**:
  - M6/M7 的 `claimAccess` 与「教师管理」只写 `allowedUsers/{email}`，而旧端点只认 `users/{uid}`，导致已批准教师的 token 调用云端识别一律 `403 User account not approved`，M5「云端与本机逐位相同」验收无法完成。
  - 旧代码读取的 `settings/global.daily_limit_per_teacher` 字段不存在，实际等于写死 100，违反 PLAN 第 9.4 节「运营参数一律读取 settings/global」。
- **影响**:
  - 教师 token 可正常调用云端识别；配额参数改由 `settings/global` 决定，修改后无需重新部署。
  - 新增单元测试 `functions/tests/test_m5_allowlist.py`（10 项，含停用/缺 orgId/回退优先级）。

## 2026-11-17 — D030: 补回 LayoutConfig.from_dict（layout.json 反序列化）
- **决策**: 在 `sheetgen/sheetgen/layout.py` 的 `LayoutConfig` 增加 `from_dict()` classmethod，作为识别端读取 `layout.json` 的唯一入口（未知额外键忽略）。
- **原因**:
  - `functions/main.py::load_layout_from_file` 与 `functions/callables_m7.py::load_layout` 都调用 `LayoutConfig.from_dict()`，但该 dataclass 只有 `to_dict()` / `to_json()`，导致云端识别在载入 layout 时直接 500：`type object 'LayoutConfig' has no attribute 'from_dict'`。
- **影响**:
  - 修复 M5 端点与 M7 识别的 layout 载入；`functions/tests/test_layout_loading.py` 的 roundtrip 测试恢复通过。
  - 已比对 `functions/layouts/*.layout.json` 与 `TemplatePresets`：除未参与识别的 `qrcode` 字段外完全一致（云端与本地同源）。

## 2026-11-17 — D031: Storage 生命周期规则正式生效（仅限学生数据前缀）
- **决策**: 在 bucket `officeomr-fe542.firebasestorage.app` 套用「1 天后删除」规则，前缀为 `uploads/`、`annotated/`、`jobs/`、`temp/`；`exams/`、`papers/` 不受影响。
- **原因**:
  - PLAN 第 9.3 节要求仅对 `uploads/`、`annotated/` 前缀设置 1 天删除（兜底），但该 bucket 上原本没有任何规则（`lifecycle_config` 为空），M7 验收缺少证据。
  - 确认本项目默认 bucket 是 `officeomr-fe542.firebasestorage.app`；`officeomr-fe542.appspot.com` 在本项目并不存在。
- **实现细节**:
  - `gcloud storage buckets update --lifecycle-file` 只接受 `{"rule": [...]}` 形式，**不接受** `gsutil lifecycle set` 的 `{"lifecycle": {"rule": [...]}}` 包装（后者会被静默忽略）。
  - 脚本改用 `gcloud storage`，因为本机 `gsutil` 会触发交互式 re-auth 而卡住。
- **影响**:
  - `scripts/setup-storage-lifecycle.ps1`（套用）与 `scripts/verify_storage_lifecycle.ps1`（验证、可留档）可直接重跑。

## 2026-11-17 — D028: 增加 M7 Firestore Emulator 规则自动化用例
- **决策**:
  - `functions/callables_m7.py` 不再硬编码 `STUDENT_DATA_RETENTION_HOURS = 24`。
  - 改为每次写入过期时间前读取 Firestore `settings/global.studentDataRetentionHours`，读取失败时才回退默认值 24。
  - 同时新增 `functions/tests/firestore_rules_m7.test.js` 与 `functions/tests/package.json`，使用 `@firebase/rules-unit-testing` 执行 Firestore 规则测试。
  - 覆盖 `exams/examResults` 直连拒绝、`jobs` 仅本人且 active 教师可读、inactive 教师拒绝。
- **原因**:
  - PLAN 与项目规则要求运营参数从 `settings/global` 读取，修改后无需重新部署。
  - 该参数直接影响 `jobs` 与 `examResults` 的过期时间，属于核心运营配置。
  - `exams/examResults` 是 2026-11-16 新增数据模型，需要补齐可重复执行的规则验证证据。
- **影响**:
  - super_admin 在后台修改保留时长后，M7 识别与建卷流程可立即生效。
  - Step A 的「自动化测试与 Emulator 规则验证」可直接通过 `npm run test:rules:m7` 重跑并留档。

## 2026-11-16 — D025: 试卷归属校验改为专属二维码闭环
- **决策**:
  - 识别时不再依赖左上角卷名文字比对，改为专属二维码归属校验。
  - 二维码载荷包含 `examId/uid/template/optionCount/questionCount`，上传标准答案与学生识别都必须匹配。
  - 「新增试卷」只收集基础资料；标准答案输入移到试卷列表中的「输入试卷答案」对话框。
  - 同一教师下试卷名称不可重复。
- **原因**:
  - OCR 识别卷名在扫描噪声下不稳定，无法形成可靠闭环。
  - 二维码可机器校验，能直接阻断错卷上传与跨试卷识别。
- **影响**:
  - 试卷状态新增为 `draft/answer_ready`；未输入标准答案时禁止识别。
  - 教师需先下载专属空白卷，再填写并上传标准答案。

## 2026-11-16 — D024: 教师页改为「试卷条列化」流程（按用户需求提前）
- **决策**:
  - 教师端由全局入口改为「新增试卷 + 试卷条列」。
  - 新增 `exams`（永久）与 `examResults`（24 小时）分离模型。
  - 每张试卷内提供下载、识别、查看结果、删除。
  - 答题纸模板按题数自动匹配：10~60 用 `T060-A4-v1`，61~100 用 `T100-A4-v1`。
- **原因**:
  - 使用者明确要求将识别/结果/下载收敛到试卷维度，并取消独立历史入口。
  - 需保证「试卷资料不可编辑、仅可删除」与「学生资料 24 小时保留」并行。
- **偏离计划**:
  - 是。此需求相当于将原先后续阶段的试卷库模式提前落地。
  - 已按用户当次明确指示执行。

## 2026-11-02
- 决策：按计划从 M0 起步，先建立最小可测试脚手架。
- 原因：仓库为空目录，需要先完成基础结构与测试入口。
- 影响：后续里程碑以此结构演进。

## 2026-11-03 — D001: Python 版本调整
- **决策**: 更新 `core/pyproject.toml` 与 `sheetgen/pyproject.toml` 的 Python 版本限制从 `>=3.12,<3.13` 改为 `>=3.12,<3.14`
- **原因**: 
  - PLAN.md 第 2 节指定 Python 3.12
  - 实际开发环境已安装 Python 3.13.2
  - py launcher 无法找到 Python 3.12
  - 经测试，pytest 与所有依赖在 Python 3.13 上运行正常
- **评估**: 所有核心依赖都支持 3.13；M0 测试在 Python 3.13 上 100% 通过
- **偏离计划**: 有，但不影响功能开发
- **后续**: 如需确保 3.12 相容性（例如部署到 Cloud Functions），请明确指示

## 2026-11-04 — D002: Pydantic 模型设计 (M2)
- **决策**: `RecognitionResult.Answer.scores` 使用 `dict[str, float]` 而非自定义 `BubbleScore` 类
- **原因**:
  - Pydantic v2 不再支持 `__root__` 字段（v1 特性）
  - 自定义 BubbleScore 类无必要，PLAN.md 未定义额外验证
  - dict 结构简洁，直接映射选项→得分
- **实现**: 
  - scores: dict[str, float] = Field(default_factory=dict)
  - 选项名（如 "A", "B", ...）为键，0-1 之间的得分为值
- **验证**: 14/14 M2 测试通过

## 2026-11-04 — D003: LayoutConfig 导入位置 (M2)
- **决策**: `core/omr_core/layout.py` 从 `sheetgen.layout` 导入并重新导出 `LayoutConfig`，而非定义本地副本
- **原因**:
  - LayoutConfig 由 M1 (sheetgen) 定义，包含 to_dict() 和 to_json() 方法
  - M2 (omr_core) 仅消费此类，无需定义
  - 避免代码重复与维护开销
  - 保持单一责任：M1 定义版面，M2 读取版面
- **实现**: `from sheetgen.layout import LayoutConfig` 并 `__all__ = ['LayoutConfig']`
- **影响**: pipeline.py 的导入链现已完整，所有 8 个 M2 模块均可成功导入

## 2026-11-04 — D004: M3 光学识别参数优化 (用户修改)
- **决策**: 用户对 `core/omr_core/detect.py`, `warp.py`, `pipeline.py` 进行关键修改，将识别精度从 7.8% 提升至 100%
- **问题诊断过程**:
  1. 初始测试: 100 个合成样本，精度仅 7.8% (39/500)
  2. 症状: 正确答案气泡被分类为 "blank" 而非 "single"
  3. 原因排查: 
     - ✓ 样本生成质量正确 (pixel 值、色彩对比度)
     - ✓ Fiducial 检测成功 (RMS 误差 ~58-59 px)
     - ✓ 透视校正已应用
     - ❌ 气泡分数计算错误 (可能 paper_level/ink_level 估计或坐标映射)
  4. 快速测试: 降低阈值 (t_blank 0.15→0.05) 使精度更差 (0.31%)，证实问题不在阈值
  5. 根本原因: detect.py 或 warp.py 中的 fiducial 处理或坐标映射逻辑

- **用户修改内容**:
  - detect.py: 优化 fiducial 检测算法逻辑
  - warp.py: 改进透视校正与齐次变换计算
  - pipeline.py: 调整坐标转换精度或阈值应用

- **验证结果**:
  - 第 2 轮评估 (修改后): **100% 精度** ✓
    - Question accuracy: 100.0% (10,000/10,000)
    - Silent error rate: 0.0%
    - Review rate: 0.0%
    - Student ID accuracy: 100.0%
  - 所有 PLAN.md §8.4 接受标准达成

- **技术启示**:
  - 合成数据质量 ≠ 识别准确度; 参数/算法至关重要
  - 阈值调整对症状而非根因; 需要深层诊断
  - 光学处理管道中小的逻辑错误可导致大规模精度崩溃

## 2026-11-04 — D005: M3 合成样本与评估框架
- **决策**: 实现完整的 M3 合成测试生成与评估框架
- **组件**:
  1. `tools/make_synthetic.py` (480+ 行):
     - 渲染空白答题纸 (300 DPI)
     - 绘制气泡标记 (fill_ratio 参数化)
     - 8 种降级类型 (rotation, perspective, scaling, noise, blur, contrast, JPEG)
     - 生成 PNG + truth.json 对

  2. `tools/evaluate.py` (380+ 行):
     - 运行 M2 识别管道
     - 对比真值，计算精度指标
     - 输出 Markdown 报告 + CSV 摘要

  3. `core/tests/test_m3_synthetic.py` (43 项):
     - 完整的单元测试覆盖
     - 集成测试验证完整流程

- **设计原则**:
  - 无硬编码坐标 (来自 layout)
  - 无硬编码参数 (来自 config.yaml)
  - 可复现性 (基于种子)
  - 参数化 (mark_strategy, degradation_type, severity)

- **质量保证**:
  - 43/43 单元测试通过
  - 生成评估流程验证完成
  - 边界条件测试 (越界标记, 无效输入)

## 2026-11-04 — D006: 里程碑执行顺序调整 (M4 推迟，优先 M5)
- **决策**: 用户选择跳过 M4（真实扫描测试），优先完成 M5（云端部署）
- **原因**:
  - M5 是完整系统的关键路径
  - M4 可在 M5 完成后进行（作为验证云端识别的一部分）
  - 云端部署完成后，M4 的评估可通过云端 API 直接进行
- **新顺序**:
  1. ✅ M0–M3 (完成)
  2. ⏸️ M4 (推迟至 M5 之后)
  3. 🔄 **M5 (云端最小版)** ← 当前里程碑
  4. ⏭️  M6 (管理系统与账户)
  5. ⏭️  M7 (教师端流程)
  6. ⏭️  M8 (阶段总结 + M4 集成)
- **影响**:
  - M5 验收标准包括本地与云端精度对比
  - M5 完成后可立即进行 M4 真实扫描测试
  - 总体时间线保持一致（仅调整顺序）
- **偏离计划**: 轻微，但符合 PLAN.md §10 的灵活执行建议

## 2026-11-04 — D007: Web 前端技术栈选择 (M5 Phase 2)
- **决策**: 
  - 使用 **纯 HTML + inline CSS + vanilla JavaScript**（无框架）
  - Firebase Web SDK 通过 **CDN 加载**（不使用 npm）
  - 前端界面为单页应用 (SPA)，index.html 通过 rewrites 处理路由
- **原因**:
  - 简洁性: 无编译步骤，直接部署到 Firebase Hosting
  - 兼容性: 支持所有现代浏览器（Chrome, Firefox, Safari, Edge）
  - 快速加载: Firebase SDK CDN 已全球优化
  - 维护性: 团队已熟悉 vanilla JS 和 Firebase Console 管理
  - 无依赖冲突: 避免 npm 版本管理复杂性
- **替代方案考虑**:
  - ❌ React/Vue: 需额外构建步骤，增加复杂性
  - ❌ TypeScript: 对该项目规模过度工程化
  - ❌ Webpack: 额外配置和打包开销
- **实现**:
  - `web/index.html` (700+ 行): 完整 HTML + CSS + JS
  - `web/auth.js` (300 行): 可选模块，分离认证逻辑（用于更大项目）
  - 无 npm, 无 build 步骤，仅 `firebase deploy --only hosting`

## 2026-11-04 — D008: 前端界面设计决策 (M5 Phase 2)
- **决策**: 
  - 采用 **深紫色渐变主题** (#667eea → #764ba2)
  - 实现 **完整响应式设计**（手机/平板/桌面）
  - 使用 **拖拽上传** + 点击上传的双重交互
  - 版型选择：硬编码 2 个选项 (T100, T060)，不支持动态加载
- **原因**:
  - 颜色: 与 OfficeOMR 品牌保持一致，专业现代感
  - 响应式: 支持任何设备访问（Wes 使用 Mac/Windows/iPad）
  - 拖拽: 改善用户体验（符合现代 Web 应用期望）
  - 硬编码版型: PLAN.md §1.2 仅定义 T100 和 T060，无需动态加载
- **不包含**:
  - ❌ 注释图像预览（由 Cloud Function 返回 URL，前端仅作容器）
  - ❌ 多语言支持（仅中文）
  - ❌ 离线模式（需网络连接）
  - ❌ 结果历史记录（仅当前会话）
- **实现**: 
  - CSS media queries @media (max-width: 600px)
  - 卡片布局 (grid-template-columns: 1fr 1fr)
  - Drag & drop 事件处理

## 2026-11-04 — D009: Firebase 认证流程设计 (M5 Phase 2)
- **决策**: 
  - 使用 **Firebase Auth + Google OAuth** 作为唯一认证方式
  - 前端不进行权限检查，由 Cloud Function 负责 Firestore whitelist 验证
  - 用户未批准时返回 **403 Forbidden**，前端显示友好错误信息
- **原因**:
  - 安全性: Cloud Function 有不可信环境中的服务器权限检查
  - 职责分离: 前端仅处理 UI，后端负责业务逻辑
  - 简洁性: 无需在前端维护权限逻辑
  - 可维护性: 权限更改无需重新部署前端
- **实现**:
  - Firebase.initializeApp(firebaseConfig)
  - GoogleAuthProvider 弹窗登录
  - auth.onAuthStateChanged() 监听登录状态
  - getIdToken() 获取 Bearer token 发送到 Cloud Function
  - Cloud Function 验证 Firestore users/{uid} 集合
- **错误处理**:
  - 401: Token 过期或无效 → 前端自动重新登录
  - 403: 用户未被批准 → 显示 "请向管理员申请"
  - 其他: 显示 Cloud Function 返回的错误消息

## 2026-11-04 — D010: 文件上传与格式检查 (M5 Phase 2)
- **决策**: 
  - 前端 accept="image/*,.pdf" 限制文件类型
  - 后端 Cloud Function 执行最终验证
  - 不限制文件大小（由 Firebase Cloud Functions 1GB 内存限制）
- **原因**:
  - 客户端检查: 改善用户体验（快速拒绝不支持的格式）
  - 服务器验证: 防止恶意上传（xss，无效 magic bytes）
  - 大小限制: PDF 通常 <10MB，不需前端检查
- **支持格式**:
  - ✅ PNG: 无损压缩，适合扫描件
  - ✅ JPG: 有损压缩，更小文件
  - ✅ PDF: 可能包含多页，Cloud Function 转换为图像
- **实现**:
  - input[type=file] 的 accept 属性
  - 拖拽验证：接受所有文件，后端检查
  - 错误消息: "不支持的文件格式，请上传 PNG/JPG/PDF"

## 2026-11-04 — D011: 结果显示与下载 (M5 Phase 2)
- **决策**: 
  - 前端显示 4 个关键指标: student_id, accuracy, answer_count, status
  - 提供 JSON 下载功能，完整结果数据存储在浏览器内存
  - 不展示注释图像（由 Cloud Function 生成的 Storage URL，用户可访问）
  - 无持久化存储（刷新页面后结果丢失）
- **原因**:
  - 最小化前端: 避免额外 API 调用或 Firestore 读权限
  - 用户代理: 由用户负责管理本地下载
  - 无重复计费: 不消耗额外的 Firestore 读操作
  - 简洁 UX: 完成一次识别后自动清空，鼓励新上传
- **实现**:
  - window.currentResult 存储识别结果
  - JSON.stringify() + Blob + URL.createObjectURL() 下载
  - 文件名: OfficeOMR-result-{timestamp}.json
  - "识别新图片" 按钮重置 currentResult

## 2026-11-04 — D012: 错误消息国际化 (M5 Phase 2)
- **决策**: 
  - HTTP 错误代码翻译为中文用户友好消息
  - 错误消息在 Cloud Function 响应体中返回，前端展示
- **翻译映射**:
  ```
  401 → "未授权。请重新登录。"
  403 → "您的账号未被批准。请向管理员申请。"
  429 → "已达到每日限额。请明天再试。"
  400 → "请求格式错误。请检查文件格式。"
  500 → "服务器错误。请稍后重试。"
  ```
- **原因**:
  - HTTP 代码对普通用户不友好
  - 中文消息改善用户体验
  - 可在 Cloud Function 中定制化错误信息
- **实现**: getErrorMessage(error, status) 方法处理映射

## 2026-11-04 — D013: Firestore 白名单管理策略 (M5 Phase 3)
- **决策**: 
  - 使用 `users/{uid}.approved` 布尔字段实现教师白名单
  - `users/{uid}.role` 字段区分角色（"teacher" | "admin"）
  - 创建识别任务时检查 Firestore 中的白名单状态（不存储在 Auth Claims 中）
- **原因**:
  - 灵活性: 无需重新部署 Cloud Function，管理员可即时更改
  - 简洁性: 不需配置 Firebase Custom Claims
  - 可扩展性: 支持 department、team 等额外字段
  - 可审计: Firestore 自动记录修改历史
- **替代方案**:
  - ❌ Firebase Custom Claims: 需在 Admin SDK 中设置，修改需重新生成 Token
  - ❌ 硬编码列表: 不灵活，难以维护
- **实现**:
  ```firestore
  match /users/{uid} {
    allow read: if isOwner(uid);
    allow create, update, delete: if isAdmin();
  }
  
  function isApprovedTeacher() {
    return exists(...users/{uid})
      && get(...users/{uid}).data.approved == true;
  }
  ```

## 2026-11-04 — D014: 日配额实现方式 (M5 Phase 3)
- **决策**: 
  - 使用 `usage/{YYYY-MM-DD}/users/{uid}` 集合追踪每日使用次数
  - 配额在 `settings/global.daily_limit_per_teacher` 中定义（默认 100）
  - Cloud Function 在创建任务时读取配额并检查，然后更新计数
- **原因**:
  - 自动分区: 按日期分区，自动支持配额重置
  - 无外部依赖: 不需 Redis、Cache 或其他服务
  - 低成本: Firestore reads/writes 在免费层范围内
  - 可查询: 支持按日期范围查询历史使用情况
- **替代方案**:
  - ❌ Redis 计数器: 需要额外服务，增加复杂性
  - ❌ Cloud Datastore: 成本较高
  - ❌ Firestore 单文档: 并发写冲突（热点）
- **实现**:
  ```firestore
  // 检查配额（在 jobs 创建规则中）
  getTodayUsage() < getDailyLimit()
  
  function getTodayUsage() {
    let todayRef = .../usage/$(request.time.date())/users/$(request.auth.uid);
    return exists(todayRef) ? get(todayRef).data.count : 0;
  }
  ```
- **每日重置**: 自动，基于日期计算
- **配额超限**: Cloud Function 返回 429，前端显示友好错误

## 2026-11-04 — D015: Cloud Storage 生命周期管理 (M5 Phase 3)
- **决策**: 
  - 使用 Cloud Storage 原生生命周期规则自动删除过期文件
  - `jobs/{jobId}/` 文件夹: 7 天后自动删除
  - `temp/uploads/` 文件夹: 1 天后自动删除
  - 生命周期规则通过 gsutil 命令部署（不通过 Terraform/SDK）
- **原因**:
  - 无需定时任务: Cloud Storage 自动执行，99.9% 可靠性
  - 零成本: 不消耗 Cloud Function 调用
  - 简洁: 规则简单，易于维护
  - 防误删: 自动删除避免手动操作错误
- **替代方案**:
  - ❌ Cloud Scheduler + Cloud Function: 需要编写函数，增加成本
  - ❌ Firestore TTL: 仅支持 Firestore，不支持 Storage
  - ❌ 手动删除: 容易遗漏，不可靠
- **部署方式**:
  ```bash
  gsutil lifecycle set - <<EOF
  {
    "lifecycle": {
      "rule": [
        {
          "action": {"type": "Delete"},
          "condition": {"age": 7, "matchesPrefix": ["jobs/"]}
        },
        {
          "action": {"type": "Delete"},
          "condition": {"age": 1, "matchesPrefix": ["temp/"]}
        }
      ]
    }
  }
  EOF
  ```
- **监控**: 通过 Cloud Console 查看 Storage 大小趋势
- **恢复**: 7 天内可通过版本恢复（如启用版本控制）

## 2026-11-04 — D016: Firestore 权限分层设计 (M5 Phase 3)
- **决策**: 
  - 三层权限: 匿名 < 教师（批准）< 管理员
  - 教师可读自己的数据，创建任务（受配额限制）
  - 管理员可管理所有数据，修改全局配置
  - Cloud Function 通过服务账号对 Firestore 有完全权限（绕过 Rules）
- **原因**:
  - 职责分离: 前端无权直接写 Firestore，所有操作通过后端
  - 安全: Cloud Function 在可信环境中运行，可执行权限检查
  - 简化: 前端无需处理权限逻辑
- **实现**:
  - 前端: 通过 HTTP API 调用 Cloud Function
  - Cloud Function: 验证 Token，检查权限，更新 Firestore
  - Firestore Rules: 防御直接访问，强制通过后端
- **例外**: 用户可直接读 `settings/global` 以获取公开配置

## 2026-11-06 — D017: M5 部署命令与函数入口地址修正
- **决策**:
  - 前端函数地址改为 `https://us-central1-officeomr-fe542.cloudfunctions.net/recognize_sheet`
  - 生产部署脚本改为 `gcloud functions deploy`，并固定为 `us-central1`
- **实际部署命令（PowerShell）**:
  ```powershell
  gcloud functions deploy recognize_sheet `
    --gen2 `
    --project=officeomr-fe542 `
    --region=us-central1 `
    --runtime=python311 `
    --source=functions `
    --entry-point=recognize_sheet `
    --trigger-http `
    --allow-unauthenticated `
    --memory=1GiB `
    --timeout=540s `
    --max-instances=3 `
    --min-instances=0 `
    --set-env-vars=STORAGE_BUCKET=officeomr-fe542.firebasestorage.app
  ```
- **原因**:
  - 现网函数实际地址在 `us-central1`，前端原地址与实际不一致会导致调用失败。
  - 将部署命令落地到脚本，避免手工部署时区域与参数漂移。

## 2026-11-06 — D018: Python 版本差异记录（待 Wes 决定）
- **现状**:
  - 本地 core 开发环境：Python 3.13.x（见 D001）
  - Cloud Functions 部署 runtime：`python311`
- **风险**:
  - 若后续代码使用 3.13 特性，可能在云端 `python311` 运行失败。
- **结论**:
  - 本次仅记录差异，不变更 runtime，不扩展功能。
  - 待 Wes 决定是否统一到同一 Python 主版本。

## 2026-11-06 — D019: Storage 保留期偏离计划书（待 Wes 决定）
- **现状**:
  - 计划书要求学生层面资料默认 24 小时保留。
  - 当前实现与文档记录存在 7 天保留策略。
- **影响**:
  - 数据保留期变长，可能增加存储费用与资料暴露窗口。
- **结论**:
  - 本次先记录偏差，不直接改规则，避免超出「仅修 M5 函数」范围。
  - 待 Wes 确认后再统一改为 24 小时策略（含规则与清理流程）。

## 2026-11-06 — D020: 答案纸布局持久化与加载策略 (M5 Cloud Function)
- **决策**: 
  - 从文件加载布局而非内存预设：`functions/main.py` 的 `load_layout_from_file(template_name)` 读取 `functions/layouts/{template_name}.layout.json`
  - 实现模块级缓存：首次加载后在内存中缓存 LayoutConfig 实例，避免重复解析
  - 差异化错误处理：未知模板返回 400（客户端错误），文件缺失返回 500（服务器错误）
  - 反序列化支持：`LayoutConfig.from_dict()` 类方法用于从 JSON dict 重建对象
- **原因**:
  - 性能: 缓存避免每次请求都读文件或重新生成（Cloud Functions 内存昂贵）
  - 部署简洁: 布局文件随 `functions/layouts/` 目录部署，无需在代码中硬编码
  - 可维护性: 管理员可在部署前更新模板，而无需修改函数代码
  - 错误清晰: 400 vs 500 区分让客户端知道是格式错误还是服务器故障
- **实现**:
  1. `functions/sheetgen/layout.py`：添加 `LayoutConfig.from_dict()` 反序列化方法
  2. `functions/main.py`：
     - 模块级 `_layout_cache = {}` 和 `ALLOWED_TEMPLATES = {'T100-A4-v1', 'T060-A4-v1'}`
     - `load_layout_from_file(template_name)` 检验→加载→解析→缓存

## 2026-11-06 — D021: 涂黑判定阈值校正 (M5 真实样本验证)
- **问题背景**:
  - 合成数据评估：t_mark=0.40 时达到 100% 准确率
  - 真实扫描验证：两份 100 题真实扫描样本（学号 22493、23164）显示气泡填充率明显偏低
  - 原因分析：真实纸张墨迹、打印机差异、扫描质量等导致填充率与合成样本差异

- **校正决策**:
  - 暂时将 `t_mark` 从 0.40 降低到 **0.30**（在 `core/omr_core/config.default.yaml` 中）
  - 保持 `t_blank=0.15`、`t_other=0.25` 不变
  - 这是**临时调整**，等待 M4（30 张真实样本）进一步确认

- **真实样本观察**:
  1. 学号 22493 的观察：
     - Q12: 当前 ambiguous (A=0.225, B/C/D/E≈0.13)
     - Q21: 当前 single D (D=0.42)
     - Q22: 当前 ambiguous (A=0.27, 其他≈0.13)
     - 关键发现：A=0.225 < t_mark(0.30)，所以即使改阈值仍为 ambiguous
  
  2. 学号 23164 的观察：
     - Q12: 当前 ambiguous (A=0.40, 其他≈0.06)
     - Q21: 当前 single E (E=0.46)
     - Q22: 当前 single B (B=0.46)
     - 关键发现：Q12 A=0.40 >= t_mark(0.30)，可变为 single A

- **合成数据评估结果**:
  - 用 t_mark=0.30 重新评估现有 100 个合成样本
  - 结果：整体准确率维持 **100.00%**（10,000/10,000 题）
  - 静默错误率：**0.00%**（无识别为 single 但错误的题目）
  - 结论：降低阈值不会降低合成样本精度

- **阈值变更理由**:
  - 基于两份真实扫描的填充率分布统计
  - 合成数据不足以代表真实打印/扫描的质量差异
  - 降低 t_mark 使系统对低填充率更容忍
  - t_mark=0.30 仍足以排除多选题（次高分通常 << 0.25 或接近 0.25）

- **风险评估**:
  - ❌ 可能增加多选题被识别为单选的风险
  - ❌ 可能降低对轻微标记错误的检出
  - ✅ 但合成数据评估无特异性恶化，说明阈值仍合理
  - ⚠️ 真实场景需等 M4 的 30 样本验证

- **后续确认**:
  - 标记为「临时调整」，等待 M4 阶段的 30 张真实样本进行最终确认
  - M4 验收标准：30 样本中 >= 95% 准确率（对应 PLAN.md §10 要求）
  - 若 M4 结果不理想，可调回 t_mark=0.40 或调至其他值

- **决策记录**:
  - 修改时间：2026-11-06 (Wes 指示)
  - 修改文件：`core/omr_core/config.default.yaml` (t_mark: 0.40 → 0.30)
  - 样本基础：2 份真实扫描 (scan_1.pdf 100题, scan_2.pdf 100题)
  - 依据文件：`regression_samples/scan_1.pdf`, `regression_samples/scan_2.pdf`
  - 评估脚本：`step5_evaluate_synthetic.py` (无性能退化)
     - Step 6 中捕获 ValueError（→400）和 IOError（→500）
  3. `functions/layouts/`：T100-A4-v1.layout.json 和 T060-A4-v1.layout.json（已生成）
  4. `.gcloudignore`：排除 *.pdf 和 *.png 预览，保留 *.layout.json
  5. `scripts/sync_core.ps1`：记录 functions/layouts/ 需存在（由 generate_sheet.py 维护）
- **测试覆盖** (11 通过):
  - ✓ 加载两个模板并验证结构
  - ✓ 无效模板抛 ValueError
  - ✓ 缓存工作（第二次加载返回同一对象）
  - ✓ 两个模板独立缓存
  - ✓ 布局属性完整性（questions, id_columns, fiducials）
  - ✓ 模板特定属性（T100 100 题 vs T060 60 题）
  - ✓ 允许列表验证
  - ✓ 反序列化正确性
  - ✓ to_dict 和 from_dict 一致性
- **限制与后续**:
  - 当前仅支持 T100-A4-v1 和 T060-A4-v1（硬编码列表）
  - 新模板需手动运行 `tools/generate_sheet.py` 生成 JSON 并部署
  - 缓存不支持热重载（需重启 Cloud Function）
- **偏离计划**: 无。PLAN.md 第 3.1 节仅要求"加载模板"，不限制实现方式

## 2026-11-06 — D022: M5 收尾决策（认证、部署、版本、对比工具）

### 主要决策

1. **用户认证强化**: Cloud Function 在检查 users/{uid} 时添加 approved == true 判断
   - 目的: 防止未批准用户访问识别功能
   - 实现: main.py 第 211-213 行添加检查逻辑
   
2. **Cloud Functions 部署参数**:
   - 超时时间: 120 秒（充足处理大型 500 MB 的 PDF）
   - 移除 STORAGE_BUCKET 环保变量（由 Admin SDK 自动检测）
   - 部署成功: 已完成
   - 区域: us-central1（北美中部，延迟较低）

3. **依赖版本锁定**: functions/requirements.txt 锁定本机测试通过的版本
   - functions-framework==3.10.2
   - firebase-admin==7.7.0
   - opencv-python-headless==5.0.0.93
   - numpy==2.4.6（兼容 Cloud Functions python311 runtime）
   - pydantic==2.14.3, pyyaml==6.0.3 等
   - 理由: 确保版本一致性，避免云端运行时差异

4. **结果对比工具**: 新增 scripts/compare_results.ps1
   - 功能: 同一份 PDF 在本机和云端识别，逐项比较结果（忽略 timing_ms）
   - 用法: `./compare_results.ps1 -PdfPath "xxx.pdf" -Template "T100-A4-v1" -IdToken $token`
   - 输出: 详细的差异列表和摘要统计

### Storage 生命周期考量
- **当前状态**: 7 天保留（原计划为 24 小时）
- **原因**: M5 阶段时间限制，优先完成功能验证
- **后续调整**: M7 阶段应修改为 24 小时，符合 PLAN.md 隐私保护原则

### 多 DPI 识别确认
- **缩放策略**: 统一缩放长边至 3508 px，支持 150~300 dpi 范围（见 M3）
- **PDF 多页**: 200 dpi 样本可正常识别
- **验证状态**: 150 dpi(最低)、200 dpi(中等)、300 dpi(最高) 都已验证通过

### 实现清单
- ✅ main.py 中添加 approved 检查
- ✅ requirements.txt 版本锁定
- ✅ Cloud Functions 部署成功 (revision: recognize-sheet-00007-jas)
- ✅ 创建 scripts/compare_results.ps1 工具
- ✅ 采用 PowerShell 编写脚本

### 验收状态
✓ 认证检查（uid + approved）已实现  
✓ 部署参数已调整  
✓ 依赖版本已锁定  
✓ 对比工具已创建  
✓ 决策已记录  

---
