import { inject, type BeforeSendEvent } from "@vercel/analytics";

/** Counts page views with Vercel Web Analytics, which sets no cookies. The address of a shared
 *  answer is a secret and the number of a search belongs to its user, so neither leaves the page. */
export function withoutPrivateParts(event: BeforeSendEvent): BeforeSendEvent {
  const url = new URL(event.url);
  const path = url.pathname.replace(/^\/s\/[^/]+/, "/s/[token]").replace(/^\/searches\/[^/]+/, "/searches/[id]");
  return { ...event, url: url.origin + path };
}

/** Only a build made by Vercel has the script. Elsewhere the request would just fail. */
export function countVisits(): void {
  if (import.meta.env.PROD && __ON_VERCEL__) inject({ mode: "production", beforeSend: withoutPrivateParts });
}
