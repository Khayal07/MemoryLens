import { useLayoutEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { useI18n } from "../i18n/LanguageContext";
import { CATEGORIES, type Category, type PendingSearch } from "../lib/types";
import Choice from "./Choice";
import VoiceButton from "./VoiceButton";

interface Props {
  text: string;
  onText: (text: string) => void;
  category: Category;
  onCategory: (category: Category) => void;
  busy?: boolean;
  onSearch: (search: PendingSearch) => void;
  /** Why the last search failed. */
  error?: ReactNode;
}

export default function SearchForm({ text, onText, category, onCategory, busy, onSearch, error }: Props) {
  const { t } = useI18n();
  const [tooShort, setTooShort] = useState(false);
  const field = useRef<HTMLTextAreaElement>(null);

  useLayoutEffect(() => {
    const element = field.current!;
    element.style.height = "auto";
    element.style.height = `${element.scrollHeight}px`;
  }, [text]);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    const query = text.trim();
    setTooShort(query.length < 3);
    if (query.length >= 3) onSearch({ category, query });
  }

  return (
    <>
      <form className="search" role="search" onSubmit={submit}>
        <label className="sr" htmlFor="memory">{t("search.label")}</label>
        <textarea
          id="memory"
          ref={field}
          rows={1}
          maxLength={1000}
          enterKeyHint="search"
          placeholder={t("search.placeholder")}
          value={text}
          onChange={(e) => onText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key !== "Enter" || e.shiftKey || e.nativeEvent.isComposing) return;
            e.preventDefault();
            e.currentTarget.form?.requestSubmit();
          }}
        />
        <VoiceButton text={text} onText={onText} />
        <button className="go" aria-disabled={busy}>{t(busy ? "search.busy" : "search.go")}</button>
      </form>
      <Choice
        group="cats"
        label={t("category")}
        options={CATEGORIES.map((value) => ({ value, face: t(`category.${value}`) }))}
        value={category}
        onChange={onCategory}
      />
      <p className="error" role="alert">{tooShort ? t("search.short") : error}</p>
    </>
  );
}
