import { Suspense, useEffect, useState } from "react";
import { Link, Outlet, ScrollRestoration, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { useI18n, type Lang } from "../i18n/LanguageContext";
import { applyTheme, currentTheme, type Theme } from "../lib/theme";
import { useTyping } from "../lib/hooks";
import Choice from "./Choice";
import Icon from "./Icon";
import { Loading } from "./Notice";
import Pages from "./Pages";

/** On phones the last three are under "More". */
const PAGES = [
  { path: "/", name: "search", covers: (path: string) => path.startsWith("/searches/") },
  { path: "/history", name: "history" },
  { path: "/collections", name: "collections" },
  { path: "/constellation", name: "map" },
  { path: "/challenge", name: "daily" },
  { path: "/analytics", name: "usage" },
] as const;
const [SEARCH, HISTORY, COLLECTIONS, ...REST] = PAGES;
const MORE = {
  path: "/more",
  name: "more",
  covers: (path: string) => REST.some((page) => page.path === path),
} as const;
const TABS = [SEARCH, HISTORY, COLLECTIONS, MORE] as const;

const SOURCES = [
  ["TMDB", "https://www.themoviedb.org"],
  ["iTunes", "https://music.apple.com"],
  ["Open Library", "https://openlibrary.org"],
  ["RAWG", "https://rawg.io"],
] as const;

const REPOSITORY = "https://github.com/Khayal07/Misremember";
const PORTFOLIO = "https://www.khayaliszade.com";

export default function Layout() {
  const { t } = useI18n();
  const auth = useAuth();
  const isMember = auth.status === "member";
  useTyping();

  return (
    <>
      <a className="skip" href="#main">{t("nav.skip")}</a>
      <header className="page">
        <Link className="name" to="/">Misremember</Link>
        {isMember && (
          <Pages
            name="nav"
            label={t("nav.main")}
            pages={PAGES.map((page) => ({ ...page, face: t(`nav.${page.name}`) }))}
          />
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
        <Pages
          name="tabs"
          label={t("nav.main")}
          shape={{ zoom: 1.07, band: 9 }}
          pages={TABS.map((page) => ({
            ...page,
            face: (
              <>
                <Icon name={page.name} />
                <span>{t(`nav.${page.name}`)}</span>
              </>
            ),
          }))}
        />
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
        onLand={setTheme}
      />
      <Choice<Lang>
        group="lang"
        label={t("language")}
        options={[
          { value: "en", face: "EN", name: "English" },
          { value: "az", face: "AZ", name: "Azərbaycanca" },
        ]}
        value={lang}
        onLand={setLang}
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
      <p>
        © 2026 Khayal Ismayilzada. {t("footer.rights")}{" "}
        <a className="link" href={REPOSITORY} target="_blank" rel="noopener">GitHub</a>
        {" · "}
        <a className="link" href={PORTFOLIO} target="_blank" rel="noopener">{t("footer.portfolio")}</a>
      </p>
    </footer>
  );
}
