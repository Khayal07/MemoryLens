import { useMutation, useMutationState, useQuery } from "@tanstack/react-query";
import { useI18n } from "../i18n/LanguageContext";
import { api } from "../lib/api";
import { siteName, webUrl } from "../lib/links";
import type { ResultItem, SearchResponse } from "../lib/types";
import { useErrorText } from "./Notice";

interface Props {
  answer: SearchResponse;
  result: ResultItem;
  own?: boolean;
  withReason: boolean;
}

/** The numbers behind a result, kept out of the way until someone asks for them. */
export default function Details({ answer, result, own, withReason }: Props) {
  const { t } = useI18n();
  const source = webUrl(result.source_url);
  const place = (rank: number | null) => rank ?? t("details.absent");

  return (
    <div className="details">
      {withReason && result.reason && <p>{result.reason}</p>}
      {answer.degraded && <p>{t("details.degraded")}</p>}
      {result.evidence.length > 0 && !result.ranks && <p>{t("result.missed")}</p>}

      {result.evidence.length > 0 && (
        <table>
          <caption>{t("details.closeness")}</caption>
          <tbody>
            {result.evidence.map((part, i) => (
              <tr key={i}>
                <th scope="row">{part.said}</th>
                <td>{part.closeness.toFixed(2)}</td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr><td colSpan={2}>{t("details.closenessNote")}</td></tr>
          </tfoot>
        </table>
      )}

      {result.ranks && (
        <table>
          <caption>{t("details.place")}</caption>
          <tbody>
            <tr><th scope="row">{t("details.meaning")}</th><td>{place(result.ranks.meaning)}</td></tr>
            <tr><th scope="row">{t("details.words")}</th><td>{place(result.ranks.words)}</td></tr>
            <tr><th scope="row">{t("details.reading")}</th><td>{result.ranks.close_reading}</td></tr>
          </tbody>
          <tfoot>
            <tr><td colSpan={2}>{t("details.placeNote", { count: answer.catalog_size })}</td></tr>
          </tfoot>
        </table>
      )}

      {own && <Similar itemId={result.item_id} />}
      {source && (
        <p>
          <a className="link" href={source.href} target="_blank" rel="noopener">
            {t("details.source", { site: siteName(source) })}
          </a>
        </p>
      )}
      {own && <Vote searchId={answer.search_id} itemId={result.item_id} />}
    </div>
  );
}

function Similar({ itemId }: { itemId: number }) {
  const { t } = useI18n();
  const { data } = useQuery({
    queryKey: ["similar", itemId],
    queryFn: () => api.similar(itemId),
    staleTime: Infinity,
  });
  if (!data?.length) return null;
  return (
    <div>
      <h2>{t("details.similar")}</h2>
      <ul>
        {data.map((item) => {
          const source = webUrl(item.source_url);
          return (
            <li key={item.item_id}>
              {source ? (
                <a className="link" href={source.href} target="_blank" rel="noopener">{item.title}</a>
              ) : (
                item.title
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function Vote({ searchId, itemId }: { searchId: number; itemId: number }) {
  const { t } = useI18n();
  const errorText = useErrorText();
  const mutationKey = ["vote", searchId, itemId];
  const vote = useMutation({
    mutationKey,
    mutationFn: (value: 1 | -1) => api.feedback(searchId, itemId, value),
    gcTime: Infinity, // so the vote is still marked when the details are opened again
  });
  const counted = useMutationState({
    filters: { mutationKey, status: "success" },
    select: ({ state }) => state.variables as 1 | -1,
  }).at(-1);
  const chosen = vote.isPending ? vote.variables : counted;
  return (
    <div className="vote" role="group" aria-label={t("vote.question")}>
      <span>{t("vote.question")}</span>
      <button aria-pressed={chosen === 1} onClick={() => vote.mutate(1)}>{t("vote.yes")}</button>
      <button aria-pressed={chosen === -1} onClick={() => vote.mutate(-1)}>{t("vote.no")}</button>
      <p role="status">
        {vote.isSuccess && t("vote.thanks")}
        {vote.isError && errorText(vote.error)}
      </p>
    </div>
  );
}
