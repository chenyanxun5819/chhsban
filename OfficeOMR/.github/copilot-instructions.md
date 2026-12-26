# Copilot 工作规则 —— OfficeOMR 项目

- 先读 `docs/PLAN.md` 与 `docs/PLAN_PHASE2.md`（第二阶段）。一次只做一个里程碑；完成后更新 `docs/STATUS.md` 并停止。
- 若不确定，先写入 `docs/OPEN_QUESTIONS.md`，不要自行决定；任何偏离计划的修改都必须记录在 `docs/DECISIONS.md`。
- 终端命令一律使用 PowerShell (`pwsh`) 语法。
- `layout.json` 是坐标唯一来源：识别与生成代码中不得硬编码任何毫米/像素坐标。
- 所有阈值放在 `core/omr_core/config.default.yaml`，不得写死在代码里。
- 配额、保留期、教师人数上限等运营参数一律读取 Firestore `settings/global`，不得写死，修改后无需重新部署。
- 答案纸版面（含姓名线、分数框、回印格）一经 Wes 确认，不得擅自更动；更动须记录在 `docs/DECISIONS.md` 并取得 Wes 同意。
- `omr_core` 不得 import firebase / google 任何云端库。
- 不得使用任何付费或按次计费的云端 API（见 `docs/PLAN.md` 第 9.3 节黑名单）。
- 不得使用 PyMuPDF（AGPL）。新增依赖前先确认授权为 MIT/BSD/Apache 并记录。
- 每个函数需有单元测试；每个修复的失败案例需加入 `core/tests/regression/`。
- 不得把密钥、服务账号 JSON、`.env` 提交到 git。
- 建用户、改角色/组织、重设密码等权限操作，只能在 Cloud Functions 内用 Admin SDK 完成，并先校验调用者 role；客户端不得直接写 `users/orgs`。`rules` 不得放宽，且必须有 Emulator 测试。
- 保持简单：不要实作 `docs/PLAN.md` 第 1.3 节列为「不做」的功能（目前只有 2 种角色，不要加第三种）。
- 注释与文件说明用简体中文，变量/函数名用英文。
- **UTF-8 编码保护**：写入含中文的文件（`docs/*.md`、决策文档等）一律使用文件编辑工具，不得用终端重定向（`>>`、`Add-Content`、`Out-File`），以防止编码破坏。
- 文件与脚本的放置规则见根目录 `.instructions.md`。

## 部署
- 部署方式：git push 后由 CI/CD 自动部署，不需要询问部署方式，也不要手动执行部署指令。
- 触发分支：`master`、`main`（见 `.github/workflows/deploy.yml`）
- 前端：静态文件，无 build 步骤，部署到 Firebase Hosting（`officeomr-fe542.web.app`）
- 后端：Cloud Function `recognize_sheet` 及 M10+ 新增函数（Python 3.11，gen2，`us-central1`，project `officeomr-fe542`）
- `scripts/deploy.ps1` 只是手动部署 functions 的备用脚本；CI 验证成功前可用 `scripts/deploy_all_functions.ps1` 做手动备用。

## 其他
- 终端是 PowerShell，指令请用 PowerShell 语法。
- 改完程序代码后，提醒我 commit 并 push 即可。