import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router-dom";
import { ErrorNotice, NotFound } from "../components/Notice";
import Waiting from "../components/Waiting";
import { useI18n } from "../i18n/LanguageContext";
import { api, ApiError } from "../lib/api";
import Search from "./Search";

/** A search that already ran, exactly as it was answered. */
export default function PastSearch() {
  const { id = "" } = useParams();
  const { t } = useI18n();
  const past = useQuery({
    queryKey: ["search", id],
    queryFn: () => api.pastSearch(id),
    staleTime: Infinity,
  });
  if (past.isPending) return <Waiting text={t("loading")} />;
  if (past.error instanceof ApiError && [404, 422].includes(past.error.status)) {
    return <NotFound title="missing.search" />;
  }
  if (past.isError) return <ErrorNotice error={past.error} retry={() => void past.refetch()} />;
  return <Search key={id} answer={past.data} />;
}
