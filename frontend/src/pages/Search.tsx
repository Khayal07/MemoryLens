import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { Notice, useErrorText } from "../components/Notice";
import Result from "../components/Result";
import SearchForm, { MAX_LENGTH } from "../components/SearchForm";
import Waiting from "../components/Waiting";
import { useI18n } from "../i18n/LanguageContext";
import { api, ApiError } from "../lib/api";
import { useOnce, useTitle } from "../lib/hooks";
import type { Category, PendingSearch, SearchResponse } from "../lib/types";

/** What brought the user here: a search typed before signing in, or an answer that has
 *  just arrived. */
interface Arrival {
  search?: PendingSearch;
  fresh?: boolean;
}

/** The search box, with the answer of a past search below it if there is one. */
export default function Search({ answer }: { answer?: SearchResponse }) {
  const { t, lang } = useI18n();
  const errorText = useErrorText();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { pathname, state } = useLocation();
  const arrival = (state ?? {}) as Arrival;
  const [text, setText] = useState(answer?.query ?? arrival.search?.query ?? "");
  const [category, setCategory] = useState<Category>(
    answer?.category ?? arrival.search?.category ?? "movies",
  );
  useTitle(answer?.results[0]?.title);

  // An answer that arrives after the user went to another page must not pull them back. The
  // address changes at the click, this page stays until the next one has loaded.
  const here = useRef(true);
  useEffect(() => {
    here.current = true;
    return () => {
      here.current = false;
    };
  }, []);

  const search = useMutation({
    mutationFn: ({ category, query }: PendingSearch) => api.search(category, query, lang),
    onSuccess: (found) => {
      queryClient.setQueryData(["search", String(found.search_id)], found);
      for (const key of ["history", "map", "usage"]) {
        void queryClient.invalidateQueries({ queryKey: [key] });
      }
      if (here.current && window.location.pathname === pathname) {
        void navigate(`/searches/${found.search_id}`, { state: { fresh: true } });
      }
    },
    onError: (error, asked) => {
      // The search goes on after signing in again.
      if (error instanceof ApiError && error.code === "session_expired") {
        void navigate("/login", { state: { search: asked } });
      }
    },
  });

  const send = useOnce(search.mutate);
  function run(next: PendingSearch) {
    setText(next.query);
    setCategory(next.category);
    send(next);
  }

  const started = useRef(false);
  useEffect(() => {
    if (!arrival.search || started.current) return;
    started.current = true;
    void navigate(".", { replace: true, state: null }); // reloading must not search again
    search.mutate(arrival.search);
  }, [arrival.search, navigate, search]);

  const best = answer?.results[0];
  return (
    <>
      {!best && <h1 className="sr">{t("nav.search")}</h1>}
      <SearchForm
        text={text}
        onText={setText}
        category={category}
        onCategory={setCategory}
        busy={search.isPending}
        onSearch={run}
        error={search.error && errorText(search.error)}
      />
      {search.isPending && <Waiting text={t("search.wait")} wide={category === "games"} />}
      {!search.isPending && answer && (
        <>
          {answer.suggestion && (
            <div className="aside">
              <p>
                {answer.suggestion.message ||
                  t("suggest.sounds", { category: t(`category.${answer.suggestion.suspected_category}`) })}
              </p>
              <button
                className="quiet"
                onClick={() =>
                  run({ category: answer.suggestion!.suspected_category, query: answer.query })
                }
              >
                {t("suggest.go", { category: t(`category.${answer.suggestion.suspected_category}`) })}
              </button>
            </div>
          )}
          {best ? (
            <Result answer={answer} own announce={arrival.fresh} />
          ) : (
            <Notice title={t("search.nothing")} announce={arrival.fresh}>
              <p>{t("search.nothingHint")}</p>
            </Notice>
          )}
          {answer.clarifying_question && (
            <Clarify
              question={answer.clarifying_question}
              onAnswer={(detail) =>
                run({ category: answer.category, query: withDetail(answer.query, detail) })
              }
            />
          )}
        </>
      )}
      {!search.isPending && !answer && (
        <section className="examples">
          <h2>{t("search.examples")}</h2>
          <ul>
            {([1, 2] as const).map((n) => {
              const query = t(`example.${category}.${n}`);
              return (
                <li key={n}>
                  <button className="link" onClick={() => run({ category, query })}>{query}</button>
                </li>
              );
            })}
          </ul>
        </section>
      )}
    </>
  );
}

/** The detail always fits: a long memory loses its end instead. */
function withDetail(memory: string, detail: string): string {
  const start = memory.slice(0, MAX_LENGTH - detail.length - 2).replace(/[\s.]+$/, "");
  return `${start}. ${detail}`;
}

/** Asked when the best match is weak: one detail that would separate the candidates. */
function Clarify({ question, onAnswer }: { question: string; onAnswer: (detail: string) => void }) {
  const { t } = useI18n();
  const [detail, setDetail] = useState("");
  function submit(event: FormEvent) {
    event.preventDefault();
    if (detail.trim()) onAnswer(detail.trim());
  }
  return (
    <section className="aside">
      <h2>{t("clarify.label")}</h2>
      <p id="question">{question}</p>
      <form className="inline" onSubmit={submit}>
        <input
          aria-label={t("clarify.answer")}
          aria-describedby="question"
          placeholder={t("clarify.answer")}
          maxLength={300}
          value={detail}
          onChange={(e) => setDetail(e.target.value)}
        />
        <button className="quiet" disabled={!detail.trim()}>{t("clarify.go")}</button>
      </form>
    </section>
  );
}
