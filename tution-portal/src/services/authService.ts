import axios from "axios";
import apiClient from "@/utils/api";
import { getMicrosoftRedirectUri } from "@/components/common/MicrosoftSignInButton";

export interface AuthVerifyResponse {
  token: string;
  teacher_id: string;
  teacher_name: string;
  permission: "teacher" | "viewer" | "admin" | "super_admin" | "classroom_manager" | "dorm_supervisor";
  email: string;
}

function extractErrorMessage(error: unknown, fallback: string): string {
  if (axios.isAxiosError(error)) {
    if (!error.response) {
      throw new Error("無法連線到登入服務，請檢查網路後再試");
    }
    const apiError = error.response.data as
      | { error?: string; message?: string; code?: string }
      | undefined;
    const microsoftCodeMessages: Record<string, string> = {
      MICROSOFT_REDIRECT_MISMATCH: "Microsoft 回调地址未注册，请检查应用重定向 URI",
      MICROSOFT_CLIENT_REJECTED: "Microsoft 应用验证失败，请检查客户端 ID 或密钥",
      MICROSOFT_CODE_EXPIRED: "Microsoft 登录状态已过期，请重新点击登入",
      MICROSOFT_TOKEN_INVALID: "Microsoft 登录凭证无效，请重新登入",
      MICROSOFT_PROVIDER_UNAVAILABLE: "Microsoft 登录服务暂时无响应，请稍后重试",
    };
    if (apiError?.code && microsoftCodeMessages[apiError.code]) {
      return microsoftCodeMessages[apiError.code];
    }
    return apiError?.error || apiError?.message || fallback;
  }
  if (error instanceof Error) {
    return error.message;
  }
  return fallback;
}

function persistSession(authData: AuthVerifyResponse): void {
  localStorage.setItem("auth_token", authData.token);
  localStorage.setItem(
    "auth_user",
    JSON.stringify({
      teacherId: authData.teacher_id,
      teacherName: authData.teacher_name,
      email: authData.email,
      permission: authData.permission,
    }),
  );
}

/**
 * 私人 Google 帳號登入（唯一的登入方式）：把 Google 按鈕取得的 ID token 交給後端驗證，成功直接建立 session。
 * 尚未綁定或尚未開放登入時，後端會回傳說明訊息（顯示給使用者）。
 */
export const loginWithGoogle = async (credential: string): Promise<AuthVerifyResponse> => {
  try {
    const response = await apiClient.post<{ success: boolean; data: AuthVerifyResponse }>(
      "/auth/google",
      { credential },
    );
    const authData = response.data.data;
    persistSession(authData);
    return authData;
  } catch (error) {
    throw new Error(extractErrorMessage(error, "Google 登入失敗，請稍後再試"));
  }
};

/**
 * Microsoft OAuth 登入：用 authorization code 交給後端驗證
 */
export const loginWithMicrosoftCode = async (code: string): Promise<AuthVerifyResponse> => {
  try {
    const response = await apiClient.post<{ success: boolean; data: AuthVerifyResponse }>(
      "/auth/microsoft",
      {
        code,
        redirectUri: getMicrosoftRedirectUri(),
      },
    );
    const authData = response.data.data;
    persistSession(authData);
    return authData;
  } catch (error) {
    throw new Error(extractErrorMessage(error, "Microsoft 登入失敗，請稍後再試"));
  }
};

/**
 * 從 localStorage 恢復認證會話
 * @returns 認證用戶信息或 null
 */
export const restoreSession = () => {
  try {
    const token = localStorage.getItem("auth_token");
    const userStr = localStorage.getItem("auth_user");

    if (token && userStr) {
      return {
        token,
        user: JSON.parse(userStr),
      };
    }

    return null;
  } catch (error) {
    console.error("Failed to restore session:", error);
    clearSession();
    return null;
  }
};

/**
 * 清除認證會話
 */
export const clearSession = () => {
  localStorage.removeItem("auth_token");
  localStorage.removeItem("auth_user");
};

/**
 * 獲取當前認證狀態
 */
export const getAuthStatus = () => {
  const token = localStorage.getItem("auth_token");
  const userStr = localStorage.getItem("auth_user");

  if (!token || !userStr) {
    return null;
  }

  try {
    return {
      token,
      user: JSON.parse(userStr),
      isAuthenticated: true,
    };
  } catch {
    return null;
  }
};
