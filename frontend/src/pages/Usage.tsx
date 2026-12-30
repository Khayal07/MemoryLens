import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { ErrorNotice, Notice } from "../components/Notice";
import { useI18n } from "../i18n/LanguageContext";
import { api } from "../lib/api";
import { useTitle } from "../lib/hooks";
import type { UsageResponse } from "../lib/types";

export default function Usage() {
  const { t } = useI18n();
  const usage = useQuery({ queryKey: ["usage"], queryFn: api.usage });
  useTitle(t("nav.usage"));
  return (
    <>
      <h1>{t("nav.usage")}</h1>
      {usage.isPending && <p className="soft">{t("loading")}</p>}
      {usage.isError && <ErrorNotice error={usage.error} retry={() => void usage.refetch()} />}
      {usage.data?.total_searches === 0 && (
        <Notice title={t("usage.empty")}>
          <Link className="link" to="/">{t("history.start")}</Link>
        </Notice>
      )}
      {!!usage.data?.total_searches && <Figures usage={usage.data} />}
    </>
  );
}

function Figures({ usage }: { usage: UsageResponse }) {
  const { t } = useI18n();
  const most = Math.max(...usage.by_category.map((row) => row.count));
  const figures = [
    [t("usage.total"), usage.total_searches],
    [t("usage.week"), usage.searches_last_7d],
    [t("usage.catalog"), usage.grounded_searches],
    [t("usage.model"), usage.freeform_only_searches],
    [t("usage.up"), usage.upvotes],
    [t("usage.down"), usage.downvotes],
  ] as const;
  return (
    <div className="usage">
      <dl>
        {figures.map(([name, value]) => (
          <div key={name}>
            <dt>{name}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      <table>
        <caption>{t("usage.categories")}</caption>
        <tbody>
          {usage.by_category.map(({ label, count }) => (
            <tr key={label}>
              <th scope="row">{t(`category.${label}`)}</th>
              <td className="share"><span style={{ width: `${(count / most) * 100}%` }} /></td>
              <td>{count}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <table>
        <caption>{t("usage.frequent")}</caption>
        <tbody>
          {usage.top_queries.map(({ label, count }) => (
            <tr key={label}>
              <th scope="row">{label}</th>
              <td>{count}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
