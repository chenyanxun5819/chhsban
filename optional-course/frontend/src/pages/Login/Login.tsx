import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useAuth } from "@/context/AuthContext";
import { loginWithGoogle, loginWithMicrosoftCode } from "@/services/authService";
import { GoogleSignInButton } from "@/components/common/GoogleSignInButton";
import { MicrosoftSignInButton } from "@/components/common/MicrosoftSignInButton";
import { LanguageToggle } from "@/components/common/LanguageToggle";

/** 登入頁：支持 Google（個人帳號）和 Microsoft（@chhsban.edu.my）兩種登入方式 */
const Login: React.FC = () => {
  const navigate = useNavigate();
  const { t } = useTranslation();
  const { completeLogin, isAuthenticated } = useAuth();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (isAuthenticated) navigate("/");
  }, [isAuthenticated, navigate]);

  const handleGoogleCredential = async (credential: string) => {
    try {
      setLoading(true);
      setError(null);
      completeLogin(await loginWithGoogle(credential));
      navigate("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : t("login.googleFailed"));
    } finally {
      setLoading(false);
    }
  };

  const handleMicrosoftCode = async (code: string) => {
    try {
      setLoading(true);
      setError(null);
      completeLogin(await loginWithMicrosoftCode(code));
      navigate("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Microsoft 登入失敗，請稍後重試");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="login-page">
      <div className="login-card">
        <LanguageToggle className="login-lang-toggle" />
        <h1>{t("common.appTitle")}</h1>
        <p className="subtitle">{t("login.subtitle")}</p>

        {error && <p className="error-text">{error}</p>}

        <div style={{ marginBottom: 24 }}>
          <p style={{ marginBottom: 12, fontWeight: 500 }}>推薦使用學校帳號：</p>
          <MicrosoftSignInButton onAuthCode={handleMicrosoftCode} onError={setError} />
        </div>

        <div style={{ marginBottom: 24 }}>
          <p style={{ marginBottom: 12, fontWeight: 500 }}>或使用個人 Google 帳號：</p>
          <GoogleSignInButton onCredential={handleGoogleCredential} onError={setError} />
        </div>

        {loading && <p style={{ marginTop: 12 }}>{t("login.loggingIn")}</p>}

        <p style={{ color: "#666", fontSize: 14, marginTop: 24 }}>{t("login.noAccessHint")}</p>
      </div>
    </div>
  );
};

export default Login;
