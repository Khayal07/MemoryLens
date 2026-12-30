/** Addresses come from outside catalogs. Anything but a web address is dropped, so a
 *  "javascript:" one can never become a link. */
export function webUrl(url: string | null): URL | null {
  try {
    const parsed = new URL(url ?? "");
    return ["https:", "http:"].includes(parsed.protocol) ? parsed : null;
  } catch {
    return null;
  }
}

const SITES: Record<string, string> = {
  "www.themoviedb.org": "TMDB",
  "openlibrary.org": "Open Library",
  "rawg.io": "RAWG",
  "music.apple.com": "Apple Music",
};

export const siteName = (url: URL): string => SITES[url.hostname] ?? url.hostname.replace("www.", "");

/** Open Library links its medium covers, which look blurred at poster size. */
export function largeImage(url: string | null): string | null {
  return webUrl(url)?.href.replace(/(covers\.openlibrary\.org\/.+)-M\.jpg$/, "$1-L.jpg") ?? null;
}
