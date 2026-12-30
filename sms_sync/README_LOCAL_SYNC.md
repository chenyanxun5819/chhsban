# 本地 SMS 同步脚本配置

## 🚀 快速开始

### 1. 准备环境
```bash
# 安装依赖
pip install requests openpyxl python-dotenv

# 或者
pip install -r requirements.txt
```

### 2. 配置 `.env` 文件

复制 `.env.example` 创建 `.env`：
```bash
cp .env.example .env
```

然后编辑 `.env`，填入你的信息：

```env
# SMS 系统配置
SMS_BASE_URL=http://192.168.0.6
SMS_USER=你的SMS账号
SMS_PASS=你的SMS密码

# Cloudflare KV 配置
CLOUDFLARE_ACCOUNT_ID=你的Account ID
CLOUDFLARE_NAMESPACE_ID=学生数据KV的ID（STUDENT_KV）
CLOUDFLARE_API_TOKEN=你的API Token
```

### 3. 获取 Cloudflare 凭证

#### Account ID
- 访问 https://dash.cloudflare.com
- 点击任意域名 → 右侧「API」看到 Account ID

#### Namespace ID
- KV 页面 → 找到 `students_kv` → 记下 Namespace ID

#### API Token
1. 访问 https://dash.cloudflare.com/profile/api-tokens
2. 创建新 Token：
   - 权限：`Account.KV Storage Write`
   - 资源：只选 KV `students_kv`
3. 复制 Token

### 4. 运行同步

在 `D:\chhsban\sms_sync\` 目录下运行：

```powershell
python sync_to_kv.py
```

输出示例：
```
============================================================
🚀 本地 SMS → Cloudflare KV 同步
============================================================

1️⃣ 登录 SMS 系统...
   ✓ SMS 登录成功

2️⃣ 抓取全校学生名单...
   SMS 目前学期: 2026 第二学期
   第 1 页: 1000 条，新增 1000 个
   第 2 页: 1000 条，新增 1000 个
   第 3 页: 893 条，新增 893 个
   ✓ 共抓到 2893 名学生（已去重）

3️⃣ 读取 Excel 住宿数据...
   使用工作表: 2026_hostelList
   ✓ 提取完成: 2800 条记录

4️⃣ 处理学生数据...
   ✓ 合并完成: 2893 名学生

5️⃣ 上传到 Cloudflare KV...
   ✓ students_by_no 上传成功
   ✓ metadata 上传成功
   ✓ classes 上传成功

✅ 在校 2800 人、离校 50 人、不计入 43 人、28 个班

============================================================
✅ 同步完成！
============================================================
```

## 📝 说明

- **何时运行**：
  - 需要更新学生信息时手动运行
  - 推荐周一、周三更新（和 Cron 定时同步的频率一致）

- **数据覆盖**：
  - 本脚本会完全覆盖 `students_by_no` 中的数据
  - 离校学生会被保留

- **住宿代码**：
  - 读取 Excel 文件中的住宿数据（自动查找）
  - Excel 格式：列 C = 学号，列 F = 住宿代码

- **故障排查**：
  - **HTTP 523 错误**：检查 SMS 系统是否在线（`192.168.0.6`）
  - **登录失败**：检查 SMS 账号密码
  - **KV 上传失败**：检查 Cloudflare API Token 权限
  - **找不到 Excel**：脚本会自动查找 Excel 文件，如果不存在会继续处理（住宿代码沿用上一版）

## 🗂️ 文件结构

```
D:\chhsban\
├── sms_sync\
│   ├── sync_to_kv.py          ← 主脚本
│   ├── README_LOCAL_SYNC.md   ← 本文件
│   ├── requirements.txt         ← 依赖列表
│   ├── .env.example            ← 配置模板
│   └── .env                    ← 你的配置（需要自己创建）
└── chhsban-acadoc\
    └── chhsban-acadoc\
        └── sms_sync\
            └── downloader\
                └── 2026_hostelList.xlsx  ← Excel 住宿数据
```
