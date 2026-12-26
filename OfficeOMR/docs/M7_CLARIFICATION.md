# M7 两个关键问题的澄清

---

## 问题 1️⃣：二维码功能是做什么的？昨天已经补上，是不是重复？

### 二维码的完整流程

#### ✅ **M1 已完成的部分：二维码生成**

生成答题纸时，在页头右侧打印一个二维码（20×20 mm），内容为：
```
T100-A4-v1;d=5;o=5
│          │  │  └─ option_count = 5（选项数 A-E）
│          │  └───── id_digits = 5（学号位数）
│          └──────── d=5 编码
└─────────────────── template_id（版型标识）
```

**代码位置**：
- `sheetgen/sheetgen/layout.py`：QRCode 数据结构（位置、尺寸）
- `sheetgen/sheetgen/builder.py`：`_generate_qrcode_image()` 生成二维码图像
- 预设模板（T100 和 T060）都在 `layout.py` 中配置了二维码位置

**答题纸上的样子**：当教师下载答题纸时，二维码已经印在纸上了。

#### ⏳ **M7 需要补的部分：二维码解码**（这是新功能，不是重复）

识别学生上传的答题纸时，需要用 OpenCV 的 QRCodeDetector 读取这个二维码内容，用于验证：

```
场景 1：教师张三（属于"芙蓉中学"）生成的卷
├─ 答题纸上的 QR = "T100-A4-v1;d=5;o=5"（5位学号，5选项）
├─ 学生李四填涂这份卷并上传
├─ Cloud Function 识别时读 QR → 获知这是"d=5，o=5"的卷
└─ ✓ 与芙蓉中学设置一致 → 允许识别

场景 2：教师张三上传的卷被学生拿错了
├─ 答题纸上的 QR = "T100-A4-v1;d=5;o=5"（芙蓉中学）
├─ 但学生王五是六甲中学的，属于"d=3，o=4"的卷
├─ 王五不小心填涂了芙蓉的卷并上传
├─ Cloud Function 识别：
│   ├─ 读取 QR → "d=5，o=5"
│   ├─ 对比王五的组织设置 → "d=3，o=4"
│   └─ ❌ 不匹配！标记为 TEMPLATE_MISMATCH
└─ 拒绝识别，提示教师："这份卷与学生组织不符，可能拿错了"
```

### 为什么 M7 才做解码？

根据 **PLAN.md 5.6 节**：
> M2–M4 仍由命令行参数指定，二维码解码在 M7 才做。

**原因**：
- M2-M4 是本地测试，参数已知，不需要从图中读
- M5 是云端最小版，只有管理员（Wes），没有多个组织/教师的混乱
- **M7 才有完整的「多个教师、多个组织」场景**，此时 QR 校验才有价值

### 对比总结

| 阶段 | 二维码生成 | 二维码解码 | 状态 |
|------|---------|---------|------|
| M1 | ✅ 完成 | — | 答题纸上已印二维码 |
| M5 | ✅ 完成 | — | 云端识别时仍未用 |
| M7 | ✅ 完成 | ⏳ 待实现 | 识别时应读 QR 做校验 |

---

## 问题 2️⃣：M5 验收项「云端与本机结果逐位相同」是指什么对比？

### 具体场景

#### 要对比的两个结果

**本地结果**（M2-M4 在本机生成）：
```python
from omr_core.pipeline import recognize_sheet
from omr_core.layout import LayoutConfig

layout = LayoutConfig.from_file('layouts/T100-A4-v1.layout.json')
image_bytes = open('real_scan.jpg', 'rb').read()
local_result = recognize_sheet(image_bytes, layout, config)

print(local_result.to_dict())
# {
#   "student_id": "12345",
#   "answers": ["A", "B", "A", ...],  # 100 题
#   "question_statuses": ["single", "single", ...],
#   "confidences": [0.95, 0.88, ...],
#   "sheet_quality": {
#     "fiducial_rms": 0.42,
#     "rotation_angle": 0.3,
#     ...
#   },
#   ...
# }
```

**云端结果**（通过 HTTP 请求到 Cloud Functions）：
```javascript
const formData = new FormData();
formData.append('file', scanFile);
formData.append('template', 'T100-A4-v1');

const response = await fetch(
  'https://us-central1-officeomr-fe542.cloudfunctions.net/recognize_sheet',
  { method: 'POST', body: formData }
);

const cloud_result = await response.json();
console.log(cloud_result);
// {
//   "student_id": "12345",           // 应该与本地完全相同
//   "answers": ["A", "B", "A", ...], // 应该与本地完全相同
//   "question_statuses": [...],      // 应该与本地完全相同
//   "confidences": [0.95, 0.88, ...],// 应该与本地完全相同
//   ...
// }
```

#### 「逐位相同」的含义

