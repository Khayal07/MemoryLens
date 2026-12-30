import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { ErrorNotice, Loading, useErrorText } from "../components/Notice";
import Poster from "../components/Poster";
import { useI18n } from "../i18n/LanguageContext";
import { api } from "../lib/api";
import { useOnce, useTitle } from "../lib/hooks";
import { siteName, webUrl } from "../lib/links";
import type { DailyState } from "../lib/types";

export default function Daily() {
  const { t } = useI18n();
  const daily = useQuery({ queryKey: ["daily"], queryFn: api.daily, refetchOnWindowFocus: true });
  useTitle(t("daily.title"));
  return (
    <>
      <h1>{t("daily.title")}</h1>
      {daily.isPending && <Loading />}
      {daily.isError && <ErrorNotice error={daily.error} retry={() => void daily.refetch()} />}
      {daily.data && <Today day={daily.data} />}
    </>
  );
}

function Today({ day }: { day: DailyState }) {
  const { t } = useI18n();
  const hidden = day.clues_total - day.clues.length;
  return (
    <div className="daily">
      <p className="soft">
        {t("daily.number", { number: day.number, category: t(`category.${day.category}`) })}
      </p>
      {!day.finished && <p>{t("daily.intro", { limit: day.guess_limit })}</p>}
      <ol className="clues">
        {day.clues.map((clue, i) => <li key={i}>{clue}</li>)}
        {Array.from({ length: hidden }, (_, i) => (
          <li key={`hidden-${i}`} className="hidden">{t("daily.hidden")}</li>
        ))}
      </ol>
      {day.finished ? <Outcome day={day} /> : <Guess day={day} />}
    </div>
  );
}

function Guess({ day }: { day: DailyState }) {
  const { t } = useI18n();
  const errorText = useErrorText();
  const queryClient = useQueryClient();
  const [text, setText] = useState("");
  const guess = useMutation({
    mutationFn: (guess: string) => api.guess(day.number, guess),
    onSuccess: (next) => {
      setText("");
      queryClient.setQueryData(["daily"], next);
    },
    // A new day began, or it was finished in another tab.
    onError: () => queryClient.invalidateQueries({ queryKey: ["daily"] }),
  });
  const send = useOnce(guess.mutate);
  function submit(event: FormEvent) {
    event.preventDefault();
    if (text.trim()) send(text.trim());
  }
  return (
    <form className="inline" onSubmit={submit}>
      <input
        aria-label={t("daily.guess")}
        placeholder={t("daily.guess")}
        maxLength={200}
        value={text}
        onChange={(e) => setText(e.target.value)}
      />
      <button className="go" disabled={!text.trim() || guess.isPending}>
        {t(guess.isPending ? "daily.busy" : "daily.go")}
      </button>
      <p role="status">
        {guess.isError
          ? errorText(guess.error, { conflict: t("daily.stale") })
          : day.correct === false && t("daily.wrong", { left: day.guess_limit - day.guesses_used })}
      </p>
    </form>
  );
}

function Outcome({ day }: { day: DailyState }) {
  const { t } = useI18n();
  const [copied, setCopied] = useState(false);
  const score = { number: day.number, used: day.guesses_used, limit: day.guess_limit };
  const result = t(day.solved ? "daily.result.solved" : "daily.result.failed", score);
  const source = webUrl(day.answer?.source_url ?? null);
  return (
    <div className="outcome">
      <Poster url={day.answer?.image_url ?? null} title="" />
      <div>
        <p className="soft" role="status">{t(day.solved ? "daily.solved" : "daily.failed", score)}</p>
        <h2>{day.answer?.title}</h2>
        {source && (
          <a className="link" href={source.href} target="_blank" rel="noopener">
            {t("details.source", { site: siteName(source) })}
          </a>
        )}
        <p>{t("daily.next")}</p>
        <button
          className="quiet"
          onClick={() => void navigator.clipboard.writeText(result).then(() => setCopied(true))}
        >
          {t(copied ? "daily.copied" : "daily.copy")}
        </button>
      </div>
    </div>
  );
}
