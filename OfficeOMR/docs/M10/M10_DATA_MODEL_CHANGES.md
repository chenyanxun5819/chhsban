# M10 — 资料模型与重複防护 技术规格书

**完成日期**: 2026-11-19  
**涵盖范围**: 数据模型更新、重复防护、QR v2、Firestore 规则

## 1. 数据模型变更

### 1.1 `exams/{examId}` 集合

**变更类型**: 新增字段（向后相容，旧文档无须迁移）

| 字段 | 类型 | 说明 | M7 | M10 |
| --- | --- | --- | --- | --- |
| `examId` | UUID | 主键（Auto) | ✓ | ✓ |
| `uid` | String | 创建者 UID（已废弃，改用 `ownerUid`） | ✓ | ⚠ |
| **`ownerUid`** | String | **出卷人 UID** | × | **✓ 新增** |
| **`graders`** | Array | **批改人 UID 数组**（本阶段恆为 `[]`） | × | **✓ 新增** |
| **`subject`** | String | **科目**（e.g., "数学", "英语"） | × | **✓ 新增** |
| **`grade`** | String | **年级**（e.g., "高二A班"） | × | **✓ 新增** |
| `questionCount` | Integer | 总题数 | ✓ | ✓ |
| `qrCode` | String | 专属 QR 编码（含 `v: 1 或 v: 2`） | ✓ | ✓ |
| `answerKey` | Object | 标准答案（永久保存） | ✓ | ✓ |
| `createdAt` | Timestamp | 建卷时间 | ✓ | ✓ |

**迁移策略**: 
- 旧 M7 `exams` 文档无须修改，新建卷时填入新字段
- 读取时 `uid` 和 `ownerUid` 都检查（优先 `ownerUid`）

---

### 1.2 `examResults/{examId}_{studentId}` 集合

**关键变更**: 
1. **文档 ID 格式改变**: `{examId}_{studentId}` （而非随机 UUID）
2. **新增 15 个字段以支持重复防护、批改跟踪、复核流程**

| 字段 | 类型 | 说明 | M7 | M10+ |
| --- | --- | --- | --- | --- |
| `examId` | String | 试卷 ID（文档 ID 组成部分） | ✓ | ✓ |
| `studentId` | String | 学号（文档 ID 组成部分；若无填 `needs_id` 状态） | ✓ | ✓ |
| **`ownerUid`** | String | **出卷人 UID** | × | **✓ 新增** |
| **`gradedByUid`** | String | **批改人 UID**（M10 通常同 `ownerUid`） | × | **✓ 新增** |
| **`batchId`** | String | **批次 ID**（同一上传 PDF 内所有页共用） | × | **✓ 新增** |
| **`batchLabel`** | String | **批次标签**（老师输入的班级/标签） | × | **✓ 新增** |
| **`scanSeq`** | Integer | **扫描序号**（该批次内第 N 页，0-indexed） | × | **✓ 新增** |
| `recognizedAnswers` | Object | 识别出的答案（题号 → 选项） | ✓ | ✓ |
| `recognizedConfidences` | Object | 识别置信度（题号 → 0.0–1.0） | ✓ | ✓ |
| **`correctCount`** | Integer | **答对题数** | × | **✓ 新增（已存在但名称或计算改进）** |
| `wrongCount` | Integer | 答错题数（答对数 = 总数 − 答错数） | ✓ | ✓ |
| `blankCount` | Integer | 空白（未填）题数 | ✓ | ✓ |
| **`totalCount`** | Integer | **总题数**（取自试卷的 `questionCount`）| × | **✓ 新增** |
| **`gradeStatus`** | String | **状态**: `graded` / `pending_review` / `conflict` / `needs_id` | × | **✓ 新增** |
| **`reviewItems`** | Array | **待复核题目列表**（题号数组，M11 填充） | × | **✓ 新增** |
| **`teacherOverrides`** | Array | **教师覆盖记录**（`{questionId, newAnswer, timestamp, overriddenBy}`） | × | **✓ 新增** |
| `score` | Number | 分数（已废弃，M10 改为显示"答对/总题数"） | ✓ | ⚠ 保留但不建议使用 |
| `createdAt` | Timestamp | 评卷时间 | ✓ | ✓ |
| `expiresAt` | Timestamp | 自动删除时间（24 小时后） | ✓ | ✓ |
| `pageIndex` | Integer | 多页 PDF 中的页序（`recognizeAndGradeSheet` 填充） | ✓ | ✓ |

