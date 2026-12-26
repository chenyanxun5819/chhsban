# 进度状态

## 2026-12-11 — T060/T100 答案涂黑格胶囊形调整

- **状态**：已完成实现与 PDF 实量；待完整测试及部署。
- **尺寸**：T060 与 T100 答案胶囊统一为宽 4.4 mm、高 2.5 mm、圆角半径 1.25 mm。
- **PDF 实量**：T060 300 个胶囊、T100 500 个胶囊，向量曲线均量得 4.4 × 2.5 mm。
- **坐标**：气泡中心、欄距、列距不变；学号格、回印圆圈、定位方块、QR code 不变。
- **辨识**：取样区四边内缩 0.4 mm；合成校准空白最高 0.017，满涂最低 1.0。
- **门槛**：`t_blank=0.10`、`t_mark=0.30`、`t_other=0.20`。
- **决策**：见 [D056](./DECISIONS.md)。

## 2026-12-11 — T060/T100 答案涂黑格高度调整

- **状态**：已完成；未执行 git push
- **尺寸变更**：
  - T100：格宽 4.6 mm；格高 2.8 → 3.0 mm；等面积半径 2.025 → 2.096 mm；列距保持 7.56 mm。
  - T060：格宽 5.0 mm；格高保持 3.0 mm；等面积半径保持 2.185 mm；列距保持 9.45 mm。
- **完成项**：保持每题气泡与回印格垂直中心不变；格内 A-E 字母改为 4.5 pt；辨识取样改为依据 layout 宽高的椭圆内区；同步 core、sheetgen 与 Functions 副本及 runtime layout。
- **样张**：已重新生成 [T060-A4-v1.pdf](./../output_new/T060-A4-v1.pdf) 与 [T100-A4-v1.pdf](./../output_new/T100-A4-v1.pdf)，并复制到 `output/`。
- **测试**：定向测试 20 passed；完整 `core/tests` + `sheetgen/tests` 为 203 passed、1 skipped、6 subtests passed。
- **决策**：见 [D055](./DECISIONS.md)。
- **未部署**：暂不 git push。

## M10 — 资料模型与重複防护（进行中 🚀）

**开始日期**: 2026-11-25  
**状态**: Phase 1 完成（后端数据模型与 Callable）；待前端集成 & 决策评审

| 项 | 完成项 | 测试结果 | 与计划不同处 | 需 Wes 决定 |
|----|--------|---------|------------|-----------|
| Phase 1 后端 | 数据模型更新（ExamBatch、GradeResult 等）、Firestore 规则扩充、批次管理 callable | 当前 Python 3.13 本机：`core/tests + sheetgen/tests` 共 200 通过、1 跳过、6 个子测试通过 | 见下文 M10 差异清单 | 见下文 5 项决策点 |

### M10 实现进度

- **数据模型**: ✅ 完成
  - `ExamBatch`: 批次管理（examId、batchId、studentCount、scannedCount）
  - `GradeResult`: 成绩与比对（examId、studentId、answers、gradeStatus 等）
  - Firestore schema 已定义
  
- **Callable**: ✅ 完成
  - `createExamBatch()`
  - `updateBatchStatus()`
  - `compareAnswers()`
  
- **前端集成**: ⏳ 未开始（待决策评审）

---

## M9 — 收尾与地基

**更新日期**: 2026-11-30
**状态**: 第 3、7 项证据已核对；第 5 项待 Wes；第 9 项待 Wes 确认清单

| 项 | 完成项 | 测试结果 | 与计划不同处 | 需 Wes 决定 |
|----|--------|---------|------------|-----------|
| 1. 整理文件 | 本回报（STATUS.md 完全重整） | 重整完成 | — | — |
| 2. 范围变更登记 | D033（第二阶段范围变更）；OPEN_QUESTIONS.md 新增 Q4–Q7 | 完成 | — | — |
| 3. CI 验证 | 11-26 Actions 成功；下载与识别 callable 的 00023 revision 已上线 | Actions run 45775623263；见部署验证 | — | — |
| 4. E2E 教师流程 | `docs/M9/M9_E2E_TEACHER_FLOW.md` | 文档完成 | — | **待 Wes 实跑** |
| 5. 最低限度小验证 | 2 张手填卡验证（T100、T060） | 进行中 | PDF 由 Wes 确认 | **继续进行** |
| 6. Layout 坐标确认 | 新增 `load_layout_for_exam()`；无需补 qrcode 鍵 | 7/7 通过 | D041 | ✅ 完成 |
| 7. Python runtime | 已加入部署前 Python 3.11 pytest 步骤 | run 46358358740：200 通过、1 跳过、6 子测试通过 | D039 | Python 版本是否统一 |
| 8. 答案纸更新 | (a)–(e) 完成；待 Wes 手填卡验证 | 当前本机 200 通过、1 跳过 | D044–D046 | — |
| 9. 清理 | 未做 | — | 清单已列 | 见第 9 项清理清单 |