```
示例对比：

字段               | 本地结果          | 云端结果          | 是否相同
─────────────────┼──────────────────┼──────────────────┼─────────
student_id       | "12345"          | "12345"          | ✓
answers[0]       | "A"              | "A"              | ✓
answers[1]       | "B"              | "B"              | ✓
answers[99]      | "E"              | "E"              | ✓
confidence[0]    | 0.954821         | 0.954821         | ✓
confidence[1]    | 0.875433         | 0.875433         | ✓
sheet_quality... | {...}            | {...}            | ✓

如果任何一项不同 → 验收失败
  例：cloud 的 answers[0] = "B" 而 local 是 "A"
  例：cloud 的 confidence[0] = 0.954 而 local 是 0.954821（浮点精度）
```

### 为什么需要这个验证？

**风险列表**：
1. **环境差异**
   - 本机：Python 3.13.2
   - 云端：Python 3.11
   - 不同版本的 OpenCV / NumPy 浮点精度可能不同

2. **依赖版本**
   - `requirements.txt` 锁定的版本在 M5 时可能不是最新
   - 云端 Cloud Functions 可能拉取了更新版本
   - 若识别库有更新，算法结果可能变化

3. **图片传输**
   - 网络传输可能改变图片字节（例如 JPEG 二次压缩）
   - Base64 编码/解码可能引入误差

4. **浮点精度**
   - 本地四舍五入 0.4000 → 判定「标记」
   - 云端 0.3999 → 判定「空白」
   - 一个阈值可能导致完全不同的答案

### 目前的准备工作

**STATUS.md 中明确指出**：
> ⚠️ **M5 尚未实测的验收项**:
> - 「云端与本机结果逐位相同」：已创建比较脚本 compare_results.ps1，但尚未实际运行验证

**该脚本应该做的事**（目前尚未找到）：
1. 准备一张真实扫描的答题卡
2. 本地运行识别 → 保存结果为 JSON
3. 上传到云端 Cloud Functions → 获取结果为 JSON
4. 逐字段对比（`student_id`、`answers` 数组、`confidences` 数组、`sheet_quality` 等）
5. 若有差异，输出差异清单与建议

### 对比步骤（伪代码）

```powershell
# 步骤 1：本地识别
$local_result = python -m tools.recognize `
  --input real_scan.pdf `
  --template T100-A4-v1 | ConvertFrom-Json

# 步骤 2：云端识别（假设已部署）
$token = $env:FIREBASE_AUTH_TOKEN
$cloud_response = Invoke-WebRequest `
  -Uri "https://us-central1-officeomr-fe542.cloudfunctions.net/recognize_sheet" `
  -Method POST `
  -Headers @{Authorization="Bearer $token"} `
  -Form @{file=[System.IO.FileInfo]'real_scan.pdf'; template='T100-A4-v1'}

$cloud_result = $cloud_response.Content | ConvertFrom-Json

# 步骤 3：对比
if ($local_result.student_id -ne $cloud_result.student_id) {
    Write-Host "❌ student_id 不匹配: $($local_result.student_id) vs $($cloud_result.student_id)"
}

for ($i=0; $i -lt 100; $i++) {
    if ($local_result.answers[$i] -ne $cloud_result.answers[$i]) {
        Write-Host "❌ answers[$i] 不匹配: $($local_result.answers[$i]) vs $($cloud_result.answers[$i])"
    }
}

# ... 检查所有字段
```

---

## 核心差异总结

| 项目 | 二维码解码 | M5 云端验证 |
|------|---------|-----------|
| **现在是什么状态** | 生成完成，解码空缺 | 代码准备好，测试空缺 |
| **涉及的代码** | `omr_core/detect.py` 新增 `detect_qrcode()` | 比较脚本 + 云端请求 |
| **为什么必须做** | 教师 → 学生的卷可能不同，需校验 | 确保云端与本地算法一致，否则无法信任云部署 |
| **预计工作量** | 小（20–30 分钟代码，1 小时测试） | 小（1–2 小时脚本 + 实际运行） |
| **优先级** | 🔴 高（M7 核心功能） | 🟡 中（质量保证） |
| **阻塞后续** | ✓ 是（教师流程无法完整） | ✓ 是（无法确认云端正确性） |

---

## 建议下一步

### 本周内完成
1. **实现二维码解码** (20–30 min 代码 + 1 h 测试)
   - 在 `omr_core/detect.py` 新增 `detect_qrcode(image, layout) -> str` 函数
   - 解析 QR 内容 `"T100-A4-v1;d=5;o=5"`
   - 与上传者组织设置对比，不匹配则返回 `TEMPLATE_MISMATCH`
   - 单元测试（生成 QR 答卷 → 识别读取 QR）

2. **云端端到端验证** (1–2 h 脚本 + 实际测试)
   - 创建 `scripts/verify_cloud_match.ps1` 脚本
   - 准备 1–3 张真实扫描样本
   - 本地 vs 云端识别对比，输出差异报告
   - 若有差异，列出调整建议

### 完成后
- 更新 `docs/STATUS.md`，标记这两项为完成
- 准备进入 M7 完全验收前的最终检查
