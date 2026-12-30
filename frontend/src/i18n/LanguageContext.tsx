import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { az } from "./az";
import { en, type Key } from "./en";

export type Lang = "en" | "az";

const TEXTS: Record<Lang, Record<Key, string>> = { en, az };
const STORAGE_KEY = "memorylens.lang";

/** The saved choice, or the browser's language on the first visit. */
function initialLang(): Lang {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved === "en" || saved === "az") return saved;
  } catch {
    // Storage can be blocked.
  }
  return navigator.language.toLowerCase().startsWith("az") ? "az" : "en";
}

interface I18n {
  lang: Lang;
  setLang: (lang: Lang) => void;
  t: (key: Key, values?: Record<string, string | number>) => string;
}

const Context = createContext<I18n | null>(null);

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<Lang>(initialLang);

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  const i18n = useMemo<I18n>(
    () => ({
      lang,
      setLang: (choice) => {
        setLang(choice);
        try {
          localStorage.setItem(STORAGE_KEY, choice);
        } catch {
          // The choice then lasts until the page is closed.
        }
      },
      t: (key, values = {}) =>
        TEXTS[lang][key].replace(/\{(\w+)\}/g, (slot, name) => String(values[name] ?? slot)),
    }),
    [lang],
  );
  return <Context.Provider value={i18n}>{children}</Context.Provider>;
}

export function useI18n(): I18n {
  const i18n = useContext(Context);
  if (!i18n) throw new Error("useI18n must be used within LanguageProvider");
  return i18n;
}
