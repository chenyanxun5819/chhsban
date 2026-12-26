"""Unit tests for the recognize_sheet allowlist resolution (main.py).

对应 PLAN 3.2 节：白名单的真相来源是 allowedUsers/{email}（active + orgId），
M5 时期的 users/{uid}（approved + org_id）仅作回退。

注意：这里用 importlib 直接加载 functions/main.py，避免把 functions/ 加进
sys.path（那会让 functions/omr_core 覆盖已安装的 omr_core，影响其他测试）。
"""

import importlib.util
from pathlib import Path

_MAIN_PATH = Path(__file__).resolve().parents[1] / "main.py"
_spec = importlib.util.spec_from_file_location("functions_main_under_test", _MAIN_PATH)
_main = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_main)

resolve_access = _main.resolve_access


class TestResolveAccessAllowedUsers:
    """allowedUsers/{email} 路径（M6/M7 白名单）"""

    def test_active_teacher_with_org(self):
        """active + orgId → 通过，并回传 orgId"""
        assert resolve_access(
            {'active': True, 'role': 'teacher', 'orgId': 'chhs'}, None
        ) == ('chhs', None)

    def test_active_teacher_with_daily_quota_override(self):
        """active + orgId + dailyQuota → 回传个别上限"""
        assert resolve_access(
            {'active': True, 'orgId': 'chhs', 'dailyQuota': 30}, None
        ) == ('chhs', 30)

    def test_inactive_teacher_is_rejected(self):
        """active=false → 拒绝（停用立即失效）"""
        assert resolve_access(
            {'active': False, 'role': 'teacher', 'orgId': 'chhs'}, None
        ) is None

    def test_active_teacher_without_org_is_rejected(self):
        """active=true 但没有 orgId → 拒绝"""
        assert resolve_access({'active': True}, None) is None

    def test_inactive_allowed_user_overrides_legacy_approved(self):
        """allowedUsers 存在但已停用时，不得回退到 users/{uid}"""
        assert resolve_access(
            {'active': False, 'orgId': 'chhs'},
            {'approved': True, 'org_id': 'chhs'},
        ) is None


class TestResolveAccessLegacyUsers:
    """users/{uid} 回退路径（M5 白名单）"""

    def test_legacy_approved_user_with_org(self):
        """users/{uid} 的 approved + org_id → 通过"""
        assert resolve_access(None, {'approved': True, 'org_id': 'chhs'}) == ('chhs', None)

    def test_legacy_not_approved_is_rejected(self):
        """approved=false → 拒绝"""
        assert resolve_access(None, {'approved': False, 'org_id': 'chhs'}) is None

    def test_legacy_approved_without_org_is_rejected(self):
        """approved=true 但没有 org_id → 拒绝"""
        assert resolve_access(None, {'approved': True}) is None

    def test_no_documents_is_rejected(self):
        """两份文档都不存在 → 拒绝（403）"""
        assert resolve_access(None, None) is None

    def test_allowed_users_takes_priority(self):
        """allowedUsers 存在时以它为准（orgId 覆盖 users.org_id）"""
        assert resolve_access(
            {'active': True, 'orgId': 'org-a'},
            {'approved': True, 'org_id': 'org-b'},
        ) == ('org-a', None)