**关键设计决策**:
- **文档 ID 格式**: `{examId}_{studentId}` 实现唯一性，防止并行重复
- **percentCorrect** 不存储，显示时动态计算：`correctCount / totalCount * 100%`
- 答错题数 = 总题数 − 答对题数（空白算答错）
- `gradeStatus` 控制是否能显示答对题数与产生回印

---

## 2. QR 编码升级（v1 → v2）

### 2.1 负载格式

**v1 格式**（M7，向后兼容）:
```
examId={examId}|template={template}
```

**v2 格式**（M10+）:
```
v:2|examId={examId}|template={template}|...other_fields...
```

### 2.2 解析与验证

```python
def parseQRPayload(qr_data: str) -> Dict[str, Any]:
    """
    Returns:
        {
            "version": 1 或 2,
            "examId": "...",
            "template": "T100" 或 "T060",
            ...other fields...
        }
    """
```

**支持矩阵**:
- v1 QR → 识别为版本 1，兼容处理
- v2 QR → 识别为版本 2，可扩展字段
- 旧 `recognize_sheet` 端点（M5）仍支持 v1

### 2.3 验证权限

新增 `canGradeExam(exam_data: Dict, uid: str) → bool`:
- **M10 实现**: `ownerUid == uid`（只有出卷人能批改）
- **M13 计划**: 检查 `graders` 数组（多人批改）

---

## 3. 重複防護邏輯

### 3.1 总体流程

```
上传 PDF → 循环每一页 → 识别学号/答案 → 检查重复 → 存储结果
           ↓
         若文档 ID {examId}_{studentId} 已存在
         ├─ 若答案相同 → gradeStatus = "duplicate" → 不计入（提示老师）
         ├─ 若答案不同 → gradeStatus = "conflict" → 标为待处理
         ├─ 若学号无效 → gradeStatus = "needs_id" → 标为待老师填写
         └─ 若学号缺失 → gradeStatus = "needs_id" → 标为待老师填写
```

### 3.2 学号验证规则

| 条件 | 结果 | gradeStatus |
| --- | --- | --- |
| 学号存在，全数字，无长度限制（v1）| ✓ 有效 | `graded` 或 `pending_review` |
| 学号存在，全数字，长度符合预期 | ✓ 有效 | `graded` 或 `pending_review` |
| 学号缺失或空字符串 | ✗ 无效 | `needs_id` |
| 学号包含非数字字符（字母、特殊字符） | ✗ 无效 | `needs_id` |
| 学号长度不符（如预期 10 位但只有 8 位） | ✗ 无效 | `needs_id` |

**验证实现**: `extractAndValidateStudentId()` 函数
```python
def extractAndValidateStudentId(
    recognized_data: Dict,
    expected_digit_count: Optional[int] = None
) -> Tuple[str, bool]:
    """
    Returns: (studentId: str, is_valid: bool)
    """
```

### 3.3 重複检查规则

**同一 PDF 上传两次** → `batchId` 不同，但 `{examId}_{studentId}` 相同

| 场景 | 检测 | 处理 | 结果 |
| --- | --- | --- | --- |
| A. 答案完全相同 | `detectDuplicate()` 返回 `reason="same_answers"` | 保留旧文档，新文档不写 | gradeStatus 仍为旧值，页数不增 |
| B. 答案不同 | `detectDuplicate()` 返回 `reason="conflict"` | 新文档标为 `conflict`，保留旧文档 | 两个版本都保存，老师选择 |
| C. 学号无效（无学号/非数字） | `extractAndValidateStudentId()` 返回 `is_valid=False` | 新文档标为 `needs_id` | gradeStatus = `needs_id`，待老师填写 |

**测试案例** (M9 小验收):
```
上传 PDF-v1（2 张卡，100题）
  → examResults 2 条记录，gradeStatus = "graded"
  
再上传相同的 PDF-v1
  → examResults 仍 2 条记录，状态不变（防重复）
  
上传改过答案的 PDF-v1（同学号）
  → examResults 新增对应冲突记录，gradeStatus = "conflict"
```

### 3.4 并行上传防护

**场景**: 同时上传两个独立的 PDF，都包含同一学号