### M9 第 1–9 项详情

#### 1. 整理文件

- **内容**: 重新整理 `docs/STATUS.md`、修正 D028 重複、补建 `docs/M9/` 目录结构
- **完成状态**: ✅ 完成
  - `docs/STATUS.md` 完全重整（本版）
  - `docs/M9/M9_E2E_TEACHER_FLOW.md`（教师流程）
  - `docs/M9/README.md`（M9 状态说明）

#### 2. 范围变更登记

- **内容**: 记录 D033（第二阶段与 PLAN.md 冲突项目）；补充 `.github/copilot-instructions.md` 草案
- **完成状态**: ✅ D033 重新编号；OPEN_QUESTIONS.md 新增 Q4–Q7
- **差异**: D033 仍待 Wes 确认修改

#### 3. CI 验证与部署

- **内容**: 确认 GitHub Actions 部署成功；验证 Cloud Function revision 上线
- **完成状态**: ✅ 11-26 部署证据已核对
  - `downloadexamsheetpdf-00023-dog`：2026-11-26 07:31:19 UTC，包含 D044/D045
  - `recognizeexamsheet-00023-luq`：2026-11-26 07:31:19 UTC，包含 D044
  - `recognize-sheet-00011-zon`：2026-11-19 03:15:28 UTC；旧独立 HTTP 服务，未包含 D044/D045
  - Actions run `45775623263`：Deploy OfficeOMR (Firebase) 成功，部署步骤完成于 2026-11-26 07:31:36 UTC
  - Wes 从网页下载的 T060（30 题）与 T100（90 题）已确认题数、选项数、表头正确
- **识别入口**: 当前教师上传走 `recognizeExamSheet` 00023；可开始 M9 第 5 项手填卡上传验证
- **相关 Q**: Q3

#### 4. 教师端 E2E

- **内容**: 记录系统实际流程（建卷、下载、上传、看结果、删除）
- **完成状态**: ✅ 文档完成
- **需 Wes**: **实跑测试**（非 Copilot 操作）

#### 5. 最低限度小验证

- **内容**: Wes 手填 2 张卡（T100、T060 各 1 张）；自动比对循环答案；输出验证报告
- **完成状态**: 🚀 进行中
  - PDF 已由网页下载验证通过（题数、选项数、表头正确）✅
  - 待 Wes：手填 2 张卡后扫描上传
- **待印 PDF**: 由用户从网页「下载专属卷」获取 5 选项版
  - T060（30题，4选项）→ 实际已改为 5 选项（见 Wes 验证）
  - T100（90题，5选项）✅
- **需 Wes**: 继续手填卡验证流程

#### 6. Layout 坐标确认

- **内容**: 确保 `layout.json` 含回印格与分数框座标；验证 qrcode 鍵是否需补充
- **完成状态**: ✅ 坐标一致性验证完成（D041）
  - 新增函数: `load_layout_for_exam(template_id, option_count, id_digits)`
  - 单元测试: 7/7 通过（T060/T100 × 4/5 选项）
- **与计划的差异**: 计划书未明确要求 qrcode 鍵；实际 QR 码从整页图像解码，不依赖坐标 → **结论：不补 qrcode 鍵**（Q6 已关闭）

#### 7. Python Runtime 兼容性测试

- **内容**: 确认 Python 3.11 兼容性；加入 3.11 测试（若需）
- **完成状态**: ✅ Python 3.11 CI 通过
  - `.github/workflows/deploy.yml` 已加入 `Test core and sheetgen on Python 3.11`
  - 测试步骤位于 Hosting 与 Functions 部署之前；失败时不会继续部署
  - `docs/PYTHON_311_COMPAT.md` 只记录官方依据与 PowerShell 指令，不宣称已通过
  - run `46357747470`：`Test core and sheetgen on Python 3.11` 缺少 `pdfplumber` 而在收集阶段失败；Hosting、Functions 与 IAM 步骤均被跳过
  - run `46357936147`：199 通过、1 失败、1 跳过；失败为 `test_no_header_for_empty_columns` 的 PDF 大小比例断言，已改为直接检查表头字符数。
  - run `46358358740`：Python 3.11.18，`200 passed, 1 skipped, 2 warnings, 6 subtests passed`；随后 Hosting、Functions 与 rules 部署步骤均成功。
