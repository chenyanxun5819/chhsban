/**
 * 验证 Microsoft OAuth 返回的 ID token
 *
 * 流程：
 * 1. 前端用 Microsoft 登入按钮获取 authorization code
 * 2. 前端把 code 发给后端 /api/auth/microsoft
 * 3. 后端用 code + client_secret 换取 access token 和 id_token
 * 4. 后端验证 id_token 的内容
 * 5. 后端返回用户信息（email, name, 等）
 */

export interface MicrosoftIdentity {
  email: string; // 小写
  sub: string; // Microsoft 用户唯一 ID（oid）
  name?: string;
  preferred_username?: string; // UPN（User Principal Name），通常是 email
}

export type MicrosoftVerifyErrorCode =
  | "MICROSOFT_CODE_EXPIRED"
  | "MICROSOFT_REDIRECT_MISMATCH"
  | "MICROSOFT_CLIENT_REJECTED"
  | "MICROSOFT_TOKEN_INVALID"
  | "MICROSOFT_PROVIDER_UNAVAILABLE";

export type MicrosoftVerifyResult =
  | { identity: MicrosoftIdentity; errorCode?: undefined }
  | { identity?: undefined; errorCode: MicrosoftVerifyErrorCode };

/**
 * 用 authorization code 换取 access token 和 id_token
 *
 * 参考：https://docs.microsoft.com/azure/active-directory/develop/v2-oauth2-auth-code-flow
 */
export async function exchangeMicrosoftCode(
  code: string,
  clientId: string,
  clientSecret: string,
  tenantId: string,
  redirectUri: string,
): Promise<{ accessToken: string; idToken: string } | null> {
  try {
    const tokenEndpoint = `https://login.microsoftonline.com/${tenantId}/oauth2/v2.0/token`;

    const response = await fetch(tokenEndpoint, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({
        client_id: clientId,
        scope: "openid profile email",
        code,
        redirect_uri: redirectUri,
        grant_type: "authorization_code",
        client_secret: clientSecret,
      }).toString(),
    });

    if (!response.ok) {
      const error = await response.text();
      console.error("Microsoft token exchange failed:", error);
      return null;
    }

    const data = (await response.json()) as {
      access_token?: string;
      id_token?: string;
      error?: string;
    };

    if (!data.id_token || !data.access_token) {
      console.error("Missing token in response");
      return null;
    }

    return {
      accessToken: data.access_token,
      idToken: data.id_token,
    };
  } catch (error) {
    console.error("Error exchanging code:", error);
    return null;
  }
}

/**
 * 解析并验证 Microsoft ID token（JWT）
 *
 * ⚠️ 注意：这里我们只做基本的 JWT 解析（不验证签章）
 * 因为我们已经通过 HTTPS 从 Microsoft 官方端点拿到了 token，
 * 所以风险可控。
 */
function decodeJwt(token: string): any {
  const parts = token.split(".");
  if (parts.length !== 3) return null;

  try {
    // 解析 payload（第二部分）
    const payload = parts[1];
    const decoded = atob(payload.replace(/-/g, "+").replace(/_/g, "/"));
    return JSON.parse(decoded);
  } catch {
    return null;
  }
}

/**
 * 从 Microsoft ID token 提取用户身份
 *
 * 返回 null 表示 token 无效或格式不符
 */
export function parseMicrosoftIdentity(idToken: string): MicrosoftIdentity | null {
  const payload = decodeJwt(idToken);

  if (!payload) return null;

  // 检查必要字段
  if (!payload.email && !payload.preferred_username) return null;
  if (!payload.oid) return null;

  // 获取邮箱（优先使用 email，否则使用 preferred_username）
  const email = (payload.email || payload.preferred_username || "").toLowerCase().trim();

  if (!email) return null;

  return {
    email,
    sub: String(payload.oid),
    name: payload.name,
    preferred_username: payload.preferred_username,
  };
}

/**
 * 完整的 Microsoft OAuth 认证流程
 *
 * 调用方式（来自 Worker）：
 * const identity = await verifyMicrosoftCode(
 *   code,
 *   env.MICROSOFT_CLIENT_ID,
 *   env.MICROSOFT_CLIENT_SECRET,
 *   env.MICROSOFT_TENANT_ID,
 *   "https://tution-portal.pages.dev/auth/callback"
 * );
 */
export async function verifyMicrosoftCode(
  code: string,
  clientId: string,
  tenantId: string,
  clientSecret: string,
  redirectUri: string,
): Promise<MicrosoftIdentity | null> {
  // 1. 用 code 换取 token
  const tokens = await exchangeMicrosoftCode(
    code,
    clientId,
    clientSecret,
    tenantId,
    redirectUri,
  );

  if (!tokens) {
    console.warn("Failed to exchange Microsoft code for tokens");
    return null;
  }

  // 2. 解析 ID token
  const identity = parseMicrosoftIdentity(tokens.idToken);

  if (!identity) {
    console.warn("Failed to parse Microsoft identity from token");
    return null;
  }

  return identity;
}

export async function verifyMicrosoftCodeDetailed(
  code: string,
  clientId: string,
  tenantId: string,
  clientSecret: string,
  redirectUri: string,
): Promise<MicrosoftVerifyResult> {
  const tokenEndpoint = `https://login.microsoftonline.com/${tenantId}/oauth2/v2.0/token`;

  try {
    const response = await fetch(tokenEndpoint, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({
        client_id: clientId,
        scope: "openid profile email",
        code,
        redirect_uri: redirectUri,
        grant_type: "authorization_code",
        client_secret: clientSecret,
      }).toString(),
    });

    if (!response.ok) {
      const errorText = await response.text();
      let errorCode: string | undefined;
      try {
        errorCode = (JSON.parse(errorText) as { error?: string }).error;
      } catch {
        errorCode = undefined;
      }

      console.warn("Microsoft token exchange failed", {
        status: response.status,
        errorCode,
      });

      if (errorCode === "invalid_grant") {
        return { errorCode: "MICROSOFT_CODE_EXPIRED" };
      }
      if (errorCode === "redirect_uri_mismatch" || errorText.includes("redirect_uri")) {
        return { errorCode: "MICROSOFT_REDIRECT_MISMATCH" };
      }
      if (errorCode === "invalid_client" || errorCode === "unauthorized_client") {
        return { errorCode: "MICROSOFT_CLIENT_REJECTED" };
      }
      return { errorCode: "MICROSOFT_PROVIDER_UNAVAILABLE" };
    }

    const data = (await response.json()) as {
      access_token?: string;
      id_token?: string;
    };

    if (!data.id_token || !data.access_token) {
      return { errorCode: "MICROSOFT_TOKEN_INVALID" };
    }

    const identity = parseMicrosoftIdentity(data.id_token);
    if (!identity) {
      return { errorCode: "MICROSOFT_TOKEN_INVALID" };
    }

    return { identity };
  } catch (error) {
    console.warn("Microsoft token exchange request failed", error);
    return { errorCode: "MICROSOFT_PROVIDER_UNAVAILABLE" };
  }
}