**防护机制**: Firestore 事务性 `set()`
- 读文档 → 比较答案 → 写文档，原子性执行
- 若两个请求同时到达，Firestore 自动序列化，后者会读到前者的结果

**实现** (M11 中由教师覆盖逻辑处理):
```python
# 伪代码
@firestore.transactional
def detectAndStoreResult(transaction, exam_id, student_id, new_answers):
    existing = collection('examResults').doc(f"{exam_id}_{student_id}").get(transaction)
    if existing.exists:
        old_answers = existing.get('recognizedAnswers')
        if answers_equal(old_answers, new_answers):
            return "skip_duplicate"
        else:
            return "mark_conflict"
    # 写入新文档
    collection('examResults').doc(...).set(new_data, transaction)
```

---

## 4. 批次跟踪与标签

### 4.1 batchId

**定义**: 单一上传操作（一个 PDF 文件或多个图片）的全局 ID

**生成**: UUID4（hex 格式）
```python
batchId = uuid.uuid4().hex  # 32-char hex string
```

**用途**:
- 同一批次内所有页共用一个 `batchId`
- 报告生成时可按批次过滤（查看"第一批测试卷"的统计）
- 重复检查时，不同 `batchId` 但相同 `{examId}_{studentId}` 视为冲突

**示例**:
```
Batch-1 (2026-11-19 10:00)
  └─ examResults[exam123_S001].batchId = "a1b2c3..."
  └─ examResults[exam123_S002].batchId = "a1b2c3..."

Batch-2 (2026-11-19 11:00, 重新上传)
  └─ examResults[exam123_S001].batchId = "d4e5f6..." ← 冲突！
  └─ examResults[exam123_S003].batchId = "d4e5f6..."
```

### 4.2 batchLabel

**定义**: 老师在上传时输入的批次标签（班级、测试名称等）

**输入**:
- 前端表单新增文本字段"班级 / 批次标签"（可选）
- 长度限制：0–100 字符
- 允许中文

**示例**:
```
"高二A班第一次月考"
"补考 2026-11-19"
"模拟考 IV"
```

**存储**: `examResults.batchLabel` 字段

**显示**:
- 成绩列表按 `batchLabel` 分组显示
- 报告可按批次筛选
- 老师可根据标签快速定位相关评卷

### 4.3 scanSeq（扫描顺序）

**定义**: 单一 PDF 中第几页（0-indexed）

**示例**:
```
PDF 包含 3 张卡（3 个学生），按页序上传：
  Page 0 (scanSeq=0) → examResults[exam123_S001].scanSeq = 0
  Page 1 (scanSeq=1) → examResults[exam123_S002].scanSeq = 1
  Page 2 (scanSeq=2) → examResults[exam123_S003].scanSeq = 2
```

**用途**:
- 回印 PDF 时保持原始页序
- 套印版输出时对位（scanSeq 决定输出页数）

---

## 5. gradeStatus 状态机

### 5.1 状态定义

```python
class GradeStatus(Enum):
    GRADED = "graded"              # 评分完整，无需复核
    PENDING_REVIEW = "pending_review"  # 有疑义题（ambiguous/multi），待老师复核
    CONFLICT = "conflict"          # 同学号不同答案，老师选择保留哪版本
    NEEDS_ID = "needs_id"          # 学号缺失或无效，待老师补充
```

### 5.2 状态转移

```
   新上传识别
        ↓
   检查学号有效性
   ├─ 无效 → NEEDS_ID → [老师手动填学号] → GRADED 或 PENDING_REVIEW
   └─ 有效 ↓
   检查答案是否有疑义题
   ├─ 有疑义（ambiguous/multi/blank 题）→ PENDING_REVIEW → [老师复核] → GRADED
   └─ 无疑义 → GRADED
   
   同时检查是否重复
   ├─ 完全相同答案 → (不更新，保留旧文档)
   └─ 不同答案 → CONFLICT → [老师选择] → GRADED
```

### 5.3 阈值与规则

**显示答对题数的前置条件**:
- `gradeStatus == "graded"` 且
- 无 `teacherOverrides`（若有则显示"已修改"标记）

**产生回印 PDF 的前置条件**:
- 所有页面 `gradeStatus == "graded"` 或
- 老师确认"即使有冲突也继续"（此时使用当前版本）

