import { afterEach, expect, it, vi } from "vitest";
import middleware from "../middleware";

/** The headers the API gets, in the form in which Vercel reads them from the reply. */
function passedOn(sent: Record<string, string>): Record<string, string | null> {
  const reply = middleware(new Request("https://site.example/api/v1/search", { headers: sent }));
  expect(reply.headers.get("x-middleware-next")).toBe("1");
  const replaced = reply.headers.get("x-middleware-override-headers")!.split(",");
  return Object.fromEntries(
    replaced.map((name) => [name, reply.headers.get(`x-middleware-request-${name}`)]),
  );
}

afterEach(() => vi.unstubAllEnvs());

it("sends the visitor's address with the secret and keeps the rest", () => {
  vi.stubEnv("ORIGIN_SECRET", "s3cret");
  expect(passedOn({ "x-real-ip": "5.6.7.8", authorization: "Bearer t" })).toEqual({
    "x-real-ip": "5.6.7.8",
    authorization: "Bearer t",
    "x-visitor-ip": "5.6.7.8",
    "x-origin-secret": "s3cret",
  });
});

it("replaces what a visitor sends in these headers", () => {
  vi.stubEnv("ORIGIN_SECRET", "s3cret");
  const headers = passedOn({
    "x-real-ip": "5.6.7.8",
    "x-visitor-ip": "9.9.9.9",
    "X-Origin-Secret": "guess",
  });
  expect(headers["x-visitor-ip"]).toBe("5.6.7.8");
  expect(headers["x-origin-secret"]).toBe("s3cret");
});
