import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import Result from "../components/Result";
import SearchForm from "../components/SearchForm";
import { useI18n } from "../i18n/LanguageContext";
import { wakeUp } from "../lib/api";
import { useTitle } from "../lib/hooks";
import type { Category, PendingSearch, SearchResponse } from "../lib/types";

/** Real answers of this app, saved with scripts/save_examples.py. One per category. */
const EXAMPLES = { en: () => import("../examples/en.json"), az: () => import("../examples/az.json") };

type Examples = Record<Category, SearchResponse>;

/** What a visitor sees: the search box, and what an answer looks like. */
export default function Landing() {
  const { t, lang } = useI18n();
  const navigate = useNavigate();
  const draft = (useLocation().state as { draft?: PendingSearch } | null)?.draft;
  const [text, setText] = useState(draft?.query ?? "");
  const [category, setCategory] = useState<Category>(draft?.category ?? "movies");
  const [shown, setShown] = useState(category);
  const examples = useQuery({
    queryKey: ["examples", lang],
    queryFn: async () => (await EXAMPLES[lang]()).default as unknown as Examples,
    staleTime: Infinity,
  });
  const example = examples.data?.[shown];
  useTitle();
  useEffect(wakeUp, []);

  async function signUp(search: PendingSearch) {
    await navigate(".", { replace: true, state: { draft: search } }); // for the back button
    await navigate("/register", { state: { search } });
  }

  return (
    <>
      <h1 className="tagline">{t("tagline")}</h1>
      <SearchForm
        text={text}
        onText={setText}
        category={category}
        onCategory={setCategory}
        onCategoryShown={setShown}
        onSearch={(search) => void signUp(search)}
      />
      <p className="soft">
        {t("landing.note")}{" "}
        <Link className="link" to="/register">{t("landing.create")}</Link> {t("landing.or")}{" "}
        <Link className="link" to="/login">{t("landing.signIn")}</Link>.
      </p>
      {example && (
        <>
          <p className="memory example">“{example.query}”</p>
          <Result key={`${lang}-${shown}`} answer={example} />
        </>
      )}
    </>
  );
}
