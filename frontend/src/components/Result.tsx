import { useMutation } from "@tanstack/react-query";
import { useState, type CSSProperties } from "react";
import { useI18n } from "../i18n/LanguageContext";
import { api } from "../lib/api";
import { pairsOf } from "../lib/evidence";
import { useAnnounced } from "../lib/hooks";
import { largeImage } from "../lib/links";
import type { Category, ResultItem, SearchResponse } from "../lib/types";
import Details from "./Details";
import Icon from "./Icon";
import { useErrorText } from "./Notice";
import Poster from "./Poster";
import Save from "./Save";

interface Props {
  answer: SearchResponse;
  /** The search belongs to the user, who can then save, share and vote. */
  own?: boolean;
  /** The answer has just arrived. */
  announce?: boolean;
}

/** The best match with the reason it was found, and the other results below. */
export default function Result({ answer, own, announce }: Props) {
  const { t } = useI18n();
  const [shown, setShown] = useState(0);
  const title = useAnnounced(announce);
  const others = answer.results.map((result, i) => ({ result, i })).filter(({ i }) => i !== shown);

  function show(i: number) {
    setShown(i);
    title.current?.focus({ preventScroll: true });
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    window.scrollTo({ top: 0, behavior: still ? "auto" : "smooth" });
  }

  return (
    <>
      <Match
        key={shown}
        answer={answer}
        result={answer.results[shown]}
        own={own}
        heading={title}
      />
      {others.length > 0 && (
        <section className="others">
          <h2>{t("result.others")}</h2>
          <ul className={`posters ${answer.category === "games" ? "wide" : ""}`}>
            {others.map(({ result, i }) => (
              <li key={i}>
                <button onClick={() => show(i)}>
                  <Poster url={result.image_url} title={result.title} />
                  <span className="caption">{result.title}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}

interface MatchProps {
  answer: SearchResponse;
  result: ResultItem;
  own?: boolean;
  heading: React.Ref<HTMLHeadingElement>;
}

function Match({ answer, result, own, heading }: MatchProps) {
  const { t } = useI18n();
  const [open, setOpen] = useState<"save" | "details" | null>(null);
  const toggle = (panel: "save" | "details") => setOpen(open === panel ? null : panel);
  const image = useImage(largeImage(result.image_url), answer.category);
  const pairs = pairsOf(result.evidence, answer.translation ?? answer.query);
  // Words in common are the explanation. The model's own are needed where there are none,
  // where it named a title the search missed, and where the texts were compared in English
  // for someone who wrote in Azerbaijani.
  const needsWords =
    answer.translation !== null ||
    result.ranks === null ||
    !pairs.some((pair) => pair.matched && pair.shared.length > 0);
  const about = describe(result.metadata);
  const outside = result.metadata.source === "gpt-knowledge";
  const said = t(
    answer.translation !== null ? "result.english" : own ? "result.said" : "result.memory",
  );

  return (
    <article className={`best ${image.shape}`} style={image.style}>
      {image.shape !== "none" && <div className="image">{image.element}</div>}
      <div className="title">
        <h1 ref={heading} tabIndex={-1}>{result.title}</h1>
        {about && <p className="soft">{about}</p>}
      </div>
      <div className="match">
        {needsWords && result.reason && <p className="reason">{result.reason}</p>}
        {pairs.map((pair, i) => (
          <dl key={i} className={`pair ${pair.matched ? "" : "unmatched"}`}>
            <dt>{said}</dt>
            <dd><Marked text={pair.said} words={pair.shared.map((word) => word.said)} /></dd>
            <dt>{t("result.catalog")}</dt>
            <dd>
              {pair.matched ? (
                <Marked text={sentence(pair.found)} words={pair.shared.map((word) => word.found)} />
              ) : (
                t("result.unmatched")
              )}
            </dd>
          </dl>
        ))}
        {outside && <p className="soft">{t("result.outside")}</p>}
        {!outside && pairs.length === 0 && result.description && (
          <dl className="pair">
            <dt>{t("result.catalog")}</dt>
            <dd>{sentence(result.description)}</dd>
          </dl>
        )}
        <div className="actions">
          {own && (
            <button aria-expanded={open === "save"} onClick={() => toggle("save")}>{t("save.save")}</button>
          )}
          {own && <Share searchId={answer.search_id} />}
          <button aria-expanded={open === "details"} onClick={() => toggle("details")}>
            {t("result.details")}
            <Icon name="down" />
          </button>
        </div>
        {open === "save" && <Save itemId={result.item_id} />}
        {open === "details" && (
          <Details answer={answer} result={result} own={own} withReason={!needsWords} />
        )}
      </div>
    </article>
  );
}

/** Marks the words two texts have in common. They hold only letters, digits and
 *  apostrophes, so they need no escaping. */
function Marked({ text, words }: { text: string; words: string[] }) {
  if (words.length === 0) return text;
  const word = new RegExp(`(?<![\\p{L}\\p{N}])(${words.join("|")})(?![\\p{L}\\p{N}])`, "u");
  return text.split(word).map((piece, i) => (i % 2 ? <mark key={i}>{piece}</mark> : piece));
}

/** Catalog texts have typewriter dashes and are sometimes cut off. */
function sentence(text: string): string {
  return text.replaceAll(" -- ", " – ") + (/[.!?…"”')\]]$/.test(text) ? "" : "…");
}

function describe(metadata: ResultItem["metadata"]): string {
  const { artist, author, year, detail, known_for } = metadata;
  const known = Array.isArray(known_for) ? known_for.slice(0, 3) : [];
  const facts = [artist ?? author, year, ...known].filter(Boolean);
  return (facts.length ? facts : [detail]).filter(Boolean).join(", ");
}

/** Posters are upright, screenshots of games wide, some covers tiny and some missing. The
 *  layout follows the real size, and nothing is enlarged. */
function useImage(url: string | null, category: Category) {
  const usual = category === "games" ? { w: 1920, h: 1080 } : { w: 500, h: 750 };
  const [size, setSize] = useState(usual);
  const [usable, setUsable] = useState(url !== null);
  const wide = size.w > size.h * 1.2;
  const width = wide ? Math.min(480, size.w) : Math.min(320, size.w, (480 * size.w) / size.h);
  return {
    shape: usable ? (wide ? "wide" : "tall") : "none",
    style: { "--image": `${Math.round(width)}px` } as CSSProperties,
    element: (
      <img
        src={url ?? undefined}
        alt=""
        width={size.w}
        height={size.h}
        onLoad={({ currentTarget: { naturalWidth: w, naturalHeight: h } }) =>
          w < 60 ? setUsable(false) : setSize({ w, h })
        }
        onError={() => setUsable(false)}
      />
    ),
  };
}

function Share({ searchId }: { searchId: number }) {
  const { t } = useI18n();
  const errorText = useErrorText();
  const share = useMutation({
    mutationFn: async () => {
      const { token } = await api.createShare(searchId);
      const link = `${window.location.origin}/s/${token}`;
      const copied = await navigator.clipboard.writeText(link).then(() => true, () => false);
      return { link, copied };
    },
  });
  if (share.data && !share.data.copied) {
    return (
      <input
        className="link-field"
        aria-label={t("share.link")}
        readOnly
        autoFocus
        value={share.data.link}
        onFocus={(e) => e.target.select()}
      />
    );
  }
  return (
    <button onClick={() => share.mutate()} disabled={share.isPending}>
      <span role="status">
        {share.isError ? errorText(share.error) : t(share.data ? "share.copied" : "share.share")}
      </span>
    </button>
  );
}
