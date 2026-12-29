import React, { useEffect } from "react";

// Microsoft 应用的 OAuth 客户端 ID
export const MICROSOFT_CLIENT_ID: string =
  import.meta.env.VITE_MICROSOFT_CLIENT_ID || "dca5f544-2097-41ff-b0e1-f57b23c2e7ec";

// Microsoft Entra ID（Azure AD）租户 ID
export const MICROSOFT_TENANT_ID: string =
  import.meta.env.VITE_MICROSOFT_TENANT_ID || "common";

export const getMicrosoftRedirectUri = (): string =>
  import.meta.env.VITE_MICROSOFT_REDIRECT_URI ||
  `${window.location.origin}/login`;

interface MicrosoftSignInButtonProps {
  /** 获取到 authorization code 后的回调 */
  onAuthCode: (code: string) => void;
  onError?: (message: string) => void;
}

/**
 * Microsoft OAuth 2.0 登入按钮
 *
 * 流程：
 * 1. 点击按钮 → 重定向到 Microsoft 登入页面
 * 2. 用户登入 → Microsoft 重定向回应用（带 authorization code）
 * 3. 页面解析 URL 中的 code 参数
 * 4. 调用 onAuthCode 回调，传递 code 给后端验证
 */
export const MicrosoftSignInButton: React.FC<MicrosoftSignInButtonProps> = ({
  onAuthCode,
  onError,
}) => {
  useEffect(() => {
    // 页面加载时，检查 URL 中是否有 authorization code
    const params = new URLSearchParams(window.location.search);
    const code = params.get("code");
    const state = params.get("state");
    const error = params.get("error");
    const errorDescription = params.get("error_description");

    if (error) {
      onError?.(
        `Microsoft 登入失败: ${error}. ${errorDescription || ""}`
      );
      return;
    }

    const savedState = sessionStorage.getItem("microsoft_oauth_state");
    if (code && savedState && state === savedState) {
      // 清除 URL 中的查询参数
      window.history.replaceState({}, document.title, window.location.pathname);
      sessionStorage.removeItem("microsoft_oauth_state");

      // 传递 code 给父组件处理
      onAuthCode(code);
    }
  }, [onAuthCode, onError]);

  const handleMicrosoftLogin = () => {
    if (!MICROSOFT_CLIENT_ID || !MICROSOFT_TENANT_ID) {
      onError?.("Microsoft OAuth 配置缺失，请检查环境变量");
      return;
    }

    // 生成随机 state（防 CSRF 攻击）
    const state = crypto.randomUUID();
    sessionStorage.setItem("microsoft_oauth_state", state);
    const scope = "openid profile email";
    const responseType = "code";
    const redirectUri = getMicrosoftRedirectUri();

    const authorizationUrl =
      `https://login.microsoftonline.com/${MICROSOFT_TENANT_ID}/oauth2/v2.0/authorize?` +
      `client_id=${encodeURIComponent(MICROSOFT_CLIENT_ID)}&` +
      `response_type=${encodeURIComponent(responseType)}&` +
      `redirect_uri=${encodeURIComponent(redirectUri)}&` +
      `response_mode=query&` +
      `scope=${encodeURIComponent(scope)}&` +
      `state=${encodeURIComponent(state)}`;

    // 重定向到 Microsoft 登入页面
    window.location.href = authorizationUrl;
  };

  return (
    <button
      onClick={handleMicrosoftLogin}
      style={{
        padding: "10px 20px",
        fontSize: "16px",
        backgroundColor: "#0078D4", // Microsoft 蓝
        color: "white",
        border: "none",
        borderRadius: "4px",
        cursor: "pointer",
        display: "flex",
        alignItems: "center",
        gap: "10px",
        justifyContent: "center",
        width: "100%",
        maxWidth: "300px",
      }}
      title="使用 Microsoft 账户（@chhsban.edu.my）登入"
    >
      <svg
        width="20"
        height="20"
        viewBox="0 0 23 23"
        fill="currentColor"
      >
        <rect x="1" y="1" width="9" height="9" fill="currentColor" />
        <rect x="13" y="1" width="9" height="9" fill="currentColor" />
        <rect x="1" y="13" width="9" height="9" fill="currentColor" />
        <rect x="13" y="13" width="9" height="9" fill="currentColor" />
      </svg>
      <span>使用 Microsoft 账户登入</span>
    </button>
  );
};

export default MicrosoftSignInButton;
