# M10 — 问题 1 & 2 完整解答

**日期**: 2026-11-20  
**问题来源**: Wes 提出的 M10 实现细节问题

---

## 📋 目录结构

本目录包含 M10 的完整技术文档 (8 份, 98 KB)：

### 核心文档

| 文件 | 大小 | 内容 | 适合阅读对象 |
|------|------|------|-----------|
| **M10_DATA_MODEL_CHANGES.md** | 14.6 KB | 数据模型完整规格书（所有字段定义、状态机、QR 升级、Firestore 规则） | 架构师、全栈开发 |
| **M10_COMPLETION_REPORT.md** | 9.2 KB | 交付总结（测试结果、验收、决策） | 项目管理、质量审查 |
| **M10_SUMMARY.md** | 7.2 KB | 执行摘要（概览、集成建议） | 产品、管理层 |
| **M10_IMPLEMENTATION_PLAN.md** | 4.1 KB | 任务清单与计划 | 开发团队 |
| **M10_CHECKLIST.md** | 8.0 KB | 详细验收清单 | QA、测试 |

### 问题解答文档（新增）

| 文件 | 大小 | 内容 | 重点 |
|------|------|------|------|
| **M10_批次追踪与重复检验_实现详解.md** | 19.9 KB | 两个问题的完整实现详解 | ✅ **推荐优先阅读** |
| **M10_批次追踪与重复检验_流程图.md** | 22.2 KB | 视觉化流程图 + 4 大场景演示 | ✅ **推荐优先阅读** |
| **M10_代码实现详解.md** | 12.9 KB | 核心函数代码注释与调用链 | 深度开发理解 |

---

## 🎯 快速回答

### 问题 1: 批次追踪 (Batch Tracking) 是怎么实现的?

**答案**: 通过 **3 个字段** 完整追踪每一次上传：

```
batchId      → 本次上传的唯一 ID (UUID)，同一 PDF 的所有页共用
batchLabel   → 老师输入的班级/测试标签 (可选，0-100 字符)
scanSeq      → PDF 中的页序 (0-indexed)，用于排序和回印

工作流:
  上传 PDF (3 张卡)
    ↓
  batchId = uuid.uuid4().hex  (生成一次)
  batchLabel = "高二A班第一次月考"  (老师输入一次)
    ↓
  循环每一页:
    Page 0 → S001 → examResults[exam123_S001]
      { batchId: "aaa...", batchLabel: "...", scanSeq: 0 }
    Page 1 → S002 → examResults[exam123_S002]
      { batchId: "aaa...", batchLabel: "...", scanSeq: 1 }
    Page 2 → S003 → examResults[exam123_S003]
      { batchId: "aaa...", batchLabel: "...", scanSeq: 2 }

应用:
  • 批次过滤: WHERE batchId == "aaa..." → 获取该批次的所有学生
  • 统计汇总: 按 batchLabel 分组显示成绩
  • 回印套印: 按 scanSeq 排序，在原 PDF 位置套印分数
```

