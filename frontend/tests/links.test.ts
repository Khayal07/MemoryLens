import { expect, test } from "vitest";
import { largeImage, siteName, webUrl } from "../src/lib/links";

test.each(["javascript:alert(1)", "data:text/html,x", "https://example.com/", "/relative", "", null])(
  "%s never becomes a link",
  (url) => {
    expect(webUrl(url)).toBeNull();
    expect(largeImage(url)).toBeNull();
  },
);

test("a source is named after its site", () => {
  expect(siteName(webUrl("https://www.themoviedb.org/movie/12")!)).toBe("TMDB");
  expect(siteName(webUrl("https://www.google.com/search?q=x")!)).toBe("google.com");
});

test("only covers from Open Library are swapped for large ones", () => {
  expect(largeImage("https://covers.openlibrary.org/b/id/8-M.jpg")).toBe(
    "https://covers.openlibrary.org/b/id/8-L.jpg",
  );
  expect(largeImage("https://example.com/8-M.jpg")).toBe("https://example.com/8-M.jpg");
});
