"""获取 Firebase ID Token（供 scripts/verify_m5_e2e.ps1 -AuthToken 使用）。

用途：verify_m5_e2e.ps1 的云端比对需要「真实的 Firebase ID Token」。
本脚本用服务账号密钥（Admin SDK）为目标账号建立 custom token，
再用 Web API key 向 Identity Toolkit 换取 ID token。

用法（在仓库根目录）：
    # 用邮箱（自动查 uid）
    $token = python scripts/get_id_token.py --email astcws@gmail.com

    # 直接用 uid
    $token = python scripts/get_id_token.py --uid a0yrggoGTGfemijd6dkZHZbCNqd2

    # 拿到 token 后跑云端逐位一致性验收
    pwsh scripts/verify_m5_e2e.ps1 -SampleCard eval/synthetic/001.png `
        -CloudFunctionUrl https://us-central1-officeomr-fe542.cloudfunctions.net/recognize_sheet `
        -AuthToken $token

注意：
- 服务账号密钥（officeomr-*.json）已在 .gitignore 中，绝不可提交。
- ID token 约 1 小时过期；过期后重跑本脚本即可。
- 不要把 token 贴到聊天记录、issue 或日志中。
"""

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
IDENTITY_TOOLKIT = "https://identitytoolkit.googleapis.com/v1/accounts:signInWithCustomToken"


def find_service_account_key(explicit_path):
    """依序寻找服务账号密钥：参数 > 环境变量 > 本机已知的密钥文件。

    注意：仓库根目录的 officeomr-*.json 可能已轮换失效，
    因此优先使用目前仍有效的 functions/github-deployer-key.json。
    """
    if explicit_path:
        if not os.path.exists(explicit_path):
            raise SystemExit(f"Service account key not found: {explicit_path}")
        return explicit_path

    env_path = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
    if env_path and os.path.exists(env_path):
        return env_path

    candidates = [
        REPO_ROOT / "functions" / "github-deployer-key.json",
        REPO_ROOT / "functions" / "officeomr-fe542-key.json",
    ]
    candidates.extend(sorted(REPO_ROOT.glob("officeomr-*.json")))
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)

    raise SystemExit(
        "Service account key not found. Use --key or set GOOGLE_APPLICATION_CREDENTIALS."
    )


def find_api_key(explicit_key, config_path):
    """从 web/js/config.js 读取 Firebase Web API key（避免在脚本里写死）。"""
    if explicit_key:
        return explicit_key

    path = Path(config_path)
    if not path.is_absolute():
        path = REPO_ROOT / path
    if not path.exists():
        raise SystemExit(f"找不到前端配置: {path}（可用 --api-key 直接指定）")

    match = re.search(r'apiKey\s*:\s*"([^"]+)"', path.read_text(encoding="utf-8"))
    if not match:
        raise SystemExit(f"无法从 {path} 解析 apiKey（可用 --api-key 直接指定）")
    return match.group(1)


def exchange_custom_token(api_key, custom_token):
    """用 custom token 换取 ID token。"""
    payload = json.dumps(
        {"token": custom_token, "returnSecureToken": True}
    ).encode("utf-8")
    request = urllib.request.Request(
        f"{IDENTITY_TOOLKIT}?key={api_key}",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise SystemExit(f"换取 ID token 失败 (HTTP {exc.code}): {detail}")


def main():
    parser = argparse.ArgumentParser(
        description="取得 Firebase ID Token（M5 云端逐位一致性验收用）"
    )
    parser.add_argument("--email", help="教师邮箱（与 --uid 二选一）")
    parser.add_argument("--uid", help="Firebase Auth uid（与 --email 二选一）")
    parser.add_argument("--key", help="服务账号密钥路径（默认自动寻找）")
    parser.add_argument("--api-key", help="Firebase Web API key（默认读 web/js/config.js）")
    parser.add_argument("--config", default="web/js/config.js", help="前端配置路径")
    args = parser.parse_args()

    if not args.email and not args.uid:
        raise SystemExit("Please provide --email or --uid")

    key_path = find_service_account_key(args.key)
    api_key = find_api_key(args.api_key, args.config)

    import firebase_admin
    from firebase_admin import auth, credentials

    if not firebase_admin._apps:
        firebase_admin.initialize_app(credentials.Certificate(key_path))

    uid = args.uid
    email = args.email
    try:
        if not uid:
            user = auth.get_user_by_email(email)
            uid = user.uid
        else:
            user = auth.get_user(uid)
            email = user.email

        custom_token = auth.create_custom_token(uid)
    except Exception as exc:
        raise SystemExit(
            f"Failed to use service account key {key_path}: {exc}\n"
            "Hint: the key may be revoked. Try another key with --key."
        )
    if isinstance(custom_token, bytes):
        custom_token = custom_token.decode("utf-8")

    result = exchange_custom_token(api_key, custom_token)
    id_token = result["idToken"]

    claims = {
        "uid": result.get("localId"),
        "email": result.get("email"),
        "role": "(set by claimAccess custom claims)",
    }
    # custom claims 会随 ID token 一起回传，这里解析出来方便核对
    try:
        import base64

        payload_segment = id_token.split(".")[1]
        payload_segment += "=" * (-len(payload_segment) % 4)
        decoded = json.loads(base64.urlsafe_b64decode(payload_segment))
        claims = {
            "uid": decoded.get("user_id") or decoded.get("sub"),
            "email": decoded.get("email"),
            "role": decoded.get("role"),
            "orgId": decoded.get("orgId"),
        }
    except Exception:
        pass

    print(f"[get_id_token] service account key: {key_path}", file=sys.stderr)
    print(f"[get_id_token] account: {email} ({uid})", file=sys.stderr)
    print(f"[get_id_token] token identity: {claims}", file=sys.stderr)
    print(id_token)
    return 0


if __name__ == "__main__":
    sys.exit(main())