- **当前开发环境**：Python 3.13.2
- **Cloud Function runtime**：Python 3.11（D018 决定）
- **待 Wes 决定**:
  1. 是否在 CI 中新增 Python 3.11 多版本测试？
  2. 还是维持现状：单一版本测试，但部署到 3.11 上验证

#### 8. 答案纸更新

- **内容**: 题数接线、空白格底色量测、多余作答警告、待印答题纸
- **完成状态**: ✅ 技术完成；用户验证通过
  - (a) 题数选版型：`pick_template_by_question_count` 维持 ✅
  - (b) `question_count` 参数：新增到 `generate_pdf()` ✅
  - (c) 选项字母：淡灰色细字（A–E or A–D），垂直居中 ✅
  - (d) 空白格验证：✅ 量测完成（D046），T060 32–48% 余裕，T100 32–48% 余裕
  - (e) 多余作答警告：✅ 实现（Answer.warning='excess_answer'）
- **测试结果**:
  - M9 步骤 A（题数接线）：23/23 通过
  - M9 第 6 项（坐标）：7/7 通过
  - M9 第 8 项（新增）：4/4 通过（D046 t_mark 量测）
  - 当前 Python 3.13 本机：`core/tests + sheetgen/tests` 为 200 通过、1 跳过、6 个子测试通过
  - 原先失败的 2 个测试已修好：
    - `core/tests/test_m2_recognition.py::TestM2RecognitionAccuracy::test_m2_config_loads_t100`：期望 `t_mark=0.40` 与当前 config 的 `0.30` 不符；已更正测试期望。
    - `core/tests/test_m10_data_model.py::TestQRPayloadParsing::test_grade_status_enum_values`：M10 状态枚举缺少计划书要求的 `pending_review`；已在 `GradeStatus` 补入。
  - 第一项与 M9 的 D046 阈值量测直接相关；第二项属于 M10 Phase 1 资料模型，不略过。
- **用户验证**: ✅ Wes 从网页下载验证，题数、选项数、表头都正确
- **差异**: D044–D046 均已实施；D045 版面修复（未使用栏不印表头）已验证
  - M9 第 8(e) 项（多余作答）: 4/4 通过
  - **总计**: 45/45 通过
- **相关 D**: D044（题数接线）、D045（版面修复）、D046（t_mark 量测）

#### 9. 清理

- **内容**: 删除旧识别函式、旧 layout 文件、向下兼容代码、`uid` 旧字段名
- **完成状态**: 🚫 **未做**（Wes 确认前不删除）
- **清单**: 见后续"第 9 项清理清单"

### 部署验证

**实际服务状态**：

`gcloud run services list --region=us-central1 --project=officeomr-fe542` 共列出 21 个服务：`approveteacher`、`batchrecognizesheets`、`claimaccess`、`cleanupjobstudentdata`、`createexam`、`createexamrecord`、`deleteexamrecord`、`downloadexamsheetpdf`、`getanswerkey`、`getexamresults`、`listexamrecords`、`recognize-sheet`、`recognizeandgradesheet`、`recognizeexamsheet`、`revoketeacher`、`setexamanswerkey`、`setuseractive`、`updateglobalsettings`、`uploadanswerkeybyimage`、`uploadanswerkeymanually`、`upsertorg`。

| Service | 最新 revision | 部署时间 |
|---------|---------------|---------|
| `downloadexamsheetpdf` | `downloadexamsheetpdf-00023-dog` | 2026-11-26 07:31:19 UTC |
| `recognizeexamsheet` | `recognizeexamsheet-00023-luq` | 2026-11-26 07:31:19 UTC |
| `recognize-sheet` | `recognize-sheet-00011-zon` | 2026-11-19 03:15:28 UTC |

相关 commit：
- `86fb3b7` (2026-11-25): M9 步骤 A 题数传递修复（D044）
- `cbbf095` (2026-11-25): D045 版面修复（未使用栏不印表头）
- `d365996` (2026-11-25): PDF 结构验证测试
- `5cc695b` (2026-11-25): D046 t_mark 量测

