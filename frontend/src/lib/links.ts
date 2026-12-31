/** Addresses come from outside catalogs. Anything but a web address is dropped, so a
 *  "javascript:" one can never become a link. So is a bare home page, which says nothing
 *  about the title. */
export function webUrl(url: string | null): URL | null {
  try {
    const parsed = new URL(url ?? "");
    const isWeb = ["https:", "http:"].includes(parsed.protocol);
    return isWeb && parsed.pathname + parsed.search !== "/" ? parsed : null;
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
