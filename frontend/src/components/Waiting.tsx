import { useI18n } from "../i18n/LanguageContext";
import { useSlow } from "../lib/hooks";

/** The outline of an answer while it is on its way. */
export default function Waiting({ searching, wide }: { searching?: boolean; wide?: boolean }) {
  const { t } = useI18n();
  const slow = useSlow(searching ? 7000 : 3000);
  const text = searching
    ? t(slow ? "search.waitLonger" : "search.wait")
    : t(slow ? "loading.longer" : "loading");
  return (
    <div className={`best waiting ${wide ? "wide" : "tall"}`}>
      <div className="image"><span className="block" /></div>
      <div className="title"><p role="status">{text}</p></div>
      <div className="match" aria-hidden="true">
        <span className="line" />
        <span className="line" />
        <span className="line short" />
      </div>
    </div>
  );
}
