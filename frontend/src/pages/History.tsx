import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { ErrorNotice, Notice } from "../components/Notice";
import Poster from "../components/Poster";
import { useI18n, type Lang } from "../i18n/LanguageContext";
import { api } from "../lib/api";
import { useTitle } from "../lib/hooks";
import type { SearchSummary } from "../lib/types";

const DAY = 24 * 60 * 60 * 1000;

export default function History() {
  const { t, lang } = useI18n();
  const history = useQuery({ queryKey: ["history"], queryFn: api.history });
  useTitle(t("nav.history"));

  const dayName = (date: Date) => {
    const midnight = new Date().setHours(0, 0, 0, 0);
    if (date.getTime() >= midnight) return t("history.today");
    if (date.getTime() >= midnight - DAY) return t("history.yesterday");
    return longDate(date, lang);
  };

  return (
    <>
      <h1>{t("nav.history")}</h1>
      {history.isPending && <p className="soft">{t("loading")}</p>}
      {history.isError && <ErrorNotice error={history.error} retry={() => void history.refetch()} />}
      {history.data?.length === 0 && (
        <Notice title={t("history.empty")}>
          <Link className="link" to="/">{t("history.start")}</Link>
        </Notice>
      )}
      {byDay(history.data ?? [], dayName).map(([day, searches]) => (
        <section key={day} className="day">
          <h2>{day}</h2>
          <ul>
            {searches.map((search) => (
              <li key={search.id}>
                <Link to={`/searches/${search.id}`}>
                  <Poster url={search.top_image} title="" />
                  <span>
                    <span className="memory">{search.query}</span>
                    <span className="soft">{search.top_title ?? t("search.nothing")}</span>
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </>
  );
}

/** The searches come newest first, so each day is one run of them. */
function byDay(searches: SearchSummary[], dayName: (date: Date) => string) {
  const days: [string, SearchSummary[]][] = [];
  for (const search of searches) {
    const day = dayName(new Date(search.created_at));
    if (days.at(-1)?.[0] === day) days.at(-1)![1].push(search);
    else days.push([day, [search]]);
  }
  return days;
}

function longDate(date: Date, lang: Lang): string {
  const sameYear = date.getFullYear() === new Date().getFullYear();
  return date.toLocaleDateString(lang, {
    day: "numeric",
    month: "long",
    year: sameYear ? undefined : "numeric",
  });
}
