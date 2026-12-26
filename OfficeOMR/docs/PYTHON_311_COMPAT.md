# Python 3.11 兼容性依据

## 状态
✅ CI run `46358358740` 在 Python 3.11.18 上通过：200 个测试通过、1 个跳过、6 个子测试通过。本文的“官方依据”不替代该实际执行结果。

## 项目声明

- `core/pyproject.toml`：`requires-python = ">=3.11,<3.14"`
- `sheetgen/pyproject.toml`：`requires-python = ">=3.11,<3.14"`
- Cloud Functions runtime：Python 3.11（D018）
- CI：`actions/setup-python@v5` 选择 Python 3.11，并在部署前运行 `core/tests` 与 `sheetgen/tests`

## 官方依据

- CPython 3.11 What's New：https://docs.python.org/3.11/whatsnew/3.11.html
- Python Packaging User Guide 的 `Requires-Python` 规范：https://packaging.python.org/en/latest/specifications/core-metadata/#requires-python
- CI 采用 GitHub 官方 `actions/setup-python` action；实际通过结果仍以 workflow job 为准。

## 本地 PowerShell 指令

```powershell
py -3.11 -m venv .venv-311
.\.venv-311\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install pytest "pdfplumber>=0.11,<1"
python -m pip install -r .\functions\requirements.txt
python -m pip install -e .\core -e .\sheetgen
python -m pytest .\core\tests .\sheetgen\tests -q
```

## CI 失败处理

`Test core and sheetgen on Python 3.11` 位于 Hosting 与 Functions 部署步骤之前；run `46357747470` 证实该步骤失败时部署步骤被跳过。
