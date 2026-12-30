import { Suspense, useEffect, useState } from "react";
import { Link, Outlet, ScrollRestoration, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { useI18n, type Lang } from "../i18n/LanguageContext";
import { applyTheme, currentTheme, type Theme } from "../lib/theme";
import { useTyping } from "../lib/hooks";
import Choice from "./Choice";
import Icon from "./Icon";
import { Loading } from "./Notice";

const PAGES = [
  ["/", "search"],
  ["/history", "history"],
  ["/collections", "collections"],
  ["/constellation", "map"],
  ["/challenge", "daily"],
  ["/analytics", "usage"],
] as const;
/** On phones the last three pages are under "More". */
const TABS = [PAGES[0], PAGES[1], PAGES[2], ["/more", "more"]] as const;
const UNDER_MORE: string[] = PAGES.slice(3).map(([path]) => path);

const SOURCES = [
  ["TMDB", "https://www.themoviedb.org"],
  ["iTunes", "https://music.apple.com"],
  ["Open Library", "https://openlibrary.org"],
  ["RAWG", "https://rawg.io"],
] as const;

export default function Layout() {
  const { t } = useI18n();
  const auth = useAuth();
  const { pathname } = useLocation();
  const isMember = auth.status === "member";
  useTyping();

  const isAt = (path: string) =>
    path === pathname ||
    (path === "/" && pathname.startsWith("/searches/")) ||
    (path === "/more" && UNDER_MORE.includes(pathname));

  return (
    <>
      <a className="skip" href="#main">{t("nav.skip")}</a>
      <header className="page">
        <Link className="name" to="/">Misremember</Link>
        {isMember && (
          <nav className="bar nav" aria-label={t("nav.main")}>
            {PAGES.map(([path, name]) => (
              <Link key={path} className="item" to={path} aria-current={isAt(path) ? "page" : undefined}>
                <span className="face">{t(`nav.${name}`)}</span>
              </Link>
            ))}
          </nav>
        )}
        {auth.status === "guest" && (
          <Link className="enter" to="/login">{t("login.title")}</Link>
        )}
        <Switches />
      </header>

      <main id="main" className="page" tabIndex={-1}>
        <Suspense fallback={<Loading />}>
          <Outlet />
        </Suspense>
      </main>

      <Footer />
      {isMember && (
        <nav className="bar tabs" aria-label={t("nav.main")}>
          {TABS.map(([path, name]) => (
            <Link key={path} className="item" to={path} aria-current={isAt(path) ? "page" : undefined}>
              <span className="face">
                <Icon name={name} />
                {t(`nav.${name}`)}
              </span>
            </Link>
          ))}
        </nav>
      )}
      <ScrollRestoration />
    </>
  );
}

function Switches() {
  const { t, lang, setLang } = useI18n();
  const [theme, setTheme] = useState<Theme>(currentTheme);
  useEffect(() => applyTheme(theme), [theme]);
  return (
    <div className="switches">
      <Choice
        group="theme"
        label={t("theme")}
        options={[
          { value: "dark", face: <Icon name="dark" />, name: t("theme.dark") },
          { value: "light", face: <Icon name="light" />, name: t("theme.light") },
        ]}
        value={theme}
        onChange={setTheme}
      />
      <Choice<Lang>
        group="lang"
        label={t("language")}
        options={[
          { value: "en", face: "EN", name: "English" },
          { value: "az", face: "AZ", name: "Azərbaycanca" },
        ]}
        value={lang}
        onChange={setLang}
      />
    </div>
  );
}

function Footer() {
  const { t } = useI18n();
  const auth = useAuth();
  const navigate = useNavigate();
  return (
    <footer className="page">
      {auth.status === "member" && (
        <p>
          {t("account.signedIn", { email: auth.user.email })}{" "}
          <button
            className="link"
            onClick={async () => {
              // First and at once, or the private page would still be there and ask to sign in.
              await navigate("/", { flushSync: true });
              auth.signOut();
            }}
          >
            {t("account.signOut")}
          </button>
        </p>
      )}
      <p>
        {t("footer.sources")}{" "}
        {SOURCES.map(([name, url], i) => (
          <span key={name}>
            {i > 0 && (i === SOURCES.length - 1 ? ` ${t("footer.and")} ` : ", ")}
            <a className="link" href={url} target="_blank" rel="noopener">{name}</a>
          </span>
        ))}
        . {t("footer.tmdb")}
      </p>
    </footer>
  );
}
