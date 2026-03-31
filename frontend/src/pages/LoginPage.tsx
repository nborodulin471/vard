import { FormEvent, useState } from "react";
import { useTranslation } from "react-i18next";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { VardLogo } from "../components/brand/VardLogo";

export const LoginPage = (): JSX.Element => {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const location = useLocation();
  const { isAuthenticated, login } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (isAuthenticated) {
    return <Navigate to="/projects" replace />;
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>): Promise<void> => {
    event.preventDefault();
    const normalizedEmail = email.trim().toLowerCase();

    if (!normalizedEmail || !password.trim()) {
      return;
    }

    setIsSubmitting(true);
    setError(null);

    try {
      await login({
        email: normalizedEmail,
        password,
      });

      const nextPath = (location.state as { from?: { pathname?: string } } | null)?.from?.pathname ?? "/projects";
      navigate(nextPath, { replace: true });
    } catch (authError) {
      setError(authError instanceof Error ? authError.message : t("auth.authFailed"));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="pageContainer authPage">
      <section className="surface authCard">
        <div className="authBrand">
          <VardLogo size="lg" />
        </div>
        <h1 className="loginHeading">{t("auth.loginTitle")}</h1>

        <form className="authForm" onSubmit={(event) => void handleSubmit(event)}>
          <input
            type="email"
            placeholder={t("auth.email")}
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            disabled={isSubmitting}
            aria-label={t("auth.email")}
          />
          <input
            type="password"
            placeholder={t("auth.password")}
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            disabled={isSubmitting}
            aria-label={t("auth.password")}
          />
          <button type="submit" className="authPrimaryButton" disabled={isSubmitting}>
            {isSubmitting ? t("auth.pleaseWait") : t("auth.signInButton")}
          </button>
        </form>

        {error ? <p className="errorLine">{error}</p> : null}
      </section>
    </div>
  );
};
