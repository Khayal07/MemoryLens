import { beforeEach, expect, test, vi } from "vitest";
import {
  api,
  ApiError,
  clearTokens,
  getTokens,
  SESSION_EXPIRED_EVENT,
  setTokens,
  userIn,
} from "../src/lib/api";

const reply = (status: number, body: unknown = {}) => new Response(JSON.stringify(body), { status });
const calls: string[] = [];
const expired = vi.fn();

/** A server that accepts only the token "new". `refresh` answers the refresh request. */
function serve(refresh: () => Response) {
  vi.stubGlobal("fetch", async (url: string, options: RequestInit) => {
    calls.push(url);
    if (url.endsWith("/auth/refresh")) return refresh();
    const token = (options.headers as Record<string, string>).Authorization;
    return token === "Bearer new" ? reply(200, []) : reply(401, { error: { code: "unauthorized" } });
  });
}

beforeEach(() => {
  const stored = new Map<string, string>();
  vi.stubGlobal("localStorage", {
    getItem: (key: string) => stored.get(key) ?? null,
    setItem: (key: string, value: string) => stored.set(key, value),
    removeItem: (key: string) => stored.delete(key),
  });
  vi.stubGlobal("window", new EventTarget());
  window.addEventListener(SESSION_EXPIRED_EVENT, expired);
  expired.mockClear();
  calls.length = 0;
  setTokens({ access_token: "old", refresh_token: "r" });
});

test("requests that fail together share one token refresh", async () => {
  serve(() => reply(200, { access_token: "new", refresh_token: "r2" }));
  await Promise.all([api.history(), api.collections(), api.map()]);
  expect(calls.filter((url) => url.endsWith("/auth/refresh"))).toHaveLength(1);
  expect(getTokens()?.refresh_token).toBe("r2");
});

test("a rejected refresh token ends the session", async () => {
  serve(() => reply(401));
  await expect(api.history()).rejects.toMatchObject({ code: "session_expired" });
  expect(getTokens()).toBeNull();
  expect(expired).toHaveBeenCalledOnce();
});

test("a server that is down keeps the session", async () => {
  serve(() => reply(503));
  await expect(api.history()).rejects.toMatchObject({ code: "unavailable" });
  expect(getTokens()).not.toBeNull();
  expect(expired).not.toHaveBeenCalled();
});

test("a wrong password is reported, not treated as an expired token", async () => {
  serve(() => reply(200));
  await expect(api.login("a@example.com", "wrong")).rejects.toBeInstanceOf(ApiError);
  expect(calls).toEqual(["/api/v1/auth/login"]);
});

/** Tokens as the server makes them, for a user and a point in time. */
const tokensOf = (user: string, time = 0) => ({
  access_token: `x.${btoa(JSON.stringify({ sub: user, iat: time }))}.x`,
  refresh_token: `${user}-${time}`,
});

test("a reply that comes after signing out reaches nobody", async () => {
  setTokens(tokensOf("1"));
  let answer = (_: Response) => {};
  vi.stubGlobal("fetch", () => new Promise<Response>((resolve) => (answer = resolve)));
  const search = api.search("movies", "a clownfish", "en");
  setTokens(tokensOf("2"));
  answer(reply(200, { search_id: 1 }));
  await expect(search).rejects.toMatchObject({ code: "signed_out" });
});

test("a token refresh that ends after signing out doesn't sign in again", async () => {
  setTokens(tokensOf("1"));
  serve(() => {
    clearTokens();
    return reply(200, tokensOf("1", 5));
  });
  await expect(api.history()).rejects.toMatchObject({ code: "signed_out" });
  expect(getTokens()).toBeNull();
});

test("a refresh that another tab did first is used, not undone", async () => {
  setTokens(tokensOf("1"));
  serve(() => {
    setTokens(tokensOf("1", 5));
    return reply(401);
  });
  await expect(api.history()).rejects.toMatchObject({ status: 401 });
  expect(getTokens()).toEqual(tokensOf("1", 5));
  expect(expired).not.toHaveBeenCalled();
});

test("a request never goes out with the token of someone else", async () => {
  setTokens(tokensOf("1"));
  serve(() => {
    setTokens(tokensOf("2"));
    return reply(401);
  });
  await expect(api.feedback(1, 1, 1)).rejects.toMatchObject({ code: "signed_out" });
  expect(calls).toEqual(["/api/v1/feedback", "/api/v1/auth/refresh"]);
  expect(userIn(getTokens())).toBe("2");
});
