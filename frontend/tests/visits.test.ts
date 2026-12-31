import { expect, test } from "vitest";
import { withoutPrivateParts } from "../src/lib/visits";

const SITE = "https://misremember.vercel.app";

test.each([
  ["/", "/"],
  ["/history", "/history"],
  ["/s/Ab3-secret_token", "/s/[token]"],
  ["/searches/8f14e45f?x=1#top", "/searches/[id]"],
  ["/login?email=someone@example.com", "/login"],
])("%s is counted as %s", (visited, counted) => {
  const event = { type: "pageview" as const, url: SITE + visited };
  expect(withoutPrivateParts(event)).toEqual({ type: "pageview", url: SITE + counted });
});
