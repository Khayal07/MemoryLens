import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { en, type Key } from "../i18n/en";
import { useI18n } from "../i18n/LanguageContext";
import { ApiError } from "../lib/api";
import { useAnnounced, useSlow, useTitle } from "../lib/hooks";

/** What the user reads when a request fails. `own` has better words for the codes a
 *  screen knows about: "conflict" means something else for an email than for a name. */
export function useErrorText() {
  const { t } = useI18n();
  return (error: unknown, own: Record<string, string> = {}): string => {
    if (!(error instanceof ApiError)) return t("error.offline"); // fetch itself failed
    const key = `error.${error.code}`;
    return own[error.code] ?? t(key in en ? (key as Key) : "error.unknown");
  };
}

interface NoticeProps {
  title: string;
  as?: "h1" | "h2";
  announce?: boolean;
  children?: ReactNode;
}

export function Loading() {
  const { t } = useI18n();
  const slow = useSlow(3000);
  return <p className="soft loading" role="status">{t(slow ? "loading.longer" : "loading")}</p>;
}

/** Below a button that is waiting for the server. Says nothing if the reply comes soon. */
export function WakingUp() {
  const { t } = useI18n();
  const slow = useSlow(3000);
  return <p className="soft small" role="status">{slow && t("loading.longer")}</p>;
}

/** A whole screen or section with nothing to show, and what to do about it. */
export function Notice({ title, as: Heading = "h2", announce, children }: NoticeProps) {
  return (
    <div className="notice">
      <Heading ref={useAnnounced(announce)} tabIndex={-1}>{title}</Heading>
      {children}
    </div>
  );
}

export function ErrorNotice({ error, retry }: { error: unknown; retry: () => void }) {
  const { t } = useI18n();
  return (
    <div role="alert">
      <Notice title={t("error.title")}>
        <p>{useErrorText()(error)}</p>
        <button className="link" onClick={retry}>{t("retry")}</button>
      </Notice>
    </div>
  );
}

/** Something on the page failed, most likely because the app was updated since it was opened. */
export function Crashed() {
  const { t } = useI18n();
  return (
    <Notice title={t("error.title")} as="h1">
      <p>{t("error.crashed")}</p>
      <button className="link" onClick={() => window.location.reload()}>{t("error.reload")}</button>
    </Notice>
  );
}

export function NotFound({ title = "missing.title" }: { title?: Key }) {
  const { t } = useI18n();
  useTitle(t(title));
  return (
    <Notice title={t(title)} as="h1">
      <Link className="link" to="/">{t("missing.go")}</Link>
    </Notice>
  );
}
