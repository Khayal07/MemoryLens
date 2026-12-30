import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { ErrorNotice, Notice } from "../components/Notice";
import Result from "../components/Result";
import Waiting from "../components/Waiting";
import { useI18n } from "../i18n/LanguageContext";
import { api, ApiError } from "../lib/api";
import { useTitle } from "../lib/hooks";

/** A search someone else shared. Works without an account. */
export default function Shared() {
  const { token = "" } = useParams();
  const { t } = useI18n();
  const shared = useQuery({
    queryKey: ["shared", token],
    queryFn: () => api.getShared(token),
    staleTime: Infinity,
  });
  useTitle(shared.data?.results[0]?.title);

  const own = <Link className="link" to="/">{t("shared.own")}</Link>;
  if (shared.isPending) return <Waiting text={t("loading")} />;
  if (shared.error instanceof ApiError && [404, 422].includes(shared.error.status)) {
    return (
      <Notice title={t("shared.missing")}>
        <p>{t("shared.missingHint")}</p>
        {own}
      </Notice>
    );
  }
  if (shared.isError) return <ErrorNotice error={shared.error} retry={() => void shared.refetch()} />;
  return (
    <>
      <div className="shared">
        <p className="soft">{t("shared.note")} {own}</p>
        <p className="memory">“{shared.data.query}”</p>
      </div>
      {shared.data.results.length > 0 ? (
        <Result answer={shared.data} />
      ) : (
        <Notice title={t("search.nothing")} />
      )}
    </>
  );
}