📄 **详细文档**: 
- [M10_批次追踪与重复检验_实现详解.md](#) - 第 1 节（工作流程、代码实现、应用场景）
- [M10_批次追踪与重复检验_流程图.md](#) - 第 1 节（流程图演示）
- [M10_代码实现详解.md](#) - 第 3 节（persistExamResult() 详解）

---

### 问题 2: 学号重复是怎么验证的?

**答案**: 通过 **3 层检查** 决定写入方式：

```
第 1 层: extractAndValidateStudentId()
  → 检查学号是否有效 (非空 ∧ 全数字 ∧ 长度符合)
  → 若无效 → gradeStatus="needs_id"，标记待老师补充

第 2 层: detectDuplicate()
  → 查询 Firestore 中是否存在 {examId}_{studentId}
  → 若不存在 → 新学号，安全写入

第 3 层: _answersEqual()
  → 若文档存在，比较答案是否相同
  → 答案相同 → "duplicate"，不写入新文档
  → 答案不同 → "conflict"，写入新文档，标记冲突

处理策略:
  ✓ 新学号         → gradeStatus="graded"，写入
  ✗ 学号无效       → gradeStatus="needs_id"，标记待补
  ✗ 完全重复       → 不写入，保留旧版本
  ⚠️ 冲突           → gradeStatus="conflict"，两版本都保存，老师在 M11 选择
```

📄 **详细文档**:
- [M10_批次追踪与重复检验_实现详解.md](#) - 第 2 节（工作流程、验证规则、应用场景）
- [M10_批次追踪与重复检验_流程图.md](#) - 第 2、3、4 节（决策树、4 大场景演示、文档 ID 策略）
- [M10_代码实现详解.md](#) - 第 1、2 节（extractAndValidateStudentId、detectDuplicate）

---

## 📚 文档导航

### 按阅读顺序（推荐）

#### 🟢 初次了解（15 分钟）
1. **本文件** (README_问题解答.md) - 快速回答
2. **M10_SUMMARY.md** - 执行摘要
3. **M10_批次追踪与重复检验_流程图.md** - 视觉化理解

#### 🟡 深入学习（30 分钟）
1. **M10_批次追踪与重复检验_实现详解.md** - 完整实现细节
2. **M10_DATA_MODEL_CHANGES.md** - 数据模型规格
3. **M10_代码实现详解.md** - 代码级理解

#### 🔴 完整验收（1 小时）
1. **M10_IMPLEMENTATION_PLAN.md** - 任务清单
2. **M10_COMPLETION_REPORT.md** - 测试与验收
3. **M10_CHECKLIST.md** - 详细验收清单

---

### 按功能模块（查找）

#### 批次追踪 (Batch Tracking)

| 需求 | 文档 | 位置 |
|------|------|------|
| 概念理解 | M10_批次追踪与重复检验_流程图.md | 第 1 节 |
| 完整实现 | M10_批次追踪与重复检验_实现详解.md | 第 1 节 |
| 代码细节 | M10_代码实现详解.md | 第 3 节 (persistExamResult) |
| 应用场景 | M10_批次追踪与重复检验_实现详解.md | 第 1.4 节 |
| 时间序列 | M10_批次追踪与重复检验_流程图.md | 第 4 节 |

#### 学号重复检验

| 需求 | 文档 | 位置 |
|------|------|------|
| 概念理解 | M10_批次追踪与重复检验_流程图.md | 第 2 节 |
| 完整实现 | M10_批次追踪与重复检验_实现详解.md | 第 2 节 |
| 验证规则 | M10_代码实现详解.md | 第 1 节 (验证规则表) |
| 场景演示 | M10_批次追踪与重复检验_流程图.md | 第 3 节 |
| 文档 ID 策略 | M10_批次追踪与重复检验_流程图.md | 第 4 节 |
| 冲突处理 | M10_DATA_MODEL_CHANGES.md | 第 3.4 节 |

#### 数据模型

| 字段 | 文档 | 位置 |
|------|------|------|
| exams 集合 | M10_DATA_MODEL_CHANGES.md | 第 1.1 节 |
| examResults 集合 | M10_DATA_MODEL_CHANGES.md | 第 1.2 节 |
| gradeStatus 状态机 | M10_DATA_MODEL_CHANGES.md | 第 5 节 |
| 文档 ID 格式 | M10_DATA_MODEL_CHANGES.md | 第 1.2 节 |

#### Firestore 规则

| 规则 | 文档 | 位置 |
|------|------|------|
| exams 读规则 | M10_DATA_MODEL_CHANGES.md | 第 5 节 |
| examResults 读规则 | M10_DATA_MODEL_CHANGES.md | 第 5 节 |
| 写权限限制 | M10_DATA_MODEL_CHANGES.md | 第 5 节 |

---

## 🔑 关键概念一览

### batchId
- **生成**: `uuid.uuid4().hex()` (32 个十六进制字符)
- **作用域**: 一次上传操作（1 个 PDF 或多个图片）
- **使用**: 同一 PDF 的所有页共用同一 batchId
- **应用**: 批次过滤、统计、回印

### batchLabel
- **来源**: 老师在上传时输入
- **长度**: 0-100 字符
- **示例**: "高二A班第一次月考"、"补考"、"重考"
- **应用**: 成绩分组显示、批次标识

### scanSeq
- **范围**: 0 到 N-1（N = PDF 页数）
- **含义**: 该 PDF 中的第几页（0-indexed）
- **递增**: 页序依次增加
- **应用**: 回印时排序、保持原始页序

### gradeStatus
- **值**: `graded` / `pending_review` / `conflict` / `needs_id`
- **graded**: 评分完整，无需复核
- **pending_review**: 有疑义题，待老师复核
- **conflict**: 同学号不同答案，老师选择版本
- **needs_id**: 学号缺失或无效，待老师补充

### 文档 ID 格式
- **格式**: `{examId}_{studentId}`
- **示例**: `exam123_S001`, `exam123_S002`
- **特殊**: 若学号无效，使用 `{examId}_tmp{UUID[:8]}`
- **优势**: 唯一性、快速查询、并行安全

---

## 💻 代码快速参考

### 核心函数

```python
# 学号验证
(student_id, is_valid) = extractAndValidateStudentId(
    recognized_data,
    expected_digit_count=10
)

# 重复检测
dup_result = detectDuplicate(
    db, exam_id, student_id, 
    new_answers, exam_data
)
# dup_result.is_duplicate: bool
# dup_result.reason: "same_answers" / "conflict" / ""

# 结果存储
persistExamResult(
    db=db,
    result_data=recognized,
    exam_id=exam_id,
    student_id=student_id,
    batch_id=batch_id,
    batch_label=batch_label,
    scan_seq=page_index,
    grade_status=grade_status,
    owner_uid=uid,
    graded_by_uid=uid,
    expires_at=datetime.now() + timedelta(hours=24)
)
```

### 调用流程（M11 中的 recognizeAndGradeSheet）

```python
batch_id = generateBatchId()

for page_index, page_image in enumerate(pdf_pages):
    recognized = recognize(page_image)
    
    # Step 1: 学号验证
    student_id, is_valid = extractAndValidateStudentId(recognized)
    
    if not is_valid:
        grade_status = "needs_id"
        student_id = ""
    else:
        # Step 2: 重复检测
        dup_result = detectDuplicate(db, exam_id, student_id, 
                                     recognized["answers"], exam_data)
        
        if dup_result.is_duplicate:
            if dup_result.reason == "same_answers":
                continue  # 跳过
            else:  # conflict
                grade_status = "conflict"
        else:
            grade_status = "graded"
    
    # Step 3: 存储
    persistExamResult(
        ..., student_id, batch_id, batch_label, 
        page_index, grade_status, ...
    )
```

---

## 📊 对照表

### 学号验证规则

| 输入 | 有效性 | 原因 | 处理 |
|------|--------|------|------|
| "12345" | ✓ | 非空、全数字 | gradeStatus="graded" |
| " 123 " | ✓ | strip 后有效 | gradeStatus="graded" |
| "" | ✗ | 空 | gradeStatus="needs_id" |
| "   " | ✗ | 全空格 | gradeStatus="needs_id" |
| "ABC" | ✗ | 非数字 | gradeStatus="needs_id" |
| "123" (期望 10 位) | ✗ | 长度不符 | gradeStatus="needs_id" |

### 重复检测决策

| 场景 | 是否重复 | 答案比较 | 结果 | gradeStatus |
|------|---------|---------|------|------------|
| 新学号 | NO | - | 写入新文档 | graded |
| 完全重复 | YES | 相同 | 不写入，保留旧版本 | graded (原) |
| 冲突 | YES | 不同 | 写入新文档，标记冲突 | conflict |
| 学号无效 | - | - | 写入临时 ID 文档 | needs_id |

### batchId vs batchLabel vs scanSeq

| 属性 | batchId | batchLabel | scanSeq |
|------|---------|-----------|---------|
| 生成方式 | 系统自动 (UUID) | 老师输入 | 系统自动 (页序) |
| 长度 | 32 字符 (hex) | 0-100 字符 | 整数 (0-999) |
| 一份 PDF 中 | 相同 | 相同 | 递增 (0, 1, 2, ...) |
| 用途 | 批次唯一标识 | 批次描述/分组 | 页面排序/回印位置 |
| 修改 | 否（固定） | 可修改（M11） | 否（固定） |
| 可见度 | 后端数据库 | 前端展示 | 后端数据库 |

---

## ⚠️ 常见问题

**Q: 重复检测中，如果答案完全相同，为什么不写入新文档？**
A: 避免数据重复。同一学生的相同答案已经有记录，无需存储第二份。系统会提示老师"已有相同记录"，确保数据一致性。

**Q: 冲突时为什么要保留两个版本？**
A: 因为答案不同，无法判断哪个是正确的。需要老师在 M11 中进行复核和选择，然后系统保留选中的版本。

**Q: 学号无效时，使用的临时 ID 有什么作用？**
A: 临时 ID 用于暂时存储该记录，标记为 "needs_id"。老师在 M11 中补充学号后，系统会重新计算文档 ID（从临时 ID 移到正式 ID）。

**Q: 一个 PDF 包含 10 张卡片，它们的 batchId 都相同吗？**
A: 是的，同一次上传（一个 PDF）生成一个 batchId，所有页共用。这样可以快速过滤整个批次。

**Q: 老师可以修改 batchLabel 吗？**
A: 可以。batchLabel 是老师输入的标签，可以在上传时修改。但 batchId（系统生成的 UUID）一旦生成就不可改。

---

## 📞 相关资源

### 本月相关文件
- 核心实现: [functions/callables_m10.py](../../functions/callables_m10.py)
- Firestore 规则: [firestore.rules](../../firestore.rules) (第 90-155 行)
- 单元测试: [core/tests/test_m10_data_model.py](../../core/tests/test_m10_data_model.py)
- 集成测试: [functions/tests/test_m10_duplicate_prevention.py](../../functions/tests/test_m10_duplicate_prevention.py)

### 计划文档
- 详细计划: [docs/PLAN_PHASE2.md](../PLAN_PHASE2.md) (§M10)
- 决策记录: [docs/DECISIONS.md](../DECISIONS.md) (D033-D037)
- 进度跟踪: [docs/STATUS.md](../STATUS.md) (M10 条目)

---

**文档生成时间**: 2026-11-20 14:14 UTC+8  
**状态**: ✅ 完整  
**下一步**: 等待 Wes 确认前端集成方案，启动 M11

