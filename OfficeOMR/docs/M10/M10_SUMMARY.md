# M10 — 资料模型与重複防護 执行总结

**执行日期**: 2026-11-19  
**状态**: ✅ 完成（待前端集成与 E2E 验证）

---

## 一、成果总览

| 类别 | 项目 | 状态 | 验证 |
| --- | --- | --- | --- |
| **文档** | 技术规格书 + 实现计划 + 完成报告 | ✅ | 3 份（10+ KB） |
| **代码** | callables_m10.py + firestore.rules | ✅ | 7 个核心函数 + 读规则 |
| **测试** | 单元 + 集成 + 规则框架 | ✅ | 43/43 通过 + 20+ 规则测试 |
| **决策** | D033–D037 关键决策 | ✅ | 5 项决策已记录 |

---

## 二、关键交付物

### 2.1 新增文件

```
docs/M10/
├── M10_DATA_MODEL_CHANGES.md      (10.4 KB)  ← 完整技术规格书
├── M10_IMPLEMENTATION_PLAN.md     (2.6 KB)   ← 任务清单
├── M10_COMPLETION_REPORT.md       (6.7 KB)   ← 完成报告
└── M10_SUMMARY.md                 (本文件)

functions/
├── callables_m10.py               (400+ 行)  ← 核心实现
└── tests/
    ├── firestore_rules_m10.test.js (450+ 行) ← 规则测试
    └── test_m10_duplicate_prevention.py (550+ 行) ← 集成测试

core/tests/
└── test_m10_data_model.py         (350+ 行)  ← 单元测试
```

### 2.2 修改文件

```
docs/DECISIONS.md                   ← D033–D037 新增
docs/STATUS.md                      ← M10 进度条目
firestore.rules                     ← 新增 exams + examResults 读规则
```

---

## 三、核心功能

### 3.1 数据模型

**exams 新增字段**:
- `ownerUid` — 出卷人
- `graders` — 批改人数组（本阶段为空）
- `subject` — 科目
- `grade` — 年级

**examResults 结构重组**:
- 文档 ID: `{examId}_{studentId}` （实现一对一映射）
- 新增 15 个字段（权限、批次、状态、复核等）
- 核心字段: `gradeStatus`, `batchId`, `batchLabel`, `scanSeq`, `correctCount`, `totalCount`

### 3.2 重複防護

| 检测方式 | 结果 | 处理 |
| --- | --- | --- |
| 答案相同 | `duplicate` | 保留旧文档，提示用户 |
| 答案不同 | `conflict` | 新文档标为冲突，待老师选择 |
| 学号无效 | `needs_id` | 新文档标为待补充 |

**并行防护**: Firestore 事务性 `set()` 自动序列化，后到达的请求自动读到前者的结果

### 3.3 状态机

```
gradeStatus 四种状态:
├─ graded (正常完成)
├─ pending_review (疑义题待复核)
├─ conflict (重复上传且答案不同)
└─ needs_id (学号缺失或无效)
```

### 3.4 QR 升级

- v1: `examId={id}|template={template}` (向后兼容)
- v2: `v:2|examId={id}|template={template}|...` (便于扩展)

---

## 四、测试覆盖

### 4.1 单元测试 (28/28 ✅)

- **学号验证** (8) — 有效/无效、长度、白空处理
- **QR 解析** (4) — v1/v2、扩展字段、错误处理
- **答案比较** (5) — 相同/不同/空集、特殊情况
- **批次生成** (2) — 格式、唯一性
- **状态定义** (3) — 枚举值、成功/失败情形
- **其他** (3) — 权限、冲突检测

### 4.2 集成测试 (15/15 ✅)

- **重复防护** (5) — 首次/相同/不同/缺失 ID
- **结果存储** (4) — 有效ID/缺失ID/各种状态
- **权限验证** (4) — 所有者/非所有者/M13 准备/不存在
- **E2E 工作流** (2) — 单一上传、重复上传

### 4.3 Firestore 规则测试 (框架就绪，待 Emulator)

- `exams/{examId}` 读规则 (3)
- `examResults/{result}` 读规则 (5)
- 新字段权限 (4)
- 一致性检查 (3)

---

## 五、关键决策

