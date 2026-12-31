import { useState, type FormEvent } from "react";
import { Link, Navigate, useLocation } from "react-router-dom";
import { useErrorText, WakingUp } from "../components/Notice";
import { useI18n } from "../i18n/LanguageContext";
import { api } from "../lib/api";
import { useTitle } from "../lib/hooks";
import type { PendingSearch } from "../lib/types";
import { useAuth } from "./AuthContext";

/** What the visitor was doing when an account became necessary. */
interface Interrupted {
  from?: string;
  search?: PendingSearch;
}

export default function Account({ mode }: { mode: "login" | "register" }) {
  const { t } = useI18n();
  const auth = useAuth();
  const errorText = useErrorText();
  const interrupted = (useLocation().state ?? {}) as Interrupted;
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useTitle(t(`${mode}.title`));

  // "unreachable": the password was right, but the server is busy. The next page can retry.
  if (auth.status === "member" || auth.status === "unreachable") {
    return <Navigate to={interrupted.from ?? "/"} state={{ search: interrupted.search }} replace />;
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (mode === "register" && password.length < 8) return setError(t("register.short"));
    setBusy(true);
    setError("");
    try {
      await auth.signIn(await api[mode](email, password));
    } catch (err) {
      setError(errorText(err, { unauthorized: t("login.wrong"), conflict: t("register.taken") }));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="account">
      <h1>{t(`${mode}.title`)}</h1>
      {interrupted.search ? (
        <p className="soft">{t("account.pending", { query: interrupted.search.query })}</p>
      ) : (
        <p className="soft">{t(`${mode}.hint`)}</p>
      )}
      <form onSubmit={submit}>
        <label htmlFor="email">{t("account.email")}</label>
        <input
          id="email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />
        <label htmlFor="password">{t("account.password")}</label>
        <input
          id="password"
          type="password"
          autoComplete={mode === "login" ? "current-password" : "new-password"}
          aria-describedby={mode === "register" ? "password-rule" : undefined}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          maxLength={128}
          required
        />
        {mode === "register" && <p id="password-rule" className="soft small">{t("register.rule")}</p>}
        <p className="error" role="alert">{error}</p>
        <button className="go" disabled={busy}>{t(busy ? `${mode}.busy` : `${mode}.title`)}</button>
        {busy && <WakingUp />}
      </form>
      <p className="soft">
        {t(`${mode}.other`)}{" "}
        <Link className="link" to={mode === "login" ? "/register" : "/login"} state={interrupted}>
          {t(mode === "login" ? "register.title" : "login.title")}
        </Link>
      </p>
    </div>
  );
}