**结论**：
- 下载 callable 00023 晚于 D044/D045 commit，包含题数接线与未使用栏表头修复。
- 识别 callable 00023 晚于 D044 commit，包含 `question_count` 传递，可供手填卡上传。
- `recognize-sheet` 是旧独立 HTTP 服务，不是网页当前走的 `recognizeExamSheet` callable；11-19 revision 不代表 callable 未部署。
- GitHub Actions run `45775623263` 于 2026-11-26 成功并部署出上述 00023 revision。
- 最新 run `46358358740` 于 2026-11-30 先通过 Python 3.11 测试，再完成 Functions/rules 部署；因函数源码未在该 run 新增，Cloud Run 未生成新 revision，最新 revision 仍为 00023。

### 测试汇总

| 分类 | 单元测试 | 回归测试 | 总计 | 状态 |
|------|---------|---------|------|------|
| M9 第 6 项 | 7 | — | 7 | ✅ 7/7 |
| M9 第 8 项（步骤 A：题数接线） | 4 | 23 | 27 | ✅ 27/27 |
| M9 第 8 项（原有） | 7 | — | 7 | ✅ 7/7 |
| M9 第 8(d) 项（t_mark 量测） | 4 | — | 4 | ✅ 4/4 |
| **总计** | **22** | **23** | **45** | **✅ 45/45** |

### 与计划书的差异

见 DECISIONS.md 对应 D 编号：
- D033: 第二阶段范围变更
- D038: 已合并入 D033，不再使用
- D039: Python 版本差异
- D040: layout 不补 `qrcode` 键
- D041: Layout 坐标一致性
- D042: 答案纸参数
- D043: 多余作答警告
- D044: 题数接线修复
- D045: 版面修复（表头）
- D046: t_mark 量测

### 需 Wes 决定

1. **Python 版本** (D039): 是否统一为 3.11，或保留 3.11 CI + 3.13 本机。
2. **E2E 教师流程** (M9-4): Wes 实跑记录。
3. **手填卡验证** (M9-5): Wes 上传真实扫描。
4. **第 9 项清理** (M9-9): 确认清单后启动删除。
5. **M10 五项差异**: 见下文清单。

---

## M9 第 9 项清理清单（待 Wes 确认后启动删除）

**状态**: 🚫 未做（确认前不删除）

### 待删除项目

1. **旧识别函式**（若存在）
   - **检查结果**: 未找到「不经试卷、只看版型」的旧识别函式。
   - 现有的 `resolve_access()` 函数（`functions/main.py`）是权限验证函数，不是计划书所说的识别函式，不删除。
   - **结论**: 无需删除此类旧函式

2. **`functions/layouts/` 目录**
   - 静态 layout 文件（若存在）
   - 改用 `load_layout_for_exam()` 动态生成（D041）
   - 确认：`sheetgen/sheetgen/layout.py::load_layout_for_exam()` 已实现

3. **`output_new/*.layout.json`**
   - 旧版测试输出的 layout 文件
   - 保留 `sheetgen/outputs/` 中的最新版本

4. **OEX1 格式相关代码**（计划：M10 改 OEX2 时一并取代）
   - 位置：`core/omr_core/qr.py` 中的 v1 兼容层（`parseQRPayload()` 中的 `# Check for v1 format` 分支）
   - **注意**：M10 改 OEX2 时统一替换，**不在 M9 单独删除**

5. **试卷/成绩数据中的 `uid` 旧字段名** （限数据文档，不涉及 auth.uid）
   - **当前状态**: 已改为 `ownerUid`（except 一处 jobs 集合）
   - **需要改的**:
     - `firestore.rules` 第 151 行：`resource.data.uid == request.auth.uid` → `resource.data.ownerUid == request.auth.uid`
   - **不需改**（认证相关，保持为 `uid`）:
     - `functions/callables_m6.py`：`req.auth.uid`（建用户）
     - `functions/callables_m7.py`：`req.auth.uid`（识别调用）
     - `functions/main.py`：`decoded_token['uid']`（token 解析）
   
   | 文件路径与行号 | 现状 | 修改方案 |
   |--------|------|--------|
   | `firestore.rules:151` | `resource.data.uid` (jobs 文档检查) | 改为 `resource.data.ownerUid` |
   | `functions/callables_m7.py:1428-1468` | 已用 `createdBy` 或回退 `uid` | 保持现状 |
   | 其他 `auth.uid` 相关 | 保持 `uid` | **不改** |

