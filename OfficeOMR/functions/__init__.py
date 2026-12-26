# Cloud Functions package initialization
# 注意：不要在这里强制导入 main。`from main import ...` 只有在 functions/ 位于
# sys.path 时才成立（Functions Framework 会这么做，但单独运行
# `pytest functions/tests/...` 时不会），因此改为容错导入。
try:  # pragma: no cover - 取决于执行环境
    from main import recognize_sheet, health_check
    __all__ = ['recognize_sheet', 'health_check']
except ImportError:  # pragma: no cover
    pass