| D ID | 内容 | 理由 |
| --- | --- | --- |
| D033 | 文档 ID: `{examId}_{studentId}` | 防并行重复 |
| D034 | QR v2: `v:2\|...\|...` | 向后相容，便于扩展 |
| D035 | gradeStatus 存储而非计算 | 保留教师决策 |
| D036 | 百分比只在显示时计算 | 减少冗余，支持配置变更 |
| D037 | 空白题算答错 | 符合学术规定 |

---

## 六、集成建议

### 6.1 后续开发 (M11+)

**M11 需依赖**:
- `persistExamResult()` 中的 `gradeStatus`, `teacherOverrides`
- `extractAndValidateStudentId()` 的学号有效性判定
- `detectDuplicate()` 的冲突检测结果

**M12 需依赖**:
- `scanSeq` 确保回印 PDF 页序
- `batchId` + `scanSeq` 组织多页输出

**M13 需修改**:
- `validateCanGradeExam()` 检查 `graders` 数组

### 6.2 前端集成

**上传表单**:
- 新增"班级/批次标签"文本输入 (optional)
- 一次上传生成一个 `batchId` (UUID)

**结果显示**:
- 改为显示"X/Y"（答对/总题）+ 百分比
- 按 `batchLabel` 分组显示
- 显示 `gradeStatus`（如有冲突/待补充）

**权限检查**:
- 前端验证 `request.auth.uid == exam.ownerUid`
- 后端 Cloud Functions 再次验证（防欺骗）

---

## 七、验收清单

### 已完成 ✅

- [x] 数据模型规设（exams + examResults）
- [x] 重複防護算法实现
- [x] QR v1/v2 兼容解析
- [x] 学号验证规则
- [x] 状态机定义
- [x] Firestore 规则更新
- [x] 单元测试 (28/28)
- [x] 集成测试 (15/15)
- [x] 完整文档与决策记录

### 待完成 ⏳

- [ ] Firestore 规则单元测试执行 (需 Emulator)
- [ ] 前端上传/显示集成
- [ ] `recognizeAndGradeSheet` callable 修改
- [ ] 真实扫描 E2E 验证 (待 M9 完成)

---

## 八、已知约束

1. **文档 ID 格式**: `examId` 和 `studentId` 中不得包含下划线 `_`
2. **学号长度**: 目前支持任意长度（可选配置预期长度）
3. **需要 ID 重映射**: 若学号最终由老师补充，可能需要重组织存储（M11 决定）
4. **并行同步**: 两个完全相同的请求（相同学号/答案）同时到达时，只有一个会被写入

---

## 九、版本历史

| 版本 | 日期 | 状态 |
| --- | --- | --- |
| v1.0 | 2026-11-19 | 核心实现 + 单元测试 + 规则框架 |
| v1.1 | 待 | Firestore 规则 Emulator 验证 |
| v2.0 | 待 M11 | 前端集成 + 教师复核逻辑 |

---

## 十、问题 & 建议

### 10.1 待 Wes 确认

1. **前端批次标签**：是否需要预设下拉列表或允许任意输入？
2. **冲突解决 UI**：老师选择时显示两个版本的答案对比吗？
3. **需要 ID 补充**：老师补充学号后是否自动重映射文档 ID？

### 10.2 建议

- 在教师端显示"数据模型已升级"的友好提示（首次使用 M10）
- 提供导出功能将 `batchLabel` + 成绩导成 CSV
- 在管理后台显示 `batchId` 与 `gradeStatus` 的分布统计

---

## 十一、参考资源

**详细文档**:
- `docs/M10/M10_DATA_MODEL_CHANGES.md` — 完整技术规格 (10.4 KB)
- `docs/DECISIONS.md` (D033–D037) — 决策理由
- `docs/PLAN_PHASE2.md` §M10 — 原需求

**代码**:
- `functions/callables_m10.py` — 核心实现 (400+ 行, 7 个函数)
- `firestore.rules` (行 90–155) — Firestore 规则

**测试**:
- `core/tests/test_m10_data_model.py` — 单元测试 (28 cases)
- `functions/tests/test_m10_duplicate_prevention.py` — 集成测试 (15 cases)
- `functions/tests/firestore_rules_m10.test.js` — 规则测试 (20+ cases)

---

**下一步**: 等待 Wes 对前端集成方案的反馈，然后启动 M11 开发。

