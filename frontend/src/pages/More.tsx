import { Link } from "react-router-dom";
import { useI18n } from "../i18n/LanguageContext";
import { useTitle } from "../lib/hooks";

/** The pages that don't fit in the tab bar of a phone. */
export default function More() {
  const { t } = useI18n();
  useTitle(t("nav.more"));
  return (
    <>
      <h1>{t("nav.more")}</h1>
      <ul className="menu">
        <li><Link to="/constellation">{t("nav.map")}</Link></li>
        <li><Link to="/challenge">{t("daily.title")}</Link></li>
        <li><Link to="/analytics">{t("nav.usage")}</Link></li>
      </ul>
    </>
  );
}