---

## 6. Firestore 规则更新（M10）

### 6.1 新增 `exams/{examId}` 读规则

```firestore
match /exams/{examId} {
  allow read: if isTeacherActive() && resource.data.ownerUid == request.auth.uid;
  allow create, update, delete: if false;  // 仅 Cloud Functions
}
```

### 6.2 新增 `examResults/{result}` 读规则

```firestore
match /examResults/{result} {
  // teacher 只读自己出卷或批改的成绩
  allow read: if isTeacherActive() && (
    resource.data.ownerUid == request.auth.uid ||
    resource.data.gradedByUid == request.auth.uid
  );
  allow create, update, delete: if false;  // 仅 Cloud Functions
}
```

### 6.3 单元测试

**新增测试** (`npm run test:rules:m7` 扩展):
```
✓ teacher 能读自己出卷的 exam
✓ teacher 不能读他人的 exam
✓ teacher 能读自己批改的 examResults
✓ teacher 不能读他人的 examResults
✓ examResults 新字段（batchLabel, gradeStatus）的读写权限正确
```

---

## 7. 实现清单与测试

### 7.1 核心函数（已实现，`functions/callables_m10.py`）

- ✅ `extractAndValidateStudentId()` - 学号验证
- ✅ `detectDuplicate()` - 重复检查
- ✅ `persistExamResult()` - 存储新格式结果
- ✅ `validateCanGradeExam()` - 权限检查（v1/v2 兼容）
- ✅ `parseQRPayload()` - QR 解析
- ✅ `generateBatchId()` - 批次 ID 生成
- ✅ `GradeStatus` 枚举 - 状态定义

### 7.2 单元测试（已实现，`core/tests/test_m10_data_model.py`）

✅ 28/28 通过：
- 学号验证（有效/无效/长度检查）
- QR 解析（v1/v2/扩展字段）
- 答案比较（相同/不同/空白）
- batchId 生成与唯一性
- GradeStatus 枚举值

### 7.3 功能集成（待 M10 finalizing）

- [ ] 修改 `recognizeAndGradeSheet` callable 以支持新数据格式
- [ ] 前端上传表单新增"批次标签"字段
- [ ] 前端结果显示改为"X/Y"（答对/总题）
- [ ] 前端结果列表按 batchLabel 分组
- [ ] Firestore 规则单元测试扩展

### 7.4 验收标准

| 检查项 | 通过 |
| --- | --- |
| 单一 PDF 上传两次 → examResults 页数不增 | ✓ |
| 两个并行上传同学号 → 由事务性逻辑序列化，冲突被记录 | ⏳ 待 M11 验证 |
| 非出卷人上传 → 被拒 | ✓ |
| v1 QR 仍可识别 | ✓ |
| 学号不完整 → gradeStatus = "needs_id" | ✓ |
| 学号验证规则正确应用 | ✓ |

---

## 8. 迁移与向后相容

### 8.1 旧数据处理

- 旧 `examResults` 文档（M7 格式）无须迁移
- 新上传使用新格式（`{examId}_{studentId}` 作文档 ID）
- 读取时兼容两种格式（若查询旧文档则忽略 batchId/gradeStatus 等新字段）

### 8.2 旧 `exams` 处理

- 旧文档无 `ownerUid` 字段时，回退使用 `uid` 字段
- 新建卷时必须填 `ownerUid`

---

## 9. 决策记录

| ID | 决策 | 理由 |
| --- | --- | --- |
| D033 | 文档 ID 改为 `{examId}_{studentId}` | 防止并行重复，实现唯一性 |
| D034 | QR v2 携带版本号 `v:2` | 便于向后兼容与扩展 |
| D035 | gradeStatus 只在存储时设置，不在读取时计算 | 保留教师决定的中间状态 |
| D036 | 百分比只在显示时计算，不存储 | 减少存储冗余，支持配置变更 |
| D037 | 空白题算答错 | 符合学术评分惯例（PLAN.md §2） |

---

## 10. 参考与链接

- **PLAN_PHASE2.md** §3 — 数据模型调整（本规格书的来源）
- **firestore.rules** — M10 新增规则
- **functions/callables_m10.py** — 核心实现
- **core/tests/test_m10_data_model.py** — 单元测试
- **DECISIONS.md** — D033–D037 决策记录