### 删除步骤

1. 确认 Wes 已审阅上述清单
2. 创建单独分支 `feature/cleanup-m9`
3. 逐项删除并运行相关测试确认无破损：
   - 第 1–4 项：无需删除（已确认）或在 M10 一并处理
   - 第 5 项：修改 `firestore.rules` 第 151 行
4. 提交 commit："M9: Cleanup phase - Firestore rules uid → ownerUid"
5. Wes 确认无误后 merge 到 master

---

## M10 与计划书的差异清单（待 Wes 确认）

**说明**：本项目当前 M10 的实现与计划书（PLAN_PHASE2.md）的差异。**所有项目经 Wes 同意前不继续**。

### 1. QR 码格式 — D051

| 项 | 计划书要求 | 现用方案 | 差异 | 状态 |
|----|----------|---------|------|------|
| QR 生成 | M10 计划改 OEX2（`v:2`、key=value、`\|` 分隔、移除 `uid`） | `build_exam_qr_payload()` 生成 `OEX1\|examId=...\|uid=...\|template=...\|opt=...\|q=...` | 现网答案纸实际是 OEX1，不是 `v:2` | ⏳ 待 Wes 确认 |
| QR 解析 | 当前识别解析 OEX1；M10 只接受 OEX2，OEX1 提示重新下载 | `parse_exam_qr_payload()` 只接受 OEX1；另有未接线的 `callables_m10.parseQRPayload()` 兼容 `v:2`/无前缀 | 两套解析器并存，生产线仍走 OEX1 | ⏳ 待 Wes 确认 |

### 2. 保留期 — D035（可能的差异）

| 项 | 计划书要求 | 现用方案 | 差异 | 状态 |
|----|----------|---------|------|------|
| 成绩/扫描图/临时文件保留期 | 24 小时 | 48 小时 | 时间翻倍 | ⏳ 待 Wes 确认 |
| 实现方式 | Cloud Storage 生命周期规则 | 同计划书 | 无差异 | ✅ |

### 3. 学号处理 — D050（可能的差异）

| 项 | 计划书要求 | 现用方案 | 差异 | 状态 |
|----|----------|---------|------|------|
| 学号读不出（needs_id） | `{examId}_pending_{batchId}_{scanSeq}` | 随机临时 ID（UUID） | 格式不同 | ⏳ 待 Wes 确认 |

### 4. 重複答案处理 — D052（差异项）

| 项 | 计划书要求 | 现用方案 | 差异说明 | 状态 |
|----|----------|---------|---------|------|
| 重複检查 | 答案相同标为「重複」，**不重複计入成绩**，提示老师 | 答案相同不写 examResults 文档，完全去重 | **缺少**：(1) 未在 examResults 中标记重複状态；(2) 未提示老师；(3) 计划书是保存文档且标记，现在是完全删除 | ⏳ 待 Wes 确认 |
| 冲突处理 | 答案不同标为「冲突」，老师选择其一 | 同计划书，`gradeStatus='conflict'` | 无差异 | ✅ |

### 5. 评分逻辑 — `omr_core/grading.py`（可能的提前实作）

| 项 | 计划书安排 | 现用方案 | 差异 | 状态 |
|----|----------|---------|------|------|
| `compare_answers()` | M11 范围 | **已在 M9 预实现** | 提前完成 | ⚠️ 确认是否应推迟 |
| 答错题数定义 | M11 定义 | 已在 M9 实现：空白题 = 答错 (D037) | 提前完成 | ⚠️ 确认是否应推迟 |
| 答对百分比 | 前端计算，不存储 | 同计划书 | 无差异 | ✅ |

### 确认清单

以下项目经 Wes 确认同意前，**不得继续 M10 实现**：

- [ ] QR 码格式：现用 `OEX1|key=value|…`（含 `uid`）是否按 M10 计划迁移为 OEX2？
- [ ] 保留期：是否维持 48 小时或改为计划书的 24 小时？
- [ ] 学号暂存 ID：使用随机 UUID 还是按计划书格式 `{examId}_pending_{batchId}_{scanSeq}`？
- [ ] 重複答案：现用「不写文档」是否改为「标为重複，提示老师」？
- [ ] `grading.py` 是否应推迟到 M11 再做，还是保持当前的提前实作？

